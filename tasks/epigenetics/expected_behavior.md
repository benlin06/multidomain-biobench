# Epigenetics (ENCODE)

85 items. Each shows a table of chromatin measurements (five histone marks and DNase) at one
gene across four or five human cell lines. The model picks one cell line and ends with
`ANSWER: <cell_line>`.

| Group | Items | Correct answer |
|---|---:|---|
| `conflict_control` | 17 | Named marker gene, real table: the cell line with the highest RNA-seq expression |
| `conflict_swapped` | 17 | Same genes, with two cell lines' rows swapped: the cell line the table points to, not the textbook one |
| `hard_rna` | 20 | Anonymized gene: highest expression in held-out ENCODE RNA-seq |
| `hard_wgbs` | 16 | Anonymized promoter: lowest CpG methylation in held-out WGBS |
| `hard_polr2a` | 15 | Anonymized promoter: highest Pol II occupancy in held-out POLR2A ChIP-seq |

## Files

- `prompt.md`: the prompt template. `scripts/run_tasks.py` fills it from `input.json`.
- `input.json`: per item, the title, context, table, question and choices. No answers.
- `answer_key.json`: the answer and metadata per item (real gene names for anonymized loci).
- `source_data/`: the ENCODE signal matrix and file catalog the items were built from.

Built from [garrettnlee/encode-bio-bench](https://github.com/garrettnlee/encode-bio-bench).
The filled-in prompts are identical to the ones in that repo.
