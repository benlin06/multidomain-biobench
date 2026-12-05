# ENCODE section

Can a model read a table of chromatin measurements and say which cell line has the
highest (or lowest) value in an assay it was not shown? 85 questions from
[garrettnlee/encode-bio-bench](https://github.com/garrettnlee/encode-bio-bench).

Each question shows six measurements (H3K4me3, H3K27ac, H3K27me3, H3K4me1, H3K36me3,
DNase-seq) at one human gene in K562, HepG2, GM12878, IMR-90 and HeLa-S3. The choices
are the cell lines, always in the same order as the table rows.

| `group` | Questions | Gene shown | Answer comes from |
|---|---|---|---|
| `named-control` | 17 | name | ENCODE RNA-seq, highest expression |
| `named-swapped` | 17 | name | same genes, two table rows swapped on purpose |
| `anon-rna` | 20 | hidden | ENCODE RNA-seq, highest expression |
| `anon-wgbs` | 16 | hidden | ENCODE WGBS, lowest promoter CpG methylation (4 cell lines) |
| `anon-polr2a` | 15 | hidden | ENCODE POLR2A ChIP-seq, highest promoter occupancy |

`named-control` and `named-swapped` are pairs. In the swapped copy the correct answer
follows the table, not the cell line the gene is known for, so a drop from control to
swapped means the model answered from memory. Chance is 20% (25% for `anon-wgbs`).

## Rebuild (Python 3, no installs)

    python3 biobench/sections/encode/build.py

This downloads `data/tasks.jsonl` and `data/encode_catalog.json` from a pinned commit of
encode-bio-bench and rewrites `items.json`. Each item's `source` lists the ENCODE
experiment accessions. How the numbers were taken from ENCODE is in that repo.

## Limits

- The answers have not yet been checked by someone other than the author.
- The accuracies in encode-bio-bench used a different prompt and are not results for this runner.
- ENCODE is public and the named genes are well-known markers, so models may know them.
- The `anon` questions were picked because simple one-mark rules get them wrong.
- AI (Devin) wrote the build script and this page.
