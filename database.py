import sqlite3
import json
# Connect to database
connection = sqlite3.connect("questions.db")

# Create cursor
cursor = connection.cursor()

# Create question bank table
cursor.execute("""
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT NOT NULL,
    unit TEXT NOT NULL,
    topic TEXT NOT NULL,
    question TEXT NOT NULL,
    marks INTEGER NOT NULL,
    difficulty TEXT NOT NULL,
    answer TEXT NOT NULL
)
""")

connection.commit()
connection.close()

print("Question Bank Created Successfully!")
def save_ai_questions(subject, unit, topic, difficulty, questions, marks=1):
    connection = sqlite3.connect("questions.db")
    cursor = connection.cursor()

    # Add columns if they don't already exist
    columns = [
        row[1] for row in cursor.execute(
            "PRAGMA table_info(questions)"
        ).fetchall()
    ]

    if "options" not in columns:
        cursor.execute("ALTER TABLE questions ADD COLUMN options TEXT")

    if "explanation" not in columns:
        cursor.execute("ALTER TABLE questions ADD COLUMN explanation TEXT")

    # Save generated questions
    for q in questions:
        cursor.execute("""
            INSERT INTO questions
            (subject, unit, topic, question, marks,
             difficulty, answer, options, explanation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            subject,
            unit,
            topic,
            q["question"],
            marks,
            difficulty,
            q["answer"],
            json.dumps(q["options"]),
            q["explanation"]
        ))

    connection.commit()
    connection.close()

    return True