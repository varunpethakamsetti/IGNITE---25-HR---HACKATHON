import sqlite3

# Connect to database
connection = sqlite3.connect("questions.db")
cursor = connection.cursor()

# Sample questions
questions = [
    (
        "Mathematics",
        "Unit 1",
        "Matrices",
        "Define a matrix.",
        2,
        "Easy",
        "A rectangular arrangement of numbers in rows and columns."
    ),
    (
        "Mathematics",
        "Unit 1",
        "Matrices",
        "What is a square matrix?",
        2,
        "Easy",
        "A matrix having equal number of rows and columns."
    ),
    (
        "Mathematics",
        "Unit 1",
        "Matrices",
        "Explain matrix addition with an example.",
        5,
        "Medium",
        "Matrix addition is performed by adding corresponding elements."
    ),
    (
        "Mathematics",
        "Unit 1",
        "Matrices",
        "Explain the properties of matrix multiplication.",
        10,
        "Hard",
        "Matrix multiplication is generally not commutative."
    )
]

# Insert questions
cursor.executemany("""
INSERT INTO questions
(subject, unit, topic, question, marks, difficulty, answer)
VALUES (?, ?, ?, ?, ?, ?, ?)
""", questions)

connection.commit()
connection.close()

print("Questions Added Successfully!")