import sys
from app.core.ingest import ingest_file, get_collection, get_model

if len(sys.argv) < 3:
    print("Use: python test_ingest.py <file path> <subject>")
    sys.exit()

path, subject = sys.argv[1], sys.argv[2]

n = ingest_file(path, subject)
print(f"\n{n} chunks almari mein rakh diye (subject: {subject})")

if n == 0:
    print("Koi text nahi mila. Shayad scanned PDF hai.")
    sys.exit()

while True:
    q = input("\nSawaal pucho (band karne ke liye q): ")
    if q.strip().lower() == "q":
        break
    prefix = "Represent this sentence for searching relevant passages: "
    vec = get_model().encode(prefix + q, normalize_embeddings=True)
    res = get_collection().query(
        query_embeddings=[vec.tolist()], n_results=3, where={"subject": subject}
    )
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        print(f"\n--- {meta['source']} | page {meta['page']} | score {1 - dist:.2f}")
        print(doc[:300])