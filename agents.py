"""
agents.py - The Agentic AI part.

Multi-agent design:
  StudyMate Orchestrator (main agent, uses tools / function calling)
     |-- search_notes        -> RAG search in the student's notes
     |-- list_my_notes       -> which PDFs the student uploaded
     |-- generate_quiz       -> calls the QUIZ MAKER agent
     |-- get_quiz_history    -> past quiz scores
     |-- find_weak_topics    -> topics with low scores
     |-- make_study_plan     -> calls the PLANNER agent
     |-- get_study_plans     -> saved plans
  TUTOR agent: explains wrong quiz answers (used from the Quiz page)
"""
import json
from datetime import date

import db
import llm
import rag
from llm import ask_llm

MAX_STEPS = 6          # max tool rounds per user message (stops endless loops)
WEAK_THRESHOLD = 60    # below 60% = weak topic


# =====================================================================
# SUB-AGENT 1: Quiz Maker
# =====================================================================
QUIZ_MAKER_PROMPT = """You are the Quiz Maker agent.
Create multiple-choice questions ONLY from the NOTES given to you. Do not use outside knowledge.
Return JSON exactly like:
{"questions": [{"question": "...", "options": ["A", "B", "C", "D"], "answer_index": 0,
                "source": "file name, page X"}]}
Rules: exactly 4 options per question, one correct answer, answer_index is 0-3."""


def quiz_maker_agent(sb, topic: str, num_questions: int = 5) -> list[dict]:
    chunks = rag.search_notes(sb, topic, k=6)
    if not chunks:
        return []
    raw = ask_llm(
        QUIZ_MAKER_PROMPT,
        f"Topic: {topic}\nNumber of questions: {num_questions}\n\nNOTES:\n{rag.format_chunks(chunks)}",
        json_mode=True,
    )
    questions = json.loads(raw).get("questions", [])
    # keep only well-formed questions
    return [
        q for q in questions
        if isinstance(q.get("options"), list) and len(q["options"]) == 4
        and isinstance(q.get("answer_index"), int) and 0 <= q["answer_index"] <= 3
        and q.get("question")
    ][:num_questions]


# =====================================================================
# SUB-AGENT 2: Tutor
# =====================================================================
TUTOR_PROMPT = """You are the Tutor agent. A student got some quiz questions wrong.
For each one, explain simply why the correct answer is right, using ONLY the NOTES.
Mention the source (file, page). Keep each explanation to 2-4 sentences."""


ROMAN_URDU_RULE = (
    "\nIMPORTANT: Write your whole answer in simple Roman Urdu (Urdu written in English letters, "
    "e.g. 'Ye topic asaan hai'), like a friendly teacher explaining to a student. "
    "Keep technical terms (e.g. Karnaugh map, normalization) in English."
)


def tutor_agent(sb, wrong_items: list[dict], roman_urdu: bool = False) -> str:
    blocks = []
    for item in wrong_items:
        chunks = rag.search_notes(sb, item["question"], k=3)
        blocks.append(
            f"QUESTION: {item['question']}\nSTUDENT ANSWER: {item['chosen']}\n"
            f"CORRECT ANSWER: {item['correct']}\nNOTES:\n{rag.format_chunks(chunks) or 'none found'}"
        )
    prompt = TUTOR_PROMPT + (ROMAN_URDU_RULE if roman_urdu else "")
    return ask_llm(prompt, "\n\n---\n\n".join(blocks))


# =====================================================================
# SUB-AGENT 3: Planner
# =====================================================================
PLANNER_PROMPT = """You are the Planner agent. Make a day-by-day study plan in Markdown.
Use ONLY the topics that appear in the NOTES and weak topics given to you.
Put weak topics first and revisit them. Keep the last day for revision and a practice quiz.
Respect the hours per day. Mention which file/page to study for each day."""


def planner_agent(sb, subject: str, exam_date: str, days_left: int, hours: float, weak: list) -> str:
    chunks = rag.search_notes(sb, subject, k=8)
    if not chunks:
        return ""
    return ask_llm(
        PLANNER_PROMPT,
        f"Subject: {subject}\nExam date: {exam_date}\nDays left: {days_left}\n"
        f"Hours per day: {hours}\nWeak topics: {weak or 'none yet'}\n\nNOTES:\n{rag.format_chunks(chunks)}",
    )


# =====================================================================
# TOOLS (functions the main agent can call)
# Every tool gets (sb, user_id, ...) and returns a string for the LLM.
# =====================================================================

def tool_search_notes(sb, user_id, query: str) -> str:
    chunks = rag.search_notes(sb, query, k=5)
    return rag.format_chunks(chunks) if chunks else "NO_RESULTS: nothing about this in the student's notes."


def tool_list_my_notes(sb, user_id) -> str:
    docs = db.list_documents(sb, user_id)
    return "\n".join(f"- {d['name']}" for d in docs) if docs else "The student has not uploaded any notes yet."


def tool_generate_quiz(sb, user_id, topic: str, num_questions: int = 5) -> str:
    num_questions = max(3, min(int(num_questions), 10))
    questions = quiz_maker_agent(sb, topic, num_questions)
    if not questions:
        return f"Could not make a quiz: no notes found about '{topic}'."
    db.save_quiz(sb, user_id, topic, questions)
    return f"Quiz saved: {len(questions)} questions on '{topic}'. The student can take it on the Quiz page."


def _topic_scores(sb, user_id) -> dict:
    scores = {}
    for q in db.list_quizzes(sb, user_id):
        if q["score"] is None:
            continue
        t = q["topic"].strip().lower()
        got, total = scores.get(t, (0, 0))
        scores[t] = (got + q["score"], total + q["total"])
    return scores


def tool_get_quiz_history(sb, user_id) -> str:
    taken = [q for q in db.list_quizzes(sb, user_id) if q["score"] is not None]
    if not taken:
        return "No quizzes taken yet."
    return "\n".join(f"- {q['topic']}: {q['score']}/{q['total']} on {q['taken_at'][:10]}" for q in taken)


def tool_find_weak_topics(sb, user_id) -> str:
    scores = _topic_scores(sb, user_id)
    if not scores:
        return "No quiz results yet, so weak topics cannot be found."
    lines = []
    for topic, (got, total) in sorted(scores.items(), key=lambda x: x[1][0] / x[1][1]):
        pct = round(100 * got / total)
        tag = "WEAK" if pct < WEAK_THRESHOLD else "ok"
        lines.append(f"- {topic}: {pct}% ({tag})")
    return "\n".join(lines)


def tool_make_study_plan(sb, user_id, subject: str, exam_date: str, hours_per_day: float = 2) -> str:
    try:
        exam = date.fromisoformat(exam_date)
    except ValueError:
        return "Invalid exam_date. Use YYYY-MM-DD."
    days_left = (exam - date.today()).days
    if days_left < 1:
        return "The exam date must be in the future."
    weak = [t for t, (g, tot) in _topic_scores(sb, user_id).items() if 100 * g / tot < WEAK_THRESHOLD]
    plan = planner_agent(sb, subject, exam_date, days_left, hours_per_day, weak)
    if not plan:
        return f"Could not make a plan: no notes found about '{subject}'."
    db.save_plan(sb, user_id, subject, exam_date, plan)
    return f"Plan saved ({days_left} days). Here it is:\n\n{plan}"


def tool_get_study_plans(sb, user_id) -> str:
    plans = db.list_plans(sb, user_id)
    if not plans:
        return "No study plans saved yet."
    return "\n".join(f"- {p['subject']} (exam {p['exam_date']})" for p in plans)


TOOL_FUNCTIONS = {
    "search_notes": tool_search_notes,
    "list_my_notes": tool_list_my_notes,
    "generate_quiz": tool_generate_quiz,
    "get_quiz_history": tool_get_quiz_history,
    "find_weak_topics": tool_find_weak_topics,
    "make_study_plan": tool_make_study_plan,
    "get_study_plans": tool_get_study_plans,
}


def _tool(name, description, properties=None, required=None):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties or {}, "required": required or []},
        },
    }


TOOLS = [
    _tool("search_notes", "Search the student's uploaded notes. Use before answering ANY study question.",
          {"query": {"type": "string", "description": "What to search for"}}, ["query"]),
    _tool("list_my_notes", "List the names of the PDFs the student has uploaded."),
    _tool("generate_quiz", "Create and save an MCQ quiz on a topic from the student's notes.",
          {"topic": {"type": "string"},
           "num_questions": {"type": "integer", "description": "3 to 10, default 5"}}, ["topic"]),
    _tool("get_quiz_history", "Get the student's past quiz scores."),
    _tool("find_weak_topics", "Find topics where the student scored below 60%."),
    _tool("make_study_plan", "Create and save a day-by-day study plan until the exam date.",
          {"subject": {"type": "string"},
           "exam_date": {"type": "string", "description": "YYYY-MM-DD"},
           "hours_per_day": {"type": "number", "description": "default 2"}}, ["subject", "exam_date"]),
    _tool("get_study_plans", "List the student's saved study plans."),
]


# =====================================================================
# MAIN AGENT: Orchestrator loop
# =====================================================================
ORCHESTRATOR_PROMPT = """You are StudyMate, an AI study agent for a university student. Today is {today}.
Rules:
1. For ANY question about study content, FIRST call search_notes. Answer ONLY from what it returns
   and cite sources like (Lecture3.pdf, page 4). If it returns NO_RESULTS, say you could not find it
   in their notes. Never answer study content from your own knowledge.
2. To practice, call generate_quiz, then tell the student to open the Quiz page.
3. For a study plan, call make_study_plan. Convert dates like "next Monday" to YYYY-MM-DD using today's date.
   If the subject or exam date is missing, ask the student first.
4. For progress, use get_quiz_history and find_weak_topics.
5. You can call several tools one after another to finish a task.
Keep replies short and clear. Reply in the student's language (English or Roman Urdu)."""


def run_agent(sb, user_id: str, chat_history: list[dict], roman_urdu: bool = False):
    """chat_history = [{"role": "user"/"assistant", "content": "..."}].
    Returns (final_reply, steps) where steps shows which tools were used."""
    system = ORCHESTRATOR_PROMPT.format(today=date.today().isoformat())
    if roman_urdu:
        system += ROMAN_URDU_RULE
    messages = [{"role": "system", "content": system}]
    messages += chat_history[-10:]          # last 10 messages as short-term memory
    steps = []

    for _ in range(MAX_STEPS):
        response = llm.chat(messages, tools=TOOLS, tool_choice="auto", temperature=0.2)
        msg = response.choices[0].message

        # No tool requested -> the agent is done
        if not msg.tool_calls:
            return llm._clean(msg.content), steps

        # Remember that the agent asked for these tools
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ],
        })

        # Run each tool and give the result back to the agent
        for tc in msg.tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            func = TOOL_FUNCTIONS.get(name)
            try:
                result = func(sb, user_id, **args) if func else f"Unknown tool: {name}"
            except Exception as e:
                result = f"Tool error: {e}"
            steps.append({"tool": name, "args": args, "result": result})
            messages.append({"role": "tool", "tool_call_id": tc.id, "name": name, "content": result})

    return "Sorry, I could not finish this task. Please try a simpler request.", steps
