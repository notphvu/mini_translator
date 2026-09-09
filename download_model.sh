#!/usr/bin/env bash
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

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL_DIR="${SCRIPT_DIR}/models"
MODEL_NAME="gemma4-e2b"
HF_REPO="litert-community/gemma-4-E2B-it-litert-lm"
REQUIRED_SPACE_KB=$((6 * 1024 * 1024)) # 6 GB in KB

echo "=== Gemma 4 E2B Model Downloader ==="

# Check disk space in script dir
AVAILABLE_SPACE_KB=$(df -k "$SCRIPT_DIR" | awk 'NR==2 {print $4}')
if [ "$AVAILABLE_SPACE_KB" -lt "$REQUIRED_SPACE_KB" ]; then
    echo "Error: At least 6 GB of free disk space is required. Available: $((AVAILABLE_SPACE_KB / 1024)) MB." >&2
    exit 1
fi

mkdir -p "$MODEL_DIR"

TARGET_MODEL_PATH="${MODEL_DIR}/${MODEL_NAME}.litertlm"
if [ -f "$TARGET_MODEL_PATH" ] || [ -d "${MODEL_DIR}/${MODEL_NAME}" ]; then
    echo "Model already exists at ${MODEL_DIR}. Skipping download."
    exit 0
fi

echo "Importing model from Hugging Face: ${HF_REPO}..."
LITERT_BIN="litert-lm"
if [ -x "${SCRIPT_DIR}/venv/bin/litert-lm" ]; then
    LITERT_BIN="${SCRIPT_DIR}/venv/bin/litert-lm"
fi

"$LITERT_BIN" import \
    --from-huggingface-repo "$HF_REPO" \
    --output-dir "$MODEL_DIR"

echo "=== Model download complete ==="
