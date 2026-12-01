import pathlib
from pypdf import PdfReader
from pptx import Presentation
from docx import Document
from sentence_transformers import SentenceTransformer
import chromadb

DB_PATH = "db"
_model = None


def get_model():
    """Embedding model ek hi baar load hota hai."""
    global _model
    if _model is None:
        _model = SentenceTransformer("BAAI/bge-base-en-v1.5", device="cpu")
    return _model


def get_collection():
    client = chromadb.PersistentClient(path=DB_PATH)
    return client.get_or_create_collection(
        "notes", metadata={"hnsw:space": "cosine"}
    )


def _split_long_text(text, size=3000):
    """DOCX/TXT mein pages nahi hote, isliye bade text ko sections mein baantte hain."""
    return [(i + 1, text[s:s + size]) for i, s in enumerate(range(0, len(text), size))]


def read_file(path):
    """File padhke [(page_ya_slide_number, text), ...] wapas deta hai."""
    path = pathlib.Path(path)
    ext = path.suffix.lower()

    if ext == ".pdf":
        return [(n, p.extract_text() or "")
                for n, p in enumerate(PdfReader(path).pages, start=1)]

    if ext == ".pptx":
        slides = []
        for n, slide in enumerate(Presentation(path).slides, start=1):
            texts = [shape.text for shape in slide.shapes if shape.has_text_frame]
            slides.append((n, "\n".join(texts)))
        return slides

    if ext == ".docx":
        text = "\n".join(p.text for p in Document(path).paragraphs)
        return _split_long_text(text)

    if ext == ".txt":
        return _split_long_text(path.read_text(encoding="utf-8", errors="ignore"))

    raise ValueError(f"Ye file type support nahi hai: {ext}")


def chunk_text(text, size=900, overlap=150):
    chunks, start = [], 0
    while start < len(text):
        piece = text[start:start + size].strip()
        if len(piece) > 50:
            chunks.append(piece)
        start += size - overlap
    return chunks


def ingest_file(path, subject):
    """File ko almari mein rakhta hai. Kitne chunks bane, wo number wapas deta hai."""
    path = pathlib.Path(path)
    col = get_collection()

    # Same file dobara upload ho toh purane chunks hata do
    col.delete(where={"$and": [{"source": path.name}, {"subject": subject}]})

    ids, docs, metas = [], [], []
    for page_no, text in read_file(path):
        for i, chunk in enumerate(chunk_text(text)):
            ids.append(f"{subject}-{path.name}-p{page_no}-c{i}")
            docs.append(chunk)
            metas.append({"subject": subject, "source": path.name, "page": page_no})

    if not docs:
        return 0  # text nahi mila (scanned PDF ho sakta hai)

    vectors = get_model().encode(docs, normalize_embeddings=True, show_progress_bar=True)
    col.upsert(ids=ids, documents=docs, metadatas=metas, embeddings=vectors.tolist())
    return len(docs)