# Cancer dependency (DepMap)

100 items. Each shows a table of molecular features (mutations, expression, copy number) for
five cancer cell lines, or five genes in one cell line. The model picks one and ends with
`ANSWER: <choice>`.

| Group | Items | Correct answer |
|---|---:|---|
| `named_control` | 15 | Named cell lines, real table: the line most dependent on the gene (most negative CRISPR gene effect) |
| `named_conflict` | 15 | Same items, with two cell lines' rows swapped: the line the table points to |
| `synthetic_lethal` | 30 | Anonymized lines: the line most dependent on the gene, given its partner gene's status |
| `drug_response` | 25 | Anonymized lines: the line most sensitive to the drug (lowest PRISM AUC) |
| `which_gene` | 15 | One anonymized line: the gene it depends on most |

## Files

- `prompt.md`: the prompt template. `scripts/run_tasks.py` fills it from `input.json`.
- `input.json`: per item, the title, context, table, question and choices. No answers.
- `answer_key.json`: the answer, the measured values and the real cell line names per item.
- `source_data/depmap_matrix.json`: the DepMap values the items were built from.

Built from [garrettnlee/depmap-bio-bench](https://github.com/garrettnlee/depmap-bio-bench).
The filled-in prompts are identical to the ones in that repo.
