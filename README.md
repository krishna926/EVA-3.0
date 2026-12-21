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

## Browser Screen Reader (isolated feature branch)
- Route: `/screen-reader`; API: `POST /api/screen-reader/analyze`.
- Enable only in a test environment with `EVA_SCREEN_READER_ENABLED=true`. The default is off.
- Works in current Chrome and Microsoft Edge on HTTPS (or localhost). The user must press Start sharing and select a browser tab in the browser's own chooser; the page cannot inspect other tabs silently.
- The selected tab is previewed in EVA. The user can request a one-time description, ask a typed or browser-supported spoken question, enable optional 10-second live checks, and stop sharing at any time.
- Frames are resized and compressed in the browser, sent to the configured Gemini vision model, and not written to the database or files by this feature. Spoken output uses the configured Gemini TTS model.
- Only the visible shared frame is analyzed. Scroll the target tab to read further content. Hidden/off-screen content is not available.
- Do not share confidential pages unless you are comfortable sending visible content to your configured AI provider.
- Before enabling or merging, run the existing EVA regression checks and test tab sharing, frame analysis, TTS, permission cancellation, browser-stop events, and unauthorized API access.
