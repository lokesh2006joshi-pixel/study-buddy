from datetime import date, timedelta
import pandas as pd
import streamlit as st
from app.core import database as db

st.set_page_config(page_title="Progress", page_icon="📈", layout="wide")
st.title("📈 Your Progress")

active = set(db.activity_dates())


def current_streak():
    d = date.today()
    if d.isoformat() not in active:
        d -= timedelta(days=1)      # today not finished yet, so don't break the streak
    n = 0
    while d.isoformat() in active:
        n += 1
        d -= timedelta(days=1)
    return n


tests = db.list_tests()
questions = db.stats()["questions"]
avg = (round(100 * sum(t["score"] for t in tests) / sum(t["total"] for t in tests))
       if tests else None)

m1, m2, m3, m4 = st.columns(4)
m1.metric("🔥 Study streak", f"{current_streak()} days")
m2.metric("Questions asked", questions)
m3.metric("Tests taken", len(tests))
m4.metric("Average score", f"{avg}%" if avg is not None else "No tests yet")

# Last 14 days
st.caption("Last 14 days (✅ = you studied that day)")
strip = []
for i in range(13, -1, -1):
    d = date.today() - timedelta(days=i)
    strip.append(("✅" if d.isoformat() in active else "⬜") + f" {d.strftime('%d')}")
st.write("  ".join(strip))

st.divider()

# ---------- Subject-wise ----------
st.subheader("Subject-wise progress")
q_by = {r["subject"]: r["n"] for r in db.questions_by_subject()}
t_by = {r["subject"]: (r["done"], r["total"]) for r in db.topic_progress_by_subject()}

subjects = [s["name"] for s in db.list_subjects()]
if not subjects:
    st.info("No subjects yet.")
for s in subjects:
    s_tests = [t for t in tests if t["subject"] == s]
    s_avg = (f"{round(100 * sum(t['score'] for t in s_tests) / sum(t['total'] for t in s_tests))}%"
             if s_tests else "-")
    done, total = t_by.get(s, (0, 0))
    with st.container(border=True):
        st.markdown(f"**{s}**")
        a, b, c, d = st.columns(4)
        a.metric("Files", len(db.list_documents(s)))
        b.metric("Questions asked", q_by.get(s, 0))
        c.metric("Tests (avg)", f"{len(s_tests)} ({s_avg})")
        d.metric("Topics done", f"{done} / {total}")
        st.progress(done / total if total else 0.0)

st.divider()

# ---------- Weak topics ----------
st.subheader("⚠️ Weak topics")
weak = db.weak_topics()
if not weak:
    st.caption("Nothing here yet. Take a few tests and weak topics will appear.")
for w in weak:
    st.markdown(f"- **{w['topic']}** ({w['subject']}): {w['percent']}% "
                f"over {w['attempts']} test(s). Practice this on the Tests page.")

# ---------- Score trend ----------
st.divider()
st.subheader("Test score trend")
if len(tests) >= 2:
    df = pd.DataFrame({
        "Test": range(1, len(tests) + 1),
        "Score %": [round(100 * t["score"] / t["total"]) for t in tests],
    }).set_index("Test")
    st.line_chart(df)
else:
    st.caption("Take at least 2 tests to see your trend.")