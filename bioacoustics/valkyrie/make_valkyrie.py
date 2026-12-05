"""
Turn trackb_v0 and pilot_v0 into Valkyrie (Harbor-format) datasets.

One task folder per test case:
  <task>/task.toml            python:3.12-slim image, workdir /app, time limits, case metadata
  <task>/instruction.md       the prompt the agent sees (+ where the images are, + where to write the answer)
  <task>/workdir/images/      image_1.png, image_2.png, ... in the order the prompt refers to them
  <task>/tests/test.sh        runs grade.py -> /logs/verifier/reward.txt (0-1)
  <task>/tests/grade.py       shared grader
  <task>/tests/expected.json  the answer (only uploaded at grading time, never visible to the agent)
plus metric.py (mean reward) and task_index.csv (task folder <-> case_id) in each dataset folder.

Run from the Spectrogram Benchmark folder (after unpack_images.py):
  python valkyrie\\make_valkyrie.py
Output: valkyrie\\datasets\\trackb-v0 and valkyrie\\datasets\\pilot-v0
"""
import argparse, base64, csv, json, math, shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent           # .../Spectrogram Benchmark/valkyrie
BENCH = HERE.parent

TASK_TOML = """schema_version = "1.4"

[metadata]
case_id = "{case_id}"
task_type = "{task}"
split = "{split}"
source_set = "{set_name}"

[verifier]
timeout_sec = 120.0

[agent]
timeout_sec = 900.0

[environment]
build_timeout_sec = 600.0
docker_image = "python:3.12-slim"
workdir = "/app"
cpus = 1
memory_mb = 2048
"""

TEST_SH = """#!/bin/bash
mkdir -p /logs/verifier
python3 /tests/grade.py || echo 0 > /logs/verifier/reward.txt
"""

METRIC = '''# /// script
# dependencies = []
# ///
"""Dataset score = mean task reward (a missing reward counts as 0)."""
import argparse, json
from pathlib import Path


def main(input_path, output_path):
    rewards = []
    for line in input_path.read_text().splitlines():
        r = json.loads(line)
        rewards.extend([0] if r is None else list(r.values()))
    output_path.write_text(json.dumps({"mean": sum(rewards) / len(rewards) if rewards else 0}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-i", "--input-path", type=Path, required=True)
    ap.add_argument("-o", "--output-path", type=Path, required=True)
    a = ap.parse_args()
    main(a.input_path, a.output_path)
'''


def clean(v):
    if v is None: return None
    if isinstance(v, float) and math.isnan(v): return None
    if isinstance(v, str):
        if v == "": return None
        low = v.lower()
        if low in ("true", "false"): return low == "true"
        try:
            f = float(v)
            return int(f) if f.is_integer() and "." not in v else f
        except ValueError:
            return v
    return v


def shrink_images(set_dir, cache):
    """256-colour PNGs: about a third of the size, visually the same. Needs Pillow; without it, originals are used."""
    try:
        from PIL import Image
    except ImportError:
        print("  (Pillow not installed: copying full-size images; pip install pillow makes the dataset ~3x smaller)")
        return set_dir / "images"
    cache.mkdir(parents=True, exist_ok=True)
    for p in (set_dir / "images").glob("*.png"):
        q = cache / p.name
        if not q.exists():
            Image.open(p).convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT).save(q, optimize=True)
    return cache


EMBED_HEAD = "## Embedded images (base64 PNG, read by spectro-agent)"


def build(set_dir, out_dir, set_name, embed=False):
    cases = [json.loads(l) for l in open(set_dir / "test_cases.jsonl", encoding="utf-8")]
    with open(set_dir / "answer_key.csv", newline="", encoding="utf-8") as fh:
        key = {r["case_id"]: r for r in csv.DictReader(fh)}
    missing = [n for c in cases for n in (c.get("images") or []) if not (set_dir / "images" / n).exists()]
    if missing:
        raise SystemExit(f"{set_name}: {len(set(missing))} images are missing from {set_dir / 'images'}. "
                         "Run `python unpack_images.py` first (it unpacks images_part01-10.zip).")
    if out_dir.exists(): shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    grade = (HERE / "grade.py").read_text(encoding="utf-8")
    img_src = shrink_images(set_dir, HERE / "datasets" / f".imgcache-{set_name}")
    index = []
    for c in cases:
        task = c.get("task") or c.get("format")
        folder = c["case_id"].lower().replace("_", "-")
        t = out_dir / folder
        (t / "tests").mkdir(parents=True)
        imgs = c.get("images") or []
        embedded = ""
        if embed:      # images travel inside instruction.md, for CLIs that do not store workdir/
            if imgs:
                embedded = "\n\n" + EMBED_HEAD + "\n\n" + "\n".join(
                    f"<<<IMAGE image_{i}.png\n{base64.b64encode((img_src / name).read_bytes()).decode()}\n>>>"
                    for i, name in enumerate(imgs, 1)) + "\n"
        elif imgs:
            (t / "workdir" / "images").mkdir(parents=True)
            for i, name in enumerate(imgs, 1):
                shutil.copyfile(img_src / name, t / "workdir" / "images" / f"image_{i}.png")
        else:
            (t / "workdir").mkdir()
            (t / "workdir" / "README.txt").write_text("This task has no images.\n")
        if not imgs:
            listing = "This task has no images; answer from the text alone."
        elif embed:
            listing = "\n".join(f"- Image {i}: embedded at the end of this file as base64 PNG (image_{i}.png)" for i in range(1, len(imgs) + 1))
        else:
            listing = "\n".join(f"- Image {i}: `images/image_{i}.png`" for i in range(1, len(imgs) + 1))
        instr = (f"{c.get('system') or ''}\n\n{c['prompt']}\n\n"
                 f"Files for this task (in the working directory, /app):\n{listing}\n\n"
                 "## Output instructions\n\nWrite only your final JSON answer, in exactly the format requested above, "
                 "to the file `/app/answer.json`. Do not write anything else to that file.\n" + embedded)
        (t / "instruction.md").write_text(instr, encoding="utf-8")
        (t / "task.toml").write_text(TASK_TOML.format(case_id=c["case_id"], task=task, split=c.get("split", "pilot"),
                                                       set_name=set_name), encoding="utf-8")
        exp = {k: clean(v) for k, v in key[c["case_id"]].items()}
        exp.update(case_id=c["case_id"], task=task)
        if task == "D_measure" and exp.get("dur_s") is None:
            raise ValueError("pilot D case without dur_s: " + c["case_id"])
        (t / "tests" / "expected.json").write_text(json.dumps(exp, indent=1), encoding="utf-8")
        (t / "tests" / "grade.py").write_text(grade, encoding="utf-8")
        with open(t / "tests" / "test.sh", "w", newline="\n") as fh:   # LF endings even when built on Windows
            fh.write(TEST_SH)
        index.append(dict(task_folder=folder, case_id=c["case_id"], task=task, split=c.get("split", "pilot"), n_images=len(imgs)))
    (out_dir / "metric.py").write_text(METRIC, encoding="utf-8")
    with open(HERE / "datasets" / f"{set_name}_task_index.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(index[0])); w.writeheader(); w.writerows(index)
    print(f"{set_name}: {len(index)} tasks -> {out_dir}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", default=str(BENCH), help="the Spectrogram Benchmark folder")
    ap.add_argument("--sets", default="trackb_v0,pilot_v0")
    ap.add_argument("--embed-images", action="store_true",
                    help="put the images inside instruction.md instead of workdir/ (for CLIs that drop workdir/)")
    a = ap.parse_args()
    bench = Path(a.bench)
    (HERE / "datasets").mkdir(exist_ok=True)
    for s in a.sets.split(","):
        build(bench / s, HERE / "datasets" / s.replace("_", "-"), s.replace("_", "-"), embed=a.embed_images)


if __name__ == "__main__":
    main()
