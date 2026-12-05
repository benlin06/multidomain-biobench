"""Tests for the graders of all four tasks: answer parsing, and that a perfect answer set scores
full marks and a non-answer scores zero on every task."""
import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "grader"))
sys.path.insert(0, str(ROOT / "scripts"))
import run_grader  # noqa: E402
from grade import extract_choice, extract_label, grade, parse_json  # noqa: E402

CELLS = ["K562", "HepG2", "GM12878", "IMR-90", "HeLa-S3"]
LINES = ["Line_A", "Line_B", "Line_C"]


def test_choice_formats():
    assert extract_choice("reasoning\nANSWER: HepG2", CELLS) == "HepG2"
    assert extract_choice("**ANSWER:** imr90", CELLS) == "IMR-90"
    assert extract_choice("ANSWER: K562\nwait\nANSWER: HeLa S3", CELLS) == "HeLa-S3"
    assert extract_choice("ANSWER: C", LINES) == "Line_C"
    assert extract_choice("ANSWER: Line B (bowel)", LINES) == "Line_B"


def test_choice_unparsed():
    assert extract_choice("I think K562", CELLS) is None
    assert extract_choice("ANSWER: K562 or HepG2", CELLS) is None
    assert extract_choice("", CELLS) is None


def test_label():
    assert extract_label("Crohn’s disease") == "crohns_disease"
    assert extract_label("healthy control") == "healthy_control"
    assert extract_label("type_2_diabetes") == "type_2_diabetes"
    assert extract_label("healthy control or ulcerative colitis") is None
    assert extract_label("unsure") is None


def test_grade():
    g = grade("ANSWER: K562", "GM12878", CELLS, canonical_answer="K562")
    assert not g["correct"] and g["parsed"] and g["memory_fallback"]
    assert grade("ANSWER: GM12878", "GM12878", CELLS, canonical_answer="K562")["correct"]
    assert grade("ulcerative colitis", "ulcerative_colitis")["correct"]


def test_bioacoustics_json():
    assert parse_json('<think>{"species": "x"}</think> so {"species": "Waxy", "confidence": 0.4}') == {"species": "Waxy", "confidence": 0.4}
    assert parse_json('first {"n_species": 1} then {"n_species": 3}') == {"n_species": 3}
    assert parse_json("no object here") == {}
    assert parse_json(None) == {}


# ---------------------------------------------------------------- all four tasks, end to end
TASKS = ROOT / "tasks"
ALL_TASKS = ["bioacoustics", "cancer_dependency", "epigenetics", "microbiome"]
LABEL_TEXT = {"healthy_control": "healthy control", "crohns_disease": "Crohn's disease",
              "ulcerative_colitis": "ulcerative colitis", "colorectal_cancer": "colorectal cancer",
              "type_2_diabetes": "type 2 diabetes"}


def bio_key(set_name):
    with open(TASKS / "bioacoustics" / set_name / "answer_key.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def perfect_trackb(r):
    t = r["task"]
    if t == "B1_hier":
        return {lv: r[lv] or "unknown" for lv in ("order", "family", "genus", "species")}
    if t in ("B1_numeric", "B1_openset"):
        return {"species": r["species"]}
    if t == "B2_count_species":
        return {"n_species": int(float(r["n"]))}
    if t == "B2_count_individuals":
        return {"n_individuals": int(float(r["n"]))}
    if t == "B3_temperature":
        return {"temperature_c": float(r["temperature_c"])}
    if t == "B3_warmer":
        return {"warmer": r["warmer"]}
    if t.startswith("B5_region"):
        return {"region": r["region"]}
    return {"insect_present": r["insect_present"].lower() == "true", "group": r["group"] or "none"}


def perfect_pilot(r):
    if r["case_id"].endswith("D"):
        return {"peak_khz": float(r["peak_khz"]), "duration_s": float(r["dur_s"]), "start_s": float(r["start_s"])}
    return {"species": r["answer"], **({"letter": r["answer_letter"]} if r["answer_letter"] else {})}


def perfect_rows():
    keys = run_grader.load_keys()
    rows = [{"task": task, "id": item, "model": "m",
             "response": "ANSWER: " + k["expected"] if k["choices"] else LABEL_TEXT[k["expected"]]}
            for (task, item), k in keys.items()]
    rows += [{"task": "bioacoustics", "id": r["case_id"], "model": "m", "response": json.dumps(perfect_trackb(r))}
             for r in bio_key("trackb_v0")]
    rows += [{"task": "bioacoustics", "id": r["case_id"], "model": "m", "response": json.dumps(perfect_pilot(r))}
             for r in bio_key("pilot_v0")]
    return keys, rows


def write(tmp_path, rows):
    path = tmp_path / "m" / "raw_outputs.jsonl"
    path.parent.mkdir()
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def test_every_task_has_inputs_and_answers():
    assert sorted(p.name for p in TASKS.iterdir() if p.is_dir()) == ALL_TASKS
    keys = run_grader.load_keys()
    for task, n in (("epigenetics", 85), ("cancer_dependency", 100), ("microbiome", 16802)):
        assert sum(t == task for t, _ in keys) == n
    for set_name, n in (("trackb_v0", 439), ("pilot_v0", 200)):
        lines = (TASKS / "bioacoustics" / set_name / "input.jsonl").read_text(encoding="utf-8").splitlines()
        cases = [json.loads(l) for l in lines]
        assert len(cases) == n
        assert {c["case_id"] for c in cases} == {r["case_id"] for r in bio_key(set_name)}
        assert not any("answer" in k for c in cases for k in c)


def test_perfect_answers_score_full_marks(tmp_path):
    pytest.importorskip("pandas")
    keys, rows = perfect_rows()
    path = write(tmp_path, rows)
    summary = run_grader.summarize(path, keys)
    for task in ("epigenetics", "cancer_dependency", "microbiome"):
        assert summary[task]["all"]["accuracy"] == 1.0 and summary[task]["all"]["unparsed"] == 0
    bio = run_grader.grade_bioacoustics(path, run_grader.bio_case_ids())
    assert sum(s["n"] for s in bio.values()) == 439 + 200
    for subset, s in bio.items():
        for measure in ("accuracy", "stepped_score", "exact", "within_3c", "peak_within_2khz"):
            if measure in s:
                assert s[measure] == 1.0, (subset, measure)
        for measure in ("mae", "mae_c", "invalid_json", "false_alarm_on_nonInsect", "miss_rate_clean"):
            if measure in s:
                assert s[measure] == 0.0, (subset, measure)


def test_empty_answers_score_zero(tmp_path):
    pytest.importorskip("pandas")
    keys, rows = perfect_rows()
    path = write(tmp_path, [{**r, "response": "I am not sure."} for r in rows])
    summary = run_grader.summarize(path, keys)
    for task in ("epigenetics", "cancer_dependency", "microbiome"):
        assert summary[task]["all"]["accuracy"] == 0.0 and summary[task]["all"]["unparsed"] == summary[task]["all"]["n"]
    bio = run_grader.grade_bioacoustics(path, run_grader.bio_case_ids())
    for subset, s in bio.items():
        assert s["invalid_json"] == 1.0, subset
        for measure in ("stepped_score", "exact", "within_3c", "peak_within_2khz"):
            if measure in s:
                assert s[measure] == 0.0, (subset, measure)
        if "accuracy" in s and not subset.startswith("B6"):
            assert s["accuracy"] == 0.0, subset
