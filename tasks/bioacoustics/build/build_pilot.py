"""
Build the pilot katydid spectrogram species-ID benchmark (Tier 1: clean expert-annotated calls).

Inputs : Panamanian Katydid Training folder (combined_XX.wav + Raven selection tables)
         analysis/katydid_calls.csv  (one row per selection, made by symes_katydid_stats.py)
Outputs: <out>/images/*.png, <out>/test_cases.jsonl, <out>/answer_key.csv, <out>/reference_cards.csv

Run locally:
  python build_pilot.py --training "C:/Users/Sarvesh/Symes/Panamanian Katydid Training" --out "C:/Users/Sarvesh/Symes/Spectrogram Benchmark/pilot_v0"
"""
import argparse, json, hashlib, random, warnings
warnings.filterwarnings("ignore", category=UserWarning)
from pathlib import Path
import numpy as np, pandas as pd
from scipy.io import wavfile
from scipy.signal import stft
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---------------- fixed benchmark parameters (do not change between versions) ----------------
WIN_S      = 1.5       # every spectrogram shows exactly 1.5 s (many source clips are only ~2 s long)
FMAX_KHZ   = 48.0      # full band of 96 kHz audio
NFFT, HOP  = 1024, 128 # 93.75 Hz bins, 1.33 ms hop at 96 kHz
DYN_DB     = 70.0      # dynamic range shown
JITTER     = 0.5       # random shift of the target call away from the window centre (s)
N_QUERY    = 5         # query calls per species (each from a separate selection, >=0.5 s apart)
SEED       = 20261205

PILOT = {  # species -> combined files used
    "Waxy": ["combined_01.wav"],
    "Phylloptera quinquemaculata": ["combined_01.wav"],
    "Anaulacomera spatulata": ["combined_01.wav"],
    "Anaulacomera wallace": ["combined_01.wav"],
    "Anaulacomera goat": ["combined_01.wav"],
    "Steirodon stalii": ["combined_01.wav"],
    "Copiphora brevirostris": ["combined_01.wav"],
    "Hyperphrona irregularis": ["combined_01.wav"],
    "Balboana tibialis": ["combined_01.wav"],
    "Agraecia festae": ["combined_01.wav", "combined_05.wav"],
}


def find_wav(training: Path, species, fname):
    for part in ("training_data_AUTO_annotations_pt1", "training_data_AUTO_annotations_pt2"):
        p = training / part / part / species / fname
        if p.exists():
            return p
    raise FileNotFoundError(f"{species}/{fname}")


def render(x, sr, path, mark=None):
    f, t, Z = stft(x, fs=sr, nperseg=NFFT, noverlap=NFFT - HOP, window="hann", boundary=None)
    S = 20 * np.log10(np.abs(Z) + 1e-12)
    top = np.percentile(S, 99.9)
    fig, ax = plt.subplots(figsize=(14, 7), dpi=100)
    ax.imshow(S, origin="lower", aspect="auto", cmap="magma", vmin=top - DYN_DB, vmax=top,
              extent=[0, len(x) / sr, 0, sr / 2000])
    ax.set_ylim(0, FMAX_KHZ)
    ax.set_xlim(0, WIN_S)
    ax.set_yticks(np.arange(0, FMAX_KHZ + 1, 5))
    ax.set_xticks(np.arange(0, WIN_S + 0.01, 0.25))
    ax.set_xlabel("Time (s)", fontsize=13)
    ax.set_ylabel("Frequency (kHz)", fontsize=13)
    ax.tick_params(labelsize=11)
    for k in range(10, int(FMAX_KHZ), 10):
        ax.axhline(k, color="white", lw=0.4, alpha=0.35)
    if mark is not None:  # time bracket above the plot marking the target call
        t0, t1 = mark
        tr = ax.get_xaxis_transform()
        ax.plot([t0, t1], [1.025, 1.025], transform=tr, color="#d62728", lw=4, clip_on=False, solid_capstyle="butt")
        ax.plot([t0, t0], [1.0, 1.025], transform=tr, color="#d62728", lw=2, clip_on=False)
        ax.plot([t1, t1], [1.0, 1.025], transform=tr, color="#d62728", lw=2, clip_on=False)
        ax.text((t0 + t1) / 2, 1.045, "target", transform=tr, ha="center", va="bottom", color="#d62728", fontsize=12)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--training", required=True)
    ap.add_argument("--calls", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    training, out = Path(a.training), Path(a.out)
    (out / "images").mkdir(parents=True, exist_ok=True)
    calls = pd.read_csv(a.calls or training / "analysis" / "katydid_calls.csv")
    calls["individual"] = calls["Original File"].str.split("___").str[0]
    rng = random.Random(SEED)
    npr = np.random.default_rng(SEED)

    def uid(s):
        return hashlib.sha1(f"{SEED}-{s}".encode()).hexdigest()[:8]

    queries, refs = [], []
    for sp, files in PILOT.items():
        d = calls[(calls.species == sp) & (calls.file.isin(files))].copy()
        d["seg_start"] = d["Begin Time (s)"] - d["Original File Offset (s)"]
        # original-recording boundaries inside each combined file
        bounds = (d.groupby(["file", "Original File"]).agg(s0=("seg_start", "min"), e_last=("End Time (s)", "max"))
                    .reset_index().sort_values(["file", "s0"]))
        bounds["s_next"] = bounds.groupby("file")["s0"].shift(-1)
        d = d.merge(bounds, on=["file", "Original File"])
        # Untouched auto-detector proposals are exactly 1.0 s long and carry the detector's guess, not a
        # reviewed label (81% of non-focal boxes). Only reviewer-edited boxes count as other-species evidence.
        d["raw_detector_box"] = ((d["End Time (s)"] - d["Begin Time (s)"]).round(3) == 1.0) & (d.tag_class != "focal")
        foc = d[(d.tag_class == "focal") & (d.file_status == "reviewed")].copy()
        wav_len = {f: (lambda w: len(w[1]) / w[0])(wavfile.read(find_wav(training, sp, f), mmap=True)) for f in files}

        cand = []
        for _, r in foc.iterrows():
            lo = r.s0 + 0.05  # recording start estimated from quantised offsets; stay just inside it
            hi = min((r.s_next if pd.notna(r.s_next) else r.e_last + 1.0) - 0.05, wav_len[r.file])  # stay clear of the next splice
            if hi - lo < WIN_S:
                continue  # spliced recording shorter than the window
            mid = (r["Begin Time (s)"] + min(r["End Time (s)"], r["Begin Time (s)"] + WIN_S * 0.6)) / 2
            b0 = mid - WIN_S / 2 + npr.uniform(-JITTER, JITTER)
            b0 = min(max(b0, lo), hi - WIN_S)
            b1 = b0 + WIN_S
            if r["Begin Time (s)"] < b0:
                continue
            win = d[(d.file == r.file) & (d["End Time (s)"] > b0) & (d["Begin Time (s)"] < b1)]
            rev = win[~win.raw_detector_box]
            clash = rev[(rev.tag_class != "focal") &
                        (rev["End Time (s)"] > r["Begin Time (s)"] - 0.05) & (rev["Begin Time (s)"] < r["End Time (s)"] + 0.05)]
            if len(clash):
                continue  # another species / rejected box overlaps the target call itself
            others = rev[rev.tag_class == "other"]
            cand.append(dict(species=sp, file=r.file, individual=r.individual, orig=r["Original File"],
                             call_begin=r["Begin Time (s)"], call_end=min(r["End Time (s)"], b1),
                             win_begin=round(b0, 4), peak_khz=r.peak_khz, dur_s=r.dur_s,
                             low_khz=r.low_khz, high_khz=r.high_khz, snr_db=r.snr_db,
                             n_focal_in_window=int((win.tag_class == "focal").sum()),
                             n_other_species_in_window=len(others),
                             other_species_in_window="; ".join(sorted(set(others.Tags.astype(str)))),
                             n_raw_detector_boxes=int(win.raw_detector_box.sum()),
                             clean=int((rev.tag_class != "focal").sum() == 0)))
        cand = pd.DataFrame(cand)
        if cand.empty:
            print("!! no clean windows for", sp); continue
        # reference card = the cleanest, highest-SNR individual (a field-guide exemplar) ...
        ref_ind = (cand[cand.clean == 1].groupby("individual").snr_db.median().sort_values(ascending=False).index[0])
        qpool = cand[cand.individual != ref_ind]  # ... queries only from the others
        if qpool.empty:
            print("!! only one individual with clean windows:", sp); qpool = cand
        # spread queries across individuals, max 2 per individual
        qpool = qpool.sample(frac=1, random_state=SEED).sort_values("clean", ascending=False, kind="stable")
        qpool = qpool.groupby("individual").head(2)
        q = qpool.sample(frac=1, random_state=SEED).head(N_QUERY)
        r_ = cand[cand.individual == ref_ind].sort_values(["clean", "snr_db"], ascending=False).head(1)
        for kind, rows in (("query", q), ("ref", r_)):
            for _, r in rows.iterrows():
                wav = find_wav(training, sp, r.file)
                sr, x = wavfile.read(wav, mmap=True)
                i0 = int(r.win_begin * sr)
                seg = np.asarray(x[i0:i0 + int(WIN_S * sr)], dtype=np.float32)
                if seg.ndim > 1: seg = seg[:, 0]
                key = f"{kind}-{sp}-{r.file}-{r.call_begin}"
                img = f"{'q' if kind == 'query' else 'ref'}_{uid(key)}.png"
                render(seg, sr, out / "images" / img, mark=(r.call_begin - r.win_begin, r.call_end - r.win_begin))
                rec = dict(r) | dict(image=img, sr=sr)
                (queries if kind == "query" else refs).append(rec)
        print(f"{sp}: {len(q)} queries from {q.individual.nunique()} individuals; ref individual = {ref_ind}")

    Q, R = pd.DataFrame(queries), pd.DataFrame(refs)
    species = sorted(PILOT)
    # trait-space distance for hard distractors (peak kHz, log duration)
    summ = pd.read_csv(training / "analysis" / "katydid_species_summary.csv").set_index("species")
    feat = pd.DataFrame({"pk": summ.loc[species, "peak_khz_median"] / 5.0,
                         "ld": np.log2(summ.loc[species, "dur_s_median"])})
    def nearest(sp, k):
        dist = ((feat - feat.loc[sp]) ** 2).sum(axis=1).drop(sp)
        return list(dist.sort_values().index[:k])

    ref_img = dict(zip(R.species, R.image))
    cases, key = [], []
    SYS = ("You are shown spectrogram(s) of katydid (Orthoptera: Tettigoniidae) acoustic signals recorded in "
           "Panama at 96 kHz sampling rate. Axes: time in seconds (x), frequency in kHz (y, 0-48). "
           "Brighter = louder. A red bracket above the plot marks the TARGET call; other insects may also be audible. "
           "Answer only in the JSON format requested.")
    for _, q in Q.iterrows():
        sp = q.species
        base = f"c_{uid(q.image)}"
        # A: zero-shot closed set (names only)
        opts = species[:]
        rng.shuffle(opts)
        cases.append(dict(case_id=base + "_A", format="A_closedset_names", system=SYS, images=[q.image],
            prompt=("Which species produced the TARGET call? Choose one from: "
                    + "; ".join(opts) + '. Reply as {"species": "...", "confidence": 0-1}.'),
            options=opts))
        key.append(dict(case_id=base + "_A", answer=sp))
        # B: 4-way with labelled reference cards (1 hard + 2 random distractors)
        hard = nearest(sp, 1)
        rest = [s for s in species if s not in hard + [sp]]
        cands = [sp] + hard + rng.sample(rest, 2)
        rng.shuffle(cands)
        letters = "ABCD"
        cases.append(dict(case_id=base + "_B", format="B_4way_reference", system=SYS,
            images=[q.image] + [ref_img[c] for c in cands],
            prompt=("Image 1 contains the UNKNOWN target call. Images 2-5 are labelled reference recordings: "
                    + "; ".join(f"Image {i+2} = {letters[i]}: {c}" for i, c in enumerate(cands))
                    + '. Which reference species matches the unknown? Reply as {"letter": "A-D", "species": "...", "confidence": 0-1}.'),
            options=cands))
        key.append(dict(case_id=base + "_B", answer=sp, answer_letter=letters[cands.index(sp)],
                        hard_distractor=hard[0]))
        # C: full reference gallery
        gal = species[:]
        rng.shuffle(gal)
        cases.append(dict(case_id=base + "_C", format="C_gallery_reference", system=SYS,
            images=[q.image] + [ref_img[g] for g in gal],
            prompt=("Image 1 contains the UNKNOWN target call. Images 2-11 are labelled reference recordings, one per species: "
                    + "; ".join(f"Image {i+2} = {g}" for i, g in enumerate(gal))
                    + '. Which species is the unknown? Reply as {"species": "...", "runner_up": "...", "confidence": 0-1}.'),
            options=gal))
        key.append(dict(case_id=base + "_C", answer=sp))
        # D: measurement probe (perception, no taxonomy)
        cases.append(dict(case_id=base + "_D", format="D_measure", system=SYS, images=[q.image],
            prompt=("For the TARGET call, estimate (a) the frequency of maximum energy in kHz, "
                    "(b) the call duration in seconds, (c) the start time in seconds. "
                    'Reply as {"peak_khz": x, "duration_s": y, "start_s": z}.'),
            options=None))
        key.append(dict(case_id=base + "_D", answer=None, start_s=round(q.call_begin - q.win_begin, 3)))
    meta = Q[["image", "species", "individual", "file", "orig", "call_begin", "call_end", "win_begin",
              "peak_khz", "dur_s", "low_khz", "high_khz", "n_focal_in_window", "n_other_species_in_window",
              "other_species_in_window", "n_raw_detector_boxes", "clean"]]
    keydf = pd.DataFrame(key)
    keydf["query_image"] = [c["images"][0] for c in cases]
    keydf = keydf.merge(meta.rename(columns={"image": "query_image", "species": "true_species"}), on="query_image")
    with open(out / "test_cases.jsonl", "w", encoding="utf-8") as fh:
        for c in cases:
            fh.write(json.dumps(c) + "\n")
    keydf.to_csv(out / "answer_key.csv", index=False)
    R[["image", "species", "individual", "file", "orig", "call_begin", "peak_khz", "dur_s"]].to_csv(
        out / "reference_cards.csv", index=False)
    print(f"{len(cases)} test cases from {len(Q)} query images and {len(R)} reference cards")


if __name__ == "__main__":
    main()
