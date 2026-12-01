from datetime import date
import streamlit as st
from app.core import database as db
from app.core.planner import make_plan, suggest_topics

st.set_page_config(page_title="Planner", page_icon="🗓️", layout="wide")
st.title("🗓️ Exam Planner")

subjects = [s["name"] for s in db.list_subjects()]
if not subjects:
    st.info("Create a subject on the Upload page first.")
    st.stop()

# ---------- Add exam ----------
with st.expander("➕ Add an exam", expanded=not db.list_exams()):
    c1, c2, c3 = st.columns(3)
    ex_subject = c1.selectbox("Subject", subjects, key="ex_subject")
    ex_name = c2.text_input("Exam name", placeholder="e.g. Mid-term")
    ex_date = c3.date_input("Exam date", min_value=date.today())
    if st.button("Save exam"):
        if ex_name.strip():
            db.add_exam(ex_subject, ex_name.strip(), ex_date)
            st.rerun()
        else:
            st.warning("Enter an exam name")

exams = db.list_exams()
if not exams:
    st.stop()

# ---------- Pick exam ----------
labels = {e["id"]: f"{e['subject']} · {e['name']} · {e['exam_date']}" for e in exams}
exam_id = st.selectbox("Select exam", list(labels), format_func=lambda i: labels[i])
exam = next(e for e in exams if e["id"] == exam_id)
exam_date = date.fromisoformat(exam["exam_date"])
days_left = (exam_date - date.today()).days

done, total = db.exam_progress(exam_id)
m1, m2, m3 = st.columns(3)
m1.metric("Days left", max(days_left, 0))
m2.metric("Topics done", f"{done} / {total}")
m3.metric("Subject", exam["subject"])
st.progress(done / total if total else 0.0)

if st.button("🗑 Delete this exam"):
    db.delete_exam(exam_id)
    st.rerun()

st.divider()
left, right = st.columns([1, 1])

# ---------- Topics ----------
with left:
    st.subheader("Topics")

    a, b, c = st.columns([4, 2, 1])
    new_topic = a.text_input("Topic", label_visibility="collapsed",
                             placeholder="Add a topic, e.g. A* Search")
    diff = b.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1,
                       label_visibility="collapsed")
    if c.button("Add"):
        if new_topic.strip():
            db.add_topic(exam_id, new_topic.strip(), diff)
            st.rerun()

    if st.button("✨ Suggest topics from my notes"):
        with st.spinner("Reading your notes..."):
            found = suggest_topics(exam["subject"])
        if not found:
            st.warning("No notes found for this subject. Upload files first.")
        else:
            existing = [t["name"].lower() for t in db.list_topics(exam_id)]
            for name in found:
                if name.lower() not in existing:
                    db.add_topic(exam_id, name, "Medium")
            st.rerun()
    st.caption("AI suggestions can be imperfect. Delete or fix anything that looks wrong.")

    topics = db.list_topics(exam_id)
    if not topics:
        st.info("No topics yet. Add some above.")
    for t in topics:
        x1, x2, x3 = st.columns([6, 2, 1])
        checked = x1.checkbox(t["name"], value=bool(t["done"]), key=f"t{t['id']}")
        if checked != bool(t["done"]):
            db.set_topic_done(t["id"], checked)
            st.rerun()
        x2.caption(t["difficulty"])
        if x3.button("🗑", key=f"d{t['id']}"):
            db.delete_topic(t["id"])
            st.rerun()

# ---------- Plan ----------
with right:
    st.subheader("Your study plan")
    plan = make_plan(db.list_topics(exam_id), exam_date)

    if plan["status"] == "past":
        st.warning("This exam date has passed.")
    elif plan["status"] == "today":
        st.warning("Exam is today. Do a light revision and rest well.")
    elif plan["status"] == "all_done":
        st.success("All topics are done. Use the remaining days for revision and tests.")
    elif not db.list_topics(exam_id):
        st.info("Add topics to generate a plan.")
    else:
        st.caption("The plan updates automatically when you tick topics or when days pass.")
        for d in plan["days"]:
            is_today = d["date"] == date.today()
            icon = "📖" if d["kind"] == "Study" else "🔁"
            title = d["date"].strftime("%a, %d %b") + ("  (today)" if is_today else "")
            with st.container(border=True):
                st.markdown(f"**{title}** · {icon} {d['kind']}")
                if d["topics"]:
                    for name in d["topics"]:
                        st.markdown(f"- {name}")
                else:
                    st.caption("Buffer day: catch up on anything you missed.")