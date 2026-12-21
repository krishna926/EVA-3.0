# EVA — Python-only rebuild

Backend: FastAPI (Python). UI: server-rendered HTML + CSS + Jinja2. Database: Neon PostgreSQL. AI and speech: Gemini (text, vision, speech-to-text and text-to-speech).

No Django, JavaScript, Node.js, React or Next.js is used in this new application.

## Windows PowerShell
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set the Neon `DATABASE_URL`, a long random `SESSION_SECRET`, and your Gemini key in `.env`. For Google Sign-In, configure `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI`. Never commit `.env`.

## Google OAuth setup

1. In Google Cloud Console, create or select a project and configure the OAuth consent screen.
2. Create an OAuth 2.0 Client ID of type **Web application**.
3. Add your deployed EVA origin to **Authorized JavaScript origins** (for example, `https://your-domain.vercel.app`).
4. Add the exact callback URL to **Authorized redirect URIs**: `https://your-domain.vercel.app/auth/google/callback`.
5. Add the three Google OAuth values to Vercel Environment Variables. Keep the client secret private.
6. The callback route uses OpenID Connect and Authlib's state/nonce handling. Google accounts must return a verified email.

For local development, use `http://127.0.0.1:8000/auth/google/callback` as the redirect URI and set `GOOGLE_REDIRECT_URI` to that exact value in your local `.env`.

```powershell
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000

## Deploy
This ASGI app is configured for Vercel's Python runtime. Configure all required environment variables before deploying. Neon remains the database.

## Included
Registration/login, Google OAuth sign-in, signed sessions, dashboard, saved conversations, Gemini text chat, Gemini image analysis, Gemini speech-to-text for uploaded recordings, Gemini text-to-speech, theme/accent preferences.

## Not yet ported
Email verification/password reset, live microphone streaming, wake word, advanced memory/tool orchestration, maps, device control and full parity with every previous EVA feature. This is a functional foundation, not a finished feature-for-feature migration.


## Accessibility features
- Spoken image descriptions with an audio player for people with visual impairments.
- Audio upload and speech-to-text for composing messages.
- Video transcript and visual explanation displayed as readable text, with optional spoken playback.
- Voice document writer for formal/informal letters, emails, paragraphs, notes and form responses.
- Dictated drafts are read back for review; they are only prepared for download after an explicit approval button or a recognized spoken approval. EVA does not send or submit the document.
- Audio upload controls offer the device microphone capture option where the browser supports it.


## EVA 3.0 accessibility workspace
- Gemini AI Assistant with saved conversations.
- EVA Vision for image understanding and spoken descriptions.
- Video Intelligence for accessible video explanations and spoken summaries.
- Hearing Tools for audio upload/microphone recording and speech transcription.
- Live Captions for browser-supported live speech captions.
- Speech-to-Text in chat and Hearing Tools; Text-to-Speech for EVA responses and descriptions.
- Voice Document Writer for dictated letters, emails, paragraphs, notes and form responses, with explicit approval before download.
- Account profile, Google/email authentication, per-account dark/light theme and accent preference.
- Scrollbar appearance preference stored locally in the browser.
- Browser Screen Reader is intentionally excluded from this build.
- EVA logo and favicon are provided across the public/authenticated shell.
