// YoMuse popup — settings (fully per-side voice) + test playback
// Each side picks an engine type: "api" (VOICEVOX-compatible local engine)
// or "webspeech" (browser built-in voices, no engine needed, multilingual).
'use strict';

const DEFAULTS = {
  enabled: true, // master on/off (shared with the in-page toggle button)
  engineType: 'api',
  engineUrl: 'http://127.0.0.1:50021',
  speakerId: 3,
  webVoice: '',
  openaiUrl: 'http://127.0.0.1:8880/v1',
  openaiModel: 'kokoro',
  openaiVoice: 'af_sarah',
  openaiKey: '',
  speed: 1.0,
  volume: 1.0,
  pause: 0.1,
  autoRead: false,
  stopOnSend: true,
  userEngineType: 'api',
  userEngineUrl: 'http://127.0.0.1:50021',
  userSpeakerId: 3,
  userWebVoice: '',
  userOpenaiUrl: 'http://127.0.0.1:8880/v1',
  userOpenaiModel: 'kokoro',
  userOpenaiVoice: 'af_sarah',
  userOpenaiKey: '',
  userSpeed: 1.0,
  userVolume: 1.0,
  userPause: 0.1,
  userAutoRead: false,
};

// Element ids and storage keys per side (Muse side first, then J's side).
const SIDES = [
  {
    el: { type: 'engineType', preset: 'enginePreset', url: 'engine', speaker: 'speaker', web: 'webVoice', oaiUrl: 'oaiUrl', oaiModel: 'oaiModel', oaiVoice: 'oaiVoice', oaiKey: 'oaiKey', speed: 'speed', speedVal: 'speedVal', volume: 'volume', volumeVal: 'volumeVal', pause: 'pause', pauseVal: 'pauseVal', auto: 'autoRead' },
    key: { type: 'engineType', url: 'engineUrl', speaker: 'speakerId', web: 'webVoice', oaiUrl: 'openaiUrl', oaiModel: 'openaiModel', oaiVoice: 'openaiVoice', oaiKey: 'openaiKey', speed: 'speed', volume: 'volume', pause: 'pause', auto: 'autoRead' },
  },
  {
    el: { type: 'userEngineType', preset: 'userEnginePreset', url: 'userEngine', speaker: 'userSpeaker', web: 'userWebVoice', oaiUrl: 'userOaiUrl', oaiModel: 'userOaiModel', oaiVoice: 'userOaiVoice', oaiKey: 'userOaiKey', speed: 'userSpeed', speedVal: 'userSpeedVal', volume: 'userVolume', volumeVal: 'userVolumeVal', pause: 'userPause', pauseVal: 'userPauseVal', auto: 'userAutoRead' },
    key: { type: 'userEngineType', url: 'userEngineUrl', speaker: 'userSpeakerId', web: 'userWebVoice', oaiUrl: 'userOpenaiUrl', oaiModel: 'userOpenaiModel', oaiVoice: 'userOpenaiVoice', oaiKey: 'userOpenaiKey', speed: 'userSpeed', volume: 'userVolume', pause: 'userPause', auto: 'userAutoRead' },
  },
];

const $ = (id) => document.getElementById(id);
const statusEl = $('status');
const msg = (key) => chrome.i18n.getMessage(key) || key;

// UI language follows the browser's UI language (chrome.i18n, _locales/).
function applyI18n() {
  document.documentElement.lang = chrome.i18n.getUILanguage();
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const t = chrome.i18n.getMessage(el.dataset.i18n);
    if (t) el.textContent = t;
  });
}
applyI18n();

function setStatus(t) { statusEl.textContent = t; }

async function loadSpeakers(selId, engineUrl, savedId) {
  const sel = $(selId);
  const res = await chrome.runtime.sendMessage({ type: 'speakers', engineUrl });
  if (!res?.ok) { setStatus(msg('statusSpeakersFail')); return; }
  sel.innerHTML = '';
  for (const sp of res.speakers) {
    for (const style of sp.styles || []) {
      const opt = document.createElement('option');
      opt.value = style.id;
      opt.textContent = `${sp.name}（${style.name}）`;
      sel.appendChild(opt);
    }
  }
  sel.value = String(savedId);
  if (!sel.value && sel.options.length) sel.selectedIndex = 0;
}

function loadWebVoices(selId, savedURI) {
  const sel = $(selId);
  if (!sel) return;
  const voices = speechSynthesis.getVoices();
  sel.innerHTML = '';
  const auto = document.createElement('option');
  auto.value = '';
  auto.textContent = msg('voiceAuto');
  sel.appendChild(auto);
  for (const v of voices) {
    const opt = document.createElement('option');
    opt.value = v.voiceURI;
    opt.textContent = `${v.name}（${v.lang}）`;
    sel.appendChild(opt);
  }
  sel.value = savedURI || '';
  if (sel.value !== (savedURI || '')) sel.selectedIndex = 0;
}

// Preset engine origins are covered by host_permissions; a custom URL
// (other port / host) needs a runtime permission grant, asked for here
// inside the change handler's user gesture.
async function ensureEnginePermission(url) {
  try {
    const u = new URL(url);
    if (u.protocol !== 'http:' && u.protocol !== 'https:') return;
    const origin = `${u.protocol}//${u.hostname}/*`;
    const has = await chrome.permissions.contains({ origins: [origin] });
    if (!has) {
      const granted = await chrome.permissions.request({ origins: [origin] });
      if (!granted) setStatus(msg('statusPermissionDenied'));
    }
  } catch (e) { /* invalid URL: the speakers fetch will report it */ }
}

function bindRange(id, valId, key, format) {
  $(id).addEventListener('input', (e) => {
    $(valId).textContent = format(Number(e.target.value));
    chrome.storage.sync.set({ [key]: Number(e.target.value) });
  });
}

// The preset dropdown mirrors the URL field: a preset URL selects that
// preset, anything else selects "custom" (empty value). A plain <select>
// is used instead of a datalist because Chromium's datalist only offers
// candidates matching the current input text, which made switching
// engines from the dropdown effectively impossible once a URL was set.
function syncPreset(side, url) {
  const sel = $(side.el.preset);
  const match = [...sel.options].some((o) => o.value && o.value === url);
  sel.value = match ? url : '';
}

// Show the fields for the side's engine type and refresh its voice list.
async function applyType(side, s) {
  const idx = SIDES.indexOf(side);
  const type = $(side.el.type).value || 'api';
  document.querySelectorAll('.apiFields')[idx].style.display = type === 'api' ? '' : 'none';
  document.querySelectorAll('.webFields')[idx].style.display = type === 'webspeech' ? '' : 'none';
  document.querySelectorAll('.oaiFields')[idx].style.display = type === 'openai' ? '' : 'none';
  if (type === 'api') await loadSpeakers(side.el.speaker, s[side.key.url], s[side.key.speaker]);
  else if (type === 'webspeech') loadWebVoices(side.el.web, s[side.key.web]);
  // openai: model / voice are free text, there is no list to fetch.
}

async function init() {
  const s = await chrome.storage.sync.get(DEFAULTS);
  $('enabled').checked = s.enabled !== false;
  $('stopOnSend').checked = s.stopOnSend !== false;
  for (const side of SIDES) {
    $(side.el.type).value = s[side.key.type] || 'api';
    $(side.el.url).value = s[side.key.url];
    syncPreset(side, s[side.key.url]);
    $(side.el.oaiUrl).value = s[side.key.oaiUrl];
    $(side.el.oaiModel).value = s[side.key.oaiModel];
    $(side.el.oaiVoice).value = s[side.key.oaiVoice];
    $(side.el.oaiKey).value = s[side.key.oaiKey];
    $(side.el.speed).value = s[side.key.speed];
    $(side.el.speedVal).textContent = Number(s[side.key.speed]).toFixed(2);
    $(side.el.volume).value = s[side.key.volume];
    $(side.el.volumeVal).textContent = `${Math.round(Number(s[side.key.volume]) * 100)}%`;
    $(side.el.pause).value = s[side.key.pause];
    $(side.el.pauseVal).textContent = Number(s[side.key.pause]).toFixed(2);
    $(side.el.auto).checked = !!s[side.key.auto];
    await applyType(side, s);
  }
  // Voice lists often arrive after the popup opens.
  speechSynthesis.onvoiceschanged = async () => {
    const cur = await chrome.storage.sync.get(DEFAULTS);
    for (const side of SIDES) {
      if (($(side.el.type).value || 'api') === 'webspeech') loadWebVoices(side.el.web, cur[side.key.web]);
    }
  };
}

for (const side of SIDES) {
  $(side.el.type).addEventListener('change', async (e) => {
    await chrome.storage.sync.set({ [side.key.type]: e.target.value });
    const s = await chrome.storage.sync.get(DEFAULTS);
    await applyType(side, s);
    setStatus(msg(e.target.value === 'webspeech' ? 'statusSwitchedWeb' : e.target.value === 'openai' ? 'statusSwitchedOpenAI' : 'statusSwitchedApi'));
  });
  $(side.el.oaiUrl).addEventListener('change', async (e) => {
    const url = e.target.value.trim();
    if (!url) return;
    await chrome.storage.sync.set({ [side.key.oaiUrl]: url });
    await ensureEnginePermission(url);
  });
  for (const f of ['oaiModel', 'oaiVoice', 'oaiKey']) {
    $(side.el[f]).addEventListener('change', (e) => {
      chrome.storage.sync.set({ [side.key[f]]: e.target.value.trim() });
    });
  }
  $(side.el.preset).addEventListener('change', async (e) => {
    const url = e.target.value;
    if (!url) return; // "custom": leave the URL field for manual editing
    $(side.el.url).value = url;
    await chrome.storage.sync.set({ [side.key.url]: url });
    await ensureEnginePermission(url);
    await loadSpeakers(side.el.speaker, url, DEFAULTS[side.key.speaker]);
    setStatus(msg('statusEngineSwitched'));
  });
  $(side.el.url).addEventListener('change', async (e) => {
    const url = e.target.value.trim();
    if (!url) return;
    syncPreset(side, url);
    await chrome.storage.sync.set({ [side.key.url]: url });
    await ensureEnginePermission(url);
    await loadSpeakers(side.el.speaker, url, DEFAULTS[side.key.speaker]);
    setStatus(msg('statusEngineSwitched'));
  });
  $(side.el.speaker).addEventListener('change', (e) => {
    chrome.storage.sync.set({ [side.key.speaker]: Number(e.target.value) });
  });
  $(side.el.web).addEventListener('change', (e) => {
    chrome.storage.sync.set({ [side.key.web]: e.target.value });
  });
  $(side.el.auto).addEventListener('change', (e) => {
    chrome.storage.sync.set({ [side.key.auto]: e.target.checked });
  });
  bindRange(side.el.speed, side.el.speedVal, side.key.speed, (v) => v.toFixed(2));
  bindRange(side.el.volume, side.el.volumeVal, side.key.volume, (v) => `${Math.round(v * 100)}%`);
  bindRange(side.el.pause, side.el.pauseVal, side.key.pause, (v) => v.toFixed(2));
}

async function sendToTab(payload) {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id) { setStatus(msg('statusTabNotFound')); return false; }
  try {
    await chrome.tabs.sendMessage(tab.id, payload);
    return true;
  } catch (e) {
    setStatus(msg('statusNotLoaded'));
    return false;
  }
}

// Master on/off, mirrored by the floating toggle button in the page.
// Turning OFF also stops any playback already in progress.
$('enabled').addEventListener('change', async (e) => {
  await chrome.storage.sync.set({ enabled: e.target.checked });
  if (!e.target.checked) {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab?.id) chrome.tabs.sendMessage(tab.id, { type: 'stop' }).catch(() => {});
  }
});

$('test').addEventListener('click', async () => {
  setStatus(msg('statusPlaying'));
  if (await sendToTab({ type: 'speakText', text: msg('testAgentText'), side: 'agent' })) setStatus('');
});
$('testUser').addEventListener('click', async () => {
  setStatus(msg('statusPlaying'));
  if (await sendToTab({ type: 'speakText', text: msg('testUserText'), side: 'user' })) setStatus('');
});
$('stop').addEventListener('click', async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab?.id) chrome.tabs.sendMessage(tab.id, { type: 'stop' }).catch(() => {});
});

init();

$('stopOnSend').addEventListener('change', (e) => {
  chrome.storage.sync.set({ stopOnSend: e.target.checked });
});
