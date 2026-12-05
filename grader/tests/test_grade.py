import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from grade import extract_choice, extract_label, grade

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
