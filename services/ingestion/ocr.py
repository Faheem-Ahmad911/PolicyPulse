"""
API-based OCR for scanned policy pages (Gemini vision).

Used only by the offline ingestion pipeline, for pages with no text layer.
Results are cached in data/ocr_cache/ so each page is sent to the API once;
the committed cache is the fixed dataset snapshot and lets ingestion run
without an API key.
"""
import base64
import logging
import os
import time
from pathlib import Path

import httpx
from dotenv import dotenv_values

# Read only the OCR settings from .env; loading the whole file would override
# host-side values such as QDRANT_HOST when ingestion runs outside Docker.
_DOTENV = dotenv_values(Path(__file__).resolve().parents[2] / ".env")


def _setting(name: str, default: str = "") -> str:
    return os.getenv(name) or _DOTENV.get(name) or default

logger = logging.getLogger("policypulse.ingestion.ocr")

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "ocr_cache"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MAX_ATTEMPTS = 4

PROMPT = (
    "Transcribe all text on this insurance policy page exactly as written. "
    "Output plain text only. Do not summarize, paraphrase, correct, or add anything. "
    "Keep headings, clause and section numbers, and list structure, one item per line. "
    "Render tables row by row with cells separated by ' | '. "
    "If the page contains no readable text, output nothing."
)


def _cache_path(doc_id: str, page_number: int) -> Path:
    return CACHE_DIR / f"{doc_id}_p{page_number}.txt"


class OCRBlocked(RuntimeError):
    """The model answered but withheld or truncated the transcription."""


def _call_gemini(png_bytes: bytes) -> str:
    api_key = _setting("GEMINI_API_KEY")
    if not api_key or api_key == "your_gemini_api_key_here":
        raise RuntimeError("GEMINI_API_KEY is required to OCR scanned pages")
    model = _setting("GEMINI_OCR_MODEL", "gemini-3.5-flash-lite")
    body = {
        "contents": [{
            "parts": [
                {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(png_bytes).decode()}},
                {"text": PROMPT},
            ]
        }],
        "generationConfig": {"temperature": 0},
    }
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = httpx.post(
                GEMINI_URL.format(model=model),
                headers={"x-goog-api-key": api_key},  # header, so the key never appears in URLs or logs
                json=body,
                timeout=120,
            )
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < MAX_ATTEMPTS:
                wait = 5 * 2 ** (attempt - 1)
                logger.warning("Gemini OCR returned %s; retry %d/%d in %ss",
                               resp.status_code, attempt, MAX_ATTEMPTS - 1, wait)
                time.sleep(wait)
                continue
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates", [])
            if not candidates:
                reason = (data.get("promptFeedback") or {}).get("blockReason", "no candidates")
                raise OCRBlocked(f"Gemini returned no output ({reason})")
            finish = candidates[0].get("finishReason", "")
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts).strip()
            if finish != "STOP":
                # RECITATION/SAFETY/MAX_TOKENS: output missing or incomplete; never cache it
                raise OCRBlocked(f"Gemini stopped with finishReason={finish}")
            return text
        except httpx.TransportError as exc:
            if attempt == MAX_ATTEMPTS:
                raise
            wait = 5 * 2 ** (attempt - 1)
            logger.warning("Gemini OCR transport error (%s); retry in %ss", type(exc).__name__, wait)
            time.sleep(wait)
    raise RuntimeError("Gemini OCR failed after bounded retries")


def ocr_page(page, doc_id: str, page_number: int, dpi: int = 200) -> str:
    """Return OCR text for a PyMuPDF page, from cache when available."""
    cache_file = _cache_path(doc_id, page_number)
    if cache_file.exists():
        return cache_file.read_text(encoding="utf-8")

    # Raises on refusal (e.g. RECITATION); the page is then skipped and logged,
    # and nothing is cached so a later run can retry it.
    text = _call_gemini(page.get_pixmap(dpi=dpi).tobytes("png"))
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(text, encoding="utf-8")
    logger.info("OCR'd %s page %d via API (%d chars)", doc_id, page_number, len(text))
    return text
