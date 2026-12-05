# Katydid spectrogram benchmark — pilot v0

Can a frontier model tell which katydid species made a call just by looking at a spectrogram?

This pilot covers **Tier 1** only: clean calls from the expert-reviewed *Panamanian Katydid Training* recordings. Tier 2, the BCI soundscapes, is described below and is folded into Track B (`../README.md`). It is waiting on the audio files.

## What is in this folder

| File | What it is | Give it to the model? |
|---|---|---|
| `images/q_*.png` | 50 query spectrograms: 10 species × 5 calls | yes |
| `images/ref_*.png` | 10 labelled reference cards, one per species | yes (formats B and C only) |
| `test_cases.jsonl` | 200 test cases: system text, prompt, image list, options | yes |
| `answer_key.csv` | correct answer and full provenance for every case | **never** |
| `reference_cards.csv` | which recording each reference card came from | no |
| `reference_cards_overview.png` | all 10 reference cards on one page, for you to look at | no |
| `build_pilot.py` | rebuilds everything from the training folder | — |
| `score.py` | scores model answers against the key | — |

## Species in the pilot

Waxy, *Phylloptera quinquemaculata*, *Anaulacomera spatulata*, *A. wallace*, *A. goat*, *Steirodon stalii*, *Copiphora brevirostris*, *Hyperphrona irregularis*, *Balboana tibialis* and *Agraecia festae*.

These were chosen for two reasons. All ten are among the most-detected classes in the BCI soundscapes, so Tier 1 and Tier 2 share a label set. The set also contains three pairs or groups that are built to be confused:

- the three *Anaulacomera* species: all around 25–27 kHz, about 0.1 s, two pulses
- Waxy vs *P. quinquemaculata*: both double pulses at 11–15 kHz
- *Hyperphrona* vs *Balboana*: both around 15 kHz

## The four formats

Each query image is used in all four formats.

| Format | The model sees | It must | Chance |
|---|---|---|---|
| **A** names only | the query, plus a list of the 10 species names | name the species | 10% |
| **B** 4-way with references | the query, plus 4 labelled reference cards (the true species, its nearest look-alike, 2 random) | pick the matching card | 25% |
| **C** full gallery | the query, plus all 10 labelled reference cards | name the species and a runner-up | 10% |
| **D** measurement | the query only | estimate peak kHz, call duration and start time | — |

A tests what the model already knows about these species. Most of them have barely any published spectrograms, and some only have lab nicknames like "goat", "wallace" and "Waxy", so expect results near chance.

B and C test visual matching against an in-context field guide, which is how a human would do this. **These are the main score.**

D tells you *why* a model fails. A model that can't read 39 kHz off the y-axis will fail at ID because of perception, not taxonomy.

## Rendering spec (fixed for every image, every version)

- **Window:** 1.5 s of 96 kHz audio, 0–48 kHz shown on a linear axis
- **STFT:** Hann window, NFFT 1024 (93.75 Hz bins), hop 128 (1.33 ms)
- **Scale:** dB, 70 dB dynamic range below the window's 99.9th percentile, magma colormap, 1400 × 700 px
- **Axes:** labelled ticks every 5 kHz and 0.25 s, faint gridlines every 10 kHz
- **Target marker:** a red bracket above the plot marks the target call. Other insects can be in the window, as they would be in the field.
- **What the image doesn't show:** no title and no species text. Filenames are random hashes. The original filenames contain species names, so they are never shown.

## Leakage rules

1. **Split by individual.** The individual is the `Original File` prefix before `___`, e.g. `Subria sylvestris 1 20110330`. The reference card for a species always comes from a different individual than every query of that species.
2. **Windows stay inside one recording.** A window never crosses a splice between source recordings inside a `combined_XX.wav`.
3. **Only reviewer-confirmed boxes count.** Untouched auto-detector boxes are exactly 1.0 s long and carry the detector's guess (81% of non-focal boxes). Only reviewer-edited boxes are treated as evidence of another species. A query is dropped if a reviewer-edited box for another species, or an X box, overlaps the target call.
4. **Reference cards are good exemplars.** Each card is taken from the highest-SNR clean individual, like a field-guide plate.

## Scoring

Run:

`python score.py --key answer_key.csv --responses responses.jsonl`

Each line of `responses.jsonl` is `{"case_id", "model", "response"}`, where `response` is the model's raw text. The script reports:

- **A, B, C:**
  - accuracy, and accuracy averaged across species
  - top-2 for C
  - how often the model picked the hard look-alike in B
  - mean confidence when right vs when wrong
  - share of invalid JSON
  - a confusion matrix for C
- **D:**
  - share of peak estimates within ±2 kHz, and mean absolute error
  - share of durations within 1.5×
  - share of start times within 100 ms

The scorer has been checked with an oracle (100% everywhere) and with random answers (A 6%, B 28%, C 10%).

Comparisons worth adding:

- a constant-guess baseline for D
- your own CNN classifier on the same windows
- ideally one or two people from the Symes lab on a 50-image subset, as the human ceiling

## Tier 2: BCI soundscapes

These are now part of **Track B**; see `../README.md`.

**Source.** 25 units, 15-min files at 96 kHz, from 2024-02 to 2025-01. There are 14.2 M human-annotated detections after cleaning.

**How the labels were made.** Every box spans the same 6.8–47.4 kHz band and carries a score of 0.90 or higher. Ask Dr. Symes how the annotation was done so the paper can describe it.

**What's needed.** The soundscape audio isn't in the connected folders yet. Once it is, it will feed:

- real chorus counts (B2)
- time of day and season (B4)
- multi-species windows

**Label quirks to handle:**

- `Anaulacomera wallace or Hetaira` is a compound class. Accept either name.
- The units excluded as recorder faults in REPORT.md stay excluded: U9 P10/P11, U1 P9 and U18 P1.

**MP3 warning.** If the soundscapes arrive as MP3, nothing above 24 kHz survives. Check the frequency ceiling first.

## Known issues to check

- **Mixed labels in *Hyperphrona irregularis*.** The folder includes individuals named `Hyperphrona sp 2`, `Hyperphrona sp 3` and `Hyperphrona sp2 larger spots on wings`. These may not all be *H. irregularis*. One query is `Copiphora wtf pink 1793`, which is worth confirming.
- **Repeated individuals.** Some species have only 3–4 individuals with clean windows, so a few individuals appear in two queries. This is visible in `answer_key.csv`.
- **Long trains in *Agraecia festae*.** The reviewed boxes cover whole call trains, so its target bracket often spans the full window.
- **Species left out.** *Hetaira smaragdina*, *Anaulacomera darwinii*, *Ischnomela* and *Itarissa* have no reviewed files yet, so they can't be in Tier 1.

## Scaling to the full benchmark

57 species have reviewed focal calls, and 36 of them have 5 or more individuals. Adding species is a one-line change to `PILOT` in `build_pilot.py` (the `combined_XX.wav` files it uses).

The suggested v1 is 36 species × 10 queries (360 query images). With 36 species, format C needs a smaller gallery to stay within image limits: 10 cards, made up of the true species plus 9 nearest look-alikes.
