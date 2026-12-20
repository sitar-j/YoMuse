# YoMuse 1.10 インストール案内

YoMuse は2つの部品で動きます。

1. **ブラウザ拡張 YoMuse**（`extension/` フォルダ）— Muse のチャットを
   読み上げ、アバターへ状態と感情ラベルを送ります。本文は送りません。
2. **ガジェット YoMuse Home**（Windows: `YoMuse.exe` / Linux: `YoMuse`）—
   アバターの住処、ひとこと、音声エンジン等の同時起動を担います。

## 手順

### 1. YoMuse Home を起動する
1. 新しい空フォルダに展開し、Windowsは `YoMuse.exe`、Linuxは `./YoMuse` を実行します
   （実行権限が無い場合は `chmod +x YoMuse`）。
   既存フォルダへ上書き展開すると、以前の設定・画像・ひとことが残ります。
2. 初期設定ウィザードで、言語、アバター名、レイアウト、標準画像、
   喜び／怒り／哀しみ／微笑みの画像（任意）、チャット窓、
   Muse側の音声エンジンを設定します。
3. ひとことは任意です。ウィザードの案内で Muse のサイドチャットから
   初期登録するか、後から手動で編集できます。

### 2. ブラウザ拡張 YoMuse を入れる
1. ブラウザで拡張機能ページを開きます
   （Chrome: `chrome://extensions` / Brave: `brave://extensions`）。
2. 「デベロッパーモード」をONにします。
3. 「パッケージ化されていない拡張機能を読み込む」で
   `extension/` フォルダを選びます。
4. muse.ai を開くと、ウィザードまたは設定に接続が表示されます。
5. Muse側／自分側の音声は、YoMuse Home の設定「音声」タブでも
   拡張ポップアップでも変更でき、双方向に同期します。

### 3. ひとこと連携（任意）
設定 → ひとこと連携 の説明に従い、Muse でサイドチャットを新規作成して
定義文を投稿すると、ひとことが定期的に届きます。
自動連携は100%を保証しません。届かない時は JSON ダウンロード用プロンプトや
直接編集が使えます。

## 注意
- 音声エンジン（VOICEVOX / AivisSpeech / COEIROINK 等）は別途インストールが必要です。
- ローカル音声エンジンを使う場合、読み上げテキストはPC内のエンジンにだけ
  送られます。OpenAI互換APIでクラウドサーバーを指定した場合に限り、
  テキストがそのサーバーへ送られます。
- Linux 版は exe の代わりに `./YoMuse` を使ってください。文字が □ になる場合は
  CJK フォント不足です（`sudo apt install -y fonts-noto-cjk`）。
- バージョン情報は設定画面下部の「このソフトウェアについて」から確認できます。


対応ブラウザは Chromium 系（Brave / Chrome / Edge）です。Firefoxには対応していません。ブラウザ欄が空欄の場合は Brave／Chrome／Edge を自動検出します。

---

# YoMuse 1.10 Installation (English)

YoMuse has two parts:

1. **YoMuse browser extension** (`extension/` folder) — reads Muse chats
   aloud and sends state/emotion labels to the avatar. Chat text is not sent.
2. **YoMuse Home gadget** (Windows: `YoMuse.exe` / Linux: `YoMuse`) — the avatar's home,
   one-liners, and simultaneous launching of voice engines.

## Steps

### 1. Start YoMuse Home
1. Extract into a new empty folder and run `YoMuse.exe` on Windows,
   or `./YoMuse` on Linux (if it will not run, `chmod +x YoMuse` first).
   Extracting over an existing folder keeps your settings, images, and lines.
2. The setup wizard walks you through language, avatar name, layout,
   standard image, optional emotion images, the chat window, and the
   Muse-side voice engine.
3. One-liners are optional; register them from a Muse side chat as the
   wizard explains, or edit them manually later.

### 2. Install the YoMuse extension
1. Open your browser's extensions page
   (Chrome: `chrome://extensions` / Brave: `brave://extensions`).
2. Turn on Developer mode.
3. Choose "Load unpacked" and select the `extension/` folder.
4. Open muse.ai; the wizard/settings will show the connection.
5. Voice settings can be changed in YoMuse Home's Voice tab or in the
   extension popup; they sync both ways.

### 3. One-liner sync (optional)
Follow Settings → One-liner sync: create a side chat in Muse and post
the definition text, and one-liners will arrive periodically.
Auto-sync is not guaranteed; the JSON-download prompt and direct editing
are fallbacks.

## Notes
- Voice engines (VOICEVOX / AivisSpeech / COEIROINK, etc.) are installed
  separately.
- With a local engine, read-aloud text goes only to the engine on your PC.
  Only if you point the OpenAI-compatible API at a cloud server is text
  sent there.
- On Linux, use `./YoMuse` instead of the exe. If characters render as □,
  CJK fonts are missing (`sudo apt install -y fonts-noto-cjk`).
- Version info is under "About this software" in Settings.

Supported browsers: Chromium-based (Brave / Chrome / Edge).
Firefox is not supported.
A blank browser field auto-detects Brave, Chrome, or Edge.
