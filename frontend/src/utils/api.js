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

/**
 * Normalizes an API base URL ensuring it ends with /v1 without double slashes.
 */
export function getNormalizedBaseUrl(url) {
  if (!url) return 'http://localhost:9379/v1';
  let clean = url.trim().replace(/\/+$/, '');
  if (!clean.endsWith('/v1')) {
    clean += '/v1';
  }
  return clean;
}

/**
 * Tests connection to the LLM server by requesting /v1/models.
 */
export async function testConnectionAPI(baseUrl, useProxy = true, apiKey = '') {
  const normUrl = getNormalizedBaseUrl(baseUrl);
  const targetUrl = `${normUrl}/models`;

  const requestUrl = useProxy ? `/proxy?url=${encodeURIComponent(targetUrl)}` : targetUrl;
  const headers = {};
  if (apiKey) {
    headers['Authorization'] = `Bearer ${apiKey}`;
  }

  const response = await fetch(requestUrl, { method: 'GET', headers });
  if (!response.ok) {
    throw new Error(`HTTP error ${response.status}`);
  }
  return await response.json();
}

/**
 * Sends base64 Float32 audio to /api/stt for transcription.
 */
export async function transcribeAudio(base64Data, langCode) {
  const response = await fetch('/api/stt', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      audio_base64: base64Data,
      language: langCode,
    }),
  });

  if (!response.ok) {
    const errData = await response.json().catch(() => ({}));
    throw new Error(errData.error || `STT request failed with status ${response.status}`);
  }
  const data = await response.json();
  return data.text || '';
}

/**
 * Sends translation chat-completion request through /proxy.
 */
export async function translateText(text, config) {
  const {
    sourceLangName,
    targetLangName,
    baseUrl = 'http://localhost:9379',
    model = 'gemma4-e2b',
    apiKey = '',
    useProxy = true,
  } = config;

  const systemPrompt = `You are a high-performance translator. Your task is to translate text from ${sourceLangName} into ${targetLangName}.
You MUST format your response as a valid JSON object matching this structure:
{
  "translation": "High-quality, natural translation into ${targetLangName}"
}
For Vietnamese, always ensure full standard diacritics, proper tone marks, and natural punctuation.
Do NOT return anything else except this JSON object.`;

  const payload = {
    model: model,
    messages: [
      { role: 'system', content: systemPrompt },
      { role: 'user', content: text },
    ],
    temperature: 0.1,
  };

  const normUrl = getNormalizedBaseUrl(baseUrl);
  const targetUrl = `${normUrl}/chat/completions`;
  const requestUrl = useProxy ? `/proxy?url=${encodeURIComponent(targetUrl)}` : targetUrl;

  const headers = { 'Content-Type': 'application/json' };
  if (apiKey) {
    headers['Authorization'] = `Bearer ${apiKey}`;
  }

  const response = await fetch(requestUrl, {
    method: 'POST',
    headers,
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const errText = await response.text();
    throw new Error(`Translation error ${response.status}: ${errText}`);
  }

  const data = await response.json();
  const rawContent = data.choices?.[0]?.message?.content || '';

  // Parse JSON response, stripping markdown fences if present
  let cleanJson = rawContent.trim();
  if (cleanJson.startsWith('```')) {
    cleanJson = cleanJson.replace(/^```(?:json)?\s*/i, '').replace(/```\s*$/, '').trim();
  }

  try {
    const parsed = JSON.parse(cleanJson);
    if (parsed && parsed.translation) {
      return parsed.translation;
    }
  } catch {
    // Fall back to raw text if JSON parsing fails
  }

  return rawContent.trim() || text;
}

/**
 * Word-safe text chunking for TTS synthesis.
 */
export function splitTextIntoSpeechChunks(text, limit = 180) {
  if (!text || text.length <= limit) {
    return [text];
  }

  const words = text.split(/\s+/);
  const chunks = [];
  let currentChunk = '';

  for (const word of words) {
    if (!currentChunk) {
      currentChunk = word;
    } else if (currentChunk.length + word.length + 1 <= limit) {
      currentChunk += ' ' + word;
    } else {
      chunks.push(currentChunk);
      currentChunk = word;
    }
  }
  if (currentChunk) {
    chunks.push(currentChunk);
  }
  return chunks;
}
