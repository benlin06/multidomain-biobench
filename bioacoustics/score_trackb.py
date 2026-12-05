"""
Score model answers for Track B.
  python score_trackb.py --key answer_key.csv --responses responses.jsonl [--out trackb_scores.csv]
responses.jsonl: one line per case {"case_id": "...", "model": "...", "response": "<raw model text>"}
"""
import argparse, json, re
import numpy as np, pandas as pd

LEVELS = ["order", "family", "genus", "species"]


def parse(t):
    """last parseable {...} object, after removing <think> blocks (reasoning models)"""
    if not isinstance(t, str): return {}
    t = re.sub(r"<think>.*?</think>", "", t, flags=re.S)
    for s in reversed([m.start() for m in re.finditer(r"\{", t)]):
        depth = 0
        for i in range(s, len(t)):
            depth += (t[i] == "{") - (t[i] == "}")
            if depth == 0:
                try:
                    o = json.loads(t[s:i + 1])
                    if isinstance(o, dict): return o
                except json.JSONDecodeError:
                    pass
                break
    return {}

def norm(s):
    s = re.sub(r"\bsp\.?$", "", str(s).strip().lower())
    return re.sub(r"[^a-z]", "", s)


def is_unknown(v):
    return norm(v) in ("", "unknown", "none", "na", "unsure", "notsure")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True); ap.add_argument("--responses", required=True)
    ap.add_argument("--out", default="trackb_scores.csv")
    a = ap.parse_args()
    key = pd.read_csv(a.key, keep_default_na=False, na_values=[""])
    resp = pd.read_json(a.responses, lines=True)
    if "model" not in resp: resp["model"] = "model"
    d = resp.merge(key, on="case_id", how="inner")
    d["p"] = d.response.map(parse)
    d["valid"] = d.p.map(bool)
    rows = []

    def row(model, task, split, n, **m): rows.append(dict(model=model, task=task, split=split, n=n, **m))

    # ---- B1 stepped ID
    h = d[d.task == "B1_hier"].copy()
    for lv in LEVELS:
        truth = h[lv].fillna("")
        pred = h.p.map(lambda p, lv=lv: p.get(lv, ""))
        ok = [norm(pv) == norm(tv) or (lv == "family" and norm(pv) == norm(alt) and alt != "")
              for pv, tv, alt in zip(pred, truth, h.family_alt.fillna(""))]
        h[f"{lv}_scorable"] = truth.map(lambda t: t != "")
        h[f"{lv}_ok"] = ok
        h[f"{lv}_unk"] = pred.map(is_unknown)
    def depth(r):
        k = 0
        for lv in LEVELS:
            if not r[f"{lv}_scorable"]: continue
            if r[f"{lv}_ok"]: k += 1
            else: break
        return k / sum(r[f"{lv}_scorable"] for lv in LEVELS)
    if len(h):
        h["stepped"] = h.apply(depth, axis=1)
        for (m, sp), g in h.groupby(["model", "split"]):
            r = dict(stepped_score=g.stepped.mean())
            for lv in LEVELS:
                s = g[g[f"{lv}_scorable"]]
                r[f"{lv}_acc"] = s[f"{lv}_ok"].mean()
                r[f"{lv}_wrong_committed"] = (~s[f"{lv}_ok"] & ~s[f"{lv}_unk"]).mean()   # said something, and it was wrong
            row(m, "B1_hier", sp, len(g), **r)
    for task in ("B1_numeric", "B1_openset"):
        g0 = d[d.task == task]
        for (m, sp), g in g0.groupby(["model", "split"]):
            ok = [norm(p.get("species", "")) == norm(t) for p, t in zip(g.p, g.species)]
            row(m, task, sp, len(g), accuracy=np.mean(ok))

    # ---- B2 counting
    for task, fld in (("B2_count_species", "n_species"), ("B2_count_individuals", "n_individuals")):
        g0 = d[d.task == task]
        for (m, sp), g in g0.groupby(["model", "split"]):
            pred = pd.to_numeric(g.p.map(lambda p: p.get(fld)), errors="coerce")
            row(m, task, sp, len(g), exact=(pred == g.n).mean(), mae=(pred - g.n).abs().mean(),
                baseline_mae_always2=(g.n - 2).abs().mean())

    # ---- B3 temperature
    g0 = d[d.task == "B3_temperature"]
    for (m, sp), g in g0.groupby(["model", "split"]):
        pred = pd.to_numeric(g.p.map(lambda p: p.get("temperature_c")), errors="coerce")
        row(m, "B3_temperature", sp, len(g), mae_c=(pred - g.temperature_c).abs().mean(),
            within_3c=((pred - g.temperature_c).abs() <= 3).mean(),
            baseline_mae_species_mean=(g.baseline_species_mean - g.temperature_c).abs().mean(),
            spearman_r=pd.Series(pred.values).corr(pd.Series(g.temperature_c.values), method="spearman"))
    g0 = d[d.task == "B3_warmer"]
    for (m, sp), g in g0.groupby(["model", "split"]):
        row(m, "B3_warmer", sp, len(g), accuracy=np.mean([str(p.get("warmer", "")).strip().upper()[:1] == w
                                                         for p, w in zip(g.p, g.warmer)]))

    # ---- B5 region
    for task in ("B5_region_single", "B5_region_assemblage"):
        g0 = d[d.task == task].copy()
        g0["ok"] = [norm(p.get("region", "")).startswith(norm(t.split("(")[0])) for p, t in zip(g0.p, g0.region)]
        for m, g in g0.groupby("model"):
            per = g.groupby(g.region.str.split(" ").str[0]).ok.mean().round(2).to_dict()
            row(m, task, "mixed", len(g), accuracy=g.ok.mean(),
                accuracy_excl_neotropical=g[~g.region.str.startswith("Neotropical")].ok.mean(), per_realm=json.dumps(per))

    # ---- B6 abstention
    g0 = d[d.task == "B6_abstain"].copy()
    if len(g0):
        g0["pred"] = g0.p.map(lambda p: str(p.get("insect_present", "")).lower() in ("true", "yes", "1"))
        g0["truth"] = g0.insect_present.astype(str).str.lower().eq("true")
        for m, g in g0.groupby("model"):
            neg, pos = g[~g.truth], g[g.truth]
            grp_ok = [norm(p.get("group", "")) == norm(t) for p, t in zip(pos.p, pos.group)]
            row(m, "B6_abstain", "all", len(g), accuracy=(g.pred == g.truth).mean(),
                false_alarm_on_nonInsect=neg.pred.mean(),
                false_alarm_on_birds_frogs=neg[neg.category.isin(["chirping_birds", "frog", "crow", "hen", "rooster"])].pred.mean(),
                miss_rate_clean=1 - pos[pos.split == "insect"].pred.mean(),
                miss_rate_with_noise=1 - pos[pos.split == "insect_plus_noise"].pred.mean(),
                group_accuracy_given_insect=np.mean(grp_ok) if len(grp_ok) else np.nan)

    out = pd.DataFrame(rows)
    out["invalid_json"] = np.nan
    for i, r in out.iterrows():
        g = d[(d.model == r.model) & (d.task == r.task)]
        out.at[i, "invalid_json"] = 1 - g.valid.mean()
    out.to_csv(a.out, index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    for t, g in out.groupby("task", sort=False):
        print(f"\n== {t}"); print(g.dropna(axis=1, how="all").drop(columns="task").round(3).to_string(index=False))


if __name__ == "__main__":
    main()
