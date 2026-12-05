"""
Score model answers for the katydid spectrogram benchmark.

responses.jsonl: one line per case  {"case_id": "...", "model": "...", "response": "<raw model text>"}
Usage: python score.py --key answer_key.csv --responses responses.jsonl [--out scores.csv]

Formats
  A  closed set, species names only (10 options)      chance = 10%
  B  4-way, labelled reference spectrogram per option chance = 25%
  C  full gallery, one reference card per species     chance = 10%
  D  measurement probe: peak kHz, duration, start time (no taxonomy)
"""
import argparse, json, re
import numpy as np, pandas as pd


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
    return re.sub(r"[^a-z]", "", str(s).lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True)
    ap.add_argument("--responses", required=True)
    ap.add_argument("--out", default="scores.csv")
    a = ap.parse_args()
    key = pd.read_csv(a.key)
    resp = pd.read_json(a.responses, lines=True)
    if "model" not in resp:
        resp["model"] = "model"
    df = resp.merge(key, on="case_id", how="left")
    df["fmt"] = df.case_id.str[-1]
    df["parsed"] = df.response.map(parse)
    df["valid_json"] = df.parsed.map(bool)

    def sp_correct(r):
        p = r.parsed
        if r.fmt == "B" and "letter" in p:
            return str(p["letter"]).strip().upper()[:1] == r.answer_letter
        return norm(p.get("species", "")) == norm(r.answer)
    cls = df[df.fmt.isin(list("ABC"))].copy()
    cls["correct"] = cls.apply(sp_correct, axis=1)
    cls["runner_up_ok"] = cls.apply(lambda r: norm(r.parsed.get("runner_up", "")) == norm(r.answer), axis=1)
    cls["picked_hard"] = cls.apply(lambda r: r.fmt == "B" and norm(r.parsed.get("species", "")) == norm(r.hard_distractor), axis=1)
    cls["conf"] = pd.to_numeric(cls.parsed.map(lambda p: p.get("confidence")), errors="coerce")

    rows = []
    for (m, f), g in cls.groupby(["model", "fmt"]):
        per_sp = g.groupby("true_species").correct.mean()
        rows.append(dict(model=m, format=f, n=len(g), accuracy=g.correct.mean(), macro_accuracy=per_sp.mean(),
                         top2=(g.correct | g.runner_up_ok).mean() if f == "C" else np.nan,
                         hard_distractor_rate=g.picked_hard.mean() if f == "B" else np.nan,
                         mean_conf_correct=g.loc[g.correct, "conf"].mean(),
                         mean_conf_wrong=g.loc[~g.correct, "conf"].mean(),
                         invalid_json=1 - g.valid_json.mean()))
    meas = df[df.fmt == "D"].copy()
    for (m,), g in meas.groupby(["model"]):
        pk = pd.to_numeric(g.parsed.map(lambda p: p.get("peak_khz")), errors="coerce")
        du = pd.to_numeric(g.parsed.map(lambda p: p.get("duration_s")), errors="coerce")
        st = pd.to_numeric(g.parsed.map(lambda p: p.get("start_s")), errors="coerce")
        rows.append(dict(model=m, format="D", n=len(g),
                         peak_within_2khz=((pk - g.peak_khz).abs() <= 2).mean(),
                         peak_mae_khz=(pk - g.peak_khz).abs().mean(),
                         duration_within_1_5x=((du / g.dur_s).between(2 / 3, 1.5)).mean(),
                         start_within_100ms=((st - g.start_s).abs() <= 0.1).mean(),
                         invalid_json=1 - g.valid_json.mean()))
    out = pd.DataFrame(rows)
    out.to_csv(a.out, index=False)
    pd.set_option("display.width", 200)
    print(out.round(3).to_string(index=False))
    # confusion matrix for format C (gallery) - the most diagnostic view
    c = cls[cls.fmt == "C"]
    if len(c):
        c = c.assign(pred=c.parsed.map(lambda p: p.get("species", "?")))
        print("\nFormat C confusion (rows = truth):")
        print(pd.crosstab(c.true_species, c.pred).to_string())


if __name__ == "__main__":
    main()
