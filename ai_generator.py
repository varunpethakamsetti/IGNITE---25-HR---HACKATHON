import os
import json
from google import genai
from dotenv import load_dotenv

# Load API key from .env
load_dotenv()


def get_gemini_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


def is_ai_configured():
    return bool(os.getenv("GEMINI_API_KEY"))


def generate_questions(subject, topic, difficulty, count=5, syllabus_text=None):
    syllabus_block = ""
    if syllabus_text:
        syllabus_block = f"\n    Syllabus Context:\n    {syllabus_text[:3000]}\n"

    prompt = f"""
    Generate {count} multiple choice questions.

    Subject: {subject}
    Topic: {topic}
    Difficulty: {difficulty}
    {syllabus_block}
    Requirements:
    1. Generate exactly {count} questions.
    2. Each question must have four options.
    3. Provide the correct answer.
    4. Provide a short explanation.
    5. Avoid duplicate questions.
    6. Base the questions strictly on the provided syllabus/topics.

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
        client = get_gemini_client()
        if client is None:
            return []

        model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
        response = client.models.generate_content(
            model=model_name,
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


def generate_json(prompt):
    try:
        client = get_gemini_client()
        if client is None:
            return None

        model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config={
                "response_mime_type": "application/json"
            }
        )
        return json.loads(response.text)
    except Exception as e:
        print("AI JSON Generation Error:", e)
        return None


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