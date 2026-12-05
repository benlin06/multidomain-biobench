"""
Turn a downloaded Valkyrie run into responses.jsonl, so the full scorers (per-split, per-level, baselines,
confusion matrices) can be run on it.

  valk run download RUN_ID --output run-RUN_ID
  python valkyrie\\collect_valkyrie.py run-RUN_ID --set trackb-v0 --model-label "qwen3.8-max-vl"
  python score_trackb.py --key trackb_v0\\answer_key.csv --responses results\\trackb-v0__qwen3.8-max-vl.jsonl
(for pilot-v0:  python pilot_v0\\score.py --key pilot_v0\\answer_key.csv --responses results\\pilot-v0__<label>.jsonl)

Finds every response.txt the agent saved (in agent_output.zip or as an artifact), works out which task it
belongs to from the folder names, and maps the task folder back to the benchmark case_id.
"""
import argparse, csv, io, json, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", help="folder made by `valk run download RUN_ID --output ...`")
    ap.add_argument("--set", required=True, choices=["trackb-v0", "pilot-v0"])
    ap.add_argument("--model-label", required=True, help="name for this model in the score tables")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    idx = {r["task_folder"]: r["case_id"] for r in csv.DictReader(open(HERE / "datasets" / f"{a.set}_task_index.csv", encoding="utf-8"))}
    run = Path(a.run_dir)
    found = {}

    def task_of(parts):
        for p in reversed(parts):
            if p in idx: return p
            for t in idx:                          # folder names may carry a prefix or suffix
                if t in p: return t
        return None

    for f in run.rglob("*"):
        if f.is_file() and f.name == "response.txt":
            t = task_of(f.relative_to(run).parts)
            if t: found[t] = f.read_text(encoding="utf-8", errors="replace")
        elif f.is_file() and f.suffix == ".zip":
            t = task_of(f.relative_to(run).parts)
            with zipfile.ZipFile(f) as z:
                for n in z.namelist():
                    if n.endswith("response.txt"):
                        tt = t or task_of(tuple(Path(n).parts))
                        if tt and tt not in found:
                            found[tt] = z.read(n).decode("utf-8", errors="replace")
    out = Path(a.out or HERE.parent / "results" / f"{a.set}__{a.model_label}.jsonl")
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        for t, text in sorted(found.items()):
            fh.write(json.dumps({"case_id": idx[t], "model": a.model_label, "response": text}, ensure_ascii=False) + "\n")
    print(f"{len(found)} of {len(idx)} tasks have an answer -> {out}")
    if len(found) < len(idx):
        print("missing tasks failed or were not run; the scorers count only the answered ones, so check `valk run show`")


if __name__ == "__main__":
    main()
