import sqlite3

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