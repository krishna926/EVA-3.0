import os, base64, io, wave, requests

TEXT_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"

def _post(model, payload, timeout=90):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return None, "Gemini is not configured. Add GEMINI_API_KEY to Vercel Environment Variables."
    try:
        response = requests.post(
            f"{API_ROOT}/{model}:generateContent",
            params={"key": key},
            json=payload,
            timeout=timeout,
        )
        if not response.ok:
            # Keep provider diagnostics in server logs, never expose the API key.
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
    contents = [{"role": "model" if x["role"] == "assistant" else "user",
                 "parts": [{"text": x["content"]}]} for x in history]
    contents.append({"role": "user", "parts": [{"text": prompt}]})
    data, error = _post(TEXT_MODEL, {"contents": contents})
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
        # Gemini TTS returns 24 kHz, 16-bit, mono PCM. Wrap it as a playable WAV.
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
