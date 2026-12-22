import sqlite3

connection = sqlite3.connect("questions.db")
cursor = connection.cursor()

cursor.execute("SELECT * FROM questions")

questions = cursor.fetchall()

for q in questions:
    print("\nQuestion ID:", q[0])
    print("Subject:", q[1])
    print("Unit:", q[2])
    print("Topic:", q[3])
    print("Question:", q[4])
    print("Marks:", q[5])
    print("Difficulty:", q[6])
    print("Answer:", q[7])

connection.close()