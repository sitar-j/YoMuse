"""YoMuse Home core logic (no GUI dependencies).

Pure, testable pieces: config, lines store (with lock protection),
emotion definitions, keyword scoring reference implementation, and
the prompt texts the app hands to the user for Muse.
"""
import hashlib
import json
import random
import sys
import time
from pathlib import Path

HERE = (Path(sys.executable).resolve().parent
        if getattr(sys, 'frozen', False)
        else Path(__file__).resolve().parent)

# Standard emotions: ready to use out of the box.
EMOTIONS = ["neutral", "joy", "anger", "sadness", "smile"]
# Extra emotions: opt-in, hidden until enabled in settings.
EXTRA_EMOTIONS = ["shy", "surprise", "love", "sleepy", "focused",
                  "exasperated", "begging", "aroused", "ecstasy",
                  "afterglow", "pouting", "smug", "confused", "teasing",
                  "worried", "amae", "jealous", "bored", "determined",
                  "relieved", "happy", "crying"]
ALL_EMOTIONS = EMOTIONS + EXTRA_EMOTIONS


def enabled_emotions(cfg):
    base = EMOTIONS + (EXTRA_EMOTIONS if cfg.get("extra_enabled") else [])
    flags = cfg.get("emotion_enabled", {})
    return [e for e in base if e == "neutral" or flags.get(e, e in EMOTIONS)]
STATES = ["idle", "thinking", "speaking"]
# Optional state-image slots (not emotions): image/thinking/ is shown
# only while Muse is thinking, falling back to the current face.
STATE_IMAGE_STATES = ["thinking"]
SCENES = ["any", "morning", "daytime", "evening", "night", "weekend"]
CATEGORIES = ["base", "time", "season", "state", "weather"]

FREQUENCY_PRESETS = {
    "weekly20": {"interval": "1週間", "count": 20, "label": "週1回・20件"},
    "daily10": {"interval": "1日", "count": 10, "label": "毎日・10件"},
}

DEFAULT_CONFIG = {
    "avatar_name": "",
    "window_title": "",
    "language": "system",  # system | ja | en | zh-CN | zh-TW | ko | es | fr | de | pt | it
    "host": "127.0.0.1",
    "port": 8931,
    "layout_template": "landscape-1",
    "image_fit": "pan_scan",  # pan_scan | letterbox
    "geometry": None,          # {x, y, w, h, monitor}
    "chat": {
        "auto_open": True,
        "url": "https://muse.ai/",
        "browser_path": "",
        "geometry": None,
        "close_on_exit": True,
    },
    "apps": [],                # [{name,path,args,workdir,delay,minimized,close_on_exit,enabled,health_port}]
    "emotion_images": {},      # emotion -> [paths]
    "chat_base_emotions": {},  # chat_id -> {label, emotion}
    "base_emotion": "neutral",
    "emotion_detection": True,
    "emotion_sensitivity": 1.0,
    "extra_enabled": False,
    "fixed_emotions": [],      # empty = auto (no fixing)
    "avatar_motion": "breathing",  # breathing | ken_burns | none
    "ken_burns": {"intensity": 3,
                  "patterns": ["linear", "arc", "wave", "spiral_in",
                               "zigzag", "edge_scan"]},
    "transition": {"effects": ["crossfade"], "duration_ms": 200},
    "appearance": {
        "theme": "system",  # dark | light | system
        "show": {"logo": True, "clock": True, "date": True,
                 "weather": True, "message": True, "status": True,
                 "emotion_buttons": True, "settings_buttons": True},
        "sizes": {"logo": "medium", "clock": "medium",
                  "message": "medium", "emotion_buttons": "medium"},
    },
    "close_to_tray": True,
    "autostart_os": False,
    "weather": {"enabled": True, "place_name": "",
                "latitude": None, "longitude": None},
    "voice": {
        "sync": True,
        "updated_at": 0,
        # Shared local-engine registry: one executable path and
        # simultaneous-launch registration per engine, used by both sides.
        "engines": {
            "voicevox": {"path": "", "register": False, "close_on_exit": False},
            "aivisspeech": {"path": "", "register": False, "close_on_exit": False},
            "coeiroink": {"path": "", "register": False, "close_on_exit": False},
        },
        "agent": {"engine": "voicevox", "speaker_id": 3, "web_voice": "",
                  "openai_base_url": "", "openai_api_key": "",
                  "openai_model": "", "openai_voice": "",
                  "speed": 1.0, "volume": 1.0, "pause": 0.1,
                  "auto_read": False},
        "user": {"engine": "voicevox", "speaker_id": 3, "web_voice": "",
                 "openai_base_url": "", "openai_api_key": "",
                 "openai_model": "", "openai_voice": "",
                 "speed": 1.0, "volume": 1.0, "pause": 0.1,
                 "auto_read": False},
    },
    "lines_frequency": "weekly20",
    "lines_prompt_generated_with": None,  # snapshot for mismatch detection
    "first_run_done": False,
}


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return json.loads(json.dumps(default))


def save_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2),
                          encoding="utf-8")


def _deep_merge(base, override):
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


KEN_BURNS_PATTERNS = ["linear", "arc", "wave", "spiral_in", "zigzag",
                      "edge_scan"]
TRANSITION_EFFECTS = ["crossfade", "zoom", "wipe", "grid", "shutter",
                      "slide", "fade_black"]


def load_config(path=None):
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    user = load_json(path or HERE / "config.json", {})
    if not isinstance(user, dict):
        user = {}
    _deep_merge(cfg, user)

    # migrations
    if cfg.pop("nsfw_enabled", False):
        cfg["extra_enabled"] = True
    if cfg.get("image_fit") == "cover":
        cfg["image_fit"] = "pan_scan"
    elif cfg.get("image_fit") == "contain":
        cfg["image_fit"] = "letterbox"

    # Avatar motion: breathing is the fresh-install default. Existing
    # configs that explicitly enabled Ken Burns keep it; explicitly
    # disabling it meant a still image in the old schema.
    user_kb = user.get("ken_burns") if isinstance(user.get("ken_burns"), dict) else {}
    if "avatar_motion" not in user and "enabled" in user_kb:
        cfg["avatar_motion"] = "ken_burns" if user_kb.get("enabled") else "none"
    if cfg.get("avatar_motion") not in ("breathing", "ken_burns", "none"):
        cfg["avatar_motion"] = "breathing"
    kb = cfg.setdefault("ken_burns", {})
    patterns = user_kb.get("patterns")
    if not isinstance(patterns, list):
        old_pattern = user_kb.get("pattern", "random")
        patterns = (list(KEN_BURNS_PATTERNS) if old_pattern == "random"
                    else [old_pattern])
    patterns = [p for p in dict.fromkeys(patterns)
                if p in KEN_BURNS_PATTERNS]
    kb["patterns"] = patterns or list(KEN_BURNS_PATTERNS)
    kb.pop("enabled", None)
    kb.pop("pattern", None)

    transition = cfg.setdefault("transition", {})
    user_transition = user.get("transition") \
        if isinstance(user.get("transition"), dict) else {}
    effects = user_transition.get("effects")
    if not isinstance(effects, list):
        old_effect = user_transition.get("effect", "crossfade")
        effects = [] if old_effect == "none" else [old_effect]
    transition["effects"] = [e for e in dict.fromkeys(effects)
                             if e in TRANSITION_EFFECTS]
    transition.pop("effect", None)

    appearance = cfg.setdefault("appearance", {})
    if appearance.get("theme") not in ("dark", "light", "system"):
        appearance["theme"] = "system"
    show = appearance.setdefault("show", {})
    for key in DEFAULT_CONFIG["appearance"]["show"]:
        show[key] = bool(show.get(key, True))
    sizes = appearance.setdefault("sizes", {})
    for key in DEFAULT_CONFIG["appearance"]["sizes"]:
        if sizes.get(key) not in ("small", "medium", "large"):
            sizes[key] = "medium"

    # Voice: old flat schema described the Muse side only. The user
    # side starts from the same engine so manual reading works too.
    user_voice = user.get("voice") if isinstance(user.get("voice"), dict) else {}
    voice = cfg.setdefault("voice", {})
    if "agent" not in user_voice and "engine" in user_voice:
        for key in ("engine", "speaker_id", "web_voice",
                    "openai_base_url", "openai_api_key", "openai_model",
                    "openai_voice", "speed", "volume", "pause", "auto_read"):
            if key in user_voice:
                voice["agent"][key] = user_voice[key]
        if "user" not in user_voice:
            for key in ("engine", "openai_base_url", "openai_api_key",
                        "openai_model", "openai_voice"):
                voice["user"][key] = voice["agent"].get(key, "")
    for side in ("agent", "user"):
        side_cfg = voice.setdefault(side, {})
        if side_cfg.get("engine") not in (
                "voicevox", "aivisspeech", "coeiroink", "openai",
                "webspeech", "none"):
            side_cfg["engine"] = "voicevox"
        side_cfg["auto_read"] = bool(side_cfg.get("auto_read", False))
    for key in ("engine", "speaker_id", "web_voice", "openai_base_url",
                "openai_api_key", "openai_model", "openai_voice", "speed",
                "volume", "pause", "auto_read"):
        voice.pop(key, None)
    # Shared engine registry migration: per-side engine_path values and
    # existing simultaneous-launch entries fold into voice.engines.
    engines = voice.setdefault("engines", {})
    for engine in ("voicevox", "aivisspeech", "coeiroink"):
        entry = engines.setdefault(engine, {})
        if not isinstance(entry, dict):
            entry = {}
            engines[engine] = entry
        if not entry.get("path"):
            for side in ("agent", "user"):
                side_cfg = voice.get(side, {})
                if side_cfg.get("engine") == engine and \
                        side_cfg.get("engine_path"):
                    entry["path"] = side_cfg["engine_path"]
                    break
        if not entry.get("path"):
            for app in cfg.get("apps", []):
                if app.get("health_port") == VOICE_ENGINES[engine]["port"] \
                        and app.get("path"):
                    entry["path"] = app["path"]
                    break
        entry.setdefault("path", "")
        entry["register"] = bool(entry.get("register", True))
        if "close_on_exit" not in entry:
            entry["close_on_exit"] = any(
                app.get("health_port") == VOICE_ENGINES[engine]["port"]
                and app.get("close_on_exit")
                for app in cfg.get("apps", []))
        entry["close_on_exit"] = bool(entry["close_on_exit"])
    for side in ("agent", "user"):
        voice.get(side, {}).pop("engine_path", None)
    return cfg


# ---------------------------------------------------------------- lines
def line_id(text):
    return hashlib.sha1(text.strip().encode("utf-8")).hexdigest()[:12]


def normalize_line(raw, extra_enabled=False):
    """Validate one incoming line dict; return normalized or None."""
    if not isinstance(raw, dict):
        return None
    text = str(raw.get("text", "")).strip()
    if not text or len(text) > 200:
        return None
    emotion = raw.get("emotion", "neutral")
    allowed = EMOTIONS + (EXTRA_EMOTIONS if extra_enabled else [])
    if emotion not in allowed:
        emotion = "neutral"
    scene = raw.get("scene", "any")
    if scene not in SCENES:
        scene = "any"
    category = raw.get("category", "base")
    if category not in CATEGORIES:
        category = "base"
    return {
        "id": raw.get("id") or line_id(text),
        "text": text,
        "emotion": emotion,
        "scene": scene,
        "category": category,
        "locked": bool(raw.get("locked", False)),
        "enabled": bool(raw.get("enabled", True)),
    }


class LinesStore:
    """Hitokoto lines with lock protection and shuffle-bag picking."""

    def __init__(self, path=None, extra_enabled=False):
        self.path = Path(path) if path else HERE / "lines.json"
        self.extra_enabled = extra_enabled
        data = load_json(self.path, {"version": 1, "lines": []})
        if not data.get("lines"):
            data = load_json(HERE / "lines.default.json",
                             {"version": 1, "lines": []})
        self.lines = [l for l in (normalize_line(x, extra_enabled)
                                  for x in data.get("lines", [])) if l]
        self.seen_hashes = list(data.get("seen_hashes", []))
        self._bag = []
        self._last_id = None

    def save(self):
        save_json(self.path, {"version": 1, "lines": self.lines,
                              "seen_hashes": self.seen_hashes[-200:]})

    def _reset_bag(self):
        self._bag = []

    def add(self, raw):
        line = normalize_line(raw, self.extra_enabled)
        if not line:
            return None
        if any(l["text"] == line["text"] for l in self.lines):
            return None  # duplicate
        self.lines.append(line)
        self._reset_bag()
        return line

    def update(self, lid, raw):
        for i, l in enumerate(self.lines):
            if l["id"] == lid:
                if l["locked"]:
                    return False
                new = normalize_line({**l, **raw, "id": lid},
                                     self.extra_enabled)
                if not new:
                    return False
                new["locked"] = l["locked"]
                self.lines[i] = new
                self._reset_bag()
                return True
        return False

    def delete(self, lid):
        for i, l in enumerate(self.lines):
            if l["id"] == lid:
                if l["locked"]:
                    return False
                del self.lines[i]
                self._reset_bag()
                return True
        return False

    def set_locked(self, lid, locked):
        for l in self.lines:
            if l["id"] == lid:
                l["locked"] = bool(locked)
                return True
        return False

    def import_lines(self, raw_list, mode="merge", source_hash=None):
        if source_hash:
            if source_hash in self.seen_hashes:
                return {"added": 0, "skipped_duplicate": len(raw_list),
                        "skipped_locked": 0, "removed": 0, "invalid": 0,
                        "already_seen": True}
            self.seen_hashes.append(source_hash)
        """Import with lock protection. Returns report dict."""
        incoming = [l for l in (normalize_line(x, self.extra_enabled)
                                for x in raw_list) if l]
        locked_texts = {l["text"] for l in self.lines if l["locked"]}
        report = {"added": 0, "skipped_duplicate": 0,
                  "skipped_locked": 0, "removed": 0, "invalid":
                  len(raw_list) - len(incoming)}
        if mode == "replace":
            kept = [l for l in self.lines if l["locked"]]
            report["removed"] = len(self.lines) - len(kept)
            self.lines = kept
        existing = {l["text"] for l in self.lines}
        for line in incoming:
            if line["text"] in locked_texts:
                report["skipped_locked"] += 1
            elif line["text"] in existing:
                report["skipped_duplicate"] += 1
            else:
                self.lines.append(line)
                existing.add(line["text"])
                report["added"] += 1
        self._reset_bag()
        return report

    def pick(self, scene="any", rng=None):
        rng = rng or random
        pool = [l for l in self.lines if l["enabled"] and
                (l["scene"] in ("any", scene))]
        if not pool:
            pool = [l for l in self.lines if l["enabled"]]
        if not pool:
            return None
        if not self._bag:
            self._bag = [l["id"] for l in pool]
            rng.shuffle(self._bag)
            if len(self._bag) > 1 and self._bag[-1] == self._last_id:
                self._bag[-1], self._bag[0] = self._bag[0], self._bag[-1]
        by_id = {l["id"]: l for l in pool}
        while self._bag:
            lid = self._bag.pop()
            if lid in by_id:
                self._last_id = lid
                return by_id[lid]
        return self.pick(scene, rng)


def current_scene(now=None):
    t = time.localtime(now)
    if t.tm_wday >= 5:
        weekend = True
    else:
        weekend = False
    h = t.tm_hour
    if 5 <= h < 11:
        base = "morning"
    elif 11 <= h < 17:
        base = "daytime"
    elif 17 <= h < 22:
        base = "evening"
    else:
        base = "night"
    return "weekend" if weekend and base == "daytime" else base


# ------------------------------------------------------- emotion scoring
NEGATIONS = ["ない", "ません", "じゃない", "ではない", "なく", "ぬ"]


def score_emotions(text, dictionary):
    """Reference keyword scoring (the real one runs in YoMuse).

    dictionary: {emotion: {keyword: weight}} or {emotion: [keywords]}
    Returns (emotion, intensity 0..1) or (None, 0.0).
    """
    if isinstance(dictionary, dict) and "emotions" in dictionary:
        dictionary = dictionary["emotions"]
    scores = {}
    for emotion, words in dictionary.items():
        if not isinstance(words, (dict, list)):
            continue
        if isinstance(words, list):
            words = {w: 1.0 for w in words}
        total = 0.0
        for word, weight in words.items():
            idx = text.find(word)
            while idx != -1:
                tail = text[idx + len(word): idx + len(word) + 8]
                if any(n in tail for n in NEGATIONS):
                    total -= weight
                else:
                    total += weight
                idx = text.find(word, idx + len(word))
        if total > 0:
            scores[emotion] = total
    if not scores:
        return None, 0.0
    emotion = max(scores, key=scores.get)
    intensity = min(1.0, scores[emotion] / 3.0)
    return emotion, intensity


WEATHER_CODES = {
    0: "快晴", 1: "晴れ", 2: "晴れ時々曇り", 3: "曇り",
    45: "霧", 48: "霧", 51: "小雨", 53: "小雨", 55: "雨",
    61: "雨", 63: "雨", 65: "大雨", 71: "雪", 73: "雪", 75: "大雪",
    80: "にわか雨", 81: "にわか雨", 82: "激しい雨",
    95: "雷雨", 96: "雷雨", 99: "雷雨",
}


def geocode_place(name, count=5):
    """Open-Meteo geocoding (no API key): place name -> candidates."""
    import urllib.parse
    import urllib.request
    if not name.strip():
        return []
    query = urllib.parse.urlencode(
        {"name": name.strip(), "count": count,
         "language": "ja", "format": "json"})
    url = f"https://geocoding-api.open-meteo.com/v1/search?{query}"
    try:
        with urllib.request.urlopen(url, timeout=10) as res:
            data = json.loads(res.read())
    except Exception:
        return []
    return [{"name": r.get("name", ""), "admin1": r.get("admin1", ""),
             "country": r.get("country", ""),
             "latitude": r.get("latitude"),
             "longitude": r.get("longitude")}
            for r in data.get("results", [])]


def fetch_weather(latitude, longitude):
    """Open-Meteo current weather (no API key). Returns dict or None."""
    import urllib.request
    url = ("https://api.open-meteo.com/v1/forecast"
           f"?latitude={latitude}&longitude={longitude}"
           "&current=temperature_2m,weather_code"
           "&daily=temperature_2m_max,temperature_2m_min,"
           "precipitation_probability_max&timezone=Asia%2FTokyo"
           "&forecast_days=2")
    try:
        with urllib.request.urlopen(url, timeout=10) as res:
            data = json.loads(res.read())
        current = data["current"]
        daily = data["daily"]
        return {
            "temp": current["temperature_2m"],
            "code": current["weather_code"],
            "text": WEATHER_CODES.get(current["weather_code"], "—"),
            "high": daily["temperature_2m_max"][0],
            "low": daily["temperature_2m_min"][0],
            "precip": daily["precipitation_probability_max"][0],
            "tomorrow_high": daily["temperature_2m_max"][1],
            "tomorrow_low": daily["temperature_2m_min"][1],
        }
    except Exception:
        return None


def weather_lines(weather, place_name):
    """Dynamic hitokoto lines built from live weather."""
    if not weather:
        return []
    lines = [
        f"{place_name}は{weather['text']}、{round(weather['temp'])}度だよ。",
        f"今日は最高{round(weather['high'])}度、最低{round(weather['low'])}度。",
    ]
    if weather.get("precip") is not None and weather["precip"] >= 50:
        lines.append(f"降水確率{round(weather['precip'])}%。傘、持っていってね。")
    if weather["temp"] <= 5:
        lines.append("寒いね。暖かくして出かけて。")
    elif weather["temp"] >= 30:
        lines.append("暑いね。水分、ちゃんと取って。")
    lines.append(
        f"明日は最高{round(weather['tomorrow_high'])}度の予報だよ。")
    return lines


def import_avatar_pack(cfg, pack_json_path):
    """Merge an avatar-pack.json into cfg['emotion_images'].

    Paths in the pack are relative to the pack folder. Existing
    registrations are kept; duplicates are skipped.
    Returns {emotion: added_count}.
    """
    pack_path = Path(pack_json_path)
    data = load_json(pack_path, {})
    images = data.get("emotion_images", {})
    report = {}
    store = cfg.setdefault("emotion_images", {})
    for emotion, rel_paths in images.items():
        if emotion not in ALL_EMOTIONS + STATE_IMAGE_STATES:
            continue
        added = 0
        current = store.setdefault(emotion, [])
        for rel in rel_paths:
            full = (pack_path.parent / rel).resolve()
            if full.exists() and str(full) not in current:
                current.append(str(full))
                added += 1
        if added:
            report[emotion] = added
    return report


# ------------------------------------------------------------- prompts
LANGUAGE_NAMES = {
    "ja": "Japanese", "en": "English", "zh-CN": "Simplified Chinese",
    "zh-TW": "Traditional Chinese", "ko": "Korean", "es": "Spanish",
    "fr": "French", "de": "German", "pt": "Portuguese", "it": "Italian",
}


def _prompt_language(cfg):
    language = (cfg or {}).get("language", "ja")
    return language if language in LANGUAGE_NAMES else "ja"


def _emotion_id_list(extra_enabled):
    ids = EMOTIONS + (EXTRA_EMOTIONS if extra_enabled else [])
    return " / ".join(ids)


def definition_prompt(cfg):
    preset = FREQUENCY_PRESETS[cfg.get("lines_frequency", "weekly20")]
    language = _prompt_language(cfg)
    if language != "ja":
        interval = "week" if preset["interval"] == "1週間" else "day"
        return f"""This chat is for YoMuse Home (an avatar display app).
Please regularly create and post one-line messages for the avatar "{cfg['avatar_name']}".

What to do:
1. First, post one test message now.
2. After that, post in the same format as a recurring task every {interval}.

Post format (write nothing else):
Line 1: [[YOMUSE-HOME-LINES v1]]
From line 2: only a JSON code block with this schema

{{
  "version": 1,
  "lines": [
    {{"text": "one-line message", "emotion": "neutral", "scene": "any"}}
  ]
}}

Rules:
- {preset['count']} lines each time, in {LANGUAGE_NAMES[language]}, about 40 characters or fewer each.
- emotion must be one of: {_emotion_id_list(cfg.get('extra_enabled', False))}
- scene must be one of: any / morning / daytime / evening / night / weekend.
- Do not include personal information (names, addresses, schedule details). It will be shown on screen.
- Avoid repeating the previous lines.
- Post directly as a chat message. Do not create a file, attachment, download link, or document; the app can only read the chat text."""
    return f"""これは YoMuse Home（アバター表示アプリ）連携用のチャットです。
アバター「{cfg['avatar_name']}」のひとことメッセージを定期的に作って投稿してください。

■ やってほしいこと
1. まず今すぐ、動作確認用のテスト投稿を1回してください。
2. その後は{preset['interval']}ごとに定期タスクとして、同じ形式で投稿してください。

■ 投稿形式（これ以外は書かないでください）
1行目: [[YOMUSE-HOME-LINES v1]]
2行目以降: 下記スキーマのJSONコードブロックのみ

{{
  "version": 1,
  "lines": [
    {{"text": "ひとこと本文", "emotion": "neutral", "scene": "any"}}
  ]
}}

■ ルール
- 1回に{preset['count']}件。日本語で、1件は40文字以内を目安に。
- emotion は次のいずれか: {_emotion_id_list(cfg.get('extra_enabled', False))}
- scene は any / morning / daytime / evening / night / weekend のいずれか。
- 個人情報（名前・住所・予定の詳細など）は入れないでください。画面に表示されます。
- 前回と同じ文面の繰り返しは避けてください。
- 投稿はこのチャットへの直接の文章投稿として出してください。ファイル・添付・ダウンロードリンク・ドキュメントとして作成しないでください。アプリ側はチャット本文しか拾えません。"""


def change_prompt(cfg):
    preset = FREQUENCY_PRESETS[cfg.get("lines_frequency", "weekly20")]
    if _prompt_language(cfg) != "ja":
        interval = "week" if preset["interval"] == "1週間" else "day"
        return f"""Please change the recurring YoMuse Home posts.
Frequency: every {interval} / Count: {preset['count']} lines each time
Keep the same post format and rules. After changing it, post one test message."""
    return f"""YoMuse Home 連携の定期投稿を変更してください。
頻度: {preset['interval']}ごと / 件数: 1回に{preset['count']}件
投稿形式とルールは今まで通りです。変更が終わったらテスト投稿を1回してください。"""


def stop_prompt(cfg=None):
    if _prompt_language(cfg) != "ja":
        return """Please stop the recurring YoMuse Home posts.
Delete the recurring task set up in this chat."""
    return """YoMuse Home 連携の定期投稿を停止してください。
このチャットで設定した定期タスクを削除してください。"""


def download_prompt(cfg):
    preset = FREQUENCY_PRESETS[cfg.get("lines_frequency", "weekly20")]
    language = _prompt_language(cfg)
    if language != "ja":
        return f"""Please create {preset['count']} one-line messages for the avatar "{cfg['avatar_name']}"
and make them available as a downloadable JSON file (lines.json).

Format:
{{
  "version": 1,
  "lines": [
    {{"text": "one-line message", "emotion": "neutral", "scene": "any"}}
  ]
}}

- In {LANGUAGE_NAMES[language]}, about 40 characters or fewer each.
- emotion must be one of: {_emotion_id_list(cfg.get('extra_enabled', False))}
- scene must be one of: any / morning / daytime / evening / night / weekend.
- Do not include personal information. It will be shown on screen."""
    return f"""アバター「{cfg['avatar_name']}」のひとことメッセージを{preset['count']}件作って、
JSONファイル（lines.json）としてダウンロードできるようにしてください。

形式:
{{
  "version": 1,
  "lines": [
    {{"text": "ひとこと本文", "emotion": "neutral", "scene": "any"}}
  ]
}}

- 日本語で、1件は40文字以内を目安に。
- emotion は次のいずれか: {_emotion_id_list(cfg.get('extra_enabled', False))}
- scene は any / morning / daytime / evening / night / weekend のいずれか。
- 個人情報は入れないでください。画面に表示されます。"""


def initial_lines_prompt(cfg):
    language = _prompt_language(cfg)
    name = cfg.get("avatar_name") or ("アバター" if language == "ja" else "Avatar")
    if language != "ja":
        return f"""This is the initial one-line setup for a YoMuse Home avatar.
Please create 20 one-line messages to display on the gadget for the avatar "{name}" now.
Do not add explanations or numbering; output only in this format:

[[YOMUSE-HOME-LINES v1]]
one-line message 1
one-line message 2
...
[[/YOMUSE-HOME-LINES]]

Rules:
- In {LANGUAGE_NAMES[language]}, 40 characters or fewer each.
- No personal information or concrete plans."""
    return f"""YoMuse Homeのアバター用ひとこと初期登録です。
今すぐ、アバター「{name}」のガジェットに表示するひとことを20件作ってください。
説明や番号は付けず、次の形式だけで出力してください。

[[YOMUSE-HOME-LINES v1]]
ひとこと1
ひとこと2
…
[[/YOMUSE-HOME-LINES]]

1行に1件、40文字以内。個人情報や具体的な予定は入れないでください。"""


def parse_initial_lines(raw):
    """Tolerantly extract one-liners from a Muse reply.

    Accepts the marker format, JSON, code fences, numbering, bullets,
    and plain one-per-line text. Returns de-duplicated texts.
    """
    import re
    text = str(raw or "")
    marker = re.search(
        r"\[\[YOMUSE-HOME-LINES v1\]\](.*?)\[\[/YOMUSE-HOME-LINES\]\]",
        text, re.S)
    if marker:
        text = marker.group(1)

    # JSON form (possibly inside a code fence / surrounding prose).
    json_match = re.search(r"\{.*\}", text, re.S)
    if json_match:
        try:
            data = json.loads(json_match.group(0))
            raw_lines = data.get("lines", []) if isinstance(data, dict) else []
            texts = []
            for item in raw_lines:
                value = item.get("text") if isinstance(item, dict) else item
                value = str(value or "").strip()
                if value and value not in texts:
                    texts.append(value[:200])
            if texts:
                return texts[:100]
        except Exception:
            pass

    texts = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("```"):
            continue
        if line.startswith("#"):
            continue
        line = re.sub(r"^>\s*", "", line)
        line = re.sub(r"^(?:[-*+•・]|\d+\s*[.)、:：])\s*", "", line)
        line = line.strip().strip("「」『』\"'“”")
        if not line or len(line) > 80:
            continue
        if "YOMUSE-HOME-LINES" in line:
            continue
        if not marker and re.search(
                r"(ひとこと|メッセージ).*(件|作り|登録|出力)|"
                r"^(以下|こちら|承知|了解|はい)[、:：]?", line):
            continue
        if line not in texts:
            texts.append(line)
        if len(texts) >= 100:
            break
    return texts


def prompt_snapshot(cfg):
    return {"lines_frequency": cfg.get("lines_frequency"),
            "avatar_name": cfg.get("avatar_name"),
            "extra_enabled": bool(cfg.get("extra_enabled"))}


def prompt_mismatch(cfg):
    snap = cfg.get("lines_prompt_generated_with")
    if not snap:
        return False
    return snap != prompt_snapshot(cfg)


# ------------------------------------------------------- emotion images
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff",
                    ".tif", ".gif", ".avif"}


def image_dir(emotion=None):
    base = HERE / "image"
    return base / emotion if emotion else base


def ensure_image_folders(extra_enabled=False):
    """Pre-create image/<emotion>/ folders (Extra only when enabled)."""
    emotions = (EMOTIONS + STATE_IMAGE_STATES
                + (EXTRA_EMOTIONS if extra_enabled else []))
    for emotion in emotions:
        image_dir(emotion).mkdir(parents=True, exist_ok=True)


def emotion_image_paths(cfg, emotion):
    """Folder images first, then legacy config-registered paths."""
    paths = []
    folder = image_dir(emotion)
    if folder.is_dir():
        paths.extend(str(p) for p in sorted(folder.iterdir())
                     if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS)
    for path in cfg.get("emotion_images", {}).get(emotion, []):
        if path not in paths and Path(path).exists():
            paths.append(path)
    return paths


def add_emotion_image(emotion, src_path):
    """Copy an image into image/<emotion>/; return destination Path."""
    import shutil
    folder = image_dir(emotion)
    folder.mkdir(parents=True, exist_ok=True)
    src = Path(src_path)
    dest = folder / src.name
    n = 1
    while dest.exists() and dest.resolve() != src.resolve():
        dest = folder / f"{src.stem}_{n}{src.suffix}"
        n += 1
    if dest.resolve() != src.resolve():
        shutil.copy2(src, dest)
    return dest


def apply_fixed_emotion(fixed, current, incoming):
    """Resolve an emotion change under the fixed-emotion frame.

    fixed empty = auto: incoming wins. In-frame incoming wins.
    Out-of-frame incoming triggers a random in-frame change
    (excluding current when the frame has more than one).
    """
    if not fixed:
        return incoming
    if incoming in fixed:
        return incoming
    candidates = [e for e in fixed if e != current] or list(fixed)
    return random.choice(candidates)


# --------------------------------------------------------- voice engines
VOICE_ENGINES = {
    "voicevox": {"label": "VOICEVOX", "port": 50021,
                 "url": "https://voicevox.hiroshiba.jp/",
                 "paths": [r"%LocalAppData%\Programs\VOICEVOX\VOICEVOX.exe",
                           r"%ProgramFiles%\VOICEVOX\VOICEVOX.exe"]},
    "aivisspeech": {"label": "AivisSpeech", "port": 10101,
                    "url": "https://aivis-project.com/",
                    "paths": [r"%LocalAppData%\Programs\AivisSpeech\AivisSpeech.exe",
                              r"%ProgramFiles%\AivisSpeech\AivisSpeech.exe"]},
    "coeiroink": {"label": "COEIROINK", "port": 50032,
                  "url": "https://coeiroink.com/",
                  "paths": [r"%LocalAppData%\Programs\COEIROINK\COEIROINK.exe"]},
    "openai": {"label": "OpenAI互換API", "port": None, "url": "", "paths": []},
    "webspeech": {"label": "ブラウザ標準（Web Speech）", "port": None,
                  "url": "", "paths": []},
    "none": {"label": "読み上げなし", "port": None, "url": "", "paths": []},
}


def check_voice_engine(engine, voice_cfg=None):
    """Return (ok, message_template, params) for localisation."""
    import os
    import socket
    import urllib.request
    info = VOICE_ENGINES.get(engine, {})
    if engine in ("webspeech", "none"):
        return True, "エンジンの起動は不要です", {}
    if engine == "openai":
        base = (voice_cfg or {}).get("openai_base_url", "").rstrip("/")
        if not base:
            return False, "ベースURLが未入力です", {}
        try:
            req = urllib.request.Request(base + "/models")
            key = (voice_cfg or {}).get("openai_api_key", "")
            if key:
                req.add_header("Authorization", f"Bearer {key}")
            with urllib.request.urlopen(req, timeout=5) as res:
                return res.status < 400, "接続できました（{status}）", {"status": res.status}
        except Exception as e:
            return False, "接続できません: {error}", {"error": e}
    port = info.get("port")
    if port:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.5):
                return True, "{engine} が応答しています（ポート{port}）", {"engine": info["label"], "port": port}
        except OSError:
            return False, "{engine} が起動していません（ポート{port}無応答）", {"engine": info["label"], "port": port}
    return False, "不明なエンジンです", {}


def fetch_speakers(engine):
    """Return [{id, label}] from a VOICEVOX-compatible /speakers API."""
    import urllib.request
    info = VOICE_ENGINES.get(engine, {})
    port = info.get("port")
    if not port:
        return []
    try:
        with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/speakers", timeout=3) as res:
            data = json.loads(res.read())
    except Exception:
        return []
    speakers = []
    for speaker in data if isinstance(data, list) else []:
        if not isinstance(speaker, dict):
            continue
        name = str(speaker.get("name") or "話者")
        styles = speaker.get("styles") or []
        if not styles and speaker.get("id") is not None:
            styles = [{"name": "", "id": speaker.get("id")}]
        for style in styles:
            if not isinstance(style, dict) or style.get("id") is None:
                continue
            style_name = str(style.get("name") or "")
            label = f"{name}（{style_name}）" if style_name else name
            speakers.append({"id": int(style["id"]),
                             "label": f"{label} [{style['id']}]"})
    return speakers


def find_engine_executable(engine):
    import os
    info = VOICE_ENGINES.get(engine, {})
    for cand in info.get("paths", []):
        expanded = os.path.expandvars(cand)
        if Path(expanded).exists():
            return expanded
    exe_name = {"voicevox": "VOICEVOX.exe",
                "aivisspeech": "AivisSpeech.exe",
                "coeiroink": "COEIROINK.exe"}.get(engine)
    if not exe_name:
        return None
    roots = []
    for env in ("LocalAppData", "ProgramFiles", "ProgramFiles(x86)"):
        if os.environ.get(env):
            roots.append(Path(os.environ[env]))
            roots.append(Path(os.environ[env]) / "Programs")
    roots.extend([Path.home() / "Desktop", Path.home() / "Documents"])
    # Every drive: root and Program Files, one folder deep.
    import string
    for letter in string.ascii_uppercase:
        drive = Path(f"{letter}:/")
        if drive.is_dir():
            roots.append(drive)
            roots.append(drive / "Program Files")
            roots.append(drive / "Program Files (x86)")
            roots.append(drive / "Application")
    seen = set()
    for root in roots:
        if str(root) in seen or not root.is_dir():
            continue
        seen.add(str(root))
        direct = root / exe_name
        if direct.exists():
            return str(direct)
        try:
            for cand in root.glob(f"*/{exe_name}"):
                if cand.exists():
                    return str(cand)
        except OSError:
            continue
    return None


def synthesize_test(voice_cfg, text):
    """Synthesize a short test utterance. Returns WAV bytes.

    Raises RuntimeError with a user-facing message on failure.
    Web Speech cannot be tested from the app (it lives in the browser).
    """
    import urllib.parse
    import urllib.request
    engine = (voice_cfg or {}).get("engine", "voicevox")
    if engine == "webspeech":
        raise RuntimeError(
            "ブラウザ標準の声はアプリからはテストできません。"
            "チャットで読み上げて確認してください")
    if engine == "none":
        raise RuntimeError("読み上げなしが選択されています")
    if engine == "openai":
        base = (voice_cfg.get("openai_base_url") or "").rstrip("/")
        if not base:
            raise RuntimeError("ベースURLが未入力です")
        payload = json.dumps({
            "model": voice_cfg.get("openai_model") or "tts-1",
            "voice": voice_cfg.get("openai_voice") or "alloy",
            "input": text,
            "speed": float(voice_cfg.get("speed", 1.0)),
            "response_format": "wav",
        }).encode()
        req = urllib.request.Request(
            base + "/audio/speech", data=payload,
            headers={"Content-Type": "application/json"})
        key = voice_cfg.get("openai_api_key", "")
        if key:
            req.add_header("Authorization", f"Bearer {key}")
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return res.read()
        except Exception as e:
            raise RuntimeError(f"音声合成に失敗しました: {e}")
    info = VOICE_ENGINES.get(engine, {})
    port = info.get("port")
    if not port:
        raise RuntimeError("不明なエンジンです")
    speaker = int(voice_cfg.get("speaker_id", 3))
    query = urllib.parse.urlencode({"text": text, "speaker": speaker})
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/audio_query?{query}",
            data=b"", method="POST")
        with urllib.request.urlopen(req, timeout=15) as res:
            audio_query = json.loads(res.read())
        audio_query["speedScale"] = float(voice_cfg.get("speed", 1.0))
        audio_query["volumeScale"] = float(voice_cfg.get("volume", 1.0))
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/synthesis?speaker={speaker}",
            data=json.dumps(audio_query).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=30) as res:
            return res.read()
    except Exception as e:
        raise RuntimeError(
            f"{info.get('label', engine)} で音声合成に失敗しました。"
            f"エンジンは起動していますか？ ({e})")
