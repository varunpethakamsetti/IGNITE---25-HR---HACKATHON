import sqlite3
import re

connection = sqlite3.connect("questions.db")
cursor = connection.cursor()

def clean_question(question):
    question = question.lower()
    question = re.sub(r'[^\w\s]', '', question)
    question = re.sub(r'\s+', ' ', question)
    return question.strip()

cursor.execute("""
SELECT id, subject, unit, question
FROM questions
ORDER BY id
""")

questions = cursor.fetchall()

seen_questions = {}
duplicates = []

for q in questions:
    question_id, subject, unit, question = q

    cleaned = clean_question(question)

    key = (subject.lower(), unit.lower(), cleaned)

    if key in seen_questions:
        duplicates.append((question_id, question,
                           seen_questions[key]))
    else:
        seen_questions[key] = question_id

print("\n===== DUPLICATE QUESTION CHECK =====")

if duplicates:
    for duplicate in duplicates:
        print("\nDuplicate Question ID:", duplicate[0])
        print("Question:", duplicate[1])
        print("Original Question ID:", duplicate[2])
else:
    print("\nNo duplicate questions found!")

print("\nTotal questions checked:", len(questions))
print("Duplicates found:", len(duplicates))

connection.close()