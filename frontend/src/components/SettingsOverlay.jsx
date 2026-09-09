// Copyright 2026 Google LLC
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

import React from 'react';

const PRESET_THEMES = [
  { name: 'Orange', color: '#ffa500' },
  { name: 'Red', color: '#ff3b30' },
  { name: 'White', color: '#ffffff' },
  { name: 'Yellow', color: '#ffd60a' },
  { name: 'Blue', color: '#0a84ff' },
  { name: 'Green', color: '#30d158' },
];

export default function SettingsOverlay({
  isOpen,
  onClose,
  config,
  onChangeConfig,
}) {
  const handleVolume = async (action) => {
    try {
      await fetch('/api/volume', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, delta: 5 }),
      });
    } catch (err) {
      console.error('Failed to change volume:', err);
    }
  };

  return (
    <div className={`settings-overlay ${isOpen ? 'open' : ''}`}>
      <div className="settings-header">
        <span>CONFIGURATION</span>
        <button className="close-btn" onClick={onClose} id="close-settings-btn">
          [X] CLOSE
        </button>
      </div>

      <div className="settings-row">
        <label>System Volume</label>
        <div className="vol-buttons">
          <button className="vol-btn" onClick={() => handleVolume('down')}>
            - VOL
          </button>
          <button className="vol-btn" onClick={() => handleVolume('up')}>
            + VOL
          </button>
        </div>
      </div>

      <div className="settings-row">
        <label>Theme Color</label>
        <div className="color-swatches">
          {PRESET_THEMES.map((t) => (
            <button
              key={t.name}
              className={`swatch-btn ${config.themeColor === t.color ? 'active' : ''}`}
              style={{ backgroundColor: t.color }}
              onClick={() => onChangeConfig('themeColor', t.color)}
              title={t.name}
            />
          ))}
        </div>
      </div>

      <div className="settings-row">
        <label>Keyboard Mode</label>
        <select
          value={config.keyboardMode}
          onChange={(e) => onChangeConfig('keyboardMode', e.target.value)}
        >
          <option value="Landscape">Landscape (Space: swap, Z: rec)</option>
          <option value="Vertical">Vertical (Z: lane 1, X: lane 2)</option>
        </select>
      </div>

      <div className="settings-row">
        <label>TTS Playback</label>
        <input
          type="checkbox"
          checked={config.ttsEnabled}
          onChange={(e) => onChangeConfig('ttsEnabled', e.target.checked)}
        />
      </div>

      <div className="settings-row">
        <label>Visualizer Bars ({config.visualizerBars})</label>
        <input
          type="range"
          min="8"
          max="128"
          step="8"
          value={config.visualizerBars}
          onChange={(e) => onChangeConfig('visualizerBars', Number(e.target.value))}
        />
      </div>

      <div className="settings-row">
        <label>API Endpoint</label>
        <input
          type="text"
          value={config.endpointUrl}
          onChange={(e) => onChangeConfig('endpointUrl', e.target.value)}
        />
      </div>

      <div className="settings-row">
        <label>Model Name</label>
        <input
          type="text"
          value={config.modelName}
          onChange={(e) => onChangeConfig('modelName', e.target.value)}
        />
      </div>

      <div className="settings-row">
        <label>API Key</label>
        <input
          type="text"
          placeholder="Optional"
          value={config.apiKey}
          onChange={(e) => onChangeConfig('apiKey', e.target.value)}
        />
      </div>
    </div>
  );
}
