#!/usr/bin/env python3
"""Can a model predict which of two cancer cell lines depends more on a gene,
or is more sensitive to a drug? Answers come from DepMap measurements.

  python3 depmap/run_depmap.py build --data ~/Downloads
  python3 depmap/run_depmap.py run --model NAME --base-url URL
Needs pandas for 'build' only.
"""
import argparse, json, math, os, random, re, sys, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 0

def newest(folder, *patterns):
    for pat in patterns:
        found = sorted(folder.glob(pat), key=lambda p: p.stat().st_mtime)
        if found:
            return found[-1]
    return None

def pairs(matrix, features, section, models, n, rng, low_q):
    """matrix: cell lines x features, lower value = more dependent / sensitive."""
    items = []
    for feat in features:
        if len(items) == n:
            break
        s = matrix[feat].dropna()
        s = s[s.index.isin(models.index)]
        if len(s) < 100:
            continue
        low = s[s <= s.quantile(low_q)]
        high = s[s >= s.quantile(0.5)]
        hit = rng.choice(sorted(low.index))
        other = rng.choice(sorted(high.index))
        if s[other] - s[hit] < 0.5 or models.loc[hit, "name"] == models.loc[other, "name"]:
            continue
        a, b = (hit, other) if rng.random() < 0.5 else (other, hit)
        items.append({"id": f"{section}-{len(items)+1:03d}", "section": section,
                      "feature": str(feat), "A": models.loc[a].to_dict(),
                      "B": models.loc[b].to_dict(), "answer": "A" if a == hit else "B",
                      "value_A": round(float(s[a]), 3), "value_B": round(float(s[b]), 3)})
    return items

def build(folder, n_genes, n_drugs):
    import pandas as pd
    rng = random.Random(SEED)
    model_file = newest(folder, "Model*.csv")
    effect_file = newest(folder, "CRISPRGeneEffect*.csv")
    if not model_file or not effect_file:
        sys.exit(f"Need Model.csv and CRISPRGeneEffect.csv in {folder}")
    m = pd.read_csv(model_file)
    name = "StrippedCellLineName" if "StrippedCellLineName" in m else "CellLineName"
    models = m.set_index("ModelID")[[name, "OncotreeLineage", "OncotreePrimaryDisease"]].dropna()
    models.columns = ["name", "lineage", "disease"]

    effect = pd.read_csv(effect_file, index_col=0)
    effect.columns = [re.sub(r" \(\d+\)$", "", c) for c in effect.columns]
    frac = (effect < -0.5).mean()
    # selective genes: needed by some lines but not most
    chosen = effect.loc[:, (frac > 0.05) & (frac < 0.4)].var().sort_values(ascending=False)
    pool = list(chosen.index[:300])
    rng.shuffle(pool)
    items = pairs(effect, pool, "crispr", models, n_genes, rng, 0.05)
    sources = [effect_file.name, model_file.name]

    drug_file = newest(folder, "*Repurposing*Primary*Data*Matrix*.csv",
                       "*Repurposing*Matrix*.csv", "*primary*logfold*.csv")
    info_file = newest(folder, "*Repurposing*Compound*List*.csv",
                       "*Repurposing*Treatment*Info*.csv", "*primary*treatment*info*.csv")
    if drug_file and info_file:
        d = pd.read_csv(drug_file, index_col=0, low_memory=False)
        if not str(d.index[0]).startswith("ACH-"):
            d = d.T
        d = d.apply(pd.to_numeric, errors="coerce")
        info = pd.read_csv(info_file)
        cols = {c.lower().replace(".", "").replace("_", ""): c for c in info.columns}
        idc = next((cols[k] for k in ("sampleid", "broadid", "ids", "columnname", "compoundid") if k in cols), info.columns[0])
        nc = next((cols[k] for k in ("drugname", "name", "compoundname") if k in cols), None)
        lookup = {}
        if nc:
            for key in [idc] + [c for c in info.columns if c != idc and "id" in c.lower()]:
                lookup.update({str(k): str(v) for k, v in zip(info[key], info[nc]) if str(v) != "nan"})
        named = [c for c in d.columns if str(c) in lookup]
        if named:
            top = list(d[named].var().sort_values(ascending=False).index[:200])
            rng.shuffle(top)
            drug_items = pairs(d, top, "drug", models, n_drugs, rng, 0.05)
            for it in drug_items:
                it["feature"] = lookup[it["feature"]]
            items += drug_items
            sources += [drug_file.name, info_file.name]
        else:
            print("WARNING: could not match drug names; drug section skipped.")
    else:
        print("WARNING: drug files not found; building CRISPR questions only.")
    (HERE / "items.json").write_text(json.dumps({"seed": SEED, "sources": sources, "items": items}, indent=1))
    for s in ("crispr", "drug"):
        print(f"{s}: {sum(i['section'] == s for i in items)} questions")

def prompt(it):
    line = lambda c: f"{c['name']} ({c['lineage']}; {c['disease']})"
    if it["section"] == "crispr":
        q = f"In a genome-wide CRISPR knockout screen, which cell line depends MORE on the gene {it['feature']} for survival and growth?"
    else:
        q = f"In a pooled drug viability screen, which cell line is MORE sensitive to the compound {it['feature']}?"
    return (f"{q}\n\nA: {line(it['A'])}\nB: {line(it['B'])}\n\n"
            'You must pick one. Reply with only this JSON: {"answer": "A" or "B"}')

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

def wilson(k, n):
    z, p = 1.96, k / n
    mid = (p + z*z/(2*n)) / (1 + z*z/n)
    half = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n)
    return mid - half, mid + half

def report(items, rows):
    got = {r["id"]: r["answer"] for r in rows}
    out = ["Chance = 50%. Unreadable or failed questions are excluded.", "",
           "| Section | Answered | Correct | Accuracy | 95% interval |", "|---|---|---|---|---|"]
    for s in ("crispr", "drug"):
        done = [i for i in items if i["section"] == s and got.get(i["id"])]
        if done:
            n, k = len(done), sum(got[i["id"]] == i["answer"] for i in done)
            lo, hi = wilson(k, n)
            out.append(f"| {s} | {n} | {k} | {k/n:.0%} | {lo:.0%} to {hi:.0%} |")
    return "\n".join(out)

def run(model, base_url, fake):
    items = json.loads((HERE / "items.json").read_text())["items"]
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not fake and not (key and base_url):
        sys.exit("Need --base-url and OPENAI_API_KEY.")
    folder = HERE / "results" / (("FAKE-" if fake else "") + re.sub(r"[^A-Za-z0-9._-]", "-", model))
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / "responses.jsonl"
    rows = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
    done = {r["id"] for r in rows}
    todo = [i for i in items if i["id"] not in done]
    random.Random(SEED).shuffle(todo)
    fails = 0
    for n, it in enumerate(todo, 1):
        try:
            reply = random.choice(['{"answer":"A"}', '{"answer":"B"}']) if fake else call(model, base_url, key, prompt(it))
        except (RuntimeError, KeyError) as e:
            print(f"{n}/{len(todo)} failed: {str(e)[:100]}")
            fails += 1
            if fails >= 3:
                print("Three failures in a row. Stopping.")
                break
            continue
        fails = 0
        found = re.findall(r'"answer"\s*:\s*"([AB])"', reply)
        row = {"id": it["id"], "model": model, "answer": found[-1] if found else None, "reply": reply}
        rows.append(row)
        with log.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(f"{n}/{len(todo)} done", flush=True)
        if not fake:
            time.sleep(4)
    text = ("FAKE - NOT RESULTS\n" if fake else "") + report(items, rows)
    (folder / "summary.md").write_text(text + "\n")
    print("\n" + text)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["build", "run"])
    p.add_argument("--data", default="~/Downloads")
    p.add_argument("--genes", type=int, default=60)
    p.add_argument("--drugs", type=int, default=30)
    p.add_argument("--model")
    p.add_argument("--base-url")
    p.add_argument("--fake", action="store_true")
    a = p.parse_args()
    if a.command == "build":
        build(Path(a.data).expanduser(), a.genes, a.drugs)
    else:
        if not a.model:
            sys.exit("Need --model.")
        run(a.model, a.base_url, a.fake)
