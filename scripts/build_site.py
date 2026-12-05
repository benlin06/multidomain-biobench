#!/usr/bin/env python3
"""Build site/data/site.json, the data behind the GitHub Pages site in site/.

  python3 scripts/build_site.py

Reads tasks/, results/ and grader/ only; no model is called. Rerun after results change.
"""
import csv, gzip, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "grader"))
from grade import BIO_LEVELS, _is_unknown, _letters, _name, grade, parse_json  # noqa: E402

TASKS, RESULTS = ROOT / "tasks", ROOT / "results"
MODELS = ["kimi-k3.1-pro", "deepseek-v4.1-flash", "glm", "qwen3.8-2.4t"]
TASK_ORDER = ["epigenetics", "cancer_dependency", "microbiome", "bioacoustics"]
MICRO_CLASSES = ["healthy_control", "crohns_disease", "ulcerative_colitis", "colorectal_cancer", "type_2_diabetes"]
MICRO_EXAMPLES_PER_CLASS = 6
MICRO_TOP_TAXA = 15


def read_jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def raw_outputs():
    out = {}
    for m in MODELS:
        for r in read_jsonl(RESULTS / m / "raw_outputs.jsonl"):
            out.setdefault(r["task"], {}).setdefault(r["id"], {})[m] = r
    return out


def choice_items(task, raw):
    answers = json.loads((TASKS / task / "answer_key.json").read_text(encoding="utf-8"))
    items = []
    for it in json.loads((TASKS / task / "input.json").read_text(encoding="utf-8")):
        a = answers[it["id"]]
        canonical = a.get("canonical_cell") or a.get("canonical_answer")
        meta = a.get("metadata", {})
        resp = {}
        for m, r in raw.get(task, {}).get(it["id"], {}).items():
            g = grade(r["response"], a["answer"], it["choices"], canonical)
            resp[m] = {"response": r["response"], "model_id": r["model"], "predicted": g["predicted"],
                       "correct": g["correct"], "memory": g["memory_fallback"]}
        items.append({
            "id": it["id"], "group": it["group"], "title": it["title"].lstrip("# ").strip(),
            "context": it["context"], "table": {"columns": it["table"]["columns"], "rows": it["table"]["rows"]},
            "question": it["question"], "choices": it["choices"], "answer": a["answer"],
            "canonical": canonical, "subject": a.get("gene") or a.get("subject"),
            "anonymized": a.get("anonymized"), "assay": a.get("assay_target") or a.get("readout"),
            "swapped": [meta.get("swapped_from"), meta.get("swapped_to")] if meta.get("swapped_to") else None,
            "truth": meta.get("truth"), "real_names": meta.get("cell_lines"), "alias": meta.get("locus_alias"),
            "naive": a.get("naive_answer"), "pair": a.get("pair_id"), "responses": resp,
        })
    return items


def bio_items(raw):
    prompts = (TASKS / "bioacoustics" / "prompt.md").read_text(encoding="utf-8")
    systems = dict(re.findall(r"## (\w+)\n.*?```\n(.*?)\n```", prompts, flags=re.S))
    items = []
    for name in ("trackb_v0", "pilot_v0"):
        key = {r["case_id"]: r for r in csv.DictReader(open(TASKS / "bioacoustics" / name / "answer_key.csv", encoding="utf-8"))}
        for it in read_jsonl(TASKS / "bioacoustics" / name / "input.jsonl"):
            k = key[it["case_id"]]
            sub = it.get("task") or "pilot_" + it["case_id"][-1]
            truth, check = bio_truth(sub, k)
            resp = {}
            for m, r in raw.get("bioacoustics", {}).get(it["case_id"], {}).items():
                p = parse_json(r["response"])
                resp[m] = {"response": r["response"], "model_id": r["model"], "parsed": p or None,
                           "correct": check(p) if p else False}
            items.append({"id": it["case_id"], "group": sub, "set": name, "split": it.get("split"),
                          "system": systems.get(it["system_id"], ""), "prompt": it["prompt"],
                          "options": it.get("options"), "images": it["images"], "truth": truth, "responses": resp})
    return items


def bio_truth(sub, k):
    """The answer to show for one case, and a per-case check mirroring grader/rubric.md.
    The check returns True/False, or a 0-1 fraction for the stepped ID score."""
    f = lambda c: k.get(c) or ""
    if sub == "B1_hier":
        levels = [lv for lv in BIO_LEVELS if f(lv)]
        def step(p):
            n = 0
            for lv in levels:
                ok = _name(p.get(lv, "")) == _name(f(lv)) or (lv == "family" and f("family_alt") and _name(p.get(lv, "")) == _name(f("family_alt")))
                if not ok:
                    break
                n += 1
            return round(n / len(levels), 3) if levels else False
        return {lv: f(lv) for lv in BIO_LEVELS if f(lv)}, step
    if sub in ("B1_numeric", "B1_openset"):
        return {"species": f("species")}, lambda p: _name(p.get("species", "")) == _name(f("species"))
    if sub in ("B2_count_species", "B2_count_individuals"):
        fld = "n_species" if sub == "B2_count_species" else "n_individuals"
        def cnt(p):
            try:
                return float(p.get(fld)) == float(f("n"))
            except (TypeError, ValueError):
                return False
        return {fld: int(float(f("n")))}, cnt
    if sub == "B3_temperature":
        def tmp(p):
            try:
                return abs(float(p.get("temperature_c")) - float(f("temperature_c"))) <= 3
            except (TypeError, ValueError):
                return False
        return {"temperature_c": float(f("temperature_c"))}, tmp
    if sub == "B3_warmer":
        return {"warmer": f("warmer")}, lambda p: str(p.get("warmer", "")).strip().upper()[:1] == f("warmer")
    if sub.startswith("B5_region"):
        return {"region": f("region")}, lambda p: _name(p.get("region", "")).startswith(_name(f("region").split("(")[0]))
    if sub == "B6_abstain":
        present = f("insect_present").lower() == "true"
        t = {"insect_present": present}
        if present and f("group"):
            t["group"] = f("group")
        return t, lambda p: (str(p.get("insect_present", "")).lower() in ("true", "yes", "1")) == present
    if sub in ("pilot_A", "pilot_C"):
        return {"species": f("answer")}, lambda p: _letters(p.get("species", "")) == _letters(f("answer"))
    if sub == "pilot_B":
        def b(p):
            if "letter" in p:
                return str(p["letter"]).strip().upper()[:1] == f("answer_letter")
            return _letters(p.get("species", "")) == _letters(f("answer"))
        return {"species": f("answer"), "letter": f("answer_letter")}, b
    if sub == "pilot_D":
        def d(p):
            try:
                return abs(float(p.get("peak_khz")) - float(f("peak_khz"))) <= 2
            except (TypeError, ValueError):
                return False
        return {"peak_khz": round(float(f("peak_khz")), 2), "duration_s": round(float(f("dur_s")), 3)}, d
    return {}, lambda p: False


def micro_examples():
    want = {c: [] for c in MICRO_CLASSES}
    labels = {r["profile_id"]: r for r in csv.DictReader(open(TASKS / "microbiome" / "answer_key.tsv", encoding="utf-8"), delimiter="\t")}
    # spread the examples over studies: take the first profile of each new study per class
    seen = set()
    with gzip.open(TASKS / "microbiome" / "profiles.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            lab = labels[r["profile_id"]]
            c = lab["label"]
            if len(want[c]) >= MICRO_EXAMPLES_PER_CLASS or (c, lab["study_name"]) in seen:
                continue
            seen.add((c, lab["study_name"]))
            top = sorted(r["profile"].items(), key=lambda kv: -kv[1])[:MICRO_TOP_TAXA]
            want[c].append({"id": r["profile_id"], "label": c, "study": lab["study_name"], "n_species": len(r["profile"]),
                            "top": [[t.split("|")[-1].replace("s__", "").replace("_", " "), round(v, 3)] for t, v in top],
                            "phyla": phyla(r["profile"])})
            if all(len(v) >= MICRO_EXAMPLES_PER_CLASS for v in want.values()):
                break
    return [x for c in MICRO_CLASSES for x in want[c]]


def phyla(profile):
    s = {}
    for t, v in profile.items():
        m = re.search(r"p__([^|]+)", t)
        s[m.group(1) if m else "Other"] = s.get(m.group(1) if m else "Other", 0) + v
    return sorted([[k, round(v, 2)] for k, v in s.items()], key=lambda kv: -kv[1])[:6]


def comparison():
    rows = list(csv.DictReader(open(RESULTS / "comparison.csv", encoding="utf-8")))
    for r in rows:
        for c in ("value", "n", "correct", "unparsed"):
            r[c] = float(r[c]) if r[c] not in ("", None) else None
    return rows


def main():
    raw = raw_outputs()
    model_ids = {m: sorted({r["model"] for t in raw.values() for rs in t.values() for mm, r in rs.items() if mm == m}) for m in MODELS}
    micro = {}
    for m in MODELS:
        d = json.loads((RESULTS / m / "microbiome_stored_summary.json").read_text(encoding="utf-8"))
        micro[m] = {k: d[k] for k in ("per_class", "confusion", "balanced_accuracy", "macro_f1", "unparsed", "hit_token_limit")}
    composite = {}
    for m in MODELS:
        p = RESULTS / m / "bioacoustics_stored_composite.json"
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            composite[m] = {k: d[k] for k in ("composite_0_100", "category_weights", "items")}
    site = {
        "models": [{"key": m, "ids": model_ids[m]} for m in MODELS],
        "task_order": TASK_ORDER,
        "comparison": comparison(),
        "microbiome": {"models": micro, "examples": micro_examples(),
                       "prompt": (TASKS / "microbiome" / "prompt.md").read_text(encoding="utf-8").strip()},
        "bio_composite": composite,
        "items": {"epigenetics": choice_items("epigenetics", raw),
                  "cancer_dependency": choice_items("cancer_dependency", raw),
                  "bioacoustics": bio_items(raw)},
    }
    out = ROOT / "site" / "data" / "site.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(site, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
