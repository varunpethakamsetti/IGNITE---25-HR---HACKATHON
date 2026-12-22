import sqlite3

connection = sqlite3.connect("questions.db")
cursor = connection.cursor()

subject = input("Enter subject: ")
unit = input("Enter unit: ")
total_marks = int(input("Enter total marks: "))

easy_percent = int(input("Easy percentage: "))
medium_percent = int(input("Medium percentage: "))
hard_percent = int(input("Hard percentage: "))

if easy_percent + medium_percent + hard_percent != 100:
    print("Error: Percentages must add up to 100.")
    connection.close()
    exit()

distribution = {
    "Easy": total_marks * easy_percent // 100,
    "Medium": total_marks * medium_percent // 100,
    "Hard": total_marks * hard_percent // 100
}

selected_questions = []
success = True

for difficulty, target in distribution.items():

    cursor.execute("""
        SELECT id, question, marks, difficulty,answer
        FROM questions
        WHERE subject = ? AND unit = ? AND difficulty = ?
        """, (subject, unit, difficulty))

    questions = cursor.fetchall()

    # Find an exact marks combination
    dp = {0: []}

    for q in questions:
        marks = q[2]

        for current in list(dp.keys()):
            new_marks = current + marks

            if new_marks <= target and new_marks not in dp:
                dp[new_marks] = dp[current] + [q]

    if target not in dp:
        print(f"\nCannot achieve {target} marks for {difficulty}.")
        success = False
        break

    selected_questions.extend(dp[target])

if success:
    print("\n===== GENERATED QUESTION PAPER =====")

    for i, q in enumerate(selected_questions, 1):
        print(f"\nQ{i}. {q[1]}")
        print("Marks:", q[2])
        print("Difficulty:", q[3])

    print("\nTotal Marks:", sum(q[2] for q in selected_questions))
    print("\nDifficulty distribution:", distribution)
    print("\n========== ANSWER KEY ==========")

    for i, q in enumerate(selected_questions, 1):
        print(f"\nQ{i}. {q[1]}")
        print("Answer:", q[4])
        print("--------------------------------")

connection.close()