#!/usr/bin/env python3
"""Grade every results/<model>/raw_outputs.jsonl, for all four tasks.

  python3 scripts/run_grader.py

Writes results/<model>/summary.json and results/comparison.csv (one row per model, task, subset
and measure). An answer that cannot be parsed counts as wrong.

- Epigenetics, cancer dependency, microbiome: accuracy, overall and per track or class.
- Bioacoustics (needs pandas; skipped without it): one headline measure per sub-task in
  comparison.csv, every measure in summary.json.
- Two stored files per model are copied into both outputs and marked `stored`, because this
  script cannot rebuild them: microbiome_stored_summary.json (a run whose raw answers were not
  kept) and bioacoustics_stored_composite.json (the bioacoustics composite score).
- Combined score: the mean of a model's task scores on 0-100, each task weighted equally (1/4;
  1/3 for a model run on only three tasks). A task's score is its accuracy x 100; for
  bioacoustics, its composite.
"""
import csv, importlib.util, io, json, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "grader"))
from grade import grade, grade_bioacoustics_pilot, grade_bioacoustics_trackb  # noqa: E402

TASKS = ROOT / "tasks"


def load_keys():
    keys = {}
    for d in sorted(TASKS.iterdir()):
        if (d / "answer_key.json").exists():
            answers = json.loads((d / "answer_key.json").read_text(encoding="utf-8"))
            for it in json.loads((d / "input.json").read_text(encoding="utf-8")):
                a = answers[it["id"]]
                keys[d.name, it["id"]] = {"expected": a["answer"], "choices": it["choices"], "group": it["group"],
                                          "canonical": a.get("canonical_cell") or a.get("canonical_answer")}
        elif (d / "answer_key.tsv").exists():
            with open(d / "answer_key.tsv", encoding="utf-8") as f:
                for r in csv.DictReader(f, delimiter="\t"):
                    keys[d.name, r["profile_id"]] = {"expected": r["label"], "choices": None,
                                                     "group": r["label"], "canonical": None}
    return keys


def summarize(path, keys):
    stats = defaultdict(lambda: defaultdict(lambda: {"n": 0, "correct": 0, "unparsed": 0}))
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        k = keys.get((r["task"], r["id"]))
        if k is None:
            continue
        g = grade(r["response"], k["expected"], k["choices"], k["canonical"])
        for group in ("all", k["group"]):
            s = stats[r["task"]][group]
            s["n"] += 1
            s["correct"] += g["correct"]
            s["unparsed"] += not g["parsed"]
    for groups in stats.values():
        for s in groups.values():
            s["accuracy"] = round(s["correct"] / s["n"], 4)
    return {task: dict(groups) for task, groups in stats.items()}


BIO_SETS = {"trackb_v0": grade_bioacoustics_trackb, "pilot_v0": grade_bioacoustics_pilot}


# comparison.csv gets one headline measure per bioacoustics sub-task (the first of these it has);
# every measure is in results/<model>/summary.json.
BIO_HEADLINE = ["stepped_score", "accuracy", "exact", "within_3c", "peak_within_2khz"]


def bio_case_ids():
    return {name: {json.loads(l)["case_id"] for l in
                   (TASKS / "bioacoustics" / name / "input.jsonl").read_text(encoding="utf-8").splitlines()}
            for name in BIO_SETS}


def grade_bioacoustics(path, case_ids):
    """{subset: {"n": cases, measure: value}} for the bioacoustics answers in one raw_outputs.jsonl."""
    rows = [r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if r["task"] == "bioacoustics"]
    out = {}
    for name, grade_set in BIO_SETS.items():
        mine = [{"case_id": r["id"], "model": path.parent.name, "response": r["response"]}
                for r in rows if r["id"] in case_ids[name]]
        if not mine:
            continue
        scores = grade_set(TASKS / "bioacoustics" / name / "answer_key.csv", mine)
        table = list(csv.DictReader(io.StringIO(scores.to_csv(index=False))))
        for r in table:
            subset = f"{r['task']}/{r['split']}" if "task" in r else f"pilot_{r['format']}"
            measures = {"n": int(r["n"])}
            for k, v in r.items():
                if k in ("model", "task", "split", "format", "n") or v == "":
                    continue
                if k == "per_realm":
                    measures.update({f"accuracy_{realm}": acc for realm, acc in json.loads(v).items()})
                else:
                    measures[k] = round(float(v), 4)
            out[subset] = measures
    return out


def combined_parts(rows, model):
    """Each task's score on 0-100: accuracy x 100, or the bioacoustics composite."""
    parts = {}
    for m, task, subset, measure, value, *_ in rows:
        if m == model and (subset, measure) == ("all", "accuracy"):
            parts[task] = round(value * 100, 1)
        elif m == model and measure == "composite_0_100":
            parts[task] = value
    return parts


def main():
    keys = load_keys()
    have_pandas = importlib.util.find_spec("pandas") is not None
    if not have_pandas:
        print("bioacoustics: skipped, pandas is not installed")
    case_ids = bio_case_ids()
    rows = []
    for path in sorted((ROOT / "results").glob("*/raw_outputs.jsonl")):
        model = path.parent.name
        summary = summarize(path, keys)
        for task, groups in sorted(summary.items()):
            for subset, s in groups.items():
                rows.append([model, task, subset, "accuracy", s["accuracy"], s["n"], s["correct"], s["unparsed"], "graded"])
        stored = path.parent / "microbiome_stored_summary.json"
        if stored.exists() and "microbiome" not in summary:
            m = json.loads(stored.read_text(encoding="utf-8"))
            summary["microbiome"] = {"stored": True, **m}
            n = m["n_profiles"]
            rows.append([model, "microbiome", "all", "accuracy", m["overall_accuracy"], n,
                         round(m["overall_accuracy"] * n), m["unparsed"], "stored"])
            for label, c in m["per_class"].items():
                rows.append([model, "microbiome", label, "accuracy", c["accuracy"], c["n"],
                             round(c["accuracy"] * c["n"]), "", "stored"])
        if have_pandas:
            bio = grade_bioacoustics(path, case_ids)
            if bio:
                summary["bioacoustics"] = bio
            for subset, measures in bio.items():
                measure = next(m for m in BIO_HEADLINE if m in measures)
                rows.append([model, "bioacoustics", subset, measure, measures[measure], measures["n"], "", "", "graded"])
        stored = path.parent / "bioacoustics_stored_composite.json"
        if stored.exists():
            c = json.loads(stored.read_text(encoding="utf-8"))
            summary.setdefault("bioacoustics", {})["composite"] = {"stored": True, **c}
            rows.append([model, "bioacoustics", "composite", "composite_0_100", c["composite_0_100"], "", "", "", "stored"])
        parts = combined_parts(rows, model)
        if parts:
            summary["combined"] = {"equal_weight_0_100": round(sum(parts.values()) / len(parts), 1),
                                   "n_tasks": len(parts), "tasks_0_100": parts}
            rows.append([model, "combined", f"{len(parts)} of 4 tasks", "equal_weight_0_100",
                         summary["combined"]["equal_weight_0_100"], len(parts), "", "", "derived"])
        (path.parent / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    with open(ROOT / "results" / "comparison.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "task", "subset", "measure", "value", "n", "correct", "unparsed", "source"])
        w.writerows(rows)
    for model in sorted({r[0] for r in rows}):
        print(model, *sorted({r[1] for r in rows if r[0] == model}), sep="\t")
    print(f"{len(rows)} rows in results/comparison.csv")


if __name__ == "__main__":
    main()
