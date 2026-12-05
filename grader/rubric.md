# Rubric

Each item scores 1 (correct) or 0. There is no partial credit.

## epigenetics, cancer_dependency

- The answer is read from the last `ANSWER: <choice>` in the response.
- It must name exactly one of the item's choices. Case, spaces, hyphens and underscores are
  ignored (`imr90` = `IMR-90`), and `ANSWER: C` counts as `Line_C`.
- No `ANSWER:` marker, or an answer naming zero or several choices, is "unparsed" and scores 0.
  The grader never guesses from the reasoning text.
- Items whose table was swapped between two cell lines also record `memory_fallback`: the
  model gave the textbook cell line instead of the one the table points to.

## microbiome

- The response must name exactly one of the five classes; otherwise it is unparsed and scores 0.

## Reported numbers

Accuracy = correct / items asked, per task and per group. Unparsed answers count as wrong and
are also reported separately.
