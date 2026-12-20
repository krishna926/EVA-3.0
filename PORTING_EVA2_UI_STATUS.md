# EVA 2.0 UI → EVA 3.0 Python port

Branch: `eva-2-ui-python-port`
Base: `eva-3.0/parity-with-eva-2.0`

## Ported in this pass
- Added the original EVA 2.0 global design stylesheet as `static/eva2-ui.css`, removing the Tailwind import so the Python app serves plain CSS only.
- Added a server-rendered version of the EVA 2.0 landing page with its hero, product preview, capability cards, workflow cards and about section.
- Reworked the Python dashboard to match the EVA 2.0 four-workspace layout, preference strip, quick-launch area, recent conversations and system connections.
- Added server-rendered Hearing, Documents & media, and Text-to-speech pages using the same visual system.
- Added Python endpoints for uploaded-audio transcription (Gemini), searchable PDF/TXT analysis (Gemini), and ElevenLabs speech generation.
- Added route aliases for image description, screen assistance, speech-to-text and captions navigation.
- Loaded the original design stylesheet in the Python base shell and sign-in/register screen.
- Kept the existing FastAPI/Jinja2/PostgreSQL/SQLAlchemy backend and Authlib Google OAuth routes.
- Matched the EVA 2.0 registration password minimum to eight characters.
- No JavaScript, JSX, React, Next.js or client-side script was added.

## Existing Python features retained
- Email/password registration and login
- Google OpenID Connect sign-in
- Account sessions and PostgreSQL persistence
- Gemini chat and image analysis
- ElevenLabs speech generation
- Account profile and preferences

## Still required before calling the migration complete
- Pixel-level browser comparison at desktop, tablet and mobile sizes; small font/rendering differences may remain between browsers.
- Complete route-by-route UI port for every EVA 2.0 intelligence/workspace page.
- Complete route-by-route UI port for every remaining EVA 2.0 page and feature-specific states.
- Live microphone capture/live captions, camera/screen capture, and advanced media workflows. These need browser-side code or a native companion under the zero-JavaScript rule.
- Verify OAuth callback, user/session persistence and all migrations against the target PostgreSQL database.
- Python syntax, template rendering, accessibility and regression test runs.
- Deploy and verify on a Python-capable Vercel deployment.

## Zero-JavaScript constraints
The port uses server-rendered HTML forms and CSS. Real-time microphone capture, live audio streaming, wake-word detection, and client-side screen capture cannot be reproduced in a browser with zero authored JavaScript. These must remain unavailable or use a separate native/desktop companion rather than silently adding JavaScript.
