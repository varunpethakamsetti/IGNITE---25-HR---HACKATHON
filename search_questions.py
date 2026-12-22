import sqlite3

connection = sqlite3.connect("questions.db")
cursor = connection.cursor()

# Get search requirements
subject = input("Enter subject: ")
unit = input("Enter unit: ")
difficulty = input("Enter difficulty (Easy/Medium/Hard): ")

# Search matching questions
cursor.execute("""
SELECT * FROM questions
WHERE subject = ?
AND unit = ?
AND difficulty = ?
""", (subject, unit, difficulty))

results = cursor.fetchall()

# Display results
if results:
    print("\nMatching Questions:\n")

    for q in results:
        print("Question ID:", q[0])
        print("Question:", q[4])
        print("Marks:", q[5])
        print("Difficulty:", q[6])
        print("Answer:", q[7])
        print("-----------------------")
else:
    print("No matching questions found.")

connection.close()