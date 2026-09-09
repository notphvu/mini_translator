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

export default function ResponseDrawer({
  transcription,
  translation,
  meta,
  onReplayTTS,
}) {
  return (
    <div className="response-drawer">
      {transcription && (
        <div className="chat-bubble left">
          <div className="bubble-label">Input</div>
          <div>{transcription}</div>
        </div>
      )}

      {translation && (
        <div
          className="chat-bubble right"
          onClick={onReplayTTS}
          title="Click to replay speech"
        >
          <div className="bubble-label">Translation (Tap to speak)</div>
          <div>{translation}</div>
          {meta && <div className="bubble-meta">{meta}</div>}
        </div>
      )}
    </div>
  );
}
