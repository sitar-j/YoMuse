// YoMuse content script — runs on muse.ai
// Finds chat bubbles (verified DOM, 2026-12-06, Brave):
//   bubble: div.hatch-chat-groupable-bubble
//   user bubble: class bg-chat-user-bubble + sr-only "自分:"
//   agent bubble: anything else (usually contains .prose /
//     [data-hatch-markdown-streaming], "true" while streaming, "false" when done)
// Agent detection must NOT depend on the streaming attribute alone: a bubble
// is inserted into the DOM before its prose/streaming child exists, and the
// attribute element can be absent entirely. A missing streaming element is
// treated as "done".
// Text extraction: clone bubble, remove [data-copy-exclude] (option buttons,
// labels), then read the .prose text (user bubbles have no .prose: read the
// clone itself).
// Each side ("agent" / "user") has its own voice: engine type + engine +
// speaker + speed + volume + pause. Engine types: "api" (VOICEVOX-compatible
// local engine, synthesized in the background worker) and "webspeech"
// (browser built-in speechSynthesis, spoken here in the page).
'use strict';

// ---- Extension-context guard ----
// When the extension is reloaded or updated, content scripts already
// injected into open pages are orphaned: chrome.runtime.id goes away
// and every chrome.* call throws "Extension context invalidated".
// Detect that once and shut this copy down quietly — observers
// disconnected, timers cleared, no further chrome calls — instead
// of throwing an uncaught error on every new chat bubble. A page
// reload injects the fresh script and everything resumes.
let contextDead = false;
const scriptTimers = [];
function every(fn, ms) {
  const id = setInterval(fn, ms);
  scriptTimers.push(id);
  return id;
}
function shutdownOrphanedScript() {
  if (contextDead) return;
  contextDead = true;
  for (const id of scriptTimers) clearInterval(id);
  scriptTimers.length = 0;
  try {
    if (linesHeartbeatTimer) {
      clearInterval(linesHeartbeatTimer);
      linesHeartbeatTimer = null;
    }
  } catch (e) { /* heartbeat not armed yet */ }
  try { observer.disconnect(); } catch (e) { /* not observing yet */ }
  try { avatarObserver.disconnect(); } catch (e) { /* not yet */ }
}
function extAlive() {
  if (contextDead) return false;
  try {
    if (!chrome.runtime || !chrome.runtime.id) {
      throw new Error('Extension context invalidated');
    }
    return true;
  } catch (e) {
    shutdownOrphanedScript();
    return false;
  }
}
// chrome.i18n.getMessage that never throws: '' once the context is
// gone (callers fall back to their literal default).
function i18nMsg(key) {
  if (!extAlive()) return '';
  try {
    return chrome.i18n.getMessage(key) || '';
  } catch (e) {
    if (isInvalidatedContextError(e)) shutdownOrphanedScript();
    return '';
  }
}
// chrome.storage.sync.set that never throws.
function storageSet(values) {
  if (!extAlive()) return;
  try {
    chrome.storage.sync.set(values);
  } catch (e) {
    if (isInvalidatedContextError(e)) shutdownOrphanedScript();
  }
}

const DEFAULTS = {
  enabled: true, // master on/off: false stops playback, suppresses auto-read, hides bubble buttons
  engineType: 'api',
  engineUrl: 'http://127.0.0.1:50021', // VOICEVOX; AivisSpeech is 10101, COEIROINK is 50032
  speakerId: 3,
  webVoice: '',
  openaiUrl: 'http://127.0.0.1:8880/v1', // Kokoro-FastAPI default; OpenAI is https://api.openai.com/v1
  openaiModel: 'kokoro',
  openaiVoice: 'af_sarah',
  openaiKey: '',
  speed: 1.0,
  volume: 1.0,
  pause: 0.1,
  autoRead: false,
  agentVoiceEnabled: true,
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
  userVoiceEnabled: true,
  avatarSync: true, // YoMuse Home: report state to the avatar gadget
  stopOnSend: true, // stop read-aloud when posting
  avatarUrl: 'http://127.0.0.1:8931/state',
  voiceUpdatedAt: 0, // two-way sync timestamp with the app
  linesChatId: '', // app-registered one-liner chat: this tab is sync-only
  linesHeartbeatSec: 0, // monitor heartbeat period from the app
};

let settings = { ...DEFAULTS };
let queue = []; // items: { text, side }
let currentAudio = null;
let playing = false;
let currentSide = null; // side of the sentence now playing/synthesizing

chrome.storage.sync.get(DEFAULTS, (s) => {
  if (!extAlive()) return;
  settings = { ...DEFAULTS, ...s };
  applyEnabled();
});
let applyingAppSettings = false;
chrome.storage.onChanged.addListener((changes, area) => {
  if (!extAlive()) return;
  if (area !== 'sync') return;
  for (const [k, v] of Object.entries(changes)) settings[k] = v.newValue;
  if ('enabled' in changes) applyEnabled();
  const voiceKeys = ['engineType', 'engineUrl', 'speakerId', 'webVoice',
    'openaiUrl', 'openaiModel', 'openaiVoice', 'openaiKey', 'speed',
    'volume', 'pause', 'autoRead', 'agentVoiceEnabled',
    'userEngineType', 'userEngineUrl', 'userSpeakerId', 'userWebVoice',
    'userOpenaiUrl', 'userOpenaiModel', 'userOpenaiVoice', 'userOpenaiKey',
    'userSpeed', 'userVolume', 'userPause', 'userAutoRead',
    'userVoiceEnabled', 'stopOnSend'];
  if (!applyingAppSettings && voiceKeys.some((k) => k in changes)) {
    if ('engineType' in changes || 'engineUrl' in changes) {
      settings.agentVoiceEnabled = true;
    }
    if ('userEngineType' in changes || 'userEngineUrl' in changes) {
      settings.userVoiceEnabled = true;
    }
    reportVoiceSettingsToApp();
  }
});

function appBaseUrl() {
  try {
    return new URL(settings.avatarUrl || 'http://127.0.0.1:8931/state').origin;
  } catch (e) {
    return 'http://127.0.0.1:8931';
  }
}

const ENGINE_PORTS = { voicevox: 50021, aivisspeech: 10101, coeiroink: 50032 };

const SIDE_KEYS = {
  agent: { prefix: '', enabled: 'agentVoiceEnabled', autoRead: 'autoRead' },
  user: { prefix: 'user', enabled: 'userVoiceEnabled', autoRead: 'userAutoRead' },
};

function sideSetting(side, name) {
  const prefix = SIDE_KEYS[side].prefix;
  return prefix ? prefix + name[0].toUpperCase() + name.slice(1) : name;
}

function appSidePatch(side, cfg) {
  if (!cfg) return {};
  const patch = {};
  const set = (name, value) => {
    if (value !== undefined) patch[sideSetting(side, name)] = value;
  };
  patch[SIDE_KEYS[side].enabled] = cfg.engine !== 'none';
  if (cfg.engine in ENGINE_PORTS) {
    set('engineType', 'api');
    set('engineUrl', 'http://127.0.0.1:' + ENGINE_PORTS[cfg.engine]);
  } else if (cfg.engine === 'openai') {
    set('engineType', 'openai');
  } else if (cfg.engine === 'webspeech') {
    set('engineType', 'webspeech');
  }
  set('speakerId', cfg.speaker_id);
  set('webVoice', cfg.web_voice);
  set('openaiUrl', cfg.openai_base_url);
  set('openaiKey', cfg.openai_api_key);
  set('openaiModel', cfg.openai_model);
  set('openaiVoice', cfg.openai_voice);
  set('speed', cfg.speed);
  set('volume', cfg.volume);
  set('pause', cfg.pause);
  if (cfg.auto_read !== undefined) patch[SIDE_KEYS[side].autoRead] = cfg.auto_read;
  return patch;
}

function extensionSideToApp(side) {
  const get = (name) => settings[sideSetting(side, name)];
  let engine = 'voicevox';
  if (!settings[SIDE_KEYS[side].enabled]) engine = 'none';
  else if (get('engineType') === 'openai') engine = 'openai';
  else if (get('engineType') === 'webspeech') engine = 'webspeech';
  else if ((get('engineUrl') || '').includes('10101')) engine = 'aivisspeech';
  else if ((get('engineUrl') || '').includes('50032')) engine = 'coeiroink';
  return {
    engine,
    speaker_id: get('speakerId'),
    web_voice: get('webVoice'),
    openai_base_url: get('openaiUrl'),
    openai_api_key: get('openaiKey'),
    openai_model: get('openaiModel'),
    openai_voice: get('openaiVoice'),
    speed: get('speed'),
    volume: get('volume'),
    pause: get('pause'),
    auto_read: settings[SIDE_KEYS[side].autoRead],
  };
}

function appFetch(url, options) {
  if (!extAlive()) {
    return Promise.reject(new Error('Extension context invalidated'));
  }
  return new Promise((resolve, reject) => {
    try {
      chrome.runtime.sendMessage({ type: 'app-fetch', url, options }, (res) => {
        if (chrome.runtime.lastError || !res || res.error) {
          reject(new Error(res?.error || 'app-fetch failed')); return;
        }
        resolve({ ok: res.ok, status: res.status,
          json: async () => JSON.parse(res.text),
          text: async () => res.text });
      });
    } catch (e) {
      if (isInvalidatedContextError(e)) shutdownOrphanedScript();
      reject(e);
    }
  });
}
// The app registers one chat as the one-liner link target. A tab
// showing that chat is sync-only: it must not drive the avatar and
// must not read messages aloud (its posts would be read as speech),
// but one-liner marker posts are still forwarded as usual.
function isLinesSyncChat() {
  return !!settings.linesChatId
    && settings.linesChatId === currentChatId();
}

function applyLinesSync(ls) {
  if (!ls) return;
  const next = { linesChatId: ls.chat_id || '',
                 linesHeartbeatSec: Number(ls.heartbeat_sec) || 0 };
  if (next.linesChatId !== settings.linesChatId
      || next.linesHeartbeatSec !== settings.linesHeartbeatSec) {
    Object.assign(settings, next);
    storageSet(next);
  }
  armLinesHeartbeat();
}

// The app keeps a minimized window open on this chat (ひとこと監視
// モニター) so marker posts keep arriving. The page is live — new
// posts appear on their own, nothing reloads it — so the only job
// here is proving the window still exists. One heartbeat per
// posting cycle is enough: the period is the app's posting
// interval, delivered in the sync payload, and the app checks
// liveness once per cycle, shortly before the next post is due.
// Only the sync chat's page beats; if the beats stop (window
// closed), the app reopens the window itself.
let linesHeartbeatTimer = null;
let linesHeartbeatSec = 0;

function armLinesHeartbeat() {
  const sec = Number(settings.linesHeartbeatSec) || 0;
  if (!sec || !isLinesSyncChat()) return;
  if (linesHeartbeatTimer && sec === linesHeartbeatSec) return;
  const beat = () => {
    if (!isLinesSyncChat()) return;
    appFetch(appBaseUrl() + '/lines-heartbeat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat_id: settings.linesChatId }),
    }).catch(() => {});
  };
  if (linesHeartbeatTimer) clearInterval(linesHeartbeatTimer);
  linesHeartbeatSec = sec;
  beat();
  linesHeartbeatTimer = setInterval(beat, sec * 1000);
}

async function syncSettingsFromApp() {
  try {
    const res = await appFetch(appBaseUrl() + '/extension-settings');
    if (!res.ok) return;
    const data = await res.json();
    applyLinesSync(data.lines_sync);
    const voice = data.voice || {};
    if (!voice.updated_at || voice.updated_at <= (settings.voiceUpdatedAt || 0)) return;
    const patch = {
      voiceUpdatedAt: voice.updated_at,
      ...(voice.stop_on_send !== undefined
        ? { stopOnSend: !!voice.stop_on_send } : {}),
      ...appSidePatch('agent', voice.agent || voice),
      ...appSidePatch('user', voice.user),
    };
    applyingAppSettings = true;
    storageSet(patch);
    Object.assign(settings, patch);
    applyingAppSettings = false;
  } catch (e) { /* app not running: keep local settings */ }
}

async function reportVoiceSettingsToApp() {
  const now = Date.now() / 1000;
  settings.voiceUpdatedAt = now;
  try {
    await appFetch(appBaseUrl() + '/extension-settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ voice: {
        agent: extensionSideToApp('agent'),
        user: extensionSideToApp('user'),
        sync: true,
        stop_on_send: settings.stopOnSend !== false,
        updated_at: now,
      } }),
    });
    storageSet({ voiceUpdatedAt: now });
  } catch (e) { /* app not running: reported on next change */ }
}
every(syncSettingsFromApp, 30000);
setTimeout(syncSettingsFromApp, 1500);

function isUserBubble(bubble) {
  return bubble.classList.contains('bg-chat-user-bubble');
}

function sideOf(bubble) {
  if (isUserBubble(bubble)) return 'user';
  return 'agent'; // groupable bubbles are either the user's or Muse's
}

function voiceFor(side) {
  return side === 'user'
    ? { engineType: settings.userEngineType, engineUrl: settings.userEngineUrl, speakerId: settings.userSpeakerId, webVoice: settings.userWebVoice, openaiUrl: settings.userOpenaiUrl, openaiModel: settings.userOpenaiModel, openaiVoice: settings.userOpenaiVoice, openaiKey: settings.userOpenaiKey, speed: settings.userSpeed, volume: settings.userVolume, pause: settings.userPause }
    : { engineType: settings.engineType, engineUrl: settings.engineUrl, speakerId: settings.speakerId, webVoice: settings.webVoice, openaiUrl: settings.openaiUrl, openaiModel: settings.openaiModel, openaiVoice: settings.openaiVoice, openaiKey: settings.openaiKey, speed: settings.speed, volume: settings.volume, pause: settings.pause };
}

function isStreamingDone(bubble) {
  const prose = bubble.querySelector('[data-hatch-markdown-streaming]');
  if (!prose) return true; // no streaming marker: nothing is streaming
  return prose.getAttribute('data-hatch-markdown-streaming') === 'false';
}

function cleanText(bubble) {
  const clone = bubble.cloneNode(true);
  clone.querySelectorAll('[data-copy-exclude]').forEach((el) => el.remove());
  clone.querySelectorAll('.yomuse-btn').forEach((el) => el.remove());
  const prose = clone.querySelector('.prose') || clone;
  let text = prose.innerText || '';
  text = text
    .replace(/\[\[hatch_widget:[^\]]+\]\]/g, '') // widget tokens
    .replace(/https?:\/\/\S+/g, '') // URLs are unreadable
    .replace(/```[\s\S]*?```/g, '') // code fences
    .replace(/`([^`]*)`/g, '$1')
    .replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1') // images
    .replace(/\[([^\]]*)\]\([^)]*\)/g, '$1') // links keep label
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/[*_~]{1,3}([^*_~]+)[*_~]{1,3}/g, '$1')
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
  return text;
}

/*__PURE_BEGIN__*/
// ---- Text chunking (pure functions; unit-tested in node) ----
// Shared by the completion path (splitSentences) and the streaming
// read-aloud path (planStreamChunks), so both agree on what a sentence
// boundary is.

function normalizeReadText(text) {
  // A single line break is just visual wrapping in chat: join the lines so
  // they are synthesized as one chunk (each chunk boundary costs a pause).
  // A blank line stays a sentence boundary.
  return text
    .replace(/([^\n])\n(?!\n)/g, '$1')
    .replace(/\n{2,}/g, '\n')
    // Latin sentence ends: ". " / "! " / "? " before a capital, digit or
    // quote also count as boundaries (marked by an inserted "\n").
    // Decimals (3.5) and versions (0.2.4) have no space after the dot,
    // so they are not split.
    .replace(/([.!?])\s+(?=[A-Z0-9"“'「（(])/g, '$1\n');
}

// Trim one sentence and cap its length: very long chunks can fail or
// truncate in the engine (audio_query carries the text in the URL),
// which used to silently skip the rest of the sentence. Pieces of
// 1 char or less are dropped, exactly as splitSentences always did.
function capChunks(part) {
  const out = [];
  let rest = (part || '').trim();
  if (rest.length <= 1) return out;
  while (rest.length > 80) {
    let cut = Math.max(rest.lastIndexOf('、', 80),
                       rest.lastIndexOf(' ', 80),
                       rest.lastIndexOf('，', 80));
    if (cut < 30) cut = 80;
    out.push(rest.slice(0, cut + 1).trim());
    rest = rest.slice(cut + 1).trim();
  }
  if (rest) out.push(rest);
  return out;
}

function splitSentences(text) {
  const joined = normalizeReadText(text);
  const parts = joined.match(/[^。！？\n]+[。！？]?/g) || [];
  const out = [];
  for (const part of parts) out.push(...capChunks(part));
  return out;
}

// Streaming commit planner. Both texts are normalized read text
// (normalizeReadText output); committedText is what earlier calls have
// already handed to the playback queue, currentText is the bubble's
// full text right now. Returns the newly committable chunks and the
// new committedText (always a prefix of currentText). If currentText
// no longer starts with committedText, the streamed text was revised
// underneath us: fallback is set, nothing is committed, and the caller
// stops streaming this bubble (the completion path then reads the
// remainder after the still-matching prefix, so nothing is read twice).
// Mid-cut thresholds are two-stage (opts.midCutUsed carries the
// per-bubble state in and out): the FIRST mid-cut of a bubble fires
// early (firstTailLimit) so a long opening sentence cannot stall
// speech right after the fast first chunk; once one has been used,
// later tails use the conservative tailLimit, since by then playback
// is flowing and generation has run ahead. The first mid-cut also
// takes the FIRST cuttable 、 at or after firstMinCut — a much
// shorter head than later cuts allow (minCut) — because a short
// head synthesizes fast, which is what closes the gap right after
// the opening chunk.
function planStreamChunks(committedText, currentText, opts) {
  const o = Object.assign(
    { tailLimit: 120, firstTailLimit: 60, cutAt: 80, minCut: 30,
      firstMinCut: 15, midCutUsed: false },
    opts || {});
  committedText = committedText || '';
  if (typeof currentText !== 'string'
      || !currentText.startsWith(committedText)) {
    return { chunks: [], committedText, fallback: true,
             midCutUsed: !!o.midCutUsed };
  }
  const chunks = [];
  let tail = currentText.slice(committedText.length);
  let consumed = 0; // chars of tail committed by this call

  // An unclosed code fence can still be present in the cleaned text
  // (cleanText strips only closed fences). Nothing at or after it is
  // committed: the fence may yet swallow or rewrite that text.
  const fenceIdx = tail.indexOf('```');
  const limit = fenceIdx === -1 ? tail.length : fenceIdx;

  // Commit every segment closed by a strong boundary. Segments are
  // maximal runs without "\n"; a segment is closed when it ends with
  // 。！？ or when a "\n" follows it (paragraph break, or a Latin
  // boundary inserted by normalizeReadText). Only the final segment
  // can be open.
  const segRe = /[^。！？\n]+[。！？]?/g;
  const segs = [];
  let m;
  while ((m = segRe.exec(tail)) !== null) {
    segs.push({ start: m.index, end: m.index + m[0].length, text: m[0] });
  }
  for (let i = 0; i < segs.length; i++) {
    const s = segs[i];
    if (s.start >= limit || s.end > limit) break; // reaches the fence
    const closed = /[。！？]$/.test(s.text)
      || tail[s.end] === '\n'
      || i < segs.length - 1;
    if (!closed) break;
    chunks.push(...capChunks(s.text));
    consumed = s.end + (tail[s.end] === '\n' ? 1 : 0);
  }
  tail = tail.slice(consumed);

  // Mid cut: an open tail that grows past the limit with no strong
  // boundary would delay speech too long, so cut it at a 、/，/,
  // at or before cutAt — but never inside a number (1,000), a URL,
  // or inline code, and never past an unclosed fence. The limit is
  // firstTailLimit until this bubble's first mid-cut, then
  // tailLimit, and the cut position rule differs the same way
  // (see the note above).
  let usedMidCut = !!o.midCutUsed;
  while (tail.length > (usedMidCut ? o.tailLimit : o.firstTailLimit)
         && !tail.includes('```')) {
    // A position is cuttable when a 、/，/, sits there without
    // being inside a number (1,000), a URL, or inline code.
    const cuttable = (i) => {
      if (tail[i] !== '、' && tail[i] !== '，' && tail[i] !== ',') return false;
      if (/\d/.test(tail[i - 1] || '') && /\d/.test(tail[i + 1] || '')) return false;
      const before = tail.slice(0, i + 1);
      if ((before.match(/`/g) || []).length % 2 === 1) return false;
      if (/https?:\/\/\S*$/.test(before) && /^\S/.test(tail.slice(i + 1))) return false;
      return true;
    };
    let cut = -1;
    const scanEnd = Math.min(o.cutAt, tail.length - 1);
    if (usedMidCut) {
      // Later cuts: the last cuttable 、 at or before cutAt, with a
      // head of at least minCut.
      for (let i = scanEnd; i >= o.minCut; i--) {
        if (cuttable(i)) { cut = i; break; }
      }
    } else {
      // The first mid-cut: the first cuttable 、 at or after
      // firstMinCut (see the note above).
      for (let i = o.firstMinCut; i <= scanEnd; i++) {
        if (cuttable(i)) { cut = i; break; }
      }
    }
    if (cut === -1) break;
    chunks.push(...capChunks(tail.slice(0, cut + 1)));
    consumed += cut + 1;
    tail = tail.slice(cut + 1);
    usedMidCut = true;
  }

  return {
    chunks,
    committedText: committedText + currentText.slice(committedText.length,
      committedText.length + consumed),
    fallback: false,
    midCutUsed: usedMidCut,
  };
}

// Ordering gate for completion speaks. A turn can render as several
// bubbles (segments) when a non-text element such as a file
// attachment sits mid-message, and each segment runs its own
// completion path with its own settle timing — so a short final
// segment can finish settling and enqueue its text seconds before
// an earlier segment whose text is still changing. Playback itself
// is a single FIFO queue, so enqueue order is playback order; this
// helper lets a segment hold its enqueue until every earlier agent
// segment of the turn has been read. ``segments`` describes the
// agent bubbles in document order: { agent, pending, read }, where
// pending means the segment is expected to speak (it was seen
// streaming, is settling, or was streaming-fed) and read means its
// text has been handed to the queue. Returns the index of the
// earliest blocking segment before selfIndex, or -1.
function completionBlockerIndex(segments, selfIndex) {
  for (let i = 0; i < selfIndex && i < segments.length; i++) {
    const s = segments[i];
    if (s && s.agent && s.pending && !s.read) return i;
  }
  return -1;
}

// True for the error Chrome raises when an orphaned content script
// (the extension was reloaded or updated under it) touches a
// chrome.* API: "Extension context invalidated". The context guard
// at the top of this script uses it to shut the orphaned copy down
// quietly instead of throwing on every bubble.
function isInvalidatedContextError(err) {
  return !!err && typeof err.message === 'string'
    && err.message.includes('Extension context invalidated');
}
/*__PURE_END__*/

const recentReads = new Map(); // `${side}:${text}` -> timestamp of last enqueue

// Auto-read fires the moment the streaming-done attribute flips, but the
// final render can lag behind it: capturing the bubble text immediately
// sometimes grabs a tail-truncated snapshot (the read-aloud then stops
// mid-word near the end, while manual replay reads the full text).
// Wait until the text stops changing before capturing it. Manual replay
// stays immediate.
// Agent bubbles in document order, as completionBlockerIndex
// descriptors (plus the element, for locating this bubble). User
// bubbles never block: their read-aloud is a separate flow.
function agentBubbleOrder() {
  const out = [];
  document.querySelectorAll('.hatch-chat-groupable-bubble').forEach((el) => {
    if (isUserBubble(el)) return;
    out.push({
      el, agent: true,
      read: !!el.dataset.yomuseRead,
      pending: !!(el.dataset.yomuseArmed || el.dataset.yomuseSettling
                  || el.dataset.yomuseStreamed),
    });
  });
  return out;
}

function scheduleSettledSpeak(bubble, side) {
  if (bubble.dataset.yomuseSettling) return;
  bubble.dataset.yomuseSettling = 'true';
  let last = cleanText(bubble);
  let waited = 0;
  // Enqueue this bubble's text, but not before every earlier agent
  // segment of the turn has been read: a mid-message attachment can
  // split a turn into several bubbles whose settle times differ by
  // seconds, and the FIFO queue would otherwise play a later segment
  // first (observed live 2026-12-18). The wait is capped, so a
  // predecessor that never speaks costs a few seconds, not silence.
  let orderWaited = 0;
  const finishSpeak = () => {
    if (!bubble.isConnected) {
      delete bubble.dataset.yomuseSettling;
      return;
    }
    const segs = agentBubbleOrder();
    const selfIdx = segs.findIndex((s) => s.el === bubble);
    if (selfIdx > 0 && orderWaited < 4000
        && completionBlockerIndex(segs, selfIdx) !== -1) {
      orderWaited += 200;
      setTimeout(finishSpeak, 200);
      return;
    }
    delete bubble.dataset.yomuseSettling;
    // If streaming read-aloud already committed part of this bubble,
    // read only the uncommitted remainder; otherwise the usual path.
    const st = streamStates.get(bubble);
    if (st && st.committed) speakStreamRemainder(bubble, side, last);
    else speakBubble(bubble, side);
  };
  const tick = () => {
    if (!bubble.isConnected) {
      delete bubble.dataset.yomuseSettling;
      return;
    }
    const nowText = cleanText(bubble);
    if (nowText !== last && waited < 3000) {
      last = nowText;
      waited += 350;
      setTimeout(tick, 350);
      return;
    }
    if (settings.enabled === false || !settings.autoRead
        || isLinesSyncChat()) {
      delete bubble.dataset.yomuseSettling;
      bubble.dataset.yomuseRead = 'true';
      return;
    }
    finishSpeak();
  };
  setTimeout(tick, 350);
}

// ---- Streaming read-aloud ----
// While an agent bubble is still streaming, feed the parts already
// closed by a strong sentence boundary into the normal playback queue
// (see planStreamChunks), so speech starts well before the message
// completes. Per-bubble state lives in this WeakMap, never on the DOM
// node beyond dataset flags; the bubble element itself is re-read
// (cleanText) on every feed instead of being held onto.
const streamStates = new WeakMap(); // bubble -> { committed, fallback, midCutUsed }

function feedStreamingBubble(bubble) {
  if (bubble.dataset.yomuseRead) return; // history / already handled
  if (isLinesSyncChat()) return; // sync-only chat is never read aloud
  if (settings.enabled === false || !settings.autoRead) return;
  if (settings.agentVoiceEnabled === false) return;
  if (isStreamingDone(bubble)) return; // the completion path does the rest
  let st = streamStates.get(bubble);
  if (!st) {
    st = { committed: '', fallback: false, midCutUsed: false };
    streamStates.set(bubble, st);
  }
  if (st.fallback) return;
  const current = normalizeReadText(cleanText(bubble));
  if (!current) return;
  const plan = planStreamChunks(st.committed, current,
                                { midCutUsed: st.midCutUsed });
  if (plan.fallback) { st.fallback = true; return; }
  st.committed = plan.committedText;
  st.midCutUsed = plan.midCutUsed;
  if (plan.chunks.length) {
    bubble.dataset.yomuseStreamed = 'true';
    enqueue(plan.chunks, 'agent', bubble);
  }
}

// Completion counterpart of feedStreamingBubble: enqueue only the part
// of the settled text that streaming did not already commit. When the
// text was revised mid-stream, only the still-matching prefix is
// skipped, so the revised part is read exactly once.
function speakStreamRemainder(bubble, side, settledRaw) {
  bubble.dataset.yomuseRead = 'true';
  if (settings.agentVoiceEnabled === false) return;
  const full = normalizeReadText(settledRaw);
  const st = streamStates.get(bubble);
  let skip = 0;
  if (st && st.committed) {
    if (full.startsWith(st.committed)) {
      skip = st.committed.length;
    } else {
      while (skip < Math.min(full.length, st.committed.length)
             && full[skip] === st.committed[skip]) skip++;
    }
  }
  const remainder = full.slice(skip).trim();
  if (!remainder) return;
  // Same duplicate guard as speakBubble, keyed on the full text.
  const key = side + ':' + full;
  const now = Date.now();
  if (now - (recentReads.get(key) || 0) < 5000) return;
  if (recentReads.size > 500) recentReads.clear();
  recentReads.set(key, now);
  enqueue(splitSentences(remainder), side, bubble);
}

function speakBubble(bubble, side, auto = false) {
  if (auto && side === 'agent') { scheduleSettledSpeak(bubble, side); return; }
  if (settings[side === 'user' ? 'userVoiceEnabled' : 'agentVoiceEnabled'] === false) return;
  if (side === 'agent' && !isStreamingDone(bubble)) return;
  const text = cleanText(bubble);
  if (!text) return;
  // Duplicate guard: the chat UI can replace a bubble's DOM node when it
  // re-renders (e.g. right after sending), which drops the dataset flags
  // and would make the same message be read twice. The same side + text
  // within a few seconds counts as the same message.
  const key = side + ':' + text;
  const now = Date.now();
  if (now - (recentReads.get(key) || 0) < 5000) {
    bubble.dataset.yomuseRead = 'true';
    return;
  }
  if (recentReads.size > 500) recentReads.clear();
  recentReads.set(key, now);
  enqueue(splitSentences(text), side, bubble);
  bubble.dataset.yomuseRead = 'true';
}

function enqueue(sentences, side, bubble) {
  const s = side === 'user' ? 'user' : 'agent';
  queue.push(...sentences.map((text) => ({ text, side: s, bubble: bubble || null })));
  if (!playing) playNext();
}

let session = 0; // bumped by stopAll() to invalidate in-flight prefetches
let prefetched = null; // { key, promise } for the next queue item
const keyOf = (item) => `${item.side}:${item.text}`;

function synthPromise(item) {
  const attempt = () => {
    if (!extAlive()) {
      return Promise.reject(new Error('Extension context invalidated'));
    }
    let sent;
    try {
      sent = chrome.runtime.sendMessage(
        { type: 'synthesize', text: item.text, voice: voiceFor(item.side) });
    } catch (e) {
      if (isInvalidatedContextError(e)) shutdownOrphanedScript();
      return Promise.reject(e);
    }
    return sent.then((res) => {
      if (!res || !res.ok) throw new Error(res?.error || 'synthesis failed');
      return res.audioUrl;
    });
  };
  // Retries: a service-worker restart mid-synthesis loses the
  // response and used to skip the sentence silently.
  return attempt()
    .catch(() => new Promise((r) => setTimeout(r, 500)).then(attempt))
    .catch(() => new Promise((r) => setTimeout(r, 1500)).then(attempt));
}

function stopAll() {
  session++;
  queue = [];
  prefetched = null;
  if (currentAudio) { currentAudio.pause(); currentAudio = null; }
  try { speechSynthesis.cancel(); } catch (e) { /* not available */ }
  showPlaying(null);
  playing = false;
  currentSide = null;
}

// Subtle pulse on the bubble currently being read, so the eye can follow
// the playback position. Injected as a page <style> (content scripts have
// no CSS file of their own here). Honors prefers-reduced-motion.
const styleEl = document.createElement('style');
styleEl.textContent = `
@keyframes yomuse-pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(214, 90, 170, 0); }
  50% { box-shadow: 0 0 0 3px rgba(214, 90, 170, .45); }
}
@keyframes yomuse-btn-pulse {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.22); }
}
.yomuse-playing { animation: yomuse-pulse 1.6s ease-in-out infinite; }
.yomuse-playing .yomuse-btn { animation: yomuse-btn-pulse 1.6s ease-in-out infinite; opacity: 1; }
body.yomuse-off .yomuse-btn { display: none !important; }
#yomuse-toggle {
  position: fixed; right: 16px; bottom: 16px; z-index: 2147483000;
  width: 42px; height: 42px; border-radius: 999px;
  border: 1px solid rgba(0,0,0,.18); background: rgba(255,255,255,.9);
  box-shadow: 0 2px 10px rgba(0,0,0,.18); cursor: pointer;
  font-size: 19px; line-height: 1; opacity: .8; transition: opacity .15s;
}
#yomuse-toggle:hover { opacity: 1; }
#yomuse-toggle.yomuse-toggle-off { opacity: .45; filter: grayscale(1); }
#yomuse-toggle.yomuse-toggle-off:hover { opacity: .8; }
@media (prefers-reduced-motion: reduce) {
  .yomuse-playing { animation: none; box-shadow: 0 0 0 2px rgba(214, 90, 170, .6); }
  .yomuse-playing .yomuse-btn { animation: none; }
}`;
document.head.appendChild(styleEl);

// Master on/off toggle, floating in the page so reading can be silenced
// (or resumed) with one click without opening the popup. The same
// `enabled` setting is mirrored by the switch at the top of the popup;
// storage.onChanged keeps every open tab in sync. Turning OFF stops any
// current playback, suppresses auto-read, and hides the bubble buttons.
const toggleBtn = document.createElement('button');
toggleBtn.type = 'button';
toggleBtn.id = 'yomuse-toggle';
toggleBtn.addEventListener('click', () => {
  settings.enabled = settings.enabled === false;
  storageSet({ enabled: settings.enabled });
  applyEnabled();
});
document.body.appendChild(toggleBtn);

function applyEnabled() {
  const on = settings.enabled !== false;
  document.body.classList.toggle('yomuse-off', !on);
  toggleBtn.textContent = on ? '🔊' : '🔇';
  toggleBtn.classList.toggle('yomuse-toggle-off', !on);
  toggleBtn.title = i18nMsg(on ? 'toggleTitleOn' : 'toggleTitleOff') || 'YoMuse';
  toggleBtn.setAttribute('aria-pressed', String(on));
  if (!on) stopAll();
}
applyEnabled();

// The bubble currently being read shows ⏹ on its button (clicking it stops,
// like every YoMuse button does while playing); all others show 🔊.
let shownBubble = null;
function showPlaying(bubble) {
  if (shownBubble && shownBubble !== bubble) {
    const b = shownBubble.querySelector('.yomuse-btn');
    if (b) b.textContent = '🔊';
    shownBubble.classList.remove('yomuse-playing');
  }
  shownBubble = bubble || null;
  if (shownBubble) {
    const b = shownBubble.querySelector('.yomuse-btn');
    if (b) b.textContent = '⏹';
    shownBubble.classList.add('yomuse-playing');
  }
}

function speakWebSpeech(item, voice, mySession) {
  let advanced = false;
  const advance = () => {
    if (advanced) return;
    advanced = true;
    if (mySession !== session) return;
    setTimeout(() => { if (mySession === session) playNext(); }, (voice.pause ?? 0.1) * 1000);
  };
  try {
    const u = new SpeechSynthesisUtterance(item.text);
    if (voice.webVoice) {
      const v = speechSynthesis.getVoices().find((x) => x.voiceURI === voice.webVoice);
      if (v) { u.voice = v; u.lang = v.lang; }
    }
    u.rate = voice.speed ?? 1.0;
    u.volume = Math.min(voice.volume ?? 1.0, 1); // speechSynthesis volume is 0..1
    u.onend = advance;
    u.onerror = advance;
    speechSynthesis.speak(u);
    analyzeBlockEmotion(item);
  } catch (e) {
    console.warn('[YoMuse]', e);
    advance();
  }
}

async function playNext() {
  if (!queue.length) { playing = false; currentSide = null; showPlaying(null); return; }
  playing = true;
  const mySession = session;
  const item = queue.shift();
  currentSide = item.side;
  showPlaying(item.bubble);
  const voice = voiceFor(item.side);
  if (voice.engineType === 'webspeech') { prefetched = null; speakWebSpeech(item, voice, mySession); return; }
  // Use the prefetch if it matches, and immediately start synthesizing the
  // following sentence so playback has no synthesis-latency gap.
  const pending = (prefetched && prefetched.key === keyOf(item))
    ? prefetched.promise
    : synthPromise(item);
  prefetched = null;
  if (queue.length && voiceFor(queue[0].side).engineType !== 'webspeech') {
    prefetched = { key: keyOf(queue[0]), promise: synthPromise(queue[0]) };
    prefetched.promise.catch(() => {});
  }
  try {
    const audioUrl = await pending;
    if (mySession !== session) return; // stopped while synthesizing
    currentAudio = new Audio(audioUrl);
    if (voice.engineType === 'openai') {
      // The OpenAI-compatible API has neither a volume nor a trailing-pause
      // parameter: volume is applied on the element (0..1, no amplification)
      // and the pause becomes a delay before the next sentence.
      currentAudio.volume = Math.min(voice.volume ?? 1.0, 1);
    }
    const advance = () => {
      currentAudio = null;
      if (mySession !== session) return;
      if (voice.engineType === 'openai' && (voice.pause ?? 0) > 0) {
        setTimeout(() => { if (mySession === session) playNext(); }, voice.pause * 1000);
      } else playNext();
    };
    currentAudio.onended = advance;
    currentAudio.onerror = advance;
    analyzeBlockEmotion(item);
    await currentAudio.play();
  } catch (e) {
    if (contextDead) { stopAll(); return; } // orphaned copy: go quiet
    console.warn('[YoMuse]', e);
    if (mySession === session) { prefetched = null; playNext(); }
  }
}

function attachButton(bubble, side) {
  if (bubble.dataset.yomuseButton) return;
  bubble.dataset.yomuseButton = 'true';
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'yomuse-btn';
  btn.textContent = '🔊';
  btn.title = i18nMsg(side === 'user' ? 'btnTitleUser' : 'btnTitleAgent') || 'YoMuse';
  // Sit just outside the bubble so the button never covers message text:
  // agent bubbles are left-aligned (button to their right), user bubbles
  // are right-aligned (button to their left).
  const sidePos = side === 'user' ? 'left:-14px' : 'right:-14px';
  btn.style.cssText = [
    'position:absolute', 'top:6px', sidePos, 'z-index:10',
    'width:28px', 'height:28px', 'border-radius:999px', 'border:1px solid rgba(0,0,0,.15)',
    'background:rgba(255,255,255,.85)', 'cursor:pointer', 'font-size:14px', 'line-height:1',
    'opacity:.75',
  ].join(';');
  btn.addEventListener('mouseenter', () => { btn.style.opacity = '1'; });
  btn.addEventListener('mouseleave', () => { btn.style.opacity = '.75'; });
  btn.addEventListener('click', (ev) => {
    ev.stopPropagation();
    if (playing || queue.length) { stopAll(); btn.textContent = '🔊'; return; }
    btn.textContent = '⏹';
    speakBubble(bubble, side);
  });
  const cs = getComputedStyle(bubble);
  if (cs.position === 'static') bubble.style.position = 'relative';
  bubble.appendChild(btn);
}

// Thinking latch: the streaming attribute can appear late, so a newly
// sent user bubble (or an agent bubble seen generating) latches the
// thinking state until the reply completes or speaking starts.
let thinkingLatchUntil = 0;
// History bubbles load asynchronously after page load / chat switch;
// ignore "new bubble" latching during that window.
let latchSuppressUntil = Date.now() + 15000;
function latchThinking() {
  if (Date.now() < latchSuppressUntil) return;
  thinkingLatchUntil = Date.now() + 180000;
  if (typeof pushAvatarState === 'function') pushAvatarState();
}
function clearThinkingLatch() {
  if (thinkingLatchUntil) {
    thinkingLatchUntil = 0;
    if (typeof pushAvatarState === 'function') pushAvatarState();
  }
}

const forwardedLines = new Set();
function scan(root, initial) {
  (root || document).querySelectorAll('.hatch-chat-groupable-bubble').forEach((bubble) => {
    const side = sideOf(bubble);
    attachButton(bubble, side);
    if (side === 'agent' && isStreamingDone(bubble)) {
      forwardLinesMarker(bubble);
    }
    if (initial) {
      // Everything already on the page at load is history, on BOTH sides:
      // mark it read so auto-read never starts playing the backlog.
      bubble.dataset.yomuseRead = 'true';
      bubble.dataset.yomuseSeen = 'true';
      return;
    }
    const firstSeen = !bubble.dataset.yomuseSeen;
    bubble.dataset.yomuseSeen = 'true';
    if (side === 'agent') {
      if (!isStreamingDone(bubble)) {
        if (firstSeen) latchThinking();
        // Seen while generating: arm it, so only replies that were actually
        // witnessed streaming get auto-read when they complete. A done
        // bubble that was never armed is loaded history (e.g. scrolling up),
        // not a new reply.
        bubble.dataset.yomuseArmed = 'true';
        feedStreamingBubble(bubble);
      } else if (bubble.dataset.yomuseArmed && !bubble.dataset.yomuseRead) {
        clearThinkingLatch();
        analyzeBubbleEmotion(bubble);
        forwardLinesMarker(bubble);
        // While the master switch is OFF, mark it read instead of speaking,
        // so turning back ON never dumps a backlog of missed replies.
        if (settings.enabled === false) bubble.dataset.yomuseRead = 'true';
        else if (settings.autoRead) speakBubble(bubble, side, true);
      }
    } else if (firstSeen) {
      if (settings.stopOnSend !== false && Date.now() >= latchSuppressUntil) {
        stopAll();
      }
      latchThinking();
    }
    if (side !== 'agent' && !bubble.dataset.yomuseRead) {
      if (settings.enabled === false) bubble.dataset.yomuseRead = 'true';
      else if (settings.userAutoRead && !isLinesSyncChat()) {
        speakBubble(bubble, side);
      }
    }
  });
}

// Bubbles are inserted before their inner prose exists, so a scan of only the
// added node's descendants misses them. Any mutation therefore schedules a
// debounced full scan (button attachment is idempotent via dataset flags).
let scanTimer = null;
function scheduleScan() {
  if (scanTimer) return;
  scanTimer = setTimeout(() => { scanTimer = null; scan(document, false); }, 250);
}

const observer = new MutationObserver((mutations) => {
  if (!extAlive()) return;
  for (const m of mutations) {
    if (m.type === 'attributes' && m.attributeName === 'data-hatch-markdown-streaming') {
      const bubble = m.target.closest?.('.hatch-chat-groupable-bubble');
      if (bubble) {
        attachButton(bubble, sideOf(bubble));
        if (isStreamingDone(bubble) && !bubble.dataset.yomuseRead) {
          clearThinkingLatch();
          analyzeBubbleEmotion(bubble);
          forwardLinesMarker(bubble);
          if (settings.enabled === false) bubble.dataset.yomuseRead = 'true';
          else if (settings.autoRead) speakBubble(bubble, 'agent', true);
        }
      }
      continue;
    }
    if (m.addedNodes.length) scheduleScan();
  }
});

observer.observe(document.body, {
  childList: true,
  subtree: true,
  attributes: true,
  attributeFilter: ['data-hatch-markdown-streaming'],
});

// Streaming text growth is mostly characterData, which the observer
// above does not watch; poll the (at most one) streaming bubble and
// feed its newly closed sentences to the playback queue.
every(() => {
  if (!extAlive()) return;
  document.querySelectorAll('[data-hatch-markdown-streaming="true"]')
    .forEach((el) => {
      const bubble = el.closest('.hatch-chat-groupable-bubble');
      if (bubble && !isUserBubble(bubble)) feedStreamingBubble(bubble);
    });
}, 400);

chrome.runtime.onMessage.addListener((msg) => {
  if (!extAlive()) return;
  if (msg?.type === 'speakText' && msg.text) enqueue(splitSentences(msg.text), msg.side);
  if (msg?.type === 'stop') stopAll();
});


// ---- YoMuse Home avatar sync ----
// speaking: agent-side playback only (J's own read-aloud never moves
// the face). thinking: an agent bubble is streaming. Else idle.
// State name only; no text leaves the page. Fire-and-forget: if the
// avatar server is down, read-aloud is unaffected.
let lastAvatarState = null, lastAvatarSent = 0;
let lastAvatarChatId = null;
function currentChatId() {
  const match = location.pathname.match(
    /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i);
  if (match) return match[0];
  const parts = location.pathname.split('/').filter(Boolean);
  return parts.length ? parts[parts.length - 1] : null;
}
function avatarStateNow() {
  if (currentSide === 'agent' || queue.some((q) => q.side === 'agent')) return 'speaking';
  if (document.querySelector('[data-hatch-markdown-streaming="true"]')) return 'thinking';
  if (Date.now() < thinkingLatchUntil) return 'thinking';
  return 'idle';
}
// Emotion analysis runs here in the browser; only the label and
// intensity are sent to the app. Dictionary comes from the app.
let emotionDictionary = null;
let emotionMacros = {};
let emotionMatchSettings = {};
let emotionMatchOverrides = {};
let currentEmotion = null; // {emotion, intensity, at}
async function fetchEmotionDictionary() {
  try {
    const res = await appFetch(appBaseUrl() + '/dictionary');
    if (!res.ok) return;
    const data = await res.json();
    emotionDictionary = data.emotions || data;
    emotionMacros = data.macros || {};
    emotionMatchSettings = data.settings || {};
    emotionMatchOverrides = data.overrides || {};
  } catch (e) { /* app not running */ }
}
const EMOTION_NEGATIONS = ['ない', 'ません', 'じゃない', 'ではない', 'なく', 'ぬ'];
// Trigger-word expressions mirror core.score_emotions exactly:
// plain words match as substrings; fullwidth ＆ joins AND terms,
// fullwidth ｜ joins OR alternatives (both inserted from the
// dialog's buttons; halfwidth & and | stay literal), and
// $avatar / $user expand to the names the app serves.  Match
// options (case sensitivity, exact vs substring, kana folding)
// come from the app's global settings with per-word overrides.
const MATCH_DEFAULTS = { case_sensitive: true, exact: false, kana_fold: false };
function effectiveMatchOptions(word) {
  const opts = { ...MATCH_DEFAULTS };
  for (const key of Object.keys(opts)) {
    if (key in emotionMatchSettings) {
      opts[key] = !!emotionMatchSettings[key];
    }
  }
  const own = emotionMatchOverrides[word];
  if (own) {
    for (const key of Object.keys(opts)) {
      if (key in own) opts[key] = !!own[key];
    }
  }
  return opts;
}
function foldKana(s) {
  return s.replace(/[ァ-ヶ]/g,
    (c) => String.fromCharCode(c.charCodeAt(0) - 0x60));
}
const BOUNDARY_CHARS = new Set(
  '、。・，,.．!！?？:：;；/／\\()（）[]［］{}｛｝<>＜＞'
  + '"\'“”‘’«»~〜…‥-―ー＝=+*&%#@');
function boundedFind(text, needle) {
  const hits = [];
  let start = 0;
  for (;;) {
    const idx = text.indexOf(needle, start);
    if (idx === -1) return hits;
    const end = idx + needle.length;
    const beforeOk = idx === 0 || /\s/.test(text[idx - 1])
      || BOUNDARY_CHARS.has(text[idx - 1]);
    const afterOk = end === text.length || /\s/.test(text[end])
      || BOUNDARY_CHARS.has(text[end]);
    if (beforeOk && afterOk) hits.push(idx);
    start = idx + 1;
  }
}
function findHits(text, needle, exact) {
  if (exact) return boundedFind(text, needle);
  const hits = [];
  let start = 0;
  for (;;) {
    const idx = text.indexOf(needle, start);
    if (idx === -1) return hits;
    hits.push(idx);
    start = idx + needle.length;
  }
}
function matchVariant(text, opts, cache) {
  const key = opts.case_sensitive + '/' + opts.kana_fold;
  if (!(key in cache)) {
    let variant = text;
    if (opts.kana_fold) variant = foldKana(variant);
    if (!opts.case_sensitive) variant = variant.toLowerCase();
    cache[key] = variant;
  }
  return cache[key];
}
function matchNeedle(raw, opts) {
  let needle = raw;
  if (opts.kana_fold) needle = foldKana(needle);
  if (!opts.case_sensitive) needle = needle.toLowerCase();
  return needle;
}
function expandTriggerMacros(word) {
  if (!word.includes('$')) return word;
  const avatar = emotionMacros.avatar || '';
  const user = emotionMacros.user || '';
  return word.split('$avatar').join(avatar)
    .split('$avater').join(avatar)
    .split('$user').join(user);
}
function triggerTerms(word) {
  // Raw split (macros expand per alternative later): a raw-empty
  // term is dropped, a term that expands to nothing never matches.
  const parts = word.split(/＆/);
  if (parts.length === 1 && !/｜/.test(word)) return null;
  return parts.map((part) => part.split(/｜/)
    .map((a) => a.trim()).filter((a) => a))
    .filter((alternatives) => alternatives.length);
}
function scoreTextEmotion(text) {
  if (!text) return null;
  let best = null, bestScore = 0;
  const variants = {};
  for (const [emotion, words] of Object.entries(emotionDictionary)) {
    let total = 0;
    const entries = Array.isArray(words)
      ? words.map((w) => [w, 1]) : Object.entries(words);
    for (const [word, weight] of entries) {
      const opts = effectiveMatchOptions(word);
      const variant = matchVariant(text, opts, variants);
      const terms = triggerTerms(word);
      if (!terms) {
        const needle = matchNeedle(expandTriggerMacros(word), opts);
        if (!needle) continue;
        for (const idx of findHits(variant, needle, opts.exact)) {
          const tail = variant.slice(idx + needle.length,
            idx + needle.length + 8);
          total += EMOTION_NEGATIONS.some((n) => tail.includes(n))
            ? -weight : weight;
        }
        continue;
      }
      let lastEnd = -1;
      for (const alternatives of terms) {
        let hitEnd = null;
        for (const alternative of alternatives) {
          const needle = matchNeedle(
            expandTriggerMacros(alternative), opts);
          if (!needle) continue;
          const hits = findHits(variant, needle, opts.exact);
          if (hits.length) { hitEnd = hits[0] + needle.length; break; }
        }
        if (hitEnd === null) { lastEnd = -1; break; }
        lastEnd = Math.max(lastEnd, hitEnd);
      }
      if (lastEnd >= 0) {
        const tail = variant.slice(lastEnd, lastEnd + 8);
        total += EMOTION_NEGATIONS.some((n) => tail.includes(n))
          ? -weight : weight;
      }
    }
    if (total > bestScore) { bestScore = total; best = emotion; }
  }
  if (!best) return null;
  return { emotion: best, intensity: Math.min(1, bestScore / 3) };
}

function applyDetectedEmotion(hit) {
  currentEmotion = {
    emotion: hit.emotion,
    intensity: hit.intensity,
    at: Date.now(),
  };
  lastAvatarSent = 0; // force next push to carry the emotion
  pushAvatarState();
}

function analyzeBubbleEmotion(bubble) {
  if (!emotionDictionary) { fetchEmotionDictionary(); return; }
  const hit = scoreTextEmotion(cleanText(bubble));
  if (hit) applyDetectedEmotion(hit);
}

// Per-block detection (1.12): while a reply is read aloud, each
// block is scored as its playback starts, so the face follows the
// context inside one message instead of staying on one emotion
// for the whole bubble. Blocks without a hit leave the current
// emotion alone, which keeps short neutral blocks from flickering
// the face. The whole-bubble analysis above still runs at
// completion (it also covers replies that are never read aloud).
function analyzeBlockEmotion(item) {
  if (!item || item.side !== 'agent') return;
  if (!emotionDictionary) return;
  const hit = scoreTextEmotion(item.text || '');
  if (hit) applyDetectedEmotion(hit);
}
fetchEmotionDictionary();
every(fetchEmotionDictionary, 300000);

function pushAvatarState() {
  if (!extAlive()) return;
  if (settings.avatarSync === false) return;
  if (isLinesSyncChat()) return; // sync-only chat never drives the avatar
  const st = avatarStateNow();
  const now = Date.now();
  const chatId = currentChatId();
  if (lastAvatarChatId && chatId !== lastAvatarChatId) {
    latchSuppressUntil = Date.now() + 15000;
    thinkingLatchUntil = 0;
  }
  if (st === lastAvatarState && chatId === lastAvatarChatId
      && now - lastAvatarSent < 5000) return;
  lastAvatarState = st; lastAvatarSent = now; lastAvatarChatId = chatId;
  try {
    appFetch(settings.avatarUrl || 'http://127.0.0.1:8931/state', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        state: st,
        source: 'yomuse',
        version: chrome.runtime.getManifest().version,
        chat_id: chatId,
        chat_title: document.title || '',
        chat_url: location.href,
        ...(currentEmotion && Date.now() - currentEmotion.at < 60000
          ? { emotion: currentEmotion.emotion,
              intensity: currentEmotion.intensity,
              emotion_at: currentEmotion.at } : {}),
      }),
    }).catch(() => {});
  } catch (e) { /* avatar server down: ignore */ }
}
every(pushAvatarState, 200);
// React to streaming start/stop immediately instead of waiting for
// the next poll tick.
let avatarPushQueued = false;
const avatarObserver = new MutationObserver(() => {
  if (avatarPushQueued) return;
  avatarPushQueued = true;
  setTimeout(() => { avatarPushQueued = false; pushAvatarState(); }, 50);
});
avatarObserver.observe(document.documentElement, {
  subtree: true, childList: true,
  attributes: true, attributeFilter: ['data-hatch-markdown-streaming'],
});

scan(document, true);


// ---- YoMuse Home one-liner trigger sync ----
// A completed agent message starting with the marker carries JSON
// lines; forward only that JSON to the local app. Best effort.
function hashText(text) {
  let h = 5381;
  for (let i = 0; i < text.length; i++) h = ((h << 5) + h + text.charCodeAt(i)) >>> 0;
  return h.toString(16);
}
function forwardLinesMarker(bubble) {
  const text = bubble.innerText || '';
  if (!text.includes('[[YOMUSE-HOME-LINES v1]]')) return;
  const start = text.indexOf('{');
  const end = text.lastIndexOf('}');
  if (start < 0 || end <= start) return;
  const json = text.slice(start, end + 1);
  if (forwardedLines.has(json)) return;
  let data;
  try { data = JSON.parse(json); } catch { return; }
  if (!Array.isArray(data.lines)) return;
  forwardedLines.add(json);
  appFetch('http://127.0.0.1:8931/lines', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ version: 1, lines: data.lines, source_hash: hashText(json) }),
  }).catch(() => { forwardedLines.delete(json); });
}
