#!/usr/bin/env python3
"""Grade every results/<model>/raw_outputs.jsonl. Standard library only.

  python3 scripts/run_grader.py

Writes results/<model>/summary.json and results/comparison.csv.
Accuracy is over the items the model was asked; an answer that cannot be parsed counts as wrong.
"""
import csv, json, sys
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


if __name__ == "__main__":
    main()
