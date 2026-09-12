#!/usr/bin/env python3
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import base64
from collections import OrderedDict
import http.server
import io
import json
import mimetypes
import os
import shutil
import socketserver
import ssl
import subprocess
import sys
import threading
import urllib.parse
import urllib.request
import wave

import numpy as np

# Try importing moonshine_voice
try:
    from moonshine_voice import TextToSpeech, Transcriber, get_model_for_language
except ImportError:
    TextToSpeech = None
    Transcriber = None
    get_model_for_language = None

PORT = int(os.environ.get("PORT", 3000))
DIST_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
)

# Supported STT languages per roadmap
SUPPORTED_STT_LANGS = {"en", "vi"}

# TTS language mapping per roadmap
TTS_LANG_MAP = {
    "en": "en-us",
    "vi": "vi",
}

# Per-language voice overrides
TTS_VOICE_OVERRIDES = {
    "en": "kokoro_af_heart",
    "vi": "piper_vi_VN-vais1000-medium",
}

# Per-language synthesis options for natural pacing and clarity
TTS_SYNTH_OPTIONS = {
    "vi": {
        "speed": "0.85",
        "piper_noise_scale": "0.4",
        "piper_noise_w": "0.6",
    },
}

# LRU Caches with max size 1 per roadmap and tech-stack rules
MAX_CACHE_SIZE = 1
stt_lock = threading.RLock()
stt_cache = OrderedDict()

tts_lock = threading.RLock()
tts_cache = OrderedDict()


def get_stt_model(lang: str):
    """Retrieve or load STT Transcriber with LRU cache (max 1)."""
    with stt_lock:
        if lang in stt_cache:
            stt_cache.move_to_end(lang)
            return stt_cache[lang]

        if lang not in SUPPORTED_STT_LANGS:
            raise ValueError(
                f"Unsupported STT language '{lang}'. Supported: {SUPPORTED_STT_LANGS}"
            )

        if Transcriber is None or get_model_for_language is None:
            raise RuntimeError(
                "moonshine_voice is not installed or unavailable."
            )

        # Evict LRU if at max capacity
        while len(stt_cache) >= MAX_CACHE_SIZE:
            evicted_lang, _ = stt_cache.popitem(last=False)
            print(f"[STT] Evicted model for language: {evicted_lang}")

        print(f"[STT] Loading model for language: {lang}...")
        model_path, model_arch = get_model_for_language(lang)
        model = Transcriber(model_path=model_path, model_arch=model_arch)
        stt_cache[lang] = model
        print(f"[STT] Loaded model for language: {lang}")
        return model


def get_tts_engine(lang: str):
    """Retrieve or load TTS TextToSpeech engine with LRU cache (max 1)."""
    with tts_lock:
        if lang in tts_cache:
            tts_cache.move_to_end(lang)
            return tts_cache[lang]

        if TextToSpeech is None:
            raise RuntimeError(
                "moonshine_voice is not installed or unavailable."
            )

        mapped_lang = TTS_LANG_MAP.get(lang, lang)
        voice = TTS_VOICE_OVERRIDES.get(lang)

        # Evict LRU if at max capacity
        while len(tts_cache) >= MAX_CACHE_SIZE:
            evicted_lang, _ = tts_cache.popitem(last=False)
            print(f"[TTS] Evicted engine for language: {evicted_lang}")

        print(
            f"[TTS] Initializing engine for language: {lang} ({mapped_lang})..."
        )
        engine = TextToSpeech().language(mapped_lang)
        if voice and hasattr(engine, "voice"):
            try:
                engine = engine.voice(voice)
            except Exception as e:
                print(f"[TTS] Warning setting voice '{voice}': {e}")
        engine.load()

        tts_cache[lang] = engine
        print(f"[TTS] Initialized engine for language: {lang}")
        return engine


def prewarm_models():
    """Background thread to prewarm English STT and TTS models."""
    print("[Prewarm] Starting model prewarm in background...")
    try:
        get_stt_model("en")
    except Exception as e:
        print(f"[Prewarm] STT prewarm failed: {e}")
    try:
        get_tts_engine("en")
    except Exception as e:
        print(f"[Prewarm] TTS prewarm failed: {e}")
    print("[Prewarm] Prewarm step finished.")


def pcm_to_wav_bytes(
    audio_data: np.ndarray, sample_rate: int = 16000
) -> bytes:
    """Encodes float32 or int16 numpy array into valid WAV bytes."""
    if audio_data.dtype in (np.float32, np.float64):
        # Scale hot audio slightly below 1.0 to prevent speaker clipping
        max_val = float(np.max(np.abs(audio_data)))
        if max_val > 0.90:
            audio_data = audio_data * (0.90 / max_val)
        audio_clamped = np.clip(audio_data, -1.0, 1.0)
        audio_int16 = (audio_clamped * 32767).astype(np.int16)
    elif audio_data.dtype == np.int16:
        audio_int16 = audio_data
    else:
        audio_int16 = (audio_data * 32767).astype(np.int16)

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio_int16.tobytes())
    return buffer.getvalue()


class ThreadedTCPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class TranslatorRequestHandler(http.server.BaseHTTPRequestHandler):
    def end_headers(self):
        # Global CORS headers
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header(
            "Access-Control-Allow-Methods", "GET, POST, OPTIONS, HEAD"
        )
        self.send_header(
            "Access-Control-Allow-Headers", "Content-Type, Authorization"
        )
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/tts":
            self.handle_tts(parsed)
        elif path == "/proxy":
            self.handle_proxy(parsed, method="GET")
        elif path == "/api/health":
            self.send_json(200, {"status": "ok"})
        else:
            self.serve_static(path)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/stt":
            self.handle_stt()
        elif path == "/api/volume":
            self.handle_volume()
        elif path == "/proxy":
            self.handle_proxy(parsed, method="POST")
        else:
            self.send_error(404, "Not Found")

    def send_json(self, status_code: int, data: dict):
        response_bytes = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response_bytes)))
        self.end_headers()
        self.wfile.write(response_bytes)

    def read_json_body(self):
        try:
            content_len = int(self.headers.get("Content-Length", 0))
            if content_len == 0:
                return {}
            body = self.rfile.read(content_len)
            return json.loads(body.decode("utf-8"))
        except Exception as e:
            print(f"[Error] Failed to read JSON body: {e}")
            return None

    def handle_stt(self):
        payload = self.read_json_body()
        if payload is None:
            self.send_json(400, {"error": "Invalid JSON payload"})
            return

        audio_b64 = payload.get("audio_base64")
        language = payload.get("language", "en")

        if not audio_b64:
            self.send_json(500, {"error": "Missing audio_base64 parameter"})
            return

        try:
            raw_bytes = base64.b64decode(audio_b64)
            # Expect Float32 PCM at 16kHz
            audio_data = np.frombuffer(raw_bytes, dtype=np.float32)
            sample_rate = 16000

            model = get_stt_model(language)
            with stt_lock:
                transcript = model.transcribe_without_streaming(
                    audio_data, sample_rate
                )

            text = (
                transcript.text
                if hasattr(transcript, "text")
                else str(transcript)
            )
            self.send_json(200, {"text": text.strip()})
        except Exception as e:
            print(f"[STT Error] {e}")
            self.send_json(500, {"error": str(e)})

    def handle_tts(self, parsed_url):
        query = urllib.parse.parse_qs(parsed_url.query)
        text = query.get("text", [""])[0]
        lang = query.get("lang", ["en"])[0]

        if not text:
            self.send_json(400, {"error": "Missing 'text' parameter"})
            return

        speed_param = query.get("speed", [None])[0]

        try:
            engine = get_tts_engine(lang)
            synth_opts = dict(TTS_SYNTH_OPTIONS.get(lang, {}))
            if speed_param:
                synth_opts["speed"] = speed_param

            with tts_lock:
                if synth_opts:
                    audio_data, sample_rate = engine.synthesize(
                        text, options=synth_opts
                    )
                else:
                    audio_data, sample_rate = engine.synthesize(text)

            if not isinstance(audio_data, np.ndarray):
                audio_data = np.array(audio_data, dtype=np.float32)

            wav_bytes = pcm_to_wav_bytes(audio_data, sample_rate=sample_rate)

            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(wav_bytes)))
            self.end_headers()
            self.wfile.write(wav_bytes)
        except Exception as e:
            print(f"[TTS Error] {e}")
            self.send_json(500, {"error": str(e)})

    def handle_proxy(self, parsed_url, method="POST"):
        query = urllib.parse.parse_qs(parsed_url.query)
        target_url = query.get("url", [""])[0]

        if not target_url:
            self.send_json(400, {"error": "Missing 'url' parameter"})
            return

        # Security restriction: proxy target MUST only be localhost:9379
        parsed_target = urllib.parse.urlparse(target_url)
        allowed_hosts = {"localhost:9379", "127.0.0.1:9379"}
        if parsed_target.netloc not in allowed_hosts:
            self.send_json(
                403,
                {"error": "Forbidden: Target restricted to localhost:9379 only"},
            )
            return

        try:
            body = None
            if method == "POST":
                content_len = int(self.headers.get("Content-Length", 0))
                if content_len > 0:
                    body = self.rfile.read(content_len)

            req = urllib.request.Request(
                target_url, data=body, method=method, headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                resp_data = resp.read()
                self.send_response(resp.status)
                self.send_header(
                    "Content-Type",
                    resp.headers.get("Content-Type", "application/json"),
                )
                self.send_header("Content-Length", str(len(resp_data)))
                self.end_headers()
                self.wfile.write(resp_data)
        except urllib.error.HTTPError as he:
            err_data = he.read()
            self.send_response(he.code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(err_data)))
            self.end_headers()
            self.wfile.write(err_data)
        except Exception as e:
            print(f"[Proxy Error] {e}")
            self.send_json(502, {"error": f"Bad Gateway: {str(e)}"})

    def handle_volume(self):
        # Localhost-only restriction for system volume control
        client_host = self.client_address[0]
        if client_host not in {"127.0.0.1", "::1", "localhost"}:
            self.send_json(403, {"error": "Forbidden: localhost only"})
            return

        data = self.read_json_body()
        if not data:
            self.send_json(400, {"error": "Missing volume command payload"})
            return

        action = data.get("action")  # 'up', 'down', 'set'
        delta = data.get("delta", 5)
        volume_val = data.get("volume")

        # Execute volume command using wpctl -> pactl -> amixer fallback
        success = False
        err_msg = ""

        if shutil.which("wpctl"):
            try:
                if action == "up":
                    subprocess.run(
                        ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{delta}%+"],
                        check=True,
                    )
                elif action == "down":
                    subprocess.run(
                        ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{delta}%-"],
                        check=True,
                    )
                elif action == "set" and volume_val is not None:
                    subprocess.run(
                        ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{float(volume_val)/100:.2f}"],
                        check=True,
                    )
                success = True
            except Exception as e:
                err_msg = str(e)

        if not success and shutil.which("pactl"):
            try:
                if action == "up":
                    subprocess.run(
                        ["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"+{delta}%"],
                        check=True,
                    )
                elif action == "down":
                    subprocess.run(
                        ["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"-{delta}%"],
                        check=True,
                    )
                elif action == "set" and volume_val is not None:
                    subprocess.run(
                        ["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{int(volume_val)}%"],
                        check=True,
                    )
                success = True
            except Exception as e:
                err_msg = str(e)

        if not success and shutil.which("amixer"):
            try:
                if action == "up":
                    subprocess.run(
                        ["amixer", "set", "Master", f"{delta}%+"], check=True
                    )
                elif action == "down":
                    subprocess.run(
                        ["amixer", "set", "Master", f"{delta}%-"], check=True
                    )
                elif action == "set" and volume_val is not None:
                    subprocess.run(
                        ["amixer", "set", "Master", f"{int(volume_val)}%"],
                        check=True,
                    )
                success = True
            except Exception as e:
                err_msg = str(e)

        if success:
            self.send_json(200, {"status": "ok", "action": action})
        else:
            self.send_json(
                500, {"error": f"Volume control failed or audio tool unavailable: {err_msg}"}
            )

    def serve_static(self, path):
        if not os.path.isdir(DIST_DIR):
            self.send_error(
                404,
                "Frontend dist not found. Run 'npm run build' in frontend/ for production mode.",
            )
            return

        clean_path = path.lstrip("/")
        if not clean_path:
            clean_path = "index.html"

        file_path = os.path.abspath(os.path.join(DIST_DIR, clean_path))

        # Path traversal check
        if not file_path.startswith(DIST_DIR):
            self.send_error(403, "Forbidden")
            return

        # SPA fallback to index.html if file doesn't exist
        if not os.path.isfile(file_path):
            file_path = os.path.join(DIST_DIR, "index.html")

        if not os.path.isfile(file_path):
            self.send_error(404, "Not Found")
            return

        mime_type, _ = mimetypes.guess_type(file_path)
        if mime_type is None:
            mime_type = "application/octet-stream"

        try:
            with open(file_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self.send_error(500, f"Error reading file: {e}")


def run_server():
    server_address = ("", PORT)
    httpd = ThreadedTCPServer(server_address, TranslatorRequestHandler)

    # Optional TLS
    cert_file = os.path.join(os.path.dirname(__file__), "..", "cert.pem")
    key_file = os.path.join(os.path.dirname(__file__), "..", "key.pem")
    if os.path.exists(cert_file) and os.path.exists(key_file):
        print("[Server] Enabling TLS with cert.pem and key.pem...")
        context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        context.load_cert_chain(certfile=cert_file, keyfile=key_file)
        httpd.socket = context.wrap_socket(httpd.socket, server_side=True)

    print(f"=== Gemma Translator Server listening on port {PORT} ===")

    # Start prewarm thread
    threading.Thread(target=prewarm_models, daemon=True).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[Server] Shutting down...")
        httpd.shutdown()


if __name__ == "__main__":
    run_server()
