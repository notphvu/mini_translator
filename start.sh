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
export PYTHONUNBUFFERED=1

PROD_MODE=0
for arg in "$@"; do
    if [ "$arg" == "--prod" ] || [ "$arg" = "-p" ]; then
        PROD_MODE=1
    fi
done

echo "=== Starting Gemma Translator (Production: ${PROD_MODE}) ==="

# 1. Kill existing processes on ports 9379, 3000, 5173
echo "Cleaning up any processes on ports 9379, 3000, 5173..."
for port in 9379 3000 5173; do
    fuser -k "${port}/tcp" 2>/dev/null || true
done

CHILD_PIDS=()

cleanup() {
    echo -e "\n=== Shutting down Gemma Translator processes ==="
    for pid in "${CHILD_PIDS[@]}"; do
        if kill -0 "$pid" 2>/dev/null; then
            echo "Terminating PID $pid..."
            kill -TERM "$pid" 2>/dev/null || true
        fi
    done
    wait 2>/dev/null || true
    echo "=== All processes stopped ==="
}
trap cleanup EXIT TERM INT

# Activate venv if available
PYTHON_CMD="python3"
LITERT_CMD="litert-lm"
if [ -d "${SCRIPT_DIR}/venv" ]; then
    PYTHON_CMD="${SCRIPT_DIR}/venv/bin/python"
    LITERT_CMD="${SCRIPT_DIR}/venv/bin/litert-lm"
fi

# 2. Start litert-lm serve in background
MODEL_PATH="${HOME}/.litert-lm/models/gemma4-e2b/model.litertlm"
if [ ! -f "$MODEL_PATH" ]; then
    MODEL_PATH="${SCRIPT_DIR}/models/gemma4-e2b.litertlm"
fi
if [ ! -f "$MODEL_PATH" ]; then
    # Look for any .litertlm file in models
    FOUND_MODEL=$(find "${SCRIPT_DIR}/models" -name "*.litertlm" 2>/dev/null | head -n 1 || true)
    if [ -n "$FOUND_MODEL" ]; then
        MODEL_PATH="$FOUND_MODEL"
    fi
fi

if command -v "$LITERT_CMD" >/dev/null 2>&1; then
    echo "Starting LiteRT-LM server on port 9379 with model: ${MODEL_PATH}..."
    "$LITERT_CMD" serve \
        --port 9379 &
    CHILD_PIDS+=($!)
else
    echo "Warning: litert-lm binary not found at '${LITERT_CMD}'. Skipping litert-lm server launch."
fi

# 3. Wait up to 60s for port 9379 to become available
echo "Waiting for LiteRT-LM on port 9379 (up to 60s)..."
for i in {1..60}; do
    if nc -z localhost 9379 2>/dev/null || timeout 1 bash -c 'cat < /dev/null > /dev/tcp/localhost/9379' 2>/dev/null; then
        echo "LiteRT-LM is online on port 9379."
        break
    fi
    sleep 1
    if [ "$i" -eq 60 ]; then
        echo "Warning: Timeout waiting for LiteRT-LM on port 9379. Continuing..."
    fi
done

# 4. Start backend/server.py on port 3000
echo "Starting backend server on port 3000..."
"$PYTHON_CMD" "${SCRIPT_DIR}/backend/server.py" &
CHILD_PIDS+=($!)

# Wait up to 10s for port 3000
for i in {1..10}; do
    if timeout 1 bash -c 'cat < /dev/null > /dev/tcp/localhost/3000' 2>/dev/null; then
        echo "Backend server is online on port 3000."
        break
    fi
    sleep 1
done

# 5. Dev vs Production mode
if [ "$PROD_MODE" -eq 1 ]; then
    echo "Production mode active. Backend will serve static assets from frontend/dist."
else
    if [ -d "${SCRIPT_DIR}/frontend" ]; then
        echo "Development mode active. Starting Vite dev server in frontend/..."
        (cd "${SCRIPT_DIR}/frontend" && npm run dev) &
        CHILD_PIDS+=($!)
    fi
fi

# Keep script running and waiting for signals
wait
