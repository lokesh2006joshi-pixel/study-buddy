from datetime import date, timedelta
import streamlit as st
from app.core import database as db
from app.core.planner import make_plan
from app.utils.theme import theme_toggle

st.set_page_config(page_title="Study Buddy", page_icon="🎓", layout="wide")
theme_toggle()

today = date.today()
hour = __import__("datetime").datetime.now().hour
greet = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
st.title(f"🎓 {greet}!")
st.caption("Your offline AI study assistant. Your notes, on your laptop.")

# ---------- Streak ----------
active = set(db.activity_dates())
d = today if today.isoformat() in active else today - timedelta(days=1)
streak = 0
while d.isoformat() in active:
    streak += 1
    d -= timedelta(days=1)

s = db.stats()
tests = db.list_tests()
avg = (round(100 * sum(t["score"] for t in tests) / sum(t["total"] for t in tests))
       if tests else None)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("🔥 Streak", f"{streak} days")
c2.metric("Files", s["documents"])
c3.metric("Questions asked", s["questions"])
c4.metric("Tests taken", len(tests))
c5.metric("Avg score", f"{avg}%" if avg is not None else "-")

# ---------- Quick links ----------
q1, q2, q3, q4, q5 = st.columns(5)
q1.page_link("pages/2_Chat.py", label="Ask a question", icon="💬")
q2.page_link("pages/3_Tests.py", label="Take a test", icon="📝")
q3.page_link("pages/5_Planner.py", label="Exam planner", icon="🗓️")
q4.page_link("pages/6_Learning_Path.py", label="Learning path", icon="🧭")
q5.page_link("pages/1_Upload.py", label="Upload notes", icon="📤")

st.divider()
left, right = st.columns(2)

# ---------- Today's tasks ----------
with left:
    st.subheader("✅ Today's tasks")
    exams = [e for e in db.list_exams()
             if date.fromisoformat(e["exam_date"]) >= today]
    shown = False
    for e in exams:
        exam_date = date.fromisoformat(e["exam_date"])
        topics = db.list_topics(e["id"])
        plan = make_plan(topics, exam_date)
        label = f"**{e['subject']} · {e['name']}**"
        if plan["status"] == "today":
            st.warning(f"{label}: exam is today. Light revision and rest well.")
            shown = True
            continue
        if plan["status"] != "ok":
            continue
        entry = next((x for x in plan["days"] if x["date"] == today), None)
        if not entry:
            continue
        shown = True
        icon = "📖 Study" if entry["kind"] == "Study" else "🔁 Revision"
        with st.container(border=True):
            st.markdown(f"{label}  \n{icon} · {(exam_date - today).days} days left")
            by_name = {t["name"]: t for t in topics}
            if not entry["topics"]:
                st.caption("Buffer day: catch up on anything you missed.")
            for name in entry["topics"]:
                if entry["kind"] == "Study":
                    t = by_name[name]
                    if st.checkbox(name, value=bool(t["done"]),
                                   key=f"home_{e['id']}_{t['id']}"):
                        db.set_topic_done(t["id"], True)
                        st.rerun()
                else:
                    st.markdown(f"- {name}")
    if not shown:
        st.info("Nothing planned for today. Add an exam on the **Planner** page.")

# ---------- Exam countdown ----------
with right:
    st.subheader("⏳ Upcoming exams")
    if not exams:
        st.caption("No upcoming exams.")
    for e in exams:
        days = (date.fromisoformat(e["exam_date"]) - today).days
        done, total = db.exam_progress(e["id"])
        st.markdown(f"**{e['subject']} · {e['name']}**: {days} days left "
                    f"({done}/{total} topics done)")
        st.progress(done / total if total else 0.0)

st.divider()
left, right = st.columns(2)

# ---------- Weak topics ----------
with left:
    st.subheader("⚠️ Needs attention")
    weak = db.weak_topics()[:5]
    if not weak:
        st.caption("No weak topics yet. Take a few tests to find them.")
    for w in weak:
        st.markdown(f"- **{w['topic']}** ({w['subject']}): {w['percent']}%")
    if weak:
        st.page_link("pages/3_Tests.py", label="Practice now", icon="📝")

# ---------- Recent chats + files ----------
with right:
    st.subheader("🕘 Recent chats")
    chats = db.list_chats()[:5]
    if not chats:
        st.caption("No chats yet.")
    for c in chats:
        st.markdown(f"- {c['title']}  \n  <small>{c['subject']} · {c['created_at']}</small>",
                    unsafe_allow_html=True)

st.divider()
st.subheader("📚 Files by subject")
subjects = db.list_subjects()
if not subjects:
    st.info("No subjects yet. Open the **Upload** page from the sidebar.")
for sub in subjects:
    docs = db.list_documents(sub["name"])
    st.markdown(f"**{sub['name']}**: {len(docs)} files, "
                f"{sum(d['chunks'] for d in docs)} chunks")