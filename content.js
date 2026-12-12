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

let settings = { ...DEFAULTS };
let queue = []; // items: { text, side }
let currentAudio = null;
let playing = false;

chrome.storage.sync.get(DEFAULTS, (s) => {
  settings = { ...DEFAULTS, ...s };
  applyEnabled();
});
chrome.storage.onChanged.addListener((changes, area) => {
  if (area !== 'sync') return;
  for (const [k, v] of Object.entries(changes)) settings[k] = v.newValue;
  if ('enabled' in changes) applyEnabled();
});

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

function splitSentences(text) {
  // A single line break is just visual wrapping in chat: join the lines so
  // they are synthesized as one chunk (each chunk boundary costs a pause).
  // A blank line stays a sentence boundary.
  const joined = text
    .replace(/([^\n])\n(?!\n)/g, '$1')
    .replace(/\n{2,}/g, '\n')
    // Latin sentence ends: ". " / "! " / "? " before a capital, digit or
    // quote also count as boundaries. Decimals (3.5) and versions (0.2.4)
    // have no space after the dot, so they are not split.
    .replace(/([.!?])\s+(?=[A-Z0-9"“'「（(])/g, '$1\n');
  const parts = joined.match(/[^。！？\n]+[。！？]?/g) || [];
  return parts.map((s) => s.trim()).filter((s) => s.length > 1);
}

const recentReads = new Map(); // `${side}:${text}` -> timestamp of last enqueue

function speakBubble(bubble, side) {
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
  return chrome.runtime.sendMessage({ type: 'synthesize', text: item.text, voice: voiceFor(item.side) }).then((res) => {
    if (!res || !res.ok) throw new Error(res?.error || 'synthesis failed');
    return res.audioUrl;
  });
}

function stopAll() {
  session++;
  queue = [];
  prefetched = null;
  if (currentAudio) { currentAudio.pause(); currentAudio = null; }
  try { speechSynthesis.cancel(); } catch (e) { /* not available */ }
  showPlaying(null);
  playing = false;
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
  chrome.storage.sync.set({ enabled: settings.enabled });
  applyEnabled();
});
document.body.appendChild(toggleBtn);

function applyEnabled() {
  const on = settings.enabled !== false;
  document.body.classList.toggle('yomuse-off', !on);
  toggleBtn.textContent = on ? '🔊' : '🔇';
  toggleBtn.classList.toggle('yomuse-toggle-off', !on);
  toggleBtn.title = chrome.i18n.getMessage(on ? 'toggleTitleOn' : 'toggleTitleOff') || 'YoMuse';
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
  } catch (e) {
    console.warn('[YoMuse]', e);
    advance();
  }
}

async function playNext() {
  if (!queue.length) { playing = false; showPlaying(null); return; }
  playing = true;
  const mySession = session;
  const item = queue.shift();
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
    await currentAudio.play();
  } catch (e) {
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
  btn.title = chrome.i18n.getMessage(side === 'user' ? 'btnTitleUser' : 'btnTitleAgent') || 'YoMuse';
  btn.style.cssText = [
    'position:absolute', 'top:6px', 'right:6px', 'z-index:10',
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

function scan(root, initial) {
  (root || document).querySelectorAll('.hatch-chat-groupable-bubble').forEach((bubble) => {
    const side = sideOf(bubble);
    attachButton(bubble, side);
    if (initial) {
      // Everything already on the page at load is history, on BOTH sides:
      // mark it read so auto-read never starts playing the backlog.
      bubble.dataset.yomuseRead = 'true';
      return;
    }
    if (side === 'agent') {
      if (!isStreamingDone(bubble)) {
        // Seen while generating: arm it, so only replies that were actually
        // witnessed streaming get auto-read when they complete. A done
        // bubble that was never armed is loaded history (e.g. scrolling up),
        // not a new reply.
        bubble.dataset.yomuseArmed = 'true';
      } else if (bubble.dataset.yomuseArmed && !bubble.dataset.yomuseRead) {
        // While the master switch is OFF, mark it read instead of speaking,
        // so turning back ON never dumps a backlog of missed replies.
        if (settings.enabled === false) bubble.dataset.yomuseRead = 'true';
        else if (settings.autoRead) speakBubble(bubble, side);
      }
    } else if (!bubble.dataset.yomuseRead) {
      if (settings.enabled === false) bubble.dataset.yomuseRead = 'true';
      else if (settings.userAutoRead) speakBubble(bubble, side);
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
  for (const m of mutations) {
    if (m.type === 'attributes' && m.attributeName === 'data-hatch-markdown-streaming') {
      const bubble = m.target.closest?.('.hatch-chat-groupable-bubble');
      if (bubble) {
        attachButton(bubble, sideOf(bubble));
        if (isStreamingDone(bubble) && !bubble.dataset.yomuseRead) {
          if (settings.enabled === false) bubble.dataset.yomuseRead = 'true';
          else if (settings.autoRead) speakBubble(bubble, 'agent');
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

chrome.runtime.onMessage.addListener((msg) => {
  if (msg?.type === 'speakText' && msg.text) enqueue(splitSentences(msg.text), msg.side);
  if (msg?.type === 'stop') stopAll();
});

scan(document, true);
