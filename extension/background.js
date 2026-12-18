// YoMuse background service worker (Manifest V3)
// All engine calls run here, not in the page: the page context is subject to
// the engine's CORS behaviour, the service worker with host_permissions is not.
// Synthesis takes a per-side voice profile ({ engineUrl, speakerId, speed,
// volume, pause }) from the content script — loudness and pacing differ per
// engine, so every playback setting is per side. Only pitch / intonation
// (not exposed in the popup) remain shared defaults read from storage here.
'use strict';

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
  if (command !== 'stop-reading') return;
  const tabs = await chrome.tabs.query({ url: 'https://muse.ai/*' });
  for (const t of tabs) {
    if (t.id) chrome.tabs.sendMessage(t.id, { type: 'stop' }).catch(() => {});
  }
});

// ---- YoMuse Home one-liner monitor (ひとこと監視モニター) ----
// When the app says the monitor is enabled for the registered
// one-liner chat, keep a minimized window open on that chat so its
// content script can forward new marker posts; reload it about every
// 30 minutes so posts made while nobody watched still arrive. When
// disabled, do nothing (never close a window the user may be using).
// The app is the source of truth: poll its settings endpoint on the
// alarm as well, because no content script may be alive to relay it.
const MONITOR_ALARM = 'yomuse-lines-monitor';
const MONITOR_PERIOD_MIN = 30;

async function fetchLinesSync() {
  try {
    const stored = await chrome.storage.local.get('linesSync');
    let cached = stored.linesSync || null;
    try {
      const s = await chrome.storage.sync.get(
        { avatarUrl: 'http://127.0.0.1:8931/state' });
      let origin = 'http://127.0.0.1:8931';
      try { origin = new URL(s.avatarUrl).origin; } catch (e) { /* default */ }
      const r = await fetch(origin + '/extension-settings');
      if (r.ok) {
        const data = await r.json();
        const ls = data.lines_sync || {};
        cached = { chatId: ls.chat_id || '',
                   monitorEnabled: !!ls.monitor_enabled,
                   url: ls.url || '' };
        await chrome.storage.local.set({ linesSync: cached });
      }
    } catch (e) { /* app not running: fall back to the cached value */ }
    return cached;
  } catch (e) {
    return null;
  }
}

async function ensureLinesMonitor(reload) {
  const ls = await fetchLinesSync();
  if (!ls || !ls.monitorEnabled || !ls.url) return;
  const tabs = await chrome.tabs.query({});
  const tab = tabs.find((t) => t.url === ls.url);
  if (!tab) {
    await chrome.windows.create(
      { url: ls.url, state: 'minimized', focused: false });
  } else if (reload && tab.id) {
    chrome.tabs.reload(tab.id).catch(() => {});
  }
}

function armMonitorAlarm() {
  chrome.alarms.create(MONITOR_ALARM, { periodInMinutes: MONITOR_PERIOD_MIN });
}

chrome.runtime.onInstalled.addListener(armMonitorAlarm);
chrome.runtime.onStartup.addListener(() => {
  armMonitorAlarm();
  ensureLinesMonitor(false);
});
chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === MONITOR_ALARM) ensureLinesMonitor(true);
});
chrome.runtime.onMessage.addListener((msg) => {
  if (msg?.type === 'lines-monitor' && msg.linesSync) {
    chrome.storage.local.set({ linesSync: msg.linesSync })
      .then(() => ensureLinesMonitor(false))
      .catch(() => {});
  }
  return false;
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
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
