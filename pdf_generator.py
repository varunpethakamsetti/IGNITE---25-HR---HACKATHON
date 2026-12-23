import os
import sqlite3
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle
)
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    KeepTogether
)
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics


# -----------------------------------
# DATABASE CONFIGURATION
# -----------------------------------

import json
from database import get_db_path

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = get_db_path()
PDF_FOLDER = (
    "/tmp/generated_pdfs"
    if (os.getenv("VERCEL") or not os.access(BASE_DIR, os.W_OK))
    else os.path.join(BASE_DIR, "generated_pdfs")
)

os.makedirs(PDF_FOLDER, exist_ok=True)


# -----------------------------------
# PDF STYLES
# -----------------------------------

styles = getSampleStyleSheet()

title_style = ParagraphStyle(
    "CustomTitle",
    parent=styles["Title"],
    fontSize=20,
    alignment=TA_CENTER,
    textColor=colors.HexColor("#17365D"),
    spaceAfter=12
)

subtitle_style = ParagraphStyle(
    "Subtitle",
    parent=styles["Normal"],
    fontSize=10,
    alignment=TA_CENTER,
    textColor=colors.grey,
    spaceAfter=20
)

heading_style = ParagraphStyle(
    "SectionHeading",
    parent=styles["Heading2"],
    fontSize=14,
    textColor=colors.HexColor("#17365D"),
    spaceBefore=15,
    spaceAfter=10
)

question_style = ParagraphStyle(
    "Question",
    parent=styles["Normal"],
    fontSize=10,
    leading=15,
    spaceAfter=6
)

option_style = ParagraphStyle(
    "Option",
    parent=styles["Normal"],
    fontSize=9,
    leftIndent=20,
    leading=13
)

answer_style = ParagraphStyle(
    "Answer",
    parent=styles["Normal"],
    fontSize=9,
    leading=13
)


# -----------------------------------
# DATABASE CONNECTION
# -----------------------------------

def get_database_connection():

    if not os.path.exists(DATABASE_PATH):
        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}"
        )

    return sqlite3.connect(DATABASE_PATH)


# -----------------------------------
# GET QUESTIONS FROM DATABASE
# -----------------------------------

def get_questions(subject, unit, difficulty):

    conn = get_database_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT *
            FROM questions
            WHERE subject = ?
            AND unit = ?
            AND difficulty = ?
            """,
            (subject, unit, difficulty)
        )

        rows = cursor.fetchall()

        columns = [
            description[0]
            for description in cursor.description
        ]

        return [
            dict(zip(columns, row))
            for row in rows
        ]

    finally:
        conn.close()


# -----------------------------------
# PDF HEADER AND FOOTER
# -----------------------------------

def add_page_number(canvas, doc):

    canvas.saveState()

    width, height = A4

    canvas.setFont("Helvetica", 8)

    canvas.setFillColor(colors.grey)

    canvas.drawString(
        40,
        25,
        "Question Paper Generator"
    )

    canvas.drawRightString(
        width - 40,
        25,
        f"Page {doc.page}"
    )

    canvas.restoreState()


# -----------------------------------
# GENERATE PDF
# -----------------------------------

def generate_pdf(
    subject,
    unit,
    total_marks,
    easy,
    medium,
    hard
):

    filename = (
        f"{subject}_{unit}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )

    filename = "".join(
        c if c.isalnum() or c in "_-." else "_"
        for c in filename
    )

    pdf_path = os.path.join(PDF_FOLDER, filename)

    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        rightMargin=45,
        leftMargin=45,
        topMargin=45,
        bottomMargin=45
    )

    story = []

    # Fetch questions
    difficulty_data = {
        "Easy": easy,
        "Medium": medium,
        "Hard": hard
    }

    all_questions = []

    for difficulty, count in difficulty_data.items():

        if count < 0:
            raise ValueError(
                "Question counts cannot be negative."
            )

        questions = get_questions(
            subject,
            unit,
            difficulty
        )

        if len(questions) < count:
            raise ValueError(
                f"Not enough {difficulty} questions. "
                f"Available: {len(questions)}, Requested: {count}"
            )

        all_questions.extend(
            (difficulty, q)
            for q in questions[:count]
        )

    # Title
    story.append(
        Paragraph(
            "QUESTION PAPER",
            title_style
        )
    )

    story.append(
        Paragraph(
            "Generated Examination Paper",
            subtitle_style
        )
    )

    # Details table
    details = [
        ["Subject", str(subject)],
        ["Unit", str(unit)],
        ["Total Marks", str(total_marks)],
        [
            "Date",
            datetime.now().strftime("%d-%m-%Y")
        ]
    ]

    details_table = Table(
        details,
        colWidths=[120, 330]
    )

    details_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1),
             colors.HexColor("#DCE6F1")),
            ("TEXTCOLOR", (0, 0), (0, -1),
             colors.HexColor("#17365D")),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 8)
        ])
    )

    story.append(details_table)
    story.append(Spacer(1, 20))

    # Instructions
    story.append(
        Paragraph("Instructions", heading_style)
    )

    story.append(
        Paragraph(
            "1. Answer all questions as instructed.<br/>"
            "2. Read each question carefully.<br/>"
            "3. Select the correct option for MCQs.",
            question_style
        )
    )

    story.append(Spacer(1, 15))

    # Question sections
    answer_key = []
    question_number = 1

    for difficulty in ["Easy", "Medium", "Hard"]:

        selected = [
            q for level, q in all_questions
            if level == difficulty
        ]

        if not selected:
            continue

        story.append(
            Paragraph(
                f"{difficulty} Questions",
                heading_style
            )
        )

        for question in selected:

            question_text = str(
                question.get("question", "")
            )

            raw_options = question.get("options")
            if isinstance(raw_options, str) and raw_options.strip():
                try:
                    raw_options = json.loads(raw_options)
                except json.JSONDecodeError:
                    raw_options = None

            if isinstance(raw_options, dict):
                options = [
                    raw_options.get("A"),
                    raw_options.get("B"),
                    raw_options.get("C"),
                    raw_options.get("D"),
                ]
            elif isinstance(raw_options, list):
                options = raw_options
            else:
                options = [
                    question.get("option_a"),
                    question.get("option_b"),
                    question.get("option_c"),
                    question.get("option_d"),
                ]

            correct_answer = (
                question.get("answer")
                or question.get("correct_answer")
                or ""
            )

            content = [
                Paragraph(
                    f"<b>Q{question_number}.</b> "
                    f"{question_text}",
                    question_style
                )
            ]

            for index, option in enumerate(options):

                if option is not None and str(option).strip():

                    letter = chr(65 + index)

                    content.append(
                        Paragraph(
                            f"{letter}. {option}",
                            option_style
                        )
                    )

            content.append(Spacer(1, 10))

            story.append(
                KeepTogether(content)
            )

            answer_key.append(
                (question_number, correct_answer)
            )

            question_number += 1

    # Answer key
    story.append(PageBreak())

    story.append(
        Paragraph(
            "ANSWER KEY",
            title_style
        )
    )

    story.append(Spacer(1, 15))

    answer_data = [
        [
            Paragraph("<b>Question</b>", answer_style),
            Paragraph("<b>Correct Answer</b>", answer_style)
        ]
    ]

    for number, answer in answer_key:

        answer_data.append([
            str(number),
            str(answer)
        ])

    answer_table = Table(
        answer_data,
        colWidths=[120, 330],
        repeatRows=1
    )

    answer_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0),
             colors.HexColor("#17365D")),
            ("TEXTCOLOR", (0, 0), (-1, 0),
             colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
        ])
    )

    story.append(answer_table)

    # Build PDF
    doc.build(
        story,
        onFirstPage=add_page_number,
        onLaterPages=add_page_number
    )

    return pdf_path