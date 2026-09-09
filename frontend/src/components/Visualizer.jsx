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

import React, { useRef, useEffect, useState } from 'react';

export default function Visualizer({ analyser, isRecording, barsCount = 32 }) {
  const canvasRef = useRef(null);
  const [recordSeconds, setRecordSeconds] = useState(0);

  // Timer counter during recording
  useEffect(() => {
    let timer = null;
    if (isRecording) {
      setRecordSeconds(0);
      timer = setInterval(() => {
        setRecordSeconds((sec) => sec + 0.1);
      }, 100);
    } else {
      setRecordSeconds(0);
    }
    return () => {
      if (timer) clearInterval(timer);
    };
  }, [isRecording]);

  // Audio frequency rendering animation loop
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    let animId = null;

    const bufferLength = analyser ? analyser.frequencyBinCount : 128;
    const dataArray = new Uint8Array(bufferLength);

    const render = () => {
      animId = requestAnimationFrame(render);

      const width = canvas.width;
      const height = canvas.height;
      ctx.clearRect(0, 0, width, height);

      if (analyser && isRecording) {
        analyser.getByteFrequencyData(dataArray);
      } else {
        dataArray.fill(0);
      }

      const barWidth = width / barsCount;
      const step = Math.max(1, Math.floor(bufferLength / barsCount));

      for (let i = 0; i < barsCount; i++) {
        const val = dataArray[i * step] || 0;
        const percent = val / 255;
        const barHeight = Math.max(2, percent * height);
        const x = i * barWidth;
        const y = height - barHeight;

        ctx.fillStyle = '#000000';
        ctx.fillRect(x + 1, y, Math.max(1, barWidth - 2), barHeight);
      }
    };

    render();

    return () => {
      if (animId) cancelAnimationFrame(animId);
    };
  }, [analyser, isRecording, barsCount]);

  return (
    <div className="visualizer-container">
      <canvas
        ref={canvasRef}
        className="visualizer-canvas"
        width={210}
        height={54}
      />
      {isRecording && (
        <div className="visualizer-timer">{recordSeconds.toFixed(1)}s</div>
      )}
    </div>
  );
}
