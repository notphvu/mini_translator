# Tech Stack

| Layer | Choice | Version | Notes |
|-------|--------|---------|-------|
| Language (Backend) | Python | 3.10+ | Setup script uses `python3.12` but 3.10+ is sufficient |
| Language (Frontend) | JavaScript (JSX) | ES2020+ | React components use JSX syntax |
| Runtime | Node.js | 18+ (20 LTS recommended) | Required for Vite dev server and frontend build |
| Backend Framework | `http.server` (stdlib) | — | No external web framework; uses `socketserver.ThreadingTCPServer` for concurrency |
| Frontend Framework | React | 18.x | Minimal SPA; no routing library needed |
| Build Tool | Vite | 5.x | Fast dev server with HMR; proxies API requests to backend in dev mode |
| CSS | Vanilla CSS | — | Single `style.css` with CSS custom properties for theming; no CSS framework |
| Font | Roboto Mono (`@fontsource/roboto-mono`) | 5.x | Monospace font for retro-terminal aesthetic |
| STT Engine | Moonshine (`moonshine-voice`) | 0.0.65+ | `Transcriber` class with `get_model_for_language`; supports 7 languages |
| TTS Engine | moonshine-voice | 0.0.65+ | `TextToSpeech` class with language and voice selection |
| LLM | Gemma 4 E2B (`gemma4-e2b`) | — | 2B-parameter model served locally; no cloud API |
| LLM Runtime | LiteRT-LM | 0.13.x | Serves the model on `localhost:9379` with an OpenAI-compatible API |
| API Style | REST (JSON) | — | STT, TTS, volume, proxy endpoints; OpenAI-compatible chat-completions for LLM |
| Audio Processing | NumPy | 2.x | Float32 PCM manipulation, resampling, WAV encoding |
| Database | None | — | No persistent data storage; all state is in-memory or in `localStorage` |
| Authentication | None | — | Optional API key pass-through for remote LLM endpoints only |
| Storage | `localStorage` (browser) | — | Persists keyboard mode and theme color; no server-side storage |
| Testing | Python benchmark scripts (stdlib) | — | WER, CER, BLEU implemented in pure Python; no test framework |
| Formatter | oxfmt | 0.58+ | Frontend code formatting (`npm run format`) |
| Package Manager (Python) | pip + venv | — | Virtual environment in `venv/`; pinned deps in `requirements.txt` |
| Package Manager (JS) | npm | — | `package-lock.json` for reproducible installs |
| Deployment | systemd + bash scripts | — | `deploy-pi.sh` automates full Raspberry Pi kiosk setup |
| Target Hardware | Raspberry Pi 4 (4 GB RAM) | — | Also runs on Linux/macOS desktops for development |

## Development Rules

### Python
- **Python version**: 3.10 or newer. The `setup.sh` script currently calls `python3.12` but any 3.10+ interpreter is acceptable.
- **Virtual environment**: All Python dependencies must be installed inside `venv/` (created by `setup.sh`). Never install packages globally.
- **Dependencies**: Add new pip packages to `backend/requirements.txt` with pinned versions. Prefer stdlib solutions over new dependencies.
- **No web framework**: The backend uses `http.server` deliberately. Do not introduce Flask, FastAPI, Django, or similar.
- **Threading**: STT and TTS model caches use `threading.RLock` (not `Lock`) because handlers hold the lock across nested calls. Do not change the lock type.

### JavaScript / Frontend
- **React version**: 18.x. Do not upgrade to React 19+ without explicit approval.
- **No TypeScript**: The project uses plain JSX. Do not convert to TypeScript.
- **No CSS framework**: Do not introduce Tailwind, Bootstrap, or similar. All styling is in `style.css` using CSS custom properties.
- **No routing library**: The app is a single-page kiosk UI. Do not add React Router or similar.
- **Fixed viewport**: The UI is designed for exactly 480×320 pixels. Do not make it responsive or add breakpoints beyond the existing `min-width: 1001px` media query.
- **Formatting**: Run `npm run format` (oxfmt) before committing frontend code.

### Architecture
- **No microservices**: The entire backend is a single Python process. Do not split it into multiple services.
- **No database**: State is ephemeral. Do not introduce SQLite, PostgreSQL, Redis, or any data store.
- **No Docker**: Deployment is via systemd on bare metal. Do not add Docker/container configuration.
- **No cloud services**: The system must work fully offline after initial setup. Do not add dependencies on cloud APIs, CDNs, or external services at runtime.
- **Proxy restriction**: The `/proxy` endpoint must only forward to `localhost:9379`. Do not relax this restriction.

### Testing
- **Benchmark scripts are the test suite**: Use `benchmark/benchmark_stt.py`, `benchmark/benchmark_translate.py`, and `benchmark/benchmark_tts.py` to validate changes.
- **No test framework dependency**: Benchmark scripts use only the Python standard library plus `test_sentences.py`. Do not add pytest, unittest, or similar as a dependency.
- **All benchmarks must be runnable**: Any change to the STT, TTS, or translation pipeline must not break the corresponding benchmark script.

### General
- **Preserve Apache 2.0 license headers**: All source files carry a Google LLC copyright header. Do not remove or modify these headers.
- **Seven languages only**: Arabic, Chinese, English, Japanese, Korean, Spanish, Vietnamese. Do not add new languages without verifying moonshine-voice support for both STT and TTS.
- **LRU cache size**: Max 1 model in memory for both STT and TTS. This limit exists because the Raspberry Pi 4 has only 4 GB RAM shared with the LLM. Increasing it will cause out-of-memory crashes. Language switches will take 2–4 seconds for model reload.
