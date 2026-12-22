import os
from pdf_generator import generate_pdf
from flask import Flask, request, jsonify,send_file
from flask_cors import CORS

from ai_generator import generate_questions
from database import save_ai_questions

app = Flask(__name__)
CORS(app)


# Home API
@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "success": True,
        "message": "IGNITE AI Question Generator API is running!"
    })


# Gemini AI Question Generation API
@app.route("/generate-ai-questions", methods=["POST"])
def generate_ai_questions():

    try:
        # Receive frontend data
        data = request.get_json()

        if not data:
            return jsonify({
                "success": False,
                "error": "JSON data required"
            }), 400

        # Get input values
        subject = data.get("subject")
        unit = data.get("unit", "AI Generated")
        topic = data.get("topic")
        difficulty = data.get("difficulty", "Medium")

        try:
            count = int(data.get("count", 5))
            marks = int(data.get("marks", 1))
        except (TypeError, ValueError):
            return jsonify({
                "success": False,
                "error": "Count and marks must be integers"
            }), 400

        # Validate inputs
        if not subject or not topic:
            return jsonify({
                "success": False,
                "error": "Subject and topic are required"
            }), 400

        if not 1 <= count <= 20:
            return jsonify({
                "success": False,
                "error": "Count must be between 1 and 20"
            }), 400

        if marks < 1:
            return jsonify({
                "success": False,
                "error": "Marks must be at least 1"
            }), 400

        # Generate questions using Gemini
        questions = generate_questions(
            subject=subject,
            topic=topic,
            difficulty=difficulty,
            count=count
        )

        if not questions:
            return jsonify({
                "success": False,
                "error": "AI question generation failed"
            }), 500

        # Validate generated questions
        if not isinstance(questions, list):
            return jsonify({
                "success": False,
                "error": "Invalid AI response format"
            }), 500

        required_fields = {
            "question", "options", "answer", "explanation"
        }

        for question in questions:
            if not isinstance(question, dict):
                return jsonify({
                    "success": False,
                    "error": "Invalid question format"
                }), 500

            if not required_fields.issubset(question.keys()):
                return jsonify({
                    "success": False,
                    "error": "Generated question is missing required fields"
                }), 500

        # Save generated questions to SQLite
        save_ai_questions(
            subject=subject,
            unit=unit,
            topic=topic,
            difficulty=difficulty,
            questions=questions,
            marks=marks
        )

        # Return questions to frontend
        return jsonify({
            "success": True,
            "message": "Questions generated and saved successfully!",
            "total_questions": len(questions),
            "questions": questions
        }), 200

    except Exception:
        app.logger.exception("Question generation failed")

        return jsonify({
            "success": False,
            "error": "Internal server error"
        }), 500

# PDF Generation API
@app.route("/generate-pdf", methods=["POST"])
def generate_question_paper_pdf():
    try:
        data = request.get_json()

        filename = generate_pdf(
            subject=data["subject"],
            unit=data["unit"],
            total_marks=data["total_marks"],
            easy=data["easy"],
            medium=data["medium"],
            hard=data["hard"]
        )

        return send_file(
            filename,
            as_attachment=True,
            download_name="question_paper.pdf"
        )

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500
# Run Flask server
if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )