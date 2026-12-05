#!/usr/bin/env python3
"""Ask a model every task (all four) and save its raw answers. Standard library only.

  python3 scripts/run_tasks.py --check                      (validate tasks, no model call)
  python3 scripts/run_tasks.py --model NAME --base-url URL  (key in OPENAI_API_KEY)

Writes results/<model>/raw_outputs.jsonl; finished items are skipped on rerun.
Bioacoustics cases that need spectrogram images are skipped unless the images are in
tasks/bioacoustics/<set>/images/ (they are not in this repo), and need a model that accepts images.
"""
import argparse, base64, csv, gzip, json, os, random, re, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "tasks"


def render_table(t):
    row = lambda cells: "| " + " | ".join(cells) + " |"
    return "\n".join([row(t["columns"]), "|" + "|".join(t["align"]) + "|"] + [row(r) for r in t["rows"]])


def load_table_task(name):
    template = (TASKS / name / "prompt.md").read_text(encoding="utf-8").rstrip("\n")
    for it in json.loads((TASKS / name / "input.json").read_text(encoding="utf-8")):
        fields = {**it, "table": render_table(it["table"]), "choices": ", ".join(it["choices"])}
        yield {"task": name, "id": it["id"], "prompt": template.format(**fields)}


def load_microbiome(per_class, seed=0):
    """A fixed sample of `per_class` profiles per class (0 = all 16,802). The key is used only to sample."""
    d = TASKS / "microbiome"
    prompt = (d / "prompt.md").read_text(encoding="utf-8").strip()
    with open(d / "answer_key.tsv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    keep = None
    if per_class:
        keep, rng = set(), random.Random(seed)
        for label in sorted({r["label"] for r in rows}):
            ids = sorted(r["profile_id"] for r in rows if r["label"] == label)
            keep.update(rng.sample(ids, min(per_class, len(ids))))
    with gzip.open(d / "profiles.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if keep is None or p["profile_id"] in keep:
                yield {"task": "microbiome", "id": p["profile_id"],
                       "prompt": prompt + "\n\n" + json.dumps(p["profile"])}


def load_bioacoustics():
    """Both sets. `prompt.md` holds the system prompts: `## <system_id>` then a fenced block."""
    d = TASKS / "bioacoustics"
    text = (d / "prompt.md").read_text(encoding="utf-8")
    systems = {m.group(1): m.group(2) for m in re.finditer(r"^## (\S+)\n.*?```\n(.*?)\n```", text, re.S | re.M)}
    skipped = 0
    for set_dir in sorted(p for p in d.iterdir() if (p / "input.jsonl").exists()):
        for line in (set_dir / "input.jsonl").read_text(encoding="utf-8").splitlines():
            c = json.loads(line)
            images = [set_dir / "images" / n for n in c.get("images") or []]
            if not all(p.exists() for p in images):
                skipped += 1
                continue
            yield {"task": "bioacoustics", "id": c["case_id"], "prompt": c["prompt"],
                   "system": systems[c["system_id"]], "images": images}
    if skipped:
        print(f"bioacoustics: skipped {skipped} cases whose images are not in tasks/bioacoustics/<set>/images/")


def load(tasks, per_class):
    items = []
    for name in tasks:
        if name == "microbiome":
            items += load_microbiome(per_class)
        elif name == "bioacoustics":
            items += load_bioacoustics()
        else:
            items += load_table_task(name)
    return items


def messages(item):
    """One user message; with images, each is preceded by `Image k:` and the question comes last."""
    if not item.get("images"):
        content = item["prompt"]
    else:
        content = []
        for k, path in enumerate(item["images"], 1):
            data = base64.b64encode(path.read_bytes()).decode()
            content += [{"type": "text", "text": f"Image {k}:"},
                        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + data}}]
        content.append({"type": "text", "text": item["prompt"]})
    system = [{"role": "system", "content": item["system"]}] if item.get("system") else []
    return system + [{"role": "user", "content": content}]


def call(model, base_url, key, item, max_tokens):
    body = json.dumps({"model": model, "temperature": 0, "max_tokens": max_tokens,
                       "messages": messages(item)}).encode()
    error = ""
    for attempt in range(5):
        req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=body,
              headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return json.load(r)["choices"][0]["message"].get("content") or ""
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                sys.exit(f"Stopped: HTTP {e.code}. Check the model name, base URL and key.")
            error = f"HTTP {e.code}"
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            error = str(e)[:100]
        time.sleep(min(60, 10 * 2 ** attempt))
    raise RuntimeError(error)


def main():
    all_tasks = sorted(p.name for p in TASKS.iterdir() if p.is_dir())
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--base-url", default="https://api.openai.com/v1")
    ap.add_argument("--tasks", nargs="+", default=all_tasks, choices=all_tasks)
    ap.add_argument("--microbiome-per-class", type=int, default=50)
    ap.add_argument("--max-tokens", type=int, default=16000)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    items = load(args.tasks, args.microbiome_per_class)
    if args.check:
        for name in args.tasks:
            print(f"{name}: {sum(i['task'] == name for i in items)} items")
        return
    if not args.model:
        ap.error("--model is required")
    key = os.environ.get("OPENAI_API_KEY") or sys.exit("Set OPENAI_API_KEY first.")
    out = ROOT / "results" / args.model.replace("/", "_") / "raw_outputs.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        done = {(r["task"], r["id"]) for r in map(json.loads, out.read_text().splitlines())}
    todo = [i for i in items if (i["task"], i["id"]) not in done]
    print(f"{len(todo)} to run, {len(items) - len(todo)} already done")

    def one(it):
        try:
            return {"task": it["task"], "id": it["id"], "model": args.model,
                    "response": call(args.model, args.base_url, key, it, args.max_tokens)}
        except RuntimeError as e:
            print(f"  failed {it['task']}/{it['id']}: {e}")

    with ThreadPoolExecutor(args.workers) as pool, open(out, "a", encoding="utf-8") as f:
        for n, row in enumerate(pool.map(one, todo), 1):
            if row:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
            if n % 25 == 0:
                print(f"  {n}/{len(todo)}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
