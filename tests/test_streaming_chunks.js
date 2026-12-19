// Node tests for the pure streaming-commit planner in
// extension/content.js (planStreamChunks). The pure block is extracted
// from the content script between the __PURE_BEGIN__/__PURE_END__
// markers and evaluated here; no browser APIs are involved.
// Run: node tests/test_streaming_chunks.js
'use strict';

const fs = require('fs');
const path = require('path');
const assert = require('assert');

const src = fs.readFileSync(
  path.join(__dirname, '..', 'extension', 'content.js'), 'utf8');
const begin = src.indexOf('/*__PURE_BEGIN__*/');
const end = src.indexOf('/*__PURE_END__*/');
assert(begin !== -1 && end !== -1 && end > begin, 'pure block markers found');
const factory = new Function(
  src.slice(begin, end)
  + '; return { normalizeReadText, capChunks, splitSentences, planStreamChunks, completionBlockerIndex, isInvalidatedContextError };');
const { normalizeReadText, splitSentences, planStreamChunks: planRaw,
        completionBlockerIndex, isInvalidatedContextError } = factory();
// Mirror the real caller: the bubble text is normalized before planning.
const planStreamChunks = (committed, current, opts) =>
  planRaw(committed, normalizeReadText(current), opts);

let passed = 0;
function check(name, fn) {
  fn();
  passed++;
  console.log('ok -', name);
}

// (1) Japanese text growing sentence by sentence: the first sentence
// is committed as soon as its 。 lands; the rest follows on later
// growth, and the completion remainder is just the final sentence.
check('japanese sentence-by-sentence growth', () => {
  let r = planStreamChunks('', '今日はいい天気ですね');
  assert.deepStrictEqual(r.chunks, []);
  assert.strictEqual(r.committedText, '');
  assert.strictEqual(r.fallback, false);

  r = planStreamChunks(r.committedText, '今日はいい天気ですね。次に');
  assert.deepStrictEqual(r.chunks, ['今日はいい天気ですね。']);
  assert.strictEqual(r.committedText, '今日はいい天気ですね。');

  const full = '今日はいい天気ですね。次に、買い物へ行きます。以上です';
  r = planStreamChunks(r.committedText, full);
  assert.deepStrictEqual(r.chunks, ['次に、買い物へ行きます。']);
  // Completion remainder (what speakStreamRemainder would enqueue):
  const remainder = full.slice(r.committedText.length).trim();
  assert.strictEqual(remainder, '以上です');
  assert.deepStrictEqual(splitSentences(remainder), ['以上です']);
});

// (2) A short first chunk is committed at the first strong boundary.
check('short first chunk committed', () => {
  const r = planStreamChunks('', 'うん。わかった');
  assert.deepStrictEqual(r.chunks, ['うん。']);
  assert.strictEqual(r.committedText, 'うん。');
});

// (3) English decimals / versions are never split.
check('english decimals not split', () => {
  let r = planStreamChunks('', 'The ratio is 3.5 today');
  assert.deepStrictEqual(r.chunks, []);
  assert.strictEqual(r.fallback, false);
  r = planStreamChunks('', 'Version 0.2.4 is out now');
  assert.deepStrictEqual(r.chunks, []);
  // ...but a real sentence end after a decimal still commits.
  r = planStreamChunks('', 'It is 3.5. Now we go');
  assert.deepStrictEqual(r.chunks, ['It is 3.5.']);
  assert.deepStrictEqual(splitSentences('The ratio is 3.5 today.'),
    ['The ratio is 3.5 today.']);
});

// (4) A long fragment with only 、 gets one mid cut at the last 、
// at or before 80 chars; the rest stays open.
check('long fragment mid cut at 、', () => {
  const head = 'あ'.repeat(50) + '、';
  const tail = 'い'.repeat(80);
  const text = head + tail; // 131 chars, no strong boundary
  const r = planStreamChunks('', text);
  assert.deepStrictEqual(r.chunks, [head]);
  assert.strictEqual(r.committedText, head);
  // The remaining 80 chars are under the limit: no further cut.
  const r2 = planStreamChunks(r.committedText, text);
  assert.deepStrictEqual(r2.chunks, []);
});

// (5) A revised prefix signals fallback and commits nothing more.
check('revised prefix falls back', () => {
  const r1 = planStreamChunks('', 'こんにちは。次の文です');
  assert.deepStrictEqual(r1.chunks, ['こんにちは。']);
  const r2 = planStreamChunks(r1.committedText, 'こんばんは。次の文です。');
  assert.strictEqual(r2.fallback, true);
  assert.deepStrictEqual(r2.chunks, []);
  assert.strictEqual(r2.committedText, r1.committedText);
});

// (6) An unclosed code fence blocks commits and mid cuts past it.
check('unclosed code fence blocks cuts', () => {
  const code = '```js\n' + 'あ'.repeat(50) + '、' + 'い'.repeat(100);
  const text = '説明です。' + code;
  const r = planStreamChunks('', text);
  assert.deepStrictEqual(r.chunks, ['説明です。']);
  assert.strictEqual(r.committedText, '説明です。');
  // A sentence-looking string inside the fence is not committed either.
  const r2 = planStreamChunks('', '```\nコードです。続きはまだ');
  assert.deepStrictEqual(r2.chunks, []);
  assert.strictEqual(r2.committedText, '');
});

// Extra: thousands separators are not treated as cut points.
check('no cut inside 1,000-style numbers', () => {
  const text = '金額は1,000円です' + 'あ'.repeat(130);
  const r = planStreamChunks('', text);
  assert.deepStrictEqual(r.chunks, []);
});

// (7) The FIRST mid-cut of a bubble fires early: a ~70-char open tail
// (over the 60-char first limit, under the conservative 120) is cut
// at its 、 instead of waiting for a strong boundary.
check('first mid cut fires early at 60 chars', () => {
  const head = 'あ'.repeat(40) + '、';
  const text = head + 'い'.repeat(29); // 70 chars, no strong boundary
  const r = planStreamChunks('', text);
  assert.strictEqual(r.fallback, false);
  assert.deepStrictEqual(r.chunks, [head]);
  assert.strictEqual(r.committedText, head);
  assert.strictEqual(r.midCutUsed, true);
  // The identical tail would NOT be cut once a mid-cut was used.
  const r2 = planStreamChunks('', text, { midCutUsed: true });
  assert.deepStrictEqual(r2.chunks, []);
  assert.strictEqual(r2.committedText, '');
});

// (8) After a mid-cut was used, the conservative 120-char limit is
// back: a ~100-char tail waits, and only a tail past 120 cuts again.
check('later mid cuts use the conservative 120 limit', () => {
  const tail100 = 'あ'.repeat(50) + '、' + 'い'.repeat(49); // 100 chars
  const r = planStreamChunks('', tail100, { midCutUsed: true });
  assert.deepStrictEqual(r.chunks, []);
  assert.strictEqual(r.committedText, '');
  assert.strictEqual(r.midCutUsed, true);

  // Chained on a real first cut: the bubble's remaining tail grows
  // to 100 chars and still waits...
  const head = 'あ'.repeat(40) + '、';
  const first = planStreamChunks('', head + 'い'.repeat(29));
  assert.strictEqual(first.midCutUsed, true);
  const grown = head + 'い'.repeat(29) + 'う'.repeat(50) + '、'
    + 'え'.repeat(20); // tail after head: 100 chars
  const r2 = planStreamChunks(first.committedText, grown,
                              { midCutUsed: first.midCutUsed });
  assert.deepStrictEqual(r2.chunks, []);
  assert.strictEqual(r2.committedText, first.committedText);
  // ...until it passes 120, when the conservative cut fires.
  const r3 = planStreamChunks(first.committedText, grown + 'お'.repeat(30),
                              { midCutUsed: first.midCutUsed });
  assert.deepStrictEqual(r3.chunks,
    ['い'.repeat(29) + 'う'.repeat(50) + '、']);
});

// (9) The FIRST mid-cut may take a very early 、: in a tail whose
// first 、 sits ~20 chars in (below the usual 30-char minimum
// head), the first chunk ends at that early 、, so a short head can
// be synthesized while the rest of the sentence is still streaming.
// Once a mid-cut was used, the same shape does not cut early (it is
// under the conservative 120 limit and simply waits).
check('first mid cut takes an early 、', () => {
  const head = '今の声は新しい調整版で読まれているはずで、';
  const text = head
    + '続く長い文は途中の読点で一度区切られて、'
    + '先に合成が始まるから、前よりは間が詰まって聴こえるんじゃないかと思うんだけど、'
    + '実際のところは確かめてもらうのが一番だね'; // still streaming: no 。
  assert(text.length > 60 && text.length <= 120);
  const r = planStreamChunks('', text);
  assert.strictEqual(r.fallback, false);
  assert.deepStrictEqual(r.chunks, [head]);
  assert.strictEqual(r.committedText, head);
  assert.strictEqual(r.midCutUsed, true);
  // The identical text is not cut at all once a mid-cut was used.
  const r2 = planStreamChunks('', text, { midCutUsed: true });
  assert.deepStrictEqual(r2.chunks, []);
  assert.strictEqual(r2.committedText, '');
  assert.strictEqual(r2.midCutUsed, true);
});

// ---- Ordering guarantee (completionBlockerIndex) ----
// A turn split by a mid-message attachment becomes several agent
// segments in document order; each segment's completion speak must
// wait until every earlier pending segment has been read, so the
// FIFO playback queue receives one message's chunks in text order.

// (10) A later segment is blocked by an earlier pending segment.
check('later segment waits for a pending earlier segment', () => {
  const segs = [
    { agent: true, pending: true, read: false },  // still settling
    { agent: true, pending: true, read: false },  // wants to speak
  ];
  assert.strictEqual(completionBlockerIndex(segs, 1), 0);
  // The first segment itself is never blocked.
  assert.strictEqual(completionBlockerIndex(segs, 0), -1);
});

// (11) Once the earlier segment has been read, the later one goes.
check('later segment proceeds once the earlier is read', () => {
  const segs = [
    { agent: true, pending: true, read: true },
    { agent: true, pending: true, read: false },
  ];
  assert.strictEqual(completionBlockerIndex(segs, 1), -1);
});

// (12) A non-text segment (the attachment itself) between two text
// segments neither blocks nor is waited on: it is not an agent text
// segment expecting to speak (pending: false / already read).
check('attachment segment in the middle does not block', () => {
  const segs = [
    { agent: true, pending: true, read: true },   // text before
    { agent: false, pending: false, read: true }, // attachment card
    { agent: true, pending: true, read: false },  // text after
  ];
  assert.strictEqual(completionBlockerIndex(segs, 2), -1);
});

// (13) A segment whose streaming fell back is still pending until
// its completion remainder has been enqueued (read), so a following
// segment cannot overtake the revised text.
check('fallback segment blocks until its remainder is read', () => {
  const segs = [
    { agent: true, pending: true, read: false }, // fell back, unsettled
    { agent: true, pending: true, read: false },
  ];
  assert.strictEqual(completionBlockerIndex(segs, 1), 0);
  segs[0].read = true; // remainder enqueued
  assert.strictEqual(completionBlockerIndex(segs, 1), -1);
});

// (14) User segments and already-read history never block, and an
// earlier segment that is not expected to speak (never armed, e.g.
// loaded history) does not block either.
check('user and non-pending segments never block', () => {
  const segs = [
    { agent: false, pending: true, read: false }, // user bubble
    { agent: true, pending: false, read: false }, // history, not armed
    { agent: true, pending: true, read: false },  // wants to speak
  ];
  assert.strictEqual(completionBlockerIndex(segs, 2), -1);
});

// (15) The blocker reported is the EARLIEST pending segment, so a
// three-segment turn unblocks strictly in document order.
check('earliest pending segment is the blocker', () => {
  const segs = [
    { agent: true, pending: true, read: true },
    { agent: true, pending: true, read: false },
    { agent: true, pending: true, read: false },
  ];
  assert.strictEqual(completionBlockerIndex(segs, 2), 1);
});

// (16) The context guard recognises exactly the error an orphaned
// content script (extension reloaded/updated under it) raises, so
// it can shut down quietly; other errors are not mistaken for it.
check('invalidated-context error recognition', () => {
  assert.strictEqual(
    isInvalidatedContextError(
      new Error('Extension context invalidated.')),
    true);
  assert.strictEqual(
    isInvalidatedContextError(
      new Error('Uncaught Error: Extension context invalidated.')),
    true);
  assert.strictEqual(
    isInvalidatedContextError(new Error('synthesis failed')), false);
  assert.strictEqual(isInvalidatedContextError(null), false);
  assert.strictEqual(isInvalidatedContextError(undefined), false);
  assert.strictEqual(isInvalidatedContextError({}), false);
  assert.strictEqual(
    isInvalidatedContextError({ message: 42 }), false);
});

console.log(`\n${passed} tests passed`);
