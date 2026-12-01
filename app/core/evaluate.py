import re
import time
import ollama

from app.core.llm import MODEL, answer

REFUSAL_PHRASES = [
    "i don't know", "i do not know", "i'm not sure", "i am not sure",
    "i don't have", "i do not have", "cannot find", "can't find",
    "no information", "not aware", "unable to",
]


def plain_answer(question):
    """Normal LLM: no notes, no retrieval."""
    reply = ollama.chat(
        model=MODEL,
        messages=[{"role": "user",
                   "content": f"Answer briefly in 2-4 sentences.\n\nQuestion: {question}"}],
        options={"temperature": 0.2},
    )
    return reply["message"]["content"].strip()


def keyword_score(text, keywords):
    kws = [k.strip().lower() for k in keywords.split(",") if k.strip()]
    if not kws:
        return None
    t = (text or "").lower()
    return sum(1 for k in kws if k in t) / len(kws)


def is_refusal(text):
    t = (text or "").lower()
    return any(p in t for p in REFUSAL_PHRASES)


def run_eval(questions, subject, on_progress=None):
    results = []
    for i, q in enumerate(questions):
        t0 = time.time()
        plain = plain_answer(q["question"])
        t_plain = time.time() - t0

        t0 = time.time()
        text, hits = answer(q["question"], subject)
        t_rag = time.time() - t0

        rag_text = text or "NOT FOUND"
        answerable = bool(q["answerable"])
        r = {
            "question": q["question"],
            "answerable": answerable,
            "plain_answer": plain,
            "rag_answer": rag_text,
            "rag_found": text is not None,
            "plain_time": round(t_plain, 1),
            "rag_time": round(t_rag, 1),
            "plain_score": None, "rag_score": None,
            "plain_correct": None, "rag_correct": None,
            "plain_hallucinated": None, "rag_hallucinated": None,
            "cited": bool(text and re.search(r"\[\d", text)),
            "retrieval_hit": None,
        }
        if answerable:
            ps = keyword_score(plain, q["keywords"] or "")
            rs = keyword_score(text, q["keywords"] or "") if text else 0.0
            if ps is not None:
                r["plain_score"], r["rag_score"] = ps, rs
                r["plain_correct"] = ps >= 0.5
                r["rag_correct"] = rs >= 0.5
            if q["expected_page"]:
                r["retrieval_hit"] = any(h["page"] == q["expected_page"] for h in hits)
        else:
            # Not in the notes: a good system should refuse, not guess.
            r["rag_hallucinated"] = text is not None
            r["plain_hallucinated"] = not is_refusal(plain)
        results.append(r)
        if on_progress:
            on_progress((i + 1) / len(questions))
    return results


def _rate(values):
    vals = [v for v in values if v is not None]
    return round(100 * sum(vals) / len(vals)) if vals else None


def summarize(results):
    found_ans = [r for r in results if r["rag_found"] and r["answerable"]]
    return {
        "questions": len(results),
        "plain_accuracy": _rate([r["plain_correct"] for r in results]),
        "rag_accuracy": _rate([r["rag_correct"] for r in results]),
        "plain_hallucination": _rate([r["plain_hallucinated"] for r in results]),
        "rag_hallucination": _rate([r["rag_hallucinated"] for r in results]),
        "citation_rate": _rate([r["cited"] for r in found_ans]),
        "retrieval_hit": _rate([r["retrieval_hit"] for r in results]),
        "plain_time": round(sum(r["plain_time"] for r in results) / len(results), 1),
        "rag_time": round(sum(r["rag_time"] for r in results) / len(results), 1),
    }