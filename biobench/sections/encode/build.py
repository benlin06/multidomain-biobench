#!/usr/bin/env python3
"""Build the ENCODE section from garrettnlee/encode-bio-bench. Standard library only.

  python3 biobench/sections/encode/build.py              (downloads the pinned commit)
  python3 biobench/sections/encode/build.py --src FOLDER (uses a local checkout)
"""
import argparse, json, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = "garrettnlee/encode-bio-bench"
COMMIT = "f30226c287cd85de117c2c22ae3de403d48ee552"
INPUT_ASSAYS = ["H3K4me3", "H3K27ac", "H3K27me3", "H3K4me1", "H3K36me3", "DNase"]
# track in encode-bio-bench -> (group here, held-out assay key in the catalog)
TRACKS = {
    "conflict_control": ("named-control", "RNA"),
    "conflict_swapped": ("named-swapped", None),
    "hard_rna": ("anon-rna", "RNA"),
    "hard_wgbs": ("anon-wgbs", "WGBS"),
    "hard_polr2a": ("anon-polr2a", "POLR2A"),
}

def read(src, name):
    if src:
        return (Path(src) / name).read_text(encoding="utf-8")
    url = f"https://raw.githubusercontent.com/{REPO}/{COMMIT}/{name}"
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read().decode("utf-8")

def experiments(catalog, cells, assays):
    return "; ".join(f"{c} " + ",".join(catalog[c][a]["experiment"] for a in assays) for c in cells)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--src", help="local encode-bio-bench checkout (default: download)")
    a = p.parse_args()
    catalog = json.loads(read(a.src, "data/encode_catalog.json"))
    tasks = [json.loads(l) for l in read(a.src, "data/tasks.jsonl").splitlines() if l.strip()]
    out = []
    for t in tasks:
        group, held_out = TRACKS[t["track"]]
        cells = t["valid_choices"]
        # Drop the original answer-format instructions; the shared runner adds its own.
        question, tail = t["prompt"].split("\n\nChoose exactly one")
        assert tail.rstrip().endswith("ANSWER: <cell_line>"), t["task_id"]
        choices = dict(zip("ABCDE", cells))
        answer = next(k for k, v in choices.items() if v == t["answer"])
        source = f"ENCODE (encodeproject.org), GRCh38. Table: {experiments(catalog, cells, INPUT_ASSAYS)}. "
        if held_out:
            source += f"Answer: held-out {t['assay_target']}, {experiments(catalog, cells, [held_out])}. "
        else:
            m = t["metadata"]
            source += (f"Answer: counterfactual. The {m['swapped_from']} and {m['swapped_to']} rows were "
                       f"swapped on purpose, so the answer follows the table, not the real cell line. ")
        source += f"Task {t['task_id']} in {REPO}@{COMMIT[:7]}."
        out.append({"id": "encode-" + t["task_id"], "group": group, "question": question,
                    "choices": choices, "answer": answer, "source": source})
    (HERE / "items.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {len(out)} ENCODE questions")

if __name__ == "__main__":
    main()
