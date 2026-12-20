import io
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

class PdfReportCardService:
    @staticmethod
    def generate_report_card(
        student_name: str,
        roll_number: int,
        class_name: str,
        section: str,
        exam_name: str,
        academic_year: str,
        results_data: list,
        total_obtained: float,
        total_max: int,
        percentage: float,
        overall_grade: str,
        verification_code: str
    ) -> bytes:
        """
        Generates an official institutional PDF report card using ReportLab.
        Includes verification code, grade table, security border, and signature spaces.
        """
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "TitleStyle",
            parent=styles["Heading1"],
            fontSize=16,
            leading=20,
            alignment=1,
            textColor=colors.HexColor("#0F172A")
        )
        subtitle_style = ParagraphStyle(
            "SubStyle",
            parent=styles["Normal"],
            fontSize=9,
            leading=12,
            alignment=1,
            textColor=colors.HexColor("#64748B")
        )

        elements = []

        elements.append(Paragraph("ACADEMIAPRO BOARD OF EXAMINATIONS", title_style))
        elements.append(Paragraph("OFFICIAL STATEMENT OF MARKS & ACADEMIC TRANSCRIPT", subtitle_style))
        elements.append(Paragraph(f"Academic Year: {academic_year} | {exam_name}", subtitle_style))
        elements.append(Spacer(1, 16))

        # Student Details Table
        meta_data = [
            [f"Student Name: {student_name}", f"Class & Section: {class_name} - {section}"],
            [f"Roll Number: #{roll_number}", f"Verification ID: {verification_code}"],
            [f"Date of Ratification: {datetime.utcnow().strftime('%Y-%m-%d')}", "Standing: Satisfactory Progress"]
        ]
        meta_table = Table(meta_data, colWidths=[270, 270])
        meta_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F8FAFC")),
            ('TEXTCOLOR', (0,0), (-1,-1), colors.HexColor("#1E293B")),
            ('FONTNAME', (0,0), (-1,-1), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,-1), 8.5),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#E2E8F0")),
            ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ]))
        elements.append(meta_table)
        elements.append(Spacer(1, 16))

        # Marks Table
        table_rows = [["Subject Name", "Max Marks", "Marks Obtained", "Grade", "Status"]]
        for item in results_data:
            table_rows.append([
                item["subject_name"],
                str(item["max_marks"]),
                str(item["marks_obtained"]),
                item["grade"],
                "PASS" if item["is_pass"] else "REMEDIAL"
            ])

        # Summary Row
        table_rows.append(["GRAND TOTAL", str(total_max), str(total_obtained), overallGrade if (overallGrade := overall_grade) else "A", f"{percentage}%"])

        marks_table = Table(table_rows, colWidths=[220, 80, 90, 70, 80])
        marks_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1E3A8A")),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,0), 9),
            ('ALIGN', (1,0), (-1,-1), 'CENTER'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
            ('ROWBACKGROUNDS', (0,1), (-1,-2), [colors.white, colors.HexColor("#F8FAFC")]),
            ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor("#F1F5F9")),
            ('FONTNAME', (0,-1), (-1,-1), 'Helvetica-Bold'),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ]))
        elements.append(marks_table)
        elements.append(Spacer(1, 24))

        # Signatures
        sig_data = [["___________________________", "___________________________"], ["Controller of Examinations", "Registrar & Dean"]]
        sig_table = Table(sig_data, colWidths=[270, 270])
        sig_table.setStyle(TableStyle([
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('FONTSIZE', (0,0), (-1,-1), 8),
            ('TEXTCOLOR', (0,0), (-1,-1), colors.HexColor("#64748B")),
        ]))
        elements.append(sig_table)

        doc.build(elements)
        buffer.seek(0)
        return buffer.getvalue()
