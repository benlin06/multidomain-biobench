# Grader

`grade.py` scores model responses for all four tasks against the answer keys with fixed rules.
It calls no model.

    python3 scripts/run_grader.py        # grade everything in results/, all four tasks
    python3 -m pytest -q grader/tests    # test the grader (needs pytest and pandas)

- `grade.py`: the one grader. Epigenetics, cancer dependency and microbiome need only the
  standard library; the bioacoustics functions need pandas.
- [rubric.md](rubric.md): the rules for all four tasks.
- `tests/test_grade.py`: checks answer parsing, that every task has inputs and answers, and that
  a perfect answer set scores full marks and a non-answer scores zero on all four tasks.
