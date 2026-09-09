# Mission

Gemma Translator is a fully offline, on-device voice translator designed for hands-free, two-person kiosk use. Two people facing a shared device — each speaking a different language — can hold a natural conversation. One person speaks, and the device transcribes their speech, translates it via a local LLM, and speaks the translation aloud to the other person.

## Problem

Real-time voice translation today requires an internet connection and a cloud service. This makes it unusable in areas with limited connectivity, raises privacy concerns, and introduces latency and cost. A self-contained, fully offline device solves all three problems and can be deployed in places like museums, hospitals, border checkpoints, pop-up events, or rural areas without reliable internet.

## Users

The primary users are **two people who do not share a common language** and need to communicate face-to-face. A secondary user is the **kiosk operator** who deploys and configures the device.

## Core User Experience

1. Two people stand on opposite sides of a small device with a screen (e.g., a Raspberry Pi 4 with a 480×320 display).
2. Each person has their own "lane" on screen showing their selected language.
3. One person presses and holds a key (push-to-talk) and speaks into the microphone.
4. The device transcribes the speech locally (Moonshine STT), translates it locally (Gemma 4 via LiteRT-LM), and speaks the translation aloud (moonshine-voice TTS).
5. The other person hears the translation and can respond the same way.
6. No internet connection is required at any point during operation.

## MVP Scope

The MVP is the existing, functional system:

- **Speech-to-Text (STT):** Moonshine recognizer supporting English, Russian, and Vietnamese.
- **Translation:** Gemma 4 E2B model served locally via LiteRT-LM, accessed through an OpenAI-compatible chat-completions API.
- **Text-to-Speech (TTS):** moonshine-voice synthesizer with per-language voice selection.
- **Frontend:** React (Vite) single-page app optimized for a 480×320 kiosk display with a retro-terminal aesthetic. Two language lanes, a real-time audio visualizer, chat-bubble response display, and a full-screen settings overlay.
- **Backend:** Python `http.server` acting as API server (STT, TTS, volume control) and reverse proxy to the local LLM.
- **Keyboard control:** Two keyboard modes — "Landscape" (single active-person, one-handed) and "Vertical" (two-hand, independent lanes).
- **Deployment:** One-command Raspberry Pi 4 (4 GB) kiosk deployment via systemd and a lightweight kiosk browser (Epiphany or Surf). Chromium is supported but not recommended due to high RAM usage.
- **Benchmarking:** CLI scripts to measure STT accuracy (WER/CER), translation quality (BLEU), and TTS round-trip fidelity.

## Supported Languages

English, Russian, Vietnamese.

## What This Project Does NOT Need

- **Cloud services or internet at runtime.** The entire pipeline runs on-device after initial setup.
- **User accounts, authentication, or databases.** There is no persistent user data.
- **Mobile apps.** The interface is a kiosk web app served locally.
- **Multi-device networking.** The system is a single self-contained device.
- **Streaming/real-time ASR.** Push-to-talk with batch transcription is the intended interaction model.
- **Support for arbitrary languages.** Only the seven listed languages are in scope.
