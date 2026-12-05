# MultiDomain BioBench

Can a model read complex data across areas of biology? Each task is a set of questions about
data from one area. Every question is asked in a fresh conversation and graded by code.

| Task | Samples | What the model does |
|---|---:|---|
| [`epigenetics`](tasks/epigenetics/expected_behavior.md) | 85 | Reads an ENCODE chromatin table and picks the cell line with the highest expression, lowest DNA methylation or highest Pol II binding |
| [`cancer_dependency`](tasks/cancer_dependency/expected_behavior.md) | 100 | Reads DepMap features and picks the cell line (or gene) with the strongest dependency or drug sensitivity |
| [`microbiome`](tasks/microbiome/expected_behavior.md) | 16,802 | Classifies a stool microbiome profile as one of five health states |
| [`bioacoustics`](tasks/bioacoustics/expected_behavior.md) | 639 | Reads insect sound spectrograms and names the caller, counts callers, or estimates temperature and region |

Results so far, with one comparison table for all four tasks, are in [results/](results/README.md).
How each task is graded is in [grader/rubric.md](grader/rubric.md).

## Combined score

![Combined score by model: qwen3.8-2.4t 56.4 (three tasks only), kimi-k3.1-pro 55.8, deepseek-v4.1-flash 51.1, glm 50.8](results/combined_scores.png)

The combined score is the mean of a model's task scores on a 0–100 scale, each task weighted
equally: 1/4 each, or 1/3 each for qwen3.8-2.4t, which was run on three tasks. A task's score
is its accuracy × 100; for bioacoustics it is the composite score. Each segment is that task's
contribution (its score × its weight).

| Model | Combined | Epigenetics | Cancer dependency | Microbiome | Bioacoustics |
|---|---:|---:|---:|---:|---:|
| qwen3.8-2.4t | 56.4 (3 tasks) | 75.3 | 81.0 | 12.8 | not run |
| kimi-k3.1-pro | 55.8 | 76.5 | 87.0 | 27.6 | 32.2 |
| deepseek-v4.1-flash | 51.1 | 72.9 | 85.0 | 23.2 | 23.4 |
| glm | 50.8 | 76.5 | 81.0 | 18.4 | 27.3 |

- **qwen3.8-2.4t's score is not on the same basis as the others.** It was not run on
  bioacoustics, the lowest-scoring task for every other model, so its three-task mean is
  higher than a four-task score would be. On the same three tasks the others score 63.7
  (kimi-k3.1-pro), 60.4 (deepseek-v4.1-flash) and 58.6 (glm).
- Microbiome is the 250-profile run, and bioacoustics was run with a later model version for
  `glm` and `deepseek-v4.1-flash`; see [results/](results/README.md).
- The tasks differ in difficulty and in what chance scores (20% on the first three), so the
  combined score ranks models; it is not a percent of questions answered correctly.

## Layout

    tasks/<task>/
        prompt.md               the prompt sent to the model
        input.json              the data for each sample (microbiome: profiles.jsonl.gz; bioacoustics: <set>/input.jsonl)
        answer_key.*            the correct answers; never sent to the model
        expected_behavior.md    what a correct answer looks like, sources, limits
    grader/                     grade.py, rubric.md, tests/
    scripts/                    run_tasks.py, run_grader.py, plot_combined.py, reproduce_results.sh
    results/<model>/            raw_outputs.jsonl, summary.json; results/comparison.csv, combined_scores.png
    site/                       the GitHub Pages site; site/data/site.json is built by scripts/build_site.py

## Run (Python 3.9+; `pip install pandas` for the bioacoustics scores)

    python3 scripts/run_tasks.py --check
    export OPENAI_API_KEY=...
    python3 scripts/run_tasks.py --model MODEL --base-url URL
    python3 scripts/run_grader.py
    python3 scripts/plot_combined.py      # redraws the graph; needs matplotlib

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

## Website

`site/` is a static page for browsing every sample, answer and score. It is deployed to
GitHub Pages by `.github/workflows/pages.yml` on each push to `main` (Settings → Pages →
Source: GitHub Actions). After results change, rebuild its data and preview it:

    python3 scripts/build_site.py
    python3 -m http.server -d site 8000

## Limits

Pilot. Tasks differ in difficulty and design, so a gap between tasks is not by itself a gap
between fields. ENCODE, DepMap and curatedMetagenomicData are public, so models may have seen
them. The answers have not been checked by a second person. AI (Devin) wrote the code.

## License

The code is under the [MIT License](LICENSE). The data in `tasks/` comes from ENCODE, DepMap,
curatedMetagenomicData and the insect recordings described in `tasks/bioacoustics/methods.md`,
and stays under the terms of those sources.
