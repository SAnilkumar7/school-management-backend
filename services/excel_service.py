import io
from typing import Dict, List, Any, Tuple
import pandas as pd
from models.academic import Subject


class ExcelValidationService:
    @staticmethod
    def parse_and_validate(
        file_bytes: bytes,
        valid_roster_roll_numbers: List[int],
        subjects: List[Subject],
        class_id: str = "",
        section: str = "",
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Parses Excel (.xlsx) or CSV using pandas + openpyxl, strips formulas,
        and validates against active roster roll numbers and subject marks bounds (0..max).
        Supports both subject-code column headers (MATH101) and positional columns after Roll & Name.
        """
        try:
            df = pd.read_excel(io.BytesIO(file_bytes), engine="openpyxl")
        except Exception:
            df = pd.read_csv(io.BytesIO(file_bytes))

        if df.empty:
            return [], {
                "total_rows": 0,
                "valid_rows": 0,
                "error_rows": 0,
                "matched_students": 0,
                "unmatched_roll_numbers": [],
                "duplicate_roll_numbers": [],
                "out_of_range_marks": [],
            }

        df.columns = [str(c).strip() for c in df.columns]

        subject_code_map = {s.code.lower(): s for s in subjects}
        subject_name_map = {s.name.lower(): s for s in subjects}
        parsed_rows: List[Dict[str, Any]] = []
        valid_rolls_set = set(valid_roster_roll_numbers)
        seen_rolls = set()
        duplicate_rolls = set()
        unmatched_rolls = set()
        out_of_range_marks = []

        roll_col = next((c for c in df.columns if "roll" in c.lower()), df.columns[0])
        name_col = next(
            (c for c in df.columns if "name" in c.lower()),
            df.columns[1] if len(df.columns) > 1 else None,
        )

        # Build column -> subject mapping (header match first, positional fallback)
        col_subject_pairs: List[Tuple[str, Subject]] = []
        for col in df.columns:
            col_clean = col.lower()
            if col_clean in subject_code_map:
                col_subject_pairs.append((col, subject_code_map[col_clean]))
            elif col_clean in subject_name_map:
                col_subject_pairs.append((col, subject_name_map[col_clean]))

        if not col_subject_pairs and len(df.columns) >= 3:
            remaining_cols = [c for c in df.columns if c not in (roll_col, name_col)]
            for idx_s, sub in enumerate(subjects):
                if idx_s < len(remaining_cols):
                    col_subject_pairs.append((remaining_cols[idx_s], sub))

        for idx, row in df.iterrows():
            row_idx = int(idx) + 2  # Excel 1-based row index
            raw_roll = row.get(roll_col)
            student_name = str(row.get(name_col, "")).strip() if name_col and not pd.isna(row.get(name_col)) else ""
            errors: List[str] = []

            roll_num = None
            try:
                if pd.isna(raw_roll):
                    raise ValueError("Missing roll")
                roll_num = int(float(raw_roll))
                if roll_num <= 0:
                    raise ValueError("Non-positive roll")
                if roll_num in seen_rolls:
                    duplicate_rolls.add(roll_num)
                    errors.append(f"Row {row_idx}: Duplicate roll number #{roll_num}")
                else:
                    seen_rolls.add(roll_num)

                if roll_num not in valid_rolls_set:
                    unmatched_rolls.add(roll_num)
                    errors.append(f"Row {row_idx}: Roll #{roll_num} not registered in {class_id or 'class'} Sec-{section or 'A'}")
            except (ValueError, TypeError):
                errors.append(f"Row {row_idx}: Invalid or missing roll number")

            marks_map: Dict[str, float | None] = {}
            matched_subs = {s.code for _, s in col_subject_pairs}
            for col, sub_obj in col_subject_pairs:
                val = row.get(col)
                try:
                    if pd.isna(val) or str(val).strip() == "":
                        marks_map[sub_obj.code] = None
                        errors.append(f"Missing score for {sub_obj.name}")
                    else:
                        float_val = float(val)
                        if float_val < 0 or float_val > sub_obj.max_marks:
                            errors.append(
                                f"Marks out of valid range (0-{sub_obj.max_marks}) for {sub_obj.name}: {float_val}"
                            )
                            out_of_range_marks.append(
                                {"row": row_idx, "subject": sub_obj.name, "value": float_val}
                            )
                        marks_map[sub_obj.code] = float_val
                except (ValueError, TypeError):
                    errors.append(f"Non-numeric score for {sub_obj.name}")
                    marks_map[sub_obj.code] = None

            for sub_obj in subjects:
                if sub_obj.code not in matched_subs:
                    marks_map[sub_obj.code] = None
                    errors.append(f"Missing column/score for {sub_obj.name}")

            parsed_rows.append(
                {
                    "row_index": row_idx,
                    "roll_number": roll_num,
                    "student_name": student_name or (f"Roll #{roll_num}" if roll_num else "Unknown"),
                    "marks": marks_map,
                    "errors": errors,
                    "is_valid": len(errors) == 0,
                }
            )

        report = {
            "total_rows": len(parsed_rows),
            "valid_rows": sum(1 for r in parsed_rows if r["is_valid"]),
            "error_rows": sum(1 for r in parsed_rows if not r["is_valid"]),
            "matched_students": len(seen_rolls - unmatched_rolls),
            "unmatched_roll_numbers": sorted(list(unmatched_rolls)),
            "duplicate_roll_numbers": sorted(list(duplicate_rolls)),
            "out_of_range_marks": out_of_range_marks,
        }

        return parsed_rows, report
