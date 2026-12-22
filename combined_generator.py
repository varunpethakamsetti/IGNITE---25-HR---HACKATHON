import sqlite3

connection = sqlite3.connect("questions.db")
cursor = connection.cursor()

print("===== COMBINED QUESTION PAPER GENERATOR =====")

subject = input("Enter subject: ")
total_marks = int(input("Enter total marks: "))

# Get unit-wise marks
unit_count = int(input("How many units? "))

unit_targets = {}

for i in range(unit_count):
    unit = input(f"Enter Unit {i + 1} name: ")
    marks = int(input(f"Enter marks for {unit}: "))
    unit_targets[unit] = marks

# Validate unit marks
if sum(unit_targets.values()) != total_marks:
    print("Error: Unit marks must equal total marks.")
    connection.close()
    exit()

# Get difficulty percentages
easy = int(input("Easy percentage: "))
medium = int(input("Medium percentage: "))
hard = int(input("Hard percentage: "))

if min(easy, medium, hard) < 0 or easy + medium + hard != 100:
    print("Error: Percentages must be non-negative and total 100.")
    connection.close()
    exit()

# Calculate difficulty targets
easy_target = total_marks * easy // 100
medium_target = total_marks * medium // 100
hard_target = total_marks - easy_target - medium_target

difficulty_targets = (
    easy_target,
    medium_target,
    hard_target
)

units = list(unit_targets.keys())
unit_limits = tuple(unit_targets.values())

# Retrieve available questions
cursor.execute("""
SELECT id, unit, question, marks, difficulty, answer
FROM questions
WHERE subject = ?
ORDER BY id
""", (subject,))

questions = cursor.fetchall()
connection.close()

# Keep only questions from requested units and difficulties
questions = [
    q for q in questions
    if q[1] in unit_targets and q[4] in ("Easy", "Medium", "Hard")
]

if not questions:
    print("No matching questions found.")
    exit()

# State contains:
# Marks selected from each unit,
# followed by Easy, Medium and Hard marks.
initial_state = (0,) * (len(units) + 3)

dp = {initial_state: []}

for q in questions:
    question_id, unit, question, marks, difficulty, answer = q

    unit_index = units.index(unit)
    difficulty_index = {
        "Easy": 0,
        "Medium": 1,
        "Hard": 2
    }[difficulty]

    for state in list(dp.keys()):
        new_state = list(state)

        new_state[unit_index] += marks
        new_state[len(units) + difficulty_index] += marks

        # Check unit and difficulty limits
        if new_state[unit_index] > unit_limits[unit_index]:
            continue

        if new_state[len(units) + difficulty_index] > difficulty_targets[difficulty_index]:
            continue

        new_state = tuple(new_state)

        if new_state not in dp:
            dp[new_state] = dp[state] + [q]

# Required final state
target_state = unit_limits + difficulty_targets

if target_state in dp:

    selected_questions = dp[target_state]

    print("\n===== GENERATED QUESTION PAPER =====")

    for i, q in enumerate(selected_questions, 1):
        print(f"\nQ{i}. {q[2]}")
        print("Marks:", q[3])
        print("Unit:", q[1])
        print("Difficulty:", q[4])

    print("\nTotal Marks:",
          sum(q[3] for q in selected_questions))

    print("\nUnit Distribution:", unit_targets)

    print("\nDifficulty Distribution:", {
        "Easy": easy_target,
        "Medium": medium_target,
        "Hard": hard_target
    })

    print("\n===== ANSWER KEY =====")

    for i, q in enumerate(selected_questions, 1):
        print(f"\nQ{i}. {q[5]}")

else:
    print("\nExact combined distribution is not possible.")
    print("Add more questions or change the distribution.")