# BioBench pilot: can a model read complex data across areas of biology?

Each section is a set of multiple-choice questions about data from one area. Every
section is asked and scored the same way, in a fresh conversation per question.

## Rerun (Python 3, no installs)

    export OPENAI_API_KEY=...
    python3 biobench/run.py --model MODEL --base-url URL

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

## Limits

Pilot. Sections differ in difficulty and question design, so a gap between sections
is not by itself a gap between fields. AI (Claude) wrote the runner.
