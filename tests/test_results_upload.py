import pytest

def test_marks_bounds_validation():
    max_marks = 100
    valid_mark = 88.5
    out_of_bounds_high = 105.0
    out_of_bounds_low = -5.0

    assert 0 <= valid_mark <= max_marks
    assert not (0 <= out_of_bounds_high <= max_marks)
    assert not (0 <= out_of_bounds_low <= max_marks)

def test_duplicate_roll_number_detection():
    rows = [
        {"roll": 1, "marks": 90},
        {"roll": 2, "marks": 85},
        {"roll": 1, "marks": 92}, # Duplicate!
    ]

    seen = set()
    duplicates = set()
    for r in rows:
        if r["roll"] in seen:
            duplicates.add(r["roll"])
        seen.add(r["roll"])

    assert 1 in duplicates
    assert len(duplicates) == 1
