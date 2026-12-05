"""
Spectrogram Benchmark composite score (0-100) - one number per model, built from a fixed rubric.

Every item is turned into a SKILL score between 0 and 1:
    accuracy-type items:  skill = (model - baseline) / (1 - baseline)
    error-type items:     skill = 1 - model_error / baseline_error
then clipped to [0, 1]. 0 = no better than the item's baseline (chance or a naive guess), 1 = perfect.
A model that is WORSE than the baseline gets 0 on that item (the raw value is still reported).
Failed or empty answers count as wrong. Accuracy items already score them 0; for error items (MAE), whose
scorer can only average the answers it got, the skill is multiplied by the share of tasks answered.

Items are averaged within each of four categories, and the categories are weighted:
    Identification ................ 35
    Reference matching & measuring  20
    Ecological inference .......... 30
    Abstention & reliability ...... 15

Run from the Spectrogram Benchmark folder after `compare_models.py score`:
    python valkyrie\\composite_score.py
    python valkyrie\\composite_score.py --test      (uses the *_test score tables, e.g. the Inkling subset)
Writes comparison\\composite.csv (one row per model x item) and prints the summary.
"""
import argparse, json
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent

# category, item, source, metric, kind ('acc' or 'err'), baseline (number, or a column name for err items)
RUBRIC = [
    ("Identification", "Stepped ID, Panama (held-out)", "trackb", ("B1_hier", "heldout_panama", "stepped_score"), "acc", 0.0),
    ("Identification", "Stepped ID, InsectSet459 (public)", "trackb", ("B1_hier", "public_insectset459", "stepped_score"), "acc", 0.0),
    ("Identification", "Species from names only (pilot A)", "pilot", ("A", "accuracy"), "acc", 0.10),
    ("Reference matching & measuring", "Species from call measurements vs a table (B1 numeric)", "trackb", ("B1_numeric", None, "accuracy"), "acc", 0.10),
    ("Identification", "Says 'none' when species is absent (open-set)", "trackb", ("B1_openset", None, "accuracy"), "acc", 0.10),
    ("Reference matching & measuring", "Pick from 4 references (pilot B)", "pilot", ("B", "accuracy"), "acc", 0.25),
    ("Reference matching & measuring", "Match a 10-species gallery (pilot C)", "pilot", ("C", "accuracy"), "acc", 0.10),
    ("Reference matching & measuring", "Peak frequency within 2 kHz (pilot D)", "pilot", ("D", "peak_within_2khz"), "acc", 0.0),
    ("Ecological inference", "Air temperature (B3, MAE)", "trackb", ("B3_temperature", None, "mae_c"), "err", "baseline_mae_species_mean"),
    ("Ecological inference", "Which recording is warmer (B3)", "trackb", ("B3_warmer", None, "accuracy"), "acc", 0.5),
    ("Ecological inference", "Species count (B2, MAE)", "trackb", ("B2_count_species", None, "mae"), "err", "baseline_mae_always2"),
    ("Ecological inference", "Individual count (B2, MAE)", "trackb", ("B2_count_individuals", None, "mae"), "err", "baseline_mae_always2"),
    ("Ecological inference", "Region, one call (B5, mean over realms)", "trackb", ("B5_region_single", None, "per_realm"), "acc", 0.2),
    ("Ecological inference", "Region, assemblage (B5, mean over realms)", "trackb", ("B5_region_assemblage", None, "per_realm"), "acc", 0.2),
    ("Abstention & reliability", "Insect present? (B6, balanced accuracy)", "trackb", ("B6_abstain", None, "balanced"), "acc", 0.5),
    ("Abstention & reliability", "Valid answers (1 - failed/invalid share)", "both", None, "acc", 0.0),
]
WEIGHTS = {"Identification": 35, "Reference matching & measuring": 20, "Ecological inference": 30,
           "Abstention & reliability": 15}


def wmean(g, col):
    g = g.dropna(subset=[col])
    return float((g[col] * g.n).sum() / g.n.sum()) if len(g) else None


def raw_value(model, item, tb, pl):
    _, _, src, key, kind, base = item
    if src == "pilot":
        fmt, col = key
        g = pl[(pl.model == model) & (pl.format == fmt)]
        return (float(g[col].iloc[0]) if len(g) and pd.notna(g[col].iloc[0]) else None), None
    if src == "both":
        parts = [(tb[tb.model == model], "invalid_json"), (pl[pl.model == model], "invalid_json")]
        n = sum(len(g) and g.n.sum() for g, _ in parts)
        bad = sum((g[c] * g.n).sum() for g, c in parts if len(g))
        return (1 - bad / n if n else None), None
    task, split, col = key
    g = tb[(tb.model == model) & (tb.task == task)]
    if split: g = g[g.split == split]
    if not len(g): return None, None
    if col == "per_realm":                                   # mean over realms: a default guess scores ~chance
        vals = list(json.loads(g.per_realm.iloc[0]).values())
        return (sum(vals) / len(vals) if vals else None), None
    if col == "balanced":                                    # (1 - false alarms + 1 - misses) / 2
        r = g.iloc[0]
        parts = [(18, r.miss_rate_clean), (10, r.get("miss_rate_with_noise"))]   # 18 clean + 10 noisy insect clips
        parts = [(w, v) for w, v in parts if pd.notna(v)]                      # a subset may lack one kind
        if not parts or pd.isna(r.false_alarm_on_nonInsect):
            return None, None
        miss = sum(w * v for w, v in parts) / sum(w for w, _ in parts)
        return float((1 - r.false_alarm_on_nonInsect + 1 - miss) / 2), None
    v = wmean(g, col)
    b = wmean(g, base) if isinstance(base, str) else None
    if isinstance(base, str):                                # error items: the scorer's MAE skips failed answers,
        cov = 1 - wmean(g, "invalid_json") if "invalid_json" in g else 1.0   # so failures must cost skill here
        return v, b, cov
    return v, b


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--test", action="store_true")
    ap.add_argument("--models", default="", help="comma-separated labels (default: all)")
    a = ap.parse_args()
    sfx = "_test" if a.test else ""
    comp = BENCH / "comparison"
    tb = pd.read_csv(comp / f"trackb-v0_full_scores{sfx}.csv") if (comp / f"trackb-v0_full_scores{sfx}.csv").exists() \
        else pd.read_csv(comp / "trackb-v0_full_scores.csv")
    plf = comp / f"pilot-v0_full_scores{sfx}.csv"
    pl = pd.read_csv(plf) if plf.exists() else pd.DataFrame(columns=["model", "format", "n", "accuracy", "invalid_json"])
    models = [m for m in (a.models.split(",") if a.models else sorted(set(tb.model) | set(pl.model))) if m]
    rows = []
    for m in models:
        for item in RUBRIC:
            cat, name, src, key, kind, base = item
            got = raw_value(m, item, tb, pl)
            v, b = got[0], got[1]
            cov = got[2] if len(got) > 2 else 1.0
            if v is None:
                skill = None
            elif kind == "acc":
                skill = (v - base) / (1 - base)
            else:                                            # failed answers earn no skill: scale by answered share
                skill = max(0.0, 1 - v / b) * cov if b else None
            rows.append(dict(model=m, category=cat, item=name, raw=v,
                             baseline=b if kind == "err" else base,
                             skill=None if skill is None else max(0.0, min(1.0, skill))))
    d = pd.DataFrame(rows)
    d.to_csv(comp / f"composite{sfx}.csv", index=False)
    cat = d.groupby(["model", "category"]).skill.mean().unstack()
    covered = d.groupby(["model", "category"]).skill.count().unstack()
    out = pd.DataFrame(index=cat.index)
    for c, w in WEIGHTS.items():
        out[f"{c} (/{w})"] = (cat[c] * w).round(1) if c in cat else None
    out["COMPOSITE (/100)"] = sum((cat[c].fillna(0) * w) for c, w in WEIGHTS.items() if c in cat).round(1)
    out["items scored"] = d.groupby("model").skill.count().astype(str) + f"/{len(RUBRIC)}"
    pd.set_option("display.width", 250)
    print(out.sort_values("COMPOSITE (/100)", ascending=False).to_string())
    print(f"\nPer-item skills: {comp / f'composite{sfx}.csv'}")
    if (covered < d.groupby(['model', 'category']).item.count().unstack()).any().any():
        print("Note: some items are missing for some models (not run); their category average uses the items present.")


if __name__ == "__main__":
    main()
