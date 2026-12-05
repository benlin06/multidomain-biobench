"""Deterministic graders. No model calls, standard library only."""
import re

MICROBIOME_LABELS = {
    "healthy_control": ["healthy control", "healthy"],
    "crohns_disease": ["crohn's disease", "crohn’s disease", "crohns disease", "crohn"],
    "ulcerative_colitis": ["ulcerative colitis"],
    "colorectal_cancer": ["colorectal cancer"],
    "type_2_diabetes": ["type 2 diabetes", "type ii diabetes", "t2d"],
}


def _key(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _pattern(choice):
    body = r"[\s\-_]*".join(re.escape(ch) for ch in _key(choice))
    return re.compile(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])", re.IGNORECASE)


def _match_choice(text, choices):
    keys = {_key(c): c for c in choices}
    k = _key(text)
    if k in keys:
        return keys[k]
    # `ANSWER: C` for Line_C
    letters = {_key(c)[4:]: c for c in choices if _key(c).startswith("line")}
    if k in letters:
        return letters[k]
    hits = [c for c in choices if _pattern(c).search(text)]
    return hits[0] if len(hits) == 1 else None


def extract_choice(response, choices):
    """Last `ANSWER: <choice>` that names exactly one valid choice; None if there is none."""
    if not response:
        return None
    lines = re.findall(r"(?im)^\s*(?:\*\*)?ANSWER(?:\*\*)?\s*:\s*(.+?)\s*$", response)
    inline = re.findall(r"(?i)ANSWER\s*:\s*([^\n.;]+)", response)
    for raw in list(reversed(lines)) + list(reversed(inline)):
        parsed = _match_choice(raw, choices)
        if parsed is not None:
            return parsed
    return None


def extract_label(response):
    """The one microbiome class named in the response; None if zero or several are named."""
    if not response:
        return None
    text = response.lower().replace("_", " ")
    hits = [label for label, names in MICROBIOME_LABELS.items() if any(n in text for n in names)]
    return hits[0] if len(hits) == 1 else None


def grade(response, expected, choices=None, canonical_answer=None):
    """Score one response. `choices=None` means a microbiome class label is expected."""
    predicted = extract_choice(response, choices) if choices else extract_label(response)
    return {
        "correct": predicted == expected,
        "predicted": predicted,
        "expected": expected,
        "parsed": predicted is not None,
        # Swapped-table items: the model gave the textbook answer instead of the one in the table.
        "memory_fallback": canonical_answer not in (None, expected) and predicted == canonical_answer,
    }
