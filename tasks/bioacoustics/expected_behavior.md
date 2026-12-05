# Bioacoustics (insect sound spectrograms)

639 cases in two sets. The model sees one or more spectrogram images (or, for `B1_numeric`,
only numbers) and replies in the JSON format the case asks for.

| Set | Cases | Correct answer |
|---|---:|---|
| `trackb_v0` | 439 | Ten sub-tasks, below |
| `pilot_v0` | 200 | The katydid species (out of 10) that made the marked call, in four question formats |

| `trackb_v0` sub-task | Cases | Correct answer |
|---|---:|---|
| `B1_hier` | 146 | Order, family, genus and species of the caller; "unknown" is allowed at any level |
| `B1_numeric` | 50 | Species, from call measurements given as numbers |
| `B1_openset` | 10 | "none": the true species is left out of the gallery |
| `B2_count_species` | 35 | Number of species calling |
| `B2_count_individuals` | 15 | Number of individuals calling |
| `B3_temperature` | 48 | Air temperature in °C, against the logged value |
| `B3_warmer` | 24 | Which of two recordings was warmer |
| `B5_region_single`, `B5_region_assemblage` | 53 | Biogeographic realm, out of five |
| `B6_abstain` | 58 | Whether an insect is present, and if so which group |

## Files

- `prompt.md`: the system prompts.
- `<set>/input.jsonl`: per case, the question, image names, options and which system prompt to use. No answers.
- `<set>/answer_key.csv`: the correct answers. Never sent to the model.
- `trackb_v0/taxonomy.csv`: the taxonomy used to grade `B1_hier`.
- `trackb_v0/provenance.csv`, `trackb_v0/trackb_*.csv`: which source recordings each case uses. Never sent to the model.
- `pilot_v0/reference_cards.csv`: which recording each pilot reference card came from.
- `build/`: the scripts that built the cases, images and answer keys from the audio. They are kept
  as written, for the record: they need the source audio, which is not in this repo, and their
  default paths are from the original folder layout.
- `methods.md`: data sources, how ground truth was built, grading rules and baselines.

## Spectrogram images

The spectrogram images are not in this repo because they are too large for git. To get them,
contact the authors: Sarvesh Prabhu, sp2572@cornell.edu. `scripts/run_tasks.py` expects them in
`trackb_v0/images/` and `pilot_v0/images/`, under the file names listed in each `input.jsonl`.
Without them, only the 50 `B1_numeric` cases (which have no image) can be run. The questions,
answer keys, grader, and every model's answers and scores are in this repo.

Graded by `grader/grade.py`; the rules are in `grader/rubric.md`.
