import sqlite3
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak
)
from reportlab.lib import colors

# Connect to database
connection = sqlite3.connect("questions.db")
cursor = connection.cursor()

# Get teacher inputs
subject = input("Enter subject: ")
unit = input("Enter unit: ")
total_marks = int(input("Enter total marks: "))

easy = int(input("Easy percentage: "))
medium = int(input("Medium percentage: "))
hard = int(input("Hard percentage: "))

if easy + medium + hard != 100:
    print("Error: Percentages must add up to 100.")
    connection.close()
    exit()

distribution = {
    "Easy": total_marks * easy // 100,
    "Medium": total_marks * medium // 100,
    "Hard": total_marks - (
        total_marks * easy // 100
        + total_marks * medium // 100
    )
}

selected_questions = []
success = True

# Select questions according to difficulty
for difficulty, target in distribution.items():

    cursor.execute("""
        SELECT id, question, marks, difficulty, answer
        FROM questions
        WHERE subject = ? AND unit = ? AND difficulty = ?
        ORDER BY id
    """, (subject, unit, difficulty))

    questions = cursor.fetchall()

    dp = {0: []}

    for q in questions:
        marks = q[2]

        for current in list(dp.keys()):
            new_marks = current + marks

            if new_marks <= target and new_marks not in dp:
                dp[new_marks] = dp[current] + [q]

    if target not in dp:
        print("Cannot achieve", target, "marks for", difficulty)
        success = False
        break

    selected_questions.extend(dp[target])

connection.close()

if not success:
    print("PDF was not generated. Add suitable questions first.")
    exit()

# Create PDF
filename = "generated_question_paper.pdf"

doc = SimpleDocTemplate(
    filename,
    pagesize=A4,
    rightMargin=50,
    leftMargin=50,
    topMargin=50,
    bottomMargin=50
)

styles = getSampleStyleSheet()

title_style = ParagraphStyle(
    "PaperTitle",
    parent=styles["Title"],
    alignment=TA_CENTER,
    fontSize=18,
    textColor=colors.darkblue
)

story = []

# Question paper section
story.append(Paragraph("QUESTION PAPER", title_style))
story.append(Spacer(1, 20))

story.append(Paragraph(
    "Subject: " + escape(subject), styles["Normal"]
))
story.append(Paragraph(
    "Unit: " + escape(unit), styles["Normal"]
))
story.append(Paragraph(
    "Total Marks: " + str(total_marks), styles["Normal"]
))
story.append(Spacer(1, 20))

for i, q in enumerate(selected_questions, 1):

    question = escape(q[1])

    story.append(Paragraph(
        f"Q{i}. {question}", styles["Normal"]
    ))

    story.append(Paragraph(
        f"Marks: {q[2]}", styles["Normal"]
    ))

    story.append(Spacer(1, 15))

# Answer key section
story.append(PageBreak())
story.append(Paragraph("ANSWER KEY", title_style))
story.append(Spacer(1, 20))

for i, q in enumerate(selected_questions, 1):

    answer = escape(q[4])

    story.append(Paragraph(
        f"Q{i}. {answer}", styles["Normal"]
    ))

    story.append(Spacer(1, 15))

doc.build(story)

print("\nPDF generated successfully!")
print("File name:", filename)
print("Total Marks:", total_marks)