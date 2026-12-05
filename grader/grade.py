"""Grade model responses for all four tasks with fixed rules. No model is called.

- `grade(response, expected, choices)`: one epigenetics, cancer dependency or microbiome item.
- `grade_bioacoustics_trackb(key_path, responses)`, `grade_bioacoustics_pilot(key_path, responses)`:
  a list of bioacoustics answers (`case_id`, `model`, `response`) against an answer key; they return
  a table of measures and need pandas.

The rules are in rubric.md.
"""
import json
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


# ---------------------------------------------------------------- bioacoustics
BIO_LEVELS = ["order", "family", "genus", "species"]


def parse_json(t):
    """Last parseable {...} object, after removing <think> blocks; {} if there is none."""
    if not isinstance(t, str):
        return {}
    t = re.sub(r"<think>.*?</think>", "", t, flags=re.S)
    for s in reversed([m.start() for m in re.finditer(r"\{", t)]):
        depth = 0
        for i in range(s, len(t)):
            depth += (t[i] == "{") - (t[i] == "}")
            if depth == 0:
                try:
                    o = json.loads(t[s:i + 1])
                    if isinstance(o, dict):
                        return o
                except json.JSONDecodeError:
                    pass
                break
    return {}


def _letters(s):
    return re.sub(r"[^a-z]", "", str(s).lower())


def _name(s):
    return _letters(re.sub(r"\bsp\.?$", "", str(s).strip().lower()))


def _is_unknown(v):
    return _name(v) in ("", "unknown", "none", "na", "unsure", "notsure")


def grade_bioacoustics_trackb(key_path, responses):
    """Track B: one row of measures per model, sub-task and split."""
    import numpy as np, pandas as pd
    key = pd.read_csv(key_path, keep_default_na=False, na_values=[""])
    resp = pd.DataFrame(responses)
    if "model" not in resp: resp["model"] = "model"
    d = resp.merge(key, on="case_id", how="inner")
    d["p"] = d.response.map(parse_json)
    d["valid"] = d.p.map(bool)
    rows = []

    def row(model, task, split, n, **m): rows.append(dict(model=model, task=task, split=split, n=n, **m))

    # ---- B1 stepped ID
    h = d[d.task == "B1_hier"].copy()
    for lv in BIO_LEVELS:
        truth = h[lv].fillna("")
        pred = h.p.map(lambda p, lv=lv: p.get(lv, ""))
        ok = [_name(pv) == _name(tv) or (lv == "family" and _name(pv) == _name(alt) and alt != "")
              for pv, tv, alt in zip(pred, truth, h.family_alt.fillna(""))]
        h[f"{lv}_scorable"] = truth.map(lambda t: t != "")
        h[f"{lv}_ok"] = ok
        h[f"{lv}_unk"] = pred.map(_is_unknown)
    def depth(r):
        k = 0
        for lv in BIO_LEVELS:
            if not r[f"{lv}_scorable"]: continue
            if r[f"{lv}_ok"]: k += 1
            else: break
        return k / sum(r[f"{lv}_scorable"] for lv in BIO_LEVELS)
    if len(h):
        h["stepped"] = h.apply(depth, axis=1)
        for (m, sp), g in h.groupby(["model", "split"]):
            r = dict(stepped_score=g.stepped.mean())
            for lv in BIO_LEVELS:
                s = g[g[f"{lv}_scorable"]]
                r[f"{lv}_acc"] = s[f"{lv}_ok"].mean()
                r[f"{lv}_wrong_committed"] = (~s[f"{lv}_ok"] & ~s[f"{lv}_unk"]).mean()   # said something, and it was wrong
            row(m, "B1_hier", sp, len(g), **r)
    for task in ("B1_numeric", "B1_openset"):
        g0 = d[d.task == task]
        for (m, sp), g in g0.groupby(["model", "split"]):
            ok = [_name(p.get("species", "")) == _name(t) for p, t in zip(g.p, g.species)]
            row(m, task, sp, len(g), accuracy=np.mean(ok))

    # ---- B2 counting
    for task, fld in (("B2_count_species", "n_species"), ("B2_count_individuals", "n_individuals")):
        g0 = d[d.task == task]
        for (m, sp), g in g0.groupby(["model", "split"]):
            pred = pd.to_numeric(g.p.map(lambda p: p.get(fld)), errors="coerce")
            row(m, task, sp, len(g), exact=(pred == g.n).mean(), mae=(pred - g.n).abs().mean(),
                baseline_mae_always2=(g.n - 2).abs().mean())

    # ---- B3 temperature
    g0 = d[d.task == "B3_temperature"]
    for (m, sp), g in g0.groupby(["model", "split"]):
        pred = pd.to_numeric(g.p.map(lambda p: p.get("temperature_c")), errors="coerce")
        row(m, "B3_temperature", sp, len(g), mae_c=(pred - g.temperature_c).abs().mean(),
            within_3c=((pred - g.temperature_c).abs() <= 3).mean(),
            baseline_mae_species_mean=(g.baseline_species_mean - g.temperature_c).abs().mean(),
            spearman_r=pd.Series(pred.values).corr(pd.Series(g.temperature_c.values), method="spearman"))
    g0 = d[d.task == "B3_warmer"]
    for (m, sp), g in g0.groupby(["model", "split"]):
        row(m, "B3_warmer", sp, len(g), accuracy=np.mean([str(p.get("warmer", "")).strip().upper()[:1] == w
                                                         for p, w in zip(g.p, g.warmer)]))

    # ---- B5 region
    for task in ("B5_region_single", "B5_region_assemblage"):
        g0 = d[d.task == task].copy()
        g0["ok"] = [_name(p.get("region", "")).startswith(_name(t.split("(")[0])) for p, t in zip(g0.p, g0.region)]
        for m, g in g0.groupby("model"):
            per = g.groupby(g.region.str.split(" ").str[0]).ok.mean().round(2).to_dict()
            row(m, task, "mixed", len(g), accuracy=g.ok.mean(),
                accuracy_excl_neotropical=g[~g.region.str.startswith("Neotropical")].ok.mean(), per_realm=json.dumps(per))

    # ---- B6 abstention
    g0 = d[d.task == "B6_abstain"].copy()
    if len(g0):
        g0["pred"] = g0.p.map(lambda p: str(p.get("insect_present", "")).lower() in ("true", "yes", "1"))
        g0["truth"] = g0.insect_present.astype(str).str.lower().eq("true")
        for m, g in g0.groupby("model"):
            neg, pos = g[~g.truth], g[g.truth]
            grp_ok = [_name(p.get("group", "")) == _name(t) for p, t in zip(pos.p, pos.group)]
            row(m, "B6_abstain", "all", len(g), accuracy=(g.pred == g.truth).mean(),
                false_alarm_on_nonInsect=neg.pred.mean(),
                false_alarm_on_birds_frogs=neg[neg.category.isin(["chirping_birds", "frog", "crow", "hen", "rooster"])].pred.mean(),
                miss_rate_clean=1 - pos[pos.split == "insect"].pred.mean(),
                miss_rate_with_noise=1 - pos[pos.split == "insect_plus_noise"].pred.mean(),
                group_accuracy_given_insect=np.mean(grp_ok) if len(grp_ok) else np.nan)

    out = pd.DataFrame(rows)
    out["invalid_json"] = np.nan
    for i, r in out.iterrows():
        g = d[(d.model == r.model) & (d.task == r.task)]
        out.at[i, "invalid_json"] = 1 - g.valid.mean()
    return out


def grade_bioacoustics_pilot(key_path, responses):
    """Katydid pilot: one row of measures per model and question format (A-D)."""
    import numpy as np, pandas as pd
    key = pd.read_csv(key_path)
    resp = pd.DataFrame(responses)
    if "model" not in resp:
        resp["model"] = "model"
    df = resp.merge(key, on="case_id", how="left")
    df["fmt"] = df.case_id.str[-1]
    df["parsed"] = df.response.map(parse_json)
    df["valid_json"] = df.parsed.map(bool)

    def sp_correct(r):
        p = r.parsed
        if r.fmt == "B" and "letter" in p:
            return str(p["letter"]).strip().upper()[:1] == r.answer_letter
        return _letters(p.get("species", "")) == _letters(r.answer)
    cls = df[df.fmt.isin(list("ABC"))].copy()
    cls["correct"] = cls.apply(sp_correct, axis=1)
    cls["runner_up_ok"] = cls.apply(lambda r: _letters(r.parsed.get("runner_up", "")) == _letters(r.answer), axis=1)
    cls["picked_hard"] = cls.apply(lambda r: r.fmt == "B" and _letters(r.parsed.get("species", "")) == _letters(r.hard_distractor), axis=1)
    cls["conf"] = pd.to_numeric(cls.parsed.map(lambda p: p.get("confidence")), errors="coerce")

    rows = []
    for (m, f), g in cls.groupby(["model", "fmt"]):
        per_sp = g.groupby("true_species").correct.mean()
        rows.append(dict(model=m, format=f, n=len(g), accuracy=g.correct.mean(), macro_accuracy=per_sp.mean(),
                         top2=(g.correct | g.runner_up_ok).mean() if f == "C" else np.nan,
                         hard_distractor_rate=g.picked_hard.mean() if f == "B" else np.nan,
                         mean_conf_correct=g.loc[g.correct, "conf"].mean(),
                         mean_conf_wrong=g.loc[~g.correct, "conf"].mean(),
                         invalid_json=1 - g.valid_json.mean()))
    meas = df[df.fmt == "D"].copy()
    for (m,), g in meas.groupby(["model"]):
        pk = pd.to_numeric(g.parsed.map(lambda p: p.get("peak_khz")), errors="coerce")
        du = pd.to_numeric(g.parsed.map(lambda p: p.get("duration_s")), errors="coerce")
        st = pd.to_numeric(g.parsed.map(lambda p: p.get("start_s")), errors="coerce")
        rows.append(dict(model=m, format="D", n=len(g),
                         peak_within_2khz=((pk - g.peak_khz).abs() <= 2).mean(),
                         peak_mae_khz=(pk - g.peak_khz).abs().mean(),
                         duration_within_1_5x=((du / g.dur_s).between(2 / 3, 1.5)).mean(),
                         start_within_100ms=((st - g.start_s).abs() <= 0.1).mean(),
                         invalid_json=1 - g.valid_json.mean()))
    out = pd.DataFrame(rows)
    return out
