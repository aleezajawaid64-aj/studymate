"""
db.py - Everything related to Supabase: login/signup and saving/reading data.

Security has two layers:
1. Every query filters by the logged-in user's id.
2. Supabase Row Level Security (see setup.sql) blocks other users' rows anyway.
"""
from datetime import datetime, timezone

import streamlit as st
from supabase import Client, create_client


# ---------- Connection ----------

def get_client() -> Client:
    """One Supabase client per browser session (kept in st.session_state),
    so two users on the same server never share a login."""
    if "sb" not in st.session_state:
        st.session_state.sb = create_client(
            st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_ANON_KEY"]
        )
    return st.session_state.sb


# ---------- Auth ----------

def sign_up(email: str, password: str):
    return get_client().auth.sign_up({"email": email, "password": password})


def sign_in(email: str, password: str):
    sb = get_client()
    res = sb.auth.sign_in_with_password({"email": email, "password": password})
    # Send the user's token with every database request so RLS knows who they are
    sb.postgrest.auth(res.session.access_token)
    st.session_state.user = {"id": res.user.id, "email": res.user.email}
    return res


def sign_out():
    try:
        get_client().auth.sign_out()
    except Exception:
        pass
    for key in list(st.session_state.keys()):
        del st.session_state[key]


def current_user():
    return st.session_state.get("user")


# ---------- Documents (notes) ----------

def list_documents(sb: Client, user_id: str):
    return (
        sb.table("documents")
        .select("id, name, created_at")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
        .data
    )


def delete_document(sb: Client, user_id: str, doc_id: str):
    # chunks are deleted automatically (on delete cascade)
    sb.table("documents").delete().eq("id", doc_id).eq("user_id", user_id).execute()


# ---------- Quizzes ----------

def save_quiz(sb: Client, user_id: str, topic: str, questions: list):
    row = {
        "user_id": user_id,
        "topic": topic,
        "questions": questions,
        "total": len(questions),
    }
    return sb.table("quizzes").insert(row).execute().data[0]


def list_quizzes(sb: Client, user_id: str):
    return (
        sb.table("quizzes")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
        .data
    )


def submit_quiz_score(sb: Client, user_id: str, quiz_id: str, score: int):
    sb.table("quizzes").update(
        {"score": score, "taken_at": datetime.now(timezone.utc).isoformat()}
    ).eq("id", quiz_id).eq("user_id", user_id).execute()


# ---------- Study plans ----------

def save_plan(sb: Client, user_id: str, subject: str, exam_date: str, plan: str):
    row = {"user_id": user_id, "subject": subject, "exam_date": exam_date, "plan": plan}
    return sb.table("study_plans").insert(row).execute().data[0]


def list_plans(sb: Client, user_id: str):
    return (
        sb.table("study_plans")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
        .data
    )
