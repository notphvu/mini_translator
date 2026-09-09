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

import argparse
import base64
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import wave

sys.path.insert(0, os.path.dirname(__file__))
from test_sentences import SENTENCES, get_lang_name, resolve_lang_code


def levenshtein_distance(seq1, seq2):
    """Computes Levenshtein edit distance between two sequences."""
    n, m = len(seq1), len(seq2)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = 0 if seq1[i - 1] == seq2[j - 1] else 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,  # deletion
                dp[i][j - 1] + 1,  # insertion
                dp[i - 1][j - 1] + cost,  # substitution
            )
    return dp[n][m]


def calculate_wer(reference: str, hypothesis: str) -> float:
    """Calculates Word Error Rate."""
    ref_words = reference.strip().lower().split()
    hyp_words = hypothesis.strip().lower().split()
    if not ref_words:
        return 0.0 if not hyp_words else 1.0
    dist = levenshtein_distance(ref_words, hyp_words)
    return dist / len(ref_words)


def calculate_cer(reference: str, hypothesis: str) -> float:
    """Calculates Character Error Rate."""
    ref_chars = list(reference.strip().lower())
    hyp_chars = list(hypothesis.strip().lower())
    if not ref_chars:
        return 0.0 if not hyp_chars else 1.0
    dist = levenshtein_distance(ref_chars, hyp_chars)
    return dist / len(ref_chars)


def wav_to_pcm_float32_base64(wav_bytes: bytes) -> tuple[str, float]:
    """Decodes WAV bytes to 16kHz float32 PCM bytes, returns base64 and duration in seconds."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        n_frames = wf.getnframes()
        raw_frames = wf.readframes(n_frames)

    duration = n_frames / framerate if framerate > 0 else 0.0

    # Convert frames to numpy float32
    import numpy as np

    if sampwidth == 2:
        samples = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 4:
        samples = np.frombuffer(raw_frames, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        samples = np.frombuffer(raw_frames, dtype=np.uint8).astype(np.float32) / 128.0 - 1.0

    if n_channels > 1:
        samples = samples.reshape(-1, n_channels).mean(axis=1)

    # Resample to 16000 if necessary
    if framerate != 16000:
        indices = np.round(np.arange(0, len(samples), framerate / 16000)).astype(int)
        indices = indices[indices < len(samples)]
        samples = samples[indices]

    b64_str = base64.b64encode(samples.astype(np.float32).tobytes()).decode("utf-8")
    return b64_str, duration


def run_benchmark(lang: str, server: str, input_path: str = None, reference: str = None):
    lang_code = resolve_lang_code(lang)
    lang_name = get_lang_name(lang_code)

    print(f"=== STT Benchmark: {lang_name} ({lang_code}) ===")
    print(f"Target Server: {server}")

    items = []  # list of (audio_b64, duration, ref_text)

    if input_path:
        # Load custom WAV file or directory
        if os.path.isfile(input_path):
            with open(input_path, "rb") as f:
                b64, dur = wav_to_pcm_float32_base64(f.read())
            items.append((b64, dur, reference or ""))
        elif os.path.isdir(input_path):
            files = sorted([os.path.join(input_path, f) for f in os.listdir(input_path) if f.endswith(".wav")])
            for fp in files:
                with open(fp, "rb") as f:
                    b64, dur = wav_to_pcm_float32_base64(f.read())
                items.append((b64, dur, reference or ""))
    else:
        # TTS -> STT round trip using test sentences
        sentences = SENTENCES.get(lang_code, [])
        if not sentences:
            print(f"No built-in sentences for language '{lang_code}'.")
            return

        print(f"Synthesizing {len(sentences)} test sentences via {server}/api/tts...")
        for sent in sentences:
            tts_url = f"{server}/api/tts?text={urllib.parse.quote(sent)}&lang={lang_code}"
            try:
                with urllib.request.urlopen(tts_url) as resp:
                    wav_data = resp.read()
                b64, dur = wav_to_pcm_float32_base64(wav_data)
                items.append((b64, dur, sent))
            except Exception as e:
                print(f"Failed to synthesize '{sent}': {e}")

    total_wer = 0.0
    total_cer = 0.0
    total_audio_time = 0.0
    total_infer_time = 0.0
    count = 0

    print("\nEvaluating transcription...")
    for idx, (b64_audio, audio_dur, ref) in enumerate(items, 1):
        payload = json.dumps({"audio_base64": b64_audio, "language": lang_code}).encode("utf-8")
        req = urllib.request.Request(
            f"{server}/api/stt",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode("utf-8"))
            elapsed = time.perf_counter() - t0
            hyp = result.get("text", "")
        except Exception as e:
            print(f"[{idx}] Request failed: {e}")
            continue

        wer = calculate_wer(ref, hyp) if ref else 0.0
        cer = calculate_cer(ref, hyp) if ref else 0.0
        rtf = elapsed / audio_dur if audio_dur > 0 else 0.0

        total_wer += wer
        total_cer += cer
        total_audio_time += audio_dur
        total_infer_time += elapsed
        count += 1

        print(f"[{idx}] Ref: {ref}")
        print(f"    Hyp: {hyp}")
        print(f"    WER: {wer:.2%} | CER: {cer:.2%} | Latency: {elapsed:.2f}s | RTF: {rtf:.2f}")

    if count > 0:
        avg_wer = total_wer / count
        avg_cer = total_cer / count
        overall_rtf = total_infer_time / total_audio_time if total_audio_time > 0 else 0.0
        print("\n--- Final STT Results ---")
        print(f"Samples Tested : {count}")
        print(f"Average WER    : {avg_wer:.2%}")
        print(f"Average CER    : {avg_cer:.2%}")
        print(f"Overall RTF    : {overall_rtf:.2f}")
        print(f"Total Infer Time: {total_infer_time:.2f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Moonshine STT Benchmark")
    parser.add_argument("--lang", required=True, help="Language code (e.g. en, ru, vi)")
    parser.add_argument("--input", default=None, help="Path to WAV file or directory")
    parser.add_argument("--reference", default=None, help="Reference transcript text or file")
    parser.add_argument("--server", default="http://localhost:3000", help="Translator API server URL")
    args = parser.parse_args()

    run_benchmark(args.lang, args.server, args.input, args.reference)
