"""
Copies the InsectSet459 recordings that Track B uses into
  Spectrogram Benchmark\\staging\\insectset459\\
Your set-builder made every file in pool\\ and test\\ a hard link, and Claude's file bridge refuses
to read hard-linked files. A plain copy breaks the link; your originals are not touched.

Run from Command Prompt inside the Spectrogram Benchmark folder:
    python copy_for_benchmark.py
"""
import csv, os, shutil
here = os.path.dirname(os.path.abspath(__file__))
dst = os.path.join(here, "staging", "insectset459")
os.makedirs(dst, exist_ok=True)
esc_src = os.path.join(os.path.dirname(here), "InsectSet459 Test", "raw", "ESC-50-master", "audio")
n = miss = 0
with open(os.path.join(here, "trackb_insectset459_files.csv"), newline="", encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        if os.path.exists(r["path"]):
            shutil.copyfile(r["path"], os.path.join(dst, r["file_name"]))  # copyfile = new file, no link
            n += 1
        else:
            print("missing:", r["path"]); miss += 1
print(f"copied {n} files, {miss} missing -> {dst}")
