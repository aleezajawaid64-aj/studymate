"""
ui.py - The look and feel of StudyMate (colors, fonts, cards).

Streamlit gives a plain default design. Here we add our own CSS (styling rules)
and small HTML pieces so the app looks like a real product.
"""
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

/* ---------- Background with soft colour glows ---------- */
.stApp {
  background:
    radial-gradient(1100px 550px at 5% -10%, rgba(139,108,255,.22), transparent 60%),
    radial-gradient(900px 500px at 105% 5%, rgba(255,92,168,.14), transparent 60%),
    radial-gradient(700px 400px at 50% 110%, rgba(56,214,190,.08), transparent 60%),
    #0E0F1A;
}

/* ---------- Hide Streamlit's own menu/footer so it feels like our website ---------- */
#MainMenu, footer, [data-testid="stDecoration"], [data-testid="stToolbar"] { display: none !important; }
header[data-testid="stHeader"] { background: transparent; }

/* ---------- Fonts ---------- */
h1, h2, h3, h4, .sm-font { font-family: 'Plus Jakarta Sans', sans-serif !important; letter-spacing: -0.02em; }

/* ---------- Sidebar ---------- */
[data-testid="stSidebar"] {
  background: rgba(18,19,34,.92);
  border-right: 1px solid rgba(255,255,255,.06);
}

/* ---------- Buttons ---------- */
button[kind="primary"], button[data-testid="stBaseButton-primary"],
button[kind="primaryFormSubmit"], button[data-testid="stBaseButton-primaryFormSubmit"] {
  background: linear-gradient(135deg, #8B6CFF 0%, #FF5CA8 100%) !important;
  border: none !important; color: #fff !important; font-weight: 700 !important;
  border-radius: 12px !important; box-shadow: 0 8px 24px rgba(139,108,255,.35);
  transition: transform .15s ease, box-shadow .15s ease;
}
button[kind="primary"]:hover, button[data-testid="stBaseButton-primary"]:hover,
button[kind="primaryFormSubmit"]:hover, button[data-testid="stBaseButton-primaryFormSubmit"]:hover {
  transform: translateY(-2px); box-shadow: 0 12px 30px rgba(255,92,168,.35);
}
button[kind="secondary"], button[data-testid="stBaseButton-secondary"] {
  border-radius: 12px !important; border: 1px solid rgba(255,255,255,.12) !important;
  background: rgba(255,255,255,.03) !important;
}
button[kind="secondary"]:hover, button[data-testid="stBaseButton-secondary"]:hover {
  border-color: #8B6CFF !important; color: #CFC2FF !important;
}

/* ---------- Cards: forms, expanders, chat, metrics, bordered containers ---------- */
[data-testid="stForm"], [data-testid="stExpander"] details {
  border-radius: 18px !important;
  border: 1px solid rgba(255,255,255,.08) !important;
  background: rgba(255,255,255,.025);
}
[data-testid="stChatMessage"] {
  background: rgba(255,255,255,.035); border: 1px solid rgba(255,255,255,.06);
  border-radius: 16px; padding: 14px 18px;
}
[data-testid="stMetric"] {
  background: linear-gradient(160deg, rgba(139,108,255,.14), rgba(255,255,255,.02));
  border: 1px solid rgba(139,108,255,.25); border-radius: 18px; padding: 16px 18px;
}
[data-testid="stMetricValue"] { font-family: 'Plus Jakarta Sans', sans-serif; font-weight: 800; }
[data-testid="stFileUploaderDropzone"] {
  border-radius: 16px; border: 2px dashed rgba(139,108,255,.45); background: rgba(139,108,255,.05);
}
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div { border-radius: 12px !important; }

/* ---------- Our own HTML pieces ---------- */
.sm-badge {
  display: inline-block; padding: 6px 14px; border-radius: 999px; font-size: .85rem; font-weight: 600;
  background: rgba(139,108,255,.15); border: 1px solid rgba(139,108,255,.4); color: #CFC2FF;
}
.sm-hero-title {
  font-family: 'Plus Jakarta Sans', sans-serif; font-size: 3.1rem; font-weight: 800; line-height: 1.08;
  margin: 18px 0 12px 0; letter-spacing: -0.03em;
}
.sm-gradient {
  background: linear-gradient(135deg, #B69CFF 0%, #FF7AB8 55%, #FFB86B 100%);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.sm-sub { color: #B9B6D6; font-size: 1.08rem; line-height: 1.6; max-width: 560px; }
.sm-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 26px; }
.sm-card {
  background: rgba(255,255,255,.035); border: 1px solid rgba(255,255,255,.08);
  border-radius: 16px; padding: 14px 16px; transition: border-color .2s, transform .2s;
}
.sm-card:hover { border-color: rgba(139,108,255,.6); transform: translateY(-2px); }
.sm-card .ico { font-size: 1.5rem; }
.sm-card .t { font-weight: 700; margin-top: 6px; color: #fff; }
.sm-card .d { color: #A9A6C8; font-size: .88rem; margin-top: 2px; }
.sm-page-title { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 2.2rem; font-weight: 800; margin: 0; }
.sm-page-sub { color: #A9A6C8; margin: 4px 0 18px 0; }
.sm-brand { display: flex; align-items: center; gap: 12px; margin-bottom: 6px; }
.sm-logo {
  width: 44px; height: 44px; border-radius: 14px; display: grid; place-items: center; font-size: 1.4rem;
  background: linear-gradient(135deg, #8B6CFF, #FF5CA8); box-shadow: 0 8px 20px rgba(139,108,255,.4);
}
.sm-brand-name { font-family: 'Plus Jakarta Sans', sans-serif; font-weight: 800; font-size: 1.35rem; color: #fff; }
.sm-brand-tag { color: #A9A6C8; font-size: .8rem; margin-top: -2px; }
.sm-user {
  margin: 14px 0 6px 0; padding: 10px 12px; border-radius: 12px; font-size: .85rem;
  background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.07); color: #CFCBEA;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.sm-chip {
  display: inline-block; margin: 4px 6px 4px 0; padding: 6px 12px; border-radius: 999px;
  font-size: .85rem; font-weight: 600;
}
.sm-chip.weak { background: rgba(255,92,120,.15); border: 1px solid rgba(255,92,120,.45); color: #FFB3C1; }
.sm-chip.ok   { background: rgba(56,214,190,.12); border: 1px solid rgba(56,214,190,.4); color: #A8F0E2; }
.sm-step { text-align: center; padding: 18px 12px; }
.sm-step .n {
  width: 34px; height: 34px; margin: 0 auto 8px auto; border-radius: 50%; display: grid; place-items: center;
  font-weight: 800; color: #fff; background: linear-gradient(135deg, #8B6CFF, #FF5CA8);
}
.sm-footer { color: #6F6C8F; font-size: .8rem; text-align: center; margin-top: 40px; }
</style>
"""


def apply_style():
    st.markdown(CSS, unsafe_allow_html=True)


def page_header(icon: str, title: str, subtitle: str = ""):
    st.markdown(
        f'<p class="sm-page-title">{icon} <span class="sm-gradient">{title}</span></p>'
        f'<p class="sm-page-sub">{subtitle}</p>',
        unsafe_allow_html=True,
    )


def hero():
    st.markdown(
        """
        <span class="sm-badge">AI-powered exam preparation for university students</span>
        <div class="sm-hero-title">Your notes.<br><span class="sm-gradient">Your AI tutor.</span></div>
        <p class="sm-sub">Upload your lecture slides, typed notes or even <b>photos of handwritten notes</b>.
        StudyMate's AI agents read them, explain them (in English or Roman Urdu), quiz you,
        find your weak topics and plan your prep until exam day.</p>
        <div class="sm-grid">
          <div class="sm-card"><div class="ico">📸</div><div class="t">Reads scanned notes</div>
            <div class="d">PDF, Word, PPT, Excel and handwritten photos (OCR)</div></div>
          <div class="sm-card"><div class="ico">🤖</div><div class="t">4 AI agents</div>
            <div class="d">Orchestrator, Quiz Maker, Tutor and Planner</div></div>
          <div class="sm-card"><div class="ico">🎯</div><div class="t">Finds weak topics</div>
            <div class="d">Learns from your quiz scores</div></div>
          <div class="sm-card"><div class="ico">🗣️</div><div class="t">Roman Urdu mode</div>
            <div class="d">Explanations the way you understand best</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def sidebar_brand(email: str):
    st.markdown(
        f"""
        <div class="sm-brand">
          <div class="sm-logo">📚</div>
          <div><div class="sm-brand-name">StudyMate</div><div class="sm-brand-tag">AI Study Agent</div></div>
        </div>
        <div class="sm-user">👤 {email}</div>
        """,
        unsafe_allow_html=True,
    )


def how_it_works():
    steps = [
        ("Upload", "Add your notes in any format"),
        ("Ask", "Chat with the Study Agent"),
        ("Practice", "Take quizzes, get tutor help"),
        ("Plan", "Get a day-by-day exam plan"),
    ]
    cols = st.columns(4)
    for i, (col, (title, desc)) in enumerate(zip(cols, steps), start=1):
        col.markdown(
            f'<div class="sm-card sm-step"><div class="n">{i}</div>'
            f'<div class="t">{title}</div><div class="d">{desc}</div></div>',
            unsafe_allow_html=True,
        )


def topic_chips(scores: dict):
    """scores = {topic: percent}"""
    html = "".join(
        f'<span class="sm-chip {"weak" if pct < 60 else "ok"}">{"⚠️" if pct < 60 else "✅"} {topic} · {pct}%</span>'
        for topic, pct in sorted(scores.items(), key=lambda x: x[1])
    )
    st.markdown(html, unsafe_allow_html=True)


def footer():
    st.markdown('<div class="sm-footer">© 2026 StudyMate · AI-powered exam preparation · Agentic AI + RAG</div>',
                unsafe_allow_html=True)
