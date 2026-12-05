# Grader

`grade.py` scores one model response against the answer key with fixed rules. It calls no model.

    python3 scripts/run_grader.py        # grade everything in results/
    python3 -m pytest -q grader/tests    # test the grader (needs pytest)

The rules are in [rubric.md](rubric.md).

Bioacoustics has its own graders, `grade_bioacoustics_trackb.py` and `grade_bioacoustics_pilot.py`
(they need pandas); their rules are in `tasks/bioacoustics/methods.md`.
