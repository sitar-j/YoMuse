// YoMuse background service worker (Manifest V3)
// All engine calls run here, not in the page: the page context is subject to
// the engine's CORS behaviour, the service worker with host_permissions is not.
// Synthesis takes a per-side voice profile ({ engineUrl, speakerId, speed,
// volume, pause }) from the content script — loudness and pacing differ per
// engine, so every playback setting is per side. Only pitch / intonation
// (not exposed in the popup) remain shared defaults read from storage here.
'use strict';

// Context guard: when the extension is reloaded or updated, this
// service worker is replaced; a handler still running from the old
// copy must not touch chrome.* APIs with a dead context (callers
// then see "Extension context invalidated"). Check before acting
// and fail quietly — the new worker takes over from there.
function bgAlive() {
  try {
    return !!(chrome.runtime && chrome.runtime.id);
  } catch (e) {
    return false;
  }
}

const GLOBAL_DEFAULTS = {
  pitch: 0,
  intonation: 1.0,
  engineUrl: 'http://127.0.0.1:50021',
};

async function synthesize(text, voice) {
  const g = { ...GLOBAL_DEFAULTS, ...(await chrome.storage.sync.get(GLOBAL_DEFAULTS)) };
  const v = voice || {};
  const engineUrl = v.engineUrl || g.engineUrl;
  const speakerId = v.speakerId ?? 3;
  const speed = v.speed ?? 1.0;
  const volume = v.volume ?? 1.0;
  const pause = v.pause ?? 0.1;
  const base = engineUrl.replace(/\/$/, '');
  const q = await fetch(
    `${base}/audio_query?text=${encodeURIComponent(text)}&speaker=${speakerId}`,
    { method: 'POST' }
  );
  if (!q.ok) throw new Error(`audio_query failed: ${q.status}`);
  const query = await q.json();
  query.speedScale = speed;
  query.pitchScale = g.pitch;
  query.intonationScale = g.intonation;
  query.volumeScale = volume;
  // Trim the silence each synthesized chunk carries at both ends; the
  // trailing part doubles as the between-sentence pause the user can tune.
  query.prePhonemeLength = 0.03;
  query.postPhonemeLength = pause;
  const s = await fetch(`${base}/synthesis?speaker=${speakerId}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(query),
  });
  if (!s.ok) throw new Error(`synthesis failed: ${s.status}`);
  const buf = await s.arrayBuffer();
  // WAV -> base64 data URL so the content script can play it with <audio>.
  let binary = '';
  const bytes = new Uint8Array(buf);
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  return 'data:audio/wav;base64,' + btoa(binary);
}

async function synthesizeOpenAI(text, voice) {
  // OpenAI-compatible POST /v1/audio/speech (OpenAI itself, Kokoro-FastAPI
  // and other local servers). No speaker list endpoint exists, so model and
  // voice are free-text settings. The API has no volume parameter: the
  // content script applies volume at playback time instead.
  const v = voice || {};
  const base = (v.openaiUrl || 'http://127.0.0.1:8880/v1').replace(/\/$/, '');
  const headers = { 'Content-Type': 'application/json' };
  if (v.openaiKey) headers.Authorization = `Bearer ${v.openaiKey}`;
  const r = await fetch(`${base}/audio/speech`, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      model: v.openaiModel || 'kokoro',
      input: text,
      voice: v.openaiVoice || 'af_sarah',
      response_format: 'mp3',
      speed: v.speed ?? 1.0,
    }),
  });
  if (!r.ok) throw new Error(`audio/speech failed: ${r.status}`);
  const buf = await r.arrayBuffer();
  let binary = '';
  const bytes = new Uint8Array(buf);
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  return 'data:audio/mpeg;base64,' + btoa(binary);
}

async function fetchSpeakers(engineUrl) {
  const g = { ...GLOBAL_DEFAULTS, ...(await chrome.storage.sync.get(GLOBAL_DEFAULTS)) };
  const base = (engineUrl || g.engineUrl).replace(/\/$/, '');
  const r = await fetch(`${base}/speakers`);
  if (!r.ok) throw new Error(`speakers failed: ${r.status}`);
  return r.json();
}

chrome.commands.onCommand.addListener(async (command) => {
  if (!bgAlive()) return;
  if (command !== 'stop-reading') return;
  const tabs = await chrome.tabs.query({ url: 'https://muse.ai/*' });
  for (const t of tabs) {
    if (t.id) chrome.tabs.sendMessage(t.id, { type: 'stop' }).catch(() => {});
  }
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!bgAlive()) return false;
  if (msg?.type === 'synthesize') {
    const fn = msg.voice?.engineType === 'openai' ? synthesizeOpenAI : synthesize;
    fn(msg.text, msg.voice)
      .then((audioUrl) => sendResponse({ ok: true, audioUrl }))
      .catch((e) => sendResponse({ ok: false, error: String(e) }));
    return true; // async response
  }
  if (msg?.type === 'app-fetch') {
    fetch(msg.url, msg.options || {})
      .then(async (r) => sendResponse({ ok: r.ok, status: r.status,
        text: await r.text() }))
      .catch((e) => sendResponse({ ok: false, error: String(e) }));
    return true;
  }
  if (msg?.type === 'speakers') {
    fetchSpeakers(msg.engineUrl)
      .then((speakers) => sendResponse({ ok: true, speakers }))
      .catch((e) => sendResponse({ ok: false, error: String(e) }));
    return true;
  }
  return false;
});
