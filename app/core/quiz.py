import json
import random
import ollama

from app.core.ingest import get_collection
from app.core.retriever import retrieve
from app.core.llm import MODEL

DIFFICULTY = {
    "Easy": "The question should test basic recall of a definition or fact.",
    "Medium": "The question should test understanding, not just word-for-word recall.",
    "Hard": "The question should need reasoning or comparing ideas. "
            "Wrong options must be close and tempting.",
}


def _pool(subject, topic):
    if topic:
        hits = retrieve(topic, subject, top_k=10)
        pool = [{"text": h["text"], "source": h["source"], "page": h["page"]} for h in hits]
    else:
        data = get_collection().get(where={"subject": subject},
                                    include=["documents", "metadatas"])
        pool = [{"text": d, "source": m["source"], "page": m["page"]}
                for d, m in zip(data["documents"], data["metadatas"])]
        random.shuffle(pool)
    return [p for p in pool if len(p["text"]) > 200]


def _make_one(chunk, difficulty):
    prompt = f"""You write exam questions for students.
Using ONLY the text below, write ONE multiple-choice question.
{DIFFICULTY[difficulty]}
Return JSON with exactly these keys:
"question" (string),
"correct_answer" (string),
"wrong_answers" (array of exactly 3 plausible but incorrect strings),
"explanation" (one sentence).
Keep options short. Do not say "the text" or "the passage" in the question.

Text:
{chunk['text']}"""
    for _ in range(2):  # one retry if the model returns bad JSON
        try:
            reply = ollama.chat(
                model=MODEL,
                messages=[{"role": "user", "content": prompt}],
                format="json",
                options={"temperature": 0.4, "num_ctx": 4096},
            )
            d = json.loads(reply["message"]["content"])
            question = str(d["question"]).strip()
            correct = str(d["correct_answer"]).strip()
            wrong = [str(w).strip() for w in d["wrong_answers"]][:3]
            options = wrong + [correct]
            if (not question or len(wrong) != 3
                    or len({o.lower() for o in options}) != 4):
                continue
            random.shuffle(options)
            return {"question": question, "options": options, "answer": correct,
                    "explanation": str(d.get("explanation", "")).strip(),
                    "source": chunk["source"], "page": chunk["page"]}
        except Exception:
            continue
    return None


def generate_quiz(subject, topic, n, difficulty, on_progress=None):
    pool = _pool(subject, topic)
    if not pool:
        return []
    questions = []
    for i in range(n):
        q = _make_one(pool[i % len(pool)], difficulty)
        if q:
            questions.append(q)
        if on_progress:
            on_progress((i + 1) / n)
    return questions