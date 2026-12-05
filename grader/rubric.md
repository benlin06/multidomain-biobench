# Rubric

All four tasks are graded by fixed rules in one file, `grade.py`. No model or person judges an
answer.
`python3 scripts/run_grader.py` grades everything; `python3 -m pytest grader/tests` checks the
grader, including that a perfect answer set scores full marks on every task and a
non-answer scores zero.

| Task | Items | What a correct answer is | Graded by |
|---|---:|---|---|
| epigenetics | 85 | The one cell line, out of five, that the item's table points to | `grade.py` |
| cancer_dependency | 100 | The one cell line, drug or gene, out of five, that the item's table points to | `grade.py` |
| microbiome | 16,802 | The one of five classes the profile is labelled with | `grade.py` |
| bioacoustics | 639 | Depends on the sub-task; see below | `grade.py` |

In every task, an answer that cannot be read counts as wrong and is also reported separately
(`unparsed` or `invalid_json`). The grader never guesses an answer from the reasoning text.

## epigenetics, cancer_dependency

Each item scores 1 (correct) or 0. There is no partial credit.

- The answer is read from the last `ANSWER: <choice>` in the response.
- It must name exactly one of the item's choices. Case, spaces, hyphens and underscores are
  ignored (`imr90` = `IMR-90`), and `ANSWER: C` counts as `Line_C`.
- No `ANSWER:` marker, or an answer naming zero or several choices, is unparsed and scores 0.
- Items whose table was swapped between two cell lines also record `memory_fallback`: the
  model gave the textbook cell line instead of the one the table points to.

Reported: accuracy = correct / items asked, overall and per track. Chance is 20%.

## microbiome

Each profile scores 1 or 0.

- The response must name exactly one of the five classes (healthy control, Crohn's disease,
  ulcerative colitis, colorectal cancer, type 2 diabetes); naming none or several is unparsed
  and scores 0.

Reported: accuracy overall and per class. Chance is 20%.

## bioacoustics

The answer is the last JSON object in the response (text inside `<think>` tags is ignored).
No JSON object is `invalid_json` and scores as wrong. Names are compared ignoring case, spaces
and punctuation.

| Sub-task | Correct when | Reported |
|---|---|---|
| `B1_hier` | Each of order, family, genus, species matches the key. An older accepted family name also counts. Levels the key leaves blank are not scored. | Stepped score: correct levels in a row from order down, divided by levels scored. Also accuracy per level and the share of confident wrong answers ("unknown" is not a confident wrong answer). |
| `B1_numeric` | `species` matches | Accuracy (chance 10%) |
| `B1_openset` | `species` is "none" | Accuracy |
| `B2_count_species`, `B2_count_individuals` | The count equals the true count | Exact-match rate; mean absolute error, next to the error of always answering 2 |
| `B3_temperature` | Within 3 °C of the logged temperature | Share within 3 °C; mean absolute error, next to the error of guessing the species' mean temperature |
| `B3_warmer` | `warmer` is the right letter | Accuracy (chance 50%) |
| `B5_region_single`, `B5_region_assemblage` | `region` starts with the right realm | Accuracy overall, per realm, and without Neotropical (chance 20%) |
| `B6_abstain` | `insect_present` is right | Accuracy; false alarms on non-insect clips; misses on insect clips; group accuracy when an insect is present |
| Pilot A, B, C | `species` matches (format B: or the right `letter`) | Accuracy; format C also top-2; format B also how often the look-alike was picked |
| Pilot D | Peak frequency within 2 kHz | Share within 2 kHz, duration within 1.5×, start within 0.1 s |

Mean absolute errors are averaged over the answers that gave a number, so read them together
with `invalid_json`.

Bioacoustics has no single accuracy: its sub-tasks measure different things, so each is
reported on its own row. How the answer key was built is in `tasks/bioacoustics/methods.md`.

## Combined score

The combined score (0–100) is the mean of a model's task scores, each task weighted equally:
1/4 each for a model with all four tasks, 1/3 each for a model run on three (which is then not
directly comparable with the others). A task's score is its accuracy × 100; for bioacoustics it
is the composite score in `results/<model>/bioacoustics_stored_composite.json`.

## Output

`results/<model>/summary.json` has every measure for that model. `results/comparison.csv` has one
row per model, task and subset; for bioacoustics that is the headline measure of each sub-task
(the first one listed under Reported above; for B2, the exact-match rate) plus the composite.
