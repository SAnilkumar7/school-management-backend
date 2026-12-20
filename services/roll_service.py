from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update
from models.academic import StudentProfile, ClassRoom


class RollNumberService:
    @staticmethod
    async def assign_roll_number_on_creation(
        db: AsyncSession,
        class_id: str,
        section: str,
        academic_year: str,
        student_name: str,
        exclude_student_id: str | None = None,
    ) -> int:
        """
        Assigns roll number inside a database transaction.
        - If class is locked: assigns (max_roll_number + 1) to prevent shifting existing numbers.
        - If class is unlocked: shifts and assigns alphabetically among approved/active students.
        """
        class_res = await db.execute(select(ClassRoom).where(ClassRoom.id == class_id))
        classroom = class_res.scalar_one_or_none()
        is_locked = classroom.is_roll_locked if classroom else False

        stmt = (
            select(StudentProfile)
            .where(
                StudentProfile.class_id == class_id,
                StudentProfile.section == section,
                StudentProfile.academic_year == academic_year,
                StudentProfile.status == "ACTIVE",
                StudentProfile.approval_status == "APPROVED",
            )
            .order_by(StudentProfile.roll_number)
        )
        res = await db.execute(stmt)
        existing_students: List[StudentProfile] = [
            s for s in res.scalars().all() if s.id != exclude_student_id
        ]

        if is_locked:
            max_roll = 0
            for st in existing_students:
                if st.roll_number and st.roll_number > max_roll:
                    max_roll = st.roll_number
            return max_roll + 1
        else:
            all_names = [(st.id, st.full_name) for st in existing_students]
            all_names.append((None, student_name))
            all_names.sort(key=lambda x: x[1].lower())

            new_student_roll = 1
            for idx, (st_id, _) in enumerate(all_names, start=1):
                if st_id is None:
                    new_student_roll = idx
                else:
                    await db.execute(
                        update(StudentProfile)
                        .where(StudentProfile.id == st_id)
                        .values(roll_number=idx)
                    )

            return new_student_roll

    @staticmethod
    async def recalculate_class_section_alphabetically(
        db: AsyncSession,
        class_id: str,
        section: str,
        academic_year: str,
    ) -> int:
        """
        Admin manual recalculation action: forces alphabetical re-sequencing (1, 2, 3...)
        for approved active students.
        """
        stmt = (
            select(StudentProfile)
            .where(
                StudentProfile.class_id == class_id,
                StudentProfile.section == section,
                StudentProfile.academic_year == academic_year,
                StudentProfile.status == "ACTIVE",
                StudentProfile.approval_status == "APPROVED",
            )
            .order_by(func.lower(StudentProfile.full_name))
        )
        res = await db.execute(stmt)
        students = list(res.scalars().all())

        for idx, student in enumerate(students, start=1):
            student.roll_number = idx

        await db.flush()
        return len(students)
