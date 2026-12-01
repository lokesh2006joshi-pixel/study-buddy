import pathlib
import re
import streamlit as st
from app.core import database as db
from app.core.ingest import ingest_file

st.set_page_config(page_title="Upload", page_icon="📤", layout="wide")
st.title("📤 Upload study material")
st.caption("PDF, PPTX, DOCX or TXT. Add new material anytime; old material stays safe.")

with st.expander("➕ Create a new subject", expanded=not db.list_subjects()):
    new_subject = st.text_input("Subject name", placeholder="e.g. AI Foundations")
    if st.button("Add subject"):
        if new_subject.strip():
            db.add_subject(new_subject.strip())
            st.success(f"'{new_subject.strip()}' added")
            st.rerun()
        else:
            st.warning("Enter a name first")

subjects = [s["name"] for s in db.list_subjects()]
if not subjects:
    st.info("Create a subject above to get started.")
    st.stop()

subject = st.selectbox("Which subject?", subjects)
files = st.file_uploader(
    "Choose files", type=["pdf", "pptx", "docx", "txt"], accept_multiple_files=True
)
st.caption("Old .ppt/.doc files are not supported. Save them as .pptx/.docx first.")

if st.button("📥 Add to notes", type="primary", disabled=not files):
    folder = pathlib.Path("data") / re.sub(r"[^A-Za-z0-9_-]", "_", subject)
    folder.mkdir(parents=True, exist_ok=True)
    for f in files:
        path = folder / f.name
        path.write_bytes(f.getbuffer())
        with st.spinner(f"Reading {f.name}..."):
            try:
                n = ingest_file(path, subject)
            except Exception as e:
                st.error(f"{f.name}: error: {e}")
                continue
        if n == 0:
            st.warning(f"{f.name}: no text found (it may be a scanned file)")
        else:
            db.add_document(subject, f.name, n)
            st.success(f"{f.name}: {n} chunks added")

st.divider()
st.subheader("📚 Your files")
docs = db.list_documents()
if docs:
    st.dataframe(
        [{"Subject": d["subject"], "File": d["filename"],
          "Chunks": d["chunks"], "Uploaded": d["uploaded_at"]} for d in docs],
        hide_index=True,
    )
else:
    st.caption("No files yet.")