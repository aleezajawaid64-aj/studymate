"""
rag.py - The RAG part (Retrieval Augmented Generation).

Upload:  any file -> text (per page/slide/sheet) -> small chunks -> embeddings -> Supabase (pgvector)
Search:  question -> embedding -> closest chunks of THIS user's notes

Supported files:
  PDF (typed or scanned), Word (.docx), PowerPoint (.pptx), Excel (.xlsx), CSV, TXT/MD,
  and images (.png/.jpg/.jpeg) like photos of handwritten notes.
  Scanned pages and images are read with OCR:
    1st try: RapidOCR, a free OCR model that runs on our own server (no limits)
    2nd try: Groq vision model, only if RapidOCR found almost nothing (e.g. messy handwriting)
"""
import io

import fitz  # PyMuPDF
import pandas as pd
import streamlit as st
from docx import Document
from fastembed import TextEmbedding
from PIL import Image
from pptx import Presentation

import llm

EMBED_MODEL = "BAAI/bge-small-en-v1.5"   # 384 numbers per text (matches vector(384) in setup.sql)
CHUNK_SIZE = 800                          # characters per chunk
CHUNK_OVERLAP = 150                       # overlap so a sentence cut in half is not lost
MIN_SIMILARITY = 0.30                     # ignore chunks that are not really related
MIN_PAGE_TEXT = 30                        # a PDF page with less text than this is treated as scanned
MAX_OCR_PAGES = 60                        # safety limit so one huge scan doesn't take forever

SUPPORTED_TYPES = ["pdf", "docx", "pptx", "xlsx", "csv", "txt", "md", "png", "jpg", "jpeg"]


# =====================================================================
# Embeddings
# =====================================================================

@st.cache_resource(show_spinner="Loading embedding model (first time only)...")
def get_embedder() -> TextEmbedding:
    # Loaded once and shared; it holds no user data, only the model.
    return TextEmbedding(EMBED_MODEL)


def embed_texts(texts: list[str]) -> list[list[float]]:
    return [vec.tolist() for vec in get_embedder().embed(texts)]


def embed_query(text: str) -> list[float]:
    return next(iter(get_embedder().query_embed(text))).tolist()


# =====================================================================
# Reading files -> [(page_number, text), ...]
# "page" means page for PDF, slide for PPT, sheet for Excel, part for Word/TXT.
# =====================================================================

def _clean(text: str) -> str:
    return " ".join((text or "").split())


def _to_jpeg(image: Image.Image, max_side: int = 1600) -> bytes:
    """Shrink big photos and convert to JPEG so the vision model accepts them."""
    image = image.convert("RGB")
    image.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


@st.cache_resource(show_spinner="Loading OCR model (first time only)...")
def get_ocr():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR()


def ocr_image(image: Image.Image) -> str:
    """Reads the text inside a picture."""
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="PNG")
    result, _ = get_ocr()(buf.getvalue())          # result = [[box, text, confidence], ...]
    text = _clean(" ".join(line[1] for line in (result or [])))

    if len(text) < MIN_PAGE_TEXT:
        # Local OCR found almost nothing -> ask the vision AI (has a small free limit, so it may fail)
        try:
            text = _clean(llm.read_image_text(_to_jpeg(image))) or text
        except Exception:
            pass
    return text


def _split_long_text(text: str, part_size: int = 3000) -> list[tuple[int, str]]:
    """For files without pages (Word, TXT): number the text in parts of ~3000 characters."""
    text = _clean(text)
    return [(i + 1, text[s : s + part_size]) for i, s in enumerate(range(0, len(text), part_size))]


def read_pdf(data: bytes, progress=None) -> list[tuple[int, str]]:
    pages, ocr_done = [], 0
    with fitz.open(stream=data, filetype="pdf") as pdf:
        for i, page in enumerate(pdf, start=1):
            text = _clean(page.get_text())
            if len(text) < MIN_PAGE_TEXT and ocr_done < MAX_OCR_PAGES:
                # Scanned page: take a picture of it and let the vision model read it
                if progress:
                    progress(f"Reading scanned page {i} of {len(pdf)} with OCR...")
                pix = page.get_pixmap(dpi=200)
                text = ocr_image(Image.open(io.BytesIO(pix.tobytes("png"))))
                ocr_done += 1
            if text:
                pages.append((i, text))
    return pages


def read_docx(data: bytes) -> list[tuple[int, str]]:
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return _split_long_text("\n".join(parts))


def read_pptx(data: bytes) -> list[tuple[int, str]]:
    prs = Presentation(io.BytesIO(data))
    slides = []
    for i, slide in enumerate(prs.slides, start=1):
        texts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                texts.append(shape.text_frame.text)
            if getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    texts.append(" | ".join(cell.text for cell in row.cells))
        if slide.has_notes_slide:
            texts.append(slide.notes_slide.notes_text_frame.text)
        text = _clean(" ".join(texts))
        if text:
            slides.append((i, text))
    return slides


def read_excel(data: bytes) -> list[tuple[int, str]]:
    sheets = pd.read_excel(io.BytesIO(data), sheet_name=None)  # every sheet
    out = []
    for i, (name, df) in enumerate(sheets.items(), start=1):
        if not df.empty:
            out.append((i, _clean(f"Sheet {name}: " + df.to_csv(index=False))))
    return out


def read_csv(data: bytes) -> list[tuple[int, str]]:
    df = pd.read_csv(io.BytesIO(data))
    return _split_long_text(df.to_csv(index=False))


def read_txt(data: bytes) -> list[tuple[int, str]]:
    return _split_long_text(data.decode("utf-8", errors="ignore"))


def read_image(data: bytes, progress=None) -> list[tuple[int, str]]:
    if progress:
        progress("Reading the image with OCR...")
    text = ocr_image(Image.open(io.BytesIO(data)))
    return [(1, text)] if text else []


def extract_text(file_name: str, data: bytes, progress=None) -> list[tuple[int, str]]:
    """Picks the right reader based on the file extension."""
    ext = file_name.lower().rsplit(".", 1)[-1]
    if ext == "pdf":
        return read_pdf(data, progress)
    if ext == "docx":
        return read_docx(data)
    if ext == "pptx":
        return read_pptx(data)
    if ext == "xlsx":
        return read_excel(data)
    if ext == "csv":
        return read_csv(data)
    if ext in ("txt", "md"):
        return read_txt(data)
    if ext in ("png", "jpg", "jpeg"):
        return read_image(data, progress)
    raise ValueError(f"File type .{ext} is not supported.")


# =====================================================================
# Chunking
# =====================================================================

def split_into_chunks(text: str) -> list[str]:
    chunks, start = [], 0
    while start < len(text):
        end = start + CHUNK_SIZE
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = end - CHUNK_OVERLAP
    return chunks


# =====================================================================
# Ingest (upload)
# =====================================================================

def ingest_file(sb, user_id: str, file_name: str, data: bytes, progress=None) -> int:
    pages = extract_text(file_name, data, progress)
    if not pages:
        raise ValueError("No readable text found in this file.")

    if progress:
        progress("Creating embeddings and saving...")
    doc = sb.table("documents").insert({"user_id": user_id, "name": file_name}).execute().data[0]

    pieces = [(page_no, chunk) for page_no, text in pages for chunk in split_into_chunks(text)]
    vectors = embed_texts([chunk for _, chunk in pieces])

    rows = [
        {
            "user_id": user_id,
            "document_id": doc["id"],
            "page": page_no,
            "content": chunk,
            "embedding": vec,
        }
        for (page_no, chunk), vec in zip(pieces, vectors)
    ]
    for i in range(0, len(rows), 50):          # insert in batches of 50
        sb.table("chunks").insert(rows[i : i + 50]).execute()
    return len(rows)


# =====================================================================
# Retrieve (search)
# =====================================================================

def search_notes(sb, query: str, k: int = 5) -> list[dict]:
    """Returns the k most similar chunks from the logged-in user's notes."""
    res = sb.rpc("match_chunks", {"query_embedding": embed_query(query), "match_count": k}).execute()
    return [c for c in (res.data or []) if c["similarity"] >= MIN_SIMILARITY]


def format_chunks(chunks: list[dict]) -> str:
    """Turns chunks into text for the LLM, with the source on each one."""
    return "\n\n".join(
        f"[Source: {c['document_name']}, page/slide {c['page']}]\n{c['content']}" for c in chunks
    )
