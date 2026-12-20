import pytest

def test_alphabetical_roll_assignment_logic():
    # Simulation of alphabetical roll allocation
    students = [
        {"name": "David Miller"},
        {"name": "Aarav Sharma"},
        {"name": "Fatima Zahra"}
    ]

    students.sort(key=lambda s: s["name"].lower())
    for idx, s in enumerate(students, start=1):
        s["roll_number"] = idx

    assert students[0]["name"] == "Aarav Sharma"
    assert students[0]["roll_number"] == 1

    assert students[1]["name"] == "David Miller"
    assert students[1]["roll_number"] == 2

    assert students[2]["name"] == "Fatima Zahra"
    assert students[2]["roll_number"] == 3

def test_locked_roll_assignment_immutability():
    # Simulation: When locked, new students receive max + 1
    existing_locked_students = [
        {"name": "Aarav Sharma", "roll_number": 1},
        {"name": "David Miller", "roll_number": 2},
    ]

    new_student = {"name": "Aaron Paul"}  # Alphabetically before David, but class is LOCKED!
    is_locked = True

    if is_locked:
        max_roll = max(s["roll_number"] for s in existing_locked_students)
        new_student["roll_number"] = max_roll + 1
    
    assert new_student["roll_number"] == 3
    # Existing roll numbers remained unchanged
    assert existing_locked_students[0]["roll_number"] == 1
    assert existing_locked_students[1]["roll_number"] == 2
