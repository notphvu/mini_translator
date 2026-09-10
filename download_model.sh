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

# Change to script directory
cd "$(dirname "$0")"

# Activate virtual environment
if [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
else
    echo "Virtual environment not found. Please run ./setup.sh first."
    exit 1
fi


MODEL_FILE="gemma-4-E2B-it.litertlm"
MODEL_NAME="gemma4-e2b"
HF_REPO="litert-community/gemma-4-E2B-it-litert-lm"
REQUIRED_SPACE_KB=$((6 * 1024 * 1024)) # 6 GB in KB

echo "=== Gemma 4 E2B Model Downloader ==="

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Check disk space in script dir
AVAILABLE_SPACE_KB=$(df -k "$SCRIPT_DIR" | awk 'NR==2 {print $4}')
if [ "$AVAILABLE_SPACE_KB" -lt "$REQUIRED_SPACE_KB" ]; then
    echo "Error: At least 6 GB of free disk space is required. Available: $((AVAILABLE_SPACE_KB / 1024)) MB." >&2
    exit 1
fi

echo "Checking if model '$MODEL_NAME' is already imported into litert-lm..."

# Exact match on the ID column (a plain substring grep would also match
# similarly-named models such as "gemma4-e2b-old").
if litert-lm list 2>/dev/null | awk -v m="$MODEL_NAME" '$1 == m { found = 1 } END { exit !found }'; then
    echo "Model '$MODEL_NAME' is already imported and ready to use!"
    exit 0
fi

echo "Importing model from Hugging Face: ${HF_REPO}..."

litert-lm import --from-huggingface-repo "$HF_REPO" "$MODEL_FILE" "$MODEL_NAME"

echo "========================================="
echo "Model download and import complete!"
echo "You can now start the server with ./start.sh"
echo "========================================="

