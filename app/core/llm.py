import ollama
from app.core.retriever import retrieve

MODEL = "llama3.2:3b"
THRESHOLD = 0.47
NOT_FOUND_MSG = "Not found in your notes. Try asking ChatGPT for this one."

LANGUAGES = {
    "English": "Reply in clear, simple English.",
    "Hinglish": "Reply in Hinglish: Hindi written in the Roman (English) alphabet, "
                "mixed with common English technical terms.",
    "Hindi": "Reply in Hindi using Devanagari script. Keep technical terms in English "
             "inside brackets.",
}


def build_prompt(question, hits, language):
    context = "\n\n".join(
        f"[{i + 1}] ({h['source']}, page {h['page']})\n{h['text']}"
        for i, h in enumerate(hits)
    )
    return f"""You are a study assistant. Answer ONLY using the context below.
If the context does not contain the answer, reply with exactly: NOT_FOUND
Cite sources like [1], [2]. Keep the answer short and student-friendly.
{LANGUAGES[language]}

Context:
{context}

Question: {question}
Answer:"""


def answer(question, subject=None, language="English"):
    """Returns: (answer_text or None, hits)."""
    hits = retrieve(question, subject)

    # Layer 1: similarity guard
    if not hits or hits[0].get("guard_score", hits[0]["score"]) < THRESHOLD:
        return None, hits

    # Layer 2: the model itself says the answer is not in the notes
    reply = ollama.chat(
        model=MODEL,
        messages=[{"role": "user", "content": build_prompt(question, hits, language)}],
        options={"temperature": 0.2},
    )
    text = reply["message"]["content"].strip()
    if "NOT_FOUND" in text:
        return None, hits
    return text, hits