# Avatar pack sample（アバターパックのサンプル）

A template for importing avatar images in bulk.（アバター画像をまとめて取り込むためのテンプレートです）

## How to use（使い方）

1. Copy this folder anywhere and put your images in it.（このフォルダを好きな場所にコピーして、画像を入れてください）
2. Edit `avatar-pack.json`: keys are emotion names, values are image file names relative to this folder.（`avatar-pack.json` を編集します。キーは感情名、値はこのフォルダからの相対パスです）
3. In YoMuse Home, open Settings → Emotions & Images and import the pack.（YoMuse Home の設定 → 感情と画像から取り込んでください）

## Notes（注意）

- Multiple images per emotion are fine: `"joy": ["joy1.png", "joy2.png"]`（1つの感情に複数枚登録できます）
- Subfolders are fine too: `"neutral": ["neutral/n1.png"]`（サブフォルダも使えます）
- Standard emotions: `neutral` / `joy` / `anger` / `sadness` / `smile`, plus `thinking` for the thinking state.（標準感情は5種＋思考中の `thinking`）
- The empty entries (`shy`, `surprise`, ...) are Extra emotions, opt-in in Settings. Fill in only the ones you use; empty or missing entries are ignored.（空の項目はExtra感情です。使うものだけ埋めてください。空や未記載は無視されます）
- Existing registrations are kept; duplicates are skipped.（既存の登録は残り、重複はスキップされます）
