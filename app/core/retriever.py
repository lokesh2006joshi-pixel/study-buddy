from rank_bm25 import BM25Okapi
import re
from app.core.ingest import get_model, get_collection

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def _tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def _vector_hits(question, subject, n):
    vec = get_model().encode(QUERY_PREFIX + question, normalize_embeddings=True)
    where = {"subject": subject} if subject else None
    res = get_collection().query(
        query_embeddings=[vec.tolist()], n_results=n, where=where
    )
    out = []
    for doc, meta, dist in zip(
        res["documents"][0], res["metadatas"][0], res["distances"][0]
    ):
        out.append({"text": doc, "source": meta["source"], "page": meta["page"],
                    "subject": meta["subject"], "score": 1 - dist})
    return out


def _keyword_hits(question, subject, n):
    where = {"subject": subject} if subject else None
    data = get_collection().get(where=where, include=["documents", "metadatas"])
    docs, metas = data["documents"], data["metadatas"]
    if not docs:
        return []
    bm25 = BM25Okapi([_tokens(d) for d in docs])
    scores = bm25.get_scores(_tokens(question))
    order = sorted(range(len(docs)), key=lambda i: scores[i], reverse=True)[:n]
    return [{"text": docs[i], "source": metas[i]["source"], "page": metas[i]["page"],
             "subject": metas[i]["subject"], "bm25": scores[i]}
            for i in order if scores[i] > 0]


def retrieve(question, subject=None, top_k=4):
    """Hybrid: vector + BM25 ko Reciprocal Rank Fusion se milata hai."""
    vec_hits = _vector_hits(question, subject, 15)
    kw_hits = _keyword_hits(question, subject, 15)

    key = lambda h: (h["source"], h["page"], h["text"][:60])
    fused, info = {}, {}
    for rank, h in enumerate(vec_hits):
        fused[key(h)] = fused.get(key(h), 0) + 1 / (60 + rank)
        info[key(h)] = dict(h)
    for rank, h in enumerate(kw_hits):
        fused[key(h)] = fused.get(key(h), 0) + 1 / (60 + rank)
        info.setdefault(key(h), dict(h))

    # Jo chunk sirf keyword se mila, uska vector score 0 rakhte hain
    vec_score = {key(h): h["score"] for h in vec_hits}
    best = sorted(fused, key=fused.get, reverse=True)[:top_k]
    hits = []
    for k in best:
        h = info[k]
        h["score"] = vec_score.get(k, 0.0)
        hits.append(h)

    # Guard ke liye hamesha sabse accha vector score
    top_vec = max((h["score"] for h in vec_hits), default=0.0)
    if hits:
        hits[0]["guard_score"] = top_vec
    return hits