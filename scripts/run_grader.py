#!/usr/bin/env python3
"""Grade every stored answer for all four tasks.

  python3 scripts/run_grader.py

Epigenetics, cancer dependency, microbiome: grades results/<model>/raw_outputs.jsonl and writes
results/<model>/summary.json and results/comparison.csv. Accuracy is over
the items the model was asked; an answer that cannot be parsed counts as wrong.

Bioacoustics (needs pandas; skipped without it): has many measures instead of one accuracy, so its
two graders write score tables: results/bioacoustics/*_scores.csv for the stored runs, and
results/<model>/bioacoustics_<set>_scores.csv for bioacoustics answers in raw_outputs.jsonl.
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


def bio_grade(set_name, responses, out):
    key = TASKS / "bioacoustics" / set_name / "answer_key.csv"
    subprocess.run([sys.executable, str(ROOT / "grader" / BIO_SETS[set_name]), "--key", str(key),
                    "--responses", str(responses), "--out", str(out)], check=True, stdout=subprocess.DEVNULL)
    print(f"bioacoustics {set_name}: wrote {out.relative_to(ROOT)}")


def grade_bioacoustics():
    if importlib.util.find_spec("pandas") is None:
        print("bioacoustics: skipped, pandas is not installed")
        return
    stored = ROOT / "results" / "bioacoustics"
    for responses, set_name, out in [("trackb-v0__ALL.jsonl", "trackb_v0", "trackb-v0_full_scores.csv"),
                                     ("trackb-v0__subset100_ALL.jsonl", "trackb_v0", "trackb-v0_subset100_scores.csv"),
                                     ("pilot-v0__ALL.jsonl", "pilot_v0", "pilot-v0_full_scores.csv")]:
        if (stored / responses).exists():
            bio_grade(set_name, stored / responses, stored / out)
    ids = {name: {json.loads(l)["case_id"] for l in
                  (TASKS / "bioacoustics" / name / "input.jsonl").read_text(encoding="utf-8").splitlines()}
           for name in BIO_SETS}
    for path in sorted((ROOT / "results").glob("*/raw_outputs.jsonl")):
        rows = [r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if r["task"] == "bioacoustics"]
        for name in BIO_SETS:
            mine = [{"case_id": r["id"], "model": r["model"], "response": r["response"]} for r in rows if r["id"] in ids[name]]
            if mine:
                with tempfile.NamedTemporaryFile("w", suffix=".jsonl", encoding="utf-8") as f:
                    f.write("".join(json.dumps(r) + "\n" for r in mine))
                    f.flush()
                    bio_grade(name, Path(f.name), path.parent / f"bioacoustics_{name}_scores.csv")


def main():
    keys = load_keys()
    rows = []
    for path in sorted((ROOT / "results").glob("*/raw_outputs.jsonl")):
        summary = summarize(path, keys)
        (path.parent / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
        for task, groups in sorted(summary.items()):
            s = groups["all"]
            rows.append([path.parent.name, task, s["n"], s["correct"], s["unparsed"], s["accuracy"]])
    with open(ROOT / "results" / "comparison.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "task", "n", "correct", "unparsed", "accuracy"])
        w.writerows(rows)
    for r in rows:
        print(*r, sep="\t")
    print(f"{len(rows)} rows in results/comparison.csv")
    grade_bioacoustics()


if __name__ == "__main__":
    main()
