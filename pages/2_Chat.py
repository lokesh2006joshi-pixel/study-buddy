import streamlit as st
from app.core import database as db
from app.core.llm import answer, NOT_FOUND_MSG, LANGUAGES

st.set_page_config(page_title="Chat", page_icon="💬", layout="wide")
st.title("💬 Study Chat")

subjects = [s["name"] for s in db.list_subjects()]
if not subjects:
    st.info("Go to the Upload page first, create a subject and add your notes.")
    st.stop()

# ---------- Sidebar ----------
with st.sidebar:
    choice = st.selectbox("Subject", ["All subjects"] + subjects)
    subject = None if choice == "All subjects" else choice
    language = st.selectbox("Answer language", list(LANGUAGES))
    if st.button("➕ New chat"):
        st.session_state.chat_id = None
        st.rerun()
    st.divider()
    st.caption("Previous chats")
    for c in db.list_chats(subject)[:30]:
        if st.button(c["title"][:35], key=f"chat_{c['id']}"):
            st.session_state.chat_id = c["id"]
            st.rerun()

chat_id = st.session_state.get("chat_id")


# ---------- Helpers ----------
def show_sources(sources):
    with st.expander("📎 Sources and scores"):
        for i, s in enumerate(sources, 1):
            st.markdown(f"**[{i}] {s['source']}**, page {s['page']}, score `{s['score']:.2f}`")
            st.caption(s["text"])


def show_fallback(question):
    st.warning(NOT_FOUND_MSG)
    st.caption("Copy this question and paste it into ChatGPT:")
    st.code(question, language=None)
    st.link_button("🌐 Open ChatGPT", "https://chatgpt.com")


# ---------- Show old messages ----------
last_question = ""
if chat_id:
    for m in db.get_messages(chat_id):
        with st.chat_message(m["role"]):
            if m["role"] == "user":
                last_question = m["content"]
                st.markdown(m["content"])
            elif m["found"]:
                st.markdown(m["content"])
                show_sources(m["sources"])
            else:
                show_fallback(last_question)
                if m["sources"]:
                    show_sources(m["sources"])
else:
    st.caption("New chat. Type your question below.")

# ---------- New question ----------
q = st.chat_input("Ask anything from your notes...")
if q:
    if chat_id is None:
        chat_id = db.create_chat(subject or "All subjects", q[:40])
        st.session_state.chat_id = chat_id

    db.add_message(chat_id, "user", q)
    with st.chat_message("user"):
        st.markdown(q)

    with st.chat_message("assistant"):
        with st.spinner("Searching your notes..."):
            text, hits = answer(q, subject, language)
        sources = [{"source": h["source"], "page": h["page"],
                    "score": h["score"], "text": h["text"][:300]} for h in hits]
        if text:
            st.markdown(text)
            show_sources(sources)
            db.add_message(chat_id, "assistant", text, sources, found=1)
        else:
            show_fallback(q)
            if sources:
                show_sources(sources)
            db.add_message(chat_id, "assistant", NOT_FOUND_MSG, sources, found=0)