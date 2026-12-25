import csv
import hashlib
import hmac
import io
import json
import os
import re
import time
import uuid
from datetime import datetime, timezone

from flask import Flask, jsonify, request, send_file, send_from_directory
from flask_cors import CORS

from ai_generator import generate_json, generate_questions, is_ai_configured
from database import (
    add_question,
    delete_question,
    get_all_papers,
    get_all_questions,
    get_paper,
    infer_bloom_level,
    mark_questions_used,
    reset_used_questions,
    save_ai_questions,
    save_paper,
)
from pdf_generator import generate_exam_paper_pdf_bytes, generate_pdf

FRONTEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")

app = Flask(__name__)
CORS(app)

AUTH_SECRET = os.getenv("AUTH_SECRET", "papergen-ignite-hmac-secret-key")

DEFAULT_ROLES = [
    {
        "id": "role-faculty",
        "name": "Dr. A. Sharma",
        "role": "Faculty",
        "email": "faculty@papergen.edu",
        "permissions": ["generate", "edit", "bank"],
    },
    {
        "id": "role-hod",
        "name": "Prof. R. Verma",
        "role": "HOD",
        "email": "hod@papergen.edu",
        "permissions": ["generate", "edit", "bank", "finalize", "analytics"],
    },
    {
        "id": "role-coe",
        "name": "Controller of Exams",
        "role": "Exam Controller",
        "email": "coe@papergen.edu",
        "permissions": ["generate", "edit", "bank", "finalize", "analytics", "reset"],
    },
]


def _sign_token(payload_dict):
    payload_json = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)
    sig = hmac.new(
        AUTH_SECRET.encode("utf-8"),
        payload_json.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload_json.encode('utf-8').hex()}.{sig}"


def _build_hybrid_question(subject, unit, difficulty, marks, q_type="Short Answer", index=1, set_label="A"):
    unit_name = unit or "Core Concepts"
    subj_name = subject or "General"
    if q_type == "MCQ":
        text = f"[Set {set_label}] Which of the following best describes a key principle of {unit_name} in {subj_name}?"
        return {
            "id": f"gen-{uuid.uuid4().hex[:8]}",
            "subject": subj_name,
            "unit": unit_name,
            "marks": marks,
            "difficulty": difficulty,
            "questionType": "MCQ",
            "bloomLevel": infer_bloom_level(text, difficulty),
            "text": text,
            "question": text,
            "options": {
                "A": f"Fundamental definition and properties of {unit_name}",
                "B": f"Unrelated heuristic approximation",
                "C": f"Static constant-time override",
                "D": f"Deprecated legacy convention",
            },
            "answer": "A",
            "used": False,
            "source": "Hybrid Engine",
        }
    if q_type == "Numerical":
        text = f"[Set {set_label}] Solve a numerical problem based on {unit_name} in {subj_name} and show all intermediate steps."
    elif q_type == "Programming":
        text = f"[Set {set_label}] Write a clean program or algorithm implementing {unit_name} in {subj_name}, and analyze its time and space complexity."
    elif q_type == "Long Answer" or marks >= 8:
        text = f"[Set {set_label}] Explain {unit_name} in {subj_name} in detail with a neat diagram, formal derivation, and a practical example."
    else:
        text = f"[Set {set_label}] Define and explain the core concepts of {unit_name} in {subj_name} with an example. (Q{index})"

    return {
        "id": f"gen-{uuid.uuid4().hex[:8]}",
        "subject": subj_name,
        "unit": unit_name,
        "marks": marks,
        "difficulty": difficulty,
        "questionType": q_type,
        "bloomLevel": infer_bloom_level(text, difficulty),
        "text": text,
        "question": text,
        "answer": f"Key points covering {unit_name} in {subj_name}.",
        "used": False,
        "source": "Hybrid Engine",
    }


def _rephrase_text(text):
    if is_ai_configured():
        res = generate_json(
            f'Rephrase this exam question while keeping the exact same meaning, difficulty, and marks. Return JSON {{"text": "..."}}:\n\n{text}'
        )
        if isinstance(res, dict) and res.get("text"):
            return res["text"].strip()
    prefixes = [
        "With reference to the syllabus, ",
        "Critically examine and ",
        "In the context of your coursework, ",
        "Using a suitable example, ",
    ]
    cleaned = re.sub(r"^\[Set [A-Z]\]\s*", "", text or "").strip()
    for p in prefixes:
        if not cleaned.lower().startswith(p.lower()):
            return f"{p}{cleaned[0].lower()}{cleaned[1:]}" if len(cleaned) > 1 else cleaned
    return f"Elaborate on: {cleaned}"


def _analyze_syllabus_data(subject, raw_text, units):
    unit_list = [u.strip() for u in (units or []) if isinstance(u, str) and u.strip()]
    if not unit_list and raw_text:
        unit_list = [line.strip(" -*\t") for line in raw_text.splitlines() if line.strip()][:8]
    if not unit_list:
        unit_list = ["Unit 1: Fundamentals", "Unit 2: Core Applications"]

    if is_ai_configured():
        res = generate_json(
            f"""Analyze this syllabus for subject "{subject}".
Units: {json.dumps(unit_list)}
Raw text: {raw_text[:2000]}
Return JSON: {{"analysis": [{{"unit": "...", "co": "CO1", "suggestedBloom": "Understand|Apply|Analyze|Evaluate|Create|Remember", "subtopics": ["..."]}}]}}"""
        )
        if isinstance(res, dict) and isinstance(res.get("analysis"), list) and res["analysis"]:
            return res["analysis"]

    bloom_cycle = ["Remember", "Understand", "Apply", "Analyze", "Evaluate", "Create"]
    analysis = []
    for idx, unit in enumerate(unit_list, 1):
        parts = [p.strip() for p in re.split(r"[,;:/\-]+", unit) if p.strip()]
        subtopics = parts[1:] if len(parts) > 1 else [f"{unit} Principles", f"{unit} Applications"]
        analysis.append({
            "unit": unit,
            "co": f"CO{idx}",
            "suggestedBloom": bloom_cycle[(idx - 1) % len(bloom_cycle)],
            "subtopics": subtopics[:5],
        })
    return analysis


# Home / Frontend
@app.route("/", methods=["GET"])
def home():
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.isfile(index_path):
        return send_from_directory(FRONTEND_DIR, "index.html")
    return jsonify({
        "success": True,
        "message": "IGNITE AI Question Generator API is running!"
    })


@app.route("/favicon.ico", methods=["GET"])
def favicon():
    return "", 204


@app.route("/paper", methods=["GET"])
def paper_page():
    paper_path = os.path.join(FRONTEND_DIR, "paper.html")
    if os.path.isfile(paper_path):
        return send_from_directory(FRONTEND_DIR, "paper.html")
    return jsonify({"error": "Not found"}), 404


@app.route("/<path:filename>", methods=["GET"])
def frontend_assets(filename):
    if filename in ("index.html", "style.css", "script.js", "paper.html", "paper.css", "paper.js"):
        file_path = os.path.join(FRONTEND_DIR, filename)
        if os.path.isfile(file_path):
            return send_from_directory(FRONTEND_DIR, filename)
    return jsonify({"error": "Not found"}), 404


# Health check for frontend
@app.route("/api/health", methods=["GET"])
def api_health():
    return jsonify({
        "ok": True,
        "status": "online",
        "aiMode": "gemini-api" if is_ai_configured() else "hybrid-engine",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


# Auth roles & HMAC login
@app.route("/api/auth/roles", methods=["GET"])
def api_auth_roles():
    return jsonify({"roles": DEFAULT_ROLES})


@app.route("/api/auth/login", methods=["POST"])
def api_auth_login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    user = next((r for r in DEFAULT_ROLES if r["email"].lower() == email), None)
    if not user:
        return jsonify({"error": "Invalid role email"}), 404
    token = _sign_token({
        "sub": user["email"],
        "role": user["role"],
        "iat": int(time.time()),
    })
    return jsonify({"token": token, "user": user})


# Question Bank CRUD
@app.route("/api/questions", methods=["GET"])
def api_get_questions():
    return jsonify({"questions": get_all_questions()})


@app.route("/api/questions", methods=["POST"])
def api_add_question():
    data = request.get_json(silent=True) or {}
    try:
        question = add_question(data)
        return jsonify({"question": question}), 201
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/questions/reset-used", methods=["POST"])
def api_reset_used_questions():
    questions = reset_used_questions()
    return jsonify({"questions": questions})


@app.route("/api/questions/<question_id>", methods=["DELETE"])
def api_delete_question(question_id):
    deleted = delete_question(question_id)
    if not deleted:
        return jsonify({"error": "Question not found"}), 404
    return jsonify({"success": True, "id": question_id})


# Analytics
@app.route("/api/analytics", methods=["GET"])
def api_analytics():
    questions = get_all_questions()
    papers = get_all_papers()
    by_subject = {}
    by_difficulty = {"Easy": 0, "Medium": 0, "Hard": 0}
    by_bloom = {}
    fresh = 0
    used = 0
    for q in questions:
        if q.get("used"):
            used += 1
        else:
            fresh += 1
        subj = q.get("subject") or "General"
        by_subject[subj] = by_subject.get(subj, 0) + 1
        diff = q.get("difficulty") or "Medium"
        if diff in by_difficulty:
            by_difficulty[diff] += 1
        bloom = q.get("bloomLevel") or infer_bloom_level(q.get("text", ""), diff)
        by_bloom[bloom] = by_bloom.get(bloom, 0) + 1

    return jsonify({
        "totalQuestions": len(questions),
        "freshQuestions": fresh,
        "usedQuestions": used,
        "totalPapers": len(papers),
        "finalizedPapers": sum(1 for p in papers if p.get("status") == "finalized"),
        "bySubject": by_subject,
        "byDifficulty": by_difficulty,
        "byBloom": by_bloom,
    })


# Syllabus analysis & Blueprint parsing
@app.route("/api/syllabus/analyze", methods=["POST"])
def api_analyze_syllabus():
    data = request.get_json(silent=True) or {}
    subject = (data.get("subject") or "General").strip()
    raw_text = data.get("rawText") or ""
    units = data.get("units") or []
    analysis = _analyze_syllabus_data(subject, raw_text, units)
    return jsonify({"analysis": analysis})


@app.route("/api/blueprint/parse", methods=["POST"])
def api_parse_blueprint():
    data = request.get_json(silent=True) or {}
    instruction = (data.get("instruction") or "").strip()
    units = data.get("units") or []

    if is_ai_configured() and instruction:
        res = generate_json(
            f"""Parse this exam blueprint instruction into JSON:
Instruction: "{instruction}"
Units: {json.dumps(units)}
Return JSON: {{"blueprint": {{"subject": "...", "difficulty": "Easy|Medium|Hard", "sections": [{{"name": "Section A", "questionCount": 5, "answerAny": 5, "marksPerQuestion": 2, "questionType": "Short Answer"}}]}}}}"""
        )
        if isinstance(res, dict) and isinstance(res.get("blueprint"), dict):
            return jsonify({"blueprint": res["blueprint"]})

    lower = instruction.lower()
    difficulty = "Hard" if "hard" in lower else ("Easy" if "easy" in lower else "Medium")
    subject = ""
    subj_match = re.search(r"(?:for|in|on)\s+([A-Za-z0-9 &+\-]+?)(?:\s+with|\s+using|\s+difficulty|,|$)", instruction, re.I)
    if subj_match:
        subject = subj_match.group(1).strip().title()

    sections = [
        {
            "name": "Section A",
            "questionCount": 5,
            "answerAny": 5,
            "marksPerQuestion": 2,
            "questionType": "MCQ" if "mcq" in lower else "Short Answer",
        },
        {
            "name": "Section B",
            "questionCount": 4,
            "answerAny": 4,
            "marksPerQuestion": 10,
            "questionType": "Long Answer",
        },
    ]
    return jsonify({
        "blueprint": {
            "subject": subject,
            "difficulty": difficulty,
            "sections": sections,
        }
    })


# Papers CRUD & Generation
@app.route("/api/papers", methods=["GET"])
def api_get_papers():
    return jsonify({"papers": get_all_papers()})


@app.route("/api/papers/generate", methods=["POST"])
def api_generate_paper():
    data = request.get_json(silent=True) or {}
    subject = (data.get("subject") or "General").strip()
    units = [u.strip() for u in (data.get("units") or []) if isinstance(u, str) and u.strip()]
    if not units:
        units = ["Unit 1"]
    difficulty = (data.get("difficulty") or "Medium").strip()
    sections = data.get("sections") or [
        {"name": "Section A", "enabled": True, "questionCount": 5, "answerAny": 5, "marksPerQuestion": 2, "questionType": "Short Answer"}
    ]
    set_count = max(1, min(4, int(data.get("setCount") or 1)))
    total_marks = int(data.get("totalMarks") or sum(int(s.get("answerAny") or s.get("questionCount") or 0) * int(s.get("marksPerQuestion") or 2) for s in sections))

    bank = get_all_questions()
    sets = {}

    for s_idx in range(set_count):
        set_label = chr(65 + s_idx)
        set_questions = []
        used_texts = set()

        for sec in sections:
            q_count = int(sec.get("questionCount") or 1)
            q_marks = int(sec.get("marksPerQuestion") or 2)
            q_type = sec.get("questionType") or "Short Answer"
            sec_name = sec.get("name") or "Section A"

            # Try matching unused questions from DB first
            matching = [
                q for q in bank
                if q.get("subject", "").lower() == subject.lower()
                and q.get("text") not in used_texts
                and not q.get("used")
            ]

            for i in range(q_count):
                unit = units[(len(set_questions) + s_idx) % len(units)]
                if matching:
                    picked = dict(matching.pop(0))
                    picked["id"] = f"{picked['id']}-{set_label}-{i+1}"
                    picked["section"] = sec_name
                    picked["marks"] = q_marks
                    used_texts.add(picked["text"])
                else:
                    picked = _build_hybrid_question(
                        subject=subject,
                        unit=unit,
                        difficulty=difficulty,
                        marks=q_marks,
                        q_type=q_type,
                        index=i + 1,
                        set_label=set_label,
                    )
                    picked["section"] = sec_name
                    used_texts.add(picked["text"])
                set_questions.append(picked)

        sets[set_label] = set_questions

    paper_id = f"paper-{uuid.uuid4().hex[:8]}"
    paper = {
        "id": paper_id,
        "subject": subject,
        "units": units,
        "difficulty": difficulty,
        "totalMarks": total_marks,
        "sections": sections,
        "sets": sets,
        "questions": sets.get("A", []),
        "templateId": data.get("templateId"),
        "collegeName": data.get("collegeName") or "",
        "department": data.get("department") or "",
        "semester": data.get("semester") or "",
        "paperCode": data.get("paperCode") or "",
        "examDate": data.get("examDate") or "",
        "duration": data.get("duration") or "2 hours",
        "teacherInstructions": data.get("teacherInstructions") or "",
        "status": "draft",
        "versions": [
            {
                "version": 1,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "sets": sets,
                "questions": sets.get("A", []),
            }
        ],
    }
    save_paper(paper)
    return jsonify({"paper": paper}), 201


@app.route("/api/papers/<paper_id>", methods=["PATCH"])
def api_update_paper(paper_id):
    paper = get_paper(paper_id)
    if not paper:
        return jsonify({"error": "Paper not found"}), 404
    data = request.get_json(silent=True) or {}
    set_label = data.get("setLabel") or "A"
    if "questions" in data:
        paper.setdefault("sets", {})[set_label] = data["questions"]
        if set_label == "A":
            paper["questions"] = data["questions"]
    if "collegeName" in data:
        paper["collegeName"] = data["collegeName"]

    versions = paper.setdefault("versions", [])
    versions.append({
        "version": len(versions) + 1,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sets": paper.get("sets", {}),
        "questions": paper.get("questions", []),
    })
    save_paper(paper)
    return jsonify({"paper": paper})


@app.route("/api/papers/<paper_id>/rephrase", methods=["POST"])
def api_rephrase_paper_question(paper_id):
    paper = get_paper(paper_id)
    if not paper:
        return jsonify({"error": "Paper not found"}), 404
    data = request.get_json(silent=True) or {}
    q_id = data.get("questionId")
    is_alt = bool(data.get("isAlternative"))
    set_label = data.get("setLabel") or "A"

    q_list = paper.get("sets", {}).get(set_label, paper.get("questions", []))
    updated_q = None
    for q in q_list:
        if q.get("id") == q_id:
            if is_alt and q.get("alternative"):
                q["alternative"]["text"] = _rephrase_text(q["alternative"]["text"])
                updated_q = q["alternative"]
            else:
                q["text"] = _rephrase_text(q.get("text", ""))
                q["question"] = q["text"]
                updated_q = q
            break

    if not updated_q:
        return jsonify({"error": "Question not found in paper"}), 404

    paper.setdefault("sets", {})[set_label] = q_list
    if set_label == "A":
        paper["questions"] = q_list
    save_paper(paper)
    return jsonify({"paper": paper, "question": updated_q})


@app.route("/api/papers/<paper_id>/swap", methods=["POST"])
def api_swap_paper_question(paper_id):
    paper = get_paper(paper_id)
    if not paper:
        return jsonify({"error": "Paper not found"}), 404
    data = request.get_json(silent=True) or {}
    q_id = data.get("questionId")
    seen_texts = set(data.get("seenTexts") or [])
    is_alt = bool(data.get("isAlternative"))
    set_label = data.get("setLabel") or "A"

    q_list = paper.get("sets", {}).get(set_label, paper.get("questions", []))
    bank = get_all_questions()
    swapped_q = None

    for idx, q in enumerate(q_list):
        if q.get("id") == q_id:
            target = q["alternative"] if (is_alt and q.get("alternative")) else q
            candidate = next(
                (
                    b for b in bank
                    if b.get("subject", "").lower() == paper.get("subject", "").lower()
                    and b.get("text") not in seen_texts
                ),
                None,
            )
            if candidate:
                new_q = dict(candidate)
                new_q["id"] = target.get("id")
                new_q["section"] = target.get("section")
                new_q["marks"] = target.get("marks", new_q.get("marks", 2))
            else:
                new_q = _build_hybrid_question(
                    subject=paper.get("subject", "General"),
                    unit=target.get("unit") or "Unit 1",
                    difficulty=target.get("difficulty") or paper.get("difficulty", "Medium"),
                    marks=target.get("marks", 2),
                    q_type=target.get("questionType", "Short Answer"),
                    index=idx + 1,
                    set_label=set_label,
                )
                new_q["id"] = target.get("id")
                new_q["section"] = target.get("section")

            if is_alt and q.get("alternative"):
                q["alternative"] = new_q
            else:
                q_list[idx] = new_q
            swapped_q = new_q
            break

    if not swapped_q:
        return jsonify({"error": "Question not found in paper"}), 404

    paper.setdefault("sets", {})[set_label] = q_list
    if set_label == "A":
        paper["questions"] = q_list
    save_paper(paper)
    return jsonify({"paper": paper, "question": swapped_q})


@app.route("/api/papers/<paper_id>/restore", methods=["POST"])
def api_restore_paper_version(paper_id):
    paper = get_paper(paper_id)
    if not paper:
        return jsonify({"error": "Paper not found"}), 404
    data = request.get_json(silent=True) or {}
    version_num = data.get("version")
    versions = paper.get("versions", [])
    match = next((v for v in versions if v.get("version") == version_num), None)
    if not match:
        return jsonify({"error": "Version not found"}), 404
    paper["sets"] = match.get("sets", {})
    paper["questions"] = match.get("questions", [])
    save_paper(paper)
    return jsonify({"paper": paper})


@app.route("/api/papers/<paper_id>/finalize", methods=["POST"])
def api_finalize_paper(paper_id):
    paper = get_paper(paper_id)
    if not paper:
        return jsonify({"error": "Paper not found"}), 404
    paper["status"] = "finalized"
    used_ids = []
    for q_list in paper.get("sets", {}).values():
        for q in q_list:
            if q.get("dbId"):
                used_ids.append(q["dbId"])
            if q.get("id"):
                used_ids.append(q["id"])
    mark_questions_used(used_ids)
    save_paper(paper)
    return jsonify({"paper": paper, "questions": get_all_questions()})


def _extract_uploaded_text(filename, raw_bytes):
    if filename.lower().endswith(".pdf"):
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(raw_bytes))
            pages = [page.extract_text() or "" for page in reader.pages]
            extracted = "\n".join(pages).strip()
            if extracted:
                return extracted
        except Exception:
            pass
    return raw_bytes.decode("utf-8", errors="ignore")


_SYLLABUS_NOISE_RE = re.compile(
    r"("
    r"\b(college|university|institute|academy|school of|department of|autonomous|affiliated|accredited|naac|nba|aicte|ugc|iso\s*\d+|approved by|established)\b|"
    r"\b(visakhapatnam|vijayawada|hyderabad|chennai|bengaluru|bangalore|mumbai|delhi|pune|kolkata|india|andhra pradesh|telangana|tamil nadu|karnataka|maharashtra)\b|"
    r"\b(road|street|nagar|colony|district|mandal|pin\s*[:\-]?\s*\d{5,6}|p\.?o\.?\s*box)\b|"
    r"\b(phone|mobile|contact|tel|fax|email|e-mail|website|www\.|https?://)\b|@|"
    r"\b(academic year|regulation|r20|r22|r23|r19|semester|b\.?\s*tech|m\.?\s*tech|b\.?\s*e\.?|m\.?\s*c\.?\s*a|b\.?\s*sc)\b|"
    r"\b(course\s*code|subject\s*code|credits|l\s*[-–/]\s*t\s*[-–/]\s*p|hours\s*/\s*week|contact\s*hours|internal\s*marks|external\s*marks|total\s*marks|end\s*exam)\b|"
    r"\b(prerequisite|pre-requisite|course\s*objective|course\s*outcome|co\s*[-:]?\s*[1-6]|po\s*[-:]?\s*[1-9]|pso\s*[-:]?\s*[1-9]|bloom|mapping)\b|"
    r"^\s*page\s+\d+(\s+of\s+\d+)?\s*$"
    r")",
    re.I,
)

_SYLLABUS_STOP_RE = re.compile(
    r"^\s*(text\s*books?|reference\s*books?|references|suggested\s*readings?|web\s*resources?|e-?resources?|course\s*outcomes?|co\s*[-–]?\s*po\s*mapping)\b",
    re.I,
)

_UNIT_START_RE = re.compile(
    r"^\s*(unit|module|chapter|part)\s*[-–:]?\s*([ivxlcdm]+|\d+)\b[:\-–\s]*(.*)$",
    re.I,
)


def _is_noise_line(line):
    if not line or len(line) < 4:
        return True
    if _SYLLABUS_NOISE_RE.search(line):
        return True
    # Skip lines that are mostly numbers, punctuation, or course codes like "20CS3101"
    if re.fullmatch(r"[\d\s\-–./:%()]+", line):
        return True
    if re.fullmatch(r"[A-Z]{2,5}\d{2,5}[A-Z]?", line.strip()):
        return True
    return False


def _parse_syllabus_text(text):
    if is_ai_configured() and text.strip():
        res = generate_json(
            f"""Extract ONLY the academic subject name and the syllabus units/topics from this syllabus document.
Strictly IGNORE college/university names, addresses, locations, phone numbers, emails, websites, regulations, credits, marks, course outcomes, and textbook/reference lists.
Return valid JSON: {{"subject": "...", "units": ["Unit 1: topic1, topic2", ...]}}

Document:
{text[:5000]}"""
        )
        if isinstance(res, dict) and isinstance(res.get("units"), list) and res["units"]:
            subj = (res.get("subject") or "General").strip()[:80]
            clean_units = [str(u).strip() for u in res["units"] if str(u).strip()][:12]
            if clean_units:
                cleaned_text = f"Subject: {subj}\n" + "\n".join(clean_units)
                return subj, clean_units, cleaned_text

    raw_lines = [re.sub(r"\s+", " ", ln).strip(" -*\t•|") for ln in text.splitlines()]
    lines = [ln for ln in raw_lines if ln]

    subject = ""
    for ln in lines:
        m = re.match(r"^(?:subject|course|paper)\s*(?:name|title)?\s*[:\-–]\s*(.+)$", ln, re.I)
        if m:
            candidate = m.group(1).strip()
            if candidate and not _is_noise_line(candidate):
                subject = candidate[:80]
                break

    filtered_lines = []
    for ln in lines:
        if _SYLLABUS_STOP_RE.match(ln):
            break
        if _is_noise_line(ln):
            continue
        if re.match(r"^(?:subject|course|paper)\s*(?:name|title)?\s*[:\-–]", ln, re.I):
            continue
        if re.fullmatch(r"syllabus", ln, re.I):
            continue
        filtered_lines.append(ln)

    if not subject:
        for ln in filtered_lines:
            if not _UNIT_START_RE.match(ln):
                subject = ln[:80]
                break
    if not subject:
        subject = "General"

    units = []
    current_unit = None
    for ln in filtered_lines:
        if ln[:80].lower() == subject.lower():
            continue
        um = _UNIT_START_RE.match(ln)
        if um:
            if current_unit:
                units.append(current_unit)
            unit_label = f"{um.group(1).title()} {um.group(2).upper()}"
            rest = um.group(3).strip(" :-–")
            current_unit = f"{unit_label}: {rest}" if rest else unit_label
        elif current_unit is not None:
            if len(current_unit) < 160:
                sep = ": " if ":" not in current_unit else ", "
                current_unit = f"{current_unit}{sep}{ln}"
        else:
            units.append(ln[:160])

    if current_unit:
        units.append(current_unit)

    units = [u.strip(" ,:-–") for u in units if len(u.strip()) >= 4][:10]
    if not units:
        units = [subject]

    cleaned_text = f"Subject: {subject}\n" + "\n".join(units)
    return subject, units, cleaned_text


# File Upload (Syllabus or Question Bank)
@app.route("/api/upload", methods=["POST"])
def api_upload():
    file = request.files.get("file")
    if not file:
        return jsonify({"error": "No file uploaded"}), 400
    mode = (request.form.get("mode") or "syllabus").strip().lower()
    filename = file.filename or "uploaded.txt"
    raw_bytes = file.read()
    text = _extract_uploaded_text(filename, raw_bytes)

    if mode == "questions":
        subject = (request.form.get("subject") or "General").strip()
        unit = (request.form.get("unit") or "Unit 1").strip()
        marks = int(request.form.get("marks") or 2)
        difficulty = (request.form.get("difficulty") or "Medium").strip()
        existing_texts = {q["text"].strip().lower() for q in get_all_questions()}
        added = 0
        skipped = 0

        if filename.lower().endswith(".csv"):
            reader = csv.DictReader(io.StringIO(text))
            for row in reader:
                q_text = (row.get("question") or row.get("text") or "").strip()
                if not q_text:
                    continue
                if q_text.lower() in existing_texts:
                    skipped += 1
                    continue
                add_question({
                    "subject": row.get("subject") or subject,
                    "unit": row.get("unit") or unit,
                    "text": q_text,
                    "marks": row.get("marks") or marks,
                    "difficulty": row.get("difficulty") or difficulty,
                    "answer": row.get("answer") or "Refer to marking scheme.",
                    "source": f"Imported ({filename})",
                })
                existing_texts.add(q_text.lower())
                added += 1
        else:
            for line in text.splitlines():
                q_text = line.strip(" -*\t0123456789.)")
                if len(q_text) < 8:
                    continue
                if q_text.lower() in existing_texts:
                    skipped += 1
                    continue
                add_question({
                    "subject": subject,
                    "unit": unit,
                    "text": q_text,
                    "marks": marks,
                    "difficulty": difficulty,
                    "source": f"Imported ({filename})",
                })
                existing_texts.add(q_text.lower())
                added += 1

        return jsonify({
            "fileName": filename,
            "questions": get_all_questions(),
            "addedCount": added,
            "skippedDuplicates": skipped,
        })

    # Syllabus mode
    if not text or not text.strip():
        return jsonify({"error": "Could not extract readable text from the uploaded syllabus file."}), 400

    subject, units, cleaned_text = _parse_syllabus_text(text)
    analysis = _analyze_syllabus_data(subject, cleaned_text, units)
    return jsonify({
        "fileName": filename,
        "subject": subject,
        "units": units,
        "rawText": cleaned_text,
        "analysis": analysis,
    })


# Legacy Gemini AI Question Generation API
@app.route("/generate-ai-questions", methods=["POST"])
def generate_ai_questions():
    try:
        data = request.get_json()

        if not data:
            return jsonify({
                "success": False,
                "error": "JSON data required"
            }), 400

        subject = (data.get("subject") or "").strip()
        unit = (data.get("unit") or "AI Generated").strip()
        topic = (data.get("topic") or "").strip()
        difficulty = (data.get("difficulty") or "Medium").strip()
        question_type = (data.get("questionType") or "Mixed").strip()
        syllabus_text = (data.get("syllabusText") or "").strip()
        syllabus_units = [u.strip() for u in (data.get("syllabusUnits") or []) if isinstance(u, str) and u.strip()]

        if not topic and syllabus_units:
            topic = ", ".join(syllabus_units[:6])

        try:
            count = int(data.get("count", 5))
            marks = int(data.get("marks", 1))
        except (TypeError, ValueError):
            return jsonify({
                "success": False,
                "error": "Count and marks must be integers"
            }), 400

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

        questions = []
        from_ai = False
        if is_ai_configured():
            ai_questions = generate_questions(
                subject=subject,
                topic=topic,
                difficulty=difficulty,
                count=count,
                syllabus_text=syllabus_text or None,
            )
            if isinstance(ai_questions, list) and ai_questions:
                valid = []
                for q in ai_questions:
                    if isinstance(q, dict) and (q.get("question") or q.get("text")):
                        q_text = q.get("question") or q.get("text")
                        opts = q.get("options")
                        valid.append({
                            "question": q_text,
                            "text": q_text,
                            "options": opts,
                            "answer": q.get("answer") or "Refer to marking scheme.",
                            "explanation": q.get("explanation") or "",
                            "difficulty": q.get("difficulty") or difficulty,
                            "questionType": q.get("questionType") or ("MCQ" if opts else "Short Answer"),
                            "marks": q.get("marks") or marks,
                        })
                if valid:
                    questions = valid
                    from_ai = True

        if from_ai:
            save_ai_questions(
                subject=subject,
                unit=unit,
                topic=topic,
                difficulty=difficulty,
                questions=questions,
                marks=marks
            )
        else:
            # Fallback to Question Bank + Hybrid Engine so frontend always displays questions
            topic_terms = [t.strip().lower() for t in topic.split(",") if t.strip()]
            bank = get_all_questions()
            matched = []
            for q in bank:
                q_subj = (q.get("subject") or "").lower()
                q_topic = (q.get("topic") or "").lower()
                q_text = (q.get("question") or q.get("text") or "").lower()
                q_diff = (q.get("difficulty") or "").lower()
                q_type = q.get("questionType") or ("MCQ" if q.get("options") else "Short Answer")

                subj_ok = subject.lower() in q_subj or q_subj in subject.lower()
                topic_ok = any(term in q_topic or term in q_text for term in topic_terms) if topic_terms else True
                diff_ok = difficulty.lower() == "mixed" or q_diff == difficulty.lower()
                type_ok = question_type.lower() == "mixed" or q_type.lower() == question_type.lower()

                if (subj_ok or topic_ok) and diff_ok and type_ok:
                    matched.append({
                        "question": q.get("question") or q.get("text"),
                        "text": q.get("text") or q.get("question"),
                        "options": q.get("options"),
                        "answer": q.get("answer") or "Refer to marking scheme.",
                        "explanation": q.get("explanation") or "",
                        "difficulty": q.get("difficulty") or difficulty,
                        "questionType": q_type,
                        "marks": q.get("marks") or marks,
                    })

            questions = matched[:count]
            mixed_types = ["MCQ", "Short Answer", "Long Answer"]
            diff_cycle = ["Easy", "Medium", "Hard"]
            while len(questions) < count:
                idx = len(questions)
                t_name = topic.split(",")[idx % len(topic.split(","))].strip() or unit
                q_type = mixed_types[idx % len(mixed_types)] if question_type.lower() == "mixed" else question_type
                q_diff = diff_cycle[idx % len(diff_cycle)] if difficulty.lower() == "mixed" else difficulty
                q_marks = 1 if q_type == "MCQ" else (10 if q_type == "Long Answer" else marks)
                hybrid = _build_hybrid_question(
                    subject=subject,
                    unit=t_name,
                    difficulty=q_diff,
                    marks=q_marks,
                    q_type=q_type,
                    index=idx + 1,
                    set_label="A",
                )
                hybrid["explanation"] = f"Covers {t_name} ({q_diff}, {q_type}) in {subject}."
                questions.append(hybrid)

        if questions:
            raw_total = data.get("totalMarks")
            try:
                requested_total = int(raw_total) if raw_total is not None else (len(questions) * marks)
            except (TypeError, ValueError):
                requested_total = len(questions) * marks

            if requested_total >= len(questions):
                base_m = requested_total // len(questions)
                rem_m = requested_total % len(questions)
                for idx, q in enumerate(questions):
                    q["marks"] = base_m + (1 if idx < rem_m else 0)
            else:
                for q in questions:
                    q["marks"] = max(1, marks)

        return jsonify({
            "success": True,
            "message": "Questions generated successfully!" if from_ai else "Questions generated using Question Bank & Hybrid Engine.",
            "source": "gemini-ai" if from_ai else "hybrid-engine",
            "total_questions": len(questions),
            "questions": questions
        }), 200

    except Exception:
        app.logger.exception("Question generation failed")

        return jsonify({
            "success": False,
            "error": "Internal server error"
        }), 500


# Legacy PDF Generation API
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


@app.route("/api/papers/download-pdf", methods=["POST"])
def api_download_custom_paper_pdf():
    try:
        data = request.get_json(silent=True) or {}
        questions = data.get("questions") or []
        if not questions:
            return jsonify({"success": False, "error": "No questions provided"}), 400

        pdf_buffer = generate_exam_paper_pdf_bytes(data)
        safe_subject = re.sub(r"[^a-zA-Z0-9_-]+", "_", (data.get("subject") or "question_paper").strip()).strip("_") or "question_paper"
        return send_file(
            pdf_buffer,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"{safe_subject}_question_paper.pdf",
        )
    except Exception as e:
        app.logger.exception("PDF generation failed")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/questions/replace-one", methods=["POST"])
def api_replace_one_question():
    data = request.get_json(silent=True) or {}
    subject = (data.get("subject") or "General").strip()
    topic = (data.get("topic") or "Unit 1").strip()
    difficulty = (data.get("difficulty") or "Medium").strip()
    q_type = (data.get("questionType") or "Short Answer").strip()
    marks = int(data.get("marks") or 2)
    syllabus_text = (data.get("syllabusText") or "").strip()
    exclude_texts = {str(t).strip().lower() for t in (data.get("excludeTexts") or []) if t}

    if is_ai_configured():
        ai_qs = generate_questions(
            subject=subject,
            topic=topic,
            difficulty=difficulty,
            count=2,
            syllabus_text=syllabus_text or None,
        )
        if isinstance(ai_qs, list):
            for q in ai_qs:
                if isinstance(q, dict) and (q.get("question") or q.get("text")):
                    qt = (q.get("question") or q.get("text")).strip()
                    if qt.lower() not in exclude_texts:
                        opts = q.get("options")
                        return jsonify({
                            "success": True,
                            "question": {
                                "question": qt,
                                "text": qt,
                                "options": opts,
                                "answer": q.get("answer") or "Refer to marking scheme.",
                                "explanation": q.get("explanation") or "",
                                "difficulty": difficulty,
                                "questionType": q.get("questionType") or ("MCQ" if opts else q_type),
                                "marks": marks,
                            },
                        })

    bank = get_all_questions()
    topic_terms = [t.strip().lower() for t in topic.split(",") if t.strip()]
    for q in bank:
        qt = (q.get("question") or q.get("text") or "").strip()
        if not qt or qt.lower() in exclude_texts:
            continue
        q_subj = (q.get("subject") or "").lower()
        q_topic = (q.get("topic") or "").lower()
        q_t = q.get("questionType") or ("MCQ" if q.get("options") else "Short Answer")
        if (subject.lower() in q_subj or any(t in q_topic or t in qt.lower() for t in topic_terms)) and (
            q_type.lower() == "mixed" or q_t.lower() == q_type.lower()
        ):
            return jsonify({
                "success": True,
                "question": {
                    "question": qt,
                    "text": qt,
                    "options": q.get("options"),
                    "answer": q.get("answer") or "Refer to marking scheme.",
                    "explanation": q.get("explanation") or "",
                    "difficulty": q.get("difficulty") or difficulty,
                    "questionType": q_t,
                    "marks": q.get("marks") or marks,
                },
            })

    # Hybrid fallback with rephrasing if needed so it's distinct from excluded texts
    import random
    t_list = [t.strip() for t in topic.split(",") if t.strip()] or ["Core Concepts"]
    picked_topic = random.choice(t_list)
    if q_type.lower() == "mixed":
        q_type = random.choice(["MCQ", "Short Answer", "Long Answer"])
    hybrid = _build_hybrid_question(
        subject=subject,
        unit=picked_topic,
        difficulty=difficulty if difficulty.lower() != "mixed" else random.choice(["Easy", "Medium", "Hard"]),
        marks=marks,
        q_type=q_type,
        index=random.randint(1, 99),
        set_label=random.choice(["A", "B", "C"]),
    )
    if hybrid["question"].strip().lower() in exclude_texts:
        hybrid["question"] = _rephrase_text(hybrid["question"])
        hybrid["text"] = hybrid["question"]
    hybrid["explanation"] = f"Covers {picked_topic} ({difficulty}, {q_type}) in {subject}."
    return jsonify({"success": True, "question": hybrid})


# Run Flask server
if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )