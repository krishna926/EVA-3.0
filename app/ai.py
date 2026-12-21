import os, base64, io, wave, requests
from threading import local
from requests.adapters import HTTPAdapter

TEXT_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"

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

def _post(model, payload, timeout=90):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return None, "Gemini is not configured. Add GEMINI_API_KEY to Vercel Environment Variables."
    try:
        response = _http_session().post(
            f"{API_ROOT}/{model}:generateContent",
            params={"key": key},
            json=payload,
            timeout=timeout,
        )
        if not response.ok:
            print(f"Gemini API error {response.status_code}: {response.text[:1200]}")
            try:
                detail = response.json().get("error", {}).get("message", "Gemini request failed.")
            except Exception:
                detail = "Gemini request failed."
            return None, f"Gemini API error ({response.status_code}): {detail}"
        return response.json(), None
    except requests.RequestException as exc:
        print(f"Gemini connection error: {type(exc).__name__}: {exc}")
        return None, "Could not connect to Gemini. Please try again."

def _text(data):
    try:
        return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"] if p.get("text"))
    except (KeyError, IndexError, TypeError):
        return "Gemini returned an empty response. Please try again."

def chat(prompt, history):
    # EVA is also the workspace controller: guide users to the right built-in
    # feature and ask for missing document details instead of inventing them.
    system = (
        "You are EVA, the conversational assistant and accessibility guide for the EVA website. "
        "You can guide users through these workspace features: Dashboard, AI Assistant, EVA Vision "
        "(image understanding), Video Intelligence (video analysis), Hearing Tools (audio transcription), "
        "Live Captions, Voice Document Writer, Settings, and Profile. "
        "When a user asks to use a feature, explain the shortest next step and name the exact feature. "
        "For a letter or email, collect missing information conversationally: ask who it is for, "
        "the purpose/reason, key points, and preferred tone, one concise question at a time. "
        "Never invent names, dates, addresses, facts, or claim you clicked, uploaded, sent, or downloaded "
        "anything unless the website confirms it. Prepare drafts only; require user review and approval."
    )
    contents = [{"role": "model" if x["role"] == "assistant" else "user",
                 "parts": [{"text": x["content"]}]} for x in history]
    contents.append({"role": "user", "parts": [{"text": prompt}]})
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 512,
            "thinkingConfig": {"thinkingBudget": 0}
        }
    }
    data, error = _post(TEXT_MODEL, payload, timeout=45)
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
    result, error = _post(TTS_MODEL, payload, timeout=120)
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
        return None, "Gemini did not return playable audio. Check that the selected Gemini model supports text-to-speech."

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
