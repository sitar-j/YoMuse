# YoMuse（よむーず） 1.00

- A Chromium extension that reads Muse (muse.ai) chats aloud — Muse's replies and your own messages, each with its own voice（Muse（muse.ai）のチャットを読み上げる Chromium 拡張。Muse の返信と自分の発言に、それぞれ別の声を設定できます）
- YoMuse Home gadget integration — sends state and emotion labels (never chat text) to the local YoMuse Home app（YoMuse Home ガジェット連携 — 状態と感情ラベルだけをローカルの YoMuse Home へ送ります。本文は送りません）

### Features（機能）
- Read-aloud button (🔊) on every chat bubble（すべての発言バブルに読み上げボタン）
- Separate voice settings per side — Muse's replies and your messages can use different engines and voices（Muse 側／自分側で、エンジン・声を個別に設定可能）
- Three engine types（3種類のエンジンに対応）:
  - VOICEVOX-compatible local engines: VOICEVOX / AivisSpeech / COEIROINK（VOICEVOX 互換ローカルエンジン）
  - Built-in browser voices (Web Speech API) — no engine needed, multilingual（ブラウザ内蔵の音声 — エンジン不要・多言語対応）
  - OpenAI-compatible API (`/v1/audio/speech`) — e.g. Kokoro-FastAPI locally, or OpenAI itself（OpenAI 互換 API — ローカルの Kokoro-FastAPI や OpenAI 本家など）
- Optional auto-read when a reply completes（返信が完成したら自動で読む設定も可能）
- Master on/off toggle — a floating 🔊/🔇 button in the page and a switch at the top of the popup; OFF stops playback, suppresses auto-read and hides the bubble buttons（読み上げ全体の ON／OFF トグル — 画面右下の 🔊/🔇 ボタンとポップアップ上部のスイッチ。OFF で再生停止・自動読み上げ抑制・バブルボタン非表示）
- The bubble being read pulses gently, and its button turns into a stop button（読み上げ中のバブルが控えめに明滅し、ボタンが停止ボタンに変わります）
- UI in Japanese / English / Korean / Simplified Chinese / Traditional Chinese / French / Spanish / German / Portuguese / Italian, following your browser language（UI はブラウザの言語設定に追随して日本語／英語／韓国語／簡体字中国語／繁体字中国語／フランス語／スペイン語／ドイツ語／ポルトガル語／イタリア語）

### Privacy（プライバシー）
- With a local engine or the built-in voices, the text never leaves your PC（ローカルエンジン／ブラウザ内蔵の音声では、テキストが PC の外に出ることはありません）
- Only if you point the OpenAI-compatible API at a cloud server (e.g. api.openai.com) is text sent to that server（OpenAI 互換 API でクラウドのサーバーを指定した場合に限り、テキストがそのサーバーへ送られます）

### Supported Browsers（対応ブラウザ）
- Brave — verified by the author（作者の環境で動作確認済み）
- Google Chrome / Microsoft Edge — the same package works as-is (Chromium / Manifest V3); other Chromium-based browsers may also work but are unverified（同じパッケージがそのまま動作します。その他の Chromium 系ブラウザは動作する可能性がありますが未検証です）
- Firefox — not supported yet（現在未対応です。近いうちに開発・実装する予定です！）
- Safari — not supported（対応していません）

### Installation（インストール）
1. Download the zip from Releases and unzip it（Releases から zip をダウンロードして展開）
2. Open `brave://extensions` (Brave), `chrome://extensions` (Chrome) or `edge://extensions` (Edge) and turn on Developer mode（拡張機能のページでデベロッパーモードを ON）
3. Choose "Load unpacked" and select the unzipped folder（「パッケージ化されていない拡張機能を読み込む」で展開したフォルダを選択）
4. If you use a VOICEVOX-compatible engine, start it first（VOICEVOX 互換エンジンを使う場合は、先にエンジンを起動してください）

### Usage（使い方）
- Click the 🔊 button on a bubble to read it; click again (or press `Alt+Shift+S`) to stop（バブルの 🔊 をクリックで読み上げ。再度クリック、または `Alt+Shift+S` で停止）
- The floating button at the bottom-right of the page toggles reading on/off as a whole（画面右下のボタンで、読み上げ全体を ON／OFF できます）
- Open the popup from the toolbar icon to set each side's voice（ツールバーのアイコンから、側ごとの声を設定）:
  - Engine type / engine URL / speaker or voice（エンジンの種類／エンジン URL／話者または音声）
  - Speed / volume / pause between sentences（速さ／音量／文の間）
  - Auto-read on/off（自動読み上げの ON／OFF）
- Default engine endpoints（既定のエンジン接続先）: VOICEVOX `http://127.0.0.1:50021` / AivisSpeech `http://127.0.0.1:10101` / COEIROINK `http://127.0.0.1:50032` / Kokoro-FastAPI `http://127.0.0.1:8880/v1`

### Known Issues（既知の問題）
- Does not work inside the official Muse extension's side panel — extension pages are isolated from other extensions. Use muse.ai in a normal tab（Muse 公式拡張のサイドパネル内では動作しません。muse.ai を通常のタブで開いてください）
- If Muse's page structure changes, bubble detection may break（Muse の画面構造が変わると、発言の検出が壊れる場合があります）
- Text preprocessing is minimal; code blocks, tables and formulas may not read well（テキスト前処理は最小限で、コード・表・数式は読みが崩れる場合があります）
- With the built-in voices and the OpenAI-compatible API, volume is capped at 100%（ブラウザ内蔵の音声と OpenAI 互換 API では、音量は 100% が上限です）
- VOICEVOX may insert a small pause around alphabet runs — that is engine-side prosody（VOICEVOX では英字の前後に小さなポーズが入ることがあります。エンジン側の仕様です）

### License（ライセンス）
- MIT License - See the LICENSE file for details.（詳細は LICENSE ファイルを参照）

### Author（作者）
- sitar-j
- Unofficial personal extension; not affiliated with Meta.（非公式の個人用拡張です。Meta とは関係ありません）
