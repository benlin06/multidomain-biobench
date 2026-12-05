# Results

Every model has one folder with the same files, and `comparison.csv` compares them on all four
tasks.

## Comparison

| Model | Epigenetics (85) | Cancer dependency (100) | Microbiome (250) | Bioacoustics composite, 0–100 | Bioacoustics cases answered |
|---|---:|---:|---:|---:|---:|
| kimi-k3.1-pro | 76.5% | 87.0% | 27.6% | 32.2 | 639 of 639 |
| deepseek-v4.1-flash | 72.9% | 85.0% | 23.2% | 23.4 | 639 of 639 |
| glm | 76.5% | 81.0% | 18.4% | 27.3 | 639 of 639 |
| qwen3.8-2.4t | 75.3% | 81.0% | 12.8% | – | – |

– means the model was not run on that task. Chance is 20% on epigenetics, cancer dependency and
microbiome. Answers that could not be read count as wrong.

- **Not every model ran every task.** Bioacoustics was not run with Qwen.
- **Two rows combine model versions.** Bioacoustics was run with a different version than the
  other three tasks. Each answer in `raw_outputs.jsonl` records the exact model ID.
  - `glm`: `zai-org/GLM-5.3-Flash` (epigenetics, cancer dependency, microbiome) and
    `zai-org/GLM-5.4` (bioacoustics).
  - `deepseek-v4.1-flash`: `deepseek-ai/DeepSeek-V4.1-Flash` and, for bioacoustics,
    `deepseek-ai/DeepSeek-V4.1-Flash-1017`.
- **Microbiome** scores are from a 250-profile run (50 per class) whose raw answers were not
  kept. They are marked `stored` in `comparison.csv` and cannot be regraded.
- **Bioacoustics composite** weights four skill groups (identification 35, reference matching
  20, ecological inference 30, abstention and reliability 15), each scored against its
  chance or naive baseline. Per-item values are in each model's
  `bioacoustics_stored_composite.json`.
- Epigenetics scores for kimi-k3.1-pro and qwen3.8-2.4t are lower here than in encode-bio-bench
  (77.6% and 78.8% there). That repo's grader guessed an answer from responses that were cut off
  before an `ANSWER:` line; this grader scores those as unparsed.

## Bioacoustics detail

639 cases per model (439 Track B, 200 pilot). `comparison.csv` has one headline
score per sub-task; every measure is in each model's `summary.json`.

| Measure | kimi-k3.1-pro | glm | deepseek-v4.1-flash |
|---|---:|---:|---:|
| Stepped ID score, Panama (held-out) | 29.8% | 1.0% | 0.0% |
| Stepped ID score, InsectSet459 (public) | 23.4% | 9.6% | 2.3% |
| Species from call numbers, no image (chance 10%) | 70.0% | 70.0% | 68.0% |
| Says "none" when the species is absent | 20.0% | 20.0% | 60.0% |
| Which recording is warmer (chance 50%) | 41.7% | 33.3% | 45.8% |
| Region from one call (chance 20%) | 31.6% | 10.5% | 36.8% |
| Insect present or not (chance 50%) | 62.1% | 69.0% | 62.1% |
| Pilot A: species from names only (chance 10%) | 16.0% | 8.0% | 10.0% |
| Pilot B: pick from 4 references (chance 25%) | 84.0% | 82.0% | 48.0% |
| Pilot C: match a 10-species gallery (chance 10%) | 86.0% | 76.0% | 36.0% |
| Pilot D: peak frequency within 2 kHz | 84.0% | 78.0% | 50.0% |

## Files

- `comparison.csv`: one row per model, task and subset. Bioacoustics has one headline measure
  per sub-task plus the composite. Columns: `model`,
  `task`, `subset`, `measure`, `value`, `n`, `correct`, `unparsed`, `source` (`graded` from the
  raw answers, or `stored`). Written by `scripts/run_grader.py`.
- `combined_scores.png`: the combined-score graph in the main README (four tasks, 1/4 weight
  each; `combined` rows in `comparison.csv`). Drawn by `scripts/plot_combined.py`.
- `<model>/raw_outputs.jsonl`: every answer the model gave, one per line: `task`, `id`, `model`,
  `response`. Epigenetics and cancer dependency answers come from
  [encode-bio-bench](https://github.com/garrettnlee/encode-bio-bench) and
  [depmap-bio-bench](https://github.com/garrettnlee/depmap-bio-bench).
- `<model>/summary.json`: that model's scores for every task. Written by `scripts/run_grader.py`.
- `<model>/microbiome_stored_summary.json`: the stored microbiome scores, with per-class and
  per-study detail.
- `<model>/bioacoustics_stored_composite.json`: the bioacoustics composite score and its
  per-item values, from the original run. `run_grader.py` does not rebuild it.
