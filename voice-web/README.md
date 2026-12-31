# VoiceZ · বাংলা টেক্সট-টু-স্পিচ

Static front-end (`index.html`, `app.js`, `styles.css`) + Vercel serverless function (`api/tts.js`).

- The user pastes their own Google AI Studio API key in the browser. It is sent only with each request to `/api/tts` and forwarded to Google's Gemini TTS API. Nothing is stored on the server.
- Output is a 24 kHz mono WAV.
- Optional env var: `GEMINI_TTS_MODEL` (default `gemini-2.5-flash-preview-tts`).

Deploy: the `voice-web/` folder is the Vercel project root. No build step.

Local check of the API function: `node -e` with a mocked `fetch`, or run `vercel dev` after `npm i -g vercel`.
