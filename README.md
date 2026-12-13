# YoMuse 1.00

**ダウンロード / Download:** [GitHub Releases](https://github.com/sitar-j/YoMuse/releases) （`YoMuse-Win.zip` / `YoMuse-Linux.zip`、解凍すると `yomuse/` フォルダが出ます）

YoMuse は、Muse のチャットを読み上げるブラウザ拡張と、
アバターの住処であるガジェット **YoMuse Home** で構成されます。

- ブラウザ拡張 **YoMuse** — Muse 側／自分側で別の声を設定して読み上げ、
  状態と感情ラベルだけを YoMuse Home へ送ります。本文は送りません。
- ガジェット **YoMuse Home** — アバター窓、ひとこと、設定UI、
  状態サーバ、同時起動ランチャーを担います。
- UI言語: 日本語／英語／韓国語／簡体字中国語／繁体字中国語／
  フランス語／スペイン語／ドイツ語／ポルトガル語／イタリア語
  （システム設定または個別選択）


## 動かし方

Windows: `YoMuse-Win.zip` を解凍し、`yomuse/YoMuse.exe` を実行（Python不要）。
Linux: `YoMuse-Linux.zip` を解凍し、`yomuse/YoMuse` を実行（必要なら `chmod +x YoMuse`）。

Linux / ソースから:

```bash
pip install -r requirements.txt
python app.py            # 通常起動（チャット窓も開く）
python app.py --no-chat  # チャット窓を開かない
python app.py --wizard   # 初期設定ウィザードを再実行
```

- 設定は初回起動後に `config.json` へ保存されます（アプリと同じフォルダ）。
- ひとことは `lines.json`（無ければ `lines.default.json` から初期化）。
- 感情辞書は `dictionary.json`（無ければ `dictionary.default.json`）を
  `GET http://127.0.0.1:8931/dictionary` で YoMuse 拡張へ配布します。
- アイコンは、登録済みの標準画像があればそれを使い、無ければ
  YoMuse の汎用アイコンを使います。

## YoMuse 連携プロトコル（localhost のみ）

- `POST /state` — `{state, emotion, intensity, source, chat_id}`
  state は idle/thinking/speaking。感情解析は拡張内で行い、
  本文はブラウザの外に出ません（ラベルだけが届きます）。
- `POST /lines` — `{version, lines:[{text, emotion, scene}]}`。
  トリガー自動連携の受け口（ベストエフォート）。ロック済み文面は保護されます。
- `GET /state` / `GET /dictionary` / `GET /health`
- `GET /extension-settings` / `POST /extension-settings` —
  Muse側／自分側の音声設定を拡張と双方向同期します（最後の変更が勝ちます）。

## exe 化（Windows）/ Linux 配布

PyInstaller はクロスビルドできないため OS ごとに固めます
（GitHub Actions のマトリクスビルド想定）。

```bash
pip install pyinstaller
pyinstaller --noconfirm --windowed --name YoMuseHome app.py
# lines.default.json / dictionary.default.json / icon.png / extension/ を同梱すること
```

## 1.00 の範囲

入っている: アバター窓＋レイアウト6種、状態連動、任意の思考中画像、アニメーションGIF/WebP、標準5感情＋Extra感情、
画像登録、チャット別ベース感情、ひとこと編集＋ロック＋インポート/エクスポート、
同時起動アプリ登録、チャット窓自動起動と位置の記憶、
定義文/変更/停止/ダウンロード用プロンプト生成、トレイ常駐、
呼吸（既定）／Ken Burns／なしの動き、複数選択の切替エフェクト、
ダーク／ライト／システム設定テーマ、表示項目と大きさの簡易設定、
Muse側／自分側の音声設定タブ、主要言語UI、このソフトウェアについて。

次のバージョン候補: Firefox対応、フォント・色・グラデーション・固定文字・
ドラッグによるレイアウト直接編集。


対応ブラウザは Chromium 系（Brave / Chrome / Edge）です。Firefoxは現在未対応です。近いうちに開発・実装する予定です！ブラウザ欄が空欄の場合は Brave／Chrome／Edge を自動検出します。

## ブラウザ拡張だけ使う場合

`extension/` フォルダを、ブラウザの拡張機能ページから
「パッケージ化されていない拡張機能を読み込む」で指定してください。
ガジェット無しでも読み上げは動作します。

## クレジット

制作者: sitarj と lucy
Muse と、その開発チームへの感謝と敬意を込めて。

---

# YoMuse 1.00 (English)

YoMuse consists of a browser extension that reads Muse chats aloud
and **YoMuse Home**, an avatar gadget.

- **YoMuse extension** — separate voices for the Muse side and your side
  (VOICEVOX / AivisSpeech / COEIROINK / browser voices / OpenAI-compatible
  API). With a local engine, text never leaves your PC. Only state and
  emotion labels are sent to YoMuse Home; chat text is not.
- **YoMuse Home gadget** — avatar window reacting to thinking, speaking,
  and emotions (5 standard + 22 extra), one-liners, weather, settings UI,
  and a simultaneous-launch helper for voice engines.
- UI languages: Japanese, English, Korean, Simplified/Traditional Chinese,
  French, Spanish, German, Portuguese, Italian.

## Run

Windows: extract `YoMuse-Win.zip` and run `yomuse/YoMuse.exe` (no Python needed).
Linux: extract `YoMuse-Linux.zip` and run `yomuse/YoMuse` (`chmod +x YoMuse` if needed).

Linux / from source:

```bash
pip install -r requirements.txt
python app.py            # normal start (opens the chat window too)
python app.py --no-chat  # without the chat window
python app.py --wizard   # rerun the setup wizard
```

## Extension only

Load the `extension/` folder from your browser's extensions page
("Load unpacked"). Read-aloud works without the gadget.

Supported browsers: Chromium-based (Brave / Chrome / Edge).
Firefox is not supported yet; it is planned soon!

Created by sitarj & lucy.
With gratitude and respect to Muse and its development team.
