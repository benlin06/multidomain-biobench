# MultiDomain BioBench

Can a model read complex data across areas of biology? Each section is a set of
multiple-choice questions about data from one area. Every section is asked and scored the
same way, in a fresh conversation per question.

No results are reported yet.

| Section | Questions | About |
|---|---|---|
| [`encode`](biobench/sections/encode/README.md) | 85 | Chromatin tables from ENCODE: pick the cell line with the highest expression, lowest DNA methylation or highest Pol II binding |
| `example` | 1 | Template, never scored |

## Layout

    biobench/run.py                       the one runner
    biobench/sections/<section>/
        items.json                        the questions (the only file the runner reads)
        README.md                         what the section tests, sources, limits
        build.py                          optional: rebuilds items.json from the source data

## Rerun (Python 3, no installs)

    export OPENAI_API_KEY=...
    python3 biobench/run.py --model MODEL --base-url URL

`python3 biobench/run.py --check` validates every section without calling a model. Results
go to `biobench/results/<model>/` (`responses.jsonl` and `summary.md`, with accuracy and
chance per section). `--fake` gives random answers for an offline check.

## Add a section

1. Make `biobench/sections/<your-section>/items.json` (copy `sections/example/`).
2. Put the data in `question` as text. No images or audio.
3. `answer` must come from the data or a published source, named in `source`.
4. Two to five choices (A to E). Mix which letter is correct. Don't give the answer away
   in the wording.
5. Someone other than the author checks the answers.
6. `python3 biobench/run.py --check`
7. Optional: give items a `group` to get a per-group row in the summary. Add a `README.md`.
8. Commit only your own section folder. No keys, no unpublished data without PI OK.

## DepMap section

[`depmap/`](depmap/README.md) builds two-choice questions from Broad Institute DepMap data:
which of two cancer cell lines depends more on a gene (CRISPR) or is more sensitive to a
compound (PRISM). Raw DepMap files are not included; download them from
https://depmap.org/portal/data_page/, then:

    pip install pandas
    python3 depmap/run_depmap.py build --data FOLDER_WITH_DEPMAP_FILES
    python3 biobench/from_depmap.py     # writes biobench/sections/depmap/items.json

`depmap/items.json` and the CSV files stay out of git (see `.gitignore`).

## Limits

Pilot. Sections differ in difficulty and question design, so a gap between sections
is not by itself a gap between fields. AI (Claude) wrote the runner.

DepMap is public, so models may have seen it (see `depmap/README.md`). AI (Claude) also
wrote the DepMap scripts.
