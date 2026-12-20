# EVA — Python-only rebuild

Backend: FastAPI (Python). UI: server-rendered HTML + CSS + Jinja2. Database: Neon PostgreSQL. AI: Gemini. Optional speech: ElevenLabs.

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
Registration/login, Google OAuth sign-in, signed sessions, EVA 2.0-inspired dashboard and workspace shell, account profile, saved conversations (with an opt-out), Gemini text chat with per-account language and response style, Gemini image analysis, ElevenLabs voice selection and playback, and account-scoped theme, accent, text-size and accessibility preferences.

## Not yet ported
Email verification/password reset, browser microphone/live STT/wake word, streaming, advanced memory/tool orchestration, maps, device control, and the remaining document/transcript retention workflows. Browser microphone and live-caption features require browser-side scripting; this build intentionally keeps the interface JavaScript-free. This is a functional foundation, not a finished feature-for-feature migration.

## EVA 2.0 visual port

The `eva-2-ui-python-port` branch ports the EVA 2.0 design system and server-rendered page layouts into the FastAPI/Jinja2 frontend. It keeps Python as the backend and uses HTML forms plus CSS only. The landing page, authentication screen, dashboard shell, preferences/profile, chat, vision, hearing upload, document upload and text-to-speech pages are served by Python templates.

The port is being developed separately from the existing branches. It is not yet a claim of pixel-perfect parity or complete feature parity. See [PORTING_EVA2_UI_STATUS.md](PORTING_EVA2_UI_STATUS.md) for implemented work, remaining pages and zero-JavaScript limitations.

### Server-side workspace support
- Hearing: upload audio for Gemini transcription; real-time microphone capture/live captions are not available in a zero-JavaScript browser.
- Documents: upload text-based PDF or TXT files for Gemini analysis.
- Text to speech: submit text to the configured ElevenLabs voice.
