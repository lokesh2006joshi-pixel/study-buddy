print("1. Checking libraries...")
import streamlit, chromadb, pypdf, pptx, docx, ollama
from sentence_transformers import SentenceTransformer
print("   Libraries OK")

print("2. Checking embedding model (pehli baar download hoga)...")
model = SentenceTransformer("BAAI/bge-base-en-v1.5", device="cpu")
vec = model.encode("test sentence")
print("   Embedding OK, size:", len(vec))

print("3. Checking Ollama AI...")
reply = ollama.chat(
    model="llama3.2:3b",
    messages=[{"role": "user", "content": "Say hi in one short line."}],
)
print("   AI says:", reply["message"]["content"])

print("\nSab kuch ready hai!")