import sqlite3

connection = sqlite3.connect("questions.db")
cursor = connection.cursor()

subject = input("Enter subject: ")
unit = input("Enter unit: ")

cursor.execute("""
SELECT question, marks, difficulty, answer
FROM questions
WHERE subject = ? AND unit = ?
ORDER BY id
""", (subject, unit))

questions = cursor.fetchall()

if questions:
    print("\n========== ANSWER KEY ==========")

    for i, q in enumerate(questions, 1):
        print(f"\nQ{i}. {q[0]}")
        print("Marks:", q[1])
        print("Difficulty:", q[2])
        print("Answer:", q[3])
        print("--------------------------------")

    print("\nTotal Questions:", len(questions))

else:
    print("No questions found.")

connection.close()