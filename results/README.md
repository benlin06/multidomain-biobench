# Results

| Model | Epigenetics (85) | Cancer dependency (100) |
|---|---:|---:|
| kimi-k3.1-pro | 76.5% | 87.0% |
| glm-5.3-flash | 76.5% | 81.0% |
| qwen3.8-2.4t | 75.3% | 81.0% |
| deepseek-v4.1-flash | 72.9% | 85.0% |

Chance is 20% on five-choice items. Answers that could not be parsed count as wrong; the
counts are in `comparison.csv`.

## Files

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
