import streamlit as st
from app.core import database as db
from app.core.graph import (STARTER, WEIGHT, creates_cycle, find_path,
                            prereq_map, suggest_prereqs, to_dot)

st.set_page_config(page_title="Learning Path", page_icon="🧭", layout="wide")
st.title("🧭 Learning Path (A* Planner)")
st.caption("Tell the app what you want to learn. It finds the cheapest order of "
           "prerequisites using A* search.")

subjects = [s["name"] for s in db.list_subjects()]
if not subjects:
    st.info("Create a subject on the Upload page first.")
    st.stop()

subject = st.selectbox("Subject", subjects)

# ---------- Build the map ----------
with st.expander("🛠 Build your topic map", expanded=not db.list_concepts(subject)):
    st.caption("Start with the starter map, import topics from your Planner, "
               "or add everything yourself below.")
    b1, b2, b3 = st.columns(3)

    if b1.button("📚 Load starter AI map"):
        for name, diff, _ in STARTER:
            db.add_concept(subject, name, diff)
        for name, _, reqs in STARTER:
            for r in reqs:
                db.add_prereq(subject, name, r)
        st.success("Starter map loaded.")

    if b2.button("📥 Import topics from Planner"):
        names = db.topics_for_subject(subject)
        if not names:
            st.warning("No planner topics for this subject yet.")
        else:
            for n in names:
                db.add_concept(subject, n, "Medium")
            st.success(f"Imported {len(names)} topics.")

    if b3.button("✨ AI: suggest prerequisites"):
        names = [c["name"] for c in db.list_concepts(subject)]
        if len(names) < 2:
            st.warning("Add at least 2 topics first.")
        else:
            with st.spinner("Thinking about which topics depend on which..."):
                pairs = suggest_prereqs(names)
            pm = prereq_map(db.list_prereqs(subject))
            added = 0
            for t, r in pairs:
                if not creates_cycle(t, r, pm):
                    db.add_prereq(subject, t, r)
                    pm.setdefault(t, set()).add(r)
                    added += 1
            st.success(f"Added {added} prerequisite links. Review them below; "
                       "AI suggestions can be wrong.")

concepts = db.list_concepts(subject)
edges = db.list_prereqs(subject)

if not concepts:
    st.info("Your map is empty. Use one of the buttons above.")
    st.stop()

names = [c["name"] for c in concepts]
cost = {c["name"]: WEIGHT.get(c["difficulty"], 2) for c in concepts}
known = {c["name"] for c in concepts if c["known"]}
pm = prereq_map(edges)

st.divider()
left, right = st.columns(2)

# ---------- Topics ----------
with left:
    st.subheader("Topics")
    a, b, c = st.columns([4, 2, 1])
    new_name = a.text_input("Topic", label_visibility="collapsed",
                            placeholder="Add a topic")
    new_diff = b.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1,
                           label_visibility="collapsed")
    if c.button("Add", key="add_concept"):
        if new_name.strip():
            db.add_concept(subject, new_name.strip(), new_diff)
            st.rerun()
    st.caption("Tick a topic if you already know it. It will be skipped in your path.")
    for con in concepts:
        x1, x2, x3 = st.columns([6, 2, 1])
        ticked = x1.checkbox(con["name"], value=bool(con["known"]), key=f"k{con['id']}")
        if ticked != bool(con["known"]):
            db.set_concept_known(con["id"], ticked)
            st.rerun()
        x2.caption(con["difficulty"])
        if x3.button("🗑", key=f"dc{con['id']}"):
            db.delete_concept(subject, con["name"])
            st.rerun()

# ---------- Prerequisites ----------
with right:
    st.subheader("Prerequisites")
    if len(names) >= 2:
        p1, p2, p3 = st.columns([4, 4, 1])
        topic = p1.selectbox("Topic", names, key="pr_topic",
                             label_visibility="collapsed")
        requires = p2.selectbox("requires", names, key="pr_req",
                                label_visibility="collapsed")
        if p3.button("Link", key="add_prereq"):
            if creates_cycle(topic, requires, pm):
                st.error("That link would create a loop, so it was not added.")
            else:
                db.add_prereq(subject, topic, requires)
                st.rerun()
        st.caption("Read it as: *topic* requires *requires* first.")
    if not edges:
        st.info("No links yet.")
    for e in edges:
        y1, y2 = st.columns([8, 1])
        y1.markdown(f"**{e['topic']}** ← needs *{e['requires']}*")
        if y2.button("🗑", key=f"de{e['id']}"):
            db.delete_prereq(e["id"])
            st.rerun()

# ---------- Find the path ----------
st.divider()
st.subheader("🎯 Find my learning path")
target = st.selectbox("I want to learn", names)

if st.button("Find path", type="primary"):
    result = find_path(target, pm, cost, known, use_heuristic=True)
    baseline = find_path(target, pm, cost, known, use_heuristic=False)

    if not result["complete"]:
        st.error("This map is too large for an exact search. Mark some topics as known.")
    elif not result["path"]:
        st.success("You already know this topic (and everything it needs).")
    else:
        weak = {w["topic"].lower() for w in db.weak_topics()
                if w["subject"] == subject}
        st.success(f"{len(result['path'])} topics to learn. "
                   f"Total effort: {result['cost']} study units "
                   "(Easy = 1, Medium = 2, Hard = 3).")
        diff_of = {c["name"]: c["difficulty"] for c in concepts}
        for i, name in enumerate(result["path"], 1):
            line = f"**Step {i}: {name}**  ·  {diff_of[name]}"
            if name.lower() in weak:
                line += "  ⚠️ weak in your tests"
            st.markdown(line)

        m1, m2 = st.columns(2)
        m1.metric("A* states expanded", result["expanded"])
        base_txt = (str(baseline["expanded"]) if baseline["complete"]
                    else f"{baseline['expanded']}+ (stopped)")
        m2.metric("Without heuristic (UCS)", base_txt)
        st.caption("Fewer expanded states means the heuristic is guiding the search well.")

        st.graphviz_chart(to_dot(concepts, edges, result["path"], known, target))
        st.caption("🟧 target · 🟦 path · 🟩 already known")

with st.expander("🗺 Full topic map"):
    st.graphviz_chart(to_dot(concepts, edges, known=known))