"""
Run the spectrogram benchmark on several models through Valkyrie and compare them in one table.

Run from the Spectrogram Benchmark folder (Command Prompt):

  1. Edit valkyrie\\models.csv  (one row per model; set enabled to 0 to skip one)
  2. Test every model on a few tasks first:
         python valkyrie\\compare_models.py run --test 3
  3. Full runs (Track B + pilot, all enabled models, in parallel):
         python valkyrie\\compare_models.py run
  4. Download the answers and score every model side by side:
         python valkyrie\\compare_models.py collect
         python valkyrie\\compare_models.py score

Run IDs are saved to valkyrie\\runs.csv (or runs_test.csv for --test). If the script could not read a run ID
from valk's output, it says so: open the log it names, copy the ID into runs.csv, and carry on.

Tasks that failed or returned nothing count as WRONG in the comparison (not skipped), so a model that
errors a lot cannot look better than one that answers everything.
"""
import argparse, csv, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent            # ...\Spectrogram Benchmark\valkyrie
BENCH = HERE.parent
DEFAULT_SETS = "insect-acoustics/trackb-v0@v2,insect-acoustics/pilot-v0@v1"
SCORERS = {"trackb-v0": (BENCH / "score_trackb.py", BENCH / "trackb_v0" / "answer_key.csv"),
           "pilot-v0": (BENCH / "pilot_v0" / "score.py", BENCH / "pilot_v0" / "answer_key.csv")}
ID_PATTERNS = [r"\bRun ID\s*[:=]?\s+([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
               r"(?:valk|valkyrie) run (?:show|download|logs|errors|results|retry|stop|resume) ([A-Za-z0-9][\w\-]{5,})",
               r"\b([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b",
               r"\brun[ _-]?id\b\W*([A-Za-z0-9][\w\-]{5,})"]


def valk_cmd():
    exe = shutil.which("valk")
    if not exe:
        sys.exit("Can't find the `valk` command. Run this from the same Command Prompt where `valk org list` works.")
    return exe


def run_valk(args, **kw):
    return subprocess.run([valk_cmd(), *args], shell=(os.name == "nt"), **kw)


def set_name(ref):                       # insect-acoustics/trackb-v0@v2 -> trackb-v0
    return ref.split("/")[-1].split("@")[0]


def load_models():
    p = HERE / "models.csv"
    rows = [r for r in csv.DictReader(open(p, encoding="utf-8")) if r["label"].strip() and not r["label"].startswith("#")]
    on = [r for r in rows if str(r.get("enabled", "1")).strip() not in ("0", "no", "false", "")]
    if not on:
        sys.exit(f"No enabled models in {p}")
    bad = [r["label"] for r in on if "FILL" in r["model"] or "FILL" in r["base_url"]]
    if bad:
        sys.exit(f"Fill in the model name / URL in {p} for: {', '.join(bad)} (or set enabled to 0)")
    return on


def sample_tasks(sn, per_type=2, seed=7):
    """per task type: the task with the most images (the heaviest request) plus random others"""
    import random
    rows = list(csv.DictReader(open(HERE / "datasets" / f"{sn}_task_index.csv", encoding="utf-8")))
    rng = random.Random(seed); pick = []
    for t in sorted({r["task"] for r in rows}):
        g = [r for r in rows if r["task"] == t]
        big = max(g, key=lambda r: int(r.get("n_images") or 0))
        rest = [r for r in g if r is not big]; rng.shuffle(rest)
        pick += [big["task_folder"]] + [r["task_folder"] for r in rest[:per_type - 1]]
    return pick


def find_run_id(text):
    for pat in ID_PATTERNS:
        for m in re.finditer(pat, text, re.I):
            if m.group(1).lower() not in ("start", "show", "download", "status"):
                return m.group(1)
    return ""


def cmd_run(a):
    models = load_models()
    if a.only:
        want = {x.strip() for x in a.only.split(",")}
        models = [m for m in models if m["label"] in want]
    sets = [s.strip() for s in a.sets.split(",") if s.strip()]
    if a.test and not a.sample:
        sets = sets[:1]                          # a quick test only needs one dataset
    logs = HERE / "logs"; logs.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    jobs = []
    for m in models:
        for ref in sets:
            args = ["run", "start", "--agent", "spectro-agent", "--dataset", ref, "--provider", "modal",
                    "--model", m["model"], "-k", "base_url", m["base_url"], "-k", "max_tokens", a.max_tokens,
                    "--concurrency", "1" if (a.test and not a.sample) else str(a.concurrency),
                    "-l", f"{m['label']}{'-sample' if a.sample else ('-test' if a.test else '')}",
                    "-s", "OPENAI_API_KEY", m["secret"], "--follow"]
            eff = (m.get("reasoning_effort") or "").strip()
            if eff and eff.lower() != "default":
                args[-4:-4] = ["-k", "reasoning_effort", eff]
            ids = []
            if a.sample:
                ids = sample_tasks(set_name(ref), a.sample)
                args[6:6] = [a.task_ids_flag, ",".join(ids)]
            elif a.test:
                args[6:6] = ["--task-range", f"0:{a.test}"]
            tag = "__sample" if a.sample else ("__test" if a.test else "")
            log = logs / f"{stamp}__{set_name(ref)}__{m['label']}{tag}.log"
            fh = open(log, "w", encoding="utf-8")
            fh.write("valk " + " ".join(args) + "\n\n"); fh.flush()
            p = subprocess.Popen([valk_cmd(), *args], stdout=fh, stderr=subprocess.STDOUT, shell=(os.name == "nt"))
            jobs.append((m["label"], ref, log, p, fh, ids))
            print(f"started  {m['label']:<18} {ref:<36} log: {log.name}")
            time.sleep(2)
    print(f"\n{len(jobs)} runs going. This window waits until they all finish (a full run can take a while).\n")
    test_mode = bool(a.test or a.sample)
    out = HERE / ("runs_test.csv" if test_mode else "runs.csv")
    done = []
    for label, ref, log, p, fh, ids in jobs:
        code = p.wait(); fh.close()
        text = log.read_text(encoding="utf-8", errors="replace")
        rid = find_run_id(text)
        status = "ok" if code == 0 else f"exit code {code}"
        finals = re.findall(r"(?:^|\n)((?:[a-z ]+: \d+\W*)*error: (\d+)[^\n]*)", text)
        if finals:
            status += f" | {finals[-1][1]} task(s) errored - see: valk run errors {rid or 'RUN_ID'}"
        why = re.search(r"(ModelAPIError: HTTP \d+|MissingImages|EmptyResponse|ConfigError)[^\n]{0,160}", text)
        if code != 0 and why:
            status += " | " + why.group(0).strip()
        print(f"finished {label:<18} {ref:<36} run id: {rid or '?? (copy it from the log)'}  [{status}]")
        done.append(dict(label=label, dataset=ref, run_id=rid, log=log.name, status=status, tasks=",".join(ids)))
    # read the list only now, after every run has finished, so rows written meanwhile (by hand or by another
    # window) are kept; only the rows for the runs this window started are replaced
    rows = list(csv.DictReader(open(out, encoding="utf-8"))) if out.exists() else []
    for d in done:
        rows = [r for r in rows if not (r["label"] == d["label"] and r["dataset"] == d["dataset"])]
        rows.append(d)
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["label", "dataset", "run_id", "log", "status", "tasks"], extrasaction="ignore")
        w.writeheader(); w.writerows([{**{"tasks": ""}, **r} for r in rows])
    print(f"\nRun IDs saved to {out}")
    if test_mode:
        print("Next:  python valkyrie\\compare_models.py collect --test   then   score --test"
              "\nCheck each test with:  valk run show RUN_ID   (should be finished, with a reward)."
              "\nIf a model failed, open its log in valkyrie\\logs. When all pass, run without --test.")
    else:
        print("Next:  python valkyrie\\compare_models.py collect")


def cmd_collect(a):
    runs_csv = HERE / ("runs_test.csv" if a.test else "runs.csv")
    rows = list(csv.DictReader(open(runs_csv, encoding="utf-8")))
    (BENCH / "runs").mkdir(exist_ok=True)
    for r in rows:
        if not r["run_id"]:
            print(f"skip {r['label']} {r['dataset']}: no run id in {runs_csv.name}"); continue
        sn = set_name(r["dataset"])
        dl = BENCH / "runs" / f"{sn}__{r['label']}__{r['run_id'][:8]}"   # one folder per run, so a new run never reuses old answers
        if not dl.exists() or a.redownload:
            print(f"downloading {r['run_id']} ({r['label']}, {sn}) ...")
            if run_valk(["run", "download", r["run_id"], "--output", str(dl)]).returncode != 0:
                print("  download failed; try it by hand:  valk run download", r["run_id"], "--output", dl); continue
        res = BENCH / "results" / f"{sn}__{r['label']}.jsonl"
        subprocess.run([sys.executable, str(HERE / "collect_valkyrie.py"), str(dl), "--set", sn,
                        "--model-label", r["label"], "--out", str(res)])
        # failed / unanswered tasks count as wrong: add them with an empty response
        index = list(csv.DictReader(open(HERE / "datasets" / f"{sn}_task_index.csv", encoding="utf-8")))
        if a.test:
            asked = set(filter(None, (r.get("tasks") or "").split(",")))
            if not asked and "__sample" in (r.get("log") or ""):
                asked = set(sample_tasks(sn, 2))   # sample runs started before the tasks column existed
            if not asked:
                continue                         # a --test N range run: score only what came back
            idx = [x["case_id"] for x in index if x["task_folder"] in asked]
        else:
            idx = [x["case_id"] for x in index]
        lines = [json.loads(l) for l in open(res, encoding="utf-8") if l.strip()]
        keep = set(idx)
        lines = [j for j in lines if j["case_id"] in keep]
        with open(res, "w", encoding="utf-8") as fh:
            for j in lines: fh.write(json.dumps(j, ensure_ascii=False) + "\n")
        have = {j["case_id"] for j in lines}
        miss = [c for c in idx if c not in have]
        with open(res, "a", encoding="utf-8") as fh:
            for c in miss:
                fh.write(json.dumps({"case_id": c, "model": r["label"], "response": ""}) + "\n")
        print(f"  {r['label']} {sn}: {len(have & set(idx))} answered, {len(miss)} failed/missing (scored as wrong)")
    print("\nNext:  python valkyrie\\compare_models.py score" + (" --test" if a.test else ""))


def pick(df, model, task, col, split=None):
    g = df[(df.model == model) & (df.task == task)]
    if split: g = g[g.split == split]
    if not len(g) or col not in g or g[col].isna().all(): return None
    g = g.dropna(subset=[col])
    return float((g[col] * g.n).sum() / g.n.sum())          # n-weighted across splits


def cmd_score(a):
    import pandas as pd
    runs_csv = HERE / ("runs_test.csv" if a.test else "runs.csv")
    rows = list(csv.DictReader(open(runs_csv, encoding="utf-8")))
    outdir = BENCH / "comparison"; outdir.mkdir(exist_ok=True)
    tables = {}
    for sn, (scorer, key) in SCORERS.items():
        labels = [r["label"] for r in rows if set_name(r["dataset"]) == sn]
        files = [BENCH / "results" / f"{sn}__{l}.jsonl" for l in labels]
        files = [f for f in files if f.exists()]
        if not files: continue
        allf = BENCH / "results" / f"{sn}__ALL.jsonl"
        with open(allf, "w", encoding="utf-8") as fh:
            for f in files: fh.write(f.read_text(encoding="utf-8").rstrip("\n") + "\n")
        out = outdir / f"{sn}_full_scores.csv"
        print(f"\n################ {sn}: {len(files)} models ################")
        subprocess.run([sys.executable, str(scorer), "--key", str(key), "--responses", str(allf), "--out", str(out)])
        tables[sn] = pd.read_csv(out)

    failed = {}                                  # (model, set) -> (n failed, n total)
    for sn in SCORERS:
        f = BENCH / "results" / f"{sn}__ALL.jsonl"
        if f.exists():
            for l in open(f, encoding="utf-8"):
                if l.strip():
                    j = json.loads(l); k = (j["model"], sn); n0, n1 = failed.get(k, (0, 0))
                    failed[k] = (n0 + (not str(j.get("response", "")).strip()), n1 + 1)
    summary = []
    models = sorted({r["label"] for r in rows})
    for m in models:
        s = {"model": m}
        t = tables.get("trackb-v0")
        if t is not None and m in set(t.model):
            s.update({
                "B1 stepped, Panama": pick(t, m, "B1_hier", "stepped_score", "heldout_panama"),
                "B1 stepped, InsectSet459": pick(t, m, "B1_hier", "stepped_score", "public_insectset459"),
                "B1 species acc, Panama": pick(t, m, "B1_hier", "species_acc", "heldout_panama"),
                "B1 species acc, InsectSet459": pick(t, m, "B1_hier", "species_acc", "public_insectset459"),
                "B1 numeric acc": pick(t, m, "B1_numeric", "accuracy"),
                "B1 open-set 'none' acc": pick(t, m, "B1_openset", "accuracy"),
                "B2 species count exact": pick(t, m, "B2_count_species", "exact"),
                "B2 individuals exact": pick(t, m, "B2_count_individuals", "exact"),
                "B3 temp MAE C": pick(t, m, "B3_temperature", "mae_c"),
                "B3 baseline MAE C": pick(t, m, "B3_temperature", "baseline_mae_species_mean"),
                "B3 warmer acc": pick(t, m, "B3_warmer", "accuracy"),
                "B5 region acc": pick(t, m, "B5_region_single", "accuracy"),
                "B5 assemblage acc": pick(t, m, "B5_region_assemblage", "accuracy"),
                "B6 abstain acc": pick(t, m, "B6_abstain", "accuracy"),
                "B6 false alarm": pick(t, m, "B6_abstain", "false_alarm_on_nonInsect"),
                "TrackB invalid JSON": float((t[t.model == m].invalid_json * t[t.model == m].n).sum() / t[t.model == m].n.sum()),
            })
        p = tables.get("pilot-v0")
        if p is not None and m in set(p.model):
            g = p[p.model == m].set_index("format")
            for f, name in (("A", "names only"), ("B", "4-way"), ("C", "gallery")):
                if f in g.index: s[f"Pilot {f} acc ({name})"] = float(g.loc[f, "accuracy"])
            if "D" in g.index: s["Pilot D peak within 2 kHz"] = float(g.loc["D", "peak_within_2khz"])
        for sn, name in (("trackb-v0", "TrackB"), ("pilot-v0", "Pilot")):
            if (m, sn) in failed:
                n0, n1 = failed[(m, sn)]
                s[f"{name} tasks failed (scored wrong)"] = f"{n0}/{n1}"
        summary.append(s)
    df = pd.DataFrame(summary).set_index("model").T          # rows = metrics, columns = models
    out = outdir / ("summary_test.csv" if a.test else "summary.csv")
    df = df.apply(lambda c: c.map(lambda v: round(v, 3) if isinstance(v, float) else v))
    df.to_csv(out)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print("\n================ MODEL COMPARISON (higher is better, except MAE / false alarm / invalid JSON) ================")
    print(df.to_string())
    print(f"\nSaved: {out}  (full per-task tables are in the same folder)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("--test", type=int, default=0, help="only the first N Track B tasks per model")
    r.add_argument("--sets", default=DEFAULT_SETS); r.add_argument("--concurrency", type=int, default=8)
    r.add_argument("--max-tokens", default="8192")
    r.add_argument("--sample", type=int, default=0, help="N tasks of EVERY task type per dataset (incl. the heaviest)")
    r.add_argument("--task-ids-flag", default="--task-ids", help="valk's option for a list of task IDs")
    r.add_argument("--only", default="", help="comma-separated labels to run (default: all enabled)")
    c = sub.add_parser("collect"); c.add_argument("--test", action="store_true"); c.add_argument("--redownload", action="store_true")
    s = sub.add_parser("score"); s.add_argument("--test", action="store_true")
    a = ap.parse_args()
    {"run": cmd_run, "collect": cmd_collect, "score": cmd_score}[a.cmd](a)


if __name__ == "__main__":
    main()
