#!/usr/bin/env python3
"""One runner for every section. Standard library only.

  python3 biobench/run.py --check
  python3 biobench/run.py --model NAME --base-url URL   (key in OPENAI_API_KEY)
Reads biobench/sections/<section>/items.json. The 'example' section is skipped.
"""
import argparse, hashlib, json, os, random, re, sys, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent

def load():
    items, errors, seen = [], [], set()
    for path in sorted(HERE.glob("sections/*/items.json")):
        section = path.parent.name
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as e:
            errors.append(f"{section}: not valid JSON ({e})")
            continue
        for n, it in enumerate(data, 1):
            where = f"{section} item {n}"
            missing = [k for k in ("id", "question", "choices", "answer", "source") if not it.get(k)]
            if missing:
                errors.append(f"{where}: missing {', '.join(missing)}")
                continue
            ch = it["choices"]
            if not isinstance(ch, dict) or not 2 <= len(ch) <= 5 or set(ch) != set("ABCDE"[:len(ch)]):
                errors.append(f"{where}: choices must be A,B (up to E)")
            elif it["answer"] not in ch:
                errors.append(f"{where}: answer is not one of the choices")
            elif it["id"] in seen:
                errors.append(f"{where}: duplicate id {it['id']}")
            else:
                seen.add(it["id"])
                if section != "example":
                    items.append({**it, "section": section})
    return items, errors

def prompt(it):
    opts = "\n".join(f"{k}: {v}" for k, v in sorted(it["choices"].items()))
    return f"{it['question']}\n\n{opts}\n\nYou must pick one. Reply with only this JSON: {{\"answer\": \"<letter>\"}}"

def digest(it):
    return hashlib.sha1(prompt(it).encode()).hexdigest()[:12]

def call(model, base_url, key, text):
    body = json.dumps({"model": model, "temperature": 0, "max_tokens": 16000,
                       "messages": [{"role": "user", "content": text}]}).encode()
    for attempt in range(5):
        req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=body,
              headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return json.load(r)["choices"][0]["message"].get("content") or ""
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace").replace(key, "[key]")
            msg = " ".join(re.sub(r"w[ks]-[A-Za-z0-9]+", "[token]", msg).split())[:150]
            if e.code in (401, 403, 404):
                sys.exit(f"Stopped: HTTP {e.code}: {msg}")
            error = f"HTTP {e.code}: {msg}"
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            error = str(e)
        wait = min(60, 10 * 2 ** attempt)
        print(f"  {error[:100]} - retrying in {wait}s", flush=True)
        time.sleep(wait)
    raise RuntimeError(error)

def report(items, rows):
    got = {(r["id"], r["digest"]): r["answer"] for r in rows}
    out = ["| Section | Questions | Answered | Correct | Accuracy | Chance |", "|---|---|---|---|---|---|"]
    accs = []
    def row(name, all_s):
        done = [i for i in all_s if got.get((i["id"], digest(i)))]
        if not done:
            out.append(f"| {name} | {len(all_s)} | 0 | - | - | - |")
            return None
        k = sum(got[i["id"], digest(i)] == i["answer"] for i in done)
        chance = sum(1 / len(i["choices"]) for i in done) / len(done)
        out.append(f"| {name} | {len(all_s)} | {len(done)} | {k} | {k/len(done):.0%} | {chance:.0%} |")
        return k / len(done)
    for s in sorted({i["section"] for i in items}):
        all_s = [i for i in items if i["section"] == s]
        acc = row(s, all_s)
        if acc is not None:
            accs.append(acc)
        for g in sorted({i["group"] for i in all_s if i.get("group")}):
            row(f"{s} / {g}", [i for i in all_s if i.get("group") == g])
    if accs:
        out.append(f"\nMean of section accuracies: {sum(accs)/len(accs):.0%} ({len(accs)} sections)")
    out.append("Failed or unreadable answers are excluded. Small sections are pilots.")
    return "\n".join(out)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    p.add_argument("--model")
    p.add_argument("--base-url")
    p.add_argument("--fake", action="store_true")
    a = p.parse_args()
    items, errors = load()
    for e in errors:
        print("ERROR:", e)
    counts = {s: sum(i["section"] == s for i in items) for s in sorted({i["section"] for i in items})}
    print("Questions per section:", counts or "none yet")
    if errors:
        sys.exit(1)
    if a.check:
        return
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not a.model or (not a.fake and not (key and a.base_url)):
        sys.exit("Need --model, --base-url and OPENAI_API_KEY.")
    folder = HERE / "results" / (("FAKE-" if a.fake else "") + re.sub(r"[^A-Za-z0-9._-]", "-", a.model))
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / "responses.jsonl"
    rows = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
    done = {(r["id"], r["digest"]) for r in rows}
    todo = [i for i in items if (i["id"], digest(i)) not in done]
    random.Random(0).shuffle(todo)
    fails = 0
    for n, it in enumerate(todo, 1):
        try:
            if a.fake:
                reply = json.dumps({"answer": random.choice(sorted(it["choices"]))})
            else:
                reply = call(a.model, a.base_url, key, prompt(it))
        except (RuntimeError, KeyError) as e:
            print(f"{n}/{len(todo)} failed: {str(e)[:100]}")
            fails += 1
            if fails >= 3:
                print("Three failures in a row. Stopping; rerun to resume.")
                break
            continue
        fails = 0
        found = re.findall(r'"answer"\s*:\s*"([A-E])"', reply)
        answer = found[-1] if found and found[-1] in it["choices"] else None
        row = {"id": it["id"], "digest": digest(it), "model": a.model, "answer": answer, "reply": reply}
        rows.append(row)
        with log.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(f"{n}/{len(todo)} done", flush=True)
        if not a.fake:
            time.sleep(4)
    text = ("FAKE - NOT RESULTS\n" if a.fake else "") + report(items, rows)
    (folder / "summary.md").write_text(text + "\n")
    print("\n" + text)

if __name__ == "__main__":
    main()
