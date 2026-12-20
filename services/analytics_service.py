from typing import List, Dict, Any
import statistics


def _grade_from_pct(pct: float) -> str:
    if pct >= 90:
        return "A+"
    if pct >= 80:
        return "A"
    if pct >= 70:
        return "B"
    if pct >= 60:
        return "C"
    if pct >= 50:
        return "D"
    if pct >= 40:
        return "E"
    return "F"


class AnalyticsEngine:
    @staticmethod
    def build_full_class_analytics(
        class_id: str,
        class_name: str,
        exam_name: str,
        class_students: List[Any],
        student_results: List[Any],
        subjects: List[Any],
    ) -> Dict[str, Any]:
        """
        Computes complete institutional analytics matching ClassAnalyticsSummary:
        subject_averages, grade_distribution, score_histogram, top/lowest performers,
        and statistical at-risk classification.
        """
        total_students = len(class_students)
        if not student_results:
            return {
                "class_id": class_id,
                "class_name": class_name,
                "exam_name": exam_name,
                "total_students": total_students,
                "appeared_students": 0,
                "pass_percentage": 0.0,
                "class_average": 0.0,
                "highest_score": 0.0,
                "lowest_score": 0.0,
                "subject_averages": [
                    {"subject": s.name, "average": 0.0, "pass_rate": 0.0} for s in subjects
                ],
                "grade_distribution": [],
                "score_histogram": [],
                "top_performers": [],
                "lowest_performers": [],
                "at_risk_students": [],
            }

        # Group results by student_id
        by_student: Dict[str, List[Any]] = {}
        for r in student_results:
            by_student.setdefault(r.student_id, []).append(r)

        student_summaries: List[Dict[str, Any]] = []
        student_map = {s.id: s for s in class_students}

        for sid, entries in by_student.items():
            st_obj = student_map.get(sid)
            total_obt = sum(float(e.marks_obtained) for e in entries)
            total_max = sum(int(e.max_marks) for e in entries) or 100
            pct = round((total_obt / total_max) * 100, 1)
            weak_subs = [e.subject_name for e in entries if not e.is_pass]
            is_all_passed = len(weak_subs) == 0
            student_summaries.append(
                {
                    "student_id": sid,
                    "student_name": st_obj.full_name if st_obj else entries[0].student_name,
                    "roll_number": (st_obj.roll_number if st_obj and st_obj.roll_number else entries[0].roll_number) or 0,
                    "total_marks": round(total_obt, 1),
                    "percentage": pct,
                    "grade": _grade_from_pct(pct),
                    "is_all_passed": is_all_passed,
                    "weak_subjects": weak_subs,
                }
            )

        appeared_students = len(student_summaries)
        percentages = [s["percentage"] for s in student_summaries]
        mean_score = statistics.mean(percentages)
        std_score = statistics.stdev(percentages) if len(percentages) > 1 else 0.0
        max_score = max(percentages)
        min_score = min(percentages)
        passed_count = sum(1 for s in student_summaries if s["is_all_passed"])
        pass_pct = round((passed_count / appeared_students) * 100, 1) if appeared_students else 0.0

        # Subject averages
        subject_averages = []
        for sub in subjects:
            sub_entries = [r for r in student_results if r.subject_id == sub.id]
            if sub_entries:
                avg_val = round(sum(float(e.marks_obtained) for e in sub_entries) / len(sub_entries), 1)
                pass_r = round((sum(1 for e in sub_entries if e.is_pass) / len(sub_entries)) * 100, 1)
            else:
                avg_val = 0.0
                pass_r = 0.0
            subject_averages.append({"subject": sub.name, "average": avg_val, "pass_rate": pass_r})

        # Grade distribution
        grade_counts = {"A+": 0, "A": 0, "B": 0, "C": 0, "D": 0, "E": 0, "F": 0}
        for s in student_summaries:
            grade_counts[s["grade"]] = grade_counts.get(s["grade"], 0) + 1
        grade_distribution = [
            {
                "grade": g,
                "count": cnt,
                "percentage": round((cnt / appeared_students) * 100, 1) if appeared_students else 0.0,
            }
            for g, cnt in grade_counts.items()
            if cnt > 0
        ]

        # Score histogram bins
        bins = [
            ("90-100%", 90, 100.1),
            ("75-89%", 75, 90),
            ("60-74%", 60, 75),
            ("40-59%", 40, 60),
            ("<40%", 0, 40),
        ]
        score_histogram = [
            {
                "bin": label,
                "count": sum(1 for p in percentages if lo <= p < hi),
            }
            for label, lo, hi in bins
        ]

        # Rankings
        sorted_desc = sorted(student_summaries, key=lambda x: x["percentage"], reverse=True)
        ranked = []
        for idx, s in enumerate(sorted_desc, start=1):
            ranked.append(
                {
                    "student_id": s["student_id"],
                    "student_name": s["student_name"],
                    "roll_number": s["roll_number"],
                    "total_marks": s["total_marks"],
                    "percentage": s["percentage"],
                    "grade": s["grade"],
                    "rank": idx,
                }
            )

        top_performers = ranked[:5]
        lowest_performers = list(reversed(ranked[-5:])) if len(ranked) > 1 else ranked

        # Statistical At-Risk classification
        at_risk = []
        for s in sorted_desc:
            is_deviant = std_score > 0 and s["percentage"] < (mean_score - 1.5 * std_score)
            if s["percentage"] < 55.0 or len(s["weak_subjects"]) > 0 or is_deviant:
                level = "HIGH" if s["percentage"] < 40.0 or len(s["weak_subjects"]) >= 2 else "MODERATE"
                weak_str = ", ".join(s["weak_subjects"]) if s["weak_subjects"] else "Borderline cohort score"
                at_risk.append(
                    {
                        "student_id": s["student_id"],
                        "student_name": s["student_name"],
                        "roll_number": s["roll_number"],
                        "percentage": s["percentage"],
                        "weak_subjects": s["weak_subjects"],
                        "risk_level": level,
                        "risk_factor": f"Aggregate {s['percentage']}%. Focus areas: {weak_str}",
                    }
                )

        return {
            "class_id": class_id,
            "class_name": class_name,
            "exam_name": exam_name,
            "total_students": total_students,
            "appeared_students": appeared_students,
            "pass_percentage": pass_pct,
            "class_average": round(mean_score, 1),
            "highest_score": round(max_score, 1),
            "lowest_score": round(min_score, 1),
            "subject_averages": subject_averages,
            "grade_distribution": grade_distribution,
            "score_histogram": score_histogram,
            "top_performers": top_performers,
            "lowest_performers": lowest_performers,
            "at_risk_students": at_risk,
        }
