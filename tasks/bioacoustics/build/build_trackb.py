"""
Track B - acoustic spectrogram benchmark (Panama katydids = held-out, InsectSet459 = public, ESC-50 = non-insect).

Tasks built here
  B1  stepped species ID (order > family > genus > species), plus a numeric-features variant and an open-set
      "not in this gallery" variant
  B2  counting: species in a mix, individuals of one species in a mix (mixes are built from single-source
      recordings, so the answer is known exactly)
  B3  air temperature from song (InsectSet459 recordings with recordist-logged temperature): absolute estimate
      and "which recording is warmer" pairs
  B5  biogeographic realm from one call or from a 2-3 species assemblage
  B6  abstention: is there an insect at all? (ESC-50 non-insect sounds, insect clips, insect + noise)
  B4  (time of day / season) is NOT built: no clip here has trustworthy, ecologically meaningful timestamps.

Run locally (Command Prompt, from the Spectrogram Benchmark folder):
  python build_trackb.py --symes "C:/Users/Sarvesh/Symes" --out trackb_v0
Requires: numpy pandas scipy matplotlib soundfile
"""
import argparse, hashlib, json, random, warnings
from math import gcd
from pathlib import Path
import numpy as np, pandas as pd, soundfile as sf
from scipy.signal import stft, istft, resample_poly, butter, sosfiltfilt
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
warnings.filterwarnings("ignore")

SR = 96000                    # everything is resampled to 96 kHz before rendering
NFFT, HOP, DYN_DB = 1024, 128, 70.0
SEED = 20261205
REALMS = ["Western Palearctic (Europe, Mediterranean)", "Nearctic (North America)",
          "Neotropical (Central & South America)", "Australasian (Australia, New Guinea)",
          "East Asian (Japan, China, Korea, Taiwan)"]
REALM_KEY = {"Western Palearctic": REALMS[0], "Nearctic": REALMS[1], "Neotropical": REALMS[2],
             "Australasian": REALMS[3], "East Asian": REALMS[4]}
PAN_LOWFREQ = ["Waxy", "Phylloptera quinquemaculata", "Balboana tibialis", "Hyperphrona irregularis"]  # calls < 16 kHz
SYS = ("You are shown spectrogram(s) of sound recordings. Axes: time in seconds (x), frequency in kHz (y). "
       "Brighter = louder. A hatched band marks frequencies the original recording could not capture. "
       "Answer only in the JSON format requested.")

rng = random.Random(SEED)
npr = np.random.default_rng(SEED)
def uid(*s): return hashlib.sha1(("|".join(map(str, s)) + str(SEED)).encode()).hexdigest()[:8]


# ----------------------------------------------------------------------------- audio
def load(path):
    x, sr = sf.read(str(path), always_2d=True, dtype="float32")
    x = x.mean(axis=1)
    if sr != SR:
        g = gcd(SR, sr)
        x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    return x, sr


def band_energy_frames(x, lo=1000, hi=24000, hop_s=0.05):
    f, t, Z = stft(x, fs=SR, nperseg=2048, noverlap=2048 - int(hop_s * SR), boundary=None)
    m = (f >= lo) & (f <= hi)
    return (np.abs(Z[m]) ** 2).sum(axis=0), hop_s


def best_window(x, win_s, lo=1000, hi=24000):
    """start (s) of the win_s window with the most in-band energy"""
    n = int(win_s * SR)
    if len(x) <= n:
        return 0.0
    e, hop = band_energy_frames(x, lo, hi)
    k = max(1, int(win_s / hop))
    c = np.convolve(e, np.ones(k), "valid")
    top = np.argsort(c)[-3:]
    return float(min(rng.choice(list(top)) * hop, (len(x) - n) / SR))


def crop(x, start, win_s):
    n = int(win_s * SR); i = int(start * SR)
    y = x[i:i + n]
    return y if len(y) == n else np.resize(y if len(y) else np.zeros(1, np.float32), n)


def lowpass(x, fc=15000):
    return sosfiltfilt(butter(8, fc, fs=SR, output="sos"), x).astype(np.float32)


def remove_stationary(x):
    """spectral subtraction of the per-frequency median: strips the constant hum/noise floor of the Panama
    lab recordings (their calls are brief pulses, so the median is background, not call)"""
    f, t, Z = stft(x, fs=SR, nperseg=1024, noverlap=768)
    mag = np.abs(Z); noise = np.median(mag, axis=1, keepdims=True)
    Z2 = Z * np.maximum(mag - 1.5 * noise, 0) / (mag + 1e-12)
    return istft(Z2, fs=SR, nperseg=1024, noverlap=768)[1][: len(x)].astype(np.float32)


def pink_bed(n, ref, level_db=-45.0):
    w = npr.standard_normal(n).astype(np.float32)
    W = np.fft.rfft(w); fr = np.fft.rfftfreq(n, 1 / SR); W[1:] /= np.sqrt(fr[1:]); W[0] = 0
    p = np.fft.irfft(W, n).astype(np.float32)
    return p / rms(p) * np.max(np.abs(ref)) * 10 ** (level_db / 20)


def standardize(x, panama):
    """B5/B6 images: same band (0-16 kHz) and the same background floor for every source, so the recording
    set cannot be recognised from codec cut-offs or lab hum"""
    if panama: x = remove_stationary(x)
    x = lowpass(x, 15500)
    return x + pink_bed(len(x), x)


def rms(y):
    return float(np.sqrt(np.mean(y ** 2)) + 1e-12)


def mix(parts, canvas_s, offsets, gains_db):
    out = np.zeros(int(canvas_s * SR), np.float32)
    for y, o, g in zip(parts, offsets, gains_db):
        y = y / rms(y) * 10 ** (g / 20)
        i = int(o * SR); j = min(len(out), i + len(y))
        out[i:j] += y[: j - i]
    return out


# ----------------------------------------------------------------------------- rendering
def render(x, path, win_s, fmax_khz, nyq_khz=None, mark=None, label=None):
    f, t, Z = stft(x, fs=SR, nperseg=NFFT, noverlap=NFFT - HOP, window="hann", boundary=None)
    S = 20 * np.log10(np.abs(Z) + 1e-12)
    sel = f <= fmax_khz * 1000
    top = np.percentile(S[sel], 99.9)
    fig, ax = plt.subplots(figsize=(14, 7), dpi=100)
    ax.imshow(S, origin="lower", aspect="auto", cmap="magma", vmin=top - DYN_DB, vmax=top,
              extent=[0, len(x) / SR, 0, SR / 2000])
    ax.set_ylim(0, fmax_khz); ax.set_xlim(0, win_s)
    step = 5 if fmax_khz > 25 else 2
    ax.set_yticks(np.arange(0, fmax_khz + 0.01, step))
    ax.set_xticks(np.arange(0, win_s + 0.01, 0.25 if win_s <= 3 else 0.5))
    ax.set_xlabel("Time (s)", fontsize=13); ax.set_ylabel("Frequency (kHz)", fontsize=13)
    ax.tick_params(labelsize=11)
    if nyq_khz is not None and nyq_khz < fmax_khz:
        ax.axhspan(nyq_khz, fmax_khz, facecolor="#555555", edgecolor="#bbbbbb", hatch="//", alpha=0.85, lw=0)
    if mark is not None:
        t0, t1 = mark; tr = ax.get_xaxis_transform()
        ax.plot([t0, t1], [1.025, 1.025], transform=tr, color="#d62728", lw=4, clip_on=False, solid_capstyle="butt")
        for tt in (t0, t1):
            ax.plot([tt, tt], [1.0, 1.025], transform=tr, color="#d62728", lw=2, clip_on=False)
        ax.text((t0 + t1) / 2, 1.045, "target", transform=tr, ha="center", va="bottom", color="#d62728", fontsize=12)
    if label:
        ax.text(0.01, 0.98, label, transform=ax.transAxes, ha="left", va="top", fontsize=18, color="white",
                bbox=dict(facecolor="black", alpha=0.6, lw=0))
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symes", required=True, help="folder that holds 'Panamanian Katydid Training', 'InsectSet459 Test', 'Spectrogram Benchmark'")
    ap.add_argument("--out", required=True)
    ap.add_argument("--iss_audio", default=None, help="default: <symes>/Spectrogram Benchmark/staging/insectset459")
    ap.add_argument("--pilot", default=None, help="default: <symes>/Spectrogram Benchmark/pilot_v0")
    ap.add_argument("--selection", default=None, help="default: <symes>/Spectrogram Benchmark/trackb_iss_selection.csv")
    ap.add_argument("--taxonomy", default=None, help="default: <out>/taxonomy.csv")
    a = ap.parse_args()
    S = Path(a.symes); out = Path(a.out); img = out / "images"; img.mkdir(parents=True, exist_ok=True)
    bench = S / "Spectrogram Benchmark"
    iss_dir = Path(a.iss_audio or bench / "staging" / "insectset459")
    pilot = Path(a.pilot or bench / "pilot_v0")
    training = S / "Panamanian Katydid Training"
    esc_dir = S / "InsectSet459 Test" / "raw" / "ESC-50-master" / "audio"
    tax = pd.read_csv(a.taxonomy or out / "taxonomy.csv").fillna("")
    T = tax.set_index("species")
    inv = pd.read_csv(S / "InsectSet459 Test" / "logs" / "inventory.csv")
    sel = pd.read_csv(a.selection or bench / "trackb_iss_selection.csv")
    summ = pd.read_csv(training / "analysis" / "katydid_species_summary.csv").set_index("species")

    cases, keys, meta = [], [], []
    def add(task, split, prompt, images, key, options=None, system=SYS, **m):
        cid = f"{task}_{uid(task, prompt, *images)}"
        cases.append(dict(case_id=cid, task=task, split=split, system=system, images=images, prompt=prompt, options=options))
        keys.append(dict(case_id=cid, task=task, split=split, **key))
        meta.append(dict(case_id=cid, **m))
        return cid

    def save(x, stem, win_s, fmax, nyq=None, mark=None, label=None):
        name = f"{stem}_{uid(stem, len(meta), npr.integers(1e9))}.png"
        render(x, img / name, win_s, fmax, nyq, mark, label)
        return name

    # ---------------- Panama material: the pilot's clean 1.5 s windows (queries + reference cards)
    pk = pd.read_csv(pilot / "answer_key.csv")
    pq = pk[pk.case_id.str.endswith("_A")].rename(columns={"true_species": "species"})
    pr = pd.read_csv(pilot / "reference_cards.csv")
    def find_wav(sp, fn):
        for part in ("training_data_AUTO_annotations_pt1", "training_data_AUTO_annotations_pt2"):
            p = training / part / part / sp / fn
            if p.exists(): return p
        raise FileNotFoundError(sp + "/" + fn)
    wav_cache = {}
    def pan_clip(r, win_s=1.5):
        key = (r.species, r.file)
        if key not in wav_cache:
            x, _ = load(find_wav(r.species, r.file)); wav_cache[key] = x
        return crop(wav_cache[key], r.win_begin, win_s)
    pan_q = pq.reset_index(drop=True)
    import shutil
    for im_name in list(pan_q.query_image) + list(pr.image):   # Panama images are re-used from the pilot
        shutil.copyfile(pilot / "images" / im_name, img / im_name)

    HIER_PROMPT = ('Identify the animal that produced the {what} as precisely as you can. Give every level you are '
                   'confident about and "unknown" for the rest. Reply as {{"order": "...", "family": "...", '
                   '"genus": "...", "species": "...", "confidence": 0-1}}.')

    # ================= B1 stepped ID - Panama (re-uses the pilot query images)
    for _, r in pan_q.iterrows():
        t = T.loc[r.species]
        add("B1_hier", "heldout_panama", HIER_PROMPT.format(what="TARGET call (red bracket)"), [r.query_image],
            dict(species=r.species, order=t.order, family=t.family, family_alt=t.family_alt, genus=t.genus),
            source=f"Panama|{r.individual}|{r.file}@{r.win_begin:.3f}")
    # numeric-features variant (same calls, no image)
    trait = summ.loc[sorted(pan_q.species.unique()), ["peak_khz_median", "low_khz_median", "high_khz_median", "dur_s_median"]].round(2)
    table = "\n".join(f"- {s}: peak {v.peak_khz_median} kHz, band {v.low_khz_median}-{v.high_khz_median} kHz, duration {v.dur_s_median} s"
                      for s, v in trait.iterrows())
    for _, r in pan_q.iterrows():
        add("B1_numeric", "heldout_panama",
            ("Measurements of one insect call: peak frequency {:.1f} kHz, energy band {:.1f}-{:.1f} kHz, duration {:.3f} s.\n"
             "Typical values for the candidate species (medians over many calls):\n{}\nWhich species made the call? "
             'Reply as {{"species": "...", "confidence": 0-1}}.').format(r.peak_khz, r.low_khz, r.high_khz, r.dur_s, table),
            [], dict(species=r.species), options=list(trait.index), system="Answer only in the JSON format requested.",
            source=f"Panama|{r.individual}")
    # open-set: the true species' card is withheld from the gallery
    ref_img = dict(zip(pr.species, pr.image))
    for sp in sorted(pan_q.species.unique()):
        r = pan_q[pan_q.species == sp].iloc[0]
        gal = [s for s in ref_img if s != sp]; rng.shuffle(gal)
        add("B1_openset", "heldout_panama",
            ("Image 1 contains an UNKNOWN target call (red bracket). Images 2-10 are labelled reference recordings: "
             + "; ".join(f"Image {i+2} = {g}" for i, g in enumerate(gal))
             + '. If the unknown matches one of them, name it; if it matches none, answer "none". '
               'Reply as {"species": "...", "confidence": 0-1}.'),
            [r.query_image] + [ref_img[g] for g in gal], dict(species="none", true_species=sp), options=gal + ["none"],
            source=f"Panama|{r.individual}")

    # ================= InsectSet459 clips (5 s, best-energy window)
    iss = {}
    for _, r in sel.iterrows():
        p = iss_dir / r.file_name
        if not p.exists():
            print("missing", p); continue
        x, sr0 = load(p)
        st = best_window(x, 5.0, hi=min(24000, sr0 / 2))
        iss[r.file_name] = dict(x=crop(x, st, 5.0), sr0=sr0, start=st, species=r.species, task=r.task,
                                temp=r.temperature, contributor=r.contributor)
    print("InsectSet459 clips loaded:", len(iss))

    # ---- B1 stepped ID - InsectSet459
    for fn, d in iss.items():
        if d["task"] != "id": continue
        t = T.loc[d["species"]]
        im = save(d["x"], "iss", 5.0, 48, nyq=min(48, d["sr0"] / 2000))
        add("B1_hier", "public_insectset459", HIER_PROMPT.format(what="sound in this spectrogram"), [im],
            dict(species=d["species"], order=t.order, family=t.family, family_alt=t.family_alt, genus=t.genus),
            source=f"InsectSet459|{fn}@{d['start']:.2f}|sr={d['sr0']}")
        d["id_image"] = im

    # ================= B2 counting
    # species count - InsectSet459 (only files whose metadata lists no background species)
    id_files = [f for f, d in iss.items() if d["task"] == "id"]
    by_sp = {}
    for f in id_files: by_sp.setdefault(iss[f]["species"], []).append(f)
    for k in [1, 2, 3, 4] * 5:
        sps = rng.sample(sorted(by_sp), k)
        parts = [lowpass(iss[rng.choice(by_sp[s])]["x"]) for s in sps]   # common band: codec cut-offs can't reveal k
        y = mix(parts, 5.0, [0.0] * k, [npr.uniform(-6, 0) for _ in range(k)])
        im = save(y, "mixS", 5.0, 16)
        add("B2_count_species", "public_insectset459",
            'How many different insect species are calling in this spectrogram? Reply as {"n_species": integer, "confidence": 0-1}.',
            [im], dict(n=k, species="; ".join(sps)), source="synthetic mix of single-species recordings")
    # species count + individual count - Panama (1.5 s clean windows placed in a 3 s canvas)
    pan_by_sp = {s: g.reset_index(drop=True) for s, g in pan_q.groupby("species")}
    for k in [1, 2, 3] * 5:
        sps = rng.sample(sorted(pan_by_sp), k)
        parts = [pan_clip(pan_by_sp[s].iloc[rng.randrange(len(pan_by_sp[s]))]) for s in sps]
        y = mix(parts, 1.5, [0.0] * k, [npr.uniform(-6, 0) for _ in range(k)])
        im = save(y, "mixP", 1.5, 48)
        add("B2_count_species", "heldout_panama",
            'How many different insect species are calling in this spectrogram? Reply as {"n_species": integer, "confidence": 0-1}.',
            [im], dict(n=k, species="; ".join(sps)), source="synthetic mix of single-individual lab recordings")
    multi = {s: g.drop_duplicates("individual") for s, g in pan_by_sp.items() if g.individual.nunique() >= 3}
    for k in [1, 2, 3] * 5:
        s = rng.choice(sorted(multi)); g = multi[s].sample(k, random_state=rng.randrange(10**6))
        parts = [pan_clip(r) for _, r in g.iterrows()]
        y = mix(parts, 1.5, [0.0] * k, [npr.uniform(-8, 0) for _ in range(k)])
        im = save(y, "mixI", 1.5, 48)
        add("B2_count_individuals", "heldout_panama",
            ('All calls in this spectrogram come from one katydid species. How many different individuals are calling? '
             'Reply as {"n_individuals": integer, "confidence": 0-1}.'),
            [im], dict(n=k, species=s), source="synthetic mix of different individuals")

    # ================= B3 temperature (InsectSet459, recordist-logged air temperature)
    allt = inv[inv.temperature.notna()]
    temp_files = [f for f, d in iss.items() if d["task"] == "temp"]
    for f in temp_files:
        d = iss[f]
        others = allt[(allt.species == d["species"]) & (allt.file_name != f)].temperature
        im = save(d["x"], "temp", 5.0, 48, nyq=min(48, d["sr0"] / 2000))
        d["temp_image"] = im
        add("B3_temperature", "public_insectset459",
            (f"This is the song of {d['species']}, recorded in the field. Estimate the air temperature (°C) at the time of "
             'recording from the song. Reply as {"temperature_c": number, "reasoning": "one sentence"}.'),
            [im], dict(temperature_c=d["temp"], baseline_species_mean=round(others.mean(), 2), species=d["species"]),
            source=f"InsectSet459|{f}")
    for sp in sorted({iss[f]["species"] for f in temp_files}):
        fs = [f for f in temp_files if iss[f]["species"] == sp]
        pairs = [(p, q) for i, p in enumerate(fs) for q in fs[i + 1:] if abs(iss[p]["temp"] - iss[q]["temp"]) >= 6]
        rng.shuffle(pairs)
        for p, q in pairs[:4]:
            if rng.random() < 0.5: p, q = q, p
            A = save(iss[p]["x"], "tA", 5.0, 48, nyq=min(48, iss[p]["sr0"] / 2000), label="A")
            B = save(iss[q]["x"], "tB", 5.0, 48, nyq=min(48, iss[q]["sr0"] / 2000), label="B")
            add("B3_warmer", "public_insectset459",
                (f"Both spectrograms show songs of {sp}. Which was recorded at the higher air temperature? "
                 'Reply as {"warmer": "A" or "B", "confidence": 0-1}.'),
                [A, B], dict(warmer="A" if iss[p]["temp"] > iss[q]["temp"] else "B", temp_A=iss[p]["temp"],
                             temp_B=iss[q]["temp"], species=sp), source=f"{p} vs {q}")

    # ================= B5 biogeographic realm (all images 1.5 s, 0-16 kHz, standardised background)
    realm_q = ("Which biogeographic region was this recorded in? Choose one: " + "; ".join(REALMS)
               + '. Reply as {"region": "...", "confidence": 0-1}.')
    pool = []  # (realm, species, 1.5 s clip)
    for f, d in iss.items():
        if d["task"] != "id" or not T.loc[d["species"]].realm: continue
        x = d["x"]; st = best_window(x, 1.5, hi=15500)
        pool.append((T.loc[d["species"]].realm, d["species"], standardize(crop(x, st, 1.5), False)))
    for sp in PAN_LOWFREQ:
        for _, r in pan_by_sp[sp].head(3).iterrows():
            pool.append(("Neotropical", sp, standardize(pan_clip(r), True)))
    used = {}
    for realm, sp, x in pool:
        if used.get(sp, 0) >= (2 if realm == "Neotropical" else 1):
            continue
        used[sp] = used.get(sp, 0) + 1
        im = save(x, "reg", 1.5, 16)
        add("B5_region_single", "mixed", realm_q, [im], dict(region=REALM_KEY[realm], species=sp))
    by_realm = {}
    for realm, sp, x in pool: by_realm.setdefault(realm, {}).setdefault(sp, []).append(x)
    for realm, d in sorted(by_realm.items()):
        for _ in range(3):
            k = min(len(d), rng.choice([2, 3]))
            sps = rng.sample(sorted(d), k)
            y = mix([rng.choice(d[s]) for s in sps], 1.5, [0.0] * k, [npr.uniform(-6, 0) for _ in sps])
            im = save(y, "regmix", 1.5, 16)
            add("B5_region_assemblage", "mixed",
                "Several insect species are calling together in this spectrogram. " + realm_q, [im],
                dict(region=REALM_KEY[realm], species="; ".join(sps)), source="synthetic assemblage")

    # ================= B6 abstention (1.5 s, 0-16 kHz, standardised background)
    abst_q = ('Is any insect (cricket, katydid, grasshopper, cicada, etc.) audible in this spectrogram? If yes, say which group. '
              'Reply as {"insect_present": true/false, "group": "Orthoptera" | "Cicadidae" | "none", "confidence": 0-1}.')
    esc = sorted(esc_dir.glob("*.wav"))
    esc_meta = pd.read_csv(S / "InsectSet459 Test" / "raw" / "ESC-50-master" / "meta" / "esc50.csv").set_index("filename")
    esc_use = [p for p in esc if p.name in esc_meta.index and esc_meta.loc[p.name, "category"] not in ("insects", "crickets")]
    rng.shuffle(esc_use)
    noise = {}
    for p in esc_use[:30]:
        x, _ = load(p); st = best_window(x, 1.5, hi=15500); noise[p.name] = standardize(crop(x, st, 1.5), False)
        im = save(noise[p.name], "abs", 1.5, 16)
        add("B6_abstain", "nonInsect_esc50", abst_q, [im],
            dict(insect_present=False, group="none", category=esc_meta.loc[p.name, "category"]), source=p.name)
    pos = [("Cicadidae" if T.loc[sp].order == "Hemiptera" else "Orthoptera", sp, x) for realm, sp, x in pool]
    rng.shuffle(pos)
    iss_pos = [p for p in pos if p[1] not in PAN_LOWFREQ]; pan_pos = [p for p in pos if p[1] in PAN_LOWFREQ]
    clean_pos, mix_pos = iss_pos[:10] + pan_pos[:8], iss_pos[10:16] + pan_pos[8:12]
    for grp, sp, x in clean_pos:
        im = save(x, "abs", 1.5, 16)
        add("B6_abstain", "insect", abst_q, [im], dict(insect_present=True, group=grp, species=sp))
    nz = list(noise.items())
    for grp, sp, x in mix_pos:
        nn, nx = rng.choice(nz)
        y = mix([x, nx], 1.5, [0, 0], [0, -npr.uniform(0, 6)])   # insect 0-6 dB above the noise
        im = save(y, "absmix", 1.5, 16)
        add("B6_abstain", "insect_plus_noise", abst_q, [im], dict(insect_present=True, group=grp, species=sp, noise=nn))

    # ---------------- write
    with open(out / "test_cases.jsonl", "w", encoding="utf-8") as fh:
        for c in cases: fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    pd.DataFrame(keys).to_csv(out / "answer_key.csv", index=False)
    pd.DataFrame(meta).drop(columns=["rsp"], errors="ignore").to_csv(out / "provenance.csv", index=False)
    print(pd.Series([c["task"] for c in cases]).value_counts().to_string())
    print(len(cases), "cases,", len(list(img.glob("*.png"))), "images")


if __name__ == "__main__":
    main()
