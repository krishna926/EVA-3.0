import os, base64, io, wave, time, email.utils, random
import requests
from threading import local
from requests.adapters import HTTPAdapter

TEXT_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
MAX_RETRIES = 2
RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}

# Keep HTTP connections warm per worker thread. Reusing TLS connections avoids
# paying the connection setup cost on every Gemini request.
_http_local = local()


def _http_session():
    session = getattr(_http_local, "session", None)
    if session is None:
        session = requests.Session()
        adapter = HTTPAdapter(pool_connections=4, pool_maxsize=8, max_retries=0)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        _http_local.session = session
    return session


def _error_message(status, detail=""):
    """Translate provider errors into calm, actionable messages for EVA users."""
    detail_lower = (detail or "").lower()
    if status == 400:
        return "I couldn't process that request. Please try a shorter message or a supported file, and try again."
    if status in (401, 403):
        return "EVA's AI connection needs attention. Please try again later; the administrator may need to check the Gemini API configuration."
    if status == 404:
        return "The selected Gemini service is temporarily unavailable. Please try again later."
    if status == 413:
        return "That request is too large for Gemini. Please use a smaller file or shorter input."
    if status == 429:
        if any(term in detail_lower for term in ("per day", "daily limit", "billing", "spend limit", "check your plan")):
            return "EVA has reached the Gemini usage allowance for now. Your work is safe; please try again later."
        return "Gemini is receiving too many requests right now. Please wait a moment and try again."
    if status in (408, 500, 502, 503, 504):
        return "Gemini is temporarily busy. Please try again in a moment; your work is safe."
    return "EVA couldn't complete that AI request just now. Please try again."


def is_ai_error(message):
    """Identify friendly provider-failure messages so routes render them as errors."""
    prefixes = (
        "EVA's AI service is not configured",
        "I couldn't process that request",
        "EVA's AI connection needs attention",
        "The selected Gemini service",
        "That request is too large for Gemini",
        "EVA has reached the Gemini usage allowance",
        "Gemini is receiving too many requests",
        "Gemini is temporarily busy",
        "EVA couldn't complete that AI request",
        "EVA couldn't reach Gemini",
        "Gemini returned an unexpected response",
        "Gemini returned an empty response",
    )
    return isinstance(message, str) and message.startswith(prefixes)


def _retry_delay(response, attempt):
    """Honor a short Retry-After hint, otherwise use capped exponential backoff."""
    retry_after = response.headers.get("Retry-After") if response is not None else None
    if retry_after:
        try:
            return min(4.0, max(0.0, float(retry_after)))
        except (TypeError, ValueError):
            try:
                parsed = email.utils.parsedate_to_datetime(retry_after)
                return min(4.0, max(0.0, parsed.timestamp() - time.time()))
            except (TypeError, ValueError, OverflowError):
                pass
    return min(4.0, 0.8 * (2 ** attempt))


def _post(model, payload, timeout=90, max_retries=MAX_RETRIES):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return None, "EVA's AI service is not configured yet. Please contact the administrator."

    for attempt in range(max_retries + 1):
        response = None
        try:
            response = _http_session().post(
                f"{API_ROOT}/{model}:generateContent",
                params={"key": key},
                json=payload,
                timeout=timeout,
            )
            if response.ok:
                try:
                    return response.json(), None
                except ValueError:
                    print("Gemini returned a non-JSON success response.")
                    return None, "Gemini returned an unexpected response. Please try again."

            try:
                error_body = response.json().get("error", {})
                detail = str(error_body.get("message", ""))
            except (ValueError, AttributeError, TypeError):
                detail = ""

            status = response.status_code
            detail_lower = detail.lower()
            hard_quota = status == 429 and any(
                term in detail_lower
                for term in ("per day", "daily limit", "billing", "spend limit", "check your plan")
            )
            should_retry = status in RETRYABLE_STATUS and not hard_quota and attempt < max_retries
            # Keep diagnostics useful without exposing prompts, API keys, or raw provider payloads.
            print(f"Gemini request failed: HTTP {status}; retry={should_retry}; attempt={attempt + 1}")
            if should_retry:
                time.sleep(_retry_delay(response, attempt) + random.uniform(0.0, 0.25))
                continue
            return None, _error_message(status, detail)

        except requests.RequestException as exc:
            should_retry = attempt < MAX_RETRIES
            print(f"Gemini connection issue: {type(exc).__name__}; retry={should_retry}; attempt={attempt + 1}")
            if should_retry:
                time.sleep(min(4.0, 0.8 * (2 ** attempt)) + random.uniform(0.0, 0.25))
                continue
            return None, "EVA couldn't reach Gemini just now. Please check your connection and try again."

    return None, "Gemini is temporarily busy. Please try again in a moment."


def _text(data):
    try:
        text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"] if p.get("text"))
        return text or "Gemini returned an empty response. Please try again."
    except (KeyError, IndexError, TypeError):
        return "Gemini returned an empty response. Please try again."


def chat(prompt, history):
    # Keep conversational requests lean: long chat histories increase latency and
    # token usage without helping most short accessibility tasks.
    system = (
        "You are EVA, an accurate, concise accessibility assistant for the EVA website. "
        "Features: Dashboard, AI Assistant, EVA Vision, Video Intelligence, EVA Hearing, "
        "Live Captions, Voice Document Writer, Settings and Profile. "
        "When asked to use a feature, give the shortest practical next step and its exact name. "
        "For a letter, email or document, ask for missing details conversationally, one question at a time. "
        "Never invent names, dates, addresses or facts. Never claim an action happened unless confirmed. "
        "Prepare drafts for review; never send or submit without explicit approval. "
        "Answer the user's actual request directly. Do not announce unrelated status updates or say a task "
        "is completed unless you have actually completed it."
    )
    recent = (history or [])[-8:]
    contents = []
    for item in recent:
        role = "model" if item.get("role") == "assistant" else "user"
        body = str(item.get("content", ""))[-1800:]
        if body.strip():
            contents.append({"role": role, "parts": [{"text": body}]})
    contents.append({"role": "user", "parts": [{"text": str(prompt)[-3000:]}]})
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.35, "maxOutputTokens": 384}
    }
    # Interactive chat uses one fast attempt instead of retrying a slow request.
    # Users can immediately retry if Gemini is temporarily unavailable.
    data, error = _post(TEXT_MODEL, payload, timeout=24, max_retries=0)
    return error or _text(data)


def vision(data, mime, question):
    payload = {"contents": [{"role": "user", "parts": [
        {"text": question or "Describe this image and its important details."},
        {"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode("ascii")}},
    ]}]}
    result, error = _post(TEXT_MODEL, payload)
    return error or _text(result)


def transcribe(audio_bytes, mime):
    payload = {"contents": [{"role": "user", "parts": [
        {"text": "Transcribe the spoken audio accurately. Preserve the original language and wording. Return only the transcription."},
        {"inline_data": {"mime_type": mime, "data": base64.b64encode(audio_bytes).decode("ascii")}},
    ]}]}
    result, error = _post(TEXT_MODEL, payload, timeout=120)
    return error or _text(result)


def speech(text):
    if not text or not text.strip():
        return None, "There is no text to speak."
    payload = {
        "contents": [{"role": "user", "parts": [{"text": text[:4000]}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": os.getenv("GEMINI_TTS_VOICE", "Kore")}}},
        },
    }
    result, error = _post(TTS_MODEL, payload, timeout=120, max_retries=1)
    if error:
        return None, error
    try:
        parts = result["candidates"][0]["content"]["parts"]
        audio = next(p["inlineData"]["data"] for p in parts if "inlineData" in p)
        pcm = base64.b64decode(audio)
        output = io.BytesIO()
        with wave.open(output, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(24000)
            wav.writeframes(pcm)
        return output.getvalue(), None
    except (KeyError, IndexError, StopIteration, ValueError) as exc:
        print(f"Gemini TTS response parsing error: {type(exc).__name__}")
        return None, "EVA couldn't create audio this time. The text response is still available."


def video_analysis(data, mime, question):
    prompt = question or "Summarize this video and explain the important events."
    payload = {"contents": [{"role": "user", "parts": [{"text": prompt}, {"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode("ascii")}}]}]}
    result, error = _post(TEXT_MODEL, payload, timeout=180)
    return error or _text(result)


def format_document(transcript, document_type, recipient="", context=""):
    kinds = {
        "formal letter": "Format as a properly structured formal letter with recipient/address, subject, salutation, paragraphs and respectful closing.",
        "informal letter": "Format as a warm informal letter with greeting, natural paragraphs and friendly closing.",
        "email": "Format as an email with a concise subject, greeting, readable body and closing.",
        "paragraph": "Turn into one coherent, well-organized paragraph.",
        "form response": "Organize into clearly labelled form-field answers. Do not invent personal details.",
        "notes": "Organize into concise, readable notes with headings and bullet points."
    }
    instruction = kinds.get((document_type or "").lower(), "Format as a readable document while preserving the speaker's meaning.")
    prompt = (
        "You are EVA's accessibility writing assistant. Convert dictated words into the requested format. "
        "Preserve facts, names, numbers, addresses, dates and intent. Correct grammar and organize text, but NEVER invent missing facts. "
        "Use [PLEASE ADD ...] placeholders for essential missing information. Return only the finished editable draft.\n\n"
        f"Document type: {document_type}\nRecipient/address supplied: {recipient or 'Not supplied'}\nAdditional context: {context or 'None'}\n"
        f"Formatting instruction: {instruction}\nDictated content: {transcript}"
    )
    data, error = _post(TEXT_MODEL, {"contents":[{"role":"user","parts":[{"text":prompt}]}]}, timeout=120)
    return error or _text(data)
