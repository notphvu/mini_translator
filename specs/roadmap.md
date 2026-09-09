# Roadmap

This roadmap describes the implementation of the Gemma Translator project in sequential phases. Each phase builds on the previous one and leaves the project in a runnable state.

> **Note:** The project already has a working codebase. This roadmap documents the architecture as-built and specifies how to reproduce it from scratch, verify each layer, and extend it. An implementing agent should follow these phases in order.

---

## Phase 1 — Project Foundation & Backend API Server

Set up the project structure, Python environment, and the backend HTTP server that will serve as the hub for all API endpoints.

### Directory structure

```
language_device/
├── backend/
│   ├── server.py
│   └── requirements.txt
├── frontend/           # (created in Phase 3)
├── benchmark/          # (created in Phase 5)
├── deploy/             # (created in Phase 6)
├── stl/                # (hardware CAD files, out of scope for software)
├── setup.sh
├── download_model.sh
├── start.sh
└── deploy-pi.sh
```

### Tasks

- **Create `setup.sh`**: Shell script that creates a Python 3.10+ virtual environment (`venv/`) and installs `backend/requirements.txt` via pip. Should be idempotent.

- **Create `backend/requirements.txt`**: Pin all Python dependencies. Key packages:
  - `moonshine-voice` — provides both STT (`Transcriber`, `get_model_for_language`) and TTS (`TextToSpeech`).
  - `numpy` — audio sample manipulation.
  - `litert-lm` — LiteRT-LM CLI for model serving (used by `start.sh`, not directly imported by `server.py`).
  - No web framework — the server uses only `http.server` from the standard library.

- **Create `backend/server.py`**: A threaded HTTP server (`socketserver.ThreadingTCPServer`) on port 3000 implementing:
  - `POST /api/stt` — accepts `{ "audio_base64": "...", "language": "en" }`, decodes Float32 PCM, runs Moonshine STT, returns `{ "text": "..." }`.
  - `GET /api/tts?text=...&lang=...` — synthesizes speech via moonshine-voice, returns `audio/wav`.
  - `GET|POST /proxy?url=...` — reverse-proxies requests to the local LiteRT-LM server at `localhost:9379` only. Returns the LLM response verbatim. Restricts target to `localhost:9379` for security.
  - `POST /api/volume` — adjusts system volume via `wpctl` / `pactl` / `amixer` (localhost-only).
  - Static file serving from `frontend/dist/` for production mode.
  - CORS headers on all responses.
  - Optional TLS if `cert.pem` / `key.pem` exist.
  - Background thread prewarms English STT and TTS models at startup.

- **STT model caching**: Use an `OrderedDict` LRU cache (max 1 model) keyed by language code. Protect with `threading.RLock`. Lazy-load per language on first use. The cache is limited to 1 model because the Raspberry Pi 4 (4 GB) does not have enough RAM to hold multiple STT models alongside the LLM.
  - Supported STT languages: `{"en", "ru", "vi"}`.

- **TTS engine caching**: Same LRU pattern (max 1 engine). Map UI language codes to moonshine-voice codes:
  - `en` → `en-us`, `ru` → `ru-ru`, `vi` → `vi`.
  - Per-language voice overrides.

- **Create `download_model.sh`**: Script that uses `litert-lm import --from-huggingface-repo` to fetch the `gemma4-e2b` model from `litert-community/gemma-4-E2B-it-litert-lm`. Checks disk space (≥6 GB), skips download if already imported.

### Acceptance criteria

- `./setup.sh` completes without errors and creates `venv/`.
- `python backend/server.py` starts the server on port 3000.
- `curl -X POST http://localhost:3000/api/stt` with an empty body returns a 500 with a sensible error (no crash).
- `curl http://localhost:3000/api/tts?text=hello&lang=en` returns a valid WAV file.
- Proxy endpoint rejects non-localhost URLs with HTTP 403.

---

## Phase 2 — LLM Translation Pipeline

Wire up the local LLM (LiteRT-LM serving Gemma 4) for translation via the proxy.

### Tasks

- **Create `start.sh`**: Multi-process launcher that:
  1. Kills existing processes on ports 9379, 3000, 5173.
  2. Starts `litert-lm serve` in the background (port 9379).
  3. Waits up to 60s for port 9379 to become available.
  4. Starts `backend/server.py` in the background (port 3000).
  5. In dev mode (default): starts `npm run dev` in `frontend/` (port 5173).
  6. In production mode (`--prod`): skips Vite, serves static files from `frontend/dist/` via `server.py`.
  7. Traps `EXIT`, `TERM`, `INT` to clean up all child processes.
  8. Sets `PYTHONUNBUFFERED=1` for immediate log output.

- **Translation prompt engineering**: The frontend constructs a system prompt for each translation request:
  ```
  You are a high-performance translator. Your task is to translate text from {source_language} into {target_language}.
  You MUST format your response as a valid JSON object matching this structure:
  {
    "translation": "High-quality, natural translation into {target_language}"
  }
  Do NOT return anything else except this JSON object.
  ```
  The payload is sent as an OpenAI-compatible chat-completions request (`model: "gemma4-e2b"`) through `/proxy?url=http://localhost:9379/v1/chat/completions`.

- **Response parsing**: The response JSON may be wrapped in markdown fences (` ```json ... ``` `). Strip fences, parse `{"translation": "..."}`, fall back to raw text on parse failure.

### Acceptance criteria

- `./start.sh` launches litert-lm and the API server, both stay running.
- `./start.sh --prod` works in production mode (no Vite dev server).
- A chat-completions request through `/proxy` returns a valid JSON translation.

---

## Phase 3 — React Frontend (Kiosk UI)

Build the web-based kiosk interface optimized for a 480×320 display.

### Directory structure

```
frontend/
├── index.html
├── package.json
├── vite.config.js
├── style.css
└── src/
    ├── main.jsx
    ├── App.jsx
    ├── TranslatorApp.jsx
    ├── components/
    │   ├── LanguageLane.jsx
    │   ├── ResponseDrawer.jsx
    │   ├── SettingsOverlay.jsx
    │   └── Visualizer.jsx
    ├── hooks/
    │   └── useAudioRecorder.js
    └── utils/
        ├── api.js
        ├── audio-blip.js
        └── audioHelpers.js
```

### Tasks

- **`package.json`**: React 18, Vite 5, `@fontsource/roboto-mono`, `@vitejs/plugin-react`.

- **`vite.config.js`**: Configure proxy for `/api` and `/proxy` routes to `http://localhost:3000` during dev.

- **`style.css`**: Retro-terminal theme optimized for 480×320:
  - CSS custom properties: `--bg-black` (theme color, default `#ffa500`), `--red-bright`, `--red-dim`, `--red-muted`, `--border-color`, `--border-glow` (all `#000000`), `--font-mono` (Roboto Mono stack).
  - Fixed-size `.translator-envelope` (480×320px).
  - Language lane styles with recording state (color inversion) and selected state (corner bracket highlights).
  - Revolver-drum language selector with vertical slide animation.
  - Chat bubble styles (left/right bubbles with tail corners).
  - Full-screen settings overlay with slide-down animation.
  - Hidden cursor on kiosk screens (`cursor: none` below 1001px).

- **`src/main.jsx`**: React entry point, renders `<App />`.

- **`src/App.jsx`**: App shell that:
  - Owns global config state (endpoint URL, model name, API key, keyboard mode, proxy toggle, TTS toggle, visualizer bars, system prompt, theme color).
  - Persists `keyboardMode` and `themeColor` to `localStorage`.
  - Applies theme color by setting `--bg-black` CSS variable on `document.documentElement`.
  - Renders `<TranslatorApp>`, settings gear button, and `<SettingsOverlay>`.
  - Tests API connection on mount.

- **`src/TranslatorApp.jsx`**: Core orchestrator:
  - Two language lanes (indices into `AVAILABLE_LANGUAGES` array: Arabic, English, Spanish, Japanese, Korean, Vietnamese, Chinese).
  - Language rotation: each lane can rotate through languages, skipping the language selected by the other lane.
  - Push-to-talk flow: `keydown` → `startRecording()` → `keyup` → `stopRecording()` → `processTranslation()`.
  - `processTranslation(lane, base64Data)`: calls `transcribeAudio()` → `translateText()` → `playTTS()`. Updates UI state at each stage.
  - TTS chunked playback: splits translated text into ≤180-char chunks, chains `Audio` element playback.
  - Two keyboard modes:
    - **Landscape**: Space toggles active person, Z records active person, arrows rotate active person's language.
    - **Vertical**: Z records lane 1, X records lane 2, arrows rotate lane 1, `-/+` rotate lane 2.
  - Keyboard input is ignored when focus is on `<input>`, `<textarea>`, or `<select>`.

- **`src/components/LanguageLane.jsx`**: Single language lane with:
  - Lane label ("1" or "2").
  - Revolver-drum vertical list showing all languages, `translateY` animated to current index.
  - Corner-bracket highlight when selected (landscape mode).
  - Color inversion when recording.

- **`src/components/ResponseDrawer.jsx`**: Chat-style response display:
  - Left bubble: source transcription (label + text).
  - Right bubble: translated text (clickable to replay TTS).
  - Meta text (duration, tokens) — visible but styled as hidden on kiosk.

- **`src/components/Visualizer.jsx`**: Real-time audio level bars:
  - Canvas-based, draws `barsCount` vertical bars from `AnalyserNode` frequency data.
  - Shows recording timer overlay during active recording.

- **`src/components/SettingsOverlay.jsx`**: Full-screen config form:
  - System volume control (up/down buttons via `/api/volume`).
  - Theme color picker (6 preset swatches: red, white, yellow, blue, green, orange).
  - API endpoint, model name, API key inputs.
  - Keyboard mode dropdown (Landscape / Vertical).
  - TTS enable/disable checkbox.
  - Visualizer bars slider (8–128, step 8).

- **`src/hooks/useAudioRecorder.js`**: React hook for mic capture:
  - `getUserMedia({ audio: true })` → `AudioContext` → `ScriptProcessorNode` (4096 buffer, mono).
  - Captures Float32 PCM chunks during recording.
  - On stop: merges chunks, resamples to 16 kHz, converts to base64.
  - Exposes `AnalyserNode` for the visualizer (FFT size 256).

- **`src/utils/api.js`**: API client functions:
  - `getNormalizedBaseUrl(url)` — normalizes endpoint to `…/v1`.
  - `testConnectionAPI(url, useProxy, apiKey)` — `GET /v1/models`.
  - `transcribeAudio(base64Data, langCode)` — `POST /api/stt`.
  - `translateText(text, config)` — chat-completions via proxy, parses JSON response.
  - `splitTextIntoSpeechChunks(text, limit=180)` — word-safe text chunking.

- **`src/utils/audio-blip.js`**: Short synthesized UI sound effects (ping, speaker switch, language change) using Web Audio oscillators.

- **`src/utils/audioHelpers.js`**: `getMergedSamples()`, `resample()`, `blobToBase64()`.

### Acceptance criteria

- `cd frontend && npm install && npm run dev` starts the dev server on port 5173.
- The UI renders at 480×320 with the retro-terminal theme.
- Language lanes display all 3 languages and rotate correctly.
- Push-to-talk records audio, shows the visualizer, and triggers the STT→LLM→TTS pipeline.
- Settings overlay opens/closes and persists keyboard mode and theme color.

---

## Phase 4 — Audio Pipeline Integration

Ensure the full end-to-end audio flow works correctly.

### Tasks

- **Mic → STT**: Verify that recorded Float32 PCM at 16 kHz mono is correctly base64-encoded and accepted by `/api/stt`. Verify non-English STT (test with Japanese, Vietnamese, Arabic at minimum).

- **STT → LLM**: Verify that transcribed text is sent to the LLM with the correct source/target language names in the system prompt. Verify JSON response parsing (both clean JSON and markdown-fenced JSON).

- **LLM → TTS**: Verify that translated text is chunked correctly and each chunk synthesizes valid WAV audio. Verify non-English TTS voices load and produce audible output.

- **TTS playback**: Verify chunked playback chains correctly (chunk N+1 starts when chunk N ends). Verify `stopSpeaking()` interrupts playback when a new recording starts.

- **LRU cache eviction**: Verify that loading a 2nd STT or TTS language evicts the currently loaded model (logged to console). With max 1 model in cache, every language switch triggers an eviction. Verify no deadlocks under concurrent requests.

### Acceptance criteria

- Full round-trip: speak English → see transcription → see Russian translation → hear Russian TTS.
- Switch languages mid-session without errors.
- Recording while TTS is playing stops the playback.

---

## Phase 5 — Benchmarking Suite

Build CLI tools to measure pipeline quality and performance.

### Directory structure

```
benchmark/
├── benchmark_stt.py
├── benchmark_translate.py
├── benchmark_tts.py
└── test_sentences.py
```

### Tasks

- **`benchmark/test_sentences.py`**: Shared test data module:
  - `LANG_NAMES` dict: language code → name for all 3 languages.
  - `SENTENCES` dict: 5 test sentences per language (short to long, varied complexity).
  - `REFERENCE_TRANSLATIONS_EN` dict: English reference translations for each non-English language (for BLEU scoring).
  - `get_lang_name(code)` and `resolve_lang_code(input)` helper functions.

- **`benchmark/benchmark_stt.py`**: STT accuracy and speed benchmark:
  - CLI args: `--lang` (required), `--input` (WAV file or directory), `--reference` (ground truth), `--server`.
  - If no `--input`: uses TTS→STT round-trip (synthesize test sentences, then transcribe).
  - Metrics: Word Error Rate (WER), Character Error Rate (CER), latency, Real-Time Factor (RTF).
  - Levenshtein edit distance implemented in pure Python (no external dependencies).
  - Supports `.tsv` and `.txt` reference files, or inline literal reference strings.

- **`benchmark/benchmark_translate.py`**: Translation quality benchmark:
  - CLI args: `--src-lang`, `--tgt-lang` (required), `--input`, `--reference`, `--server`, `--model`.
  - Routes requests through `/proxy` (same path as frontend).
  - Metrics: latency, token count, corpus-level BLEU score (4-gram, with brevity penalty).
  - BLEU implementation in pure Python (no external dependencies).
  - Uses built-in reference translations when translating into English.

- **`benchmark/benchmark_tts.py`**: TTS quality benchmark:
  - CLI args: `--lang` (required), `--input` (text or file), `--server`.
  - Measures synthesis latency, audio duration, Real-Time Factor.
  - Optionally runs TTS→STT round-trip to check intelligibility.

### Acceptance criteria

- `python benchmark/benchmark_stt.py --lang en` runs the TTS→STT round-trip and prints WER/CER/RTF.
- `python benchmark/benchmark_translate.py --src-lang en --tgt-lang vi` translates 5 sentences and prints BLEU.
- All benchmark scripts use only stdlib + the shared `test_sentences` module (no pip dependencies beyond what `requirements.txt` already provides).

---

## Phase 6 — Deployment & Production

Finalize production deployment for Raspberry Pi kiosk use.

### Tasks

- **`deploy/gemma-translator.service`**: Systemd service unit template:
  - `ExecStart` runs `start.sh --prod` with the correct working directory and venv activation.
  - `Restart=always`, `RestartSec=5` for automatic recovery.

- **`deploy-pi.sh`**: Automated Raspberry Pi deployment script:
  - Installs system packages (audio drivers, Python venv packages, Node.js 18+).
  - Installs a lightweight kiosk browser (Epiphany or Surf) instead of Chromium to conserve RAM for the AI pipeline.
  - Runs `setup.sh` (Python venv + deps).
  - Runs `npm install && npm run build` in `frontend/` to produce `frontend/dist/`.
  - Runs `download_model.sh` to fetch the Gemma model.
  - Installs the systemd service and enables it.
  - Configures LXDE autostart to launch the kiosk browser pointing to `http://localhost:3000`.
  - Adds a swap file (1 GB) on fast storage as a safety net for memory spikes during model loading.

- **Production static serving**: In `--prod` mode, `server.py` serves files from `frontend/dist/` for any GET request that doesn't match an API route. MIME type detection for `.html`, `.css`, `.js`, `.json`, `.png`, `.jpg`, `.gif`, `.svg`, `.ico`. Path traversal protection (resolved path must be within `dist/`).

### Acceptance criteria

- `./deploy-pi.sh` completes on a fresh Raspberry Pi 4 (4 GB) with internet access.
- After reboot, the kiosk automatically launches the browser with the translator UI.
- `systemctl status gemma-translator` shows the service as active.
- The translator works fully offline after initial deployment.

---

## Phase 7 — Validation & Polish

Final verification pass across the entire system.

### Tasks

- **Cross-language validation**: Run the STT benchmark for all 3 languages. Run translation benchmark for at least 3 language pairs (e.g., en→vi, ru→en, vi→ru).

- **Keyboard mode testing**: Verify landscape mode (Space, Z, arrows) and vertical mode (Z, X, arrows, -/+) both work correctly. Verify mode switching via settings persists across page reload.

- **Error handling verification**:
  - Mic access denied → error message in UI (mentions HTTPS requirement).
  - LLM server unreachable → translation shows error, no crash.
  - TTS synthesis fails → alert shown, no crash.
  - Empty speech → "(No speech detected)" displayed.

- **UI polish**:
  - Theme color changes apply immediately and persist.
  - Settings overlay opens/closes with slide animation.
  - Recording state shows color inversion and corner brackets (landscape mode).
  - Audio visualizer animates during recording.

- **Production build**: `npm run build` in `frontend/` produces a working `dist/` folder. `./start.sh --prod` serves the built UI correctly on port 3000.

### Acceptance criteria

- All benchmark scripts run without errors for all supported languages.
- Both keyboard modes work correctly.
- The UI recovers gracefully from all tested error conditions.
- `./start.sh --prod` serves a fully functional translator from the production build.
