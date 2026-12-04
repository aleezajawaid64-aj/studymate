"""
app.py - The web UI (Streamlit). Run with:  streamlit run app.py
Pages: Login/Signup -> My Notes, Study Agent, Quiz, Study Plans
"""
from datetime import date, timedelta

import streamlit as st

import agents
import db
import rag

st.set_page_config(page_title="StudyMate", page_icon="📚", layout="wide")


# =====================================================================
# LOGIN / SIGNUP
# =====================================================================
def auth_page():
    st.title("📚 StudyMate")
    st.caption("Your AI study agent: upload your notes, chat, take quizzes, get a study plan.")

    login_tab, signup_tab = st.tabs(["Login", "Sign up"])

    with login_tab:
        with st.form("login"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Login", type="primary"):
                try:
                    db.sign_in(email, password)
                    st.rerun()
                except Exception as e:
                    st.error(f"Login failed: {e}")

    with signup_tab:
        with st.form("signup"):
            email = st.text_input("Email", key="su_email")
            password = st.text_input("Password (min 6 characters)", type="password", key="su_pass")
            if st.form_submit_button("Create account", type="primary"):
                try:
                    db.sign_up(email, password)
                    st.success("Account created! Now log in from the Login tab.")
                except Exception as e:
                    st.error(f"Sign up failed: {e}")


# =====================================================================
# PAGE 1: MY NOTES (upload PDFs -> RAG knowledge base)
# =====================================================================
def notes_page(sb, user):
    st.header("📂 My Notes")
    st.write("Upload your notes. The agent will answer only from these.")
    st.caption("Supported: PDF (typed or scanned), Word, PowerPoint, Excel, CSV, TXT, "
               "and photos of notes (PNG/JPG). Scanned pages and photos are read with OCR.")

    files = st.file_uploader("Upload files", type=rag.SUPPORTED_TYPES, accept_multiple_files=True)
    if files and st.button("Process files", type="primary"):
        for f in files:
            status = st.status(f"Processing {f.name}...")
            try:
                n = rag.ingest_file(sb, user["id"], f.name, f.getvalue(), progress=status.write)
                status.update(label=f"{f.name}: {n} chunks saved", state="complete")
            except Exception as e:
                status.update(label=f"{f.name}: {e}", state="error")

    st.subheader("Uploaded notes")
    docs = db.list_documents(sb, user["id"])
    if not docs:
        st.info("No notes yet.")
    for d in docs:
        col1, col2 = st.columns([5, 1])
        col1.write(f"📄 {d['name']}  ·  {d['created_at'][:10]}")
        if col2.button("Delete", key=f"del_{d['id']}"):
            db.delete_document(sb, user["id"], d["id"])
            st.rerun()


# =====================================================================
# PAGE 2: STUDY AGENT (chat with the tool-using agent)
# =====================================================================
def show_steps(steps):
    if steps:
        with st.expander(f"🛠️ Agent steps ({len(steps)} tool calls)"):
            for i, s in enumerate(steps, 1):
                st.markdown(f"**{i}. `{s['tool']}`** {s['args']}")
                st.code(s["result"][:600], language=None)


def agent_page(sb, user):
    st.header("🤖 Study Agent")
    st.caption('Try: "Explain normalization from my notes", "Make a 5 question quiz on SQL joins", '
               '"My DBMS exam is on 2026-12-15, make my study plan", "What are my weak topics?"')

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            show_steps(m.get("steps"))

    prompt = st.chat_input("Ask StudyMate...")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Thinking and using tools..."):
                history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
                try:
                    reply, steps = agents.run_agent(sb, user["id"], history)
                except Exception as e:
                    reply, steps = f"Something went wrong: {e}", []
            st.markdown(reply)
            show_steps(steps)
        st.session_state.messages.append({"role": "assistant", "content": reply, "steps": steps})


# =====================================================================
# PAGE 3: QUIZ
# =====================================================================
def quiz_page(sb, user):
    st.header("📝 Quiz")

    # Make a new quiz directly (the agent can also make one from chat)
    with st.expander("➕ Create a new quiz", expanded=False):
        with st.form("new_quiz"):
            topic = st.text_input("Topic (from your notes)")
            n = st.slider("Number of questions", 3, 10, 5)
            if st.form_submit_button("Generate", type="primary") and topic:
                with st.spinner("Quiz Maker agent is reading your notes..."):
                    qs = agents.quiz_maker_agent(sb, topic, n)
                if qs:
                    db.save_quiz(sb, user["id"], topic, qs)
                    st.success("Quiz created!")
                else:
                    st.error("No notes found on this topic.")

    # Show result of the last submitted quiz
    if "last_result" in st.session_state:
        r = st.session_state.pop("last_result")
        st.success(f"Score: {r['score']}/{r['total']}")
        if r["explanation"]:
            st.subheader("👩‍🏫 Tutor agent explains your mistakes")
            st.markdown(r["explanation"])

    quizzes = db.list_quizzes(sb, user["id"])
    pending = [q for q in quizzes if q["score"] is None]
    done = [q for q in quizzes if q["score"] is not None]

    st.subheader("Quizzes to take")
    if not pending:
        st.info("No pending quizzes. Create one above or ask the Study Agent.")
    else:
        labels = {f"{q['topic']} ({q['total']} Qs) · {q['created_at'][:10]}": q for q in pending}
        quiz = labels[st.selectbox("Choose a quiz", list(labels))]
        with st.form(f"take_{quiz['id']}"):
            answers = []
            for i, q in enumerate(quiz["questions"]):
                answers.append(st.radio(f"**Q{i+1}. {q['question']}**", q["options"], index=None, key=f"{quiz['id']}_{i}"))
            if st.form_submit_button("Submit", type="primary"):
                score, wrong = 0, []
                for q, a in zip(quiz["questions"], answers):
                    correct = q["options"][q["answer_index"]]
                    if a == correct:
                        score += 1
                    else:
                        wrong.append({"question": q["question"], "chosen": a or "(no answer)", "correct": correct})
                db.submit_quiz_score(sb, user["id"], quiz["id"], score)
                explanation = ""
                if wrong:
                    with st.spinner("Tutor agent is preparing explanations..."):
                        try:
                            explanation = agents.tutor_agent(sb, wrong)
                        except Exception as e:
                            explanation = f"(Tutor unavailable: {e})"
                st.session_state.last_result = {"score": score, "total": quiz["total"], "explanation": explanation}
                st.rerun()

    st.subheader("History")
    for q in done:
        st.write(f"✅ {q['topic']}: **{q['score']}/{q['total']}** · {q['taken_at'][:10]}")


# =====================================================================
# PAGE 4: STUDY PLANS
# =====================================================================
def plans_page(sb, user):
    st.header("📅 Study Plans")
    st.caption('You can also ask the Study Agent: "My DLD exam is on 2026-12-20, I can study 3 hours a day. Make a plan."')

    # Make a new plan directly (the agent can also make one from chat)
    with st.expander("➕ Create a new study plan", expanded=True):
        with st.form("new_plan"):
            subject = st.text_input("Subject / topic (from your notes)", placeholder="e.g. DLD")
            exam_date = st.date_input("Exam date", min_value=date.today() + timedelta(days=1))
            hours = st.slider("Hours you can study per day", 1, 8, 2)
            if st.form_submit_button("Create plan", type="primary") and subject:
                with st.spinner("Planner agent is reading your notes and weak topics..."):
                    result = agents.tool_make_study_plan(sb, user["id"], subject, exam_date.isoformat(), hours)
                if result.startswith("Plan saved"):
                    st.success("Plan created! See it below.")
                else:
                    st.error(result)

    st.subheader("My plans")
    plans = db.list_plans(sb, user["id"])
    if not plans:
        st.info("No plans yet.")
    for p in plans:
        with st.expander(f"{p['subject']} · exam {p['exam_date']}"):
            st.markdown(p["plan"])


# =====================================================================
# MAIN
# =====================================================================
user = db.current_user()
if not user:
    auth_page()
else:
    sb = db.get_client()
    with st.sidebar:
        st.title("📚 StudyMate")
        st.write(f"👤 {user['email']}")
        page = st.radio("Go to", ["📂 My Notes", "🤖 Study Agent", "📝 Quiz", "📅 Study Plans"])
        if st.button("Logout"):
            db.sign_out()
            st.rerun()

    if page == "📂 My Notes":
        notes_page(sb, user)
    elif page == "🤖 Study Agent":
        agent_page(sb, user)
    elif page == "📝 Quiz":
        quiz_page(sb, user)
    else:
        plans_page(sb, user)
