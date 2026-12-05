# MultiDomain BioBench

Can a model read complex data across areas of biology? Each task is a set of questions about
data from one area. Every question is asked in a fresh conversation and graded by code.

| Task | Items | What the model does |
|---|---:|---|
| [`epigenetics`](tasks/epigenetics/expected_behavior.md) | 85 | Reads an ENCODE chromatin table and picks the cell line with the highest expression, lowest DNA methylation or highest Pol II binding |
| [`cancer_dependency`](tasks/cancer_dependency/expected_behavior.md) | 100 | Reads DepMap features and picks the cell line (or gene) with the strongest dependency or drug sensitivity |
| [`microbiome`](tasks/microbiome/expected_behavior.md) | 16,802 | Classifies a stool microbiome profile as one of five health states |
| [`bioacoustics`](tasks/bioacoustics/expected_behavior.md) | 639 | Reads insect sound spectrograms and names the caller, counts callers, or estimates temperature and region |

Results so far, with one comparison table for all four tasks, are in [results/](results/README.md).
How each task is graded is in [grader/rubric.md](grader/rubric.md).

## Layout

    tasks/<task>/
        prompt.md               the prompt sent to the model
        input.json              the data for each item (microbiome: profiles.jsonl.gz; bioacoustics: <set>/input.jsonl)
        answer_key.*            the correct answers; never sent to the model
        expected_behavior.md    what a correct answer looks like, sources, limits
    grader/                     grade.py, rubric.md, tests/
    scripts/                    run_tasks.py, run_grader.py, reproduce_results.sh
    results/<model>/            raw_outputs.jsonl, summary.json; results/comparison.csv

## Run (Python 3.9+; `pip install pandas` for the bioacoustics scores)

    python3 scripts/run_tasks.py --check
    export OPENAI_API_KEY=...
    python3 scripts/run_tasks.py --model MODEL --base-url URL
    python3 scripts/run_grader.py

`run_tasks.py` asks all four tasks through any OpenAI-compatible endpoint, and `run_grader.py`
grades all four. By default it asks 50 microbiome profiles per class (250 total);
`--microbiome-per-class 0` asks all 16,802.

**Bioacoustics spectrograms are not in this repo.** The images are too large for git. To get
them, contact the authors: Sarvesh Prabhu, sp2572@cornell.edu. Put them in
`tasks/bioacoustics/<set>/images/`; without them only the 50 bioacoustics cases that have no
image will run. Everything else for the task (questions, answer keys, grader, model answers and
scores) is here.

Bioacoustics scores are tables of several measures, not one accuracy: `results/comparison.csv` has one headline score per sub-task,
and `results/<model>/summary.json` has all of them.

## Limits

Pilot. Tasks differ in difficulty and design, so a gap between tasks is not by itself a gap
between fields. ENCODE, DepMap and curatedMetagenomicData are public, so models may have seen
them. The answers have not been checked by a second person. AI (Devin) wrote the code.

## License

The code is under the [MIT License](LICENSE). The data in `tasks/` comes from ENCODE, DepMap,
curatedMetagenomicData and the insect recordings described in `tasks/bioacoustics/methods.md`,
and stays under the terms of those sources.
