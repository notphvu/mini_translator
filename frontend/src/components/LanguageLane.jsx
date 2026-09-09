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

export default function LanguageLane({
  laneNumber,
  languages,
  selectedIndex,
  isSelected,
  isRecording,
  children,
}) {
  const itemHeight = 48; // Matches .revolver-window height in style.css
  const translateY = -selectedIndex * itemHeight;

  return (
    <div
      className={`lane ${isSelected ? 'selected' : ''} ${isRecording ? 'recording' : ''}`}
      id={`lane-${laneNumber}`}
    >
      <div className="lane-header">
        <span>LANE {laneNumber}</span>
        <span className="lane-badge">{isRecording ? 'REC' : 'STANDBY'}</span>
      </div>

      <div className="revolver-window">
        <div
          className="revolver-track"
          style={{ transform: `translateY(${translateY}px)` }}
        >
          {languages.map((lang, idx) => (
            <div
              key={lang.code}
              className={`revolver-item ${idx === selectedIndex ? 'active' : ''}`}
            >
              {lang.name}
            </div>
          ))}
        </div>
      </div>

      {children}
    </div>
  );
}
