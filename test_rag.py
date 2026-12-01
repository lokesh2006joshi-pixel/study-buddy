import sys
from app.core.llm import answer, NOT_FOUND_MSG

subject = sys.argv[1] if len(sys.argv) > 1 else None

while True:
    q = input("\nSawaal (q = band): ")
    if q.strip().lower() == "q":
        break
    text, hits = answer(q, subject)
    print("\n" + (text if text else NOT_FOUND_MSG))
    print("\nSources:")
    for i, h in enumerate(hits, 1):
        print(f"  [{i}] {h['source']} p.{h['page']}  score={h['score']:.2f}")