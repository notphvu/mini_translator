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
CURRENT_USER="${SUDO_USER:-$USER}"

echo "=== Gemma Translator: Raspberry Pi 4 Deployment ==="

if [ "$EUID" -ne 0 ]; then
    echo "This script must be run with sudo privileges (e.g. sudo ./deploy-pi.sh)."
    exit 1
fi

# 1. Add 1 GB Swap File as safety net for RAM spikes
echo "Configuring 1 GB swap file..."
SWAPFILE="/swapfile_gemma"
if [ ! -f "$SWAPFILE" ]; then
    fallocate -l 1G "$SWAPFILE" || dd if=/dev/zero of="$SWAPFILE" bs=1M count=1024
    chmod 600 "$SWAPFILE"
    mkswap "$SWAPFILE"
    swapon "$SWAPFILE"
    if ! grep -q "$SWAPFILE" /etc/fstab; then
        echo "$SWAPFILE none swap sw 0 0" >> /etc/fstab
    fi
    echo "1 GB swap enabled."
else
    echo "Swap file already exists."
fi

# 2. Install system dependencies & lightweight kiosk browser (epiphany / surf)
echo "Installing system packages..."
apt-get update
apt-get install -y \
    alsa-utils \
    pulseaudio-utils \
    pipewire \
    python3-venv \
    python3-pip \
    curl \
    git \
    epiphany-browser \
    unclutter \
    xdotool

# Ensure Node.js 18+ is installed
if ! command -v node >/dev/null 2>&1 || [ "$(node -v | cut -d. -f1 | tr -d 'v')" -lt 18 ]; then
    echo "Installing Node.js 20 LTS..."
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
    apt-get install -y nodejs
fi

# 3. Run Python environment setup
echo "Running Python setup..."
sudo -u "$CURRENT_USER" bash "${SCRIPT_DIR}/setup.sh"

# 4. Build Frontend
echo "Building frontend dist..."
if [ -d "${SCRIPT_DIR}/frontend" ]; then
    cd "${SCRIPT_DIR}/frontend"
    sudo -u "$CURRENT_USER" npm install
    sudo -u "$CURRENT_USER" npm run build
    cd "$SCRIPT_DIR"
fi

# 5. Fetch Gemma model
echo "Checking / downloading Gemma model..."
sudo -u "$CURRENT_USER" bash "${SCRIPT_DIR}/download_model.sh" || echo "Model download step finished with notice."

# 6. Install Systemd Service
echo "Installing systemd service..."
SERVICE_SRC="${SCRIPT_DIR}/deploy/gemma-translator.service"
SERVICE_DST="/etc/systemd/system/gemma-translator.service"

sed -e "s|User=pi|User=${CURRENT_USER}|g" \
    -e "s|/home/pi/mini_translator|${SCRIPT_DIR}|g" \
    "$SERVICE_SRC" > "$SERVICE_DST"

systemctl daemon-reload
systemctl enable gemma-translator.service
systemctl restart gemma-translator.service || true

# 7. Configure LXDE autostart for Epiphany kiosk mode
echo "Configuring kiosk browser autostart..."
AUTOSTART_DIR="/home/${CURRENT_USER}/.config/lxsession/LXDE-pi"
mkdir -p "$AUTOSTART_DIR"
AUTOSTART_FILE="${AUTOSTART_DIR}/autostart"

if [ ! -f "$AUTOSTART_FILE" ]; then
    touch "$AUTOSTART_FILE"
fi

if ! grep -q "epiphany" "$AUTOSTART_FILE"; then
    cat <<EOF >> "$AUTOSTART_FILE"
@xset s off
@xset -dpms
@xset s noblank
@unclutter -idle 0.1 -root
@epiphany --application-mode --profile=/tmp/epiphany-kiosk http://localhost:3000
EOF
fi

echo "=== Deployment complete! ==="
echo "The Gemma Translator kiosk service is configured to start on boot."
