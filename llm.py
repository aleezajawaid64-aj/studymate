"""
llm.py - Everything that talks to Groq (the AI models).

Model names live here in one place. Groq retires old models from time to time,
so you can also override them in .streamlit/secrets.toml without touching code:
    GROQ_MODEL  = "openai/gpt-oss-120b"
    VISION_MODEL = "qwen/qwen3.8-27b"
"""
import base64
import re
import time

import streamlit as st
from groq import Groq, RateLimitError

MODEL = st.secrets.get("GROQ_MODEL", "openai/gpt-oss-120b")        # main brain: tools + JSON
VISION_MODEL = st.secrets.get("VISION_MODEL", "qwen/qwen3.8-27b")  # reads images (OCR)


@st.cache_resource
def get_groq() -> Groq:
    return Groq(api_key=st.secrets["GROQ_API_KEY"])


def _clean(text: str) -> str:
    """Some models write their private thinking inside <think>...</think>. Remove it."""
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL).strip()


def chat(messages, retries: int = 3, **kwargs):
    """Calls Groq. If the free limit says 'too many requests', wait and try again."""
    model = kwargs.pop("model", MODEL)
    for attempt in range(retries):
        try:
            return get_groq().chat.completions.create(model=model, messages=messages, **kwargs)
        except RateLimitError:
            if attempt == retries - 1:
                raise
            time.sleep(5 * (attempt + 1))


def ask_llm(system: str, user: str, json_mode: bool = False, temperature: float = 0.3) -> str:
    """One simple question -> answer call (used by the helper agents)."""
    extra = {"response_format": {"type": "json_object"}} if json_mode else {}
    res = chat(
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        temperature=temperature,
        **extra,
    )
    return _clean(res.choices[0].message.content)


def read_image_text(jpeg_bytes: bytes) -> str:
    """OCR: send a picture to the vision model and get back the text written in it."""
    b64 = base64.b64encode(jpeg_bytes).decode("utf-8")
    res = chat(
        [{
            "role": "user",
            "content": [
                {"type": "text", "text": (
                    "Extract ALL the text in this image exactly as written, including handwriting, "
                    "headings, bullet points and table contents. Return only the plain text, nothing else. "
                    "If there is no text, return an empty response."
                )},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            ],
        }],
        model=VISION_MODEL,
        temperature=0,
        max_tokens=900,             # free tier allows only ~1000 output tokens per minute for this model
        reasoning_effort="none",    # don't spend tokens "thinking", just read the text
        retries=1,
    )
    return _clean(res.choices[0].message.content)
