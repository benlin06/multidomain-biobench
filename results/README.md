# Results

## Epigenetics and cancer dependency

| Model | Epigenetics (85) | Cancer dependency (100) |
|---|---:|---:|
| kimi-k3.1-pro | 76.5% | 87.0% |
| glm-5.3-flash | 76.5% | 81.0% |
| qwen3.8-2.4t | 75.3% | 81.0% |
| deepseek-v4.1-flash | 72.9% | 85.0% |

Chance is 20% on five-choice items. Answers that could not be parsed count as wrong; the
counts are in `comparison.csv`.

## Microbiome

250 profiles (50 per class), five classes, chance 20%. Scores only; see `microbiome_earlier_run/`.

| Model | Accuracy | Unparsed |
|---|---:|---:|
| kimi-k3.1-pro | 27.6% | 7/250 |
| deepseek-v4.1-flash | 23.2% | 1/250 |
| glm-5.3-flash | 18.4% | 56/250 |
| qwen3.8-2.4t | 12.8% | 81/250 |

## Bioacoustics

Run with a different set of models (439 Track B cases and 200 pilot cases each). All rows are in
`bioacoustics/summary.csv`.

| Measure | deepseek-flash | glm54 | kimi-k31-pro |
|---|---:|---:|---:|
| Stepped ID score, Panama (held-out) | 0.0% | 1.0% | 29.8% |
| Stepped ID score, InsectSet459 (public) | 2.3% | 9.6% | 23.4% |
| Species from call numbers, no image | 68.0% | 70.0% | 70.0% |
| Which recording is warmer (chance 50%) | 45.8% | 33.3% | 41.7% |
| Region from one call (chance 20%) | 36.8% | 10.5% | 31.6% |
| Insect present or not (chance 50%) | 62.1% | 69.0% | 62.1% |
| Pilot: species from names only (chance 10%) | 10.0% | 8.0% | 16.0% |
| Pilot: species with reference gallery (chance 10%) | 36.0% | 76.0% | 86.0% |

## Files

- `bioacoustics/`: raw answers (`*.jsonl`) and score tables (`*.csv`, start with `summary.csv`)
  for the bioacoustics task.
- `<model>/raw_outputs.jsonl`: the model's full answer to each item. Copied from the runs in
  [encode-bio-bench](https://github.com/garrettnlee/encode-bio-bench) and
  [depmap-bio-bench](https://github.com/garrettnlee/depmap-bio-bench).
- `<model>/summary.json`, `comparison.csv`: scores, written by `scripts/run_grader.py`.
- `microbiome_earlier_run/`: scores from a 250-profile run (50 per class). Its raw answers and
  the list of sampled profiles were not kept, so `run_grader.py` cannot regrade it and it is
  not in `comparison.csv`.

Epigenetics scores for kimi-k3.1-pro and qwen3.8-2.4t are lower here than in encode-bio-bench
(77.6% and 78.8% there). That repo's grader guessed an answer from responses that were cut off
before an `ANSWER:` line; this grader scores those as unparsed.
