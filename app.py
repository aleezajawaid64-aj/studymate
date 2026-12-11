"""
app.py - The web UI (Streamlit). Run with:  streamlit run app.py
Pages: Login/Signup -> Home, My Notes, Study Agent, Quiz, Study Plans
"""
from datetime import date, timedelta

import streamlit as st

import agents
import db
import rag
import ui

st.set_page_config(page_title="StudyMate · AI Study Agent", page_icon="📚", layout="wide")
ui.apply_style()

PAGES = ["📊 Dashboard", "📂 My Notes", "🤖 Study Agent", "📝 Quiz", "📅 Study Plans"]
FILE_ICONS = {"pdf": "📕", "docx": "📘", "pptx": "📙", "xlsx": "📗", "csv": "📗",
              "txt": "📄", "md": "📄", "png": "🖼️", "jpg": "🖼️", "jpeg": "🖼️"}


def go_to(page: str):
    """Button callback: switch page from inside a page."""
    st.session_state.nav = page


def roman_urdu_on() -> bool:
    return st.session_state.get("roman_urdu", False)


# =====================================================================
# LOGIN / SIGNUP
# =====================================================================
def auth_page():
    st.write("")
    left, gap, right = st.columns([1.25, 0.1, 1])

    with left:
        ui.hero()

    with right:
        st.write("")
        st.write("")
        with st.container(border=True):
            st.markdown("### Get started")
            st.caption("Log in or create a free account to start studying smarter.")
            login_tab, signup_tab = st.tabs(["🔐 Login", "✨ Sign up"])

            with login_tab:
                with st.form("login", border=False):
                    email = st.text_input("Email", placeholder="you@example.com")
                    password = st.text_input("Password", type="password")
                    if st.form_submit_button("Login", type="primary", width="stretch"):
                        try:
                            db.sign_in(email, password)
                            st.rerun()
                        except Exception as e:
                            msg = str(e).lower()
                            if "not confirmed" in msg:
                                st.error("Please confirm your email first (check your inbox).")
                            elif "rate limit" in msg or "too many" in msg:
                                st.error("Too many attempts. Please wait a minute and try again.")
                            else:
                                st.error("Invalid email or password. Please try again.")

            with signup_tab:
                with st.form("signup", border=False):
                    email = st.text_input("Email", key="su_email", placeholder="you@example.com")
                    password = st.text_input("Password (min 6 characters)", type="password", key="su_pass")
                    if st.form_submit_button("Create account", type="primary", width="stretch"):
                        try:
                            db.sign_up(email, password)
                            st.success("Account created! 🎉 Now log in from the Login tab.")
                        except Exception as e:
                            msg = str(e).lower()
                            if "already" in msg or "registered" in msg:
                                st.error("An account with this email already exists. Please log in.")
                            elif "rate limit" in msg or "too many" in msg or "429" in msg:
                                st.error("Too many sign-ups right now. Please wait a minute and try again.")
                            elif "password" in msg:
                                st.error("Password must be at least 6 characters.")
                            else:
                                st.error("Could not create the account. Please check your email and try again.")
                            st.caption(f"Details: {e}")

    ui.footer()


# =====================================================================
# PAGE 0: DASHBOARD
# =====================================================================
def home_page(sb, user):
    ui.page_header("📊", "Dashboard", "Welcome back. Here is an overview of your exam preparation.")

    docs = db.list_documents(sb, user["id"])
    quizzes = db.list_quizzes(sb, user["id"])
    taken = [q for q in quizzes if q["score"] is not None]
    plans = db.list_plans(sb, user["id"])
    got = sum(q["score"] for q in taken)
    total = sum(q["total"] for q in taken)
    avg = f"{round(100 * got / total)}%" if total else "–"

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📂 Notes uploaded", len(docs))
    c2.metric("📝 Quizzes taken", len(taken))
    c3.metric("🎯 Average score", avg)
    c4.metric("📅 Study plans", len(plans))

    st.write("")
    left, right = st.columns([1.3, 1])
    with left:
        with st.container(border=True):
            st.markdown("#### 🎯 Your topics")
            scores = {t: round(100 * g / tot) for t, (g, tot) in agents._topic_scores(sb, user["id"]).items()}
            if scores:
                ui.topic_chips(scores)
                st.caption("Red = weak topic (below 60%). The Planner agent puts these first in your plan.")
            else:
                st.info("Take a quiz to discover your weak topics.")
    with right:
        with st.container(border=True):
            st.markdown("#### ⚡ Quick actions")
            st.button("📂 Upload notes", width="stretch", on_click=go_to, args=("📂 My Notes",))
            st.button("🤖 Ask the Study Agent", width="stretch", on_click=go_to, args=("🤖 Study Agent",))
            st.button("📝 Take a quiz", width="stretch", on_click=go_to, args=("📝 Quiz",))
            st.button("📅 Make a study plan", width="stretch", on_click=go_to, args=("📅 Study Plans",))

    st.write("")
    st.markdown("#### 🧭 How StudyMate works")
    ui.how_it_works()


# =====================================================================
# PAGE 1: MY NOTES (upload files -> RAG knowledge base)
# =====================================================================
def notes_page(sb, user):
    ui.page_header("📂", "My Notes", "Your personal library. The agents answer only from what you upload here.")

    with st.container(border=True):
        st.markdown("#### ⬆️ Upload notes")
        st.caption("PDF (typed or scanned) · Word · PowerPoint · Excel · CSV · TXT · photos of handwritten notes. "
                   "Scanned pages and photos are read automatically with OCR.")
        files = st.file_uploader("Upload files", type=rag.SUPPORTED_TYPES, accept_multiple_files=True,
                                 label_visibility="collapsed")
        if files and st.button("✨ Process files", type="primary"):
            for f in files:
                status = st.status(f"Processing {f.name}...")
                try:
                    n = rag.ingest_file(sb, user["id"], f.name, f.getvalue(), progress=status.write)
                    status.update(label=f"✅ {f.name}: {n} chunks saved", state="complete")
                except Exception as e:
                    status.update(label=f"❌ {f.name}: {e}", state="error")

    st.write("")
    st.markdown("#### 📚 Your library")
    docs = db.list_documents(sb, user["id"])
    if not docs:
        st.info("No notes yet. Upload your first file above! 👆")
    for d in docs:
        icon = FILE_ICONS.get(d["name"].lower().rsplit(".", 1)[-1], "📄")
        with st.container(border=True):
            col1, col2 = st.columns([6, 1])
            col1.markdown(f"**{icon} {d['name']}**  \n<span style='color:#A9A6C8'>Uploaded {d['created_at'][:10]}</span>",
                          unsafe_allow_html=True)
            if col2.button("🗑️ Delete", key=f"del_{d['id']}"):
                db.delete_document(sb, user["id"], d["id"])
                st.rerun()


# =====================================================================
# PAGE 2: STUDY AGENT (chat with the tool-using agent)
# =====================================================================
SUGGESTIONS = [
    "📖 Explain the main topics of my notes",
    "📝 Make a 5 question quiz on my notes",
    "🎯 What are my weak topics?",
    "📅 My exam is in 7 days, make my study plan",
]


def show_steps(steps):
    if steps:
        with st.expander(f"🛠️ How the agent worked ({len(steps)} tool calls)"):
            for i, s in enumerate(steps, 1):
                st.markdown(f"**Step {i}: `{s['tool']}`** {s['args'] or ''}")
                st.code(s["result"][:600], language=None)


def set_prompt(text: str):
    st.session_state.pending_prompt = text


def agent_page(sb, user):
    top_l, top_r = st.columns([4, 1])
    with top_l:
        ui.page_header("🤖", "Study Agent",
                       "Ask anything about your notes. The agent decides which tools to use on its own.")
    with top_r:
        st.write("")
        if st.button("🧹 New chat", width="stretch"):
            st.session_state.messages = []
            st.rerun()

    if roman_urdu_on():
        st.markdown('<span class="sm-badge">🗣️ Roman Urdu mode is ON</span>', unsafe_allow_html=True)
        st.write("")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    if not st.session_state.messages:
        st.markdown("##### Try one of these:")
        cols = st.columns(2)
        for i, s in enumerate(SUGGESTIONS):
            cols[i % 2].button(s, key=f"sug_{i}", width="stretch", on_click=set_prompt, args=(s[2:],))

    for m in st.session_state.messages:
        with st.chat_message(m["role"], avatar="🧑‍🎓" if m["role"] == "user" else "📚"):
            st.markdown(m["content"])
            show_steps(m.get("steps"))

    prompt = st.chat_input("Ask StudyMate anything about your notes...")
    if not prompt:
        prompt = st.session_state.pop("pending_prompt", None)
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="🧑‍🎓"):
            st.markdown(prompt)

        with st.chat_message("assistant", avatar="📚"):
            with st.spinner("Thinking and using tools..."):
                history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
                try:
                    reply, steps = agents.run_agent(sb, user["id"], history, roman_urdu=roman_urdu_on())
                except Exception as e:
                    reply, steps = f"Something went wrong: {e}", []
            st.markdown(reply)
            show_steps(steps)
        st.session_state.messages.append({"role": "assistant", "content": reply, "steps": steps})


# =====================================================================
# PAGE 3: QUIZ
# =====================================================================
def quiz_page(sb, user):
    ui.page_header("📝", "Quiz", "Test yourself. Every question comes from your own notes.")

    with st.expander("➕ Create a new quiz", expanded=False):
        with st.form("new_quiz", border=False):
            topic = st.text_input("Topic (leave empty for a quiz on all your notes)",
                                  placeholder="e.g. a topic from your notes")
            n = st.slider("Number of questions", 3, 10, 5)
            if st.form_submit_button("✨ Generate quiz", type="primary"):
                topic = topic.strip()
                search = topic or "main topics, definitions and key concepts"
                label = topic or "All my notes"
                with st.spinner("Quiz Maker agent is reading your notes..."):
                    try:
                        qs = agents.quiz_maker_agent(sb, search, n)
                    except Exception as e:
                        qs = []
                        st.error(f"Could not create the quiz right now. Please try again. ({e})")
                if qs:
                    db.save_quiz(sb, user["id"], label, qs)
                    st.success("Quiz created! 🎉 Choose it below.")
                elif qs == [] and not db.list_documents(sb, user["id"]):
                    st.warning("Upload some notes first on the My Notes page.")
                else:
                    st.warning("No notes found on this topic. Try another topic or leave it empty.")

    # Result of the last submitted quiz
    if "last_result" in st.session_state:
        r = st.session_state.pop("last_result")
        pct = round(100 * r["score"] / r["total"])
        with st.container(border=True):
            emoji = "🏆" if pct >= 80 else "👍" if pct >= 60 else "💪"
            st.markdown(f"### {emoji} You scored {r['score']}/{r['total']} ({pct}%)")
            st.progress(pct / 100)
            if r["explanation"]:
                st.markdown("#### 👩‍🏫 Tutor agent explains your mistakes")
                st.markdown(r["explanation"])
            else:
                st.balloons()

    quizzes = db.list_quizzes(sb, user["id"])
    pending = [q for q in quizzes if q["score"] is None]
    done = [q for q in quizzes if q["score"] is not None]

    st.markdown("#### 🧠 Quizzes to take")
    if not pending:
        st.info("No pending quizzes. Create one above or ask the Study Agent.")
    else:
        labels = {f"{q['topic']} ({q['total']} Qs) · {q['created_at'][:10]}": q for q in pending}
        quiz = labels[st.selectbox("Choose a quiz", list(labels))]
        with st.form(f"take_{quiz['id']}"):
            answers = []
            for i, q in enumerate(quiz["questions"]):
                answers.append(st.radio(f"**Q{i+1}. {q['question']}**", q["options"], index=None,
                                        key=f"{quiz['id']}_{i}"))
            if st.form_submit_button("✅ Submit answers", type="primary"):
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
                            explanation = agents.tutor_agent(sb, wrong, roman_urdu=roman_urdu_on())
                        except Exception as e:
                            explanation = f"(Tutor unavailable: {e})"
                st.session_state.last_result = {"score": score, "total": quiz["total"], "explanation": explanation}
                st.rerun()

    st.write("")
    st.markdown("#### 📊 History")
    if not done:
        st.caption("Your finished quizzes will appear here.")
    for q in done:
        pct = round(100 * q["score"] / q["total"])
        col1, col2 = st.columns([3, 2])
        col1.markdown(f"{'✅' if pct >= 60 else '⚠️'} **{q['topic']}** · {q['taken_at'][:10]}")
        col2.progress(pct / 100, text=f"{q['score']}/{q['total']} ({pct}%)")


# =====================================================================
# PAGE 4: STUDY PLANS
# =====================================================================
def plans_page(sb, user):
    ui.page_header("📅", "Study Plans",
                   "A day-by-day plan built from your notes, with your weak topics first.")

    with st.expander("➕ Create a new study plan", expanded=True):
        with st.form("new_plan", border=False):
            c1, c2, c3 = st.columns([2, 1.3, 1.5])
            subject = c1.text_input("Subject / topic (from your notes)", placeholder="e.g. a subject from your notes")
            exam_date = c2.date_input("Exam date", min_value=date.today() + timedelta(days=1))
            hours = c3.slider("Hours per day", 1, 8, 2)
            submitted = st.form_submit_button("✨ Create plan", type="primary")
            if submitted and not subject.strip():
                st.warning("Please enter the subject or topic first.")
            if submitted and subject.strip():
                with st.spinner("Planner agent is reading your notes and weak topics..."):
                    result = agents.tool_make_study_plan(sb, user["id"], subject, exam_date.isoformat(), hours)
                if result.startswith("Plan saved"):
                    st.success("Plan created! 🎉 See it below.")
                else:
                    st.error(result)
    st.caption('💡 You can also ask the Study Agent: "My exam is next Friday, I can study 3 hours a day. Make a plan."')

    st.markdown("#### 🗂️ My plans")
    plans = db.list_plans(sb, user["id"])
    if not plans:
        st.info("No plans yet.")
    for p in plans:
        days_left = (date.fromisoformat(p["exam_date"]) - date.today()).days
        when = f"{days_left} days left" if days_left > 0 else "exam passed"
        with st.expander(f"📘 {p['subject']} · exam {p['exam_date']} · {when}"):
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
        ui.sidebar_brand(user["email"])
        page = st.radio("Navigate", PAGES, key="nav", label_visibility="collapsed")
        st.divider()
        st.toggle("🗣️ Roman Urdu mode", key="roman_urdu",
                  help="Agent and Tutor will explain in simple Roman Urdu")
        st.write("")
        if st.button("🚪 Logout", width="stretch"):
            db.sign_out()
            st.rerun()

    if page == "📊 Dashboard":
        home_page(sb, user)
    elif page == "📂 My Notes":
        notes_page(sb, user)
    elif page == "🤖 Study Agent":
        agent_page(sb, user)
    elif page == "📝 Quiz":
        quiz_page(sb, user)
    else:
        plans_page(sb, user)
    ui.footer()
