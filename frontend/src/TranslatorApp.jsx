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

import React, { useState, useEffect, useRef, useCallback } from 'react';
import LanguageLane from './components/LanguageLane';
import Visualizer from './components/Visualizer';
import ResponseDrawer from './components/ResponseDrawer';
import { useAudioRecorder } from './hooks/useAudioRecorder';
import { transcribeAudio, translateText, splitTextIntoSpeechChunks } from './utils/api';
import { playPing, playSwitch, playLanguageChange } from './utils/audio-blip';

export const AVAILABLE_LANGUAGES = [
  { code: 'en', name: 'English' },
  { code: 'vi', name: 'Vietnamese' },
  { code: 'ar', name: 'Arabic' },
  { code: 'es', name: 'Spanish' },
  { code: 'ja', name: 'Japanese' },
  { code: 'ko', name: 'Korean' },
  { code: 'zh', name: 'Chinese' },
];

export default function TranslatorApp({ config }) {
  // Lane 1 & Lane 2 language indices
  const [lane1LangIdx, setLane1LangIdx] = useState(0); // English
  const [lane2LangIdx, setLane2LangIdx] = useState(1); // Vietnamese

  // Landscape mode active lane: 1 or 2
  const [activeLane, setActiveLane] = useState(1);

  // Active recording lane: null, 1, or 2
  const [recordingLane, setRecordingLane] = useState(null);

  // Per-lane transcript and translation state
  const [lane1State, setLane1State] = useState({
    transcription: '',
    translation: '',
    meta: '',
  });
  const [lane2State, setLane2State] = useState({
    transcription: '',
    translation: '',
    meta: '',
  });

  const { isRecording, analyser, startRecording, stopRecording } = useAudioRecorder();

  // TTS audio playback queue reference
  const currentAudioRef = useRef(null);
  const ttsQueueRef = useRef([]);

  const stopSpeaking = useCallback(() => {
    ttsQueueRef.current = [];
    if (currentAudioRef.current) {
      currentAudioRef.current.pause();
      currentAudioRef.current.src = '';
      currentAudioRef.current = null;
    }
  }, []);

  const playTTSChunk = useCallback((chunks, langCode) => {
    if (!chunks || chunks.length === 0) return;
    const [first, ...rest] = chunks;
    ttsQueueRef.current = rest;

    const url = `/api/tts?text=${encodeURIComponent(first)}&lang=${encodeURIComponent(langCode)}`;
    const audio = new Audio(url);
    currentAudioRef.current = audio;

    audio.onended = () => {
      if (ttsQueueRef.current.length > 0) {
        playTTSChunk(ttsQueueRef.current, langCode);
      } else {
        currentAudioRef.current = null;
      }
    };

    audio.onerror = (e) => {
      console.error('Audio playback error:', e);
      if (ttsQueueRef.current.length > 0) {
        playTTSChunk(ttsQueueRef.current, langCode);
      } else {
        currentAudioRef.current = null;
      }
    };

    audio.play().catch((err) => console.warn('Audio play was interrupted:', err));
  }, []);

  const playTTS = useCallback((text, langCode) => {
    if (!config.ttsEnabled || !text) return;
    stopSpeaking();
    const chunks = splitTextIntoSpeechChunks(text, 180);
    playTTSChunk(chunks, langCode);
  }, [config.ttsEnabled, stopSpeaking, playTTSChunk]);

  // Language rotation skipping other lane's language
  const rotateLanguage = useCallback((laneNum, direction = 1) => {
    playLanguageChange();
    const total = AVAILABLE_LANGUAGES.length;

    if (laneNum === 1) {
      setLane1LangIdx((prev) => {
        let next = (prev + direction + total) % total;
        if (next === lane2LangIdx) {
          next = (next + direction + total) % total;
        }
        return next;
      });
    } else {
      setLane2LangIdx((prev) => {
        let next = (prev + direction + total) % total;
        if (next === lane1LangIdx) {
          next = (next + direction + total) % total;
        }
        return next;
      });
    }
  }, [lane1LangIdx, lane2LangIdx]);

  // Process translation pipeline after recording finishes
  const processTranslation = useCallback(async (sourceLane, base64Audio) => {
    if (!base64Audio) {
      if (sourceLane === 1) {
        setLane1State((s) => ({ ...s, transcription: '(No speech detected)' }));
      } else {
        setLane2State((s) => ({ ...s, transcription: '(No speech detected)' }));
      }
      return;
    }

    const srcLang = sourceLane === 1 ? AVAILABLE_LANGUAGES[lane1LangIdx] : AVAILABLE_LANGUAGES[lane2LangIdx];
    const tgtLang = sourceLane === 1 ? AVAILABLE_LANGUAGES[lane2LangIdx] : AVAILABLE_LANGUAGES[lane1LangIdx];
    const startTime = performance.now();

    try {
      // 1. STT Transcription
      const transcript = await transcribeAudio(base64Audio, srcLang.code);
      if (!transcript) {
        if (sourceLane === 1) {
          setLane1State((s) => ({ ...s, transcription: '(No speech detected)' }));
        } else {
          setLane2State((s) => ({ ...s, transcription: '(No speech detected)' }));
        }
        return;
      }

      if (sourceLane === 1) {
        setLane1State((s) => ({ ...s, transcription: transcript, translation: 'Translating...' }));
      } else {
        setLane2State((s) => ({ ...s, transcription: transcript, translation: 'Translating...' }));
      }

      // 2. LLM Translation
      const translated = await translateText(transcript, {
        sourceLangName: srcLang.name,
        targetLangName: tgtLang.name,
        baseUrl: config.endpointUrl,
        model: config.modelName,
        apiKey: config.apiKey,
        useProxy: config.useProxy,
      });

      const elapsedMs = Math.round(performance.now() - startTime);
      const meta = `${elapsedMs}ms | ${tgtLang.code.toUpperCase()}`;

      if (sourceLane === 1) {
        setLane1State({ transcription: transcript, translation: translated, meta });
      } else {
        setLane2State({ transcription: transcript, translation: translated, meta });
      }

      // 3. TTS Playback
      playTTS(translated, tgtLang.code);
    } catch (err) {
      console.error('Translation pipeline error:', err);
      const errText = `Error: ${err.message}`;
      if (sourceLane === 1) {
        setLane1State((s) => ({ ...s, translation: errText }));
      } else {
        setLane2State((s) => ({ ...s, translation: errText }));
      }
    }
  }, [lane1LangIdx, lane2LangIdx, config, playTTS]);

  // Handle push-to-talk press
  const handleStartRecording = useCallback(async (laneNum) => {
    if (isRecording) return;
    stopSpeaking();
    setRecordingLane(laneNum);
    try {
      await startRecording();
    } catch (err) {
      console.error('Error starting recording:', err);
      setRecordingLane(null);
      const errText = `Mic Error: ${err.message}`;
      if (laneNum === 1) {
        setLane1State((s) => ({ ...s, translation: errText }));
      } else {
        setLane2State((s) => ({ ...s, translation: errText }));
      }
    }
  }, [isRecording, stopSpeaking, startRecording]);

  // Handle push-to-talk release
  const handleStopRecording = useCallback(async () => {
    if (!isRecording || recordingLane === null) return;
    const lane = recordingLane;
    setRecordingLane(null);
    playPing();
    const base64Audio = await stopRecording();
    processTranslation(lane, base64Audio);
  }, [isRecording, recordingLane, stopRecording, processTranslation]);

  // Keyboard navigation & push-to-talk listeners
  const keysDownRef = useRef(new Set());

  useEffect(() => {
    const handleKeyDown = (e) => {
      // Ignore when focused in inputs
      const tag = e.target.tagName.toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;

      const code = e.code;
      if (keysDownRef.current.has(code)) return;
      keysDownRef.current.add(code);

      if (config.keyboardMode === 'Landscape') {
        if (code === 'Space') {
          e.preventDefault();
          playSwitch();
          setActiveLane((curr) => (curr === 1 ? 2 : 1));
        } else if (code === 'KeyZ') {
          e.preventDefault();
          handleStartRecording(activeLane);
        } else if (code === 'ArrowUp' || code === 'ArrowRight') {
          e.preventDefault();
          rotateLanguage(activeLane, 1);
        } else if (code === 'ArrowDown' || code === 'ArrowLeft') {
          e.preventDefault();
          rotateLanguage(activeLane, -1);
        }
      } else if (config.keyboardMode === 'Vertical') {
        if (code === 'KeyZ') {
          e.preventDefault();
          handleStartRecording(1);
        } else if (code === 'KeyX') {
          e.preventDefault();
          handleStartRecording(2);
        } else if (code === 'ArrowUp' || code === 'ArrowRight') {
          e.preventDefault();
          rotateLanguage(1, 1);
        } else if (code === 'ArrowDown' || code === 'ArrowLeft') {
          e.preventDefault();
          rotateLanguage(1, -1);
        } else if (code === 'Equal' || code === 'NumpadAdd') {
          e.preventDefault();
          rotateLanguage(2, 1);
        } else if (code === 'Minus' || code === 'NumpadSubtract') {
          e.preventDefault();
          rotateLanguage(2, -1);
        }
      }
    };

    const handleKeyUp = (e) => {
      const tag = e.target.tagName.toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;

      const code = e.code;
      keysDownRef.current.delete(code);

      if (config.keyboardMode === 'Landscape' && code === 'KeyZ') {
        handleStopRecording();
      } else if (config.keyboardMode === 'Vertical' && (code === 'KeyZ' || code === 'KeyX')) {
        handleStopRecording();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('keyup', handleKeyUp);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('keyup', handleKeyUp);
    };
  }, [config.keyboardMode, activeLane, rotateLanguage, handleStartRecording, handleStopRecording]);

  const targetLang1Code = AVAILABLE_LANGUAGES[lane2LangIdx].code;
  const targetLang2Code = AVAILABLE_LANGUAGES[lane1LangIdx].code;

  return (
    <div className="lanes-container">
      <LanguageLane
        laneNumber={1}
        languages={AVAILABLE_LANGUAGES}
        selectedIndex={lane1LangIdx}
        isSelected={config.keyboardMode === 'Landscape' && activeLane === 1}
        isRecording={recordingLane === 1}
      >
        <Visualizer
          analyser={recordingLane === 1 ? analyser : null}
          isRecording={recordingLane === 1}
          barsCount={config.visualizerBars}
        />
        <ResponseDrawer
          transcription={lane1State.transcription}
          translation={lane1State.translation}
          meta={lane1State.meta}
          onReplayTTS={() => playTTS(lane1State.translation, targetLang1Code)}
        />
      </LanguageLane>

      <LanguageLane
        laneNumber={2}
        languages={AVAILABLE_LANGUAGES}
        selectedIndex={lane2LangIdx}
        isSelected={config.keyboardMode === 'Landscape' && activeLane === 2}
        isRecording={recordingLane === 2}
      >
        <Visualizer
          analyser={recordingLane === 2 ? analyser : null}
          isRecording={recordingLane === 2}
          barsCount={config.visualizerBars}
        />
        <ResponseDrawer
          transcription={lane2State.transcription}
          translation={lane2State.translation}
          meta={lane2State.meta}
          onReplayTTS={() => playTTS(lane2State.translation, targetLang2Code)}
        />
      </LanguageLane>
    </div>
  );
}
