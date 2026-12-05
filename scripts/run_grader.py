#!/usr/bin/env python3
"""Grade every results/<model>/raw_outputs.jsonl, for all four tasks.

  python3 scripts/run_grader.py

Writes results/<model>/summary.json and results/comparison.csv (one row per model, task, subset
and measure). An answer that cannot be parsed counts as wrong.

- Epigenetics, cancer dependency, microbiome: accuracy, overall and per track or class.
- Bioacoustics (needs pandas; skipped without it): the measures of its two graders.
- A results/<model>/microbiome_stored_summary.json (scores of a run whose raw answers were not
  kept) is copied into both outputs and marked `stored`.
"""
import csv, importlib.util, json, subprocess, sys, tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "grader"))
from grade import grade  # noqa: E402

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


BIO_SETS = {"trackb_v0": "grade_bioacoustics_trackb.py", "pilot_v0": "grade_bioacoustics_pilot.py"}


def bio_case_ids():
    return {name: {json.loads(l)["case_id"] for l in
                   (TASKS / "bioacoustics" / name / "input.jsonl").read_text(encoding="utf-8").splitlines()}
            for name in BIO_SETS}


def grade_bioacoustics(path, case_ids):
    """{subset: {"n": cases, measure: value}} from the two bioacoustics graders."""
    rows = [r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if r["task"] == "bioacoustics"]
    out = {}
    for name, script in BIO_SETS.items():
        mine = [{"case_id": r["id"], "model": path.parent.name, "response": r["response"]}
                for r in rows if r["id"] in case_ids[name]]
        if not mine:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            responses, scores = Path(tmp) / "responses.jsonl", Path(tmp) / "scores.csv"
            responses.write_text("".join(json.dumps(r) + "\n" for r in mine), encoding="utf-8")
            subprocess.run([sys.executable, str(ROOT / "grader" / script), "--key",
                            str(TASKS / "bioacoustics" / name / "answer_key.csv"), "--responses", str(responses),
                            "--out", str(scores)], check=True, stdout=subprocess.DEVNULL)
            with open(scores, encoding="utf-8") as f:
                table = list(csv.DictReader(f))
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
                for measure, value in measures.items():
                    if measure != "n":
                        rows.append([model, "bioacoustics", subset, measure, value, measures["n"], "", "", "graded"])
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
