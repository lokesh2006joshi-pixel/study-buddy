import pandas as pd
import streamlit as st
from app.core import database as db
from app.core.evaluate import run_eval, summarize
from app.core.llm import MODEL

st.set_page_config(page_title="Evaluation", page_icon="🧪", layout="wide")
st.title("🧪 Evaluation: plain LLM vs your RAG")
st.caption("Write questions, run both systems, and get numbers for your report.")

subjects = [s["name"] for s in db.list_subjects()]
if not subjects:
    st.info("Create a subject and upload notes first.")
    st.stop()

subject = st.selectbox("Subject", subjects)

# ---------- Add questions ----------
with st.expander("➕ Add questions", expanded=not db.list_eval_questions(subject)):
    st.caption("One question per line in this format:  "
               "`question | keywords (comma separated) | page | yes/no`")
    st.caption("Use **yes** if the answer is in your notes, **no** if it is not. "
               "Page and keywords can be left empty for **no**.")
    bulk = st.text_area("Questions", height=200, placeholder=(
        "What is CP3? | problem definition, persona | 51 | yes\n"
        "Who won the cricket world cup 2023? | | | no"))
    if st.button("Save questions"):
        added = 0
        for line in bulk.splitlines():
            parts = [p.strip() for p in line.split("|")]
            if not parts[0]:
                continue
            kw = parts[1] if len(parts) > 1 else ""
            page = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None
            ans = not (len(parts) > 3 and parts[3].lower().startswith("n"))
            db.add_eval_question(subject, parts[0], kw, page, ans)
            added += 1
        st.success(f"Saved {added} questions.")
        st.rerun()

questions = db.list_eval_questions(subject)
yes_n = sum(1 for q in questions if q["answerable"])
st.subheader(f"Question set ({len(questions)} total: {yes_n} in notes, "
             f"{len(questions) - yes_n} not in notes)")
for q in questions:
    a, b = st.columns([10, 1])
    tag = "✅ in notes" if q["answerable"] else "🚫 not in notes"
    a.markdown(f"{q['question']}  \n<small>{tag} · keywords: {q['keywords'] or '-'} · "
               f"page: {q['expected_page'] or '-'}</small>", unsafe_allow_html=True)
    if b.button("🗑", key=f"dq{q['id']}"):
        db.delete_eval_question(q["id"])
        st.rerun()

# ---------- Run ----------
st.divider()
st.caption(f"Model used: **{MODEL}**. Change MODEL in `app/core/llm.py` to compare models.")
if st.button("▶ Run evaluation", type="primary", disabled=len(questions) < 3):
    bar = st.progress(0.0, text="Running both systems on every question...")
    results = run_eval(questions, subject, on_progress=lambda p: bar.progress(p))
    bar.empty()
    db.save_eval_run(MODEL, subject, summarize(results), results)
    st.rerun()

# ---------- Show latest run ----------
runs = db.list_eval_runs(subject)
if not runs:
    st.stop()

run = runs[0]
s, results = run["summary"], run["results"]
st.subheader(f"Latest result · {run['run_at']} · {run['model']}")
fmt = lambda v: f"{v}%" if v is not None else "n/a"

c1, c2, c3, c4 = st.columns(4)
c1.metric("Accuracy: RAG", fmt(s["rag_accuracy"]),
          delta=(f"{s['rag_accuracy'] - s['plain_accuracy']} pts vs plain"
                 if s["rag_accuracy"] is not None and s["plain_accuracy"] is not None else None))
c2.metric("Accuracy: plain LLM", fmt(s["plain_accuracy"]))
c3.metric("Hallucination: RAG", fmt(s["rag_hallucination"]))
c4.metric("Hallucination: plain LLM", fmt(s["plain_hallucination"]))
d1, d2, d3 = st.columns(3)
d1.metric("Citation rate (RAG)", fmt(s["citation_rate"]))
d2.metric("Retrieval hit (right page in top 4)", fmt(s["retrieval_hit"]))
d3.metric("Avg time: RAG / plain", f"{s['rag_time']}s / {s['plain_time']}s")

chart = pd.DataFrame({
    "Plain LLM": [s["plain_accuracy"] or 0, s["plain_hallucination"] or 0],
    "RAG": [s["rag_accuracy"] or 0, s["rag_hallucination"] or 0],
}, index=["Accuracy % (higher is better)", "Hallucination % (lower is better)"])
st.bar_chart(chart)

st.subheader("Answers side by side")
st.caption("Check these yourself. Keyword scoring is approximate.")
for r in results:
    mark = "✅" if r["rag_correct"] else ("🚫" if (not r["answerable"] and not r["rag_hallucinated"])
                                          else "❌")
    with st.expander(f"{mark} {r['question']}"):
        l, rr = st.columns(2)
        l.markdown("**Plain LLM**")
        l.write(r["plain_answer"])
        rr.markdown("**RAG**")
        rr.write(r["rag_answer"])

table = pd.DataFrame([{
    "Question": r["question"], "In notes": r["answerable"],
    "Plain correct": r["plain_correct"], "RAG correct": r["rag_correct"],
    "Plain hallucinated": r["plain_hallucinated"],
    "RAG hallucinated": r["rag_hallucinated"],
    "Cited": r["cited"], "Right page found": r["retrieval_hit"],
} for r in results])
st.download_button("⬇ Download results (CSV)", table.to_csv(index=False),
                   file_name="evaluation_results.csv", mime="text/csv")

if len(runs) > 1:
    st.divider()
    st.subheader("Run history")
    st.dataframe(pd.DataFrame([{
        "Time": x["run_at"], "Model": x["model"],
        "RAG accuracy %": x["summary"]["rag_accuracy"],
        "Plain accuracy %": x["summary"]["plain_accuracy"],
        "RAG hallucination %": x["summary"]["rag_hallucination"],
        "Plain hallucination %": x["summary"]["plain_hallucination"],
        "RAG time (s)": x["summary"]["rag_time"],
    } for x in runs]), hide_index=True)