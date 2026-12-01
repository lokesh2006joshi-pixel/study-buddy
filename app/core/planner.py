import re
import math
from datetime import date, timedelta

import ollama

from app.core.ingest import get_collection
from app.core.llm import MODEL

WEIGHT = {"Easy": 1, "Medium": 2, "Hard": 3}


def make_plan(topics, exam_date, today=None):
    """Bache hue topics ko bache hue dino mein baantta hai.
    Returns {"status": ..., "days": [{"date", "kind", "topics"}]}"""
    today = today or date.today()
    n = (exam_date - today).days          # exam se pehle kitne din

    if n < 0:
        return {"status": "past", "days": []}
    if n == 0:
        return {"status": "today", "days": []}

    pending = [t for t in topics if not t["done"]]
    if not pending:
        return {"status": "all_done", "days": []}

    rev_days = 0 if n < 3 else max(1, round(n * 0.25))
    study_days = n - rev_days

    # Hard topics pehle, phir har topic ko sabse kam load wale din par rakho
    ordered = sorted(pending, key=lambda t: -WEIGHT[t["difficulty"]])
    loads = [0] * study_days
    study = [[] for _ in range(study_days)]
    for t in ordered:
        i = loads.index(min(loads))
        study[i].append(t["name"])
        loads[i] += WEIGHT[t["difficulty"]]

    # Revision queue: hard topics zyada baar
    queue = []
    for r in range(3):
        for t in ordered:
            if WEIGHT[t["difficulty"]] > r:
                queue.append(t["name"])
    revision = [[] for _ in range(rev_days)]
    for j, name in enumerate(queue):
        if rev_days and name not in revision[j % rev_days]:
            revision[j % rev_days].append(name)

    days = []
    for i in range(n):
        if i < study_days:
            days.append({"date": today + timedelta(days=i),
                         "kind": "Study", "topics": study[i]})
        else:
            days.append({"date": today + timedelta(days=i),
                         "kind": "Revision", "topics": revision[i - study_days]})
    return {"status": "ok", "days": days}


def suggest_topics(subject):
    """Notes ke beech-beech ke hisse AI ko dikhake topics ki list mangta hai."""
    docs = get_collection().get(
        where={"subject": subject}, include=["documents"]
    )["documents"]
    if not docs:
        return []

    step = max(1, len(docs) // 15)
    sample = "\n---\n".join(d[:350] for d in docs[::step][:15])
    prompt = f"""Below are excerpts from a student's study notes.
List the 8 to 12 main study topics they cover.
Rules: one topic per line, no numbering, no explanation, maximum 5 words each.

Notes:
{sample}

Topics:"""
    reply = ollama.chat(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0.2, "num_ctx": 4096},
    )
    topics = []
    for line in reply["message"]["content"].splitlines():
        line = re.sub(r"^[\s\-\*\d\.\)•]+", "", line).strip().strip("*").strip()
        if 2 <= len(line) <= 60 and line.lower() not in [t.lower() for t in topics]:
            topics.append(line)
    return topics[:12]