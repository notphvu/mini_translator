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

import { useState, useRef, useCallback } from 'react';
import { getMergedSamples, resample, float32ToBase64 } from '../utils/audioHelpers';

export function useAudioRecorder() {
  const [isRecording, setIsRecording] = useState(false);
  const [analyser, setAnalyser] = useState(null);

  const audioContextRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const processorRef = useRef(null);
  const recordedChunksRef = useRef([]);

  const startRecording = useCallback(async () => {
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error(
          'Microphone blocked: Browsers require HTTPS or localhost for audio access. (Insecure HTTP on non-localhost IP blocks mic).'
        );
      }
      recordedChunksRef.current = [];
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;

      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      const audioCtx = new AudioContextClass();
      audioContextRef.current = audioCtx;

      const source = audioCtx.createMediaStreamSource(stream);

      // Create analyser node with FFT size 256
      const analyserNode = audioCtx.createAnalyser();
      analyserNode.fftSize = 256;
      source.connect(analyserNode);
      setAnalyser(analyserNode);

      // Create ScriptProcessorNode for raw PCM float32 capture
      const processor = audioCtx.createScriptProcessor(4096, 1, 1);
      processorRef.current = processor;

      processor.onaudioprocess = (e) => {
        const inputData = e.inputBuffer.getChannelData(0);
        recordedChunksRef.current.push(new Float32Array(inputData));
      };

      source.connect(processor);
      processor.connect(audioCtx.destination);

      setIsRecording(true);
    } catch (err) {
      console.error('Failed to start recording:', err);
      throw err;
    }
  }, []);

  const stopRecording = useCallback(async () => {
    setIsRecording(false);

    if (processorRef.current) {
      processorRef.current.disconnect();
      processorRef.current.onaudioprocess = null;
    }

    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
    }

    const sourceRate = audioContextRef.current ? audioContextRef.current.sampleRate : 44100;
    if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
      await audioContextRef.current.close().catch(() => {});
    }

    // Merge captured PCM float32 chunks
    const merged = getMergedSamples(recordedChunksRef.current);
    if (merged.length === 0) {
      return '';
    }

    // Resample to 16 kHz as expected by Moonshine STT
    const resampled = resample(merged, sourceRate, 16000);

    // Convert float32 array buffer to base64 string
    const base64Audio = float32ToBase64(resampled);
    return base64Audio;
  }, []);

  return {
    isRecording,
    analyser,
    startRecording,
    stopRecording,
  };
}
