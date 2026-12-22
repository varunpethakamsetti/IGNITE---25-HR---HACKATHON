import os
import json
from google import genai
from dotenv import load_dotenv

# Load API key from .env
load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY not found in .env file")

# Connect to Gemini
client = genai.Client(api_key=API_KEY)


def generate_questions(subject, topic, difficulty, count=5):

    prompt = f"""
    Generate {count} multiple choice questions.

    Subject: {subject}
    Topic: {topic}
    Difficulty: {difficulty}

    Requirements:
    1. Generate exactly {count} questions.
    2. Each question must have four options.
    3. Provide the correct answer.
    4. Provide a short explanation.
    5. Avoid duplicate questions.

    Return only valid JSON in this format:

    {{
        "questions": [
            {{
                "question": "Question text",
                "options": {{
                    "A": "Option A",
                    "B": "Option B",
                    "C": "Option C",
                    "D": "Option D"
                }},
                "answer": "A",
                "explanation": "Explanation"
            }}
        ]
    }}
    """

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config={
                "response_mime_type": "application/json"
            }
        )

        result = json.loads(response.text)

        return result["questions"]

    except Exception as e:
        print("AI Generation Error:", e)
        return []


# Test the generator
if __name__ == "__main__":

    questions = generate_questions(
        subject="Computer Science",
        topic="Python Programming",
        difficulty="Medium",
        count=5
    )

    for i, question in enumerate(questions, 1):

        print(f"\nQuestion {i}:")
        print(question["question"])

        for key, value in question["options"].items():
            print(f"{key}. {value}")

        print("Correct Answer:", question["answer"])
        print("Explanation:", question["explanation"])