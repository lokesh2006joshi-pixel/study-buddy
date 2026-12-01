import sqlite3
import json
from datetime import datetime

DB_FILE = "db/studybuddy.db"


def _run(sql, params=(), fetch=False):
    c = sqlite3.connect(DB_FILE)
    c.row_factory = sqlite3.Row
    try:
        cur = c.execute(sql, params)
        rows = cur.fetchall() if fetch else None
        c.commit()
        return rows if fetch else cur.lastrowid
    finally:
        c.close()


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def init_db():
    _run("""CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        created_at TEXT)""")
    _run("""CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject TEXT, filename TEXT, chunks INTEGER, uploaded_at TEXT)""")
    _run("""CREATE TABLE IF NOT EXISTS chats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject TEXT, title TEXT, created_at TEXT)""")
    _run("""CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER, role TEXT, content TEXT,
        sources TEXT, found INTEGER, created_at TEXT)""")
    _run("""CREATE TABLE IF NOT EXISTS exams (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject TEXT, name TEXT, exam_date TEXT)""")
    _run("""CREATE TABLE IF NOT EXISTS topics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        exam_id INTEGER, name TEXT, difficulty TEXT,
        done INTEGER DEFAULT 0, done_at TEXT)""")


# ---------- Subjects ----------
def add_subject(name):
    _run("INSERT OR IGNORE INTO subjects (name, created_at) VALUES (?, ?)",
         (name, _now()))


def list_subjects():
    return _run("SELECT * FROM subjects ORDER BY name", fetch=True)


# ---------- Documents ----------
def add_document(subject, filename, chunks):
    _run("DELETE FROM documents WHERE subject=? AND filename=?", (subject, filename))
    _run("INSERT INTO documents (subject, filename, chunks, uploaded_at) VALUES (?,?,?,?)",
         (subject, filename, chunks, _now()))


def list_documents(subject=None):
    if subject:
        return _run("SELECT * FROM documents WHERE subject=? ORDER BY uploaded_at DESC",
                    (subject,), fetch=True)
    return _run("SELECT * FROM documents ORDER BY uploaded_at DESC", fetch=True)


# ---------- Chats ----------
def create_chat(subject, title):
    return _run("INSERT INTO chats (subject, title, created_at) VALUES (?,?,?)",
                (subject, title, _now()))


def list_chats(subject=None):
    if subject:
        return _run("SELECT * FROM chats WHERE subject=? ORDER BY id DESC",
                    (subject,), fetch=True)
    return _run("SELECT * FROM chats ORDER BY id DESC", fetch=True)


def add_message(chat_id, role, content, sources=None, found=1):
    _run("""INSERT INTO messages (chat_id, role, content, sources, found, created_at)
            VALUES (?,?,?,?,?,?)""",
         (chat_id, role, content, json.dumps(sources or []), found, _now()))


def get_messages(chat_id):
    rows = _run("SELECT * FROM messages WHERE chat_id=? ORDER BY id",
                (chat_id,), fetch=True)
    out = []
    for r in rows:
        d = dict(r)
        d["sources"] = json.loads(d["sources"] or "[]")
        out.append(d)
    return out


# ---------- Exams and topics ----------
def add_exam(subject, name, exam_date):
    return _run("INSERT INTO exams (subject, name, exam_date) VALUES (?,?,?)",
                (subject, name, str(exam_date)))


def list_exams():
    return _run("SELECT * FROM exams ORDER BY exam_date", fetch=True)


def delete_exam(exam_id):
    _run("DELETE FROM topics WHERE exam_id=?", (exam_id,))
    _run("DELETE FROM exams WHERE id=?", (exam_id,))


def add_topic(exam_id, name, difficulty="Medium"):
    _run("INSERT INTO topics (exam_id, name, difficulty) VALUES (?,?,?)",
         (exam_id, name, difficulty))


def list_topics(exam_id):
    return _run("SELECT * FROM topics WHERE exam_id=? ORDER BY id",
                (exam_id,), fetch=True)


def set_topic_done(topic_id, done):
    _run("UPDATE topics SET done=?, done_at=? WHERE id=?",
         (1 if done else 0, _now() if done else None, topic_id))


def delete_topic(topic_id):
    _run("DELETE FROM topics WHERE id=?", (topic_id,))


def exam_progress(exam_id):
    rows = _run("SELECT done FROM topics WHERE exam_id=?", (exam_id,), fetch=True)
    return sum(r["done"] for r in rows), len(rows)


# ---------- Dashboard numbers ----------
def stats():
    def count(table, where=""):
        return _run(f"SELECT COUNT(*) AS n FROM {table} {where}", fetch=True)[0]["n"]
    return {
        "subjects": count("subjects"),
        "documents": count("documents"),
        "chats": count("chats"),
        "questions": count("messages", "WHERE role='user'"),
    }


init_db()
# ---------- Tests and progress ----------
_run("""CREATE TABLE IF NOT EXISTS tests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT, topic TEXT, difficulty TEXT,
    score INTEGER, total INTEGER, taken_at TEXT)""")


def add_test(subject, topic, difficulty, score, total):
    _run("""INSERT INTO tests (subject, topic, difficulty, score, total, taken_at)
            VALUES (?,?,?,?,?,?)""",
         (subject, topic, difficulty, score, total, _now()))


def list_tests(subject=None):
    if subject:
        return _run("SELECT * FROM tests WHERE subject=? ORDER BY id", (subject,), fetch=True)
    return _run("SELECT * FROM tests ORDER BY id", fetch=True)


def topics_for_subject(subject):
    rows = _run("""SELECT DISTINCT t.name AS name FROM topics t
                   JOIN exams e ON e.id = t.exam_id
                   WHERE e.subject=? ORDER BY t.name""", (subject,), fetch=True)
    return [r["name"] for r in rows]


def questions_by_subject():
    return _run("""SELECT c.subject AS subject, COUNT(*) AS n
                   FROM messages m JOIN chats c ON c.id = m.chat_id
                   WHERE m.role='user' GROUP BY c.subject""", fetch=True)


def topic_progress_by_subject():
    return _run("""SELECT e.subject AS subject, SUM(t.done) AS done, COUNT(*) AS total
                   FROM topics t JOIN exams e ON e.id = t.exam_id
                   GROUP BY e.subject""", fetch=True)


def activity_dates():
    """Days on which the student did something (asked, took a test, finished a topic)."""
    rows = _run("""SELECT substr(created_at,1,10) AS d FROM messages WHERE role='user'
                   UNION SELECT substr(taken_at,1,10) FROM tests
                   UNION SELECT substr(done_at,1,10) FROM topics WHERE done_at IS NOT NULL""",
                fetch=True)
    return sorted(r["d"] for r in rows if r["d"])


def weak_topics(threshold=60):
    rows = _run("""SELECT subject, topic, SUM(score) AS s, SUM(total) AS t, COUNT(*) AS attempts
                   FROM tests GROUP BY subject, topic""", fetch=True)
    out = []
    for r in rows:
        pct = round(100 * r["s"] / r["t"]) if r["t"] else 0
        if pct < threshold:
            out.append({"subject": r["subject"], "topic": r["topic"],
                        "percent": pct, "attempts": r["attempts"]})
    return sorted(out, key=lambda x: x["percent"])
# ---------- Learning path (prerequisite map) ----------
_run("""CREATE TABLE IF NOT EXISTS concepts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT, name TEXT, difficulty TEXT DEFAULT 'Medium',
    known INTEGER DEFAULT 0, UNIQUE(subject, name))""")
_run("""CREATE TABLE IF NOT EXISTS prereqs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT, topic TEXT, requires TEXT, UNIQUE(subject, topic, requires))""")


def add_concept(subject, name, difficulty="Medium"):
    _run("INSERT OR IGNORE INTO concepts (subject, name, difficulty) VALUES (?,?,?)",
         (subject, name, difficulty))


def list_concepts(subject):
    return _run("SELECT * FROM concepts WHERE subject=? ORDER BY name",
                (subject,), fetch=True)


def set_concept_known(concept_id, known):
    _run("UPDATE concepts SET known=? WHERE id=?", (1 if known else 0, concept_id))


def delete_concept(subject, name):
    _run("DELETE FROM prereqs WHERE subject=? AND (topic=? OR requires=?)",
         (subject, name, name))
    _run("DELETE FROM concepts WHERE subject=? AND name=?", (subject, name))


def add_prereq(subject, topic, requires):
    _run("INSERT OR IGNORE INTO prereqs (subject, topic, requires) VALUES (?,?,?)",
         (subject, topic, requires))


def list_prereqs(subject):
    return _run("SELECT * FROM prereqs WHERE subject=? ORDER BY topic",
                (subject,), fetch=True)


def delete_prereq(prereq_id):
    _run("DELETE FROM prereqs WHERE id=?", (prereq_id,))

# ---------- Evaluation ----------
_run("""CREATE TABLE IF NOT EXISTS eval_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT, question TEXT, keywords TEXT,
    expected_page INTEGER, answerable INTEGER DEFAULT 1)""")
_run("""CREATE TABLE IF NOT EXISTS eval_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at TEXT, model TEXT, subject TEXT, summary TEXT, results TEXT)""")


def add_eval_question(subject, question, keywords, expected_page, answerable):
    _run("""INSERT INTO eval_questions
            (subject, question, keywords, expected_page, answerable) VALUES (?,?,?,?,?)""",
         (subject, question, keywords, expected_page, 1 if answerable else 0))


def list_eval_questions(subject):
    return _run("SELECT * FROM eval_questions WHERE subject=? ORDER BY id",
                (subject,), fetch=True)


def delete_eval_question(qid):
    _run("DELETE FROM eval_questions WHERE id=?", (qid,))


def save_eval_run(model, subject, summary, results):
    _run("""INSERT INTO eval_runs (run_at, model, subject, summary, results)
            VALUES (?,?,?,?,?)""",
         (_now(), model, subject, json.dumps(summary), json.dumps(results)))


def list_eval_runs(subject):
    rows = _run("SELECT * FROM eval_runs WHERE subject=? ORDER BY id DESC",
                (subject,), fetch=True)
    out = []
    for r in rows:
        d = dict(r)
        d["summary"] = json.loads(d["summary"])
        d["results"] = json.loads(d["results"])
        out.append(d)
    return out