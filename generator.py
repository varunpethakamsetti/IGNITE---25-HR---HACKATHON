from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit

print("PDF Generator Ready!")
import sqlite3

connection = sqlite3.connect("questions.db")
cursor = connection.cursor()

subject = input("Enter subject: ")
unit = input("Enter unit: ")
total_marks = int(input("Enter total marks: "))

cursor.execute("""
SELECT id, question, marks, difficulty, answer
FROM questions
WHERE subject = ? AND unit = ?
ORDER BY id
""", (subject, unit))

questions = cursor.fetchall()

# Find an exact combination of questions
dp = {0: []}

for q in questions:
    question_id, question, marks, difficulty, answer = q

    for current_marks in list(dp.keys()):
        new_marks = current_marks + marks

        if new_marks <= total_marks and new_marks not in dp:
            dp[new_marks] = dp[current_marks] + [q]

if total_marks in dp:
    selected_questions = dp[total_marks]

    print("\n===== GENERATED QUESTION PAPER =====")

    for i, q in enumerate(selected_questions, 1):
        print(f"\nQ{i}. {q[1]}")
        print("Marks:", q[2])
        print("Difficulty:", q[3])

    print("\nTotal Marks:", total_marks)
    

else:
    print("\nExact marks combination not possible.")
    print("Please add more questions to the question bank.")

connection.close()