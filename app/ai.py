import os
import base64
import requests

MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

LANGUAGE_NAMES = {
    "en": "English", "ta": "Tamil", "hi": "Hindi", "ml": "Malayalam",
    "te": "Telugu", "kn": "Kannada", "bn": "Bengali", "mr": "Marathi",
    "es": "Spanish", "fr": "French", "de": "German", "ja": "Japanese",
}


def call(contents, system_instruction=None):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return "EVA AI is not configured. Add GEMINI_API_KEY to the server environment."
    payload = {"contents": contents}
    if system_instruction:
        payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
    try:
        response = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
            params={"key": key},
            json=payload,
            timeout=60,
        )
        response.raise_for_status()
        return response.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as exc:
        return f"AI request failed ({type(exc).__name__}). Check server logs and API configuration."


def chat(prompt, history, language="en", style="detailed"):
    contents = [
        {
            "role": "model" if item["role"] == "assistant" else "user",
            "parts": [{"text": item["content"]}],
        }
        for item in history
    ]
    contents.append({"role": "user", "parts": [{"text": prompt}]})

    language_name = LANGUAGE_NAMES.get(language, "English")
    style_instruction = {
        "concise": "Keep responses concise and easy to listen to.",
        "simple": "Use simple, clear language and explain unfamiliar terms.",
        "detailed": "Give a thorough, well-structured answer when the question needs it.",
    }.get(style, "Give a clear, well-structured answer.")
    system_instruction = (
        "You are EVA, a helpful, respectful and accessible AI assistant. "
        f"Reply in {language_name}, unless the user explicitly asks for another language. "
        f"{style_instruction} Use readable formatting and never claim to have performed actions you did not perform."
    )
    return call(contents, system_instruction=system_instruction)


def vision(data, mime, question):
    return call([{
        "role": "user",
        "parts": [
            {"text": question},
            {"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode()}},
        ],
    }])


def speech(text, voice_id=None, speed=1.0):
    key = os.getenv("ELEVENLABS_API_KEY")
    voice = voice_id or os.getenv("ELEVENLABS_VOICE_ID")
    if not key or not voice:
        return "Configure ELEVENLABS_API_KEY and select an ElevenLabs voice in EVA Settings."
    try:
        response = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
            headers={"xi-api-key": key, "Content-Type": "application/json"},
            json={
                "text": text[:4000],
                "model_id": os.getenv("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2"),
                "voice_settings": {"speed": max(0.7, min(1.2, float(speed)))},
            },
            timeout=60,
        )
        response.raise_for_status()
        return response.content
    except Exception as exc:
        return f"Voice request failed ({type(exc).__name__})."
