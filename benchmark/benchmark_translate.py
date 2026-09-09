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
from collections import Counter
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from test_sentences import (
    REFERENCE_TRANSLATIONS_EN,
    SENTENCES,
    get_lang_name,
    resolve_lang_code,
)


def get_ngrams(words, n):
    """Generates a Counter of n-grams from a list of tokens."""
    return Counter(tuple(words[i : i + n]) for i in range(len(words) - n + 1))


def compute_bleu(reference_corpus, hypothesis_corpus, max_n=4):
    """Computes corpus-level BLEU score with brevity penalty in pure Python."""
    p_ns = []
    total_ref_len = 0
    total_hyp_len = 0

    for n in range(1, max_n + 1):
        total_matches = 0
        total_possible = 0

        for refs, hyp in zip(reference_corpus, hypothesis_corpus):
            hyp_words = hyp.strip().lower().split()
            if n == 1:
                total_hyp_len += len(hyp_words)
                best_ref_len = min(
                    (len(r.strip().lower().split()) for r in refs),
                    key=lambda rlen: abs(rlen - len(hyp_words)),
                )
                total_ref_len += best_ref_len

            hyp_ngrams = get_ngrams(hyp_words, n)
            possible = max(0, len(hyp_words) - n + 1)
            total_possible += possible

            # Clipped counts against reference n-grams
            ref_ngrams = Counter()
            for r in refs:
                r_words = r.strip().lower().split()
                ref_ngrams |= get_ngrams(r_words, n)

            for ng, count in hyp_ngrams.items():
                total_matches += min(count, ref_ngrams.get(ng, 0))

        if total_possible == 0 or total_matches == 0:
            p_ns.append(0.0)
        else:
            p_ns.append(total_matches / total_possible)

    # Brevity penalty
    if total_hyp_len == 0:
        return 0.0
    if total_hyp_len > total_ref_len:
        bp = 1.0
    else:
        bp = math.exp(1 - (total_ref_len / total_hyp_len))

    # Geometric mean of precisions
    if any(p == 0.0 for p in p_ns):
        return 0.0

    geom_mean = math.exp(sum(math.log(p) for p in p_ns) / max_n)
    return bp * geom_mean * 100.0


def translate_via_proxy(
    server: str,
    text: str,
    src_name: str,
    tgt_name: str,
    model: str = "gemma4-e2b",
) -> tuple[str, float, int]:
    """Translates text through the /proxy endpoint, matching frontend logic."""
    system_prompt = (
        f"You are a high-performance translator. Your task is to translate text from {src_name} into {tgt_name}.\n"
        f"You MUST format your response as a valid JSON object matching this structure:\n"
        "{\n"
        f'  "translation": "High-quality, natural translation into {tgt_name}"\n'
        "}\n"
        "Do NOT return anything else except this JSON object."
    )

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ],
        "temperature": 0.1,
    }

    target_url = "http://localhost:9379/v1/chat/completions"
    proxy_url = f"{server}/proxy?url={urllib.parse.quote(target_url)}"

    data_bytes = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        proxy_url,
        data=data_bytes,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    elapsed = time.perf_counter() - t0

    raw_content = body["choices"][0]["message"]["content"]
    token_count = body.get("usage", {}).get("total_tokens", 0)

    # Strip markdown fences
    clean_json = raw_content.strip()
    if clean_json.startswith("```"):
        clean_json = re.sub(r"^```(?:json)?\s*", "", clean_json, flags=re.I)
        clean_json = re.sub(r"```\s*$", "", clean_json)
        clean_json = clean_json.strip()

    try:
        parsed = json.loads(clean_json)
        if isinstance(parsed, dict) and "translation" in parsed:
            return parsed["translation"], elapsed, token_count
    except Exception:
        pass

    return raw_content.strip(), elapsed, token_count


def run_benchmark(
    src_lang: str,
    tgt_lang: str,
    server: str,
    model: str,
    input_file: str = None,
    ref_file: str = None,
):
    src_code = resolve_lang_code(src_lang)
    tgt_code = resolve_lang_code(tgt_lang)
    src_name = get_lang_name(src_code)
    tgt_name = get_lang_name(tgt_code)

    print(
        f"=== Translation Benchmark: {src_name} ({src_code}) -> {tgt_name} ({tgt_code}) ==="
    )
    print(f"Server: {server} | Model: {model}\n")

    sources = []
    references = []

    if input_file:
        with open(input_file, "r", encoding="utf-8") as f:
            sources = [line.strip() for line in f if line.strip()]
        if ref_file:
            with open(ref_file, "r", encoding="utf-8") as f:
                references = [[line.strip()] for line in f if line.strip()]
    else:
        sources = SENTENCES.get(src_code, [])
        if tgt_code == "en":
            refs = REFERENCE_TRANSLATIONS_EN.get(src_code, [])
            references = [[r] for r in refs]

    if not sources:
        print(f"No sentences available for {src_code}.")
        return

    hypotheses = []
    total_time = 0.0
    total_tokens = 0

    for idx, src in enumerate(sources, 1):
        try:
            hyp, elapsed, tokens = translate_via_proxy(
                server, src, src_name, tgt_name, model=model
            )
            hypotheses.append(hyp)
            total_time += elapsed
            total_tokens += tokens
            print(f"[{idx}] Source: {src}")
            print(f"    Hypothesis : {hyp}")
            if references and idx <= len(references):
                print(f"    Reference  : {references[idx - 1][0]}")
            print(f"    Latency: {elapsed:.2f}s | Tokens: {tokens}\n")
        except Exception as e:
            print(f"[{idx}] Translation error: {e}\n")
            hypotheses.append("")

    print("--- Final Translation Results ---")
    print(f"Sentences Processed: {len(hypotheses)}")
    print(f"Total Time         : {total_time:.2f}s")
    if total_tokens > 0:
        print(f"Total Tokens       : {total_tokens}")
        print(f"Avg Speed          : {total_tokens / total_time:.2f} tokens/s")

    if references and len(references) == len(hypotheses):
        bleu = compute_bleu(references, hypotheses)
        print(f"Corpus BLEU Score  : {bleu:.2f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Translation Quality Benchmark"
    )
    parser.add_argument(
        "--src-lang",
        required=True,
        help="Source language code (e.g. en, ru, vi)",
    )
    parser.add_argument(
        "--tgt-lang",
        required=True,
        help="Target language code (e.g. en, ru, vi)",
    )
    parser.add_argument(
        "--server", default="http://localhost:3000", help="API server URL"
    )
    parser.add_argument(
        "--model", default="gemma4-e2b", help="LLM model identifier"
    )
    parser.add_argument(
        "--input", default=None, help="Input text file of source sentences"
    )
    parser.add_argument(
        "--reference", default=None, help="Reference translations file"
    )
    args = parser.parse_args()

    run_benchmark(
        args.src_lang,
        args.tgt_lang,
        args.server,
        args.model,
        args.input,
        args.reference,
    )
