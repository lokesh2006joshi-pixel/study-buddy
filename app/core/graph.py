import heapq
import itertools
import json

import ollama

from app.core.llm import MODEL

WEIGHT = {"Easy": 1, "Medium": 2, "Hard": 3}

# Starter map for an AI Foundations course: (topic, difficulty, [prerequisites])
STARTER = [
    ("Introduction to AI", "Easy", []),
    ("Problem formulation", "Medium", ["Introduction to AI"]),
    ("State-space representation", "Medium", ["Problem formulation"]),
    ("Uninformed search (BFS, DFS)", "Medium", ["State-space representation"]),
    ("Heuristic functions", "Medium", ["Uninformed search (BFS, DFS)"]),
    ("Best First Search", "Medium", ["Heuristic functions"]),
    ("Hill Climbing", "Medium", ["Heuristic functions"]),
    ("A* Search", "Hard", ["Best First Search"]),
    ("Propositional logic", "Medium", ["Introduction to AI"]),
    ("First-order logic", "Hard", ["Propositional logic"]),
    ("Reasoning under uncertainty (Bayes)", "Hard", ["Propositional logic"]),
    ("Intelligent agents", "Easy", ["Introduction to AI"]),
    ("PEAS framework", "Easy", ["Intelligent agents"]),
    ("Machine Learning", "Medium", ["Introduction to AI"]),
    ("Deep Learning", "Hard", ["Machine Learning"]),
    ("Large Language Models", "Hard", ["Deep Learning"]),
    ("Retrieval-Augmented Generation", "Hard", ["Large Language Models"]),
    ("Hallucination and mitigation", "Medium", ["Retrieval-Augmented Generation"]),
]


def prereq_map(rows):
    """DB rows -> {topic: {required topics}}"""
    pm = {}
    for r in rows:
        pm.setdefault(r["topic"], set()).add(r["requires"])
    return pm


def ancestors(target, pm):
    """All topics that must be learned (directly or indirectly) before target."""
    seen, stack = set(), [target]
    while stack:
        t = stack.pop()
        for r in pm.get(t, ()):
            if r not in seen:
                seen.add(r)
                stack.append(r)
    return seen


def creates_cycle(topic, requires, pm):
    """Would adding 'topic requires <requires>' create a loop?"""
    return topic == requires or topic in ancestors(requires, pm)


def find_path(target, pm, cost, known, use_heuristic=True, limit=30000):
    """A* over states = set of learned topics.
    Returns dict: path, cost, expanded, complete."""
    known = set(known)
    needed = (ancestors(target, pm) | {target}) - known
    if not needed:
        return {"path": [], "cost": 0, "expanded": 0, "complete": True}

    def h(state):
        if not use_heuristic:
            return 0
        return sum(cost[t] for t in needed if t not in state)

    counter = itertools.count()
    start = frozenset()
    heap = [(h(start), h(start), next(counter), 0, start, [])]
    best_g = {start: 0}
    expanded = 0

    while heap:
        f, hv, _, g, state, path = heapq.heappop(heap)
        if g > best_g.get(state, float("inf")):
            continue
        if target in state:
            return {"path": path, "cost": g, "expanded": expanded, "complete": True}
        expanded += 1
        if expanded > limit:
            return {"path": None, "cost": None, "expanded": expanded, "complete": False}
        for t in sorted(needed - state):
            if pm.get(t, set()) - known <= state:       # all prerequisites done
                ns = state | {t}
                ng = g + cost[t]
                if ng < best_g.get(ns, float("inf")):
                    best_g[ns] = ng
                    heapq.heappush(heap, (ng + h(ns), h(ns), next(counter),
                                          ng, ns, path + [t]))
    return {"path": None, "cost": None, "expanded": expanded, "complete": False}


def to_dot(concepts, edges, path=None, known=None, target=None):
    """Graphviz description. Arrow goes from prerequisite to topic."""
    path, known = set(path or []), set(known or [])
    clean = lambda s: s.replace('"', "'")
    lines = [
        "digraph G {", "rankdir=LR;", 'bgcolor="transparent";',
        'node [shape=box, style="rounded,filled", fontname="Helvetica", '
        'fillcolor="#E5E7EB", fontcolor="#111827", color="#9CA3AF"];',
        'edge [color="#9CA3AF"];',
    ]
    for c in concepts:
        n = c["name"]
        if n == target:
            fill = "#F59E0B"
        elif n in path:
            fill = "#93C5FD"
        elif n in known:
            fill = "#86EFAC"
        else:
            fill = "#E5E7EB"
        lines.append(f'"{clean(n)}" [fillcolor="{fill}"];')
    for e in edges:
        lines.append(f'"{clean(e["requires"])}" -> "{clean(e["topic"])}";')
    lines.append("}")
    return "\n".join(lines)


def suggest_prereqs(names):
    """Ask the local model which topics depend on which. Output is validated."""
    listing = "\n".join(f"- {n}" for n in names)
    prompt = f"""You are a curriculum designer. Below is a list of study topics.
For each topic, decide which OTHER topics from the list a student must understand first.
Use only names from the list, spelled exactly. Add only direct, obvious prerequisites.
Many topics may have none.
Return JSON: {{"edges": [{{"topic": "...", "requires": "..."}}]}}

Topics:
{listing}"""
    try:
        reply = ollama.chat(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            format="json",
            options={"temperature": 0.1, "num_ctx": 4096},
        )
        data = json.loads(reply["message"]["content"])
    except Exception:
        return []
    lookup = {n.lower(): n for n in names}
    out = []
    for e in data.get("edges", []):
        t = lookup.get(str(e.get("topic", "")).strip().lower())
        r = lookup.get(str(e.get("requires", "")).strip().lower())
        if t and r and t != r:
            out.append((t, r))
    return out