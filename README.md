# EVA 3.0 — Personal AI workspace

EVA is a Python-backed AI workspace with a responsive HTML/CSS/Jinja2 interface. FastAPI handles routes and authentication, PostgreSQL stores account and conversation data, and Gemini provides supported AI and speech operations.

## Technology
- Python runtime: 3.11 (pinned in `.python-version`)
- Backend: Python + FastAPI
- UI: server-rendered HTML, Jinja2 templates and CSS
- Browser enhancements: small JavaScript modules for microphone recording, browser-supported live captions and local scrollbar preference
- Database: PostgreSQL (Neon-compatible)
- AI: Gemini text, image understanding, audio transcription and text-to-speech
- Authentication: email/password and Google OAuth

## Windows PowerShell setup
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000.

Set `DATABASE_URL`, a long random `SESSION_SECRET`, and `GEMINI_API_KEY` in the local `.env`. For Google Sign-In, configure `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI`. Never commit `.env` or paste secrets into source files.

## Google OAuth
1. Configure the OAuth consent screen in Google Cloud Console.
2. Create an OAuth 2.0 Client ID for a Web application.
3. Add the deployed EVA origin to Authorized JavaScript origins.
4. Add the exact callback URL to Authorized redirect URIs: `https://YOUR-EVA-DOMAIN/auth/google/callback`.
5. Add the three OAuth values as environment variables in the hosting project.
6. Ensure `GOOGLE_REDIRECT_URI` exactly matches the authorized callback URL.

## Current workspace features
- Email/password registration and login, Google OAuth, signed sessions and account profile.
- Dashboard and saved AI conversations.
- Gemini-powered AI Assistant.
- EVA Vision for image understanding with spoken result playback when TTS is available.
- Video Intelligence for supported uploads and readable text explanations (text-only output by default).
- Hearing Tools for audio upload or microphone recording and speech-to-text.
- Live Captions using browser speech-recognition support, with English (India), Tamil, Hindi and English (US) choices.
- Gemini Text-to-Speech for supported EVA responses and generated explanations.
- Voice Document Writer for dictated letters, emails, paragraphs, notes and form responses. Drafts can be edited, read back and explicitly approved before download; EVA does not send documents.
- Dark/light theme and accent preferences, profile page, EVA branding and favicon.
- Scrollbar appearance preference stored locally in the browser.

## Browser support and limitations
- Live captions require a browser that implements the Web Speech Recognition API (commonly Chromium-based browsers); support varies by browser, operating system and locale.
- Microphone recording requires a secure context (HTTPS or localhost) and explicit microphone permission.
- Speech-to-text and Gemini text-to-speech depend on configured Gemini credentials, model availability and browser audio playback support.
- The scrollbar preference is stored in the current browser, not synced between devices.
- Screen recording / screen sharing is intentionally excluded from this release.
- Browser Screen Reader is also intentionally excluded.

## Architecture overview
```text
Browser (HTML/CSS + focused browser APIs)
              |
              v
FastAPI application and authenticated routes
       |                  |
       v                  v
Gemini AI services    PostgreSQL database
(chat, vision,        (users, chats,
transcription, TTS)    messages, preferences)
```

## Deployment handoff
This repository is connected to Vercel. For a manual redeploy, select the intended preview/production target and verify its branch before deploying. Configure environment variables in Vercel first. Do not commit secrets. This project change does not trigger or authorize a production deployment.

## Credits and copyright
© 2026 EVA. All rights reserved.
Created by Hari Krishna and Anubhav Goswami.
GAPX.INDIA.

The EVA name, logo and original interface assets are project branding. Third-party services, fonts and libraries remain the property of their respective owners and are subject to their own licenses and terms.