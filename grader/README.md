# Grader

Scores model responses against the answer keys with fixed rules. It calls no model.

    python3 scripts/run_grader.py        # grade everything in results/, all four tasks
    python3 -m pytest -q grader/tests    # test the graders (needs pytest and pandas)

- `grade.py`: epigenetics, cancer dependency and microbiome. Standard library only.
- `grade_bioacoustics_trackb.py`, `grade_bioacoustics_pilot.py`: bioacoustics. They need pandas.
- [rubric.md](rubric.md): the rules for all four tasks.
- `tests/`: `test_grade.py` checks answer parsing; `test_all_tasks.py` checks that every task has
  inputs and answers, and that a perfect answer set scores full marks and a non-answer scores
  zero on all four tasks.
