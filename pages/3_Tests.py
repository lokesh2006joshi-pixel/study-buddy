import streamlit as st
from app.core import database as db
from app.core.quiz import generate_quiz

st.set_page_config(page_title="Tests", page_icon="📝", layout="wide")
st.title("📝 Practice Tests")

subjects = [s["name"] for s in db.list_subjects()]
if not subjects:
    st.info("Create a subject and upload notes first.")
    st.stop()

if "quiz" not in st.session_state:
    st.session_state.quiz = None

# ---------- Setup ----------
with st.expander("⚙️ New test", expanded=st.session_state.quiz is None):
    c1, c2 = st.columns(2)
    subject = c1.selectbox("Subject", subjects)
    topic_choice = c2.selectbox("Topic", ["Whole subject"] + db.topics_for_subject(subject))
    c3, c4 = st.columns(2)
    n = c3.slider("Number of questions", 3, 10, 5)
    difficulty = c4.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)
    st.caption("Topics come from your Planner. Questions are made only from your uploaded notes.")

    if st.button("🚀 Generate test", type="primary"):
        if not db.list_documents(subject):
            st.warning("No files uploaded for this subject yet.")
        else:
            topic = "" if topic_choice == "Whole subject" else topic_choice
            bar = st.progress(0.0, text="Writing questions from your notes...")
            qs = generate_quiz(subject, topic, n, difficulty,
                               on_progress=lambda p: bar.progress(p))
            bar.empty()
            if not qs:
                st.error("Could not generate questions. Try another topic or upload more notes.")
            else:
                for i in range(10):
                    st.session_state.pop(f"q{i}", None)
                st.session_state.quiz = {
                    "subject": subject, "topic": topic_choice, "difficulty": difficulty,
                    "questions": qs, "submitted": False, "answers": [],
                }
                st.rerun()

quiz = st.session_state.quiz

# ---------- Taking the test ----------
if quiz and not quiz["submitted"]:
    st.subheader(f"{quiz['subject']} · {quiz['topic']} · {quiz['difficulty']}")
    with st.form("quiz_form"):
        for i, q in enumerate(quiz["questions"]):
            st.markdown(f"**Q{i + 1}. {q['question']}**")
            st.radio("Answer", q["options"], index=None, key=f"q{i}",
                     label_visibility="collapsed")
            st.write("")
        submitted = st.form_submit_button("Submit test", type="primary")
    if submitted:
        answers = [st.session_state.get(f"q{i}") for i in range(len(quiz["questions"]))]
        score = sum(1 for a, q in zip(answers, quiz["questions"]) if a == q["answer"])
        db.add_test(quiz["subject"], quiz["topic"], quiz["difficulty"],
                    score, len(quiz["questions"]))
        quiz["submitted"] = True
        quiz["answers"] = answers
        st.rerun()

# ---------- Result ----------
if quiz and quiz["submitted"]:
    total = len(quiz["questions"])
    score = sum(1 for a, q in zip(quiz["answers"], quiz["questions"]) if a == q["answer"])
    pct = round(100 * score / total)
    st.subheader(f"Score: {score} / {total}  ({pct}%)")
    st.progress(score / total)
    if pct < 60:
        st.warning("This topic needs more revision. It will show up under weak topics in Progress.")
    else:
        st.success("Good work!")

    for i, (q, a) in enumerate(zip(quiz["questions"], quiz["answers"]), 1):
        ok = a == q["answer"]
        with st.container(border=True):
            st.markdown(f"{'✅' if ok else '❌'} **Q{i}. {q['question']}**")
            st.markdown(f"Your answer: {a if a else '_not answered_'}")
            if not ok:
                st.markdown(f"Correct answer: **{q['answer']}**")
            if q["explanation"]:
                st.caption(q["explanation"])
            st.caption(f"📎 {q['source']}, page {q['page']}")

    if st.button("🔄 Take another test"):
        st.session_state.quiz = None
        st.rerun()