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
Set `DATABASE_URL` to the Neon PostgreSQL connection string, plus your own API keys in `.env`. Never commit `.env`.

```powershell
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000

## Deploy
This is an ASGI Python app. Railway or Render are straightforward hosts:
`uvicorn app.main:app --host 0.0.0.0 --port $PORT`
Vercel is not a conventional persistent ASGI server host; verify its Python runtime/function constraints before choosing it. Neon remains the database.

## Included
Registration/login, signed sessions, dashboard, saved conversations, Gemini text chat, Gemini image analysis, optional ElevenLabs speech response, theme/accent preferences.

## Not yet ported
Google OAuth, email verification/password reset, browser microphone/live STT/wake word, streaming, advanced memory/tool orchestration, maps, device control and full parity with every previous EVA feature. This is a functional foundation, not a finished feature-for-feature migration.
