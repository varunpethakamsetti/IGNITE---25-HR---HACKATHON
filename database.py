import json
import os
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SEED_DB_PATH = os.path.join(BASE_DIR, "questions.db")
TMP_DB_PATH = "/tmp/questions.db"


def get_db_path():
    if os.getenv("VERCEL") or not os.access(BASE_DIR, os.W_OK):
        if os.path.exists(SEED_DB_PATH) and not os.path.exists(TMP_DB_PATH):
            try:
                shutil.copy2(SEED_DB_PATH, TMP_DB_PATH)
            except OSError:
                pass
        return TMP_DB_PATH
    return SEED_DB_PATH


def get_connection():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def infer_bloom_level(text, difficulty):
    lower = (text or "").lower()
    if any(k in lower for k in ("design", "create", "build", "formulate", "propose", "develop")):
        return "Create"
    if any(k in lower for k in ("evaluate", "justify", "critique", "compare", "assess")):
        return "Evaluate"
    if any(k in lower for k in ("analyze", "differentiate", "examine", "investigate", "complexity")):
        return "Analyze"
    if any(k in lower for k in ("apply", "solve", "calculate", "implement", "write", "find", "demonstrate")):
        return "Apply"
    if any(k in lower for k in ("explain", "describe", "summarize", "discuss", "interpret")):
        return "Understand"
    if difficulty == "Hard":
        return "Analyze"
    if difficulty == "Medium":
        return "Apply"
    return "Remember"


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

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

    columns = [row[1] for row in cursor.execute("PRAGMA table_info(questions)").fetchall()]
    extra_cols = {
        "options": "TEXT",
        "explanation": "TEXT",
        "questionType": "TEXT DEFAULT 'Short Answer'",
        "bloomLevel": "TEXT DEFAULT 'Understand'",
        "used": "INTEGER DEFAULT 0",
        "source": "TEXT DEFAULT 'Question Bank'",
        "external_id": "TEXT",
    }
    for col, col_def in extra_cols.items():
        if col not in columns:
            cursor.execute(f"ALTER TABLE questions ADD COLUMN {col} {col_def}")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS papers (
        id TEXT PRIMARY KEY,
        subject TEXT NOT NULL,
        difficulty TEXT NOT NULL,
        totalMarks INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'draft',
        createdAt TEXT NOT NULL,
        updatedAt TEXT NOT NULL,
        data TEXT NOT NULL
    )
    """)

    conn.commit()
    conn.close()


init_db()


def _row_to_question_dict(row):
    d = dict(row)
    options = d.get("options")
    if isinstance(options, str) and options.strip():
        try:
            options = json.loads(options)
        except json.JSONDecodeError:
            pass
    text = d.get("question") or ""
    difficulty = d.get("difficulty") or "Medium"
    q_id = d.get("external_id") or str(d["id"])
    q_type = d.get("questionType")
    if options and (not q_type or q_type == "Short Answer"):
        q_type = "MCQ"
    elif not q_type:
        q_type = "Short Answer"
    return {
        "id": q_id,
        "dbId": d["id"],
        "subject": d.get("subject", ""),
        "unit": d.get("unit", ""),
        "topic": d.get("topic", ""),
        "text": text,
        "question": text,
        "marks": int(d.get("marks") or 2),
        "difficulty": difficulty,
        "answer": d.get("answer", ""),
        "options": options,
        "explanation": d.get("explanation") or "",
        "questionType": q_type,
        "bloomLevel": d.get("bloomLevel") or infer_bloom_level(text, difficulty),
        "used": bool(d.get("used", 0)),
        "source": d.get("source") or "Question Bank",
    }


def get_all_questions():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM questions ORDER BY id DESC").fetchall()
        return [_row_to_question_dict(r) for r in rows]
    finally:
        conn.close()


def add_question(data):
    subject = (data.get("subject") or "General").strip()
    unit = (data.get("unit") or "Unit 1").strip()
    topic = (data.get("topic") or unit).strip()
    text = (data.get("text") or data.get("question") or "").strip()
    if not text:
        raise ValueError("Question text is required")
    marks = int(data.get("marks") or 2)
    difficulty = (data.get("difficulty") or "Medium").strip()
    answer = (data.get("answer") or "Refer to marking scheme.").strip()
    options = data.get("options")
    options_str = json.dumps(options) if options is not None and not isinstance(options, str) else options
    explanation = (data.get("explanation") or "").strip()
    q_type = (data.get("questionType") or ("MCQ" if options else "Short Answer")).strip()
    bloom = (data.get("bloomLevel") or infer_bloom_level(text, difficulty)).strip()
    used = 1 if data.get("used") else 0
    source = (data.get("source") or "Teacher Added").strip()
    ext_id = data.get("id") or f"q-{uuid.uuid4().hex[:8]}"

    conn = get_connection()
    try:
        cursor = conn.execute(
            """
            INSERT INTO questions
            (subject, unit, topic, question, marks, difficulty, answer, options, explanation, questionType, bloomLevel, used, source, external_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (subject, unit, topic, text, marks, difficulty, answer, options_str, explanation, q_type, bloom, used, source, ext_id),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM questions WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return _row_to_question_dict(row)
    finally:
        conn.close()


def delete_question(question_id):
    conn = get_connection()
    try:
        cursor = conn.execute(
            "DELETE FROM questions WHERE external_id = ? OR CAST(id AS TEXT) = ?",
            (str(question_id), str(question_id)),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def reset_used_questions():
    conn = get_connection()
    try:
        conn.execute("UPDATE questions SET used = 0")
        conn.commit()
        return get_all_questions()
    finally:
        conn.close()


def mark_questions_used(question_ids):
    if not question_ids:
        return
    conn = get_connection()
    try:
        for qid in question_ids:
            conn.execute(
                "UPDATE questions SET used = 1 WHERE external_id = ? OR CAST(id AS TEXT) = ?",
                (str(qid), str(qid)),
            )
        conn.commit()
    finally:
        conn.close()


def save_ai_questions(subject, unit, topic, difficulty, questions, marks=1):
    conn = get_connection()
    try:
        for q in questions:
            text = q.get("question") or q.get("text") or ""
            options = q.get("options")
            options_str = json.dumps(options) if options is not None and not isinstance(options, str) else options
            answer = q.get("answer", "")
            explanation = q.get("explanation", "")
            bloom = q.get("bloomLevel") or infer_bloom_level(text, difficulty)
            q_type = q.get("questionType") or ("MCQ" if options else "Short Answer")
            ext_id = q.get("id") or f"ai-{uuid.uuid4().hex[:8]}"
            conn.execute(
                """
                INSERT INTO questions
                (subject, unit, topic, question, marks, difficulty, answer, options, explanation, questionType, bloomLevel, used, source, external_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'AI Generated', ?)
                """,
                (subject, unit, topic, text, marks, difficulty, answer, options_str, explanation, q_type, bloom, ext_id),
            )
        conn.commit()
        return True
    finally:
        conn.close()


def get_all_papers():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT data FROM papers ORDER BY updatedAt DESC").fetchall()
        return [json.loads(r["data"]) for r in rows]
    finally:
        conn.close()


def get_paper(paper_id):
    conn = get_connection()
    try:
        row = conn.execute("SELECT data FROM papers WHERE id = ?", (str(paper_id),)).fetchone()
        return json.loads(row["data"]) if row else None
    finally:
        conn.close()


def save_paper(paper):
    now = datetime.now(timezone.utc).isoformat()
    paper.setdefault("createdAt", now)
    paper["updatedAt"] = now
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO papers (id, subject, difficulty, totalMarks, status, createdAt, updatedAt, data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(paper["id"]),
                paper.get("subject", "General"),
                paper.get("difficulty", "Medium"),
                int(paper.get("totalMarks") or 0),
                paper.get("status", "draft"),
                paper["createdAt"],
                paper["updatedAt"],
                json.dumps(paper),
            ),
        )
        conn.commit()
        return paper
    finally:
        conn.close()