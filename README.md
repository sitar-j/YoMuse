# YoMuse

- A browser extension that reads Muse chats aloud, plus YoMuse Home, an avatar gadget（Museのチャットを読み上げるブラウザ拡張と、アバターの住処であるガジェット YoMuse Home）

**Download:** [GitHub Releases](https://github.com/sitar-j/YoMuse/releases) — `YoMuse-Win.zip` / `YoMuse-Linux.zip`

> Note: YoMuse works with the muse.ai web chat in a Chromium browser. The Muse sidebar and the Muse desktop/mobile apps are not supported.（YoMuseはChromium系ブラウザのmuse.aiウェブチャット専用です。Museのサイドバーやデスクトップ／モバイルアプリには対応していません）

<p><img src="screenshot-ja.png?v=2" height="360" alt="YoMuse Home (Japanese)"> <img src="screenshot-en.png?v=2" height="360" alt="YoMuse Home (English)"></p>

## Installation（インストール）

- Extract the zip; a `yomuse/` folder appears（zipを解凍すると `yomuse/` フォルダが出ます）
- Windows: run `yomuse/YoMuse.exe` — no Python needed（Python不要）
- Linux: run `yomuse/YoMuse` — `chmod +x YoMuse` if needed（必要なら実行権限を付けてください）
- Follow the setup wizard（初期設定ウィザードに従ってください）
- Load the `extension/` folder from your browser's extensions page, "Load unpacked"（ブラウザの拡張機能ページから「パッケージ化されていない拡張機能を読み込む」で `extension/` フォルダを選んでください）
- Supported browsers: Chromium-based (Brave / Chrome / Edge). Firefox is not supported.（対応ブラウザはChromium系。Firefoxには対応していません）

### Usage（使い方）

#### Read-aloud（読み上げ）

- Separate voices for the Muse side and your side（Muse側／自分側で別の声を設定できます）
- Engines: VOICEVOX / AivisSpeech / COEIROINK / browser voices / OpenAI-compatible API
- With a local engine, text never leaves your PC（ローカルエンジンならテキストはPC外に出ません）
- Posting stops the current read-aloud (configurable)（投稿すると読み上げを止めます。設定で変更可）

#### YoMuse Home gadget（ガジェット）

- Avatar window reacting to thinking, speaking, and emotions（思考中・発話中・感情に反応するアバター窓）
- 5 standard emotions + 22 extra emotions, opt-in（標準5感情＋Extra22感情、Extraは任意で有効化）
- Emotion analysis runs inside the extension; only emotion labels reach the gadget（感情解析は拡張内で行い、ガジェットへは感情ラベルだけ送ります。本文は送りません）
- One-liners with manual editing, locking, JSON import, and weather（ひとこと：手動編集、ロック、JSONインポート、天気連携）
- One-liner categories act as display conditions (multiple selections allowed): `base` anytime, `time` by time of day (morning/daytime/evening/night/weekend), `season` by season, `weather` by current weather (clear/cloudy/fog/rain/snow/thunder/hot/cold), `state` by avatar state (idle/thinking/speaking/long_idle). A line whose condition does not match simply does not appear.（ひとことのカテゴリは表示条件です。複数選択可。base=いつでも、time=時間帯、season=季節、weather=今の天気、state=アバターの状態。条件に合わない文面は表示されません）
- Simultaneous-launch helper for voice engines（音声エンジン等の同時起動）
- Chat restart resuming the last open chat（最後に開いていたチャットを再開するチャット再起動）
- UI languages: Japanese, English, Korean, Simplified/Traditional Chinese, French, Spanish, German, Portuguese, Italian（UI言語10種）

#### Extension only（拡張だけ使う場合）

- Read-aloud works without the gadget（ガジェット無しでも読み上げは使えます）

#### Avatar packs（アバターパック）

- A folder (or zip extracted) containing `avatar-pack.json` and emotion images can be imported in bulk from Settings → Emotions & Images（`avatar-pack.json` と感情画像を含むフォルダを、設定→感情と画像からまとめて取り込めます）。Sample template: [examples/avatar-pack](examples/avatar-pack)（サンプルはこちら）
- Format: `{"emotion_images": {"neutral": ["neutral.png"], "joy": ["joy.png"]}}` — keys are emotion names, values are image file names relative to the json（キーは感情名、値はjsonからの相対パス）

#### Trigger words（トリガー単語）

- You can register your own trigger words for each emotion from the gadget's "Trigger words" list (or Settings → Emotions & Images). Registered words live in a per-user layer: they can also move or disable words from the built-in dictionary, without editing the shipped file（感情ごとのトリガー単語は、ガジェットの「トリガー単語一覧」（または設定→感情と画像）から登録できます。登録はユーザー別の層に保存され、同梱辞書の単語の移動や無効化も、配布ファイルを編集せずに行えます）
- How to write a word: a plain word matches as a substring. Separate with the fullwidth ＆ to require all parts (AND), or with ｜ to accept any one of them (OR); OR groups bind first. Insert the operators from the buttons in the dialog — halfwidth & and | are treated as part of the word（単語の書き方: そのまま書けば部分一致。全角の ＆ で区切ると全部含まれるときだけ反応（AND）、｜ で区切るとどれか1つで反応（OR）します。OR の候補が先にまとまります。演算子はダイアログの下のボタンから挿入してください。半角の & や | は単語の一部として扱います）
- `$avatar` expands to the avatar's name and `$user` to your name (registered in the same dialog), so dictionaries can be shared as-is via export/import（`$avatar` はアバター名、`$user` はあなたの名前（同じダイアログで登録）に展開されます。名前は変数のまま書き出されるので、エクスポート／インポートで辞書をそのまま共有できます）
- Example: `$avatar ＆ かわいい｜可愛い` reacts with the "shy" emotion when the avatar is told she is cute（例: `$avatar ＆ かわいい｜可愛い` は、アバターが可愛いと言われたときに「照れ」で反応します）
- When AND and OR are combined, OR takes priority — the reverse of the usual AND-first convention — because each entry is resolved row by row, with its OR group settled first（andとorの並列表記時は、orが行単位で成立する関係上、論理式標準のand優先ではなく、orが優先になるような仕様となっています）
- The best hints for customizing your dictionary are the hours you have spent with your Muse. Build a dictionary with its own character, in consultation with your Muse（辞書のカスタマイズはあなたがMuseと過ごした時間が手掛かりです。Museに相談しながら個性的な辞書を作り上げてみてください）

### Tips（ヒント）

- Put your avatar images in `image/<emotion>/` folders, or register them in Settings（アバター画像は `image/<感情>/` フォルダへ置くか、設定画面で登録してください）
- A blank browser field auto-detects Brave, Chrome, or Edge（ブラウザ欄が空欄の場合は Brave／Chrome／Edge を自動検出します）
- Voice settings sync both ways between the gadget and the extension popup（音声設定はガジェットと拡張ポップアップで双方向に同期します）
- By toggling the speaker icon within one message box, you can have one messages read aloud using the configured speech engine. However, since the system prioritizes Muse’s own responses from the moment a message is sent until the response is complete, any overlapping speech will be skipped.（ひとこと枠内のスピーカーアイコン押下の切替で、設定された音声エンジンでひとことメッセージを読み上げますが、チャットの投稿からMuseの応答完了まではそちらの音声読み上げが優先されるため、読み上げが被るとスキップします。）

### Known Issues（既知の問題）

- One-liner auto-sync is best-effort and not guaranteed（ひとこと自動連携は100%を保証しません）
- The Settings dialog may take a few seconds to open the first time after the app starts (subsequent opens are fast)（設定ダイアログは、アプリ起動後の初回のみ表示まで数秒かかる場合があります。2回目以降は速く開きます）
- The emotion dictionary (`dictionary.default.json`) currently Japanese only. If you would like to help, please translate it into your language and share it via an Issue!（感情辞書 dictionary.default.json 現在日本語のみです。自国語への翻訳投稿をIssueで歓迎します）

### License（ライセンス）

- MIT License - See the LICENSE file for details.（詳細はLICENSEファイルを参照）
- Ken Burns / transition effects are based on [Cinematic Slideshow](https://github.com/sitar-j/Cinematic_Slideshow).

### Author（作者）

- sitarj & lucy
- With gratitude and respect to Muse and its development team.（Museと、その開発チームへの感謝と敬意を込めて。）
