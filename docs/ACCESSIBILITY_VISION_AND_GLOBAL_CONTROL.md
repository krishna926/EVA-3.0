# EVA 3.0 — Accessibility Vision Assistant & Global Website Control

## Status
Product/engineering specification for the isolated `feature/global-voice-assistant` branch. This document does not claim that the features are implemented. The live `main` branch and production deployment must remain untouched until the work is independently tested and approved.

## Product goal
EVA must be operable throughout the entire website using one persistent Global Control button and voice commands. EVA must also provide an opt-in camera-based accessibility assistant that can describe visible surroundings and read text aloud for users with low vision or blindness.

## 1. Global Control Button (site-wide)

### Required behavior
- Provide one persistent, clearly labelled control on every authenticated page and relevant workspace view.
- The control must be available regardless of the current route; navigation must not reset its state unexpectedly.
- Support click/tap activation and a configurable keyboard shortcut (default proposal: Ctrl+Space; avoid intercepting typing in input fields).
- On activation, show a clear listening state and provide a visible stop/cancel control.
- Accept natural-language commands and follow-up questions in English, Tamil, and Hindi where the configured speech services support them.
- Speak responses when voice mode is enabled; also show the transcript and response as text.
- Provide a text fallback when microphone permission is denied or speech recognition is unavailable.
- Keep voice capture off until the user activates it. Show microphone status clearly.

### Website-wide command scope
The control should work from Dashboard, Chat, Vision, Video, Audio, Documents/Writer, Settings, and future pages.
Examples:
- "Open Vision" / "Dashboard-க்கு போ"
- "Switch to dark mode"
- "Read this page"
- "Summarise this conversation"
- "Open document writer"
- "Stop speaking"
- "Go back"

### Action safety and reliability
- Use a central, allowlisted action registry rather than page-specific ad-hoc phrase handlers.
- Separate intent recognition from action execution.
- Read-only actions may run after intent is clear.
- Ask for confirmation before destructive, external, privacy-sensitive, or irreversible actions (delete, send, share, submit, change account/security settings).
- If the command is ambiguous, ask one short clarification question.
- Never claim an action succeeded until the application confirms success.
- Provide keyboard, screen-reader, focus, and visible status support.
- Preserve all existing routes, authentication, database behavior, UI, and working features.

## 2. Accessibility Vision Assistant (camera + voice)

### Permission and activation
- Camera access is opt-in and must be requested through the browser's standard permission prompt.
- Do not start the camera or capture frames before explicit user activation and permission.
- Show a persistent camera-on indicator and a one-tap stop-camera control.
- Offer a capture-on-request mode as the safe default; do not continuously analyse or upload video in the background.
- Explain when an image/frame is being sent for analysis. Do not store captured frames by default.

### User interaction
Example: "EVA, what is the expiry date on the product in my hand?"
1. User activates Global Control and grants camera permission.
2. EVA captures a still frame on request.
3. Vision processing identifies the relevant product/label and locates the expiry/best-before text.
4. OCR extracts the printed text.
5. EVA checks whether the text is legible and whether it is actually an expiry date (not a manufacture/packed-on date).
6. EVA reads the result aloud and displays the extracted text.
7. If the label is blurry, obscured, too small, or ambiguous, EVA says it cannot read it reliably and asks the user to move the item closer, improve lighting, or capture again. It must not guess.

### Supported requests
- Identify and describe an object in view.
- Read product labels, expiry/best-before dates, ingredients, flavour, quantity, and other visible packaging details.
- Read printed or handwritten paper/document text when legible.
- Describe a scene or explain a visible object.
- Read signs, menus, labels, and on-screen text in the camera view.
- Answer a specific question about the captured frame.
- Repeat, slow down, or spell out the spoken result on request.

### Output modality rules
- **Images:** provide a visual explanation in text and, when voice mode is active, speak the description aloud.
- **Live camera:** provide the requested description/read-out aloud and show the same key result as text.
- **Video intelligence:** analyse uploaded video and present the result as text. Do not automatically narrate video analysis through speech; the user can separately request text-to-speech if desired.
- **Audio transcription/captions:** retain text output unless the user explicitly asks EVA to speak it.

### Accuracy rules
- Distinguish expiry date, best-before date, manufacture date, and packed date. Never label one as another.
- Preserve date formats as printed and state ambiguity (for example, unclear day/month order).
- Quote the exact extracted text alongside any interpretation.
- If OCR confidence is low or multiple dates are visible, ask which label/date the user means or report the uncertainty.
- Do not infer ingredients, allergens, or product properties that are not visible or otherwise reliably sourced.
- For safety-critical text (expiry, allergens, dosage, warnings), clearly say when the image is not sufficiently legible and recommend checking the physical label or asking a trusted person; never invent missing text.
- This is an assistive aid, not a guarantee of correct perception. Keep a non-camera alternative available.

## 3. Suggested technical boundaries

### Frontend
- Add a shared global-control component through the common authenticated layout/base template so it appears on all pages.
- Keep camera capture in a separate accessibility-vision module, not embedded into every page.
- Reuse existing voice/transcription and vision endpoints where appropriate; avoid duplicating working implementations.
- Add explicit states: idle, listening, processing, speaking, camera-permission, camera-active, error.
- Stop tracks and release microphone/camera resources when the user stops the feature or leaves the relevant flow.

### Backend
- Reuse the existing Gemini/vision integration where suitable.
- Add a dedicated, narrowly scoped frame-analysis endpoint only if the current image-analysis endpoint cannot support still-frame questions.
- Return structured fields where possible: `answer_text`, `extracted_text`, `detected_dates`, `confidence`, and `needs_retake`.
- Keep API credentials server-side. Validate file type and size; do not log raw image contents or sensitive extracted text unnecessarily.
- Keep uploaded video analysis separate from live-camera still-image analysis.

### Integration strategy
1. Implement the global control in the shared layout on the feature branch.
2. Test route navigation and existing voice/chat behavior on every page.
3. Implement camera permission, capture-on-request, OCR/vision, and spoken result in a standalone module.
4. Test difficult cases: glare, blur, rotated labels, multiple dates, small print, non-English labels, permission denied, camera unavailable, and user cancellation.
5. Test video analysis remains text-only by default.
6. Run regression tests for login, OAuth, dashboard, chat history, Vision, Video, Audio, Writer, Settings, and database interactions.
7. Only after successful testing should a reviewed pull request propose integration into `main`. Never deploy untested work.

## Acceptance criteria
- One Global Control button is reachable and functional across every website page.
- A voice command can navigate between all supported pages without manually returning to Chat.
- Voice can be stopped immediately and permissions are respected.
- A user can ask a live-camera question about a product or paper and receive a spoken answer plus visible text.
- Expiry-date extraction distinguishes expiry from manufacture/packed dates and never guesses unreadable text.
- Image descriptions are available by voice when voice mode is enabled.
- Uploaded video analysis remains text-only by default.
- No camera or microphone capture occurs without explicit activation.
- Existing EVA functionality and production remain unchanged until regression testing and approval are complete.
