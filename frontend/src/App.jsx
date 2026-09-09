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

import React, { useState, useEffect } from 'react';
import TranslatorApp from './TranslatorApp';
import SettingsOverlay from './components/SettingsOverlay';
import { testConnectionAPI } from './utils/api';

const DEFAULT_CONFIG = {
  endpointUrl: 'http://localhost:9379',
  modelName: 'gemma4-e2b',
  apiKey: '',
  keyboardMode: 'Landscape', // 'Landscape' or 'Vertical'
  useProxy: true,
  ttsEnabled: true,
  visualizerBars: 32,
  themeColor: '#ffa500',
};

export default function App() {
  const [config, setConfig] = useState(() => {
    const savedMode = localStorage.getItem('keyboardMode');
    const savedTheme = localStorage.getItem('themeColor');
    return {
      ...DEFAULT_CONFIG,
      keyboardMode: savedMode || DEFAULT_CONFIG.keyboardMode,
      themeColor: savedTheme || DEFAULT_CONFIG.themeColor,
    };
  });

  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [apiOnline, setApiOnline] = useState(false);

  // Apply theme color to --bg-black CSS custom property
  useEffect(() => {
    document.documentElement.style.setProperty('--bg-black', config.themeColor);
    localStorage.setItem('themeColor', config.themeColor);
  }, [config.themeColor]);

  // Persist keyboard mode to localStorage
  useEffect(() => {
    localStorage.setItem('keyboardMode', config.keyboardMode);
  }, [config.keyboardMode]);

  // Test API connection on mount
  useEffect(() => {
    testConnectionAPI(config.endpointUrl, config.useProxy, config.apiKey)
      .then(() => setApiOnline(true))
      .catch(() => setApiOnline(false));
  }, [config.endpointUrl, config.useProxy, config.apiKey]);

  const handleChangeConfig = (key, value) => {
    setConfig((prev) => ({ ...prev, [key]: value }));
  };

  return (
    <div className="translator-envelope">
      <div className="top-bar">
        <div className="top-bar-title">
          <span>GEMMA TRANSLATOR</span>
          <span style={{ fontSize: 9, opacity: 0.7 }}>
            [{apiOnline ? 'LLM ONLINE' : 'LLM OFFLINE'}]
          </span>
        </div>
        <button
          className="gear-button"
          onClick={() => setIsSettingsOpen(true)}
          id="open-settings-btn"
        >
          [CONFIG]
        </button>
      </div>

      <TranslatorApp config={config} />

      <SettingsOverlay
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        config={config}
        onChangeConfig={handleChangeConfig}
      />
    </div>
  );
}
