# Track B: ecological reasoning from insect acoustic signals

**Benchmark question.** Can a frontier vision-language model, looking only at a spectrogram, work out:

- what made a sound, at increasing taxonomic resolution
- how many animals are calling
- how warm it was
- roughly where on Earth the recording was made
- whether there is an insect in it at all

All of this is scored against ground truth that does not depend on any model. Every answer in `answer_key.csv` is built by `build_trackb.py` directly from the human labels (Panama Raven annotations, InsectSet459 uploader labels and recordist temperatures) plus our own `taxonomy.csv`. No classifier is used anywhere.

**What the benchmark adds.** Bioacoustic benchmarks already exist; they are listed under prior work below. This one adds four things:

- **Held-out tropical data.** It uses unpublished Panamanian katydid recordings (Symes lab) at 96 kHz, many of them ultrasonic.
- **Stepped grading that allows abstention.** Answers are graded at order, family, genus and species, and a model may answer "unknown" at any level.
- **Checkable "conditions" tasks.** Air temperature is judged against temperature logged at recording time, and region against species' native ranges.
- **Explicit abstention.** Some clips contain no insect, including birds and frogs. Other images include a species that is missing from the reference gallery.

## Data

| Split | Source | Ground truth | Contamination risk |
|---|---|---|---|
| **heldout_panama** | *Panamanian Katydid Training*: Symes lab recordings, 2007–2018, 96 kHz, Raven tables reviewed by an expert | Human-annotated call boxes and species. Individual = recording session. | Low: the recordings are **unpublished** (confirmed). |
| **public_insectset459** | InsectSet459 (Faiß, Ghani & Stowell 2026, *Sci. Data*), recordings from xeno-canto and iNaturalist, MP3 and WAV at 8–384 kHz | Uploader species labels. Recordist-logged air temperature for 4,908 files. **Cases are drawn only from the Train split.** | High: on Zenodo since 2025, and the source recordings are public. |
| nonInsect_esc50 | ESC-50 (all classes except *insects* and *crickets*) | Sound category | High, but only used as negatives |

Reporting public and held-out results side by side is the contamination control. A model that does much better on InsectSet459 than on Panama is probably partly recalling the public data.

The BCI soundscape detections (14.2 M labels, 25 units, 2024–25) are human-annotated and are the natural source for v1 chorus-count and time-of-day tasks. Their audio is not in the connected folders yet, so they aren't used here.

## Tasks in `trackb_v0` (439 cases, 413 images)

| Task | n | What the model sees | What it must say | Scored by |
|---|---|---|---|---|
| **B1_hier** | 50 Panama + 96 InsectSet459 (32 species × 3 recordists) | One spectrogram | Order, family, genus and species; "unknown" allowed at any level | Stepped score (consecutive correct levels ÷ levels that can be scored), accuracy per level, and the share of answers that **committed to a wrong** answer at each level |
| **B1_numeric** | 50 Panama | **No image.** The call's peak, band and duration as numbers, plus each species' median values | Species | Accuracy. Compare with the image formats for the same calls. |
| **B1_openset** | 10 Panama | Query plus a 9-card gallery that **leaves out** the true species | "none" | Accuracy |
| **B2_count_species** | 20 InsectSet459 + 15 Panama | A mix of 1–4 single-species recordings | Number of species | Exact match, MAE |
| **B2_count_individuals** | 15 Panama | A mix of 1–3 individuals of one species | Number of individuals | Exact match, MAE |
| **B3_temperature** | 48 (6 species × 8, Train split, temperatures stratified across each species' range) | Song spectrogram plus the species name | Air temperature in °C | MAE against the logged value, compared with the baseline below |
| **B3_warmer** | 24 pairs, same species, ΔT ≥ 6 °C | Two spectrograms | Which recording is warmer | Accuracy (chance 50%) |
| **B5_region_single** | 38 | One call | One of 5 biogeographic realms | Accuracy, per realm and excluding Neotropical |
| **B5_region_assemblage** | 15 | 2–3 species from the same realm calling together | Realm | Same as above |
| **B6_abstain** | 30 non-insect, 18 insect, 10 insect mixed with noise | One clip | Insect present? If so, Orthoptera or Cicadidae | False-alarm rate (overall and on birds and frogs), miss rate (clean and noisy), group accuracy |

**Baseline for B3_temperature.** The baseline predicts the mean logged temperature of all other recordings of the same species. Its MAE is printed by `score_trackb.py`. A model that doesn't beat that isn't reading pulse rate.

**B4 (time of day and season) is not built.** None of these clips has a timestamp that says anything ecological. The Panama training recordings were made in cages, and the InsectSet459 metadata has no time field. It becomes buildable from the BCI soundscapes, using Panama-local time from the filenames and the sunrise and sunset columns already in your environment table. Score it as night vs dawn/dusk vs day, plus wet vs dry season.

**Temperature is InsectSet459-only.** Panama only has daily maximum and minimum temperatures, which is too coarse for a night-time call. Hourly BCI air-temperature records from STRI's physical monitoring program would make a Panama version possible.

## Ground truth and grading rules

- **Taxonomy (`taxonomy.csv`).**
  - Order comes from the InsectSet459 group: Cicadidae → Hemiptera.
  - Family is assigned from genus using the Orthoptera Species File placement. Nemobiinae and Trigonidiinae fall in Trigonidiidae, and "Gryllidae" is also accepted as the older placement.
  - Five genera are flagged `verify` and don't count at family level: *Helicocercus*, *Liara*, *Zvenella*, *Pseudosubria* and *Vichetia*.
  - Waxy has no genus, so it is scored at order, family and species only.
- **Realm.** Assigned per species from its native range. *Acheta domesticus* (cosmopolitan) and *Gryllus bimaculatus* (spans several realms) have no realm and are left out of B5.
- **Mixes are synthetic, so counts are exact.** Each part comes from a single-source recording: one caged individual for Panama, and one file with no listed background species for InsectSet459. Panama parts are overlaid in a 1.5 s window and InsectSet459 parts in a 5 s window, so there are no visible clip edges. InsectSet459 parts are all low-passed at 15 kHz, so differing codec cut-offs can't reveal how many files went into a mix.
- **Images for B5 and B6 are made uniform** so the image doesn't reveal which dataset it came from. Every source is shown at 0–16 kHz, low-passed at 15.5 kHz, with the same pink-noise floor. Panama clips also have their stationary lab hum removed by spectral subtraction. A residual cue remains: Panama calls are short pulses on a quiet background. **Report B5 both per realm and excluding Neotropical.**
- **Rendering.** All audio is resampled to 96 kHz, then:
  - STFT with NFFT 1024 and hop 128
  - 70 dB dynamic range, magma colormap
  - labelled axes
  - a hatched band above the original recording's Nyquist frequency, so the model knows which part of the image holds no data
- **Leakage controls.**
  - Image filenames are random hashes.
  - Source filenames, which contain species names, appear only in `answer_key.csv` and `provenance.csv`.
  - Panama splits are by individual, as in the pilot.
  - All InsectSet459 clips (ID and temperature) come from its **Train** split, with different recordists where possible. Panama clips come from *Panamanian Katydid Training*.

## Baselines

| Baseline | Number | Where it comes from |
|---|---|---|
| Chance | B1_openset 10%, B3_warmer 50%, B5 20%, B6 50% | Design |
| Constant guess | B2 "always 2": MAE 0.67 (Panama), 1.0 (InsectSet459). B3 species mean: MAE printed by the scorer | `score_trackb.py` |
| Human expert | **To run.** 50 Panama images, 1–2 Symes-lab members | Ceiling |

These baselines come from the answer key itself, not from any model. They are the floor: they show what score you get without reading the spectrogram, so a model's number means something. No classifier baseline is used.

## Prior work

| Prior work | What it covers | What this benchmark adds |
|---|---|---|
| **BEANS** (Hagiwara et al. 2023) | Standard classification and detection benchmark for animal sounds | Images rather than audio, and insects |
| **BEANS-Zero / NatureLM-audio** (Robinson et al., ICLR 2025) | Audio-language model benchmark. Already includes genus/family classification and individual counting, so those are **not** new on their own. | Spectrograms as images for general VLMs; held-out unpublished tropical ultrasonic katydids; temperature against logged values; realm from an assemblage; abstention against non-insects and against an incomplete gallery; stepped grading that rewards saying "unknown" |
| **InsectSet459** (Faiß, Ghani & Stowell 2026) | Data, plus CNN baselines | Uses its Train split as the public half |
| **BirdCLEF** (annual) | Bird-only, audio-only classification | — |

## How to run

**First time only**, from the Spectrogram Benchmark folder in Command Prompt:

```
python unpack_images.py
pip install anthropic openai google-genai pandas
set ANTHROPIC_API_KEY=sk-ant-...
```

Use `OPENAI_API_KEY` or `GEMINI_API_KEY` for the other providers. `set` only lasts for that Command Prompt window.

**1. Smoke test.** This runs 10 random cases, about 1–2 minutes:

```
python run_benchmark.py --set trackb_v0 --provider anthropic --model claude-opus-5-5 --limit 10
```

Open `results\trackb_v0__claude-opus-5-5.jsonl` and check that the answers are JSON.

**2. Full run.** Re-running the same command without `--limit` resumes and skips cases already answered:

```
python run_benchmark.py --set trackb_v0 --provider anthropic --model claude-opus-5-5
python run_benchmark.py --set pilot_v0  --provider anthropic --model claude-opus-5-5
```

For other models, use `--provider openai` or `--provider gemini` with `--model` set to the model ID your account lists.

**3. Score:**

```
python score_trackb.py --key trackb_v0/answer_key.csv --responses results/trackb_v0__claude-opus-5-5.jsonl
python pilot_v0/score.py --key pilot_v0/answer_key.csv --responses results/pilot_v0__claude-opus-5-5.jsonl
```

To compare models, concatenate their result files and score once. The scorers group by `model`.

**Volume.**

- Track B: 439 requests and 503 images, about 0.7 M input tokens per model.
- Pilot: 200 requests and 900 images, about 1.2 M.

Check your provider's per-token price before the full run.

**Practical notes.**

- `--workers 4` sends 4 requests at once. Lower it if you hit rate limits.
- Failed cases are written to `*.errors.jsonl` and retried on the next run.
- `--tasks B3_temperature,B3_warmer` runs a subset.
- The runner adds an "Image k:" label before each image, so prompts that refer to "Image 2" are unambiguous.

**Checks done.**

- **Anthropic and OpenAI:** the request formats were checked against the SDKs with a mocked server.
- **Gemini:** not tested against a live API, so do a `--limit 10` run first.
- **End to end:** the whole pipeline (runner → results file → both scorers) ran with `--provider dummy`.

**Rebuild or extend.**

```
python build_trackb.py --symes "C:/Users/Sarvesh/Symes" --out trackb_v0
```

This needs `copy_for_benchmark.py` to have been run, plus `pip install soundfile`. To add species, add recordings to both `trackb_iss_selection.csv` and `trackb_insectset459_files.csv`, then re-run the copy and the build.

## Data availability and reproducibility

This repository contains the benchmark code, task definitions (`test_cases.jsonl`), answer keys, taxonomy, selection lists and model scores. It does **not** contain the spectrogram images or the audio:

- **Spectrogram images** (`trackb_v0/images/`, `pilot_v0/images/`) are not included. They are rebuilt from the audio by `build_trackb.py` and `pilot_v0/build_pilot.py`.
- **Panamanian katydid recordings** (Symes lab) are unpublished and are not distributed here.
- **InsectSet459** (Faiß, Ghani & Stowell 2026) and **ESC-50** are public; the exact files used are listed in `trackb_iss_selection.csv` and `trackb_insectset459_files.csv`.

To reproduce the benchmark, or to obtain the images or the Valkyrie task packages, contact the author: **Sarvesh Prabhu, sp2572@cornell.edu**.

## Known issues

- **Labels.**
  - InsectSet459 labels are uploader IDs; some iNaturalist IDs are wrong.
  - The *Hyperphrona* "sp 2/sp 3" individuals noted in the pilot also appear here.
- **B3 recordists may be uneven.** Logged temperatures come mostly from a few xeno-canto recordists. Check `provenance.csv` after the rebuild and report B3 with and without any recordist who supplied a large share.
- **Synthetic mixes.** B2 mixes are synthetic. Real BCI chorus windows, with counts from the human annotations, should replace or supplement them in v1.
