import sqlite3

connection = sqlite3.connect("questions.db")
cursor = connection.cursor()

subject = input("Enter subject: ")
total_marks = int(input("Enter total marks: "))

unit_count = int(input("How many units do you want? "))

unit_targets = {}

for i in range(unit_count):
    unit = input(f"Enter Unit {i + 1} name: ")
    marks = int(input(f"Enter marks for {unit}: "))
    unit_targets[unit] = marks

if sum(unit_targets.values()) != total_marks:
    print("\nError: Unit marks must equal total marks.")
    connection.close()
    exit()

selected_questions = []
success = True

for unit, target in unit_targets.items():

    cursor.execute("""
        SELECT id, question, marks, difficulty, answer
        FROM questions
        WHERE subject = ? AND unit = ?
        ORDER BY id
    """, (subject, unit))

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
        print(f"\nCannot achieve {target} marks from {unit}.")
        success = False
        break

    for q in dp[target]:
        selected_questions.append((unit, q))

if success:
    print("\n===== UNIT-WISE QUESTION PAPER =====")

    for i, (unit, q) in enumerate(selected_questions, 1):
        print(f"\nQ{i}. {q[1]}")
        print("Marks:", q[2])
        print("Unit:", unit)
        print("Difficulty:", q[3])

    print("\nTotal Marks:",
          sum(q[1][2] for q in selected_questions))

    print("\nUnit Distribution:", unit_targets)

connection.close()