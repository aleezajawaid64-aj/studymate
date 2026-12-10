# 📚 StudyMate: AI Study Agent for University Students

**Live app:** _add your Streamlit link here_  
**Demo video:** _add your video link here_

## Problem

**User:** University students preparing for exams.
**Pain:** Students have piles of lecture slides and notes but struggle to revise them, test themselves, and plan their preparation before an exam.

StudyMate lets each student upload their own notes in almost any format: PDF (typed or scanned), Word, PowerPoint, Excel, CSV, TXT, or photos of handwritten notes. A tool-using AI agent then answers questions **only from those notes** (with page citations), creates quizzes, finds weak topics from quiz scores, and builds a day-by-day study plan until the exam date.

## Features

| Requirement | How StudyMate does it |
|---|---|
| **Agentic AI** | A main *Orchestrator* agent with 7 tools (function calling via Groq). It decides which tools to call and chains them to finish multi-step tasks, e.g. "make my study plan" → find weak topics → search notes → plan → save. |
| **Multi-agent (bonus)** | Orchestrator + **Quiz Maker** agent + **Planner** agent + **Tutor** agent, each with its own role prompt. |
| **RAG** | Files → text (scanned pages and photos are read with OCR: RapidOCR locally, with a Groq vision model as fallback for hard handwriting) → 800-char chunks (150 overlap) → `bge-small-en-v1.5` embeddings (384-d) → Supabase **pgvector**. Answers, quizzes and plans are generated only from retrieved chunks, with source file and page. Low-similarity chunks are dropped; if nothing is found the agent says so. |
| **Roman Urdu mode** | One toggle makes the Study Agent and Tutor explain in simple Roman Urdu, the way many Pakistani students understand best. |
| **SaaS** | Email signup/login (Supabase Auth). Every table has a `user_id` and **Row Level Security**, so each student only sees their own notes, quizzes and plans. Deployed on Streamlit Community Cloud. |

### Agent tools
| Tool | What it does |
|---|---|
| `search_notes` | Vector search over the student's own notes |
| `list_my_notes` | Lists uploaded PDFs |
| `generate_quiz` | Calls the Quiz Maker agent and saves the quiz |
| `get_quiz_history` | Past scores |
| `find_weak_topics` | Topics with < 60% score |
| `make_study_plan` | Calls the Planner agent and saves the plan |
| `get_study_plans` | Lists saved plans |

## Architecture

```mermaid
flowchart TD
    U[Student browser] --> UI[Streamlit UI<br/>Login · Notes · Agent chat · Quiz · Plans]
    UI --> AUTH[Supabase Auth]
    UI -->|upload PDF| ING[RAG ingest<br/>PDF/Word/PPT/Excel/images → OCR if scanned → chunks → fastembed]
    ING --> VDB[(Supabase Postgres + pgvector<br/>RLS: user_id = auth.uid)]
    UI -->|chat message| ORCH[Orchestrator agent<br/>Groq gpt-oss-120b + tool calling]
    ORCH --> T1[search_notes]
    ORCH --> T2[generate_quiz]
    ORCH --> T3[find_weak_topics / history]
    ORCH --> T4[make_study_plan]
    T1 --> VDB
    T2 --> QM[Quiz Maker agent] --> VDB
    T4 --> PL[Planner agent] --> VDB
    T3 --> VDB
    UI -->|wrong answers| TU[Tutor agent] --> VDB
```

## Tech stack
Python · Streamlit · Supabase (Auth, Postgres, pgvector, RLS) · Groq API (`openai/gpt-oss-120b` for the agents, `qwen/qwen3.8-27b` vision model for OCR; both configurable in secrets) · fastembed (`BAAI/bge-small-en-v1.5`) · PyMuPDF · python-docx · python-pptx · pandas/openpyxl

## Project structure
```
app.py          Streamlit UI (pages: Home dashboard, Notes, Study Agent, Quiz, Study Plans)
ui.py           Custom design (CSS theme, hero, cards)
packages.txt    System libraries needed by OCR on Streamlit Cloud
agents.py       Orchestrator agent loop, tools, Quiz Maker / Planner / Tutor agents
rag.py          File reading (all formats + OCR), chunking, embeddings, vector search
llm.py          Groq client, model names, OCR with the vision model
db.py           Supabase auth and data functions
setup.sql       Tables, RLS policies, match_chunks() search function
```

## Setup (local)

1. **Supabase:** create a free project at supabase.com.
   - SQL Editor → paste `setup.sql` → Run.
   - Authentication → Sign In / Providers → Email → turn **off** "Confirm email" (easier for testing).
   - Project Settings → API → copy the **Project URL** and **anon public key**.
2. **Groq:** create a free API key at console.groq.com.
3. **Code:**
   ```bash
   git clone <this-repo>
   cd studymate
   python -m venv venv
   source venv/bin/activate        # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then fill in your keys
   streamlit run app.py
   ```

## Deployment (Streamlit Community Cloud)
1. Push the repo to GitHub (`secrets.toml` is git-ignored).
2. share.streamlit.io → New app → choose repo, branch, `app.py`.
3. Advanced settings → Python **3.11** → paste the three secrets → Deploy.

## Note for reviewers
The free Streamlit Community Cloud plan puts apps to sleep after inactivity. If you see a sleeping screen, click **"Yes, get this app back up!"** and wait about a minute.

## Limitations / future work
- OCR is limited to 60 scanned pages per file; very messy handwriting may not be read perfectly.
- Mobile app version (bonus) is future work; the web app works in a mobile browser.
