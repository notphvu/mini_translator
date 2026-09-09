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
import io
import os
import sys
import time
import urllib.parse
import urllib.request
import wave

sys.path.insert(0, os.path.dirname(__file__))
from test_sentences import SENTENCES, get_lang_name, resolve_lang_code


def get_wav_duration(wav_bytes: bytes) -> float:
    """Returns audio duration in seconds from WAV bytes."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        n_frames = wf.getnframes()
        framerate = wf.getframerate()
        return n_frames / framerate if framerate > 0 else 0.0


def run_benchmark(lang: str, server: str, input_arg: str = None):
    lang_code = resolve_lang_code(lang)
    lang_name = get_lang_name(lang_code)

    print(f"=== TTS Benchmark: {lang_name} ({lang_code}) ===")
    print(f"Server: {server}\n")

    sentences = []
    if input_arg:
        if os.path.isfile(input_arg):
            with open(input_arg, "r", encoding="utf-8") as f:
                sentences = [line.strip() for line in f if line.strip()]
        else:
            sentences = [input_arg.strip()]
    else:
        sentences = SENTENCES.get(lang_code, [])

    if not sentences:
        print(f"No sentences available for {lang_code}.")
        return

    total_latency = 0.0
    total_audio_dur = 0.0
    count = 0

    for idx, sent in enumerate(sentences, 1):
        url = f"{server}/api/tts?text={urllib.parse.quote(sent)}&lang={lang_code}"
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                wav_bytes = resp.read()
            latency = time.perf_counter() - t0
            duration = get_wav_duration(wav_bytes)
            rtf = latency / duration if duration > 0 else 0.0

            total_latency += latency
            total_audio_dur += duration
            count += 1

            print(f"[{idx}] Text: {sent}")
            print(f"    Audio Duration : {duration:.2f}s")
            print(f"    Synthesis Time : {latency:.2f}s")
            print(f"    RTF            : {rtf:.2f}\n")
        except Exception as e:
            print(f"[{idx}] Synthesis error for '{sent}': {e}\n")

    if count > 0:
        avg_rtf = total_latency / total_audio_dur if total_audio_dur > 0 else 0.0
        print("--- Final TTS Results ---")
        print(f"Utterances Tested : {count}")
        print(f"Total Audio Time  : {total_audio_dur:.2f}s")
        print(f"Total Synth Time  : {total_latency:.2f}s")
        print(f"Overall RTF       : {avg_rtf:.2f} (lower is faster, <1.0 is faster than real-time)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="moonshine-voice TTS Benchmark")
    parser.add_argument("--lang", required=True, help="Language code (e.g. en, ru, vi)")
    parser.add_argument("--input", default=None, help="Input string or path to text file")
    parser.add_argument("--server", default="http://localhost:3000", help="API server URL")
    args = parser.parse_args()

    run_benchmark(args.lang, args.server, args.input)
