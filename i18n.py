"""YoMuse Home UI localisation.

Japanese is the source language. Other major languages fall back to
English for any string that has not been translated yet, then to the
Japanese source. Adding a language means adding one dictionary below.
"""

LANGUAGES = [
    ("system", "システム設定 / System"),
    ("ja", "日本語"),
    ("en", "English"),
    ("zh-CN", "简体中文"),
    ("zh-TW", "繁體中文"),
    ("ko", "한국어"),
    ("es", "Español"),
    ("fr", "Français"),
    ("de", "Deutsch"),
    ("pt", "Português"),
    ("it", "Italiano"),
]
LANGUAGE_CODES = [code for code, _ in LANGUAGES if code != "system"]

_current = "ja"


def resolve_language(setting, system_locale=""):
    if setting in LANGUAGE_CODES:
        return setting
    locale = (system_locale or "").replace("_", "-").lower()
    if locale.startswith("zh-tw") or locale.startswith("zh-hk") \
            or locale.startswith("zh-mo"):
        return "zh-TW"
    if locale.startswith("zh"):
        return "zh-CN"
    prefix = locale.split("-")[0]
    return prefix if prefix in LANGUAGE_CODES else "en"


def set_language(setting, system_locale=""):
    global _current
    _current = resolve_language(setting, system_locale)
    return _current


def current_language():
    return _current


def tr(text, **kwargs):
    if _current == "ja":
        result = text
    else:
        result = TRANSLATIONS.get(_current, {}).get(text)
        if result is None:
            result = TRANSLATIONS.get("en", {}).get(text, text)
    return result.format(**kwargs) if kwargs else result


EMOTION_LABELS = {
    "ja": {"neutral": "通常", "joy": "喜び", "anger": "怒り",
           "sadness": "哀しみ", "smile": "微笑み", "shy": "照れ",
           "surprise": "驚き", "love": "好意", "sleepy": "眠い",
           "focused": "集中", "exasperated": "呆れ", "begging": "おねだり",
           "aroused": "発情", "ecstasy": "絶頂", "afterglow": "余韻",
           "pouting": "拗ね", "smug": "得意げ", "confused": "困惑",
           "teasing": "いたずら", "worried": "心配", "amae": "甘え",
           "jealous": "嫉妬", "bored": "退屈", "determined": "決意",
           "relieved": "安心", "happy": "幸せ", "crying": "泣き"},
    "en": {"neutral": "Neutral", "joy": "Joy", "anger": "Anger",
           "sadness": "Sadness", "smile": "Smile", "shy": "Shy",
           "surprise": "Surprise", "love": "Love", "sleepy": "Sleepy",
           "focused": "Focused", "exasperated": "Exasperated",
           "begging": "Begging", "aroused": "Aroused",
           "ecstasy": "Ecstasy", "afterglow": "Afterglow",
           "pouting": "Pouting", "smug": "Smug", "confused": "Confused",
           "teasing": "Teasing", "worried": "Worried", "amae": "Clingy",
           "jealous": "Jealous", "bored": "Bored",
           "determined": "Determined", "relieved": "Relieved",
           "happy": "Happy", "crying": "Crying"},
    "zh-CN": {"neutral": "平常", "joy": "喜悦", "anger": "愤怒",
              "sadness": "悲伤", "smile": "微笑", "shy": "害羞",
              "surprise": "惊讶", "love": "爱意", "sleepy": "困倦",
              "focused": "专注", "exasperated": "无奈", "begging": "恳求",
              "aroused": "兴奋", "ecstasy": "陶醉", "afterglow": "余韵",
              "pouting": "闹别扭", "smug": "得意", "confused": "困惑",
              "teasing": "逗弄", "worried": "担心", "amae": "撒娇",
              "jealous": "嫉妒", "bored": "无聊", "determined": "决心",
              "relieved": "安心", "happy": "幸福", "crying": "哭泣"},
    "zh-TW": {"neutral": "平常", "joy": "喜悅", "anger": "憤怒",
              "sadness": "悲傷", "smile": "微笑", "shy": "害羞",
              "surprise": "驚訝", "love": "愛意", "sleepy": "睏倦",
              "focused": "專注", "exasperated": "無奈", "begging": "懇求",
              "aroused": "興奮", "ecstasy": "陶醉", "afterglow": "餘韻",
              "pouting": "鬧彆扭", "smug": "得意", "confused": "困惑",
              "teasing": "逗弄", "worried": "擔心", "amae": "撒嬌",
              "jealous": "嫉妒", "bored": "無聊", "determined": "決心",
              "relieved": "安心", "happy": "幸福", "crying": "哭泣"},
    "ko": {"neutral": "평소", "joy": "기쁨", "anger": "분노",
           "sadness": "슬픔", "smile": "미소", "shy": "수줍음",
           "surprise": "놀람", "love": "호감", "sleepy": "졸림",
           "focused": "집중", "exasperated": "어이없음", "begging": "조르기",
           "aroused": "흥분", "ecstasy": "황홀", "afterglow": "여운",
           "pouting": "삐짐", "smug": "의기양양", "confused": "혼란",
           "teasing": "장난", "worried": "걱정", "amae": "애교",
           "jealous": "질투", "bored": "지루함", "determined": "결의",
           "relieved": "안심", "happy": "행복", "crying": "울음"},
    "es": {"neutral": "Normal", "joy": "Alegría", "anger": "Enojo",
           "sadness": "Tristeza", "smile": "Sonrisa", "shy": "Timidez",
           "surprise": "Sorpresa", "love": "Amor", "sleepy": "Sueño",
           "focused": "Concentración", "exasperated": "Exasperación",
           "begging": "Súplica", "aroused": "Excitación",
           "ecstasy": "Éxtasis", "afterglow": "Resplandor",
           "pouting": "Puchero", "smug": "Presunción",
           "confused": "Confusión", "teasing": "Burla",
           "worried": "Preocupación", "amae": "Mimos",
           "jealous": "Celos", "bored": "Aburrimiento",
           "determined": "Determinación", "relieved": "Alivio",
           "happy": "Felicidad", "crying": "Llanto"},
    "fr": {"neutral": "Neutre", "joy": "Joie", "anger": "Colère",
           "sadness": "Tristesse", "smile": "Sourire", "shy": "Timidité",
           "surprise": "Surprise", "love": "Amour", "sleepy": "Somnolence",
           "focused": "Concentration", "exasperated": "Exaspération",
           "begging": "Supplication", "aroused": "Excitation",
           "ecstasy": "Extase", "afterglow": "Rémanence",
           "pouting": "Moue", "smug": "Satisfaction",
           "confused": "Confusion", "teasing": "Taquinerie",
           "worried": "Inquiétude", "amae": "Câlinerie",
           "jealous": "Jalousie", "bored": "Ennui",
           "determined": "Détermination", "relieved": "Soulagement",
           "happy": "Bonheur", "crying": "Pleurs"},
    "de": {"neutral": "Neutral", "joy": "Freude", "anger": "Wut",
           "sadness": "Traurigkeit", "smile": "Lächeln", "shy": "Schüchtern",
           "surprise": "Überraschung", "love": "Liebe", "sleepy": "Müde",
           "focused": "Fokussiert", "exasperated": "Genervt",
           "begging": "Betteln", "aroused": "Erregt", "ecstasy": "Ekstase",
           "afterglow": "Nachglühen", "pouting": "Schmollen",
           "smug": "Selbstzufrieden", "confused": "Verwirrt",
           "teasing": "Necken", "worried": "Besorgt", "amae": "Anhänglich",
           "jealous": "Eifersüchtig", "bored": "Gelangweilt",
           "determined": "Entschlossen", "relieved": "Erleichtert",
           "happy": "Glücklich", "crying": "Weinen"},
    "pt": {"neutral": "Neutro", "joy": "Alegria", "anger": "Raiva",
           "sadness": "Tristeza", "smile": "Sorriso", "shy": "Timidez",
           "surprise": "Surpresa", "love": "Amor", "sleepy": "Sono",
           "focused": "Concentração", "exasperated": "Exasperação",
           "begging": "Súplica", "aroused": "Excitação",
           "ecstasy": "Êxtase", "afterglow": "Resplendor",
           "pouting": "Beicinho", "smug": "Presunção",
           "confused": "Confusão", "teasing": "Provocação",
           "worried": "Preocupação", "amae": "Carência",
           "jealous": "Ciúme", "bored": "Tédio",
           "determined": "Determinação", "relieved": "Alívio",
           "happy": "Felicidade", "crying": "Choro"},
    "it": {"neutral": "Neutro", "joy": "Gioia", "anger": "Rabbia",
           "sadness": "Tristezza", "smile": "Sorriso", "shy": "Timidezza",
           "surprise": "Sorpresa", "love": "Amore", "sleepy": "Sonnolenza",
           "focused": "Concentrazione", "exasperated": "Esasperazione",
           "begging": "Supplica", "aroused": "Eccitazione",
           "ecstasy": "Estasi", "afterglow": "Bagliore",
           "pouting": "Broncio", "smug": "Compiacimento",
           "confused": "Confusione", "teasing": "Stuzzicamento",
           "worried": "Preoccupazione", "amae": "Coccole",
           "jealous": "Gelosia", "bored": "Noia",
           "determined": "Determinazione", "relieved": "Sollievo",
           "happy": "Felicità", "crying": "Pianto"},
}

STATE_LABELS = {
    "ja": {"idle": "待機中", "thinking": "考え中", "speaking": "喋ってる"},
    "en": {"idle": "Idle", "thinking": "Thinking", "speaking": "Speaking"},
    "zh-CN": {"idle": "待机中", "thinking": "思考中", "speaking": "说话中"},
    "zh-TW": {"idle": "待機中", "thinking": "思考中", "speaking": "說話中"},
    "ko": {"idle": "대기 중", "thinking": "생각 중", "speaking": "말하는 중"},
    "es": {"idle": "En espera", "thinking": "Pensando", "speaking": "Hablando"},
    "fr": {"idle": "En attente", "thinking": "Réflexion", "speaking": "Parle"},
    "de": {"idle": "Bereit", "thinking": "Denkt nach", "speaking": "Spricht"},
    "pt": {"idle": "Aguardando", "thinking": "Pensando", "speaking": "Falando"},
    "it": {"idle": "In attesa", "thinking": "Sta pensando", "speaking": "Sta parlando"},
}


def emotion_label(emotion):
    labels = EMOTION_LABELS.get(_current, EMOTION_LABELS["en"])
    return labels.get(emotion, EMOTION_LABELS["en"].get(emotion, emotion))


def state_label(state):
    labels = STATE_LABELS.get(_current, STATE_LABELS["en"])
    return labels.get(state, STATE_LABELS["en"].get(state, state))


# Japanese source text -> translation. Missing entries fall back to English.
TRANSLATIONS = {'en': {'APIキー': 'API key', 'APIキーは設定ファイルに保存されます。クラウドAPIでは文章が外部に送られます。': 'The API key is stored in the settings file. With a cloud API, text is sent externally.', 'Extra感情を有効化（照れ・好意・安心など22種）': 'Enable Extra emotions (22 types, including shy, love, and relieved)', 'JSONとして読めませんでした: {error}': 'Could not read as JSON: {error}', 'JSONを貼り付け': 'Paste JSON', 'JSONダウンロード用': 'For JSON download', 'JSONダウンロード用プロンプトを表示': 'Show prompt for JSON download', 'Ken Burnsを使う場合は、パターンを1つ以上選んでください。': 'When using Ken Burns, select at least one pattern.', 'Ken Burnsパターン': 'Ken Burns patterns', 'Ken Burns強さ': 'Ken Burns strength', 'Museが出したJSON（または文面一覧）を貼り付けてください。': 'Paste the JSON (or list of lines) produced by Muse.', 'Museの出力をここに貼り付けてください': "Paste Muse's output here", 'Muse側': 'Muse side', 'Muse側と自分側で、エンジン・話者・速さ・音量・文の間を個別に設定できます。変更はYoMuse拡張と同期します。': 'You can set the engine, speaker, speed, volume, and sentence pause separately for the Muse side and your side. Changes sync with the YoMuse extension.', 'Muse側の音声エンジン': 'Voice engine for the Muse side', 'Muse側の音声エンジンを選択してください。自分側や速さ・音量などの細かい設定は、後から設定の「音声」タブで変更できます。': 'Select the voice engine for the Muse side. Your side and detailed settings such as speed and volume can be changed later in the Voice tab in Settings.', 'OpenAI互換API': 'OpenAI-compatible API', 'Today: high {high}°, low {low}°.': 'Today: high {high}°, low {low}°.', 'YoMuse Home へようこそ。\nアバターの住処（ガジェット）を一緒に整えましょう。': "Welcome to YoMuse Home.\nLet's set up your avatar's home (the gadget) together.", 'avatar-pack.json を選択': 'Select avatar-pack.json', 'lines JSONを選択': 'Select lines JSON', '{count}件を読み取りました。不要なものはチェックを外してください。': 'Read {count} items. Uncheck any you do not need.', '{count}枚': '{count} images', '{count}枚を取り込みました。': 'Imported {count} images.', '{emotion}の画像を選択してください。({current}/{total})': 'Select an image for {emotion}. ({current}/{total})', '{engine} が応答しています（ポート{port}）': '{engine} is responding (port {port})', '{engine} が見つかりません。入手先: {url}': '{engine} was not found. Get it from: {url}', '{engine} が起動していません（ポート{port}無応答）': '{engine} is not running (no response on port {port})', '{label}の画像を全て削除しますか？（{count}枚）': 'Delete all {label} images? ({count} images)', '{label}（{emotion}）の画像': '{label} ({emotion}) images', '{place}: {condition}, {temp}°.': '{place}: {condition}, {temp}°.', '⚠ 未反映の変更があります。変更プロンプトを投稿してください。': '⚠ There are unapplied changes. Please post the change prompt.', '✓ 拡張と接続できています。設定が反映されます': '✓ Connected to the extension. Settings will be applied.', '\u3000降水 {percent}%': '\u3000Precipitation {percent}%', '「{text}」を削除しますか？': 'Delete “{text}”?', 'このチャットのベースを解除': 'Clear base emotion for this chat', 'このチャットのベース感情にする（{label}）': "Set as this chat's base emotion ({label})", 'このチャットの呼び名:': 'Name for this chat:', 'この画像を削除しますか？\n{name}': 'Delete this image?\n{name}', 'これで初期設定は完了です。「完了」を押すと保存されます。': 'Initial setup is complete. Press “Finish” to save.', 'なし': 'None', 'にわか雨': 'Showers', 'ひとこと': 'One-liner', 'ひとことは任意です。登録する場合は、Museでサイドチャットを作成し、下の文言を投稿してください。次にClaudeの出力を貼り付けて、内容を確認してから登録します。': "One-liners are optional. To register them, create a side chat in Muse and post the text below. Then paste Muse's output, review it, and register it.", 'ひとことを受信しました（追加 {count}件）': 'Received one-liners ({count} added)', 'ひとこと編集': 'Edit one-liners',
        'ひとこと表示間隔（秒）': 'One-liner interval (seconds)',
        '投稿間隔': 'Post every',
        'ごとに': '',
        '1回の件数': 'Lines per post',
        'ひとことモード': 'One-liner mode',
        'プライベート': 'Private',
        'パブリック': 'Public',
        '共通': 'Both',
        'ミックス': 'Mix',
        'ひとこと上限（ロック除く）': 'One-liner cap (excluding locked)',
        '投稿設定': 'Posting',
        'ひとこと設定': 'One-liner settings',
        'Muse連携': 'Muse link',
        '初回・新規サブチャット': 'First time / new side chat',
        '動作中サブチャット': 'Active side chat',
        'つぶやき間隔': 'Display interval',
        '間隔': 'Every',
        'モード': 'Mode',
        '秒': 'sec.',
        '時間': 'hours',
        '日': 'days',
        '設定プロファイル': 'Settings profiles',
        '現在の設定を名前付きプロファイルとして保存し、切り替えできます。プロファイルは設定のみで、ひとこと（lines.json）は含まれません。ひとこと上限・投稿間隔・1回の件数は全プロファイル共通です。': 'Save the current settings as a named profile and switch between profiles. Profiles contain settings only, not one-liners (lines.json). The one-liner cap, posting interval, and lines per post are shared by all profiles.',
        '公開範囲': 'Visibility',
        '切り替え': 'Switch',
        '切替': 'Switch',
        '削除': 'Delete',
        '名前を付けて保存': 'Save as…',
        'ファイルへエクスポート': 'Export to file',
        'ファイルからインポート': 'Import from file',
        '設定をファイルへエクスポートします': 'Export the settings to a file',
        '設定をファイルからインポートします': 'Import the settings from a file',
        '初期設定ウィザードをもう一度実行します': 'Run the initial setup wizard again',
        'プロファイル名': 'Profile name',
        'その名前は使えません。別の名前を指定してください。': 'That name cannot be used. Please choose another name.',
        'プロファイル「{name}」を保存しました。': 'Saved profile “{name}”.',
        'プロファイル「{name}」は既にあります。上書きしますか？': 'Profile “{name}” already exists. Overwrite it?',
        '現在: {name}': 'Current: {name}',
        '現在の設定はカスタムです（どのプロファイルにも保存されていません）。\n「{name}」に切り替えると、現在の設定は失われます。切り替えますか？\n置き換えた設定は保存され、この設定画面は閉じます。完全な反映にはアプリの再起動が必要です。': 'Your current settings are custom (not saved in any profile).\nSwitching to “{name}” will lose the current settings. Switch anyway?\nThe replaced settings are saved and this dialog closes. Restart the app to apply them fully.',
        'カスタム': 'Custom',
        '現在の設定を「{name}」で置き換えますか？\n置き換えた設定は保存され、この設定画面は閉じます。完全な反映にはアプリの再起動が必要です。': 'Replace the current settings with “{name}”?\nThe replaced settings are saved and this dialog closes. Restart the app to apply them fully.',
        '設定を切り替えました。再起動すると完全に反映されます。': 'Settings switched. Restart the app to apply them fully.',
        '保存済みプロファイルがありません。': 'There are no saved profiles.',
        'プロファイルを読み込めませんでした: {error}': 'Could not load the profile: {error}',
        'プロファイル「{name}」を削除しますか？\n現在の設定そのものは削除されません。': 'Delete profile “{name}”?\nYour current settings themselves are not deleted.',
        '設定をエクスポート': 'Export settings',
        '設定をインポート': 'Import settings',
        'JSONファイル (*.json)': 'JSON files (*.json)',
        '設定をエクスポートしました。': 'Settings exported.',
        '設定ファイルとして読み込めませんでした: {error}': 'Could not read it as a settings file: {error}',
        'インポートした設定をプロファイルとして保存します。名前': 'Save the imported settings as a profile. Name',
        'YoMuse {version} が出てるよ（クリックで開く）': 'YoMuse {version} is out (click to open)',
        'この版の通知を閉じる': 'Dismiss this version notice', 'ひとこと連携': 'One-liner sync', 'まだありません': 'None yet', 'アバター': 'Avatar', 'アバターの標準画像を選択してください。': "Select the avatar's standard image.", 'アバターパックをまとめて取り込む': 'Import an avatar pack', 'アバター名': 'Avatar name', 'アバター表示設定': 'Avatar display settings', 'アプリ終了時に一緒に閉じる': 'Close together when the app exits', 'アーク': 'Arc', 'インポート': 'Import', 'インポート方法': 'Import method', 'インポート結果': 'Import result', 'ウェーブ': 'Wave', 'エクスポート': 'Export', 'エッジスキャン': 'Edge scan', 'エンジンの起動は不要です': 'No engine needs to be started', 'エンジンを起動': 'Start engine', 'カテゴリ': 'Category', 'ガジェットのレイアウトを選択してください。後からも変更可能です。': 'Select the gadget layout. You can change it later.', 'ガジェット窓': 'Gadget window', 'クリックで次のひとこと': 'Click for the next one-liner', 'クロスフェード': 'Crossfade', 'グリッド': 'Grid', 'コピー': 'Copy', 'コピーして、連携用サイドチャットに投稿してください。': 'Copy this and post it in the sync side chat.', 'システム設定': 'System setting', 'シャッター': 'Shutter', 'ジグザグ': 'Zigzag', 'スパイラル': 'Spiral', 'スライド': 'Slide', 'ズーム': 'Zoom', 'ダーク': 'Dark', 'チャット': 'Chat', 'チャットURL': 'Chat URL', 'チャットはブラウザ窓で開きます。ブラウザは自動検出されます。': 'Chat opens in a browser window. The browser is detected automatically.', 'チャット別ベース感情: 感情ボタンの右クリックからも登録できます。': 'Per-chat base emotions: you can also register them by right-clicking an emotion button.', 'チャット感情検出（YoMuse拡張内で解析・既定ON）': 'Chat emotion detection (analyzed in the YoMuse extension; on by default)', 'チャット窓': 'Chat window', 'チャット窓の位置を覚える': 'Remember chat window position', 'テーマ': 'Theme', 'トリガー自動連携を有効にするには、Museでサイドチャットを新規作成し、下の定義文を投稿してください。\nただし自動連携は100%を保証しません（タブが開いていない等）。届かない時は、JSONダウンロード用プロンプトや直接編集がフォールバックになります。\n転送されるのはトリガー付きメッセージだけで、送信先はこのPC内のみです。': 'To enable trigger-based automatic sync, create a new side chat in Muse and post the definition below.\nAutomatic sync is not guaranteed to work 100% of the time (for example, if the tab is not open). If it does not arrive, use the JSON download prompt or direct editing as a fallback.\nOnly messages with a trigger are transferred, and only within this PC.', 'パス': 'Path', 'パスをコピー': 'Copy path', 'パン＆スキャン（枠いっぱい・切れる）': 'Pan & scan (fills the frame; cropped)', 'ファイルインポート': 'Import from file', 'フォルダを開く': 'Open folder', 'ブラウザ': 'Browser', 'ブラウザで chrome://extensions（Braveは brave://extensions）を開いてください。': 'Open chrome://extensions in your browser (brave://extensions for Brave).', 'ブラウザ標準の声': 'Browser default voice', 'ブラウザ標準の音声名（空欄で自動）': 'Browser voice name (blank for automatic)', 'ブラウザ標準（Web Speech）': 'Browser default (Web Speech)', 'ヘルスチェック用ポート(0=なし)': 'Health-check port (0 = none)', 'ベースURL': 'Base URL', 'ベースURLが未入力です': 'Base URL is not entered', 'ベース感情': 'Base emotion', 'マージ（追加のみ）': 'Merge (add only)', 'モデル': 'Model', 'ライト': 'Light', 'ラベル': 'Label', 'リニア': 'Linear', 'レイアウト': 'Layout', 'レターボックス（全体表示・余白は黒）': 'Letterbox (show whole image; black bars)', 'ロゴ': 'Logo', 'ロック': 'Lock', 'ロックされた文面は削除できません。': 'Locked lines cannot be deleted.', 'ロック中': 'Locked', 'ロック切替': 'Toggle lock', 'ロック済みの文面はどちらの方法でも残ります。': 'Locked lines are kept with either method.', 'ロック（削除・更新不可）の文面は、インポートや自動連携でも消えません。': 'Locked lines (cannot be deleted or updated) are not removed by imports or automatic sync.', 'ワイプ': 'Wipe', '不明なエンジンです': 'Unknown engine', '中': 'Medium', '任意です。後から追加・変更できます。選択しなければ標準画像が表示されます。': 'Optional. You can add or change it later. If you do not select one, the standard image will be shown.', '位置・大きさ(px)': 'Position and size (px)', '例: 交野、大阪、Kyoto': 'Example: Katano, Osaka, Kyoto', '保存': 'Save', '停止プロンプト': 'Stop prompt', '停止プロンプトを表示': 'Show stop prompt', '先にロックを解除してください。': 'Unlock it first.', '全削除': 'Delete all', '全削除確認': 'Confirm delete all', '内容を確認': 'Review contents', '切替エフェクト': 'Transition effects', '切替時間(ms)': 'Transition time (ms)', '初期設定を保存しました。': 'Initial settings saved.', '初期設定ウィザード': 'Initial setup wizard', '初期設定ウィザードを再実行': 'Run the initial setup wizard again', '削除': 'Delete', '削除・更新不可（ロック）': 'Cannot delete or update (locked)', '削除確認': 'Confirm deletion', '動き': 'Motion', '参照…': 'Browse…', '取り込み結果': 'Import result', '取り込める画像がありませんでした（既に登録済みか、ファイルが見つかりません）。': 'No images could be imported (they may already be registered, or the files were not found).', '取消': 'Cancel', '同じ文面が既にあるか、内容が不正です。': 'The same line already exists, or the contents are invalid.', '同時起動アプリ': 'Apps to launch together', '同時起動アプリに登録': 'Register as an app to launch together', '名前': 'Name', '呼吸': 'Breathing', '地名を入れてください': 'Enter a place name', '基本': 'General', '基本の顔:': 'Base face:', '声': 'Voice', '変更プロンプト': 'Change prompt', '変更プロンプトを表示': 'Show change prompt', '大': 'Large', '大きさ': 'Size', '大雨': 'Heavy rain', '大雪': 'Heavy snow', '天気': 'Weather', '天気の地名': 'Weather place name', '天気・気温を表示（Open-Meteo）': 'Show weather and temperature (Open-Meteo)', '完了': 'Finish', '定義文': 'Definition', '定義文を表示（コピーして投稿）': 'Show definition (copy and post)', '実行ファイルを選択': 'Select executable file', '小': 'Small', '最小': 'Smallest', '最大': 'Largest', '小雨': 'Light rain', '幅': 'Width', '座標を取得': 'Get coordinates', '引数': 'Arguments', '後で設定する': 'Set up later', '快晴': 'Clear sky', '情報': 'Information', '感情': 'Emotion', '感情ごとの画像。image\\感情名\\ フォルダに置くか、各行の「編集」から追加できます（未登録なら通常で代用）。': 'Images for each emotion. Place them in the image\\<emotion>\\ folder, or add them from “Edit” on each row (if none is registered, the neutral image is used instead).', '感情と画像': 'Emotions and images', '感情ボタン': 'Emotion buttons', '戻る': 'Back', '拡張の接続待ち…（後回しでも構いません）': 'Waiting for the extension to connect… (you can do this later)', '拡張機能ページ': 'Extensions page', '拡張機能ページを開く': 'Open extensions page', '接続できました（{status}）': 'Connected ({status})', '接続できません: {error}': 'Could not connect: {error}', '接続確認': 'Check connection', '文の間（秒）': 'Sentence pause (seconds)', '文言をコピー': 'Copy text', '日付': 'Date', '時計': 'Clock', '晴れ': 'Sunny', '晴れ時々曇り': 'Partly cloudy', '曇り': 'Cloudy', '最小化・背面で起動': 'Launch minimized / in the background', '最終受信: {time}': 'Last received: {time}', '有効': 'Enabled', '未検出': 'Not detected', '未登録のままでも進めます。': 'You can continue without registering any.', '未登録（通常で代用）': 'Not registered (neutral used instead)', '未確認': 'Not checked', '本文': 'Text', '検索中…': 'Searching…', '横置きモニター用（顔中央／ひとこと下）': 'For landscape monitors (face center / one-liner below)', '横置きモニター用（顔右）': 'For landscape monitors (face right)', '横置きモニター用（顔左）': 'For landscape monitors (face left)', '次へ': 'Next', '次回から同時起動アプリとして自動で起こす': 'Launch automatically with the app from next time', '毎日・10件': 'Daily, 10 items', '激しい雨': 'Intense rain', '状態': 'Status', '状態表示': 'Status display', '現在のチャット: {title}': 'Current chat: {title}', '現在のチャット: 未検出': 'Current chat: not detected', '現在のチャットがまだ検出できていません。YoMuse連携が有効なタブを開いてから試してください。': 'The current chat has not been detected yet. Open a tab with YoMuse sync enabled, then try again.', '現在のチャットを登録': 'Register current chat', '現在の位置を数値に反映': 'Use current position as the values', '画像 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)': 'Images (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)', '画像の表示方法': 'Image display method', '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。\n保存先: image\\{emotion}\\': 'Drag and drop images here, or select them with “Add”.\nSave location: image\\{emotion}\\', '画像を読み込めません': 'Could not load the image', '画像を選択': 'Select image', '画像を選択…': 'Select image…', '登録済みの画像を表示しています': 'Showing a registered image', '窓タイトル': 'Window title', '終了': 'Exit', '終了時にチャット窓も閉じる': 'Also close the chat window on exit', '終了時クローズ': 'Close on exit', '経度': 'Longitude', '編集': 'Edit', '緯度': 'Latitude', '縦置きモニター用（ひとこと上／顔下）': 'For portrait monitors (one-liner above / face below)', '縦置きモニター用（顔上／ひとこと下）': 'For portrait monitors (face above / one-liner below)', '縦置きモニター用（顔大きく）': 'For portrait monitors (large face)', '置換（ロック以外を入れ替え）': 'Replace (replace all except locked)', '自分側': 'Your side', '自動': 'Auto', '自動で読み上げる': 'Read aloud automatically', '表示': 'Display', '表示する項目': 'Items to display', '見た目': 'Appearance', '見つかりませんでした。地名を変えてみてください': 'Not found. Try a different place name.', '言語': 'Language', '設定': 'Settings', '設定ボタン': 'Settings buttons', '話者': 'Speaker', '話者を{count}件取得しました': 'Retrieved {count} speakers', '話者一覧を取得': 'Get speaker list', '話者一覧を取得できませんでした。エンジンは起動していますか？': 'Could not retrieve the speaker list. Is the engine running?', '話者一覧を取得中…': 'Retrieving speaker list…', '読み上げとアバター連携にはブラウザ拡張（YoMuse）が必要です。\n1. ブラウザの拡張機能ページを開く\n2. デベロッパーモードをONにする\n3.「パッケージ化されていない拡張機能を読み込む」で下のフォルダを選ぶ\n4. muse.ai を開くと、ここに接続が表示されます': "Read-aloud and avatar sync require the browser extension (YoMuse).\n1. Open your browser's extensions page\n2. Turn on Developer mode\n3. Choose “Load unpacked” and select the folder below\n4. Open muse.ai and the connection will be shown here", '読み上げなし': 'No read-aloud', '読み取れるひとことがありませんでした。未登録のまま進めます。': 'No readable one-liners were found. You can continue without registering any.', '読めません': 'Cannot read', '貼り付けインポート': 'Import from paste', '起動しました。少し待って接続確認してください': 'Started. Wait a moment, then check the connection.', '起動失敗: {error}': 'Failed to start: {error}', '起動時にチャット窓を開く': 'Open the chat window at startup', '起動時に一緒に開くアプリ（音声エンジン等）。終了時に閉じるのは、このアプリが起動したものだけです。': 'Apps to open together at startup (such as voice engines). On exit, only apps started by this app are closed.', '起動遅延(秒)': 'Startup delay (seconds)', '追加': 'Add', '追加 {added} / 重複スキップ {skipped} / ロック保護 {locked} / 削除 {removed} / 不正 {invalid}\nバックアップ: {backup}': 'Added {added} / duplicates skipped {skipped} / lock-protected {locked} / deleted {removed} / invalid {invalid}\nBackup: {backup}', '追加…': 'Add…', '追加できません': 'Cannot add', '通常の顔として表示されます。後から追加・変更もできます。': 'This will be shown as the neutral face. You can add or change it later.', '速さ': 'Speed', '週1回・20件': 'Once a week, 20 items', '選択を削除': 'Delete selected', '選択を解除': 'Clear selection', '閉じる': 'Close', '閉じるボタンでトレイに隠す': 'Hide to tray with the close button', '開いたまま': 'Leave open', '雨': 'Rain', '雪': 'Snow', '雷雨': 'Thunderstorm', '霧': 'Fog', '音声': 'Voice', '音声エンジン': 'Voice engine', '音量': 'Volume', '顔': 'Face', '高さ': 'Height', '黒フェード': 'Fade to black', '（ひとことが未登録です）': '(No one-liners registered)', '（他に{count}件の候補）': '({count} other candidates)', '（未登録）': '(Not registered)', '（未選択）': '(Not selected)', '＋ 追加': '+ Add', 'このソフトウェアについて': 'About this software', 'バージョン {version}': 'Version {version}', 'Museのチャットを読み上げ、アバターの住処（ガジェット）に状態と感情を伝えるソフトウェアです。': 'Software that reads Muse chats aloud and sends state and emotion to the avatar home (gadget).', 'ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License\nKen Burns／切替エフェクトは Cinematic Slideshow を参考に移植しています。': 'Browser extension: YoMuse {version}\nGadget: YoMuse Home {version}\n\nWith a local voice engine, read-aloud text is sent only to the engine on this PC. Emotion analysis also happens inside the browser extension; chat text is not sent to the gadget.\n\nLicense: MIT License\nKen Burns and transition effects were adapted from Cinematic Slideshow.'}, 'ko': {'APIキー': 'API 키', 'APIキーは設定ファイルに保存されます。クラウドAPIでは文章が外部に送られます。': 'API 키는 설정 파일에 저장됩니다. 클라우드 API를 사용하면 텍스트가 외부로 전송됩니다.', 'Extra感情を有効化（照れ・好意・安心など22種）': 'Extra 감정 활성화(수줍음·호감·안심 등 22종)', 'JSONとして読めませんでした: {error}': 'JSON으로 읽을 수 없습니다: {error}', 'JSONを貼り付け': 'JSON 붙여넣기', 'JSONダウンロード用': 'JSON 다운로드용', 'JSONダウンロード用プロンプトを表示': 'JSON 다운로드용 프롬프트 표시', 'Ken Burnsを使う場合は、パターンを1つ以上選んでください。': 'Ken Burns를 사용할 경우 패턴을 하나 이상 선택해 주세요.', 'Ken Burnsパターン': 'Ken Burns 패턴', 'Ken Burns強さ': 'Ken Burns 강도', 'Museが出したJSON（または文面一覧）を貼り付けてください。': 'Muse가 출력한 JSON(또는 문구 목록)을 붙여넣어 주세요.', 'Museの出力をここに貼り付けてください': 'Muse의 출력을 여기에 붙여넣어 주세요', 'Muse側': 'Muse 쪽', 'Muse側と自分側で、エンジン・話者・速さ・音量・文の間を個別に設定できます。変更はYoMuse拡張と同期します。': 'Muse 쪽과 내 쪽의 엔진·화자·속도·음량·문장 간격을 각각 설정할 수 있습니다. 변경 사항은 YoMuse 확장과 동기화됩니다.', 'Muse側の音声エンジン': 'Muse 쪽 음성 엔진', 'Muse側の音声エンジンを選択してください。自分側や速さ・音量などの細かい設定は、後から設定の「音声」タブで変更できます。': 'Muse 쪽 음성 엔진을 선택해 주세요. 내 쪽 설정이나 속도·음량 등 세부 설정은 나중에 설정의 「음성」 탭에서 변경할 수 있습니다.', 'Today: high {high}°, low {low}°.': '오늘: 최고 {high}°, 최저 {low}°.', 'YoMuse Home へようこそ。\nアバターの住処（ガジェット）を一緒に整えましょう。': 'YoMuse Home에 오신 것을 환영합니다.\n아바타의 집(가젯)을 함께 꾸며 봅시다.', 'avatar-pack.json を選択': 'avatar-pack.json 선택', 'lines JSONを選択': 'lines JSON 선택', '{count}件を読み取りました。不要なものはチェックを外してください。': '{count}건을 읽었습니다. 필요 없는 항목은 체크를 해제해 주세요.', '{count}枚': '{count}장', '{count}枚を取り込みました。': '{count}장을 가져왔습니다.', '{emotion}の画像を選択してください。({current}/{total})': '{emotion} 이미지를 선택해 주세요. ({current}/{total})', '{engine} が見つかりません。入手先: {url}': '{engine}을(를) 찾을 수 없습니다. 다운로드: {url}', '{label}の画像を全て削除しますか？（{count}枚）': '{label} 이미지를 모두 삭제하시겠습니까? ({count}장)', '{label}（{emotion}）の画像': '{label}({emotion}) 이미지', '{place}: {condition}, {temp}°.': '{place}: {condition}, {temp}°.', '⚠ 未反映の変更があります。変更プロンプトを投稿してください。': '⚠ 아직 반영되지 않은 변경 사항이 있습니다. 변경 프롬프트를 게시해 주세요.', '✓ 拡張と接続できています。設定が反映されます': '✓ 확장과 연결되어 있습니다. 설정이 반영됩니다', '\u3000降水 {percent}%': '\u3000강수 {percent}%', '「{text}」を削除しますか？': '「{text}」을(를) 삭제하시겠습니까?', 'このチャットのベースを解除': '이 채팅의 기본 감정 해제', 'このチャットのベース感情にする（{label}）': '이 채팅의 기본 감정으로 설정({label})', 'このチャットの呼び名:': '이 채팅의 이름:', 'この画像を削除しますか？\n{name}': '이 이미지를 삭제하시겠습니까?\n{name}', 'これで初期設定は完了です。「完了」を押すと保存されます。': '초기 설정이 완료되었습니다. 「완료」를 누르면 저장됩니다.', 'なし': '없음', 'ひとこと': '한마디', 'ひとことは任意です。登録する場合は、Museでサイドチャットを作成し、下の文言を投稿してください。次にClaudeの出力を貼り付けて、内容を確認してから登録します。': '한마디는 선택 사항입니다. 등록하려면 Muse에서 사이드 채팅을 만들고 아래 문구를 게시해 주세요. 그런 다음 Muse의 출력을 붙여넣고 내용을 확인한 뒤 등록합니다.', 'ひとことを受信しました（追加 {count}件）': '한마디를 수신했습니다(추가 {count}건)', 'ひとこと編集': '한마디 편집', 'ひとこと連携': '한마디 연동', 'まだありません': '아직 없습니다', 'アバター': '아바타', 'アバターの標準画像を選択してください。': '아바타의 기본 이미지를 선택해 주세요.', 'アバターパックをまとめて取り込む': '아바타 팩 일괄 가져오기', 'アバター名': '아바타 이름', 'アバター表示設定': '아바타 표시 설정', 'アプリ終了時に一緒に閉じる': '앱 종료 시 함께 닫기', 'アーク': '아크', 'インポート': '가져오기', 'インポート方法': '가져오기 방법', 'インポート結果': '가져오기 결과', 'ウェーブ': '웨이브', 'エクスポート': '내보내기', 'エッジスキャン': '엣지 스캔', 'エンジンを起動': '엔진 실행', 'カテゴリ': '카테고리', 'ガジェットのレイアウトを選択してください。後からも変更可能です。': '가젯 레이아웃을 선택해 주세요. 나중에 변경할 수도 있습니다.', 'ガジェット窓': '가젯 창', 'クリックで次のひとこと': '클릭하면 다음 한마디', 'クロスフェード': '크로스페이드', 'グリッド': '그리드', 'コピー': '복사', 'コピーして、連携用サイドチャットに投稿してください。': '복사하여 연동용 사이드 채팅에 게시해 주세요.', 'システム設定': '시스템 설정', 'シャッター': '셔터', 'ジグザグ': '지그재그', 'スパイラル': '스파이럴', 'スライド': '슬라이드', 'ズーム': '줌', 'ダーク': '다크', 'チャット': '채팅', 'チャットURL': '채팅 URL', 'チャットはブラウザ窓で開きます。ブラウザは自動検出されます。': '채팅은 브라우저 창에서 열립니다. 브라우저는 자동으로 감지됩니다.', 'チャット別ベース感情: 感情ボタンの右クリックからも登録できます。': '채팅별 기본 감정: 감정 버튼을 오른쪽 클릭해서도 등록할 수 있습니다.', 'チャット感情検出（YoMuse拡張内で解析・既定ON）': '채팅 감정 감지(YoMuse 확장 내에서 분석·기본 ON)', 'チャット窓': '채팅 창', 'チャット窓の位置を覚える': '채팅 창 위치 기억', 'テーマ': '테마', 'トリガー自動連携を有効にするには、Museでサイドチャットを新規作成し、下の定義文を投稿してください。\nただし自動連携は100%を保証しません（タブが開いていない等）。届かない時は、JSONダウンロード用プロンプトや直接編集がフォールバックになります。\n転送されるのはトリガー付きメッセージだけで、送信先はこのPC内のみです。': '트리거 자동 연동을 활성화하려면 Muse에서 사이드 채팅을 새로 만들고 아래 정의문을 게시해 주세요.\n단, 자동 연동은 100% 보장되지 않습니다(탭이 열려 있지 않은 경우 등). 전달되지 않을 때는 JSON 다운로드용 프롬프트나 직접 편집이 대체 수단이 됩니다.\n전송되는 것은 트리거가 붙은 메시지뿐이며, 전송 대상은 이 PC 내부뿐입니다.', 'パス': '경로', 'パスをコピー': '경로 복사', 'パン＆スキャン（枠いっぱい・切れる）': '팬 & 스캔(프레임 가득·잘림)', 'ファイルインポート': '파일 가져오기', 'フォルダを開く': '폴더 열기', 'ブラウザ': '브라우저', 'ブラウザで chrome://extensions（Braveは brave://extensions）を開いてください。': '브라우저에서 chrome://extensions(Brave는 brave://extensions)를 열어 주세요.', 'ブラウザ標準の声': '브라우저 기본 음성', 'ブラウザ標準の音声名（空欄で自動）': '브라우저 기본 음성 이름(비워 두면 자동)', 'ヘルスチェック用ポート(0=なし)': '헬스 체크용 포트(0=없음)', 'ベースURL': '기본 URL', 'ベース感情': '기본 감정', 'マージ（追加のみ）': '병합(추가만)', 'モデル': '모델', 'ライト': '라이트', 'ラベル': '레이블', 'リニア': '리니어', 'レイアウト': '레이아웃', 'レターボックス（全体表示・余白は黒）': '레터박스(전체 표시·여백은 검정)', 'ロゴ': '로고', 'ロック': '잠금', 'ロックされた文面は削除できません。': '잠긴 문구는 삭제할 수 없습니다.', 'ロック中': '잠김', 'ロック切替': '잠금 전환', 'ロック済みの文面はどちらの方法でも残ります。': '잠긴 문구는 어느 방법으로도 남아 있습니다.', 'ロック（削除・更新不可）の文面は、インポートや自動連携でも消えません。': '잠금(삭제·업데이트 불가)된 문구는 가져오기나 자동 연동으로도 사라지지 않습니다.', 'ワイプ': '와이프', '中': '중', '任意です。後から追加・変更できます。選択しなければ標準画像が表示されます。': '선택 사항입니다. 나중에 추가·변경할 수 있습니다. 선택하지 않으면 기본 이미지가 표시됩니다.', '位置・大きさ(px)': '위치·크기(px)', '例: 交野、大阪、Kyoto': '예: 가타노, 오사카, Kyoto', '保存': '저장', '停止プロンプト': '중지 프롬프트', '停止プロンプトを表示': '중지 프롬프트 표시', '先にロックを解除してください。': '먼저 잠금을 해제해 주세요.', '全削除': '모두 삭제', '全削除確認': '모두 삭제 확인', '内容を確認': '내용 확인', '切替エフェクト': '전환 효과', '切替時間(ms)': '전환 시간(ms)', '初期設定を保存しました。': '초기 설정을 저장했습니다.', '初期設定ウィザード': '초기 설정 마법사', '初期設定ウィザードを再実行': '초기 설정 마법사 다시 실행', '削除': '삭제', '削除・更新不可（ロック）': '삭제·업데이트 불가(잠금)', '削除確認': '삭제 확인', '動き': '움직임', '参照…': '찾아보기…', '取り込み結果': '가져오기 결과', '取り込める画像がありませんでした（既に登録済みか、ファイルが見つかりません）。': '가져올 수 있는 이미지가 없습니다(이미 등록되었거나 파일을 찾을 수 없습니다).', '取消': '취소', '同じ文面が既にあるか、内容が不正です。': '같은 문구가 이미 있거나 내용이 올바르지 않습니다.', '同時起動アプリ': '동시 실행 앱', '同時起動アプリに登録': '동시 실행 앱에 등록', '名前': '이름', '呼吸': '호흡', '地名を入れてください': '지명을 입력해 주세요', '基本': '기본', '基本の顔:': '기본 얼굴:', '声': '음성', '変更プロンプト': '변경 프롬프트', '変更プロンプトを表示': '변경 프롬프트 표시', '大': '대', '大きさ': '크기', '天気': '날씨', '天気の地名': '날씨 지명', '天気・気温を表示（Open-Meteo）': '날씨·기온 표시(Open-Meteo)', '完了': '완료', '定義文': '정의문', '定義文を表示（コピーして投稿）': '정의문 표시(복사하여 게시)', '実行ファイルを選択': '실행 파일 선택', '小': '소', '幅': '너비', '座標を取得': '좌표 가져오기', '引数': '인수', '後で設定する': '나중에 설정', '情報': '정보', '感情': '감정', '感情ごとの画像。image\\感情名\\ フォルダに置くか、各行の「編集」から追加できます（未登録なら通常で代用）。': '감정별 이미지입니다. image\\감정명\\ 폴더에 넣거나 각 행의 「편집」에서 추가할 수 있습니다(미등록 시 평소 이미지로 대체).', '感情と画像': '감정과 이미지', '感情ボタン': '감정 버튼', '戻る': '뒤로', '拡張の接続待ち…（後回しでも構いません）': '확장 연결 대기 중…(나중에 해도 됩니다)', '拡張機能ページ': '확장 프로그램 페이지', '拡張機能ページを開く': '확장 프로그램 페이지 열기', '接続確認': '연결 확인', '文の間（秒）': '문장 간격(초)', '文言をコピー': '문구 복사', '日付': '날짜', '時計': '시계', '最小化・背面で起動': '최소화·백그라운드로 실행', '最終受信: {time}': '마지막 수신: {time}', '有効': '활성화', '未検出': '미감지', '未登録のままでも進めます。': '등록하지 않은 채로도 진행할 수 있습니다.', '未登録（通常で代用）': '미등록(평소 이미지로 대체)', '未確認': '미확인', '本文': '본문', '検索中…': '검색 중…', '横置きモニター用（顔中央／ひとこと下）': '가로 모니터용(얼굴 중앙/한마디 아래)', '横置きモニター用（顔右）': '가로 모니터용(얼굴 오른쪽)', '横置きモニター用（顔左）': '가로 모니터용(얼굴 왼쪽)', '次へ': '다음', '次回から同時起動アプリとして自動で起こす': '다음부터 동시 실행 앱으로 자동 실행', '状態': '상태', '状態表示': '상태 표시', '現在のチャット: {title}': '현재 채팅: {title}', '現在のチャット: 未検出': '현재 채팅: 미감지', '現在のチャットがまだ検出できていません。YoMuse連携が有効なタブを開いてから試してください。': '현재 채팅이 아직 감지되지 않았습니다. YoMuse 연동이 활성화된 탭을 연 뒤 시도해 주세요.', '現在のチャットを登録': '현재 채팅 등록', '現在の位置を数値に反映': '현재 위치를 수치에 반영', '画像 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)': '이미지 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)', '画像の表示方法': '이미지 표시 방법', '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。\n保存先: image\\{emotion}\\': '이미지를 여기에 드래그 앤 드롭하거나 「추가」에서 선택해 주세요.\n저장 위치: image\\{emotion}\\', '画像を読み込めません': '이미지를 불러올 수 없습니다', '画像を選択': '이미지 선택', '画像を選択…': '이미지 선택…', '登録済みの画像を表示しています': '등록된 이미지를 표시하고 있습니다', '窓タイトル': '창 제목', '終了': '종료', '終了時にチャット窓も閉じる': '종료 시 채팅 창도 닫기', '終了時クローズ': '종료 시 닫기', '経度': '경도', '編集': '편집', '緯度': '위도', '縦置きモニター用（ひとこと上／顔下）': '세로 모니터용(한마디 위/얼굴 아래)', '縦置きモニター用（顔上／ひとこと下）': '세로 모니터용(얼굴 위/한마디 아래)', '縦置きモニター用（顔大きく）': '세로 모니터용(얼굴 크게)', '置換（ロック以外を入れ替え）': '교체(잠긴 항목 제외하고 교체)', '自分側': '내 쪽', '自動': '자동', '自動で読み上げる': '자동으로 읽어주기', '表示': '표시', '表示する項目': '표시할 항목', '見た目': '모양', '見つかりませんでした。地名を変えてみてください': '찾을 수 없습니다. 지명을 바꿔 보세요', '言語': '언어', '設定': '설정', '設定ボタン': '설정 버튼', '話者': '화자', '話者を{count}件取得しました': '화자 {count}건을 가져왔습니다', '話者一覧を取得': '화자 목록 가져오기', '話者一覧を取得できませんでした。エンジンは起動していますか？': '화자 목록을 가져올 수 없습니다. 엔진이 실행 중인가요?', '話者一覧を取得中…': '화자 목록 가져오는 중…', '読み上げとアバター連携にはブラウザ拡張（YoMuse）が必要です。\n1. ブラウザの拡張機能ページを開く\n2. デベロッパーモードをONにする\n3.「パッケージ化されていない拡張機能を読み込む」で下のフォルダを選ぶ\n4. muse.ai を開くと、ここに接続が表示されます': '읽어주기와 아바타 연동에는 브라우저 확장(YoMuse)이 필요합니다.\n1. 브라우저의 확장 프로그램 페이지를 엽니다\n2. 개발자 모드를 ON으로 합니다\n3. 「압축해제된 확장 프로그램을 로드합니다」에서 아래 폴더를 선택합니다\n4. muse.ai를 열면 여기에 연결이 표시됩니다', '読み取れるひとことがありませんでした。未登録のまま進めます。': '읽을 수 있는 한마디가 없습니다. 등록하지 않은 채로 진행합니다.', '読めません': '읽을 수 없음', '貼り付けインポート': '붙여넣어 가져오기', '起動しました。少し待って接続確認してください': '실행했습니다. 잠시 기다린 뒤 연결을 확인해 주세요', '起動失敗: {error}': '실행 실패: {error}', '起動時にチャット窓を開く': '실행 시 채팅 창 열기', '起動時に一緒に開くアプリ（音声エンジン等）。終了時に閉じるのは、このアプリが起動したものだけです。': '실행 시 함께 여는 앱(음성 엔진 등)입니다. 종료 시 닫히는 것은 이 앱이 실행한 것만입니다.', '起動遅延(秒)': '실행 지연(초)', '追加': '추가', '追加 {added} / 重複スキップ {skipped} / ロック保護 {locked} / 削除 {removed} / 不正 {invalid}\nバックアップ: {backup}': '추가 {added} / 중복 건너뜀 {skipped} / 잠금 보호 {locked} / 삭제 {removed} / 올바르지 않음 {invalid}\n백업: {backup}', '追加…': '추가…', '追加できません': '추가할 수 없습니다', '通常の顔として表示されます。後から追加・変更もできます。': '평소 얼굴로 표시됩니다. 나중에 추가·변경할 수도 있습니다.', '速さ': '속도', '選択を削除': '선택 삭제', '選択を解除': '선택 해제', '閉じる': '닫기', '閉じるボタンでトレイに隠す': '닫기 버튼으로 트레이에 숨기기', '開いたまま': '열어 둔 채로', '音声': '음성', '音声エンジン': '음성 엔진', '音量': '음량', '顔': '얼굴', '高さ': '높이', '黒フェード': '검정 페이드', '（ひとことが未登録です）': '(한마디가 등록되지 않았습니다)', '（他に{count}件の候補）': '(그 밖에 {count}건의 후보)', '（未登録）': '(미등록)', '（未選択）': '(미선택)', '＋ 追加': '＋ 추가', 'OpenAI互換API': 'OpenAI 호환 API', 'ブラウザ標準（Web Speech）': '브라우저 기본(Web Speech)', '読み上げなし': '읽어주기 없음', '週1回・20件': '주 1회·20건', '毎日・10件': '매일·10건', 'エンジンの起動は不要です': '엔진을 실행할 필요가 없습니다', 'ベースURLが未入力です': '기본 URL이 입력되지 않았습니다', '接続できました（{status}）': '연결되었습니다({status})', '接続できません: {error}': '연결할 수 없습니다: {error}', '{engine} が応答しています（ポート{port}）': '{engine}이(가) 응답하고 있습니다(포트 {port})', '{engine} が起動していません（ポート{port}無応答）': '{engine}이(가) 실행되지 않았습니다(포트 {port} 무응답)', '不明なエンジンです': '알 수 없는 엔진입니다', '快晴': '맑음', '晴れ': '맑음', '晴れ時々曇り': '맑음, 때때로 흐림', '曇り': '흐림', '霧': '안개', '小雨': '약한 비', '雨': '비', '大雨': '폭우', '雪': '눈', '大雪': '폭설', 'にわか雨': '소나기', '激しい雨': '강한 비', '雷雨': '뇌우', 'このソフトウェアについて': '이 소프트웨어 정보', 'バージョン {version}': '버전 {version}', 'Museのチャットを読み上げ、アバターの住処（ガジェット）に状態と感情を伝えるソフトウェアです。': 'Muse 채팅을 읽어주고 아바타의 집(가젯)에 상태와 감정을 전달하는 소프트웨어입니다.', 'ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License\nKen Burns／切替エフェクトは Cinematic Slideshow を参考に移植しています。': '브라우저 확장: YoMuse {version}\n가젯: YoMuse Home {version}\n\n로컬 음성 엔진을 사용하는 경우 읽어줄 텍스트는 이 PC 내 엔진에만 전송됩니다. 감정 분석도 브라우저 확장 안에서 이루어지며 본문은 가젯으로 전송되지 않습니다.\n\n라이선스: MIT License\nKen Burns/전환 효과는 Cinematic Slideshow를 참고해 이식했습니다.'}, 'zh-CN': {'APIキー': 'API密钥', 'APIキーは設定ファイルに保存されます。クラウドAPIでは文章が外部に送られます。': 'API密钥将保存在设置文件中。使用云端API时，文本会发送到外部。', 'Extra感情を有効化（照れ・好意・安心など22種）': '启用Extra情感（害羞、爱意、安心等22种）', 'JSONとして読めませんでした: {error}': '无法作为JSON读取：{error}', 'JSONを貼り付け': '粘贴JSON', 'JSONダウンロード用': '用于下载JSON', 'JSONダウンロード用プロンプトを表示': '显示用于下载JSON的提示词', 'Ken Burnsを使う場合は、パターンを1つ以上選んでください。': '使用Ken Burns时，请至少选择一种模式。', 'Ken Burnsパターン': 'Ken Burns模式', 'Ken Burns強さ': 'Ken Burns强度', 'Museが出したJSON（または文面一覧）を貼り付けてください。': '请粘贴Claude输出的JSON（或文本列表）。', 'Museの出力をここに貼り付けてください': '请在此粘贴Claude的输出', 'Muse側': 'Muse侧', 'Muse側と自分側で、エンジン・話者・速さ・音量・文の間を個別に設定できます。変更はYoMuse拡張と同期します。': '可以分别为Claude侧和自己侧设置引擎、说话人、语速、音量和句间停顿。更改会与YoMuse扩展同步。', 'Muse側の音声エンジン': 'Muse侧的语音引擎', 'Muse側の音声エンジンを選択してください。自分側や速さ・音量などの細かい設定は、後から設定の「音声」タブで変更できます。': '请选择Claude侧的语音引擎。自己侧以及语速、音量等详细设置，之后可在设置的“语音”选项卡中更改。', 'Today: high {high}°, low {low}°.': '今天：最高{high}°，最低{low}°。', 'YoMuse Home へようこそ。\nアバターの住処（ガジェット）を一緒に整えましょう。': '欢迎使用YoMuse Home。\n让我们一起布置虚拟形象的居所（小部件）。', 'avatar-pack.json を選択': '选择avatar-pack.json', 'lines JSONを選択': '选择lines JSON', '{count}件を読み取りました。不要なものはチェックを外してください。': '已读取{count}条。请取消勾选不需要的内容。', '{count}枚': '{count}张', '{count}枚を取り込みました。': '已导入{count}张图片。', '{emotion}の画像を選択してください。({current}/{total})': '请选择{emotion}的图片。({current}/{total})', '{engine} が見つかりません。入手先: {url}': '未找到{engine}。获取地址：{url}', '{label}の画像を全て削除しますか？（{count}枚）': '要删除{label}的全部图片吗？（{count}张）', '{label}（{emotion}）の画像': '{label}（{emotion}）的图片', '{place}: {condition}, {temp}°.': '{place}：{condition}，{temp}°。', '⚠ 未反映の変更があります。変更プロンプトを投稿してください。': '⚠ 有尚未反映的更改。请发布更改提示词。', '✓ 拡張と接続できています。設定が反映されます': '✓ 已与扩展连接。设置将会反映', '\u3000降水 {percent}%': '\u3000降水概率 {percent}%', '「{text}」を削除しますか？': '要删除“{text}”吗？', 'このチャットのベースを解除': '解除此聊天的基准情感', 'このチャットのベース感情にする（{label}）': '将此聊天设为基准情感（{label}）', 'このチャットの呼び名:': '此聊天的名称：', 'この画像を削除しますか？\n{name}': '要删除这张图片吗？\n{name}', 'これで初期設定は完了です。「完了」を押すと保存されます。': '初始设置到此完成。点击“完成”后将保存。', 'なし': '无', 'ひとこと': '一句话', 'ひとことは任意です。登録する場合は、Museでサイドチャットを作成し、下の文言を投稿してください。次にClaudeの出力を貼り付けて、内容を確認してから登録します。': '“一句话”为可选内容。如要注册，请在Claude中创建侧边聊天，并发布下面的文本。然后粘贴Claude的输出，确认内容后再注册。', 'ひとことを受信しました（追加 {count}件）': '已收到“一句话”（新增{count}条）', 'ひとこと編集': '编辑“一句话”', 'ひとこと連携': '“一句话”联动', 'まだありません': '尚无内容', 'アバター': '虚拟形象', 'アバターの標準画像を選択してください。': '请选择虚拟形象的标准图片。', 'アバターパックをまとめて取り込む': '批量导入虚拟形象包', 'アバター名': '虚拟形象名称', 'アバター表示設定': '虚拟形象显示设置', 'アプリ終了時に一緒に閉じる': '在应用退出时一并关闭', 'アーク': '弧线', 'インポート': '导入', 'インポート方法': '导入方式', 'インポート結果': '导入结果', 'ウェーブ': '波浪', 'エクスポート': '导出', 'エッジスキャン': '边缘扫描', 'エンジンを起動': '启动引擎', 'カテゴリ': '类别', 'ガジェットのレイアウトを選択してください。後からも変更可能です。': '请选择小部件布局。之后也可以更改。', 'ガジェット窓': '小部件窗口', 'クリックで次のひとこと': '点击查看下一句', 'クロスフェード': '交叉淡化', 'グリッド': '网格', 'コピー': '复制', 'コピーして、連携用サイドチャットに投稿してください。': '请复制并发布到联动用侧边聊天中。', 'システム設定': '系统设置', 'シャッター': '百叶窗', 'ジグザグ': '之字形', 'スパイラル': '螺旋', 'スライド': '滑动', 'ズーム': '缩放', 'ダーク': '深色', 'チャット': '聊天', 'チャットURL': '聊天URL', 'チャットはブラウザ窓で開きます。ブラウザは自動検出されます。': '聊天将在浏览器窗口中打开。浏览器会自动检测。', 'チャット別ベース感情: 感情ボタンの右クリックからも登録できます。': '按聊天设置基准情感：也可以通过右键点击情感按钮来注册。', 'チャット感情検出（YoMuse拡張内で解析・既定ON）': '聊天情感检测（在YoMuse扩展内分析，默认开启）', 'チャット窓': '聊天窗口', 'チャット窓の位置を覚える': '记住聊天窗口位置', 'テーマ': '主题', 'トリガー自動連携を有効にするには、Museでサイドチャットを新規作成し、下の定義文を投稿してください。\nただし自動連携は100%を保証しません（タブが開いていない等）。届かない時は、JSONダウンロード用プロンプトや直接編集がフォールバックになります。\n転送されるのはトリガー付きメッセージだけで、送信先はこのPC内のみです。': '要启用触发词自动联动，请在Claude中新建侧边聊天，并发布下面的定义文本。\n但自动联动不保证100%成功（例如标签页未打开等）。未收到时，可使用下载JSON的提示词或直接编辑作为备用方案。\n只会转发带有触发词的消息，且发送目标仅限此电脑内部。', 'パス': '路径', 'パスをコピー': '复制路径', 'パン＆スキャン（枠いっぱい・切れる）': '平移与扫描（填满边框，超出部分裁剪）', 'ファイルインポート': '从文件导入', 'フォルダを開く': '打开文件夹', 'ブラウザ': '浏览器', 'ブラウザで chrome://extensions（Braveは brave://extensions）を開いてください。': '请在浏览器中打开 chrome://extensions（Brave为 brave://extensions）。', 'ブラウザ標準の声': '浏览器默认语音', 'ブラウザ標準の音声名（空欄で自動）': '浏览器默认语音名称（留空则自动选择）', 'ヘルスチェック用ポート(0=なし)': '健康检查端口（0=无）', 'ベースURL': '基础URL', 'ベース感情': '基准情感', 'マージ（追加のみ）': '合并（仅添加）', 'モデル': '模型', 'ライト': '浅色', 'ラベル': '标签', 'リニア': '线性', 'レイアウト': '布局', 'レターボックス（全体表示・余白は黒）': '信箱模式（完整显示，空白处为黑色）', 'ロゴ': '标志', 'ロック': '锁定', 'ロックされた文面は削除できません。': '已锁定的文本无法删除。', 'ロック中': '已锁定', 'ロック切替': '切换锁定', 'ロック済みの文面はどちらの方法でも残ります。': '无论采用哪种方式，已锁定的文本都会保留。', 'ロック（削除・更新不可）の文面は、インポートや自動連携でも消えません。': '已锁定（不可删除或更新）的文本不会因导入或自动联动而消失。', 'ワイプ': '擦除', '中': '中', '任意です。後から追加・変更できます。選択しなければ標準画像が表示されます。': '可选。之后可以添加或更改。如果不选择，将显示标准图片。', '位置・大きさ(px)': '位置和大小（px）', '例: 交野、大阪、Kyoto': '例：交野、大阪、Kyoto', '保存': '保存', '停止プロンプト': '停止提示词', '停止プロンプトを表示': '显示停止提示词', '先にロックを解除してください。': '请先解除锁定。', '全削除': '全部删除', '全削除確認': '确认全部删除', '内容を確認': '确认内容', '切替エフェクト': '切换效果', '切替時間(ms)': '切换时间（ms）', '初期設定を保存しました。': '已保存初始设置。', '初期設定ウィザード': '初始设置向导', '初期設定ウィザードを再実行': '重新运行初始设置向导', '削除': '删除', '削除・更新不可（ロック）': '不可删除或更新（锁定）', '削除確認': '确认删除', '動き': '动作', '参照…': '浏览…', '取り込み結果': '导入结果', '取り込める画像がありませんでした（既に登録済みか、ファイルが見つかりません）。': '没有可导入的图片（可能已注册，或找不到文件）。', '取消': '取消', '同じ文面が既にあるか、内容が不正です。': '已存在相同文本，或内容无效。', '同時起動アプリ': '同时启动的应用', '同時起動アプリに登録': '注册为同时启动的应用', '名前': '名称', '呼吸': '呼吸', '地名を入れてください': '请输入地名', '基本': '基本', '基本の顔:': '基本表情：', '声': '声音', '変更プロンプト': '更改提示词', '変更プロンプトを表示': '显示更改提示词', '大': '大', '大きさ': '大小', '天気': '天气', '天気の地名': '天气地名', '天気・気温を表示（Open-Meteo）': '显示天气和气温（Open-Meteo）', '完了': '完成', '定義文': '定义文本', '定義文を表示（コピーして投稿）': '显示定义文本（复制后发布）', '実行ファイルを選択': '选择可执行文件', '小': '小', '幅': '宽度', '座標を取得': '获取坐标', '引数': '参数', '後で設定する': '稍后设置', '情報': '信息', '感情': '情感', '感情ごとの画像。image\\感情名\\ フォルダに置くか、各行の「編集」から追加できます（未登録なら通常で代用）。': '每种情感的图片。可以放入 image\\情感名\\ 文件夹，或通过每行的“编辑”添加（未注册时使用平常表情代替）。', '感情と画像': '情感与图片', '感情ボタン': '情感按钮', '戻る': '返回', '拡張の接続待ち…（後回しでも構いません）': '正在等待扩展连接…（也可以稍后处理）', '拡張機能ページ': '扩展程序页面', '拡張機能ページを開く': '打开扩展程序页面', '接続確認': '检查连接', '文の間（秒）': '句间停顿（秒）', '文言をコピー': '复制文本', '日付': '日期', '時計': '时钟', '最小化・背面で起動': '最小化并在后台启动', '最終受信: {time}': '最后接收：{time}', '有効': '启用', '未検出': '未检测到', '未登録のままでも進めます。': '也可以不注册直接继续。', '未登録（通常で代用）': '未注册（使用平常表情代替）', '未確認': '未确认', '本文': '正文', '検索中…': '正在搜索…', '横置きモニター用（顔中央／ひとこと下）': '横置显示器用（面部居中／一句话在下方）', '横置きモニター用（顔右）': '横置显示器用（面部在右侧）', '横置きモニター用（顔左）': '横置显示器用（面部在左侧）', '次へ': '下一步', '次回から同時起動アプリとして自動で起こす': '从下次起作为同时启动的应用自动启动', '状態': '状态', '状態表示': '状态显示', '現在のチャット: {title}': '当前聊天：{title}', '現在のチャット: 未検出': '当前聊天：未检测到', '現在のチャットがまだ検出できていません。YoMuse連携が有効なタブを開いてから試してください。': '尚未检测到当前聊天。请打开已启用YoMuse联动的标签页后再试。', '現在のチャットを登録': '注册当前聊天', '現在の位置を数値に反映': '将当前位置反映到数值中', '画像 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)': '图片 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)', '画像の表示方法': '图片显示方式', '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。\n保存先: image\\{emotion}\\': '请将图片拖放到此处，或通过“添加”选择图片。\n保存位置：image\\{emotion}\\', '画像を読み込めません': '无法加载图片', '画像を選択': '选择图片', '画像を選択…': '选择图片…', '登録済みの画像を表示しています': '正在显示已注册的图片', '窓タイトル': '窗口标题', '終了': '退出', '終了時にチャット窓も閉じる': '退出时也关闭聊天窗口', '終了時クローズ': '退出时关闭', '経度': '经度', '編集': '编辑', '緯度': '纬度', '縦置きモニター用（ひとこと上／顔下）': '竖置显示器用（一句话在上方／面部在下方）', '縦置きモニター用（顔上／ひとこと下）': '竖置显示器用（面部在上方／一句话在下方）', '縦置きモニター用（顔大きく）': '竖置显示器用（面部较大）', '置換（ロック以外を入れ替え）': '替换（替换未锁定的内容）', '自分側': '自己侧', '自動': '自动', '自動で読み上げる': '自动朗读', '表示': '显示', '表示する項目': '显示项目', '見た目': '外观', '見つかりませんでした。地名を変えてみてください': '未找到。请尝试更改地名', '言語': '语言', '設定': '设置', '設定ボタン': '设置按钮', '話者': '说话人', '話者を{count}件取得しました': '已获取{count}个说话人', '話者一覧を取得': '获取说话人列表', '話者一覧を取得できませんでした。エンジンは起動していますか？': '无法获取说话人列表。引擎是否已启动？', '話者一覧を取得中…': '正在获取说话人列表…', '読み上げとアバター連携にはブラウザ拡張（YoMuse）が必要です。\n1. ブラウザの拡張機能ページを開く\n2. デベロッパーモードをONにする\n3.「パッケージ化されていない拡張機能を読み込む」で下のフォルダを選ぶ\n4. muse.ai を開くと、ここに接続が表示されます': '朗读和虚拟形象联动需要浏览器扩展（YoMuse）。\n1. 打开浏览器的扩展程序页面\n2. 开启开发者模式\n3. 使用“加载已解压的扩展程序”选择下面的文件夹\n4. 打开 muse.ai 后，这里会显示连接状态', '読み取れるひとことがありませんでした。未登録のまま進めます。': '没有可读取的“一句话”。将不注册并继续。', '読めません': '无法读取', '貼り付けインポート': '粘贴导入', '起動しました。少し待って接続確認してください': '已启动。请稍等片刻后检查连接', '起動失敗: {error}': '启动失败：{error}', '起動時にチャット窓を開く': '启动时打开聊天窗口', '起動時に一緒に開くアプリ（音声エンジン等）。終了時に閉じるのは、このアプリが起動したものだけです。': '启动时一并打开的应用（语音引擎等）。退出时只会关闭由本应用启动的应用。', '起動遅延(秒)': '启动延迟（秒）', '追加': '添加', '追加 {added} / 重複スキップ {skipped} / ロック保護 {locked} / 削除 {removed} / 不正 {invalid}\nバックアップ: {backup}': '已添加 {added} / 跳过重复 {skipped} / 锁定保护 {locked} / 已删除 {removed} / 无效 {invalid}\n备份：{backup}', '追加…': '添加…', '追加できません': '无法添加', '通常の顔として表示されます。後から追加・変更もできます。': '将作为平常表情显示。之后也可以添加或更改。', '速さ': '语速', '選択を削除': '删除所选内容', '選択を解除': '取消选择', '閉じる': '关闭', '閉じるボタンでトレイに隠す': '点击关闭按钮时隐藏到托盘', '開いたまま': '保持打开', '音声': '语音', '音声エンジン': '语音引擎', '音量': '音量', '顔': '面部', '高さ': '高度', '黒フェード': '黑场淡化', '（ひとことが未登録です）': '（尚未注册“一句话”）', '（他に{count}件の候補）': '（另有{count}个候选）', '（未登録）': '（未注册）', '（未選択）': '（未选择）', '＋ 追加': '＋ 添加', 'OpenAI互換API': 'OpenAI兼容API', 'ブラウザ標準（Web Speech）': '浏览器默认（Web Speech）', '読み上げなし': '不朗读', '週1回・20件': '每周1次・20条', '毎日・10件': '每天・10条', 'エンジンの起動は不要です': '无需启动引擎', 'ベースURLが未入力です': '尚未输入基础URL', '接続できました（{status}）': '已连接（{status}）', '接続できません: {error}': '无法连接：{error}', '{engine} が応答しています（ポート{port}）': '{engine} 正在响应（端口{port}）', '{engine} が起動していません（ポート{port}無応答）': '{engine} 尚未启动（端口{port}无响应）', '不明なエンジンです': '未知引擎', '快晴': '晴空万里', '晴れ': '晴', '晴れ時々曇り': '晴间多云', '曇り': '阴天', '霧': '雾', '小雨': '小雨', '雨': '雨', '大雨': '大雨', '雪': '雪', '大雪': '大雪', 'にわか雨': '阵雨', '激しい雨': '强降雨', '雷雨': '雷阵雨', 'このソフトウェアについて': '关于此软件', 'バージョン {version}': '版本 {version}', 'Museのチャットを読み上げ、アバターの住処（ガジェット）に状態と感情を伝えるソフトウェアです。': '朗读 Muse 聊天，并将状态和情感传递到头像的家（小工具）的软件。', 'ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License\nKen Burns／切替エフェクトは Cinematic Slideshow を参考に移植しています。': '浏览器扩展：YoMuse {version}\n小工具：YoMuse Home {version}\n\n使用本地语音引擎时，朗读文本只会发送到此电脑内的引擎。情感分析也在浏览器扩展内进行，正文不会发送到小工具。\n\n许可证：MIT License\nKen Burns／切换效果参考 Cinematic Slideshow 移植。'}, 'fr': {'APIキー': 'Clé API', 'APIキーは設定ファイルに保存されます。クラウドAPIでは文章が外部に送られます。': "La clé API est enregistrée dans le fichier de configuration. Avec une API cloud, le texte est envoyé à l'extérieur.", 'Extra感情を有効化（照れ・好意・安心など22種）': 'Activer les émotions Extra (22 types : timidité, affection, soulagement, etc.)', 'JSONとして読めませんでした: {error}': 'Impossible de lire le JSON : {error}', 'JSONを貼り付け': 'Coller le JSON', 'JSONダウンロード用': 'Pour le téléchargement JSON', 'JSONダウンロード用プロンプトを表示': 'Afficher le prompt de téléchargement JSON', 'Ken Burnsを使う場合は、パターンを1つ以上選んでください。': 'Si vous utilisez Ken Burns, sélectionnez au moins un motif.', 'Ken Burnsパターン': 'Motifs Ken Burns', 'Ken Burns強さ': 'Intensité Ken Burns', 'Museが出したJSON（または文面一覧）を貼り付けてください。': 'Collez le JSON (ou la liste de phrases) produit par Muse.', 'Museの出力をここに貼り付けてください': 'Collez ici la sortie de Muse', 'Muse側': 'Côté Muse', 'Muse側と自分側で、エンジン・話者・速さ・音量・文の間を個別に設定できます。変更はYoMuse拡張と同期します。': "Le moteur, la voix, la vitesse, le volume et la pause entre phrases peuvent être réglés séparément pour le côté Muse et pour votre côté. Les modifications sont synchronisées avec l'extension YoMuse.", 'Muse側の音声エンジン': 'Moteur vocal côté Muse', 'Muse側の音声エンジンを選択してください。自分側や速さ・音量などの細かい設定は、後から設定の「音声」タブで変更できます。': "Sélectionnez le moteur vocal côté Muse. Votre côté ainsi que les réglages fins comme la vitesse et le volume pourront être modifiés plus tard dans l'onglet « Voix » des paramètres.", 'Today: high {high}°, low {low}°.': "Aujourd'hui : max. {high}°, min. {low}°.", 'YoMuse Home へようこそ。\nアバターの住処（ガジェット）を一緒に整えましょう。': 'Bienvenue dans YoMuse Home.\nAménageons ensemble le foyer de votre avatar (le gadget).', 'avatar-pack.json を選択': 'Sélectionner avatar-pack.json', 'lines JSONを選択': 'Sélectionner le JSON des phrases (lines)', '{count}件を読み取りました。不要なものはチェックを外してください。': "{count} éléments lus. Décochez ceux dont vous n'avez pas besoin.", '{count}枚': '{count} images', '{count}枚を取り込みました。': '{count} images importées.', '{emotion}の画像を選択してください。({current}/{total})': 'Sélectionnez une image pour {emotion}. ({current}/{total})', '{engine} が見つかりません。入手先: {url}': '{engine} introuvable. Téléchargement : {url}', '{label}の画像を全て削除しますか？（{count}枚）': 'Supprimer toutes les images de {label} ? ({count} images)', '{label}（{emotion}）の画像': 'Images de {label} ({emotion})', '{place}: {condition}, {temp}°.': '{place} : {condition}, {temp}°.', '⚠ 未反映の変更があります。変更プロンプトを投稿してください。': "⚠ Des modifications n'ont pas encore été appliquées. Publiez le prompt de modification.", '✓ 拡張と接続できています。設定が反映されます': "✓ Connecté à l'extension. Les paramètres seront appliqués", '\u3000降水 {percent}%': '\u3000Précipitations {percent}%', '「{text}」を削除しますか？': 'Supprimer « {text} » ?', 'このチャットのベースを解除': "Retirer l'émotion de base de ce chat", 'このチャットのベース感情にする（{label}）': 'Définir comme émotion de base de ce chat ({label})', 'このチャットの呼び名:': 'Nom de ce chat :', 'この画像を削除しますか？\n{name}': 'Supprimer cette image ?\n{name}', 'これで初期設定は完了です。「完了」を押すと保存されます。': 'La configuration initiale est terminée. Cliquez sur « Terminer » pour enregistrer.', 'なし': 'Aucun', 'ひとこと': 'Petite phrase', 'ひとことは任意です。登録する場合は、Museでサイドチャットを作成し、下の文言を投稿してください。次にClaudeの出力を貼り付けて、内容を確認してから登録します。': 'Les petites phrases sont facultatives. Pour en enregistrer, créez un chat latéral dans Muse et publiez le texte ci-dessous. Collez ensuite la sortie de Muse, vérifiez son contenu, puis enregistrez.', 'ひとことを受信しました（追加 {count}件）': 'Petites phrases reçues ({count} ajoutées)', 'ひとこと編集': 'Modifier les petites phrases', 'ひとこと連携': 'Liaison des petites phrases', 'まだありません': 'Aucun pour le moment', 'アバター': 'Avatar', 'アバターの標準画像を選択してください。': "Sélectionnez l'image standard de l'avatar.", 'アバターパックをまとめて取り込む': "Importer un pack d'avatar en bloc", 'アバター名': "Nom de l'avatar", 'アバター表示設定': "Affichage de l'avatar", 'アプリ終了時に一緒に閉じる': "Fermer aussi à la sortie de l'application", 'アーク': 'Arc', 'インポート': 'Importer', 'インポート方法': "Méthode d'importation", 'インポート結果': "Résultat de l'importation", 'ウェーブ': 'Vague', 'エクスポート': 'Exporter', 'エッジスキャン': 'Balayage des bords', 'エンジンを起動': 'Démarrer le moteur', 'カテゴリ': 'Catégorie', 'ガジェットのレイアウトを選択してください。後からも変更可能です。': 'Sélectionnez la disposition du gadget. Vous pourrez la modifier plus tard.', 'ガジェット窓': 'Fenêtre du gadget', 'クリックで次のひとこと': 'Cliquer pour la phrase suivante', 'クロスフェード': 'Fondu enchaîné', 'グリッド': 'Grille', 'コピー': 'Copier', 'コピーして、連携用サイドチャットに投稿してください。': 'Copiez-le et publiez-le dans le chat latéral de liaison.', 'システム設定': 'Paramètres système', 'シャッター': 'Obturateur', 'ジグザグ': 'Zigzag', 'スパイラル': 'Spirale', 'スライド': 'Glissement', 'ズーム': 'Zoom', 'ダーク': 'Sombre', 'チャット': 'Chat', 'チャットURL': 'URL du chat', 'チャットはブラウザ窓で開きます。ブラウザは自動検出されます。': "Le chat s'ouvre dans une fenêtre du navigateur. Le navigateur est détecté automatiquement.", 'チャット別ベース感情: 感情ボタンの右クリックからも登録できます。': "Émotion de base par chat : vous pouvez aussi l'enregistrer par un clic droit sur un bouton d'émotion.", 'チャット感情検出（YoMuse拡張内で解析・既定ON）': "Détection des émotions du chat (analysée dans l'extension YoMuse, activée par défaut)", 'チャット窓': 'Fenêtre du chat', 'チャット窓の位置を覚える': 'Mémoriser la position de la fenêtre du chat', 'テーマ': 'Thème', 'トリガー自動連携を有効にするには、Museでサイドチャットを新規作成し、下の定義文を投稿してください。\nただし自動連携は100%を保証しません（タブが開いていない等）。届かない時は、JSONダウンロード用プロンプトや直接編集がフォールバックになります。\n転送されるのはトリガー付きメッセージだけで、送信先はこのPC内のみです。': "Pour activer la liaison automatique par déclencheur, créez un nouveau chat latéral dans Muse et publiez le texte de définition ci-dessous.\nLa liaison automatique n'est toutefois pas garantie à 100 % (onglet fermé, etc.). Si rien n'arrive, le prompt de téléchargement JSON ou l'édition directe serviront de solution de repli.\nSeuls les messages avec déclencheur sont transférés, et uniquement vers ce PC.", 'パス': 'Chemin', 'パスをコピー': 'Copier le chemin', 'パン＆スキャン（枠いっぱい・切れる）': 'Panoramique et recadrage (plein cadre, rogné)', 'ファイルインポート': 'Importer depuis un fichier', 'フォルダを開く': 'Ouvrir le dossier', 'ブラウザ': 'Navigateur', 'ブラウザで chrome://extensions（Braveは brave://extensions）を開いてください。': 'Ouvrez chrome://extensions dans le navigateur (brave://extensions pour Brave).', 'ブラウザ標準の声': 'Voix standard du navigateur', 'ブラウザ標準の音声名（空欄で自動）': 'Nom de la voix standard du navigateur (vide = automatique)', 'ヘルスチェック用ポート(0=なし)': 'Port de contrôle de santé (0 = aucun)', 'ベースURL': 'URL de base', 'ベース感情': 'Émotion de base', 'マージ（追加のみ）': 'Fusionner (ajout uniquement)', 'モデル': 'Modèle', 'ライト': 'Clair', 'ラベル': 'Étiquette', 'リニア': 'Linéaire', 'レイアウト': 'Disposition', 'レターボックス（全体表示・余白は黒）': 'Letterbox (image entière, marges noires)', 'ロゴ': 'Logo', 'ロック': 'Verrouiller', 'ロックされた文面は削除できません。': 'Les phrases verrouillées ne peuvent pas être supprimées.', 'ロック中': 'Verrouillé', 'ロック切替': 'Basculer le verrouillage', 'ロック済みの文面はどちらの方法でも残ります。': 'Les phrases verrouillées sont conservées avec les deux méthodes.', 'ロック（削除・更新不可）の文面は、インポートや自動連携でも消えません。': "Les phrases verrouillées (ni suppression ni mise à jour) ne disparaissent ni à l'importation ni lors de la liaison automatique.", 'ワイプ': 'Volet', '中': 'Moyen', '任意です。後から追加・変更できます。選択しなければ標準画像が表示されます。': "Facultatif. Vous pourrez l'ajouter ou le modifier plus tard. Sans sélection, l'image standard sera affichée.", '位置・大きさ(px)': 'Position et taille (px)', '例: 交野、大阪、Kyoto': 'Ex. : 交野、大阪、Kyoto', '保存': 'Enregistrer', '停止プロンプト': "Prompt d'arrêt", '停止プロンプトを表示': "Afficher le prompt d'arrêt", '先にロックを解除してください。': "Déverrouillez d'abord.", '全削除': 'Tout supprimer', '全削除確認': 'Confirmation de suppression totale', '内容を確認': 'Vérifier le contenu', '切替エフェクト': 'Effets de transition', '切替時間(ms)': 'Durée de transition (ms)', '初期設定を保存しました。': 'Configuration initiale enregistrée.', '初期設定ウィザード': 'Assistant de configuration initiale', '初期設定ウィザードを再実行': "Relancer l'assistant de configuration initiale", '削除': 'Supprimer', '削除・更新不可（ロック）': 'Suppression/mise à jour interdites (verrouillé)', '削除確認': 'Confirmation de suppression', '動き': 'Mouvement', '参照…': 'Parcourir…', '取り込み結果': "Résultat de l'importation", '取り込める画像がありませんでした（既に登録済みか、ファイルが見つかりません）。': 'Aucune image importable (déjà enregistrée ou fichier introuvable).', '取消': 'Annuler', '同じ文面が既にあるか、内容が不正です。': 'La même phrase existe déjà ou le contenu est invalide.', '同時起動アプリ': 'Applications à lancer ensemble', '同時起動アプリに登録': 'Enregistrer comme application à lancer ensemble', '名前': 'Nom', '呼吸': 'Respiration', '地名を入れてください': 'Saisissez un nom de lieu', '基本': 'Général', '基本の顔:': 'Visage de base :', '声': 'Voix', '変更プロンプト': 'Prompt de modification', '変更プロンプトを表示': 'Afficher le prompt de modification', '大': 'Grand', '大きさ': 'Taille', '天気': 'Météo', '天気の地名': 'Lieu pour la météo', '天気・気温を表示（Open-Meteo）': 'Afficher la météo et la température (Open-Meteo)', '完了': 'Terminer', '定義文': 'Texte de définition', '定義文を表示（コピーして投稿）': 'Afficher le texte de définition (copier et publier)', '実行ファイルを選択': 'Sélectionner le fichier exécutable', '小': 'Petit', '幅': 'Largeur', '座標を取得': 'Obtenir les coordonnées', '引数': 'Arguments', '後で設定する': 'Configurer plus tard', '情報': 'Informations', '感情': 'Émotion', '感情ごとの画像。image\\感情名\\ フォルダに置くか、各行の「編集」から追加できます（未登録なら通常で代用）。': "Images par émotion. Placez-les dans le dossier image\\<émotion>\\ ou ajoutez-les via « Modifier » sur chaque ligne (si non enregistré, l'image normale est utilisée).", '感情と画像': 'Émotions et images', '感情ボタン': "Boutons d'émotion", '戻る': 'Retour', '拡張の接続待ち…（後回しでも構いません）': "En attente de connexion de l'extension… (vous pouvez le faire plus tard)", '拡張機能ページ': 'Page des extensions', '拡張機能ページを開く': 'Ouvrir la page des extensions', '接続確認': 'Vérifier la connexion', '文の間（秒）': 'Pause entre phrases (s)', '文言をコピー': 'Copier le texte', '日付': 'Date', '時計': 'Horloge', '最小化・背面で起動': 'Démarrer minimisé / en arrière-plan', '最終受信: {time}': 'Dernière réception : {time}', '有効': 'Activé', '未検出': 'Non détecté', '未登録のままでも進めます。': 'Vous pouvez continuer sans rien enregistrer.', '未登録（通常で代用）': 'Non enregistré (image normale utilisée)', '未確認': 'Non vérifié', '本文': 'Texte', '検索中…': 'Recherche…', '横置きモニター用（顔中央／ひとこと下）': 'Pour moniteur horizontal (visage au centre / phrase en bas)', '横置きモニター用（顔右）': 'Pour moniteur horizontal (visage à droite)', '横置きモニター用（顔左）': 'Pour moniteur horizontal (visage à gauche)', '次へ': 'Suivant', '次回から同時起動アプリとして自動で起こす': 'Lancer automatiquement comme application associée la prochaine fois', '状態': 'État', '状態表示': "Affichage de l'état", '現在のチャット: {title}': 'Chat actuel : {title}', '現在のチャット: 未検出': 'Chat actuel : non détecté', '現在のチャットがまだ検出できていません。YoMuse連携が有効なタブを開いてから試してください。': "Le chat actuel n'a pas encore été détecté. Ouvrez un onglet où la liaison YoMuse est activée, puis réessayez.", '現在のチャットを登録': 'Enregistrer le chat actuel', '現在の位置を数値に反映': 'Appliquer la position actuelle aux valeurs', '画像 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)': 'Images (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)', '画像の表示方法': "Mode d'affichage de l'image", '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。\n保存先: image\\{emotion}\\': 'Glissez-déposez des images ici, ou sélectionnez-les via « Ajouter ».\nDestination : image\\{emotion}\\', '画像を読み込めません': "Impossible de charger l'image", '画像を選択': 'Sélectionner une image', '画像を選択…': 'Sélectionner une image…', '登録済みの画像を表示しています': 'Affichage des images enregistrées', '窓タイトル': 'Titre de la fenêtre', '終了': 'Quitter', '終了時にチャット窓も閉じる': 'Fermer aussi la fenêtre du chat à la sortie', '終了時クローズ': 'Fermer à la sortie', '経度': 'Longitude', '編集': 'Modifier', '緯度': 'Latitude', '縦置きモニター用（ひとこと上／顔下）': 'Pour moniteur vertical (phrase en haut / visage en bas)', '縦置きモニター用（顔上／ひとこと下）': 'Pour moniteur vertical (visage en haut / phrase en bas)', '縦置きモニター用（顔大きく）': 'Pour moniteur vertical (grand visage)', '置換（ロック以外を入れ替え）': 'Remplacer (sauf les verrouillées)', '自分側': 'Votre côté', '自動': 'Automatique', '自動で読み上げる': 'Lire automatiquement à voix haute', '表示': 'Affichage', '表示する項目': 'Éléments à afficher', '見た目': 'Apparence', '見つかりませんでした。地名を変えてみてください': 'Introuvable. Essayez un autre nom de lieu', '言語': 'Langue', '設定': 'Paramètres', '設定ボタン': 'Bouton des paramètres', '話者': 'Locuteur', '話者を{count}件取得しました': '{count} locuteurs récupérés', '話者一覧を取得': 'Récupérer la liste des locuteurs', '話者一覧を取得できませんでした。エンジンは起動していますか？': 'Impossible de récupérer la liste des locuteurs. Le moteur est-il démarré ?', '話者一覧を取得中…': 'Récupération de la liste des locuteurs…', '読み上げとアバター連携にはブラウザ拡張（YoMuse）が必要です。\n1. ブラウザの拡張機能ページを開く\n2. デベロッパーモードをONにする\n3.「パッケージ化されていない拡張機能を読み込む」で下のフォルダを選ぶ\n4. muse.ai を開くと、ここに接続が表示されます': "La lecture à voix haute et la liaison avec l'avatar nécessitent l'extension de navigateur (YoMuse).\n1. Ouvrez la page des extensions du navigateur\n2. Activez le mode développeur\n3. Avec « Charger l'extension non empaquetée », sélectionnez le dossier ci-dessous\n4. Ouvrez muse.ai : la connexion s'affichera ici", '読み取れるひとことがありませんでした。未登録のまま進めます。': "Aucune petite phrase lisible n'a été trouvée. Vous pouvez continuer sans rien enregistrer.", '読めません': 'Illisible', '貼り付けインポート': 'Importer en collant', '起動しました。少し待って接続確認してください': 'Démarré. Attendez un peu puis vérifiez la connexion', '起動失敗: {error}': 'Échec du démarrage : {error}', '起動時にチャット窓を開く': 'Ouvrir la fenêtre du chat au démarrage', '起動時に一緒に開くアプリ（音声エンジン等）。終了時に閉じるのは、このアプリが起動したものだけです。': 'Applications à ouvrir au démarrage (moteur vocal, etc.). À la sortie, seules celles lancées par cette application seront fermées.', '起動遅延(秒)': 'Délai de démarrage (s)', '追加': 'Ajouter', '追加 {added} / 重複スキップ {skipped} / ロック保護 {locked} / 削除 {removed} / 不正 {invalid}\nバックアップ: {backup}': 'Ajoutées {added} / doublons ignorés {skipped} / protégées par verrouillage {locked} / supprimées {removed} / invalides {invalid}\nSauvegarde : {backup}', '追加…': 'Ajouter…', '追加できません': "Impossible d'ajouter", '通常の顔として表示されます。後から追加・変更もできます。': "Elle sera affichée comme visage normal. Vous pourrez l'ajouter ou la modifier plus tard.", '速さ': 'Vitesse', '選択を削除': 'Supprimer la sélection', '選択を解除': 'Effacer la sélection', '閉じる': 'Fermer', '閉じるボタンでトレイに隠す': 'Masquer dans la zone de notification avec le bouton de fermeture', '開いたまま': 'Laisser ouvert', '音声': 'Voix', '音声エンジン': 'Moteur vocal', '音量': 'Volume', '顔': 'Visage', '高さ': 'Hauteur', '黒フェード': 'Fondu au noir', '（ひとことが未登録です）': '(Aucune petite phrase enregistrée)', '（他に{count}件の候補）': '({count} autres candidats)', '（未登録）': '(Non enregistré)', '（未選択）': '(Non sélectionné)', '＋ 追加': '+ Ajouter', 'OpenAI互換API': 'API compatible OpenAI', 'ブラウザ標準（Web Speech）': 'Standard du navigateur (Web Speech)', '読み上げなし': 'Pas de lecture à voix haute', '週1回・20件': 'Une fois par semaine, 20 éléments', '毎日・10件': 'Tous les jours, 10 éléments', 'エンジンの起動は不要です': 'Aucun démarrage de moteur nécessaire', 'ベースURLが未入力です': "L'URL de base n'est pas renseignée", '接続できました（{status}）': 'Connecté ({status})', '接続できません: {error}': 'Impossible de se connecter : {error}', '{engine} が応答しています（ポート{port}）': '{engine} répond (port {port})', '{engine} が起動していません（ポート{port}無応答）': "{engine} n'est pas démarré (aucune réponse sur le port {port})", '不明なエンジンです': 'Moteur inconnu', '快晴': 'Ciel dégagé', '晴れ': 'Ensoleillé', '晴れ時々曇り': 'Ensoleillé avec passages nuageux', '曇り': 'Nuageux', '霧': 'Brouillard', '小雨': 'Pluie légère', '雨': 'Pluie', '大雨': 'Forte pluie', '雪': 'Neige', '大雪': 'Forte neige', 'にわか雨': 'Averses', '激しい雨': 'Pluie intense', '雷雨': 'Orage', 'このソフトウェアについて': 'À propos de ce logiciel', 'バージョン {version}': 'Version {version}', 'Museのチャットを読み上げ、アバターの住処（ガジェット）に状態と感情を伝えるソフトウェアです。': 'Logiciel qui lit les discussions Muse à voix haute et transmet l’état et l’émotion au domicile de l’avatar (gadget).', 'ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License\nKen Burns／切替エフェクトは Cinematic Slideshow を参考に移植しています。': 'Extension du navigateur : YoMuse {version}\nGadget : YoMuse Home {version}\n\nAvec un moteur vocal local, le texte lu n’est envoyé qu’au moteur de ce PC. L’analyse des émotions se fait aussi dans l’extension ; le texte des discussions n’est pas envoyé au gadget.\n\nLicence : MIT License\nLes effets Ken Burns et de transition ont été adaptés de Cinematic Slideshow.'}, 'es': {'APIキー': 'Clave de API', 'APIキーは設定ファイルに保存されます。クラウドAPIでは文章が外部に送られます。': 'La clave de API se guarda en el archivo de configuración. Con una API en la nube, el texto se envía al exterior.', 'Extra感情を有効化（照れ・好意・安心など22種）': 'Activar emociones extra (22 tipos: timidez, amor, alivio, etc.)', 'JSONとして読めませんでした: {error}': 'No se pudo leer como JSON: {error}', 'JSONを貼り付け': 'Pegar JSON', 'JSONダウンロード用': 'Para descargar JSON', 'JSONダウンロード用プロンプトを表示': 'Mostrar el prompt para descargar JSON', 'Ken Burnsを使う場合は、パターンを1つ以上選んでください。': 'Si usas Ken Burns, selecciona al menos un patrón.', 'Ken Burnsパターン': 'Patrones de Ken Burns', 'Ken Burns強さ': 'Intensidad de Ken Burns', 'Museが出したJSON（または文面一覧）を貼り付けてください。': 'Pega el JSON generado por Muse (o la lista de frases).', 'Museの出力をここに貼り付けてください': 'Pega aquí la salida de Muse', 'Muse側': 'Lado de Muse', 'Muse側と自分側で、エンジン・話者・速さ・音量・文の間を個別に設定できます。変更はYoMuse拡張と同期します。': 'Puedes configurar por separado el motor, la voz, la velocidad, el volumen y la pausa entre frases para Muse y para ti. Los cambios se sincronizan con la extensión YoMuse.', 'Muse側の音声エンジン': 'Motor de voz de Muse', 'Muse側の音声エンジンを選択してください。自分側や速さ・音量などの細かい設定は、後から設定の「音声」タブで変更できます。': 'Selecciona el motor de voz para Muse. Tu lado y ajustes detallados como la velocidad y el volumen se pueden cambiar después en la pestaña «Voz» de la configuración.', 'Today: high {high}°, low {low}°.': 'Hoy: máxima de {high}°, mínima de {low}°.', 'YoMuse Home へようこそ。\nアバターの住処（ガジェット）を一緒に整えましょう。': 'Bienvenido a YoMuse Home.\nPreparemos juntos el hogar de tu avatar (el gadget).', 'avatar-pack.json を選択': 'Seleccionar avatar-pack.json', 'lines JSONを選択': 'Seleccionar JSON de frases', '{count}件を読み取りました。不要なものはチェックを外してください。': 'Se leyeron {count} elementos. Desmarca los que no necesites.', '{count}枚': '{count} imágenes', '{count}枚を取り込みました。': 'Se importaron {count} imágenes.', '{emotion}の画像を選択してください。({current}/{total})': 'Selecciona una imagen para {emotion}. ({current}/{total})', '{engine} が見つかりません。入手先: {url}': 'No se encontró {engine}. Descarga: {url}', '{label}の画像を全て削除しますか？（{count}枚）': '¿Eliminar todas las imágenes de {label}? ({count} imágenes)', '{label}（{emotion}）の画像': 'Imagen de {label} ({emotion})', '{place}: {condition}, {temp}°.': '{place}: {condition}, {temp}°.', '⚠ 未反映の変更があります。変更プロンプトを投稿してください。': '⚠ Hay cambios sin aplicar. Publica el prompt de cambio.', '✓ 拡張と接続できています。設定が反映されます': '✓ Conectado a la extensión. La configuración se aplicará.', '\u3000降水 {percent}%': '\u3000Precipitación {percent}%', '「{text}」を削除しますか？': '¿Eliminar «{text}»?', 'このチャットのベースを解除': 'Quitar la base de este chat', 'このチャットのベース感情にする（{label}）': 'Usar como emoción base de este chat ({label})', 'このチャットの呼び名:': 'Nombre de este chat:', 'この画像を削除しますか？\n{name}': '¿Eliminar esta imagen?\n{name}', 'これで初期設定は完了です。「完了」を押すと保存されます。': 'La configuración inicial está completa. Pulsa «Finalizar» para guardar.', 'なし': 'Ninguno', 'ひとこと': 'Frase', 'ひとことは任意です。登録する場合は、Museでサイドチャットを作成し、下の文言を投稿してください。次にClaudeの出力を貼り付けて、内容を確認してから登録します。': 'Las frases son opcionales. Para registrarlas, crea un chat lateral en Muse y publica el texto siguiente. Luego pega la salida de Muse, revisa el contenido y regístralo.', 'ひとことを受信しました（追加 {count}件）': 'Frases recibidas (se añadieron {count})', 'ひとこと編集': 'Editar frases', 'ひとこと連携': 'Sincronización de frases', 'まだありません': 'Todavía no hay nada', 'アバター': 'Avatar', 'アバターの標準画像を選択してください。': 'Selecciona la imagen estándar del avatar.', 'アバターパックをまとめて取り込む': 'Importar un paquete de avatar completo', 'アバター名': 'Nombre del avatar', 'アバター表示設定': 'Visualización del avatar', 'アプリ終了時に一緒に閉じる': 'Cerrar también al salir de la aplicación', 'アーク': 'Arco', 'インポート': 'Importar', 'インポート方法': 'Método de importación', 'インポート結果': 'Resultado de la importación', 'ウェーブ': 'Onda', 'エクスポート': 'Exportar', 'エッジスキャン': 'Barrido de borde', 'エンジンを起動': 'Iniciar el motor', 'カテゴリ': 'Categoría', 'ガジェットのレイアウトを選択してください。後からも変更可能です。': 'Selecciona la disposición del gadget. Puedes cambiarla después.', 'ガジェット窓': 'Ventana del gadget', 'クリックで次のひとこと': 'Haz clic para la siguiente frase', 'クロスフェード': 'Fundido cruzado', 'グリッド': 'Cuadrícula', 'コピー': 'Copiar', 'コピーして、連携用サイドチャットに投稿してください。': 'Cópialo y publícalo en el chat lateral de sincronización.', 'システム設定': 'Configuración del sistema', 'シャッター': 'Obturador', 'ジグザグ': 'Zigzag', 'スパイラル': 'Espiral', 'スライド': 'Deslizamiento', 'ズーム': 'Zoom', 'ダーク': 'Oscuro', 'チャット': 'Chat', 'チャットURL': 'URL del chat', 'チャットはブラウザ窓で開きます。ブラウザは自動検出されます。': 'El chat se abre en una ventana del navegador. El navegador se detecta automáticamente.', 'チャット別ベース感情: 感情ボタンの右クリックからも登録できます。': 'Emoción base por chat: también puedes registrarla con clic derecho en un botón de emoción.', 'チャット感情検出（YoMuse拡張内で解析・既定ON）': 'Detección de emociones del chat (analizada en la extensión YoMuse; activada por defecto)', 'チャット窓': 'Ventana del chat', 'チャット窓の位置を覚える': 'Recordar la posición de la ventana del chat', 'テーマ': 'Tema', 'トリガー自動連携を有効にするには、Museでサイドチャットを新規作成し、下の定義文を投稿してください。\nただし自動連携は100%を保証しません（タブが開いていない等）。届かない時は、JSONダウンロード用プロンプトや直接編集がフォールバックになります。\n転送されるのはトリガー付きメッセージだけで、送信先はこのPC内のみです。': 'Para activar la sincronización automática por activador, crea un nuevo chat lateral en Muse y publica el texto de definición siguiente.\nSin embargo, la sincronización automática no está garantizada al 100 % (por ejemplo, si la pestaña no está abierta). Si no llega, usa como alternativa el prompt para descargar JSON o la edición directa.\nSolo se transfieren los mensajes con activador, y el destino es únicamente este PC.', 'パス': 'Ruta', 'パスをコピー': 'Copiar la ruta', 'パン＆スキャン（枠いっぱい・切れる）': 'Panorámica y escaneo (rellena el marco; se recorta)', 'ファイルインポート': 'Importar desde archivo', 'フォルダを開く': 'Abrir carpeta', 'ブラウザ': 'Navegador', 'ブラウザで chrome://extensions（Braveは brave://extensions）を開いてください。': 'Abre chrome://extensions en el navegador (brave://extensions en Brave).', 'ブラウザ標準の声': 'Voz estándar del navegador', 'ブラウザ標準の音声名（空欄で自動）': 'Nombre de la voz estándar del navegador (vacío = automático)', 'ヘルスチェック用ポート(0=なし)': 'Puerto de comprobación de estado (0 = ninguno)', 'ベースURL': 'URL base', 'ベース感情': 'Emoción base', 'マージ（追加のみ）': 'Combinar (solo añadir)', 'モデル': 'Modelo', 'ライト': 'Claro', 'ラベル': 'Etiqueta', 'リニア': 'Lineal', 'レイアウト': 'Disposición', 'レターボックス（全体表示・余白は黒）': 'Letterbox (imagen completa; márgenes negros)', 'ロゴ': 'Logotipo', 'ロック': 'Bloqueo', 'ロックされた文面は削除できません。': 'Las frases bloqueadas no se pueden eliminar.', 'ロック中': 'Bloqueado', 'ロック切替': 'Alternar bloqueo', 'ロック済みの文面はどちらの方法でも残ります。': 'Las frases bloqueadas se conservan con cualquiera de los dos métodos.', 'ロック（削除・更新不可）の文面は、インポートや自動連携でも消えません。': 'Las frases bloqueadas (no se pueden eliminar ni actualizar) no desaparecen con la importación ni con la sincronización automática.', 'ワイプ': 'Barrido', '中': 'Mediano', '任意です。後から追加・変更できます。選択しなければ標準画像が表示されます。': 'Es opcional. Puedes añadirla o cambiarla después. Si no seleccionas ninguna, se mostrará la imagen estándar.', '位置・大きさ(px)': 'Posición y tamaño (px)', '例: 交野、大阪、Kyoto': 'Ej.: 交野, 大阪, Kyoto', '保存': 'Guardar', '停止プロンプト': 'Prompt de detención', '停止プロンプトを表示': 'Mostrar el prompt de detención', '先にロックを解除してください。': 'Desbloquéalo primero.', '全削除': 'Eliminar todo', '全削除確認': 'Confirmar eliminación total', '内容を確認': 'Revisar contenido', '切替エフェクト': 'Efectos de transición', '切替時間(ms)': 'Duración de la transición (ms)', '初期設定を保存しました。': 'Configuración inicial guardada.', '初期設定ウィザード': 'Asistente de configuración inicial', '初期設定ウィザードを再実行': 'Volver a ejecutar el asistente de configuración inicial', '削除': 'Eliminar', '削除・更新不可（ロック）': 'No eliminar ni actualizar (bloqueo)', '削除確認': 'Confirmar eliminación', '動き': 'Movimiento', '参照…': 'Examinar…', '取り込み結果': 'Resultado de la importación', '取り込める画像がありませんでした（既に登録済みか、ファイルが見つかりません）。': 'No había imágenes para importar (ya están registradas o no se encontraron los archivos).', '取消': 'Cancelar', '同じ文面が既にあるか、内容が不正です。': 'La misma frase ya existe o el contenido no es válido.', '同時起動アプリ': 'Aplicaciones de inicio simultáneo', '同時起動アプリに登録': 'Registrar como aplicación de inicio simultáneo', '名前': 'Nombre', '呼吸': 'Respiración', '地名を入れてください': 'Introduce un nombre de lugar', '基本': 'General', '基本の顔:': 'Rostro base:', '声': 'Voz', '変更プロンプト': 'Prompt de cambio', '変更プロンプトを表示': 'Mostrar el prompt de cambio', '大': 'Grande', '大きさ': 'Tamaño', '天気': 'Clima', '天気の地名': 'Lugar para el clima', '天気・気温を表示（Open-Meteo）': 'Mostrar clima y temperatura (Open-Meteo)', '完了': 'Finalizar', '定義文': 'Texto de definición', '定義文を表示（コピーして投稿）': 'Mostrar el texto de definición (copiar y publicar)', '実行ファイルを選択': 'Seleccionar archivo ejecutable', '小': 'Pequeño', '幅': 'Ancho', '座標を取得': 'Obtener coordenadas', '引数': 'Argumentos', '後で設定する': 'Configurar después', '情報': 'Información', '感情': 'Emoción', '感情ごとの画像。image\\感情名\\ フォルダに置くか、各行の「編集」から追加できます（未登録なら通常で代用）。': 'Imágenes por emoción. Colócalas en la carpeta image\\感情名\\ o añádelas desde «Editar» en cada fila (si no hay ninguna registrada, se usa la normal).', '感情と画像': 'Emociones e imágenes', '感情ボタン': 'Botones de emoción', '戻る': 'Atrás', '拡張の接続待ち…（後回しでも構いません）': 'Esperando la conexión de la extensión… (puedes hacerlo después)', '拡張機能ページ': 'Página de extensiones', '拡張機能ページを開く': 'Abrir la página de extensiones', '接続確認': 'Comprobar conexión', '文の間（秒）': 'Pausa entre frases (segundos)', '文言をコピー': 'Copiar texto', '日付': 'Fecha', '時計': 'Reloj', '最小化・背面で起動': 'Iniciar minimizado / en segundo plano', '最終受信: {time}': 'Última recepción: {time}', '有効': 'Activado', '未検出': 'No detectado', '未登録のままでも進めます。': 'Puedes continuar sin registrar nada.', '未登録（通常で代用）': 'Sin registrar (se usa la normal)', '未確認': 'Sin comprobar', '本文': 'Texto', '検索中…': 'Buscando…', '横置きモニター用（顔中央／ひとこと下）': 'Para monitor horizontal (rostro en el centro / frase abajo)', '横置きモニター用（顔右）': 'Para monitor horizontal (rostro a la derecha)', '横置きモニター用（顔左）': 'Para monitor horizontal (rostro a la izquierda)', '次へ': 'Siguiente', '次回から同時起動アプリとして自動で起こす': 'Iniciar automáticamente como aplicación simultánea a partir de la próxima vez', '状態': 'Estado', '状態表示': 'Indicador de estado', '現在のチャット: {title}': 'Chat actual: {title}', '現在のチャット: 未検出': 'Chat actual: no detectado', '現在のチャットがまだ検出できていません。YoMuse連携が有効なタブを開いてから試してください。': 'Aún no se ha detectado el chat actual. Abre una pestaña con la sincronización de YoMuse activada e inténtalo de nuevo.', '現在のチャットを登録': 'Registrar el chat actual', '現在の位置を数値に反映': 'Aplicar la posición actual a los valores', '画像 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)': 'Imágenes (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)', '画像の表示方法': 'Método de visualización de la imagen', '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。\n保存先: image\\{emotion}\\': 'Arrastra y suelta imágenes aquí, o selecciónalas desde «Añadir».\nDestino: image\\{emotion}\\', '画像を読み込めません': 'No se puede cargar la imagen', '画像を選択': 'Seleccionar imagen', '画像を選択…': 'Seleccionar imagen…', '登録済みの画像を表示しています': 'Mostrando la imagen registrada', '窓タイトル': 'Título de la ventana', '終了': 'Salir', '終了時にチャット窓も閉じる': 'Cerrar también la ventana del chat al salir', '終了時クローズ': 'Cerrar al salir', '経度': 'Longitud', '編集': 'Editar', '緯度': 'Latitud', '縦置きモニター用（顔上／ひとこと下）': 'Para monitor vertical (rostro arriba / frase abajo)', '縦置きモニター用（顔大きく）': 'Para monitor vertical (rostro grande)', '置換（ロック以外を入れ替え）': 'Reemplazar (sustituir todo excepto lo bloqueado)', '自分側': 'Tu lado', '自動': 'Automático', '自動で読み上げる': 'Leer en voz alta automáticamente', '表示': 'Mostrar', '表示する項目': 'Elementos que se muestran', '見た目': 'Apariencia', '見つかりませんでした。地名を変えてみてください': 'No se encontró. Prueba con otro nombre de lugar.', '言語': 'Idioma', '設定': 'Configuración', '設定ボタン': 'Botón de configuración', '話者': 'Voz', '話者を{count}件取得しました': 'Se obtuvieron {count} voces', '話者一覧を取得': 'Obtener la lista de voces', '話者一覧を取得できませんでした。エンジンは起動していますか？': 'No se pudo obtener la lista de voces. ¿Está iniciado el motor?', '話者一覧を取得中…': 'Obteniendo la lista de voces…', '読み上げとアバター連携にはブラウザ拡張（YoMuse）が必要です。\n1. ブラウザの拡張機能ページを開く\n2. デベロッパーモードをONにする\n3.「パッケージ化されていない拡張機能を読み込む」で下のフォルダを選ぶ\n4. muse.ai を開くと、ここに接続が表示されます': 'La lectura en voz alta y la sincronización del avatar requieren la extensión del navegador (YoMuse).\n1. Abre la página de extensiones del navegador\n2. Activa el modo de desarrollador\n3. Elige la carpeta siguiente con «Cargar extensión sin empaquetar»\n4. Al abrir muse.ai, la conexión aparecerá aquí', '読み取れるひとことがありませんでした。未登録のまま進めます。': 'No se encontraron frases legibles. Puedes continuar sin registrar ninguna.', '読めません': 'No se puede leer', '貼り付けインポート': 'Importar pegando', '起動しました。少し待って接続確認してください': 'Iniciado. Espera un momento y comprueba la conexión.', '起動失敗: {error}': 'Error al iniciar: {error}', '起動時にチャット窓を開く': 'Abrir la ventana del chat al iniciar', '起動時に一緒に開くアプリ（音声エンジン等）。終了時に閉じるのは、このアプリが起動したものだけです。': 'Aplicaciones que se abren junto con esta al iniciar (motores de voz, etc.). Al salir solo se cierran las que inició esta aplicación.', '起動遅延(秒)': 'Retraso de inicio (segundos)', '追加': 'Añadir', '追加 {added} / 重複スキップ {skipped} / ロック保護 {locked} / 削除 {removed} / 不正 {invalid}\nバックアップ: {backup}': 'Añadidas {added} / duplicadas omitidas {skipped} / protegidas por bloqueo {locked} / eliminadas {removed} / no válidas {invalid}\nCopia de seguridad: {backup}', '追加…': 'Añadir…', '追加できません': 'No se puede añadir', '通常の顔として表示されます。後から追加・変更もできます。': 'Se mostrará como rostro normal. Puedes añadirlo o cambiarlo después.', '速さ': 'Velocidad', '選択を削除': 'Eliminar la selección', '選択を解除': 'Quitar la selección', '閉じる': 'Cerrar', '閉じるボタンでトレイに隠す': 'Ocultar en la bandeja con el botón de cerrar', '開いたまま': 'Dejar abierto', '音声': 'Voz', '音声エンジン': 'Motor de voz', '音量': 'Volumen', '顔': 'Rostro', '高さ': 'Alto', '黒フェード': 'Fundido a negro', '（ひとことが未登録です）': '(No hay frases registradas)', '（他に{count}件の候補）': '({count} candidatos más)', '（未登録）': '(Sin registrar)', '（未選択）': '(Sin seleccionar)', '＋ 追加': '＋ Añadir', 'OpenAI互換API': 'API compatible con OpenAI', 'ブラウザ標準（Web Speech）': 'Estándar del navegador (Web Speech)', '読み上げなし': 'Sin lectura en voz alta', '週1回・20件': 'Una vez por semana, 20 elementos', '毎日・10件': 'Diariamente, 10 elementos', 'エンジンの起動は不要です': 'No es necesario iniciar el motor', 'ベースURLが未入力です': 'No se ha introducido la URL base', '接続できました（{status}）': 'Conexión establecida ({status})', '接続できません: {error}': 'No se puede conectar: {error}', '{engine} が応答しています（ポート{port}）': '{engine} responde (puerto {port})', '{engine} が起動していません（ポート{port}無応答）': '{engine} no está iniciado (sin respuesta en el puerto {port})', '不明なエンジンです': 'Motor desconocido', '快晴': 'Despejado', '晴れ': 'Soleado', '晴れ時々曇り': 'Soleado con intervalos nubosos', '曇り': 'Nublado', '霧': 'Niebla', '小雨': 'Llovizna', '雨': 'Lluvia', '大雨': 'Lluvia intensa', '雪': 'Nieve', '大雪': 'Nevada intensa', 'にわか雨': 'Chubascos', '激しい雨': 'Lluvia torrencial', '雷雨': 'Tormenta eléctrica', '縦置きモニター用（ひとこと上／顔下）': 'Para monitor vertical (frase arriba / rostro abajo)', 'このソフトウェアについて': 'Acerca de este software', 'バージョン {version}': 'Versión {version}', 'Museのチャットを読み上げ、アバターの住処（ガジェット）に状態と感情を伝えるソフトウェアです。': 'Software que lee los chats de Muse en voz alta y envía el estado y la emoción al hogar del avatar (gadget).', 'ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License\nKen Burns／切替エフェクトは Cinematic Slideshow を参考に移植しています。': 'Extensión del navegador: YoMuse {version}\nGadget: YoMuse Home {version}\n\nCon un motor de voz local, el texto leído solo se envía al motor de este PC. El análisis de emociones también se realiza dentro de la extensión; el texto del chat no se envía al gadget.\n\nLicencia: MIT License\nLos efectos Ken Burns y de transición se adaptaron de Cinematic Slideshow.'}, 'zh-TW': {'APIキー': 'API 金鑰', 'APIキーは設定ファイルに保存されます。クラウドAPIでは文章が外部に送られます。': 'API 金鑰會儲存在設定檔中。使用雲端 API 時，文字會傳送到外部。', 'Extra感情を有効化（照れ・好意・安心など22種）': '啟用 Extra 情感（害羞、愛意、安心等 22 種）', 'JSONとして読めませんでした: {error}': '無法以 JSON 讀取：{error}', 'JSONを貼り付け': '貼上 JSON', 'JSONダウンロード用': 'JSON 下載用', 'JSONダウンロード用プロンプトを表示': '顯示 JSON 下載用提示詞', 'Ken Burnsを使う場合は、パターンを1つ以上選んでください。': '使用 Ken Burns 時，請至少選擇一種模式。', 'Ken Burnsパターン': 'Ken Burns 模式', 'Ken Burns強さ': 'Ken Burns 強度', 'Museが出したJSON（または文面一覧）を貼り付けてください。': '請貼上 Muse 產生的 JSON（或文字清單）。', 'Museの出力をここに貼り付けてください': '請在此貼上 Muse 的輸出', 'Muse側': 'Muse 側', 'Muse側と自分側で、エンジン・話者・速さ・音量・文の間を個別に設定できます。変更はYoMuse拡張と同期します。': '可分別為 Muse 側與自己側設定引擎、說話者、速度、音量與句間停頓。變更會與 YoMuse 擴充功能同步。', 'Muse側の音声エンジン': 'Muse 側的語音引擎', 'Muse側の音声エンジンを選択してください。自分側や速さ・音量などの細かい設定は、後から設定の「音声」タブで変更できます。': '請選擇 Muse 側的語音引擎。自己側以及速度、音量等細部設定，之後可在設定的「語音」分頁中變更。', 'Today: high {high}°, low {low}°.': '今日：最高 {high}°，最低 {low}°。', 'YoMuse Home へようこそ。\nアバターの住処（ガジェット）を一緒に整えましょう。': '歡迎使用 YoMuse Home。\n一起來佈置虛擬替身的住處（小工具）吧。', 'avatar-pack.json を選択': '選擇 avatar-pack.json', 'lines JSONを選択': '選擇 lines JSON', '{count}件を読み取りました。不要なものはチェックを外してください。': '已讀取 {count} 項。請取消勾選不需要的項目。', '{count}枚': '{count} 張', '{count}枚を取り込みました。': '已匯入 {count} 張圖片。', '{emotion}の画像を選択してください。({current}/{total})': '請選擇{emotion}的圖片。({current}/{total})', '{engine} が見つかりません。入手先: {url}': '找不到 {engine}。取得來源：{url}', '{label}の画像を全て削除しますか？（{count}枚）': '要刪除{label}的所有圖片嗎？（{count} 張）', '{label}（{emotion}）の画像': '{label}（{emotion}）的圖片', '{place}: {condition}, {temp}°.': '{place}：{condition}，{temp}°。', '⚠ 未反映の変更があります。変更プロンプトを投稿してください。': '⚠ 有尚未套用的變更。請投稿變更提示詞。', '✓ 拡張と接続できています。設定が反映されます': '✓ 已與擴充功能連線。設定將會套用', '\u3000降水 {percent}%': '\u3000降雨機率 {percent}%', '「{text}」を削除しますか？': '要刪除「{text}」嗎？', 'このチャットのベースを解除': '解除此聊天的基準', 'このチャットのベース感情にする（{label}）': '設為此聊天的基準情感（{label}）', 'このチャットの呼び名:': '此聊天的名稱：', 'この画像を削除しますか？\n{name}': '要刪除這張圖片嗎？\n{name}', 'これで初期設定は完了です。「完了」を押すと保存されます。': '初始設定到此完成。按下「完成」後將會儲存。', 'なし': '無', 'ひとこと': '一句話', 'ひとことは任意です。登録する場合は、Museでサイドチャットを作成し、下の文言を投稿してください。次にClaudeの出力を貼り付けて、内容を確認してから登録します。': '一句話為選填。若要註冊，請在 Muse 建立側邊聊天並投稿下方文字。接著貼上 Muse 的輸出，確認內容後再註冊。', 'ひとことを受信しました（追加 {count}件）': '已收到一句話（新增 {count} 項）', 'ひとこと編集': '編輯一句話', 'ひとこと連携': '一句話連動', 'まだありません': '尚無', 'アバター': '虛擬替身', 'アバターの標準画像を選択してください。': '請選擇虛擬替身的標準圖片。', 'アバターパックをまとめて取り込む': '一次匯入虛擬替身包', 'アバター名': '虛擬替身名稱', 'アバター表示設定': '虛擬替身顯示設定', 'アプリ終了時に一緒に閉じる': '應用程式結束時一併關閉', 'アーク': '弧線', 'インポート': '匯入', 'インポート方法': '匯入方式', 'インポート結果': '匯入結果', 'ウェーブ': '波浪', 'エクスポート': '匯出', 'エッジスキャン': '邊緣掃描', 'エンジンを起動': '啟動引擎', 'カテゴリ': '類別', 'ガジェットのレイアウトを選択してください。後からも変更可能です。': '請選擇小工具版面。之後也可變更。', 'ガジェット窓': '小工具視窗', 'クリックで次のひとこと': '點擊顯示下一句話', 'クロスフェード': '交叉淡化', 'グリッド': '格線', 'コピー': '複製', 'コピーして、連携用サイドチャットに投稿してください。': '請複製並投稿到連動用側邊聊天。', 'システム設定': '系統設定', 'シャッター': '快門', 'ジグザグ': '鋸齒', 'スパイラル': '螺旋', 'スライド': '滑動', 'ズーム': '縮放', 'ダーク': '深色', 'チャット': '聊天', 'チャットURL': '聊天 URL', 'チャットはブラウザ窓で開きます。ブラウザは自動検出されます。': '聊天會在瀏覽器視窗中開啟。瀏覽器會自動偵測。', 'チャット別ベース感情: 感情ボタンの右クリックからも登録できます。': '各聊天基準情感：也可從情感按鈕的右鍵選單註冊。', 'チャット感情検出（YoMuse拡張内で解析・既定ON）': '聊天情感偵測（在 YoMuse 擴充功能內分析，預設開啟）', 'チャット窓': '聊天視窗', 'チャット窓の位置を覚える': '記住聊天視窗位置', 'テーマ': '主題', 'トリガー自動連携を有効にするには、Museでサイドチャットを新規作成し、下の定義文を投稿してください。\nただし自動連携は100%を保証しません（タブが開いていない等）。届かない時は、JSONダウンロード用プロンプトや直接編集がフォールバックになります。\n転送されるのはトリガー付きメッセージだけで、送信先はこのPC内のみです。': '若要啟用觸發自動連動，請在 Muse 新建側邊聊天並投稿下方定義文。\n但自動連動不保證 100% 成功（例如分頁未開啟）。未送達時，可使用 JSON 下載用提示詞或直接編輯作為備援。\n只會轉傳帶有觸發標記的訊息，傳送目的地僅限這台電腦內。', 'パス': '路徑', 'パスをコピー': '複製路徑', 'パン＆スキャン（枠いっぱい・切れる）': '平移與掃描（填滿邊框・會裁切）', 'ファイルインポート': '從檔案匯入', 'フォルダを開く': '開啟資料夾', 'ブラウザ': '瀏覽器', 'ブラウザで chrome://extensions（Braveは brave://extensions）を開いてください。': '請在瀏覽器開啟 chrome://extensions（Brave 為 brave://extensions）。', 'ブラウザ標準の声': '瀏覽器標準聲音', 'ブラウザ標準の音声名（空欄で自動）': '瀏覽器標準聲音名稱（空白為自動）', 'ヘルスチェック用ポート(0=なし)': '健康檢查用連接埠（0=無）', 'ベースURL': '基礎 URL', 'ベース感情': '基準情感', 'マージ（追加のみ）': '合併（僅新增）', 'モデル': '模型', 'ライト': '淺色', 'ラベル': '標籤', 'リニア': '線性', 'レイアウト': '版面', 'レターボックス（全体表示・余白は黒）': 'Letterbox（完整顯示・邊距為黑色）', 'ロゴ': '標誌', 'ロック': '鎖定', 'ロックされた文面は削除できません。': '已鎖定的文字無法刪除。', 'ロック中': '已鎖定', 'ロック切替': '切換鎖定', 'ロック済みの文面はどちらの方法でも残ります。': '已鎖定的文字在任一方式下都會保留。', 'ロック（削除・更新不可）の文面は、インポートや自動連携でも消えません。': '已鎖定（不可刪除・更新）的文字，即使匯入或自動連動也不會消失。', 'ワイプ': '擦除', '中': '中', '任意です。後から追加・変更できます。選択しなければ標準画像が表示されます。': '選填。之後可新增・變更。若未選擇，將顯示標準圖片。', '位置・大きさ(px)': '位置・大小 (px)', '例: 交野、大阪、Kyoto': '例：交野、大阪、Kyoto', '保存': '儲存', '停止プロンプト': '停止提示詞', '停止プロンプトを表示': '顯示停止提示詞', '先にロックを解除してください。': '請先解除鎖定。', '全削除': '全部刪除', '全削除確認': '全部刪除確認', '内容を確認': '確認內容', '切替エフェクト': '切換效果', '切替時間(ms)': '切換時間 (ms)', '初期設定を保存しました。': '已儲存初始設定。', '初期設定ウィザード': '初始設定精靈', '初期設定ウィザードを再実行': '重新執行初始設定精靈', '削除': '刪除', '削除・更新不可（ロック）': '刪除・更新不可（鎖定）', '削除確認': '刪除確認', '動き': '動作', '参照…': '瀏覽…', '取り込み結果': '匯入結果', '取り込める画像がありませんでした（既に登録済みか、ファイルが見つかりません）。': '沒有可匯入的圖片（可能已註冊，或找不到檔案）。', '取消': '取消', '同じ文面が既にあるか、内容が不正です。': '已有相同文字，或內容不正確。', '同時起動アプリ': '同時啟動應用程式', '同時起動アプリに登録': '註冊到同時啟動應用程式', '名前': '名稱', '呼吸': '呼吸', '地名を入れてください': '請輸入地名', '基本': '基本', '基本の顔:': '基本臉部：', '声': '聲音', '変更プロンプト': '變更提示詞', '変更プロンプトを表示': '顯示變更提示詞', '大': '大', '大きさ': '大小', '天気': '天氣', '天気の地名': '天氣地名', '天気・気温を表示（Open-Meteo）': '顯示天氣・氣溫（Open-Meteo）', '完了': '完成', '定義文': '定義文', '定義文を表示（コピーして投稿）': '顯示定義文（複製並投稿）', '実行ファイルを選択': '選擇執行檔', '小': '小', '幅': '寬度', '座標を取得': '取得座標', '引数': '引數', '後で設定する': '稍後設定', '情報': '資訊', '感情': '情感', '感情ごとの画像。image\\感情名\\ フォルダに置くか、各行の「編集」から追加できます（未登録なら通常で代用）。': '各情感的圖片。請放入 image\\情感名稱\\ 資料夾，或從各列的「編輯」新增（未註冊時以平常替代）。', '感情と画像': '情感與圖片', '感情ボタン': '情感按鈕', '戻る': '返回', '拡張の接続待ち…（後回しでも構いません）': '等待擴充功能連線…（也可以稍後處理）', '拡張機能ページ': '擴充功能頁面', '拡張機能ページを開く': '開啟擴充功能頁面', '接続確認': '連線確認', '文の間（秒）': '句間停頓（秒）', '文言をコピー': '複製文字', '日付': '日期', '時計': '時鐘', '最小化・背面で起動': '以最小化・背景啟動', '最終受信: {time}': '最後接收：{time}', '有効': '啟用', '未検出': '未偵測', '未登録のままでも進めます。': '未註冊也可繼續。', '未登録（通常で代用）': '未註冊（以平常替代）', '未確認': '未確認', '本文': '本文', '検索中…': '搜尋中…', '横置きモニター用（顔中央／ひとこと下）': '橫向螢幕用（臉部中央／一句話在下）', '横置きモニター用（顔右）': '橫向螢幕用（臉部在右）', '横置きモニター用（顔左）': '橫向螢幕用（臉部在左）', '次へ': '下一步', '次回から同時起動アプリとして自動で起こす': '下次起作為同時啟動應用程式自動喚起', '状態': '狀態', '状態表示': '狀態顯示', '現在のチャット: {title}': '目前聊天：{title}', '現在のチャット: 未検出': '目前聊天：未偵測', '現在のチャットがまだ検出できていません。YoMuse連携が有効なタブを開いてから試してください。': '尚未偵測到目前聊天。請開啟已啟用 YoMuse 連動的分頁後再試。', '現在のチャットを登録': '註冊目前聊天', '現在の位置を数値に反映': '將目前位置反映到數值', '画像 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)': '圖片 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)', '画像の表示方法': '圖片顯示方式', '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。\n保存先: image\\{emotion}\\': '請將圖片拖放到這裡，或從「新增」選擇。\n儲存位置：image\\{emotion}\\', '画像を読み込めません': '無法讀取圖片', '画像を選択': '選擇圖片', '画像を選択…': '選擇圖片…', '登録済みの画像を表示しています': '正在顯示已註冊的圖片', '窓タイトル': '視窗標題', '終了': '結束', '終了時にチャット窓も閉じる': '結束時也關閉聊天視窗', '終了時クローズ': '結束時關閉', '経度': '經度', '編集': '編輯', '緯度': '緯度', '縦置きモニター用（ひとこと上／顔下）': '直向螢幕用（一句話在上／臉部在下）', '縦置きモニター用（顔上／ひとこと下）': '直向螢幕用（臉部在上／一句話在下）', '縦置きモニター用（顔大きく）': '直向螢幕用（臉部放大）', '置換（ロック以外を入れ替え）': '取代（替換鎖定以外項目）', '自分側': '自己側', '自動': '自動', '自動で読み上げる': '自動朗讀', '表示': '顯示', '表示する項目': '要顯示的項目', '見た目': '外觀', '見つかりませんでした。地名を変えてみてください': '找不到。請嘗試變更地名', '言語': '語言', '設定': '設定', '設定ボタン': '設定按鈕', '話者': '說話者', '話者を{count}件取得しました': '已取得 {count} 位說話者', '話者一覧を取得': '取得說話者清單', '話者一覧を取得できませんでした。エンジンは起動していますか？': '無法取得說話者清單。引擎是否正在執行？', '話者一覧を取得中…': '正在取得說話者清單…', '読み上げとアバター連携にはブラウザ拡張（YoMuse）が必要です。\n1. ブラウザの拡張機能ページを開く\n2. デベロッパーモードをONにする\n3.「パッケージ化されていない拡張機能を読み込む」で下のフォルダを選ぶ\n4. muse.ai を開くと、ここに接続が表示されます': '朗讀與虛擬替身連動需要瀏覽器擴充功能（YoMuse）。\n1. 開啟瀏覽器的擴充功能頁面\n2. 將開發人員模式設為 ON\n3. 以「載入未封裝擴充功能」選擇下方資料夾\n4. 開啟 muse.ai 後，這裡會顯示連線狀態', '読み取れるひとことがありませんでした。未登録のまま進めます。': '沒有可讀取的一句話。可以未註冊直接繼續。', '読めません': '無法讀取', '貼り付けインポート': '貼上匯入', '起動しました。少し待って接続確認してください': '已啟動。請稍候後確認連線', '起動失敗: {error}': '啟動失敗：{error}', '起動時にチャット窓を開く': '啟動時開啟聊天視窗', '起動時に一緒に開くアプリ（音声エンジン等）。終了時に閉じるのは、このアプリが起動したものだけです。': '啟動時一併開啟的應用程式（語音引擎等）。結束時只會關閉由本應用程式啟動的項目。', '起動遅延(秒)': '啟動延遲（秒）', '追加': '新增', '追加 {added} / 重複スキップ {skipped} / ロック保護 {locked} / 削除 {removed} / 不正 {invalid}\nバックアップ: {backup}': '新增 {added} / 略過重複 {skipped} / 鎖定保護 {locked} / 刪除 {removed} / 不正確 {invalid}\n備份：{backup}', '追加…': '新增…', '追加できません': '無法新增', '通常の顔として表示されます。後から追加・変更もできます。': '將作為平常的臉部顯示。之後也可新增・變更。', '速さ': '速度', '選択を削除': '刪除所選', '選択を解除': '解除選擇', '閉じる': '關閉', '閉じるボタンでトレイに隠す': '以關閉按鈕隱藏到系統匣', '開いたまま': '保持開啟', '音声': '語音', '音声エンジン': '語音引擎', '音量': '音量', '顔': '臉部', '高さ': '高度', '黒フェード': '黑色淡化', '（ひとことが未登録です）': '（一句話尚未註冊）', '（他に{count}件の候補）': '（另有 {count} 個候選）', '（未登録）': '（未註冊）', '（未選択）': '（未選擇）', '＋ 追加': '＋ 新增', 'OpenAI互換API': 'OpenAI 相容 API', 'ブラウザ標準（Web Speech）': '瀏覽器標準（Web Speech）', '読み上げなし': '不朗讀', '週1回・20件': '每週 1 次・20 項', '毎日・10件': '每天・10 項', 'エンジンの起動は不要です': '不需要啟動引擎', 'ベースURLが未入力です': '尚未輸入基礎 URL', '接続できました（{status}）': '已連線（{status}）', '接続できません: {error}': '無法連線：{error}', '{engine} が応答しています（ポート{port}）': '{engine} 正在回應（連接埠 {port}）', '{engine} が起動していません（ポート{port}無応答）': '{engine} 尚未啟動（連接埠 {port} 無回應）', '不明なエンジンです': '未知引擎', '快晴': '晴朗無雲', '晴れ': '晴天', '晴れ時々曇り': '晴時多雲', '曇り': '陰天', '霧': '霧', '小雨': '小雨', '雨': '雨', '大雨': '大雨', '雪': '雪', '大雪': '大雪', 'にわか雨': '陣雨', '激しい雨': '強降雨', '雷雨': '雷雨', 'このソフトウェアについて': '關於此軟體', 'バージョン {version}': '版本 {version}', 'Museのチャットを読み上げ、アバターの住処（ガジェット）に状態と感情を伝えるソフトウェアです。': '朗讀 Muse 聊天，並將狀態和情感傳遞到頭像的家（小工具）的軟體。', 'ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License\nKen Burns／切替エフェクトは Cinematic Slideshow を参考に移植しています。': '瀏覽器擴充功能：YoMuse {version}\n小工具：YoMuse Home {version}\n\n使用本機語音引擎時，朗讀文字只會傳送到此電腦內的引擎。情感分析也在瀏覽器擴充功能內進行，正文不會傳送到小工具。\n\n授權：MIT License\nKen Burns／切換效果參考 Cinematic Slideshow 移植。'}, 'de': {'APIキー': 'API-Schlüssel', 'APIキーは設定ファイルに保存されます。クラウドAPIでは文章が外部に送られます。': 'Der API-Schlüssel wird in der Einstellungsdatei gespeichert. Bei einer Cloud-API wird der Text nach außen gesendet.', 'Extra感情を有効化（照れ・好意・安心など22種）': 'Extra-Emotionen aktivieren (22 Arten, z. B. Schüchternheit, Zuneigung, Erleichterung)', 'JSONとして読めませんでした: {error}': 'Konnte nicht als JSON gelesen werden: {error}', 'JSONを貼り付け': 'JSON einfügen', 'JSONダウンロード用': 'Für JSON-Download', 'JSONダウンロード用プロンプトを表示': 'Prompt für JSON-Download anzeigen', 'Ken Burnsを使う場合は、パターンを1つ以上選んでください。': 'Wenn Sie Ken Burns verwenden, wählen Sie mindestens ein Muster.', 'Ken Burnsパターン': 'Ken-Burns-Muster', 'Ken Burns強さ': 'Ken-Burns-Stärke', 'Museが出したJSON（または文面一覧）を貼り付けてください。': 'Fügen Sie das von Muse ausgegebene JSON (oder die Textliste) ein.', 'Museの出力をここに貼り付けてください': 'Fügen Sie hier die Ausgabe von Muse ein', 'Muse側': 'Claude-Seite', 'Muse側と自分側で、エンジン・話者・速さ・音量・文の間を個別に設定できます。変更はYoMuse拡張と同期します。': 'Engine, Sprecher, Geschwindigkeit, Lautstärke und Satzpause können für die Claude-Seite und die eigene Seite getrennt eingestellt werden. Änderungen werden mit der YoMuse-Erweiterung synchronisiert.', 'Muse側の音声エンジン': 'Sprach-Engine für die Claude-Seite', 'Muse側の音声エンジンを選択してください。自分側や速さ・音量などの細かい設定は、後から設定の「音声」タブで変更できます。': 'Wählen Sie die Sprach-Engine für die Claude-Seite. Detaillierte Einstellungen wie die eigene Seite, Geschwindigkeit und Lautstärke können später im Tab „Stimme“ der Einstellungen geändert werden.', 'Today: high {high}°, low {low}°.': 'Heute: Höchstwert {high}°, Tiefstwert {low}°.', 'YoMuse Home へようこそ。\nアバターの住処（ガジェット）を一緒に整えましょう。': 'Willkommen bei YoMuse Home.\nRichten wir gemeinsam das Zuhause des Avatars (Gadget) ein.', 'avatar-pack.json を選択': 'avatar-pack.json auswählen', 'lines JSONを選択': 'lines-JSON auswählen', '{count}件を読み取りました。不要なものはチェックを外してください。': '{count} Einträge gelesen. Deaktivieren Sie nicht benötigte Einträge.', '{count}枚': '{count} Bilder', '{count}枚を取り込みました。': '{count} Bilder importiert.', '{emotion}の画像を選択してください。({current}/{total})': 'Wählen Sie ein Bild für {emotion}. ({current}/{total})', '{engine} が見つかりません。入手先: {url}': '{engine} nicht gefunden. Bezugsquelle: {url}', '{label}の画像を全て削除しますか？（{count}枚）': 'Alle Bilder für {label} löschen? ({count} Bilder)', '{label}（{emotion}）の画像': 'Bilder für {label} ({emotion})', '{place}: {condition}, {temp}°.': '{place}: {condition}, {temp}°.', '⚠ 未反映の変更があります。変更プロンプトを投稿してください。': '⚠ Es gibt nicht übernommene Änderungen. Posten Sie den Änderungsprompt.', '✓ 拡張と接続できています。設定が反映されます': '✓ Mit der Erweiterung verbunden. Die Einstellungen werden übernommen', '\u3000降水 {percent}%': '\u3000Niederschlag {percent}%', '「{text}」を削除しますか？': '„{text}“ löschen?', 'このチャットのベースを解除': 'Basis dieses Chats aufheben', 'このチャットのベース感情にする（{label}）': 'Als Basisemotion dieses Chats festlegen ({label})', 'このチャットの呼び名:': 'Bezeichnung dieses Chats:', 'この画像を削除しますか？\n{name}': 'Dieses Bild löschen?\n{name}', 'これで初期設定は完了です。「完了」を押すと保存されます。': 'Die Ersteinrichtung ist abgeschlossen. Klicken Sie auf „Fertig“, um zu speichern.', 'なし': 'Keine', 'ひとこと': 'Einzeiler', 'ひとことは任意です。登録する場合は、Museでサイドチャットを作成し、下の文言を投稿してください。次にClaudeの出力を貼り付けて、内容を確認してから登録します。': 'Einzeiler sind optional. Zum Registrieren erstellen Sie in Muse einen Side-Chat und posten Sie den folgenden Text. Fügen Sie anschließend die Ausgabe von Muse ein und registrieren Sie sie nach Prüfung des Inhalts.', 'ひとことを受信しました（追加 {count}件）': 'Einzeiler empfangen ({count} hinzugefügt)', 'ひとこと編集': 'Einzeiler bearbeiten', 'ひとこと連携': 'Einzeiler-Verknüpfung', 'まだありません': 'Noch keine', 'アバター': 'Avatar', 'アバターの標準画像を選択してください。': 'Wählen Sie das Standardbild des Avatars.', 'アバターパックをまとめて取り込む': 'Avatar-Paket gesammelt importieren', 'アバター名': 'Avatarname', 'アバター表示設定': 'Einstellungen zur Avataranzeige', 'アプリ終了時に一緒に閉じる': 'Beim Beenden der App mit schließen', 'アーク': 'Bogen', 'インポート': 'Importieren', 'インポート方法': 'Importmethode', 'インポート結果': 'Importergebnis', 'ウェーブ': 'Welle', 'エクスポート': 'Exportieren', 'エッジスキャン': 'Kantenscan', 'エンジンを起動': 'Engine starten', 'カテゴリ': 'Kategorie', 'ガジェットのレイアウトを選択してください。後からも変更可能です。': 'Wählen Sie das Layout des Gadgets. Es kann später geändert werden.', 'ガジェット窓': 'Gadget-Fenster', 'クリックで次のひとこと': 'Klicken für den nächsten Einzeiler', 'クロスフェード': 'Überblendung', 'グリッド': 'Raster', 'コピー': 'Kopieren', 'コピーして、連携用サイドチャットに投稿してください。': 'Kopieren und im verknüpften Side-Chat posten.', 'システム設定': 'Systemeinstellung', 'シャッター': 'Lamellen', 'ジグザグ': 'Zickzack', 'スパイラル': 'Spirale', 'スライド': 'Schieben', 'ズーム': 'Zoom', 'ダーク': 'Dunkel', 'チャット': 'Chat', 'チャットURL': 'Chat-URL', 'チャットはブラウザ窓で開きます。ブラウザは自動検出されます。': 'Der Chat wird in einem Browserfenster geöffnet. Der Browser wird automatisch erkannt.', 'チャット別ベース感情: 感情ボタンの右クリックからも登録できます。': 'Basisemotion pro Chat: kann auch per Rechtsklick auf die Emotionsbuttons registriert werden.', 'チャット感情検出（YoMuse拡張内で解析・既定ON）': 'Chat-Emotionserkennung (Analyse in der YoMuse-Erweiterung, standardmäßig EIN)', 'チャット窓': 'Chatfenster', 'チャット窓の位置を覚える': 'Position des Chatfensters merken', 'テーマ': 'Farbschema', 'トリガー自動連携を有効にするには、Museでサイドチャットを新規作成し、下の定義文を投稿してください。\nただし自動連携は100%を保証しません（タブが開いていない等）。届かない時は、JSONダウンロード用プロンプトや直接編集がフォールバックになります。\n転送されるのはトリガー付きメッセージだけで、送信先はこのPC内のみです。': 'Um die automatische Trigger-Verknüpfung zu aktivieren, erstellen Sie in Muse einen neuen Side-Chat und posten Sie den folgenden Definitionstext.\nDie automatische Verknüpfung ist jedoch nicht zu 100 % garantiert (z. B. wenn der Tab nicht geöffnet ist). Wenn nichts ankommt, dienen der Prompt für den JSON-Download oder die direkte Bearbeitung als Fallback.\nÜbertragen werden nur Nachrichten mit Trigger, und das Ziel ist nur dieser PC.', 'パス': 'Pfad', 'パスをコピー': 'Pfad kopieren', 'パン＆スキャン（枠いっぱい・切れる）': 'Pan & Scan (bildschirmfüllend, Beschnitt)', 'ファイルインポート': 'Dateiimport', 'フォルダを開く': 'Ordner öffnen', 'ブラウザ': 'Browser', 'ブラウザで chrome://extensions（Braveは brave://extensions）を開いてください。': 'Öffnen Sie im Browser chrome://extensions (Brave: brave://extensions).', 'ブラウザ標準の声': 'Browser-Standardstimme', 'ブラウザ標準の音声名（空欄で自動）': 'Name der Browser-Standardstimme (leer = automatisch)', 'ヘルスチェック用ポート(0=なし)': 'Port für Health Check (0 = keiner)', 'ベースURL': 'Basis-URL', 'ベース感情': 'Basisemotion', 'マージ（追加のみ）': 'Zusammenführen (nur hinzufügen)', 'モデル': 'Modell', 'ライト': 'Hell', 'ラベル': 'Bezeichnung', 'リニア': 'Linear', 'レイアウト': 'Layout', 'レターボックス（全体表示・余白は黒）': 'Letterbox (vollständige Anzeige, schwarze Ränder)', 'ロゴ': 'Logo', 'ロック': 'Sperrung', 'ロックされた文面は削除できません。': 'Gesperrte Texte können nicht gelöscht werden.', 'ロック中': 'Gesperrt', 'ロック切替': 'Sperre umschalten', 'ロック済みの文面はどちらの方法でも残ります。': 'Gesperrte Texte bleiben bei beiden Methoden erhalten.', 'ロック（削除・更新不可）の文面は、インポートや自動連携でも消えません。': 'Gesperrte Texte (nicht lösch- oder aktualisierbar) verschwinden auch durch Import oder automatische Verknüpfung nicht.', 'ワイプ': 'Wischen', '中': 'Mittel', '任意です。後から追加・変更できます。選択しなければ標準画像が表示されます。': 'Optional. Kann später hinzugefügt oder geändert werden. Ohne Auswahl wird das Standardbild angezeigt.', '位置・大きさ(px)': 'Position und Größe (px)', '例: 交野、大阪、Kyoto': 'Beispiel: 交野, 大阪, Kyoto', '保存': 'Speichern', '停止プロンプト': 'Stopp-Prompt', '停止プロンプトを表示': 'Stopp-Prompt anzeigen', '先にロックを解除してください。': 'Heben Sie zuerst die Sperre auf.', '全削除': 'Alle löschen', '全削除確認': 'Bestätigung: Alle löschen', '内容を確認': 'Inhalt prüfen', '切替エフェクト': 'Übergangseffekt', '切替時間(ms)': 'Übergangszeit (ms)', '初期設定を保存しました。': 'Ersteinstellungen gespeichert.', '初期設定ウィザード': 'Assistent für die Ersteinrichtung', '初期設定ウィザードを再実行': 'Assistenten für die Ersteinrichtung erneut ausführen', '削除': 'Löschen', '削除・更新不可（ロック）': 'Nicht lösch- oder aktualisierbar (Sperre)', '削除確認': 'Löschbestätigung', '動き': 'Bewegung', '参照…': 'Durchsuchen…', '取り込み結果': 'Importergebnis', '取り込める画像がありませんでした（既に登録済みか、ファイルが見つかりません）。': 'Keine importierbaren Bilder gefunden (bereits registriert oder Datei nicht gefunden).', '取消': 'Abbrechen', '同じ文面が既にあるか、内容が不正です。': 'Derselbe Text ist bereits vorhanden oder der Inhalt ist ungültig.', '同時起動アプリ': 'Gleichzeitig startende Apps', '同時起動アプリに登録': 'Als gleichzeitig startende App registrieren', '名前': 'Name', '呼吸': 'Atmen', '地名を入れてください': 'Geben Sie einen Ortsnamen ein', '基本': 'Allgemein', '基本の顔:': 'Basisgesicht:', '声': 'Stimme', '変更プロンプト': 'Änderungsprompt', '変更プロンプトを表示': 'Änderungsprompt anzeigen', '大': 'Groß', '大きさ': 'Größe', '天気': 'Wetter', '天気の地名': 'Ortsname für das Wetter', '天気・気温を表示（Open-Meteo）': 'Wetter und Temperatur anzeigen (Open-Meteo)', '完了': 'Fertig', '定義文': 'Definitionstext', '定義文を表示（コピーして投稿）': 'Definitionstext anzeigen (kopieren und posten)', '実行ファイルを選択': 'Ausführbare Datei auswählen', '小': 'Klein', '幅': 'Breite', '座標を取得': 'Koordinaten abrufen', '引数': 'Argumente', '後で設定する': 'Später einrichten', '情報': 'Informationen', '感情': 'Emotion', '感情ごとの画像。image\\感情名\\ フォルダに置くか、各行の「編集」から追加できます（未登録なら通常で代用）。': 'Bilder pro Emotion. Legen Sie sie im Ordner image\\Emotionsname\\ ab oder fügen Sie sie über „Bearbeiten“ in jeder Zeile hinzu (ohne Registrierung wird „Normal“ verwendet).', '感情と画像': 'Emotionen und Bilder', '感情ボタン': 'Emotionsbuttons', '戻る': 'Zurück', '拡張の接続待ち…（後回しでも構いません）': 'Warten auf Verbindung mit der Erweiterung … (kann später erfolgen)', '拡張機能ページ': 'Erweiterungsseite', '拡張機能ページを開く': 'Erweiterungsseite öffnen', '接続確認': 'Verbindung prüfen', '文の間（秒）': 'Pause zwischen Sätzen (Sekunden)', '文言をコピー': 'Text kopieren', '日付': 'Datum', '時計': 'Uhr', '最小化・背面で起動': 'Minimiert/im Hintergrund starten', '最終受信: {time}': 'Letzter Empfang: {time}', '有効': 'Aktiviert', '未検出': 'Nicht erkannt', '未登録のままでも進めます。': 'Sie können auch ohne Registrierung fortfahren.', '未登録（通常で代用）': 'Nicht registriert (Normal wird verwendet)', '未確認': 'Nicht geprüft', '本文': 'Text', '検索中…': 'Suche läuft…', '横置きモニター用（顔中央／ひとこと下）': 'Für Querformat-Monitor (Gesicht mittig / Einzeiler unten)', '横置きモニター用（顔右）': 'Für Querformat-Monitor (Gesicht rechts)', '横置きモニター用（顔左）': 'Für Querformat-Monitor (Gesicht links)', '次へ': 'Weiter', '次回から同時起動アプリとして自動で起こす': 'Ab dem nächsten Mal automatisch als gleichzeitig startende App starten', '状態': 'Status', '状態表示': 'Statusanzeige', '現在のチャット: {title}': 'Aktueller Chat: {title}', '現在のチャット: 未検出': 'Aktueller Chat: nicht erkannt', '現在のチャットがまだ検出できていません。YoMuse連携が有効なタブを開いてから試してください。': 'Der aktuelle Chat wurde noch nicht erkannt. Öffnen Sie einen Tab mit aktivierter YoMuse-Verknüpfung und versuchen Sie es erneut.', '現在のチャットを登録': 'Aktuellen Chat registrieren', '現在の位置を数値に反映': 'Aktuelle Position in Zahlen übernehmen', '画像 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)': 'Bild (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)', '画像の表示方法': 'Bildanzeigemethode', '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。\n保存先: image\\{emotion}\\': 'Ziehen Sie Bilder hierher und legen Sie sie ab, oder wählen Sie sie über „Hinzufügen“ aus.\nSpeicherort: image\\{emotion}\\', '画像を読み込めません': 'Bild kann nicht gelesen werden', '画像を選択': 'Bild auswählen', '画像を選択…': 'Bild auswählen…', '登録済みの画像を表示しています': 'Registriertes Bild wird angezeigt', '窓タイトル': 'Fenstertitel', '終了': 'Beenden', '終了時にチャット窓も閉じる': 'Beim Beenden auch das Chatfenster schließen', '終了時クローズ': 'Beim Beenden schließen', '経度': 'Längengrad', '編集': 'Bearbeiten', '緯度': 'Breitengrad', '縦置きモニター用（ひとこと上／顔下）': 'Für Hochformat-Monitor (Einzeiler oben / Gesicht unten)', '縦置きモニター用（顔上／ひとこと下）': 'Für Hochformat-Monitor (Gesicht oben / Einzeiler unten)', '縦置きモニター用（顔大きく）': 'Für Hochformat-Monitor (Gesicht groß)', '置換（ロック以外を入れ替え）': 'Ersetzen (alles außer Gesperrtem austauschen)', '自分側': 'Eigene Seite', '自動': 'Automatisch', '自動で読み上げる': 'Automatisch vorlesen', '表示': 'Anzeigen', '表示する項目': 'Anzuzeigende Elemente', '見た目': 'Aussehen', '見つかりませんでした。地名を変えてみてください': 'Nicht gefunden. Versuchen Sie einen anderen Ortsnamen', '言語': 'Sprache', '設定': 'Einstellungen', '設定ボタン': 'Einstellungsbutton', '話者': 'Sprecher', '話者を{count}件取得しました': '{count} Sprecher abgerufen', '話者一覧を取得': 'Sprecherliste abrufen', '話者一覧を取得できませんでした。エンジンは起動していますか？': 'Die Sprecherliste konnte nicht abgerufen werden. Läuft die Engine?', '話者一覧を取得中…': 'Sprecherliste wird abgerufen…', '読み上げとアバター連携にはブラウザ拡張（YoMuse）が必要です。\n1. ブラウザの拡張機能ページを開く\n2. デベロッパーモードをONにする\n3.「パッケージ化されていない拡張機能を読み込む」で下のフォルダを選ぶ\n4. muse.ai を開くと、ここに接続が表示されます': 'Für das Vorlesen und die Avatar-Verknüpfung ist die Browser-Erweiterung (YoMuse) erforderlich.\n1. Öffnen Sie die Erweiterungsseite des Browsers\n2. Schalten Sie den Entwicklermodus EIN\n3. Wählen Sie mit „Entpackte Erweiterung laden“ den folgenden Ordner\n4. Wenn Sie muse.ai öffnen, wird die Verbindung hier angezeigt', '読み取れるひとことがありませんでした。未登録のまま進めます。': 'Keine lesbaren Einzeiler gefunden. Sie können ohne Registrierung fortfahren.', '読めません': 'Nicht lesbar', '貼り付けインポート': 'Einfügeimport', '起動しました。少し待って接続確認してください': 'Gestartet. Warten Sie kurz und prüfen Sie die Verbindung', '起動失敗: {error}': 'Start fehlgeschlagen: {error}', '起動時にチャット窓を開く': 'Chatfenster beim Start öffnen', '起動時に一緒に開くアプリ（音声エンジン等）。終了時に閉じるのは、このアプリが起動したものだけです。': 'Apps, die beim Start mit geöffnet werden (z. B. Sprach-Engine). Beim Beenden werden nur die von dieser App gestarteten geschlossen.', '起動遅延(秒)': 'Startverzögerung (Sekunden)', '追加': 'Hinzufügen', '追加 {added} / 重複スキップ {skipped} / ロック保護 {locked} / 削除 {removed} / 不正 {invalid}\nバックアップ: {backup}': 'Hinzugefügt {added} / Duplikate übersprungen {skipped} / durch Sperre geschützt {locked} / gelöscht {removed} / ungültig {invalid}\nBackup: {backup}', '追加…': 'Hinzufügen…', '追加できません': 'Kann nicht hinzugefügt werden', '通常の顔として表示されます。後から追加・変更もできます。': 'Wird als normales Gesicht angezeigt. Kann später hinzugefügt oder geändert werden.', '速さ': 'Geschwindigkeit', '選択を削除': 'Auswahl löschen', '選択を解除': 'Auswahl aufheben', '閉じる': 'Schließen', '閉じるボタンでトレイに隠す': 'Mit dem Schließen-Button im Tray verbergen', '開いたまま': 'Geöffnet lassen', '音声': 'Stimme', '音声エンジン': 'Sprach-Engine', '音量': 'Lautstärke', '顔': 'Gesicht', '高さ': 'Höhe', '黒フェード': 'Schwarzblende', '（ひとことが未登録です）': '(Keine Einzeiler registriert)', '（他に{count}件の候補）': '({count} weitere Kandidaten)', '（未登録）': '(Nicht registriert)', '（未選択）': '(Nicht ausgewählt)', '＋ 追加': '＋ Hinzufügen', 'OpenAI互換API': 'OpenAI-kompatible API', 'ブラウザ標準（Web Speech）': 'Browser-Standard (Web Speech)', '読み上げなし': 'Kein Vorlesen', '週1回・20件': 'Einmal pro Woche, 20 Einträge', '毎日・10件': 'Täglich, 10 Einträge', 'エンジンの起動は不要です': 'Die Engine muss nicht gestartet werden', 'ベースURLが未入力です': 'Die Basis-URL wurde nicht eingegeben', '接続できました（{status}）': 'Verbunden ({status})', '接続できません: {error}': 'Verbindung nicht möglich: {error}', '{engine} が応答しています（ポート{port}）': '{engine} antwortet (Port {port})', '{engine} が起動していません（ポート{port}無応答）': '{engine} läuft nicht (keine Antwort auf Port {port})', '不明なエンジンです': 'Unbekannte Engine', '快晴': 'Klarer Himmel', '晴れ': 'Sonnig', '晴れ時々曇り': 'Sonnig, zeitweise bewölkt', '曇り': 'Bewölkt', '霧': 'Nebel', '小雨': 'Leichter Regen', '雨': 'Regen', '大雨': 'Starker Regen', '雪': 'Schnee', '大雪': 'Starker Schneefall', 'にわか雨': 'Regenschauer', '激しい雨': 'Heftiger Regen', '雷雨': 'Gewitter', 'このソフトウェアについて': 'Über diese Software', 'バージョン {version}': 'Version {version}', 'Museのチャットを読み上げ、アバターの住処（ガジェット）に状態と感情を伝えるソフトウェアです。': 'Software, die Muse-Chats vorliest und Status und Emotion an das Zuhause des Avatars (Gadget) sendet.', 'ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License\nKen Burns／切替エフェクトは Cinematic Slideshow を参考に移植しています。': 'Browsererweiterung: YoMuse {version}\nGadget: YoMuse Home {version}\n\nMit einer lokalen Sprach-Engine wird der vorgelesene Text nur an die Engine auf diesem PC gesendet. Die Emotionsanalyse erfolgt ebenfalls in der Browsererweiterung; Chattext wird nicht an das Gadget gesendet.\n\nLizenz: MIT License\nKen-Burns- und Übergangseffekte wurden aus Cinematic Slideshow angepasst.'}, 'pt': {'APIキー': 'Chave de API', 'APIキーは設定ファイルに保存されます。クラウドAPIでは文章が外部に送られます。': 'A chave de API é salva no arquivo de configurações. Com uma API na nuvem, o texto é enviado para fora.', 'Extra感情を有効化（照れ・好意・安心など22種）': 'Ativar emoções Extra (22 tipos, como timidez, afeição e alívio)', 'JSONとして読めませんでした: {error}': 'Não foi possível ler como JSON: {error}', 'JSONを貼り付け': 'Colar JSON', 'JSONダウンロード用': 'Para download de JSON', 'JSONダウンロード用プロンプトを表示': 'Mostrar prompt para download de JSON', 'Ken Burnsを使う場合は、パターンを1つ以上選んでください。': 'Ao usar Ken Burns, selecione pelo menos um padrão.', 'Ken Burnsパターン': 'Padrões Ken Burns', 'Ken Burns強さ': 'Intensidade do Ken Burns', 'Museが出したJSON（または文面一覧）を貼り付けてください。': 'Cole o JSON (ou a lista de frases) gerado pelo Muse.', 'Museの出力をここに貼り付けてください': 'Cole aqui a saída do Muse', 'Muse側': 'Lado do Muse', 'Muse側と自分側で、エンジン・話者・速さ・音量・文の間を個別に設定できます。変更はYoMuse拡張と同期します。': 'Você pode definir separadamente mecanismo, locutor, velocidade, volume e pausa entre frases para o lado do Muse e para o seu lado. As alterações são sincronizadas com a extensão YoMuse.', 'Muse側の音声エンジン': 'Mecanismo de voz do lado do Muse', 'Muse側の音声エンジンを選択してください。自分側や速さ・音量などの細かい設定は、後から設定の「音声」タブで変更できます。': 'Selecione o mecanismo de voz do lado do Muse. Configurações detalhadas, como seu lado, velocidade e volume, podem ser alteradas depois na aba “Voz” das configurações.', 'Today: high {high}°, low {low}°.': 'Hoje: máxima {high}°, mínima {low}°.', 'YoMuse Home へようこそ。\nアバターの住処（ガジェット）を一緒に整えましょう。': 'Bem-vindo ao YoMuse Home.\nVamos preparar juntos a casa do avatar (gadget).', 'avatar-pack.json を選択': 'Selecionar avatar-pack.json', 'lines JSONを選択': 'Selecionar JSON de frases', '{count}件を読み取りました。不要なものはチェックを外してください。': '{count} itens lidos. Desmarque os que não forem necessários.', '{count}枚': '{count} imagens', '{count}枚を取り込みました。': '{count} imagens importadas.', '{emotion}の画像を選択してください。({current}/{total})': 'Selecione uma imagem para {emotion}. ({current}/{total})', '{engine} が見つかりません。入手先: {url}': '{engine} não encontrado. Obtenha em: {url}', '{label}の画像を全て削除しますか？（{count}枚）': 'Excluir todas as imagens de {label}? ({count} imagens)', '{label}（{emotion}）の画像': 'Imagens de {label} ({emotion})', '{place}: {condition}, {temp}°.': '{place}: {condition}, {temp}°.', '⚠ 未反映の変更があります。変更プロンプトを投稿してください。': '⚠ Há alterações não aplicadas. Publique o prompt de alteração.', '✓ 拡張と接続できています。設定が反映されます': '✓ Conectado à extensão. As configurações serão aplicadas', '\u3000降水 {percent}%': '\u3000Precipitação {percent}%', '「{text}」を削除しますか？': 'Excluir “{text}”?', 'このチャットのベースを解除': 'Remover a base deste chat', 'このチャットのベース感情にする（{label}）': 'Definir como emoção base deste chat ({label})', 'このチャットの呼び名:': 'Nome deste chat:', 'この画像を削除しますか？\n{name}': 'Excluir esta imagem?\n{name}', 'これで初期設定は完了です。「完了」を押すと保存されます。': 'A configuração inicial está concluída. Ela será salva ao clicar em “Concluir”.', 'なし': 'Nenhum', 'ひとこと': 'Frase curta', 'ひとことは任意です。登録する場合は、Museでサイドチャットを作成し、下の文言を投稿してください。次にClaudeの出力を貼り付けて、内容を確認してから登録します。': 'As frases curtas são opcionais. Para registrá-las, crie um chat lateral no Muse e publique o texto abaixo. Depois cole a saída do Muse, confira o conteúdo e registre.', 'ひとことを受信しました（追加 {count}件）': 'Frases curtas recebidas ({count} adicionadas)', 'ひとこと編集': 'Editar frases curtas', 'ひとこと連携': 'Integração de frases curtas', 'まだありません': 'Ainda nenhum', 'アバター': 'Avatar', 'アバターの標準画像を選択してください。': 'Selecione a imagem padrão do avatar.', 'アバターパックをまとめて取り込む': 'Importar pacote de avatar de uma vez', 'アバター名': 'Nome do avatar', 'アバター表示設定': 'Configurações de exibição do avatar', 'アプリ終了時に一緒に閉じる': 'Fechar junto ao sair do aplicativo', 'アーク': 'Arco', 'インポート': 'Importar', 'インポート方法': 'Método de importação', 'インポート結果': 'Resultado da importação', 'ウェーブ': 'Onda', 'エクスポート': 'Exportar', 'エッジスキャン': 'Varredura de bordas', 'エンジンを起動': 'Iniciar mecanismo', 'カテゴリ': 'Categoria', 'ガジェットのレイアウトを選択してください。後からも変更可能です。': 'Selecione o layout do gadget. Você pode alterá-lo depois.', 'ガジェット窓': 'Janela do gadget', 'クリックで次のひとこと': 'Clique para a próxima frase curta', 'クロスフェード': 'Crossfade', 'グリッド': 'Grade', 'コピー': 'Copiar', 'コピーして、連携用サイドチャットに投稿してください。': 'Copie e publique no chat lateral de integração.', 'システム設定': 'Configuração do sistema', 'シャッター': 'Obturador', 'ジグザグ': 'Zigue-zague', 'スパイラル': 'Espiral', 'スライド': 'Deslizar', 'ズーム': 'Zoom', 'ダーク': 'Escuro', 'チャット': 'Chat', 'チャットURL': 'URL do chat', 'チャットはブラウザ窓で開きます。ブラウザは自動検出されます。': 'O chat abre em uma janela do navegador. O navegador é detectado automaticamente.', 'チャット別ベース感情: 感情ボタンの右クリックからも登録できます。': 'Emoção base por chat: também pode ser registrada clicando com o botão direito em um botão de emoção.', 'チャット感情検出（YoMuse拡張内で解析・既定ON）': 'Detecção de emoção do chat (analisada na extensão YoMuse; ativada por padrão)', 'チャット窓': 'Janela do chat', 'チャット窓の位置を覚える': 'Lembrar posição da janela do chat', 'テーマ': 'Tema', 'トリガー自動連携を有効にするには、Museでサイドチャットを新規作成し、下の定義文を投稿してください。\nただし自動連携は100%を保証しません（タブが開いていない等）。届かない時は、JSONダウンロード用プロンプトや直接編集がフォールバックになります。\n転送されるのはトリガー付きメッセージだけで、送信先はこのPC内のみです。': 'Para ativar a integração automática por gatilho, crie um novo chat lateral no Muse e publique o texto de definição abaixo.\nPorém, a integração automática não é 100% garantida (por exemplo, se a aba não estiver aberta). Se não chegar, use como alternativa o prompt para download de JSON ou a edição direta.\nApenas mensagens com gatilho são transferidas, e o destino é somente este PC.', 'パス': 'Caminho', 'パスをコピー': 'Copiar caminho', 'パン＆スキャン（枠いっぱい・切れる）': 'Pan & scan (preenche o quadro; corta)', 'ファイルインポート': 'Importar arquivo', 'フォルダを開く': 'Abrir pasta', 'ブラウザ': 'Navegador', 'ブラウザで chrome://extensions（Braveは brave://extensions）を開いてください。': 'Abra chrome://extensions no navegador (no Brave, brave://extensions).', 'ブラウザ標準の声': 'Voz padrão do navegador', 'ブラウザ標準の音声名（空欄で自動）': 'Nome da voz padrão do navegador (vazio para automático)', 'ヘルスチェック用ポート(0=なし)': 'Porta de verificação de integridade (0 = nenhuma)', 'ベースURL': 'URL base', 'ベース感情': 'Emoção base', 'マージ（追加のみ）': 'Mesclar (somente adicionar)', 'モデル': 'Modelo', 'ライト': 'Claro', 'ラベル': 'Rótulo', 'リニア': 'Linear', 'レイアウト': 'Layout', 'レターボックス（全体表示・余白は黒）': 'Letterbox (imagem inteira; margens pretas)', 'ロゴ': 'Logotipo', 'ロック': 'Bloquear', 'ロックされた文面は削除できません。': 'Frases bloqueadas não podem ser excluídas.', 'ロック中': 'Bloqueado', 'ロック切替': 'Alternar bloqueio', 'ロック済みの文面はどちらの方法でも残ります。': 'Frases bloqueadas permanecem em ambos os métodos.', 'ロック（削除・更新不可）の文面は、インポートや自動連携でも消えません。': 'Frases bloqueadas (não podem ser excluídas nem atualizadas) não desaparecem com importação ou integração automática.', 'ワイプ': 'Wipe', '中': 'Médio', '任意です。後から追加・変更できます。選択しなければ標準画像が表示されます。': 'Opcional. Você pode adicionar ou alterar depois. Se nada for selecionado, a imagem padrão será exibida.', '位置・大きさ(px)': 'Posição e tamanho (px)', '例: 交野、大阪、Kyoto': 'Ex.: Katano, Osaka, Kyoto', '保存': 'Salvar', '停止プロンプト': 'Prompt de parada', '停止プロンプトを表示': 'Mostrar prompt de parada', '先にロックを解除してください。': 'Desbloqueie primeiro.', '全削除': 'Excluir tudo', '全削除確認': 'Confirmação de exclusão total', '内容を確認': 'Verificar conteúdo', '切替エフェクト': 'Efeitos de transição', '切替時間(ms)': 'Tempo de transição (ms)', '初期設定を保存しました。': 'Configuração inicial salva.', '初期設定ウィザード': 'Assistente de configuração inicial', '初期設定ウィザードを再実行': 'Executar novamente o assistente de configuração inicial', '削除': 'Excluir', '削除・更新不可（ロック）': 'Não excluir nem atualizar (bloqueado)', '削除確認': 'Confirmação de exclusão', '動き': 'Movimento', '参照…': 'Procurar…', '取り込み結果': 'Resultado da importação', '取り込める画像がありませんでした（既に登録済みか、ファイルが見つかりません）。': 'Nenhuma imagem pôde ser importada (já registrada ou arquivo não encontrado).', '取消': 'Cancelar', '同じ文面が既にあるか、内容が不正です。': 'A mesma frase já existe ou o conteúdo é inválido.', '同時起動アプリ': 'Aplicativos de inicialização simultânea', '同時起動アプリに登録': 'Registrar nos aplicativos de inicialização simultânea', '名前': 'Nome', '呼吸': 'Respiração', '地名を入れてください': 'Digite um nome de lugar', '基本': 'Básico', '基本の顔:': 'Rosto base:', '声': 'Voz', '変更プロンプト': 'Prompt de alteração', '変更プロンプトを表示': 'Mostrar prompt de alteração', '大': 'Grande', '大きさ': 'Tamanho', '天気': 'Clima', '天気の地名': 'Local do clima', '天気・気温を表示（Open-Meteo）': 'Mostrar clima e temperatura (Open-Meteo)', '完了': 'Concluir', '定義文': 'Texto de definição', '定義文を表示（コピーして投稿）': 'Mostrar texto de definição (copiar e publicar)', '実行ファイルを選択': 'Selecionar executável', '小': 'Pequeno', '幅': 'Largura', '座標を取得': 'Obter coordenadas', '引数': 'Argumentos', '後で設定する': 'Configurar depois', '情報': 'Informações', '感情': 'Emoção', '感情ごとの画像。image\\感情名\\ フォルダに置くか、各行の「編集」から追加できます（未登録なら通常で代用）。': 'Imagens por emoção. Coloque-as na pasta image\\nome_da_emoção\\ ou adicione pelo “Editar” de cada linha (se não registrada, usa a padrão).', '感情と画像': 'Emoções e imagens', '感情ボタン': 'Botões de emoção', '戻る': 'Voltar', '拡張の接続待ち…（後回しでも構いません）': 'Aguardando conexão da extensão… (pode deixar para depois)', '拡張機能ページ': 'Página de extensões', '拡張機能ページを開く': 'Abrir página de extensões', '接続確認': 'Verificar conexão', '文の間（秒）': 'Pausa entre frases (segundos)', '文言をコピー': 'Copiar texto', '日付': 'Data', '時計': 'Relógio', '最小化・背面で起動': 'Iniciar minimizado/em segundo plano', '最終受信: {time}': 'Último recebimento: {time}', '有効': 'Ativado', '未検出': 'Não detectado', '未登録のままでも進めます。': 'Você pode continuar sem registrar.', '未登録（通常で代用）': 'Não registrado (usa o padrão)', '未確認': 'Não verificado', '本文': 'Texto', '検索中…': 'Pesquisando…', '横置きモニター用（顔中央／ひとこと下）': 'Para monitor horizontal (rosto no centro / frase curta abaixo)', '横置きモニター用（顔右）': 'Para monitor horizontal (rosto à direita)', '横置きモニター用（顔左）': 'Para monitor horizontal (rosto à esquerda)', '次へ': 'Avançar', '次回から同時起動アプリとして自動で起こす': 'Iniciar automaticamente como aplicativo simultâneo da próxima vez', '状態': 'Estado', '状態表示': 'Exibição de estado', '現在のチャット: {title}': 'Chat atual: {title}', '現在のチャット: 未検出': 'Chat atual: não detectado', '現在のチャットがまだ検出できていません。YoMuse連携が有効なタブを開いてから試してください。': 'O chat atual ainda não foi detectado. Abra uma aba com a integração YoMuse ativada e tente novamente.', '現在のチャットを登録': 'Registrar chat atual', '現在の位置を数値に反映': 'Aplicar posição atual aos valores', '画像 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)': 'Imagem (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)', '画像の表示方法': 'Método de exibição da imagem', '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。\n保存先: image\\{emotion}\\': 'Arraste e solte imagens aqui ou selecione em “Adicionar”.\nDestino: image\\{emotion}\\', '画像を読み込めません': 'Não foi possível ler a imagem', '画像を選択': 'Selecionar imagem', '画像を選択…': 'Selecionar imagem…', '登録済みの画像を表示しています': 'Exibindo imagem registrada', '窓タイトル': 'Título da janela', '終了': 'Sair', '終了時にチャット窓も閉じる': 'Fechar também a janela do chat ao sair', '終了時クローズ': 'Fechar ao sair', '経度': 'Longitude', '編集': 'Editar', '緯度': 'Latitude', '縦置きモニター用（ひとこと上／顔下）': 'Para monitor vertical (frase curta acima / rosto abaixo)', '縦置きモニター用（顔上／ひとこと下）': 'Para monitor vertical (rosto acima / frase curta abaixo)', '縦置きモニター用（顔大きく）': 'Para monitor vertical (rosto grande)', '置換（ロック以外を入れ替え）': 'Substituir (trocar exceto bloqueadas)', '自分側': 'Seu lado', '自動': 'Automático', '自動で読み上げる': 'Ler automaticamente', '表示': 'Mostrar', '表示する項目': 'Itens a exibir', '見た目': 'Aparência', '見つかりませんでした。地名を変えてみてください': 'Não encontrado. Tente outro nome de lugar', '言語': 'Idioma', '設定': 'Configurações', '設定ボタン': 'Botão de configurações', '話者': 'Locutor', '話者を{count}件取得しました': '{count} locutores obtidos', '話者一覧を取得': 'Obter lista de locutores', '話者一覧を取得できませんでした。エンジンは起動していますか？': 'Não foi possível obter a lista de locutores. O mecanismo está em execução?', '話者一覧を取得中…': 'Obtendo lista de locutores…', '読み上げとアバター連携にはブラウザ拡張（YoMuse）が必要です。\n1. ブラウザの拡張機能ページを開く\n2. デベロッパーモードをONにする\n3.「パッケージ化されていない拡張機能を読み込む」で下のフォルダを選ぶ\n4. muse.ai を開くと、ここに接続が表示されます': 'A leitura em voz alta e a integração do avatar exigem a extensão do navegador (YoMuse).\n1. Abra a página de extensões do navegador\n2. Ative o modo de desenvolvedor\n3. Em “Carregar sem compactação”, selecione a pasta abaixo\n4. Abra muse.ai e a conexão aparecerá aqui', '読み取れるひとことがありませんでした。未登録のまま進めます。': 'Nenhuma frase curta pôde ser lida. Você pode continuar sem registrar.', '読めません': 'Não foi possível ler', '貼り付けインポート': 'Importar colando', '起動しました。少し待って接続確認してください': 'Iniciado. Aguarde um pouco e verifique a conexão', '起動失敗: {error}': 'Falha ao iniciar: {error}', '起動時にチャット窓を開く': 'Abrir janela do chat ao iniciar', '起動時に一緒に開くアプリ（音声エンジン等）。終了時に閉じるのは、このアプリが起動したものだけです。': 'Aplicativos abertos junto na inicialização (mecanismo de voz etc.). Ao sair, apenas os iniciados por este aplicativo são fechados.', '起動遅延(秒)': 'Atraso de inicialização (segundos)', '追加': 'Adicionar', '追加 {added} / 重複スキップ {skipped} / ロック保護 {locked} / 削除 {removed} / 不正 {invalid}\nバックアップ: {backup}': 'Adicionadas {added} / duplicadas ignoradas {skipped} / protegidas por bloqueio {locked} / excluídas {removed} / inválidas {invalid}\nBackup: {backup}', '追加…': 'Adicionar…', '追加できません': 'Não foi possível adicionar', '通常の顔として表示されます。後から追加・変更もできます。': 'Será exibida como rosto padrão. Você pode adicionar ou alterar depois.', '速さ': 'Velocidade', '選択を削除': 'Excluir seleção', '選択を解除': 'Limpar seleção', '閉じる': 'Fechar', '閉じるボタンでトレイに隠す': 'Ocultar na bandeja com o botão fechar', '開いたまま': 'Manter aberto', '音声': 'Voz', '音声エンジン': 'Mecanismo de voz', '音量': 'Volume', '顔': 'Rosto', '高さ': 'Altura', '黒フェード': 'Fade para preto', '（ひとことが未登録です）': '(Nenhuma frase curta registrada)', '（他に{count}件の候補）': '({count} outros candidatos)', '（未登録）': '(Não registrado)', '（未選択）': '(Não selecionado)', '＋ 追加': '＋ Adicionar', 'OpenAI互換API': 'API compatível com OpenAI', 'ブラウザ標準（Web Speech）': 'Padrão do navegador (Web Speech)', '読み上げなし': 'Sem leitura em voz alta', '週1回・20件': 'Uma vez por semana · 20 itens', '毎日・10件': 'Diariamente · 10 itens', 'エンジンの起動は不要です': 'Não é necessário iniciar o mecanismo', 'ベースURLが未入力です': 'A URL base não foi inserida', '接続できました（{status}）': 'Conectado ({status})', '接続できません: {error}': 'Não foi possível conectar: {error}', '{engine} が応答しています（ポート{port}）': '{engine} está respondendo (porta {port})', '{engine} が起動していません（ポート{port}無応答）': '{engine} não está em execução (porta {port} sem resposta)', '不明なエンジンです': 'Mecanismo desconhecido', '快晴': 'Céu limpo', '晴れ': 'Ensolarado', '晴れ時々曇り': 'Ensolarado com nuvens ocasionais', '曇り': 'Nublado', '霧': 'Neblina', '小雨': 'Chuva leve', '雨': 'Chuva', '大雨': 'Chuva forte', '雪': 'Neve', '大雪': 'Neve forte', 'にわか雨': 'Pancadas de chuva', '激しい雨': 'Chuva intensa', '雷雨': 'Tempestade', 'このソフトウェアについて': 'Sobre este software', 'バージョン {version}': 'Versão {version}', 'Museのチャットを読み上げ、アバターの住処（ガジェット）に状態と感情を伝えるソフトウェアです。': 'Software que lê os chats do Muse em voz alta e envia estado e emoção para a casa do avatar (gadget).', 'ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License\nKen Burns／切替エフェクトは Cinematic Slideshow を参考に移植しています。': 'Extensão do navegador: YoMuse {version}\nGadget: YoMuse Home {version}\n\nCom um mecanismo de voz local, o texto lido é enviado apenas ao mecanismo neste PC. A análise de emoções também ocorre dentro da extensão; o texto do chat não é enviado ao gadget.\n\nLicença: MIT License\nOs efeitos Ken Burns e de transição foram adaptados do Cinematic Slideshow.'}, 'it': {'APIキー': 'Chiave API', 'APIキーは設定ファイルに保存されます。クラウドAPIでは文章が外部に送られます。': "La chiave API viene salvata nel file di configurazione. Con un'API cloud, il testo viene inviato all'esterno.", 'Extra感情を有効化（照れ・好意・安心など22種）': 'Abilita emozioni Extra (22 tipi, come timidezza, affetto e sollievo)', 'JSONとして読めませんでした: {error}': 'Impossibile leggere come JSON: {error}', 'JSONを貼り付け': 'Incolla JSON', 'JSONダウンロード用': 'Per il download JSON', 'JSONダウンロード用プロンプトを表示': 'Mostra il prompt per il download JSON', 'Ken Burnsを使う場合は、パターンを1つ以上選んでください。': 'Se usi Ken Burns, seleziona almeno un modello.', 'Ken Burnsパターン': 'Modello Ken Burns', 'Ken Burns強さ': 'Intensità Ken Burns', 'Museが出したJSON（または文面一覧）を貼り付けてください。': "Incolla il JSON (o l'elenco di frasi) generato da Muse.", 'Museの出力をここに貼り付けてください': "Incolla qui l'output di Muse", 'Muse側': 'Lato Muse', 'Muse側と自分側で、エンジン・話者・速さ・音量・文の間を個別に設定できます。変更はYoMuse拡張と同期します。': "Puoi impostare separatamente motore, voce, velocità, volume e pause tra le frasi per il lato Muse e per il tuo lato. Le modifiche vengono sincronizzate con l'estensione YoMuse.", 'Muse側の音声エンジン': 'Motore vocale del lato Muse', 'Muse側の音声エンジンを選択してください。自分側や速さ・音量などの細かい設定は、後から設定の「音声」タブで変更できます。': 'Seleziona il motore vocale per il lato Muse. Il tuo lato e le impostazioni dettagliate come velocità e volume possono essere modificati in seguito nella scheda "Voce" delle impostazioni.', 'Today: high {high}°, low {low}°.': 'Oggi: massima {high}°, minima {low}°.', 'YoMuse Home へようこそ。\nアバターの住処（ガジェット）を一緒に整えましょう。': "Benvenuto in YoMuse Home.\nPrepariamo insieme la casa dell'avatar (il gadget).", 'avatar-pack.json を選択': 'Seleziona avatar-pack.json', 'lines JSONを選択': 'Seleziona il JSON delle frasi', '{count}件を読み取りました。不要なものはチェックを外してください。': 'Ho letto {count} elementi. Deseleziona quelli non necessari.', '{count}枚': '{count} immagini', '{count}枚を取り込みました。': 'Ho importato {count} immagini.', '{emotion}の画像を選択してください。({current}/{total})': "Seleziona un'immagine per {emotion}. ({current}/{total})", '{engine} が見つかりません。入手先: {url}': '{engine} non trovato. Scaricalo da: {url}', '{label}の画像を全て削除しますか？（{count}枚）': 'Eliminare tutte le immagini di {label}? ({count} immagini)', '{label}（{emotion}）の画像': 'Immagini di {label} ({emotion})', '{place}: {condition}, {temp}°.': '{place}: {condition}, {temp}°.', '⚠ 未反映の変更があります。変更プロンプトを投稿してください。': '⚠ Ci sono modifiche non ancora applicate. Pubblica il prompt di modifica.', '✓ 拡張と接続できています。設定が反映されます': "✓ Connesso all'estensione. Le impostazioni verranno applicate", '\u3000降水 {percent}%': '\u3000Precipitazioni {percent}%', '「{text}」を削除しますか？': 'Eliminare "{text}"?', 'このチャットのベースを解除': "Rimuovi l'emozione base di questa chat", 'このチャットのベース感情にする（{label}）': 'Imposta come emozione base di questa chat ({label})', 'このチャットの呼び名:': 'Nome di questa chat:', 'この画像を削除しますか？\n{name}': 'Eliminare questa immagine?\n{name}', 'これで初期設定は完了です。「完了」を押すと保存されます。': 'La configurazione iniziale è completa. Premi "Fine" per salvare.', 'なし': 'Nessuno', 'ひとこと': 'Frase breve', 'ひとことは任意です。登録する場合は、Museでサイドチャットを作成し、下の文言を投稿してください。次にClaudeの出力を貼り付けて、内容を確認してから登録します。': "Le frasi brevi sono facoltative. Per registrarle, crea una chat secondaria in Muse e pubblica il testo seguente. Poi incolla l'output di Muse, controllane il contenuto e registralo.", 'ひとことを受信しました（追加 {count}件）': 'Frasi brevi ricevute ({count} aggiunte)', 'ひとこと編集': 'Modifica frasi brevi', 'ひとこと連携': 'Collegamento frasi brevi', 'まだありません': 'Non ancora', 'アバター': 'Avatar', 'アバターの標準画像を選択してください。': "Seleziona l'immagine standard dell'avatar.", 'アバターパックをまとめて取り込む': 'Importa un pacchetto avatar completo', 'アバター名': 'Nome avatar', 'アバター表示設定': 'Impostazioni di visualizzazione avatar', 'アプリ終了時に一緒に閉じる': "Chiudi insieme all'app", 'アーク': 'Arco', 'インポート': 'Importa', 'インポート方法': 'Metodo di importazione', 'インポート結果': 'Risultato importazione', 'ウェーブ': 'Onda', 'エクスポート': 'Esporta', 'エッジスキャン': 'Scansione bordi', 'エンジンを起動': 'Avvia motore', 'カテゴリ': 'Categoria', 'ガジェットのレイアウトを選択してください。後からも変更可能です。': 'Seleziona il layout del gadget. Potrai cambiarlo anche in seguito.', 'ガジェット窓': 'Finestra gadget', 'クリックで次のひとこと': 'Clicca per la prossima frase breve', 'クロスフェード': 'Otturatore', 'グリッド': 'Griglia', 'コピー': 'Copia', 'コピーして、連携用サイドチャットに投稿してください。': 'Copia e pubblica nella chat secondaria di collegamento.', 'システム設定': 'Impostazioni di sistema', 'シャッター': 'Onda? Otturatore', 'ジグザグ': 'Zigzag', 'スパイラル': 'Spirale', 'スライド': 'Scorrimento', 'ズーム': 'Zoom', 'ダーク': 'Scuro', 'チャット': 'Chat', 'チャットURL': 'URL chat', 'チャットはブラウザ窓で開きます。ブラウザは自動検出されます。': 'La chat si apre in una finestra del browser. Il browser viene rilevato automaticamente.', 'チャット別ベース感情: 感情ボタンの右クリックからも登録できます。': 'Emozione base per chat: puoi registrarla anche con un clic destro sul pulsante emozione.', 'チャット感情検出（YoMuse拡張内で解析・既定ON）': "Rilevamento emozioni chat (analizzato nell'estensione YoMuse, attivo per impostazione predefinita)", 'チャット窓': 'Finestra chat', 'チャット窓の位置を覚える': 'Ricorda la posizione della finestra chat', 'テーマ': 'Tema', 'トリガー自動連携を有効にするには、Museでサイドチャットを新規作成し、下の定義文を投稿してください。\nただし自動連携は100%を保証しません（タブが開いていない等）。届かない時は、JSONダウンロード用プロンプトや直接編集がフォールバックになります。\n転送されるのはトリガー付きメッセージだけで、送信先はこのPC内のみです。': 'Per abilitare il collegamento automatico tramite trigger, crea una nuova chat secondaria in Muse e pubblica il testo di definizione seguente.\nTuttavia, il collegamento automatico non è garantito al 100% (ad esempio se la scheda non è aperta). Se non arriva, usa come alternativa il prompt per il download JSON o la modifica diretta.\nVengono trasferiti solo i messaggi con trigger e la destinazione è solo questo PC.', 'パス': 'Percorso', 'パスをコピー': 'Copia percorso', 'パン＆スキャン（枠いっぱい・切れる）': 'Panoramica e scansione (a tutto riquadro, ritagliato)', 'ファイルインポート': 'Importa da file', 'フォルダを開く': 'Apri cartella', 'ブラウザ': 'Browser', 'ブラウザで chrome://extensions（Braveは brave://extensions）を開いてください。': 'Apri chrome://extensions nel browser (brave://extensions per Brave).', 'ブラウザ標準の声': 'Voce predefinita del browser', 'ブラウザ標準の音声名（空欄で自動）': 'Nome della voce predefinita del browser (vuoto = automatico)', 'ヘルスチェック用ポート(0=なし)': 'Porta per il controllo di integrità (0 = nessuna)', 'ベースURL': 'URL base', 'ベース感情': 'Emozione base', 'マージ（追加のみ）': 'Unisci (solo aggiunte)', 'モデル': 'Modello', 'ライト': 'Chiaro', 'ラベル': 'Etichetta', 'リニア': 'Lineare', 'レイアウト': 'Layout', 'レターボックス（全体表示・余白は黒）': 'Letterbox (immagine intera, margini neri)', 'ロゴ': 'Logo', 'ロック': 'Blocca', 'ロックされた文面は削除できません。': 'Le frasi bloccate non possono essere eliminate.', 'ロック中': 'Bloccato', 'ロック切替': 'Attiva/disattiva blocco', 'ロック済みの文面はどちらの方法でも残ります。': 'Le frasi bloccate restano con entrambi i metodi.', 'ロック（削除・更新不可）の文面は、インポートや自動連携でも消えません。': "Le frasi bloccate (non eliminabili né aggiornabili) non scompaiono con l'importazione o il collegamento automatico.", 'ワイプ': 'Tendina', '中': 'Medio', '任意です。後から追加・変更できます。選択しなければ標準画像が表示されます。': "Facoltativo. Puoi aggiungerla o cambiarla in seguito. Se non ne selezioni una, verrà mostrata l'immagine standard.", '位置・大きさ(px)': 'Posizione e dimensioni (px)', '例: 交野、大阪、Kyoto': 'Es.: Katano, Osaka, Kyoto', '保存': 'Salva', '停止プロンプト': 'Prompt di arresto', '停止プロンプトを表示': 'Mostra prompt di arresto', '先にロックを解除してください。': 'Sblocca prima.', '全削除': 'Elimina tutto', '全削除確認': 'Conferma eliminazione totale', '内容を確認': 'Controlla contenuto', '切替エフェクト': 'Effetto di transizione', '切替時間(ms)': 'Tempo di transizione (ms)', '初期設定を保存しました。': 'Configurazione iniziale salvata.', '初期設定ウィザード': 'Procedura guidata di configurazione iniziale', '初期設定ウィザードを再実行': 'Ripeti la procedura guidata di configurazione iniziale', '削除': 'Elimina', '削除・更新不可（ロック）': 'Blocco (non eliminabile né aggiornabile)', '削除確認': 'Conferma eliminazione', '動き': 'Movimento', '参照…': 'Sfoglia…', '取り込み結果': 'Risultato importazione', '取り込める画像がありませんでした（既に登録済みか、ファイルが見つかりません）。': 'Nessuna immagine importabile (già registrata o file non trovato).', '取消': 'Annulla', '同じ文面が既にあるか、内容が不正です。': 'La stessa frase esiste già o il contenuto non è valido.', '同時起動アプリ': 'App ad avvio simultaneo', '同時起動アプリに登録': 'Registra nelle app ad avvio simultaneo', '名前': 'Nome', '呼吸': 'Respiro', '地名を入れてください': 'Inserisci un nome di luogo', '基本': 'Base', '基本の顔:': 'Volto base:', '声': 'Voce', '変更プロンプト': 'Prompt di modifica', '変更プロンプトを表示': 'Mostra prompt di modifica', '大': 'Grande', '大きさ': 'Dimensioni', '天気': 'Meteo', '天気の地名': 'Luogo per il meteo', '天気・気温を表示（Open-Meteo）': 'Mostra meteo e temperatura (Open-Meteo)', '完了': 'Fine', '定義文': 'Testo di definizione', '定義文を表示（コピーして投稿）': 'Mostra testo di definizione (copia e pubblica)', '実行ファイルを選択': 'Seleziona file eseguibile', '小': 'Piccolo', '幅': 'Larghezza', '座標を取得': 'Ottieni coordinate', '引数': 'Argomenti', '後で設定する': 'Imposta in seguito', '情報': 'Informazioni', '感情': 'Emozione', '感情ごとの画像。image\\感情名\\ フォルダに置くか、各行の「編集」から追加できます（未登録なら通常で代用）。': 'Immagini per emozione. Metti i file nella cartella image\\nome-emozione\\ oppure aggiungili da "Modifica" in ogni riga (se non registrati, viene usato quello normale).', '感情と画像': 'Emozioni e immagini', '感情ボタン': 'Pulsanti emozione', '戻る': 'Indietro', '拡張の接続待ち…（後回しでも構いません）': "In attesa della connessione dell'estensione… (puoi rimandare)", '拡張機能ページ': 'Pagina delle estensioni', '拡張機能ページを開く': 'Apri pagina delle estensioni', '接続確認': 'Controlla connessione', '文の間（秒）': 'Pausa tra le frasi (secondi)', '文言をコピー': 'Copia testo', '日付': 'Data', '時計': 'Orologio', '最小化・背面で起動': 'Avvia minimizzato / in background', '最終受信: {time}': 'Ultima ricezione: {time}', '有効': 'Attivo', '未検出': 'Non rilevato', '未登録のままでも進めます。': 'Puoi continuare anche senza registrarle.', '未登録（通常で代用）': 'Non registrato (usa normale)', '未確認': 'Non verificato', '本文': 'Testo', '検索中…': 'Ricerca in corso…', '横置きモニター用（顔中央／ひとこと下）': 'Per monitor orizzontale (volto al centro / frase breve sotto)', '横置きモニター用（顔右）': 'Per monitor orizzontale (volto a destra)', '横置きモニター用（顔左）': 'Per monitor orizzontale (volto a sinistra)', '次へ': 'Avanti', '次回から同時起動アプリとして自動で起こす': 'Avvialo automaticamente come app ad avvio simultaneo dalla prossima volta', '状態': 'Stato', '状態表示': 'Visualizzazione stato', '現在のチャット: {title}': 'Chat attuale: {title}', '現在のチャット: 未検出': 'Chat attuale: non rilevata', '現在のチャットがまだ検出できていません。YoMuse連携が有効なタブを開いてから試してください。': 'La chat attuale non è ancora stata rilevata. Apri una scheda con il collegamento YoMuse attivo e riprova.', '現在のチャットを登録': 'Registra chat attuale', '現在の位置を数値に反映': 'Applica la posizione attuale ai valori numerici', '画像 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)': 'Immagini (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)', '画像の表示方法': 'Metodo di visualizzazione immagine', '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。\n保存先: image\\{emotion}\\': 'Trascina e rilascia le immagini qui, oppure selezionale da "Aggiungi".\nDestinazione: image\\{emotion}\\', '画像を読み込めません': "Impossibile leggere l'immagine", '画像を選択': 'Seleziona immagine', '画像を選択…': 'Seleziona immagine…', '登録済みの画像を表示しています': "Visualizzazione dell'immagine registrata", '窓タイトル': 'Titolo finestra', '終了': 'Esci', '終了時にチャット窓も閉じる': "Chiudi anche la finestra chat all'uscita", '終了時クローズ': "Chiudi all'uscita", '経度': 'Longitudine', '編集': 'Modifica', '緯度': 'Latitudine', '縦置きモニター用（ひとこと上／顔下）': 'Per monitor verticale (frase breve sopra / volto sotto)', '縦置きモニター用（顔上／ひとこと下）': 'Per monitor verticale (volto sopra / frase breve sotto)', '縦置きモニター用（顔大きく）': 'Per monitor verticale (volto grande)', '置換（ロック以外を入れ替え）': 'Sostituisci (rimpiazza tutto tranne i bloccati)', '自分側': 'Il tuo lato', '自動': 'Automatico', '自動で読み上げる': 'Leggi automaticamente', '表示': 'Mostra', '表示する項目': 'Elementi da mostrare', '見た目': 'Aspetto', '見つかりませんでした。地名を変えてみてください': 'Non trovato. Prova a cambiare il nome del luogo', '言語': 'Lingua', '設定': 'Impostazioni', '設定ボタン': 'Pulsante impostazioni', '話者': 'Voce parlante', '話者を{count}件取得しました': 'Ho ottenuto {count} voci', '話者一覧を取得': 'Ottieni elenco voci', '話者一覧を取得できませんでした。エンジンは起動していますか？': "Impossibile ottenere l'elenco delle voci. Il motore è in esecuzione?", '話者一覧を取得中…': 'Recupero elenco voci in corso…', '読み上げとアバター連携にはブラウザ拡張（YoMuse）が必要です。\n1. ブラウザの拡張機能ページを開く\n2. デベロッパーモードをONにする\n3.「パッケージ化されていない拡張機能を読み込む」で下のフォルダを選ぶ\n4. muse.ai を開くと、ここに接続が表示されます': 'Per la lettura e il collegamento con l\'avatar è necessaria l\'estensione del browser (YoMuse).\n1. Apri la pagina delle estensioni del browser\n2. Attiva la modalità sviluppatore\n3. Con "Carica estensione non pacchettizzata" seleziona la cartella seguente\n4. Apri muse.ai e qui apparirà la connessione', '読み取れるひとことがありませんでした。未登録のまま進めます。': 'Nessuna frase breve leggibile trovata. Puoi continuare senza registrarle.', '読めません': 'Illeggibile', '貼り付けインポート': 'Importa incollando', '起動しました。少し待って接続確認してください': 'Avviato. Attendi un momento e controlla la connessione', '起動失敗: {error}': 'Avvio non riuscito: {error}', '起動時にチャット窓を開く': "Apri la finestra chat all'avvio", '起動時に一緒に開くアプリ（音声エンジン等）。終了時に閉じるのは、このアプリが起動したものだけです。': "App da aprire insieme all'avvio (motore vocale ecc.). All'uscita vengono chiuse solo quelle avviate da questa app.", '起動遅延(秒)': 'Ritardo di avvio (secondi)', '追加': 'Aggiungi', '追加 {added} / 重複スキップ {skipped} / ロック保護 {locked} / 削除 {removed} / 不正 {invalid}\nバックアップ: {backup}': 'Aggiunte {added} / duplicati ignorati {skipped} / protette da blocco {locked} / eliminate {removed} / non valide {invalid}\nBackup: {backup}', '追加…': 'Aggiungi…', '追加できません': 'Impossibile aggiungere', '通常の顔として表示されます。後から追加・変更もできます。': 'Verrà mostrata come volto normale. Puoi aggiungerla o cambiarla in seguito.', '速さ': 'Velocità', '選択を削除': 'Elimina selezione', '選択を解除': 'Deseleziona', '閉じる': 'Chiudi', '閉じるボタンでトレイに隠す': 'Nascondi nella barra di sistema con il pulsante di chiusura', '開いたまま': 'Lascia aperto', '音声': 'Voce', '音声エンジン': 'Motore vocale', '音量': 'Volume', '顔': 'Volto', '高さ': 'Altezza', '黒フェード': 'Dissolvenza al nero', '（ひとことが未登録です）': '(Nessuna frase breve registrata)', '（他に{count}件の候補）': '(altri {count} candidati)', '（未登録）': '(Non registrato)', '（未選択）': '(Non selezionato)', '＋ 追加': '＋ Aggiungi', 'OpenAI互換API': 'API compatibile con OpenAI', 'ブラウザ標準（Web Speech）': 'Predefinita del browser (Web Speech)', '読み上げなし': 'Nessuna lettura', '週1回・20件': 'Una volta a settimana, 20 elementi', '毎日・10件': 'Ogni giorno, 10 elementi', 'エンジンの起動は不要です': 'Non è necessario avviare un motore', 'ベースURLが未入力です': "L'URL base non è stato inserito", '接続できました（{status}）': 'Connesso ({status})', '接続できません: {error}': 'Impossibile connettersi: {error}', '{engine} が応答しています（ポート{port}）': '{engine} risponde (porta {port})', '{engine} が起動していません（ポート{port}無応答）': '{engine} non è in esecuzione (nessuna risposta sulla porta {port})', '不明なエンジンです': 'Motore sconosciuto', '快晴': 'Sereno', '晴れ': 'Soleggiato', '晴れ時々曇り': 'Soleggiato con nuvole sparse', '曇り': 'Nuvoloso', '霧': 'Nebbia', '小雨': 'Pioggia leggera', '雨': 'Pioggia', '大雨': 'Pioggia intensa', '雪': 'Neve', '大雪': 'Neve intensa', 'にわか雨': 'Rovesci', '激しい雨': 'Pioggia violenta', '雷雨': 'Temporale', 'このソフトウェアについて': 'Informazioni su questo software', 'バージョン {version}': 'Versione {version}', 'Museのチャットを読み上げ、アバターの住処（ガジェット）に状態と感情を伝えるソフトウェアです。': 'Software che legge ad alta voce le chat di Muse e invia stato ed emozione alla casa dell’avatar (gadget).', 'ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License\nKen Burns／切替エフェクトは Cinematic Slideshow を参考に移植しています。': 'Estensione del browser: YoMuse {version}\nGadget: YoMuse Home {version}\n\nCon un motore vocale locale, il testo letto viene inviato solo al motore su questo PC. Anche l’analisi delle emozioni avviene nell’estensione; il testo della chat non viene inviato al gadget.\n\nLicenza: MIT License\nGli effetti Ken Burns e di transizione sono stati adattati da Cinematic Slideshow.'}}

# About-dialog credit/link wording (added 2026-12-13).
TRANSLATIONS['en']['ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License'] = 'Browser extension: YoMuse {version}\nGadget: YoMuse Home {version}\n\nWith a local voice engine, read-aloud text is sent only to the engine on this PC. Emotion analysis also happens inside the browser extension; chat text is not sent to the gadget.\n\nLicense: MIT License'
TRANSLATIONS['en']['Ken Burns／切替エフェクトは {link} から移植しています。'] = 'The Ken Burns and transition effects were ported from {link}.'
TRANSLATIONS['ko']['ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License'] = '브라우저 확장: YoMuse {version}\n가젯: YoMuse Home {version}\n\n로컬 음성 엔진을 사용하는 경우 읽어줄 텍스트는 이 PC 내 엔진에만 전송됩니다. 감정 분석도 브라우저 확장 안에서 이루어지며 본문은 가젯으로 전송되지 않습니다.\n\n라이선스: MIT License'
TRANSLATIONS['ko']['Ken Burns／切替エフェクトは {link} から移植しています。'] = 'Ken Burns 및 전환 효과는 {link}에서 이식했습니다.'
TRANSLATIONS['zh-CN']['ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License'] = '浏览器扩展：YoMuse {version}\n小工具：YoMuse Home {version}\n\n使用本地语音引擎时，朗读文本只会发送到此电脑内的引擎。情感分析也在浏览器扩展内进行，正文不会发送到小工具。\n\n许可证：MIT License'
TRANSLATIONS['zh-CN']['Ken Burns／切替エフェクトは {link} から移植しています。'] = 'Ken Burns 和切换效果移植自 {link}。'
TRANSLATIONS['zh-TW']['ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License'] = '瀏覽器擴充功能：YoMuse {version}\n小工具：YoMuse Home {version}\n\n使用本機語音引擎時，朗讀文字只會傳送到此電腦內的引擎。情感分析也在瀏覽器擴充功能內進行，正文不會傳送到小工具。\n\n授權：MIT License'
TRANSLATIONS['zh-TW']['Ken Burns／切替エフェクトは {link} から移植しています。'] = 'Ken Burns 和切換效果移植自 {link}。'
TRANSLATIONS['es']['ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License'] = 'Extensión del navegador: YoMuse {version}\nGadget: YoMuse Home {version}\n\nCon un motor de voz local, el texto leído solo se envía al motor de este PC. El análisis de emociones también se realiza dentro de la extensión; el texto del chat no se envía al gadget.\n\nLicencia: MIT License'
TRANSLATIONS['es']['Ken Burns／切替エフェクトは {link} から移植しています。'] = 'Los efectos Ken Burns y de transición se adaptaron desde {link}.'
TRANSLATIONS['fr']['ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License'] = 'Extension du navigateur : YoMuse {version}\nGadget : YoMuse Home {version}\n\nAvec un moteur vocal local, le texte lu n’est envoyé qu’au moteur de ce PC. L’analyse des émotions se fait aussi dans l’extension ; le texte des discussions n’est pas envoyé au gadget.\n\nLicence : MIT License'
TRANSLATIONS['fr']['Ken Burns／切替エフェクトは {link} から移植しています。'] = 'Les effets Ken Burns et de transition ont été adaptés depuis {link}.'
TRANSLATIONS['de']['ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License'] = 'Browsererweiterung: YoMuse {version}\nGadget: YoMuse Home {version}\n\nMit einer lokalen Sprach-Engine wird der vorgelesene Text nur an die Engine auf diesem PC gesendet. Die Emotionsanalyse erfolgt ebenfalls in der Browsererweiterung; Chattext wird nicht an das Gadget gesendet.\n\nLizenz: MIT License'
TRANSLATIONS['de']['Ken Burns／切替エフェクトは {link} から移植しています。'] = 'Die Ken-Burns- und Übergangseffekte wurden aus {link} portiert.'
TRANSLATIONS['pt']['ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License'] = 'Extensão do navegador: YoMuse {version}\nGadget: YoMuse Home {version}\n\nCom um mecanismo de voz local, o texto lido é enviado apenas ao mecanismo neste PC. A análise de emoções também ocorre dentro da extensão; o texto do chat não é enviado ao gadget.\n\nLicença: MIT License'
TRANSLATIONS['pt']['Ken Burns／切替エフェクトは {link} から移植しています。'] = 'Os efeitos Ken Burns e de transição foram adaptados de {link}.'
TRANSLATIONS['it']['ブラウザ拡張: YoMuse {version}\nガジェット: YoMuse Home {version}\n\nローカル音声エンジンを使う場合、読み上げテキストはこのPC内のエンジンにだけ送られます。感情解析もブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\nライセンス: MIT License'] = 'Estensione del browser: YoMuse {version}\nGadget: YoMuse Home {version}\n\nCon un motore vocale locale, il testo letto viene inviato solo al motore su questo PC. Anche l’analisi delle emozioni avviene nell’estensione; il testo della chat non viene inviato al gadget.\n\nLicenza: MIT License'
TRANSLATIONS['it']['Ken Burns／切替エフェクトは {link} から移植しています。'] = 'Gli effetti Ken Burns e di transizione sono stati adattati da {link}.'

# Thinking-state image strings (added 2026-12-13).
TRANSLATIONS['en']['思考中画像は任意です。登録すると、思考中だけその画像を表示します。'] = 'A thinking image is optional. If registered, it is shown only while thinking.'
TRANSLATIONS['ko']['思考中画像は任意です。登録すると、思考中だけその画像を表示します。'] = '생각 중 이미지는 선택 사항입니다. 등록하면 생각 중일 때만 표시됩니다.'
TRANSLATIONS['zh-CN']['思考中画像は任意です。登録すると、思考中だけその画像を表示します。'] = '思考中图片为可选项。注册后，仅在思考时显示。'
TRANSLATIONS['zh-TW']['思考中画像は任意です。登録すると、思考中だけその画像を表示します。'] = '思考中圖片為可選項。註冊後，僅在思考時顯示。'
TRANSLATIONS['es']['思考中画像は任意です。登録すると、思考中だけその画像を表示します。'] = 'La imagen de pensamiento es opcional. Si se registra, se muestra solo mientras piensa.'
TRANSLATIONS['fr']['思考中画像は任意です。登録すると、思考中だけその画像を表示します。'] = "L'image de réflexion est facultative. Si elle est enregistrée, elle s'affiche uniquement pendant la réflexion."
TRANSLATIONS['de']['思考中画像は任意です。登録すると、思考中だけその画像を表示します。'] = 'Ein Denkbild ist optional. Wenn registriert, wird es nur während des Denkens gezeigt.'
TRANSLATIONS['pt']['思考中画像は任意です。登録すると、思考中だけその画像を表示します。'] = 'A imagem de pensamento é opcional. Se registrada, é mostrada apenas enquanto pensa.'
TRANSLATIONS['it']['思考中画像は任意です。登録すると、思考中だけその画像を表示します。'] = "L'immagine di pensiero è facoltativa. Se registrata, viene mostrata solo mentre pensa."
TRANSLATIONS['en']['未登録（現在の顔で代用）'] = 'Not registered (current face is used)'
# Round-3 #27: the show/hide checkbox label states the state in
# words （表示 / 非表示）.
TRANSLATIONS['en']['非表示'] = 'Hidden'
TRANSLATIONS['ko']['未登録（現在の顔で代用）'] = '미등록 (현재 얼굴 사용)'
TRANSLATIONS['zh-CN']['未登録（現在の顔で代用）'] = '未注册（使用当前面孔）'
TRANSLATIONS['zh-TW']['未登録（現在の顔で代用）'] = '未註冊（使用目前面孔）'
TRANSLATIONS['es']['未登録（現在の顔で代用）'] = 'Sin registrar (se usa la cara actual)'
TRANSLATIONS['fr']['未登録（現在の顔で代用）'] = 'Non enregistré (visage actuel utilisé)'
TRANSLATIONS['de']['未登録（現在の顔で代用）'] = 'Nicht registriert (aktuelles Gesicht wird verwendet)'
TRANSLATIONS['pt']['未登録（現在の顔で代用）'] = 'Não registrado (rosto atual é usado)'
TRANSLATIONS['it']['未登録（現在の顔で代用）'] = 'Non registrato (viene usato il volto attuale)'

# Engine executable path strings (added 2026-12-13).
for _lang, _vals in {
    "en": ("Engine executable", "Select it with Browse if auto-detection fails",
           "To register it for simultaneous launch, specify the engine executable."),
    "ko": ("엔진 실행 파일", "자동 감지가 안 되면 찾아보기에서 선택",
           "동시 실행에 등록하려면 엔진 실행 파일을 지정하세요."),
    "zh-CN": ("引擎可执行文件", "无法自动检测时请通过浏览选择",
              "如要注册为同时启动，请指定引擎可执行文件。"),
    "zh-TW": ("引擎執行檔", "無法自動偵測時請透過瀏覽選擇",
              "如要註冊為同時啟動，請指定引擎執行檔。"),
    "es": ("Ejecutable del motor", "Selecciónalo con Examinar si no se detecta",
           "Para registrarlo en el inicio simultáneo, especifica el ejecutable del motor."),
    "fr": ("Exécutable du moteur", "Sélectionnez-le via Parcourir si la détection échoue",
           "Pour l'enregistrer au lancement simultané, indiquez l'exécutable du moteur."),
    "de": ("Engine-Programmdatei", "Bei fehlender Erkennung über Durchsuchen wählen",
           "Zum Registrieren für den gleichzeitigen Start die Engine-Programmdatei angeben."),
    "pt": ("Executável do motor", "Selecione em Procurar se não for detectado",
           "Para registrar na inicialização simultânea, especifique o executável do motor."),
    "it": ("Eseguibile del motore", "Selezionalo con Sfoglia se non viene rilevato",
           "Per registrarlo all'avvio simultaneo, specifica l'eseguibile del motore."),
}.items():
    TRANSLATIONS[_lang]["エンジン実行ファイル"] = _vals[0]
    TRANSLATIONS[_lang]["自動検出できなければ参照から選択"] = _vals[1]
    TRANSLATIONS[_lang]["同時起動に登録する場合は、エンジン実行ファイルを指定してください。"] = _vals[2]

for _lang, _val in {
    "en": "Engine registry (shared)", "ko": "엔진 등록 (공통)",
    "zh-CN": "引擎注册（共享）", "zh-TW": "引擎註冊（共享）",
    "es": "Registro de motores (compartido)",
    "fr": "Registre des moteurs (partagé)",
    "de": "Engine-Registrierung (gemeinsam)",
    "pt": "Registro de motores (compartilhado)",
    "it": "Registro motori (condiviso)",
}.items():
    TRANSLATIONS[_lang]["エンジン登録（共通）"] = _val

for _lang, _val in {
    "en": "Close when YoMuse exits", "ko": "YoMuse 종료 시 함께 종료",
    "zh-CN": "YoMuse退出时一并关闭", "zh-TW": "YoMuse結束時一併關閉",
    "es": "Cerrar al salir de YoMuse",
    "fr": "Fermer à la sortie de YoMuse",
    "de": "Beim Beenden von YoMuse schließen",
    "pt": "Fechar ao sair do YoMuse",
    "it": "Chiudi all'uscita di YoMuse",
}.items():
    TRANSLATIONS[_lang]["YoMuse終了時に一緒に終了"] = _val

for _lang, _val in {
    "en": "Blank = auto-detect Brave / Chrome",
    "ko": "비워 두면 Brave / Chrome 자동 감지",
    "zh-CN": "留空＝自动检测 Brave / Chrome",
    "zh-TW": "留空＝自動偵測 Brave / Chrome",
    "es": "Vacío = detectar Brave / Chrome",
    "fr": "Vide = détecter Brave / Chrome",
    "de": "Leer = Brave / Chrome automatisch erkennen",
    "pt": "Vazio = detectar Brave / Chrome",
    "it": "Vuoto = rileva Brave / Chrome",
}.items():
    TRANSLATIONS[_lang]["空欄＝Brave／Chromeを自動検出"] = _val

for _lang, _val in {
    "en": "Blank = auto-detect Brave / Chrome / Edge",
    "ko": "비워 두면 Brave / Chrome / Edge 자동 감지",
    "zh-CN": "留空＝自动检测 Brave / Chrome / Edge",
    "zh-TW": "留空＝自動偵測 Brave / Chrome / Edge",
    "es": "Vacío = detectar Brave / Chrome / Edge",
    "fr": "Vide = détecter Brave / Chrome / Edge",
    "de": "Leer = Brave / Chrome / Edge automatisch erkennen",
    "pt": "Vazio = detectar Brave / Chrome / Edge",
    "it": "Vuoto = rileva Brave / Chrome / Edge",
}.items():
    TRANSLATIONS[_lang]["空欄＝Brave／Chrome／Edgeを自動検出"] = _val

for _lang, _vals in {
    "en": ("It is shown as the normal face. You can add or change it later. You can also drag and drop an image file here.",
           "Optional. You can add or change it later. If you do not choose one, the standard image is shown. You can also drag and drop an image file here.",
           "Drop a supported image file"),
    "ko": ("기본 얼굴로 표시됩니다. 나중에 추가하거나 변경할 수 있습니다. 이미지 파일을 여기에 끌어다 놓아도 선택할 수 있습니다.",
           "선택 사항입니다. 나중에 추가하거나 변경할 수 있습니다. 선택하지 않으면 표준 이미지가 표시됩니다. 이미지 파일을 여기에 끌어다 놓아도 선택할 수 있습니다.",
           "지원되는 이미지 파일을 놓으세요"),
    "zh-CN": ("将作为通常表情显示。之后也可以添加或更改。也可以将图片文件拖放到此处选择。",
              "可选。之后也可以添加或更改。如果不选择，将显示标准图片。也可以将图片文件拖放到此处选择。",
              "请拖放支持的图片文件"),
    "zh-TW": ("將作為通常表情顯示。之後也可以新增或變更。也可以將圖片檔拖放到此處選擇。",
              "選填。之後也可以新增或變更。如果不選擇，將顯示標準圖片。也可以將圖片檔拖放到此處選擇。",
              "請拖放支援的圖片檔"),
    "es": ("Se muestra como rostro normal. Puedes añadirlo o cambiarlo después. También puedes arrastrar un archivo de imagen aquí.",
           "Opcional. Puedes añadirlo o cambiarlo después. Si no eliges ninguno, se muestra la imagen estándar. También puedes arrastrar un archivo de imagen aquí.",
           "Suelta un archivo de imagen compatible"),
    "fr": ("Il s'affiche comme visage normal. Vous pourrez l'ajouter ou le modifier plus tard. Vous pouvez aussi déposer un fichier image ici.",
           "Facultatif. Vous pourrez l'ajouter ou le modifier plus tard. Sans choix, l'image standard s'affiche. Vous pouvez aussi déposer un fichier image ici.",
           "Déposez un fichier image pris en charge"),
    "de": ("Es wird als normales Gesicht angezeigt. Später hinzufügen oder ändern ist möglich. Du kannst auch eine Bilddatei hierher ziehen.",
           "Optional. Später hinzufügen oder ändern ist möglich. Ohne Auswahl wird das Standardbild angezeigt. Du kannst auch eine Bilddatei hierher ziehen.",
           "Bitte eine unterstützte Bilddatei ablegen"),
    "pt": ("É exibido como rosto normal. Você pode adicionar ou alterar depois. Também pode arrastar um arquivo de imagem para cá.",
           "Opcional. Você pode adicionar ou alterar depois. Se não escolher, a imagem padrão é exibida. Também pode arrastar um arquivo de imagem para cá.",
           "Solte um arquivo de imagem compatível"),
    "it": ("Viene mostrato come volto normale. Potrai aggiungerlo o cambiarlo in seguito. Puoi anche trascinare qui un file immagine.",
           "Facoltativo. Potrai aggiungerlo o cambiarlo in seguito. Se non scegli, viene mostrata l'immagine standard. Puoi anche trascinare qui un file immagine.",
           "Rilascia un file immagine supportato"),
}.items():
    TRANSLATIONS[_lang]["通常の顔として表示されます。後から追加・変更もできます。画像ファイルをここへドラッグ＆ドロップしても選択できます。"] = _vals[0]
    TRANSLATIONS[_lang]["任意です。後から追加・変更できます。選択しなければ標準画像が表示されます。画像ファイルをここへドラッグ＆ドロップしても選択できます。"] = _vals[1]
    TRANSLATIONS[_lang]["対応する画像ファイルをドロップしてください"] = _vals[2]
for _lang, _labels in {
    'en': ('2 columns (face right)', '2 columns (face left)',
           '2 rows (face top)', '2 rows (face bottom)'),
    'ko': ('2열 (얼굴 오른쪽)', '2열 (얼굴 왼쪽)',
           '2행 (얼굴 위쪽)', '2행 (얼굴 아래쪽)'),
    'zh-CN': ('2列（脸在右）', '2列（脸在左）', '2行（脸在上）', '2行（脸在下）'),
    'zh-TW': ('2欄（臉在右）', '2欄（臉在左）', '2列（臉在上）', '2列（臉在下）'),
    'es': ('2 columnas (cara a la derecha)', '2 columnas (cara a la izquierda)',
           '2 filas (cara arriba)', '2 filas (cara abajo)'),
    'fr': ('2 colonnes (visage à droite)', '2 colonnes (visage à gauche)',
           '2 rangées (visage en haut)', '2 rangées (visage en bas)'),
    'de': ('2 Spalten (Gesicht rechts)', '2 Spalten (Gesicht links)',
           '2 Reihen (Gesicht oben)', '2 Reihen (Gesicht unten)'),
    'pt': ('2 colunas (rosto à direita)', '2 colunas (rosto à esquerda)',
           '2 linhas (rosto em cima)', '2 linhas (rosto embaixo)'),
    'it': ('2 colonne (viso a destra)', '2 colonne (viso a sinistra)',
           '2 righe (viso in alto)', '2 righe (viso in basso)'),
}.items():
    for _key, _label in zip(
            ('2列（顔は右）', '2列（顔は左）', '2行（顔は上）', '2行（顔は下）'),
            _labels):
        TRANSLATIONS[_lang][_key] = _label
for _lang, _pair in {
    'en': ('Display title', 'Apply'), 'ko': ('표시 제목', '적용'),
    'zh-CN': ('显示标题', '应用'), 'zh-TW': ('顯示標題', '套用'),
    'es': ('Título visible', 'Aplicar'), 'fr': ('Titre affiché', 'Appliquer'),
    'de': ('Anzeigetitel', 'Anwenden'), 'pt': ('Título exibido', 'Aplicar'),
    'it': ('Titolo visualizzato', 'Applica'),
}.items():
    TRANSLATIONS[_lang]['表示タイトル'] = _pair[0]
    TRANSLATIONS[_lang]['適用'] = _pair[1]

for _lang, _label in {
    'en': 'Stop read-aloud when posting', 'ko': '게시하면 읽어주기 중지',
    'zh-CN': '发送时停止朗读', 'zh-TW': '傳送時停止朗讀',
    'es': 'Detener la lectura al enviar', 'fr': "Arrêter la lecture à l'envoi",
    'de': 'Vorlesen beim Senden stoppen', 'pt': 'Parar a leitura ao enviar',
    'it': "Interrompi la lettura all'invio",
}.items():
    TRANSLATIONS[_lang]['投稿したら読み上げを止める'] = _label

# --- 2026-12-13 additions (tooltips, short labels, chat restart) ---
_EN_EXTRA = {
    'チャット再起動': 'Restart chat',
    '一覧取得': 'Fetch list', '自動': 'Auto', '接続': 'Check',
    '起動': 'Launch', 'テスト': 'Test', '同時起動': 'Launch together',
    '一緒に終了': 'Close together', '声のテスト': 'Test voice',
    '音声を合成中…': 'Synthesizing…',
    'テスト音声を再生しました': 'Test voice played',
    '再生に失敗しました: {error}': 'Playback failed: {error}',
    'こんにちは、{name}です。声のテストです。':
        'Hello, I am {name}. This is a voice test.',
    '声のテストです。こんな感じの声で読み上げます。':
        'This is a voice test. This is how I will sound.',
    'YoMuseは既に起動しています。トレイのアイコンから開いてください。':
        'YoMuse is already running. Open it from the tray icon.',
    'ひとことの追加・編集・ロック': 'Add, edit, and lock one-liners',
    'チャット窓を開き直します。最後に開いていたチャットから再開します':
        'Reopens the chat window, resuming the last open chat',
    '設定画面を開きます': 'Open settings',
    '感情の固定を解除します': 'Clear the fixed emotion frame',
    'アバターの名前。ロゴと声のテスト、ひとことの{name}に使われます':
        'Avatar name, used in the logo, voice test, and {name} in one-liners',
    'ガジェット内のロゴ横に表示されるタイトル':
        'Title shown beside the logo in the gadget',
    'アプリの表示言語': 'App display language',
    '顔と情報の配置。窓の形に合わせて選んでください':
        'Face and information layout; pick one matching your window shape',
    'パン＆スキャンは枠いっぱいに切り取り、レターボックスは全体を表示します':
        'Pan & scan crops to fill the frame; letterbox shows the whole image',
    'Ken Burnsの動きの大きさ。変えると動きがKen Burnsに切り替わります':
        'Ken Burns movement amount; changing it switches motion to Ken Burns',
    'Ken Burnsの動き方。複数選ぶとランダムに切り替わります':
        'Ken Burns movement style; multiple selections rotate randomly',
    'ガジェットにこの項目を表示するかどうか':
        'Whether to show this item in the gadget',
    'この項目の表示サイズ': 'Display size of this item',
    'チャットに投稿した時点で、読み上げとキューを止めて思考中に切り替えます':
        'Posting stops read-aloud and its queue, switching to thinking',
    '起動時に開くチャットのURL。サイドチャットのURLを貼ると直接開けます':
        'Chat URL opened at startup; paste a side-chat URL to open it directly',
    '空欄ならBrave／Chrome／Edgeを自動検出します':
        'Blank auto-detects Brave, Chrome, or Edge',
    'ガジェット窓の位置と大きさ（ピクセル）':
        'Gadget window position and size (pixels)',
    'チャット窓の大きさ（ピクセル）': 'Chat window size (pixels)',
}
for _k, _v in _EN_EXTRA.items():
    TRANSLATIONS.setdefault('en', {})[_k] = _v
_SHORT = {
    'チャット再起動': {'ko': '채팅 재시작', 'zh-CN': '重启聊天',
                      'zh-TW': '重新啟動聊天', 'es': 'Reiniciar chat',
                      'fr': 'Redémarrer le chat', 'de': 'Chat neu starten',
                      'pt': 'Reiniciar chat', 'it': 'Riavvia chat'},
    '自動': {'ko': '자동', 'zh-CN': '自动', 'zh-TW': '自動', 'es': 'Auto',
             'fr': 'Auto', 'de': 'Auto', 'pt': 'Auto', 'it': 'Auto'},
    '接続': {'ko': '확인', 'zh-CN': '检查', 'zh-TW': '檢查', 'es': 'Probar',
             'fr': 'Tester', 'de': 'Prüfen', 'pt': 'Testar', 'it': 'Verifica'},
    '起動': {'ko': '실행', 'zh-CN': '启动', 'zh-TW': '啟動', 'es': 'Iniciar',
             'fr': 'Lancer', 'de': 'Starten', 'pt': 'Iniciar', 'it': 'Avvia'},
    'テスト': {'ko': '테스트', 'zh-CN': '测试', 'zh-TW': '測試', 'es': 'Probar',
              'fr': 'Tester', 'de': 'Test', 'pt': 'Testar', 'it': 'Prova'},
    '一覧取得': {'ko': '목록 가져오기', 'zh-CN': '获取列表', 'zh-TW': '取得清單',
                'es': 'Obtener lista', 'fr': 'Obtenir la liste',
                'de': 'Liste laden', 'pt': 'Obter lista', 'it': 'Ottieni elenco'},
    '同時起動': {'ko': '함께 실행', 'zh-CN': '同时启动', 'zh-TW': '同時啟動',
                'es': 'Iniciar juntos', 'fr': 'Lancer ensemble',
                'de': 'Gemeinsam starten', 'pt': 'Iniciar juntos',
                'it': 'Avvia insieme'},
    '一緒に終了': {'ko': '함께 종료', 'zh-CN': '同时关闭', 'zh-TW': '同時關閉',
                  'es': 'Cerrar juntos', 'fr': 'Fermer ensemble',
                  'de': 'Gemeinsam schließen', 'pt': 'Fechar juntos',
                  'it': 'Chiudi insieme'},
}
for _k, _langs in _SHORT.items():
    for _lang, _v in _langs.items():
        TRANSLATIONS.setdefault(_lang, {})[_k] = _v

_EN_EXTRA2 = {
    'この画像を削除しますか？\n{name}': 'Delete this image?\n{name}',
    '現在のチャットがまだ検出できていません。':
        'The current chat has not been detected yet.',
    '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。':
        'Drag and drop images here, or choose them with Add.',
    '顔画像が切り替わるエフェクトの時間':
        'Duration of the face-image transition effect',
    '顔画像が切り替わる時のエフェクト。複数選ぶとランダム':
        'Transition effect when the face image changes; multiple selections are random',
    'ブラウザで chrome://extensions（Braveは brave://extensions、Edgeは edge://extensions）':
        'In the browser, open chrome://extensions (brave://extensions for Brave, edge://extensions for Edge)',
    '追加 {added} / 重複スキップ {skipped} / ロック保護 {locked} / '
    '削除 {removed} / 不正 {invalid}\nバックアップ: {backup}':
        'Added {added} / duplicates skipped {skipped} / lock-protected {locked} / '
        'removed {removed} / invalid {invalid}\nBackup: {backup}',
    '起動時に一緒に開くアプリ（音声エンジン等）。'
    '終了時に閉じるのは、このアプリが起動したものだけです。':
        'Apps opened together at startup (voice engines, etc.). '
        'Only ones this app launched are closed on exit.',
    '感情ごとの画像。image\\感情名\\ フォルダに置くか、'
    '各行の「編集」から追加できます（未登録なら通常で代用）。':
        'Images per emotion. Put them in image\\<emotion>\\ folders, or add '
        'them from Edit on each row (neutral is used if none).',
    '同時起動に登録する場合は、エンジン実行ファイルを指定してください。':
        'To register for simultaneous launch, specify the engine executable.',
}
for _k, _v in _EN_EXTRA2.items():
    TRANSLATIONS.setdefault('en', {})[_k] = _v
TRANSLATIONS.setdefault('en', {})[
    'トリガー自動連携を有効にするには、Museでサイドチャットを新規作成し、'
    '下の定義文を投稿してください。\n'
    'ただし自動連携は100%を保証しません（タブが開いていない等）。'
    '届かない時は、JSONダウンロード用プロンプトや直接編集がフォールバックになります。\n'
    '転送されるのはトリガー付きメッセージだけで、送信先はこのPC内のみです。'] = (
    'To enable trigger auto-sync, create a new side chat in Muse and post '
    'the definition below.\nAuto-sync is not guaranteed (the tab may be '
    'closed, etc.). If nothing arrives, use the JSON-download prompt or '
    'direct editing as a fallback.\nOnly trigger messages are forwarded, '
    'and only within this PC.')

# --- full-language fill for the 2026-12-13 additions ---
_FULL_FILL = {
    'ko': {
        'Ken Burnsの動きの大きさ。変えると動きがKen Burnsに切り替わります': 'Ken Burns 움직임의 크기. 변경하면 움직임이 Ken Burns로 전환됩니다',
        'Ken Burnsの動き方。複数選ぶとランダムに切り替わります': 'Ken Burns 움직임 방식. 여러 개 선택하면 무작위로 전환됩니다',
        'YoMuseは既に起動しています。トレイのアイコンから開いてください。': 'YoMuse가 이미 실행 중입니다. 트레이 아이콘에서 열어 주세요.',
        'この項目の表示サイズ': '이 항목의 표시 크기',
        'こんにちは、{name}です。声のテストです。': '안녕하세요, {name}입니다. 음성 테스트입니다.',
        'ひとことの追加・編集・ロック': '한마디 추가·편집·잠금',
        'アバターの名前。ロゴと声のテスト、ひとことの{name}に使われます': '아바타 이름. 로고와 음성 테스트, 한마디의 {name}에 사용됩니다',
        'アプリの表示言語': '앱 표시 언어',
        'ガジェットにこの項目を表示するかどうか': '가젯에 이 항목을 표시할지 여부',
        'ガジェット内のロゴ横に表示されるタイトル': '가젯 내 로고 옆에 표시되는 제목',
        'ガジェット窓の位置と大きさ（ピクセル）': '가젯 창의 위치와 크기(픽셀)',
        'チャットに投稿した時点で、読み上げとキューを止めて思考中に切り替えます': '채팅에 게시하면 읽어주기와 대기열을 멈추고 생각 중으로 전환합니다',
        'チャット窓の大きさ（ピクセル）': '채팅 창 크기(픽셀)',
        'チャット窓を開き直します。最後に開いていたチャットから再開します': '채팅 창을 다시 엽니다. 마지막으로 열었던 채팅부터 재개합니다',
        'テスト音声を再生しました': '테스트 음성을 재생했습니다',
        'パン＆スキャンは枠いっぱいに切り取り、レターボックスは全体を表示します': '팬＆스캔은 프레임을 가득 채우도록 자르고, 레터박스는 전체를 표시합니다',
        'ブラウザで chrome://extensions（Braveは brave://extensions、Edgeは edge://extensions）': '브라우저에서 chrome://extensions(Brave는 brave://extensions, Edge는 edge://extensions)',
        '再生に失敗しました: {error}': '재생에 실패했습니다: {error}',
        '声のテスト': '음성 테스트',
        '感情の固定を解除します': '감정 고정을 해제합니다',
        '現在のチャットがまだ検出できていません。': '현재 채팅이 아직 감지되지 않았습니다.',
        '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。': '이미지를 여기에 끌어다 놓거나 "추가"에서 선택하세요.',
        '空欄ならBrave／Chrome／Edgeを自動検出します': '비워 두면 Brave/Chrome/Edge를 자동 감지합니다',
        '設定画面を開きます': '설정 화면을 엽니다',
        '起動時に開くチャットのURL。サイドチャットのURLを貼ると直接開けます': '시작 시 여는 채팅 URL. 사이드 채팅 URL을 붙여 넣으면 바로 열립니다',
        '音声を合成中…': '음성 합성 중…',
        '顔と情報の配置。窓の形に合わせて選んでください': '얼굴과 정보의 배치. 창 모양에 맞게 선택하세요',
        '顔画像が切り替わるエフェクトの時間': '얼굴 이미지가 전환되는 효과 시간',
        '顔画像が切り替わる時のエフェクト。複数選ぶとランダム': '얼굴 이미지가 전환될 때의 효과. 여러 개 선택하면 무작위',
    },
    'zh-CN': {
        'Ken Burnsの動きの大きさ。変えると動きがKen Burnsに切り替わります': 'Ken Burns 运动幅度。更改后运动会切换为 Ken Burns',
        'Ken Burnsの動き方。複数選ぶとランダムに切り替わります': 'Ken Burns 运动方式。多选时随机切换',
        'YoMuseは既に起動しています。トレイのアイコンから開いてください。': 'YoMuse 已在运行。请从托盘图标打开。',
        'この項目の表示サイズ': '此项目的显示大小',
        'こんにちは、{name}です。声のテストです。': '你好，我是{name}。这是语音测试。',
        'ひとことの追加・編集・ロック': '添加、编辑和锁定一句话',
        'アバターの名前。ロゴと声のテスト、ひとことの{name}に使われます': '虚拟形象名称，用于标志、语音测试和一句话中的 {name}',
        'アプリの表示言語': '应用显示语言',
        'ガジェットにこの項目を表示するかどうか': '是否在小工具中显示此项目',
        'ガジェット内のロゴ横に表示されるタイトル': '小工具内标志旁显示的标题',
        'ガジェット窓の位置と大きさ（ピクセル）': '小工具窗口的位置和大小（像素）',
        'チャットに投稿した時点で、読み上げとキューを止めて思考中に切り替えます': '发送聊天时停止朗读及其队列，切换为思考中',
        'チャット窓の大きさ（ピクセル）': '聊天窗口大小（像素）',
        'チャット窓を開き直します。最後に開いていたチャットから再開します': '重新打开聊天窗口，从上次打开的聊天继续',
        'テスト音声を再生しました': '已播放测试语音',
        'パン＆スキャンは枠いっぱいに切り取り、レターボックスは全体を表示します': '平移扫描会裁剪填满画面，信箱模式显示完整图像',
        'ブラウザで chrome://extensions（Braveは brave://extensions、Edgeは edge://extensions）': '在浏览器中打开 chrome://extensions（Brave 为 brave://extensions，Edge 为 edge://extensions）',
        '再生に失敗しました: {error}': '播放失败：{error}',
        '声のテスト': '语音测试',
        '感情の固定を解除します': '解除情感固定',
        '現在のチャットがまだ検出できていません。': '尚未检测到当前聊天。',
        '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。': '将图像拖放到此处，或通过“添加”选择。',
        '空欄ならBrave／Chrome／Edgeを自動検出します': '留空则自动检测 Brave/Chrome/Edge',
        '設定画面を開きます': '打开设置',
        '起動時に開くチャットのURL。サイドチャットのURLを貼ると直接開けます': '启动时打开的聊天 URL。粘贴侧边聊天 URL 可直接打开',
        '音声を合成中…': '正在合成语音…',
        '顔と情報の配置。窓の形に合わせて選んでください': '面部与信息的布局。请选择与窗口形状匹配的布局',
        '顔画像が切り替わるエフェクトの時間': '面部图像切换效果的时长',
        '顔画像が切り替わる時のエフェクト。複数選ぶとランダム': '面部图像切换时的效果。多选时随机',
    },
    'zh-TW': {
        'Ken Burnsの動きの大きさ。変えると動きがKen Burnsに切り替わります': 'Ken Burns 運動幅度。變更後運動會切換為 Ken Burns',
        'Ken Burnsの動き方。複数選ぶとランダムに切り替わります': 'Ken Burns 運動方式。多選時隨機切換',
        'YoMuseは既に起動しています。トレイのアイコンから開いてください。': 'YoMuse 已在執行。請從系統匣圖示開啟。',
        'この項目の表示サイズ': '此項目的顯示大小',
        'こんにちは、{name}です。声のテストです。': '你好，我是{name}。這是語音測試。',
        'ひとことの追加・編集・ロック': '新增、編輯和鎖定一句話',
        'アバターの名前。ロゴと声のテスト、ひとことの{name}に使われます': '虛擬形象名稱，用於標誌、語音測試和一句話中的 {name}',
        'アプリの表示言語': '應用程式顯示語言',
        'ガジェットにこの項目を表示するかどうか': '是否在小工具中顯示此項目',
        'ガジェット内のロゴ横に表示されるタイトル': '小工具內標誌旁顯示的標題',
        'ガジェット窓の位置と大きさ（ピクセル）': '小工具視窗的位置和大小（像素）',
        'チャットに投稿した時点で、読み上げとキューを止めて思考中に切り替えます': '傳送聊天時停止朗讀及其佇列，切換為思考中',
        'チャット窓の大きさ（ピクセル）': '聊天視窗大小（像素）',
        'チャット窓を開き直します。最後に開いていたチャットから再開します': '重新開啟聊天視窗，從上次開啟的聊天繼續',
        'テスト音声を再生しました': '已播放測試語音',
        'パン＆スキャンは枠いっぱいに切り取り、レターボックスは全体を表示します': '平移掃描會裁切填滿畫面，信箱模式顯示完整影像',
        'ブラウザで chrome://extensions（Braveは brave://extensions、Edgeは edge://extensions）': '在瀏覽器中開啟 chrome://extensions（Brave 為 brave://extensions，Edge 為 edge://extensions）',
        '再生に失敗しました: {error}': '播放失敗：{error}',
        '声のテスト': '語音測試',
        '感情の固定を解除します': '解除情感固定',
        '現在のチャットがまだ検出できていません。': '尚未偵測到目前聊天。',
        '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。': '將影像拖放到此處，或透過「新增」選擇。',
        '空欄ならBrave／Chrome／Edgeを自動検出します': '留空則自動偵測 Brave/Chrome/Edge',
        '設定画面を開きます': '開啟設定',
        '起動時に開くチャットのURL。サイドチャットのURLを貼ると直接開けます': '啟動時開啟的聊天 URL。貼上側邊聊天 URL 可直接開啟',
        '音声を合成中…': '正在合成語音…',
        '顔と情報の配置。窓の形に合わせて選んでください': '臉部與資訊的配置。請選擇與視窗形狀相符的配置',
        '顔画像が切り替わるエフェクトの時間': '臉部影像切換效果的時長',
        '顔画像が切り替わる時のエフェクト。複数選ぶとランダム': '臉部影像切換時的效果。多選時隨機',
    },
    'es': {
        'Ken Burnsの動きの大きさ。変えると動きがKen Burnsに切り替わります': 'Cantidad de movimiento Ken Burns; al cambiarla, el movimiento pasa a Ken Burns',
        'Ken Burnsの動き方。複数選ぶとランダムに切り替わります': 'Estilo de movimiento Ken Burns; varias selecciones rotan al azar',
        'YoMuseは既に起動しています。トレイのアイコンから開いてください。': 'YoMuse ya está en ejecución. Ábrelo desde el icono de la bandeja.',
        'この項目の表示サイズ': 'Tamaño de visualización de este elemento',
        'こんにちは、{name}です。声のテストです。': 'Hola, soy {name}. Esta es una prueba de voz.',
        'ひとことの追加・編集・ロック': 'Añadir, editar y bloquear frases',
        'アバターの名前。ロゴと声のテスト、ひとことの{name}に使われます': 'Nombre del avatar, usado en el logo, la prueba de voz y {name} en las frases',
        'アプリの表示言語': 'Idioma de la aplicación',
        'ガジェットにこの項目を表示するかどうか': 'Si se muestra este elemento en el gadget',
        'ガジェット内のロゴ横に表示されるタイトル': 'Título mostrado junto al logo en el gadget',
        'ガジェット窓の位置と大きさ（ピクセル）': 'Posición y tamaño de la ventana del gadget (píxeles)',
        'チャットに投稿した時点で、読み上げとキューを止めて思考中に切り替えます': 'Al publicar se detiene la lectura y su cola, pasando a pensando',
        'チャット窓の大きさ（ピクセル）': 'Tamaño de la ventana de chat (píxeles)',
        'チャット窓を開き直します。最後に開いていたチャットから再開します': 'Reabre la ventana de chat, retomando el último chat abierto',
        'テスト音声を再生しました': 'Voz de prueba reproducida',
        'パン＆スキャンは枠いっぱいに切り取り、レターボックスは全体を表示します': 'Pan & scan recorta para llenar el marco; letterbox muestra la imagen completa',
        'ブラウザで chrome://extensions（Braveは brave://extensions、Edgeは edge://extensions）': 'En el navegador, abre chrome://extensions (brave://extensions en Brave, edge://extensions en Edge)',
        '再生に失敗しました: {error}': 'Error de reproducción: {error}',
        '声のテスト': 'Probar voz',
        '感情の固定を解除します': 'Quitar el marco de emoción fija',
        '現在のチャットがまだ検出できていません。': 'Aún no se ha detectado el chat actual.',
        '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。': 'Arrastra imágenes aquí o elígelas con Añadir.',
        '空欄ならBrave／Chrome／Edgeを自動検出します': 'En blanco detecta Brave, Chrome o Edge automáticamente',
        '設定画面を開きます': 'Abrir ajustes',
        '起動時に開くチャットのURL。サイドチャットのURLを貼ると直接開けます': 'URL del chat al iniciar; pega la URL de un chat lateral para abrirlo directamente',
        '音声を合成中…': 'Sintetizando…',
        '顔と情報の配置。窓の形に合わせて選んでください': 'Disposición de rostro e información; elige según la forma de tu ventana',
        '顔画像が切り替わるエフェクトの時間': 'Duración del efecto de transición de la imagen facial',
        '顔画像が切り替わる時のエフェクト。複数選ぶとランダム': 'Efecto al cambiar la imagen facial; varias selecciones son aleatorias',
    },
    'fr': {
        'Ken Burnsの動きの大きさ。変えると動きがKen Burnsに切り替わります': 'Amplitude du mouvement Ken Burns ; la modifier bascule le mouvement sur Ken Burns',
        'Ken Burnsの動き方。複数選ぶとランダムに切り替わります': 'Style de mouvement Ken Burns ; plusieurs choix tournent au hasard',
        'YoMuseは既に起動しています。トレイのアイコンから開いてください。': "YoMuse est déjà en cours d'exécution. Ouvrez-le depuis l'icône de la barre d'état.",
        'この項目の表示サイズ': "Taille d'affichage de cet élément",
        'こんにちは、{name}です。声のテストです。': 'Bonjour, je suis {name}. Ceci est un test vocal.',
        'ひとことの追加・編集・ロック': 'Ajouter, modifier et verrouiller des phrases',
        'アバターの名前。ロゴと声のテスト、ひとことの{name}に使われます': "Nom de l'avatar, utilisé dans le logo, le test vocal et {name} dans les phrases",
        'アプリの表示言語': "Langue d'affichage de l'application",
        'ガジェットにこの項目を表示するかどうか': 'Afficher ou non cet élément dans le gadget',
        'ガジェット内のロゴ横に表示されるタイトル': 'Titre affiché à côté du logo dans le gadget',
        'ガジェット窓の位置と大きさ（ピクセル）': 'Position et taille de la fenêtre du gadget (pixels)',
        'チャットに投稿した時点で、読み上げとキューを止めて思考中に切り替えます': 'Publier arrête la lecture et sa file, puis passe en réflexion',
        'チャット窓の大きさ（ピクセル）': 'Taille de la fenêtre de chat (pixels)',
        'チャット窓を開き直します。最後に開いていたチャットから再開します': 'Rouvre la fenêtre de chat en reprenant le dernier chat ouvert',
        'テスト音声を再生しました': 'Voix de test lue',
        'パン＆スキャンは枠いっぱいに切り取り、レターボックスは全体を表示します': "Le pan & scan recadre pour remplir le cadre ; le letterbox montre toute l'image",
        'ブラウザで chrome://extensions（Braveは brave://extensions、Edgeは edge://extensions）': 'Dans le navigateur, ouvrez chrome://extensions (brave://extensions pour Brave, edge://extensions pour Edge)',
        '再生に失敗しました: {error}': 'Échec de lecture : {error}',
        '声のテスト': 'Tester la voix',
        '感情の固定を解除します': "Effacer le cadre d'émotion fixe",
        '現在のチャットがまだ検出できていません。': "Le chat actuel n'a pas encore été détecté.",
        '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。': 'Glissez-déposez des images ici, ou choisissez-les avec Ajouter.',
        '空欄ならBrave／Chrome／Edgeを自動検出します': 'Vide détecte automatiquement Brave, Chrome ou Edge',
        '設定画面を開きます': 'Ouvrir les réglages',
        '起動時に開くチャットのURL。サイドチャットのURLを貼ると直接開けます': "URL du chat à l'ouverture ; collez l'URL d'un chat latéral pour l'ouvrir directement",
        '音声を合成中…': 'Synthèse en cours…',
        '顔と情報の配置。窓の形に合わせて選んでください': 'Disposition du visage et des informations ; choisissez selon la forme de la fenêtre',
        '顔画像が切り替わるエフェクトの時間': "Durée de l'effet de transition de l'image du visage",
        '顔画像が切り替わる時のエフェクト。複数選ぶとランダム': "Effet au changement d'image du visage ; plusieurs choix sont aléatoires",
    },
    'de': {
        'Ken Burnsの動きの大きさ。変えると動きがKen Burnsに切り替わります': 'Stärke der Ken-Burns-Bewegung; Änderung schaltet die Bewegung auf Ken Burns',
        'Ken Burnsの動き方。複数選ぶとランダムに切り替わります': 'Art der Ken-Burns-Bewegung; Mehrfachauswahl wechselt zufällig',
        'YoMuseは既に起動しています。トレイのアイコンから開いてください。': 'YoMuse läuft bereits. Öffnen Sie es über das Tray-Symbol.',
        'この項目の表示サイズ': 'Anzeigegröße dieses Elements',
        'こんにちは、{name}です。声のテストです。': 'Hallo, ich bin {name}. Dies ist ein Sprachtest.',
        'ひとことの追加・編集・ロック': 'Sprüche hinzufügen, bearbeiten und sperren',
        'アバターの名前。ロゴと声のテスト、ひとことの{name}に使われます': 'Avatarname, verwendet in Logo, Sprachtest und {name} in Sprüchen',
        'アプリの表示言語': 'Anzeigesprache der App',
        'ガジェットにこの項目を表示するかどうか': 'Ob dieses Element im Gadget angezeigt wird',
        'ガジェット内のロゴ横に表示されるタイトル': 'Titel neben dem Logo im Gadget',
        'ガジェット窓の位置と大きさ（ピクセル）': 'Position und Größe des Gadget-Fensters (Pixel)',
        'チャットに投稿した時点で、読み上げとキューを止めて思考中に切り替えます': 'Posten stoppt Vorlesen und Warteschlange und wechselt zu Nachdenken',
        'チャット窓の大きさ（ピクセル）': 'Größe des Chat-Fensters (Pixel)',
        'チャット窓を開き直します。最後に開いていたチャットから再開します': 'Öffnet das Chat-Fenster erneut und setzt den letzten Chat fort',
        'テスト音声を再生しました': 'Teststimme abgespielt',
        'パン＆スキャンは枠いっぱいに切り取り、レターボックスは全体を表示します': 'Pan & Scan beschneidet auf Rahmenfüllung; Letterbox zeigt das ganze Bild',
        'ブラウザで chrome://extensions（Braveは brave://extensions、Edgeは edge://extensions）': 'Im Browser chrome://extensions öffnen (brave://extensions bei Brave, edge://extensions bei Edge)',
        '再生に失敗しました: {error}': 'Wiedergabe fehlgeschlagen: {error}',
        '声のテスト': 'Stimme testen',
        '感情の固定を解除します': 'Festgelegten Emotionsrahmen aufheben',
        '現在のチャットがまだ検出できていません。': 'Der aktuelle Chat wurde noch nicht erkannt.',
        '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。': 'Bilder hierher ziehen oder über Hinzufügen auswählen.',
        '空欄ならBrave／Chrome／Edgeを自動検出します': 'Leer erkennt Brave, Chrome oder Edge automatisch',
        '設定画面を開きます': 'Einstellungen öffnen',
        '起動時に開くチャットのURL。サイドチャットのURLを貼ると直接開けます': 'Chat-URL beim Start; URL eines Side-Chats einfügen, um ihn direkt zu öffnen',
        '音声を合成中…': 'Synthese läuft…',
        '顔と情報の配置。窓の形に合わせて選んでください': 'Anordnung von Gesicht und Informationen; passend zur Fensterform wählen',
        '顔画像が切り替わるエフェクトの時間': 'Dauer des Übergangs\xadeffekts des Gesichtsbilds',
        '顔画像が切り替わる時のエフェクト。複数選ぶとランダム': 'Effekt beim Wechsel des Gesichtsbilds; Mehrfachauswahl ist zufällig',
    },
    'pt': {
        'Ken Burnsの動きの大きさ。変えると動きがKen Burnsに切り替わります': 'Quantidade de movimento Ken Burns; alterá-la muda o movimento para Ken Burns',
        'Ken Burnsの動き方。複数選ぶとランダムに切り替わります': 'Estilo de movimento Ken Burns; várias seleções alternam aleatoriamente',
        'YoMuseは既に起動しています。トレイのアイコンから開いてください。': 'O YoMuse já está em execução. Abra-o pelo ícone da bandeja.',
        'この項目の表示サイズ': 'Tamanho de exibição deste item',
        'こんにちは、{name}です。声のテストです。': 'Olá, sou {name}. Este é um teste de voz.',
        'ひとことの追加・編集・ロック': 'Adicionar, editar e bloquear frases',
        'アバターの名前。ロゴと声のテスト、ひとことの{name}に使われます': 'Nome do avatar, usado no logo, no teste de voz e em {name} nas frases',
        'アプリの表示言語': 'Idioma de exibição do aplicativo',
        'ガジェットにこの項目を表示するかどうか': 'Se este item é mostrado no gadget',
        'ガジェット内のロゴ横に表示されるタイトル': 'Título exibido ao lado do logo no gadget',
        'ガジェット窓の位置と大きさ（ピクセル）': 'Posição e tamanho da janela do gadget (pixels)',
        'チャットに投稿した時点で、読み上げとキューを止めて思考中に切り替えます': 'Publicar para a leitura e sua fila, mudando para pensando',
        'チャット窓の大きさ（ピクセル）': 'Tamanho da janela de chat (pixels)',
        'チャット窓を開き直します。最後に開いていたチャットから再開します': 'Reabre a janela de chat, retomando o último chat aberto',
        'テスト音声を再生しました': 'Voz de teste reproduzida',
        'パン＆スキャンは枠いっぱいに切り取り、レターボックスは全体を表示します': 'Pan & scan corta para preencher o quadro; letterbox mostra a imagem inteira',
        'ブラウザで chrome://extensions（Braveは brave://extensions、Edgeは edge://extensions）': 'No navegador, abra chrome://extensions (brave://extensions no Brave, edge://extensions no Edge)',
        '再生に失敗しました: {error}': 'Falha na reprodução: {error}',
        '声のテスト': 'Testar voz',
        '感情の固定を解除します': 'Limpar o quadro de emoção fixa',
        '現在のチャットがまだ検出できていません。': 'O chat atual ainda não foi detectado.',
        '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。': 'Arraste imagens para cá ou escolha com Adicionar.',
        '空欄ならBrave／Chrome／Edgeを自動検出します': 'Em branco detecta Brave, Chrome ou Edge automaticamente',
        '設定画面を開きます': 'Abrir configurações',
        '起動時に開くチャットのURL。サイドチャットのURLを貼ると直接開けます': 'URL do chat ao iniciar; cole a URL de um chat lateral para abri-lo diretamente',
        '音声を合成中…': 'Sintetizando…',
        '顔と情報の配置。窓の形に合わせて選んでください': 'Disposição do rosto e das informações; escolha conforme o formato da janela',
        '顔画像が切り替わるエフェクトの時間': 'Duração do efeito de transição da imagem do rosto',
        '顔画像が切り替わる時のエフェクト。複数選ぶとランダム': 'Efeito ao trocar a imagem do rosto; várias seleções são aleatórias',
    },
    'it': {
        'Ken Burnsの動きの大きさ。変えると動きがKen Burnsに切り替わります': 'Entità del movimento Ken Burns; modificarla passa il movimento a Ken Burns',
        'Ken Burnsの動き方。複数選ぶとランダムに切り替わります': 'Stile di movimento Ken Burns; più selezioni ruotano a caso',
        'YoMuseは既に起動しています。トレイのアイコンから開いてください。': "YoMuse è già in esecuzione. Aprilo dall'icona nella barra di sistema.",
        'この項目の表示サイズ': 'Dimensione di visualizzazione di questo elemento',
        'こんにちは、{name}です。声のテストです。': 'Ciao, sono {name}. Questo è un test vocale.',
        'ひとことの追加・編集・ロック': 'Aggiungi, modifica e blocca le frasi',
        'アバターの名前。ロゴと声のテスト、ひとことの{name}に使われます': "Nome dell'avatar, usato nel logo, nel test vocale e in {name} nelle frasi",
        'アプリの表示言語': "Lingua di visualizzazione dell'app",
        'ガジェットにこの項目を表示するかどうか': 'Se mostrare questo elemento nel gadget',
        'ガジェット内のロゴ横に表示されるタイトル': 'Titolo mostrato accanto al logo nel gadget',
        'ガジェット窓の位置と大きさ（ピクセル）': 'Posizione e dimensione della finestra del gadget (pixel)',
        'チャットに投稿した時点で、読み上げとキューを止めて思考中に切り替えます': 'Pubblicare ferma la lettura e la sua coda, passando a riflessione',
        'チャット窓の大きさ（ピクセル）': 'Dimensione della finestra di chat (pixel)',
        'チャット窓を開き直します。最後に開いていたチャットから再開します': "Riapre la finestra di chat, riprendendo l'ultima chat aperta",
        'テスト音声を再生しました': 'Voce di prova riprodotta',
        'パン＆スキャンは枠いっぱいに切り取り、レターボックスは全体を表示します': "Pan & scan ritaglia per riempire il riquadro; letterbox mostra l'intera immagine",
        'ブラウザで chrome://extensions（Braveは brave://extensions、Edgeは edge://extensions）': 'Nel browser, apri chrome://extensions (brave://extensions per Brave, edge://extensions per Edge)',
        '再生に失敗しました: {error}': 'Riproduzione non riuscita: {error}',
        '声のテスト': 'Prova voce',
        '感情の固定を解除します': 'Cancella il quadro di emozione fissa',
        '現在のチャットがまだ検出できていません。': 'La chat attuale non è ancora stata rilevata.',
        '画像をここへドラッグ＆ドロップ、または「追加」から選択してください。': 'Trascina qui le immagini o sceglile con Aggiungi.',
        '空欄ならBrave／Chrome／Edgeを自動検出します': 'Vuoto rileva automaticamente Brave, Chrome o Edge',
        '設定画面を開きます': 'Apri impostazioni',
        '起動時に開くチャットのURL。サイドチャットのURLを貼ると直接開けます': "URL della chat all'avvio; incolla l'URL di una chat laterale per aprirla direttamente",
        '音声を合成中…': 'Sintesi in corso…',
        '顔と情報の配置。窓の形に合わせて選んでください': 'Disposizione di volto e informazioni; scegli in base alla forma della finestra',
        '顔画像が切り替わるエフェクトの時間': "Durata dell'effetto di transizione dell'immagine del volto",
        '顔画像が切り替わる時のエフェクト。複数選ぶとランダム': "Effetto al cambio dell'immagine del volto; più selezioni sono casuali",
    },
}
for _lang, _d in _FULL_FILL.items():
    TRANSLATIONS.setdefault(_lang, {}).update(_d)

for _lang, _label in {
    'en': 'Created by sitarj & lucy', 'ko': '제작: sitarj와 lucy',
    'zh-CN': '作者：sitarj 与 lucy', 'zh-TW': '作者：sitarj 與 lucy',
    'es': 'Creado por sitarj y lucy', 'fr': 'Créé par sitarj et lucy',
    'de': 'Erstellt von sitarj & lucy', 'pt': 'Criado por sitarj e lucy',
    'it': 'Creato da sitarj e lucy',
}.items():
    TRANSLATIONS.setdefault(_lang, {})['制作者: sitarj と lucy'] = _label

for _lang, _label in {
    'en': 'With gratitude and respect to Muse and its development team.',
    'ko': 'Muse와 그 개발팀에 감사와 존경을 담아.',
    'zh-CN': '谨向 Muse 及其开发团队致以感谢与敬意。',
    'zh-TW': '謹向 Muse 及其開發團隊致以感謝與敬意。',
    'es': 'Con gratitud y respeto a Muse y su equipo de desarrollo.',
    'fr': "Avec gratitude et respect envers Muse et son équipe de développement.",
    'de': 'Mit Dank und Respekt an Muse und sein Entwicklungsteam.',
    'pt': 'Com gratidão e respeito ao Muse e sua equipe de desenvolvimento.',
    'it': 'Con gratitudine e rispetto per Muse e il suo team di sviluppo.',
}.items():
    TRANSLATIONS.setdefault(_lang, {})[
        'Muse と、その開発チームへの感謝と敬意を込めて。'] = _label

# Default one-liner tips (translated at display time).
TRANSLATIONS.setdefault('en', {}).update({
    '感情設定で【考え中】に画像を登録すると、投稿後の画像が変わるよ':
        'Register a "thinking" image in emotion settings and the face changes after you post.',
    '感情ボタンを右クリックすると、チャットごとの基本の顔を決められるよ':
        'Right-click an emotion button to set the base face for each chat.',
    'ひとことは設定から編集できるよ。残したい言葉はロックしてね':
        'One-liners can be edited in settings. Lock the ones you want to keep.',
    'Extra感情は設定で有効化できるよ。使う感情だけチェックしてね':
        'Extra emotions can be enabled in settings. Check only the ones you use.',
    'アバター画像は image フォルダに感情ごとに置いてもいいよ':
        'Avatar images can also be placed in the image folder, per emotion.',
})

# One-liner category conditions (1.03).
TRANSLATIONS.setdefault('en', {}).update({
    '条件': 'Conditions',
    '選んだ条件のどれかに合う時だけ表示します。':
        'Shown only when one of the selected conditions matches.',
    'このひとことを削除': 'Delete this one-liner',
    '（今の条件に合うひとことがありません）':
        '(No one-liner matches the current conditions)',
})

# Speaking state image, lines chat registration and monitor (1.10).
TRANSLATIONS.setdefault('en', {}).update({
    'かつ': 'and',
    'または': 'or',
    '会話中': 'In conversation',
    '会話中画像は任意です。登録すると、読み上げ中だけその画像を表示します。'
    '表示方法は自動が既定で、静止画にはエフェクト、アニメーション'
    '（GIF/WebP）はそのまま再生になります。':
        'The in-conversation image is optional. When registered, it is '
        'shown only while reading aloud. The display form defaults to '
        'Auto: effects for stills, play-as-is for animations (GIF/WebP).',
    '静止画用効果': 'Still effects',
    'アニメーション用効果': 'Animation effects',
    '自動: 画像ごとに判定します（静止画にはエフェクト、'
    'アニメーションはそのまま再生）。':
        'Auto: decides per image (effects for stills, play-as-is '
        'for animations).',
    '連携チャット': 'Linked chat',
    '登録済み: {title}': 'Registered: {title}',
    '未登録': 'Not registered',
    '現在のチャットを連携先に登録': 'Register current chat as the link target',
    '解除': 'Clear',
    'ひとこと監視モニターを使う': 'Use the one-liner monitor',
    '有効にすると、登録したチャットを小さな最小化ウィンドウで開いて、'
    '新しい投稿を自動で取り込みます（タブを開いておく必要がなくなります）。':
        'When enabled, the registered chat stays open in a small '
        'minimized window and new posts are imported automatically '
        '(no need to keep the tab open).',
    '現在の感情設定: 標準5種':
        'Current emotion setting: standard 5',
    '現在の感情設定: 標準5種＋Extra感情（22種）':
        'Current emotion setting: standard 5 + Extra emotions (22)',
    '感情の種類（Extra感情の有効/無効）が登録時と異なります。'
    '変更プロンプトで再登録してください。':
        'The emotion set (Extra emotions on/off) differs from '
        'registration time. Please re-register with the change prompt.',
})


# Themes / fonts / image-tab redesign / auto-start (1.10).
TRANSLATIONS['en'].update({
    'ネオン': 'Neon',
    'パステル': 'Pastel',
    '夕焼け': 'Sunset',
    '黒背景にシアンとマゼンタのネオンテーマ': 'Neon theme: cyan and magenta on black',
    '淡い色合いの明るいテーマ': 'A soft, light pastel theme',
    '暖色系の夕焼けテーマ': 'A warm sunset theme',
    'フォントと文字色': 'Fonts and text colours',
    'フォント': 'Font',
    '文字色': 'Text colour',
    '開始色': 'Start colour',
    '終了色': 'End colour',
    'リセット': 'Reset',
    '既定': 'Default',
    '太字': 'Bold',
    '斜体': 'Italic',
    'フォントを選択': 'Select font',
    '文字色を選択': 'Select text colour',
    'グラデーションの開始色': 'Gradient start colour',
    'グラデーションの終了色': 'Gradient end colour',
    'フォント（種類・大きさ・太字・斜体）を選ぶ': 'Choose the font (family, size, bold, italic)',
    '文字の色を選ぶ': 'Choose the text colour',
    'アバター名グラデーションの開始色': 'Start colour of the avatar-name gradient',
    'アバター名グラデーションの終了色': 'End colour of the avatar-name gradient',
    'この項目のフォント・色を既定に戻す': "Reset this item's font and colour to the defaults",
    '感情ごとの画像。チップを選ぶと、下でその画像を編集できます。image\\感情名\\ フォルダに置くか、「編集」から追加できます（未登録なら通常で代用）。': 'Images per emotion. Select a chip to edit its images below. Place files in the image\\<emotion>\\ folder or add them via Edit (unregistered slots fall back to the standard face).',
    '選択中の画像': "Selected slot's images",
    '表示方法': 'Display form',
    'ルーシーに生成依頼': 'Ask Lucy to generate',
    'この表情・状態の画像をMuseに作ってもらうための依頼文を表示します': 'Show a ready-made request for Muse to generate an image for this expression/state',
    '生成依頼': 'Generation request',
    'コピーして、Museのチャットに貼り付けてください。': 'Copy this and paste it into a Muse chat.',
    '状態画像': 'state image',
    '表情画像': 'expression image',
    'YoMuse Homeのアバター「{name}」の{kind}を生成してください。': 'Please generate a new {kind} for the YoMuse Home avatar “{name}”.',
    '対象: {label}（{slot}）': 'Target: {label} ({slot})',
    '・正方形（1:1）の画像にしてください': '- Make it a square (1:1) image.',
    '・今のアバターと同じキャラクター・画風で、顔がよく分かる構図にしてください': '- Keep the same character and art style as the current avatar, with the face clearly visible.',
    '・会話中（読み上げ中）に表示する画像です。可能なら、口元が動くアニメーションWebP（ループ）にしてください': '- It is shown while speaking (during read-aloud). If possible, make it an animated WebP loop with moving lips.',
    '・考え中（推論中）に表示する画像です': '- It is shown while thinking (reasoning).',
    '・生成した画像はファイルに保存し、保存先のパスを教えてください（YoMuse Homeの設定「感情と画像」から登録します）': "- Save the generated image as a file and tell me its path (I will register it from YoMuse Home's Settings > Emotions and Images).",
    'Windows起動時にYoMuseを起動': 'Start YoMuse when Windows starts',
    'Windowsでのみ利用できます': 'Available on Windows only',
    'Windowsのログオン時にYoMuseを自動で起動します（ユーザーのRunキーに登録）': "Start YoMuse automatically at Windows logon (registered in the user's Run key)",
    '自動起動': 'Auto-start',
    '自動起動の設定に失敗しました: {error}': 'Failed to set auto-start: {error}',
})

# 1.10 fix phase (Build #38 reports): theme expansion + selection
# dropdowns, split generation requests, effective-emotion display.
TRANSLATIONS['en'].update({
    'ダーク': 'Dark',
    'ネオン': 'Neon',
    '夕焼け': 'Sunset',
    'ムーン': 'Moon',
    'アーキテクチャ': 'Architecture',
    'アビス': 'Abyss',
    'プラム': 'Plum',
    'エスプレッソ': 'Espresso',
    'ライト': 'Light',
    'パステル': 'Pastel',
    'スプリング': 'Spring',
    'サマー': 'Summer',
    'オータム': 'Autumn',
    'ウィンター': 'Winter',
    'アクア': 'Aqua',
    'フォレスト': 'Forest',
    'サクラ': 'Sakura',
    'サンド': 'Sand',
    'システム設定': 'System setting',
    'ランダム': 'Random',
    'ランダム（ライト）': 'Random (light)',
    'ランダム（ダーク）': 'Random (dark)',
    '選択: {selected} ／ 現在: {current}': 'Selected: {selected} / Applied: {current}',
    '基本': 'Basic',
    '表示とフォント': 'Visibility and fonts',
    '表示': 'Show',
    'この項目を表示するかどうか': 'Whether this item is shown',
    'すべてのフォントを表示': 'Show all fonts',
    'サイズ（pt）': 'Size (pt)',
    'キャンセル': 'Cancel',
    'OK': 'OK',
    '{name}に生成依頼（画像）': 'Ask {name} to generate (image)',
    '{name}に生成依頼（動画）': 'Ask {name} to generate (video)',
    'この表情・状態の動画をMuseに作ってもらうための依頼文を表示します（ループするアニメーションWebP用）': 'Shows a request prompt for Muse to create a video for this expression/state (for a looping animated WebP)',
    '生成依頼（画像）': 'Generation request (image)',
    '生成依頼（動画）': 'Generation request (video)',
    'YoMuse Homeのアバター「{name}」の{kind}用の短い動画を生成し、ループ再生するアニメーションWebPに変換してください。': 'Please generate a short video for the {kind} of the YoMuse Home avatar "{name}" and convert it into a looping animated WebP.',
    '・正方形（1:1）の短い動画にしてください': '- Make it a short square (1:1) video',
    '・今のアバターと同じキャラクター・画風で、この表情・状態に合った動きにしてください': '- Use the same character and art style as the current avatar, with motion fitting this expression/state',
    '・アニメーションWebPはループ再生で使うので、最初と最後が自然につながる動きにしてください': '- The animated WebP will be played in a loop, so make the motion connect naturally from the end back to the start',
    '・変換したアニメーションWebPをファイルに保存し、保存先のパスを教えてください（YoMuse Homeの設定「感情と画像」からそのまま登録します）': "Please save the converted animated WebP as a file and tell me its path (I will register it as-is from YoMuse Home's Settings > Emotions and Images).",
    '現在の感情設定: 標準{std}種＋Extra感情{extra}種（合計{total}種）': 'Current emotions: {std} standard + {extra} Extra ({total} total)',
    '現在の感情設定: 標準{std}種': 'Current emotions: {std} standard',
    '有効な感情の種類が登録時と異なります。変更プロンプトで再登録してください。': 'The enabled emotion set differs from registration time. Please re-register with the change prompt.',
})
