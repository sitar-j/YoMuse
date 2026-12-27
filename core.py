"""YoMuse Home core logic (no GUI dependencies).

Pure, testable pieces: config, lines store (with lock protection),
emotion definitions, keyword scoring reference implementation, and
the prompt texts the app hands to the user for Muse.
"""
import hashlib
import json
import math
import random
import re
import sys
import time
import uuid
from datetime import datetime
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


def gadget_hidden_emotions(cfg):
    """Extra emotions hidden from the gadget's button row (1.12).

    Only Extra emotions can be hidden — the standard five always
    show.  Hiding affects the pill buttons only: detection, face
    display and image registration keep working (the point is that
    a button label need not sit on a screen that may be captured
    or shared)."""
    raw = (cfg or {}).get("gadget_hidden_emotions") or []
    return [e for e in EXTRA_EMOTIONS if e in raw]


def gadget_button_emotions(cfg):
    """The emotions that get a pill button on the gadget: the
    enabled set minus the hidden ones."""
    hidden = set(gadget_hidden_emotions(cfg))
    return [e for e in enabled_emotions(cfg) if e not in hidden]
STATES = ["idle", "thinking", "speaking"]
# Optional state-image slots (not emotions): image/thinking/ is shown
# only while Muse is thinking, image/speaking/ only while the chat
# voice is speaking; both fall back to the current face when empty.
STATE_IMAGE_STATES = ["thinking", "speaking"]
SCENES = ["any", "morning", "daytime", "evening", "night", "weekend"]
CATEGORIES = ["base", "time", "season", "weather", "state"]
# One-liner gate (1.03): a line belongs to exactly one category and,
# outside "base", carries one or more of these conditions.  Picking
# is a simple gate with no weighting -- a line is in the pool when
# any of its conditions holds right now.  "base" is always in.
CONDITION_OPTIONS = {
    "base": [],
    "time": ["morning", "daytime", "evening", "night", "weekend"],
    "season": ["spring", "summer", "autumn", "winter"],
    "weather": ["clear", "cloudy", "fog", "rain", "snow", "thunder",
                "hot", "cold"],
    "state": ["idle", "thinking", "speaking", "long_idle"],
}
# "long_idle" means idle continuously for at least this long.
# It is only evaluated when a line is picked; nothing is scheduled.
LONG_IDLE_SECONDS = 30 * 60

FREQUENCY_PRESETS = {
    "weekly20": {"interval": "1週間", "count": 20, "label": "週1回・20件"},
    "daily10": {"interval": "1日", "count": 10, "label": "毎日・10件"},
}

# Appearance size levels, smallest to largest.
SIZE_SCALES = {"xsmall": 0.65, "small": 0.8, "medium": 1.0,
               "large": 1.25, "xlarge": 1.5}

# ------------------------------------------------------- colour themes
# Independent named themes (1.10).  A theme is pure data: a colour
# palette over the roles the UI actually paints with, plus the
# dark/light "scheme" used where only two variants exist (combo
# arrow icons, the avatar-name gradient defaults) and the matching
# "family" ("dark"/"light") the selection UI groups by.  "dark" and
# "light" reproduce the pre-theme palettes exactly, so an existing
# dark/light setting maps onto the same-named preset unchanged.
# "system" is not a theme: it resolves to dark or light by the OS.
# "random" / "random_light" / "random_dark" are selections, not
# themes: they re-pick a concrete theme at every app launch.
#
# Dark themes are tinted, never pure black: the base colours always
# carry a hue (deep blue, plum, brown...), so switching themes is
# perceptible even though every one of them is dark.
#
# Round-3 rebuild (#25/#26): the set is smaller (8 dark / 7 light)
# and designed colour-first, not name-first — each theme's
# background is anchored on a distinct position of the RGBCMY +
# black/white hue wheel, the surface/accent colours are built from
# that anchor, and only then is the theme named.  The first round's
# name-first palettes collided (spring ≒ forest, summer ≒ aqua /
# pastel, the dark set all navy/charcoal), so the seasons were
# dismantled: autumn keeps its amber/rust story, winter became
# snow (cool white-blue), spring/summer are gone, and the dark
# backgrounds are spread boldly across the wheel (moss green and a
# deep-wine sunset are new; moon/architecture/catppuccin folded
# into dark/nord/plum).  A test asserts every pair of backgrounds
# stays clearly apart in HSV space.  Removed/renamed ids resolve
# through THEME_LEGACY_MAP below, so an old config never breaks.
THEME_ROLES = ("bg", "surface", "surface2", "hover", "border", "text",
               "muted", "accent", "accent2", "card", "pill",
               "stage1", "stage2", "stage3", "face_bg")


def _theme(scheme, colors):
    return {"scheme": scheme, "family": scheme, "colors": colors}


THEMES = {
    "dark": _theme("dark", {
        "bg": "#101218", "surface": "#1a1d27", "surface2": "#232733",
        "hover": "#2c3247", "border": "#343a4d", "text": "#e8eaf0",
        "muted": "#8b94b3", "accent": "#7a6ff0", "accent2": "#4fd8e8",
        "card": "rgba(16,22,42,215)", "pill": "rgba(13,18,34,215)",
        "stage1": "#0a0f20", "stage2": "#070a14", "stage3": "#0b0a1a",
        "face_bg": "#05070f",
    }),
    "neon": _theme("dark", {
        "bg": "#0d0616", "surface": "#170b28", "surface2": "#221238",
        "hover": "#33205a", "border": "#4a2f78", "text": "#f2eaff",
        "muted": "#9a86bd", "accent": "#ff2ea6", "accent2": "#00e5ff",
        "card": "rgba(13,6,24,215)", "pill": "rgba(10,4,20,215)",
        "stage1": "#0a0414", "stage2": "#08030f", "stage3": "#120626",
        "face_bg": "#05030a",
    }),
    "sunset": _theme("dark", {
        "bg": "#260d12", "surface": "#38161d", "surface2": "#4a1f28",
        "hover": "#63313c", "border": "#7d4653", "text": "#fdeede",
        "muted": "#cf9d92", "accent": "#ff7e47", "accent2": "#ffb347",
        "card": "rgba(34,13,17,215)", "pill": "rgba(28,10,14,215)",
        "stage1": "#1c090d", "stage2": "#150710", "stage3": "#220b16",
        "face_bg": "#0d0407",
    }),
    "moss": _theme("dark", {
        "bg": "#0e1a0e", "surface": "#162416", "surface2": "#20331f",
        "hover": "#2d4729", "border": "#3f6038", "text": "#eaf5e4",
        "muted": "#97b28c", "accent": "#7ac74f", "accent2": "#d8c95a",
        "card": "rgba(12,22,12,215)", "pill": "rgba(9,17,9,215)",
        "stage1": "#0a1409", "stage2": "#070f07", "stage3": "#0c180c",
        "face_bg": "#040805",
    }),
    "abyss": _theme("dark", {
        "bg": "#0b1e24", "surface": "#122a33", "surface2": "#1a3745",
        "hover": "#264a5c", "border": "#356176", "text": "#e6f4f5",
        "muted": "#93b2bb", "accent": "#2fbfa8", "accent2": "#57c7e8",
        "card": "rgba(9,22,28,215)", "pill": "rgba(7,17,22,215)",
        "stage1": "#081419", "stage2": "#060f14", "stage3": "#081820",
        "face_bg": "#03090c",
    }),
    "nord": _theme("dark", {
        "bg": "#2e3440", "surface": "#3b4252", "surface2": "#434c5e",
        "hover": "#4c566a", "border": "#616e87", "text": "#eceff4",
        "muted": "#b8c0d4", "accent": "#88c0d0", "accent2": "#a3be8c",
        "card": "rgba(46,52,64,225)", "pill": "rgba(40,45,57,225)",
        "stage1": "#272c38", "stage2": "#232833", "stage3": "#2b303d",
        "face_bg": "#1d212b",
    }),
    "plum": _theme("dark", {
        "bg": "#1c1420", "surface": "#291d2e", "surface2": "#362639",
        "hover": "#46324a", "border": "#594360", "text": "#f3e9f2",
        "muted": "#bd9fb8", "accent": "#d98ac2", "accent2": "#9a86e8",
        "card": "rgba(24,16,28,215)", "pill": "rgba(20,13,24,215)",
        "stage1": "#150e19", "stage2": "#100a13", "stage3": "#180f1e",
        "face_bg": "#0a060d",
    }),
    "espresso": _theme("dark", {
        "bg": "#1a130e", "surface": "#261b13", "surface2": "#33251a",
        "hover": "#453223", "border": "#5a4330", "text": "#f5ead9",
        "muted": "#c2a582", "accent": "#e09f5a", "accent2": "#e8c87a",
        "card": "rgba(24,17,12,215)", "pill": "rgba(20,14,10,215)",
        "stage1": "#130d09", "stage2": "#0f0a07", "stage3": "#17100b",
        "face_bg": "#080503",
    }),
    "light": _theme("light", {
        "bg": "#f4f6fb", "surface": "#ffffff", "surface2": "#e8edf7",
        "hover": "#dbe4f5", "border": "#c3cede", "text": "#1c2333",
        "muted": "#5d6a82", "accent": "#6558d3", "accent2": "#087f96",
        "card": "rgba(255,255,255,225)", "pill": "rgba(255,255,255,225)",
        "stage1": "#eef3ff", "stage2": "#f7f9ff", "stage3": "#f3efff",
        "face_bg": "#eef1f8",
    }),
    "sakura": _theme("light", {
        "bg": "#fdf3f5", "surface": "#ffffff", "surface2": "#fbe4ea",
        "hover": "#f7cfdb", "border": "#edaec2", "text": "#3d2230",
        "muted": "#8f6274", "accent": "#c2437f", "accent2": "#5a7fc2",
        "card": "rgba(255,255,255,225)", "pill": "rgba(255,255,255,225)",
        "stage1": "#fce8ee", "stage2": "#fff8fa", "stage3": "#f3e8fb",
        "face_bg": "#fbeef2",
    }),
    "sand": _theme("light", {
        "bg": "#faf6ee", "surface": "#fffdf7", "surface2": "#f1e8d5",
        "hover": "#e7d9ba", "border": "#d3bf98", "text": "#38301e",
        "muted": "#7d7050", "accent": "#a86f14", "accent2": "#4a7a8c",
        "card": "rgba(255,255,255,225)", "pill": "rgba(255,253,247,225)",
        "stage1": "#f5edd9", "stage2": "#fdfaf2", "stage3": "#f0ead9",
        "face_bg": "#f6efe0",
    }),
    "autumn": _theme("light", {
        "bg": "#f3ddba", "surface": "#fffaf0", "surface2": "#eed3a0",
        "hover": "#e5c07e", "border": "#cfa75f", "text": "#38220f",
        "muted": "#7d5f36", "accent": "#b95c1e", "accent2": "#6d7a1f",
        "card": "rgba(255,250,240,225)", "pill": "rgba(255,250,240,225)",
        "stage1": "#f0d7ab", "stage2": "#faf0da", "stage3": "#f3e3c2",
        "face_bg": "#efdbb4",
    }),
    "aqua": _theme("light", {
        "bg": "#e6f7f4", "surface": "#ffffff", "surface2": "#d0eee8",
        "hover": "#b2e3d8", "border": "#8acabd", "text": "#123330",
        "muted": "#4c7670", "accent": "#0e8577", "accent2": "#1a6fd4",
        "card": "rgba(255,255,255,225)", "pill": "rgba(255,255,255,225)",
        "stage1": "#d8f2ec", "stage2": "#f4fcfa", "stage3": "#e0eefb",
        "face_bg": "#dcf2ec",
    }),
    "forest": _theme("light", {
        "bg": "#f0f5ec", "surface": "#fcfef9", "surface2": "#e0ecd6",
        "hover": "#cde3ba", "border": "#aec79b", "text": "#1e3016",
        "muted": "#5c7350", "accent": "#3e7a26", "accent2": "#a86a12",
        "card": "rgba(255,255,255,225)", "pill": "rgba(252,254,249,225)",
        "stage1": "#e6f0da", "stage2": "#f8fbf2", "stage3": "#eef0da",
        "face_bg": "#e9f2df",
    }),
    "snow": _theme("light", {
        "bg": "#c9dcf7", "surface": "#f4f9ff", "surface2": "#b7d0f4",
        "hover": "#9dbdf0", "border": "#84a9e0", "text": "#16283f",
        "muted": "#546d8c", "accent": "#2f6fd0", "accent2": "#2a9db8",
        "card": "rgba(244,249,255,225)", "pill": "rgba(244,249,255,225)",
        "stage1": "#c2d9f7", "stage2": "#e8f1fc", "stage3": "#d3e4fa",
        "face_bg": "#c0d6f6",
    }),
}
THEME_NAMES = tuple(THEMES)
THEME_FAMILIES = ("dark", "light")
# Theme ids removed or renamed in the round-3 rebuild, mapped to
# their nearest surviving theme.  A config (or profile) storing one
# of these still resolves — load_config rewrites it to the mapped
# id, and resolve_theme_name maps it on the fly as well.
THEME_LEGACY_MAP = {
    "winter": "snow",        # renamed: the cool white-blue story
    "spring": "forest",      # spring's fresh green collided with it
    "summer": "aqua",        # summer's bright cyan collided with it
    "pastel": "sakura",      # pastel's soft pink collided with it
    "moon": "dark",          # pale blue-grey, folded into the base
    "architecture": "nord",  # neutral blue-grey
    "catppuccin": "plum",    # the mauve/purple family
}
# Stored selections that are not concrete themes: "system" follows
# the OS, the random ones re-pick at every launch.
THEME_RANDOM_SELECTIONS = ("random", "random_light", "random_dark")
THEME_SELECTIONS = THEME_NAMES + ("system",) + THEME_RANDOM_SELECTIONS


def themes_in_family(family):
    """Theme names belonging to a family ("dark"/"light"), in
    definition order."""
    return [name for name, theme in THEMES.items()
            if theme["family"] == family]


def theme_family(name):
    """"dark"/"light" family of a theme name (dark when unknown)."""
    theme = THEMES.get(name)
    return theme["family"] if theme else "dark"


def resolve_theme_name(selection, system_scheme="dark", rng=None):
    """Resolve a stored theme selection to a concrete THEMES key.

    A preset name resolves to itself.  "random" picks any theme,
    "random_light" / "random_dark" pick within that family (the app
    resolves once per launch, so a random selection changes theme
    every start).  "system" \u2014 and anything unknown \u2014 resolves
    by the OS scheme ("dark"/"light").  A removed/renamed id
    (THEME_LEGACY_MAP) resolves to its surviving theme."""
    selection = THEME_LEGACY_MAP.get(selection, selection)
    if selection in THEMES:
        return selection
    pick = (rng or random).choice
    if selection == "random":
        return pick(list(THEMES))
    if selection == "random_light":
        return pick(themes_in_family("light"))
    if selection == "random_dark":
        return pick(themes_in_family("dark"))
    return "light" if system_scheme == "light" else "dark"


def theme_definition(name):
    """Palette dict for a theme name, or None when unknown."""
    theme = THEMES.get(name)
    return dict(theme["colors"]) if theme else None


def theme_scheme(name):
    """\"dark\"/\"light\" scheme of a theme name (dark when unknown)."""
    theme = THEMES.get(name)
    return theme["scheme"] if theme else "dark"


# ------------------------------------------------------- custom fonts
# Per-target font overrides (1.10).  The targets are the appearance
# size targets; "logo" is the avatar name (rendered with a gradient,
# so it takes gradient colours instead of a single text colour).
# An entry is a dict with any of: family (str), size (points, float),
# bold / italic (bool), color ("#rrggbb"; non-logo targets),
# gradient_start / gradient_end ("#rrggbb"; logo only).  Anything
# unset falls back to the size-scale sizing and theme colours, so
# the out-of-box appearance is unchanged.
FONT_TARGETS = ("logo", "clock", "weather", "message", "emotion_buttons")

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _clean_hex_color(value):
    return value.lower() if isinstance(value, str) \
        and _HEX_COLOR_RE.match(value) else None


def normalize_font_entry(entry):
    """Clean one custom-font entry; None when nothing usable remains."""
    if not isinstance(entry, dict):
        return None
    clean = {}
    family = entry.get("family")
    if isinstance(family, str) and family.strip():
        clean["family"] = family.strip()
    size = entry.get("size")
    if isinstance(size, (int, float)) and not isinstance(size, bool) \
            and 4 <= float(size) <= 200:
        clean["size"] = float(size)
    for flag in ("bold", "italic"):
        if isinstance(entry.get(flag), bool):
            clean[flag] = entry[flag]
    color = _clean_hex_color(entry.get("color"))
    if color:
        clean["color"] = color
    for key in ("gradient_start", "gradient_end"):
        color = _clean_hex_color(entry.get(key))
        if color:
            clean[key] = color
    return clean or None


def custom_font(cfg, target):
    """The normalized custom-font entry for a target, or None."""
    fonts = (cfg or {}).get("appearance", {}).get("fonts", {})
    if not isinstance(fonts, dict):
        return None
    return normalize_font_entry(fonts.get(target))


def font_size_px(entry, base_px, scale=1.0):
    """Effective pixel size for a target.

    A custom point size wins (converted at 96 dpi, the Qt stylesheet
    convention); otherwise the size-scale result is used, so the
    fallback matches the pre-font behaviour exactly."""
    if entry and entry.get("size"):
        return max(6, round(entry["size"] * 96.0 / 72.0))
    return round(base_px * scale)


def font_text_color(entry, fallback):
    """Custom text colour when set, else the theme fallback."""
    if entry and entry.get("color"):
        return entry["color"]
    return fallback


# Built-in rendering defaults per font target: the base pixel size
# the main window lays the target out at (before the appearance
# size scale), and whether the stock look renders it bold.  These
# mirror the _font_css call sites in app.py; they are what an
# untouched target is actually displayed with, so the settings UI
# can show (and the font picker can start from) the real values
# instead of a bare 「既定」 (round-3 #27).
FONT_TARGET_BASE_PX = {"logo": 72, "clock": 64, "weather": 16,
                       "message": 21, "emotion_buttons": 13}
FONT_TARGET_DEFAULT_BOLD = {"logo": True}


def effective_font(cfg, target, default_family=""):
    """The font actually in force for a target, fully resolved.

    The stored override (custom_font) laid over the built-in
    default: family falls back to ``default_family`` (the app's
    runtime default font family — only Qt knows it, so the caller
    passes it in), size to the target's base size at the current
    appearance size scale (converted px -> pt at the same 96 dpi
    convention font_size_px uses), bold/italic to the stock look.
    Colour keys pass through from the override only (unset colour
    = the theme's text colour, reported as None).  ``custom`` says
    whether any override is stored at all."""
    entry = custom_font(cfg, target) or {}
    appearance = (cfg or {}).get("appearance", {})
    if not isinstance(appearance, dict):
        appearance = {}
    sizes = appearance.get("sizes", {})
    if not isinstance(sizes, dict):
        sizes = {}
    scale = SIZE_SCALES.get(sizes.get(target, "medium"), 1.0)
    base_px = FONT_TARGET_BASE_PX.get(target, 16)
    if entry.get("size"):
        size_pt = float(entry["size"])
    else:
        size_pt = font_size_px(entry, base_px, scale) * 72.0 / 96.0
    return {
        "family": entry.get("family") or default_family,
        "size": size_pt,
        "bold": bool(entry.get(
            "bold", FONT_TARGET_DEFAULT_BOLD.get(target, False))),
        "italic": bool(entry.get("italic", False)),
        "color": entry.get("color"),
        "gradient_start": entry.get("gradient_start"),
        "gradient_end": entry.get("gradient_end"),
        "custom": bool(entry),
    }


# ------------------------------------------------------- date format
# Date display format (1.11): the field order and the month style
# are selectable; before 1.11 the date was hard-coded year-first
# numeric.  The numeric form keeps the long-standing look (dots,
# zero padding, e.g. 2026.12.26); the English-month form uses the
# customary spacing for its order (Dec 26, 2026 / 26 Dec 2026 /
# 2026 Dec 26), which is what makes the month name worth having —
# it removes the numeric MDY/DMY ambiguity entirely.
DATE_ORDERS = ("ymd", "mdy", "dmy")
DATE_MONTH_STYLES = ("num", "name")
MONTH_NAMES_SHORT = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
                     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def date_format_setting(cfg):
    """The validated {order, month} date-format setting."""
    stored = (cfg or {}).get("appearance", {}).get("date_format", {})
    if not isinstance(stored, dict):
        stored = {}
    return {
        "order": stored.get("order")
        if stored.get("order") in DATE_ORDERS else "ymd",
        "month": stored.get("month")
        if stored.get("month") in DATE_MONTH_STYLES else "num",
    }


def format_date(cfg, tm):
    """Format a time.struct_time as the gadget's date text
    (without the weekday, which the caller appends)."""
    setting = date_format_setting(cfg)
    year, month, day = tm.tm_year, tm.tm_mon, tm.tm_mday
    if setting["month"] == "name":
        name = MONTH_NAMES_SHORT[month - 1]
        if setting["order"] == "mdy":
            return f"{name} {day}, {year}"
        if setting["order"] == "dmy":
            return f"{day} {name} {year}"
        return f"{year} {name} {day}"
    if setting["order"] == "mdy":
        return f"{month:02d}.{day:02d}.{year}"
    if setting["order"] == "dmy":
        return f"{day:02d}.{month:02d}.{year}"
    return f"{year}.{month:02d}.{day:02d}"


# ------------------------------------------------- custom font picker
# The app's own font picker (QFontDialog failed two rounds in a row
# on the target machine: confirmed picks never reached the settings,
# and its writing-system/sample behaviour could not be controlled).
# These helpers hold the picker's data decisions so they stay
# testable without Qt; the dialog itself lives in app.py and reads
# the installed families from QFontDatabase.

# Qt writing-system name each app language's fonts are picked from.
# Languages not listed are Latin-script for font purposes.
FONT_WRITING_SYSTEMS = {
    "ja": "Japanese",
    "ko": "Korean",
    "zh-CN": "SimplifiedChinese",
    "zh-TW": "TraditionalChinese",
}


def font_writing_system(language):
    """Qt writing-system name for an app language code."""
    return FONT_WRITING_SYSTEMS.get(language or "", "Latin")


# One sample sentence per app language, rendered live in the picker
# so the user sees the chosen font on their own script.
FONT_SAMPLE_TEXTS = {
    "ja": "アバターが、あなたの言葉に耳を澄ましています。",
    "en": "The avatar listens closely to your words.",
    "zh-CN": "头像正在认真倾听你说的话。",
    "zh-TW": "頭像正在認真聆聽你說的話。",
    "ko": "아바타가 당신의 말에 귀를 기울이고 있습니다.",
    "es": "El avatar escucha atentamente tus palabras.",
    "fr": "L'avatar écoute attentivement vos paroles.",
    "de": "Der Avatar hört Ihren Worten aufmerksam zu.",
    "pt": "O avatar escuta atentamente as suas palavras.",
    "it": "L'avatar ascolta attentamente le tue parole.",
}


def font_sample_text(language):
    """Sample sentence for the font picker preview, in the app's
    language (English when the language has no sample)."""
    return FONT_SAMPLE_TEXTS.get(language or "",
                                 FONT_SAMPLE_TEXTS["en"])


def font_families_for_display(all_families, system_families,
                              show_all):
    """Family names the font picker lists.

    Filtered (the default): only the families supporting the app
    language's writing system, in the order given.  Show-all: every
    installed family, with the writing-system families first (so
    the relevant ones stay at the top) and the rest in their given
    order; duplicates are dropped either way."""
    if not show_all:
        return list(system_families or [])
    out = []
    for name in list(system_families or []) + list(all_families or []):
        if name not in out:
            out.append(name)
    return out


def _hex_to_rgb(value):
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


# Avatar-name gradient defaults per scheme (three stops, start/mid/end).
LOGO_GRADIENT_DEFAULTS = {
    "dark": [(242, 167, 216), (201, 184, 255), (79, 216, 232)],
    "light": [(214, 90, 170), (101, 88, 211), (8, 127, 150)],
}


def frame_step_color(accent, accent2, t, period=1.25):
    """Border colour for the avatar frame's activity effect.

    While the avatar is thinking / speaking (or an animation is
    playing under the animation treatment), the frame colour does
    not drift: it switches in discrete steps, one step per
    ``period`` seconds, so the change is obvious at a glance.  The
    steps are hues rotated from the theme's two accent colours
    (theme-relative, so it sits well with any palette): the two
    accent hues, then each shifted by a quarter and a half turn.
    Saturation / value follow the brighter accent, floored so the
    colour stays clearly visible on any theme.  Pure function of
    (accent, accent2, t): the same t always yields the same colour,
    and the colour is constant within a step."""
    import colorsys
    def _hsv(value):
        r, g, b = (channel / 255.0 for channel in _hex_to_rgb(value))
        return colorsys.rgb_to_hsv(r, g, b)
    try:
        h1, s1, v1 = _hsv(accent)
        h2, s2, v2 = _hsv(accent2)
    except Exception:
        return accent
    sat = min(1.0, max(s1, s2, 0.55))
    val = min(1.0, max(v1, v2, 0.85))
    hues = [h1, h2, (h1 + 0.25) % 1.0, (h2 + 0.25) % 1.0,
            (h1 + 0.5) % 1.0, (h2 + 0.5) % 1.0]
    step = int(max(0.0, t) // period) % len(hues)
    r, g, b = colorsys.hsv_to_rgb(hues[step], sat, val)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255),
                              round(b * 255))


def logo_gradient_stops(cfg, scheme):
    """Three (r, g, b) stops for the avatar-name gradient.

    Custom gradient_start/gradient_end (logo font entry) replace the
    ends, with the middle stop blended from them; unset colours keep
    the scheme defaults, so the stock look is unchanged."""
    stops = [tuple(rgb) for rgb in
             LOGO_GRADIENT_DEFAULTS.get(scheme, LOGO_GRADIENT_DEFAULTS["dark"])]
    entry = custom_font(cfg, "logo")
    if entry:
        if entry.get("gradient_start"):
            stops[0] = _hex_to_rgb(entry["gradient_start"])
        if entry.get("gradient_end"):
            stops[2] = _hex_to_rgb(entry["gradient_end"])
        if entry.get("gradient_start") or entry.get("gradient_end"):
            stops[1] = tuple(round((stops[0][k] + stops[2][k]) / 2)
                             for k in range(3))
    return stops


# ------------------------------------------------- OS boot auto-start
# Windows logon auto-start via the per-user Run key (HKCU, no admin).
AUTOSTART_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART_VALUE_NAME = "YoMuse"


# --------------------------------------- Qt standard-dialog locale
# Qt's own dialogs (QFontDialog, QColorDialog, standard buttons...)
# do not follow the app's i18n; they use Qt's qtbase translations,
# chosen by locale name.  Map the app's language setting to the
# locale name whose qtbase_<locale>.qm the app should load.
QT_LOCALE_BY_LANGUAGE = {
    "ja": "ja_JP", "en": "en_US", "zh-CN": "zh_CN", "zh-TW": "zh_TW",
    "ko": "ko_KR", "es": "es_ES", "fr": "fr_FR", "de": "de_DE",
    "pt": "pt_PT", "it": "it_IT",
}


def qt_translation_locale(language, system_locale_name=""):
    """Qt locale name for the app's language setting.

    An explicit app language maps to its canonical Qt locale; the
    "system" setting (and anything unknown) uses the OS locale
    name as reported by QLocale.system().name() (e.g. "ja_JP"),
    falling back to Japanese, the app's source language."""
    if language in QT_LOCALE_BY_LANGUAGE:
        return QT_LOCALE_BY_LANGUAGE[language]
    name = str(system_locale_name or "").strip()
    return name or "ja_JP"


def autostart_command(executable, script_path=None, frozen=False):
    """The command line stored in the Run key for this app.

    Packaged (frozen): the exe itself.  From source: the interpreter
    plus the app.py path, both quoted."""
    if frozen or not script_path:
        return f'"{executable}"'
    return f'"{executable}" "{script_path}"'


def _autostart_exe_token(value):
    """First command token of a Run value, normalized for comparison."""
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if value.startswith('"'):
        end = value.find('"', 1)
        token = value[1:end] if end > 0 else value.strip('"')
    else:
        token = value.split(" ", 1)[0]
    return token.replace("/", "\\").lower()


def autostart_entry_matches(value, command):
    """True when a stored Run value launches the same executable as
    ``command`` (i.e. the entry points at this app)."""
    return bool(value) and \
        _autostart_exe_token(value) == _autostart_exe_token(command)


def autostart_is_on(read_value, command):
    """Interpret a read Run value: ON iff it exists and is ours."""
    return autostart_entry_matches(read_value, command)


def _default_registry():
    import winreg  # Windows only; callers guard the platform
    return winreg


def autostart_read(registry=None):
    """Current YoMuse Run value, or None (missing / not Windows)."""
    if sys.platform != "win32":
        return None
    reg = registry or _default_registry()
    try:
        with reg.OpenKey(reg.HKEY_CURRENT_USER, AUTOSTART_RUN_KEY) as key:
            value, _kind = reg.QueryValueEx(key, AUTOSTART_VALUE_NAME)
            return value
    except OSError:
        return None


def autostart_write(command, registry=None):
    """Write the YoMuse Run value.  No-op off Windows."""
    if sys.platform != "win32":
        return False
    reg = registry or _default_registry()
    with reg.CreateKey(reg.HKEY_CURRENT_USER, AUTOSTART_RUN_KEY) as key:
        reg.SetValueEx(key, AUTOSTART_VALUE_NAME, 0, reg.REG_SZ, command)
    return True


def autostart_remove(registry=None):
    """Remove the YoMuse Run value if present.  No-op off Windows."""
    if sys.platform != "win32":
        return False
    reg = registry or _default_registry()
    try:
        with reg.OpenKey(reg.HKEY_CURRENT_USER, AUTOSTART_RUN_KEY,
                         0, reg.KEY_SET_VALUE) as key:
            reg.DeleteValue(key, AUTOSTART_VALUE_NAME)
    except OSError:
        return False
    return True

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
    "state_image_form": {},    # state slot -> auto|still|animation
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
        "theme": "system",  # preset name | system | random(_light/_dark)
        "show": {"logo": True, "clock": True, "date": True,
                 "weather": True, "message": True, "status": True,
                 "emotion_buttons": True, "settings_buttons": True},
        "sizes": {"logo": "medium", "clock": "medium",
                  "weather": "medium", "message": "medium",
                  "emotion_buttons": "medium"},
        "fonts": {},               # target -> custom font entry (FONT_TARGETS)
        "date_format": {"order": "ymd", "month": "num"},  # 1.11
    },
    # Trigger-word matching (1.12): app-global defaults, edited
    # from the dictionary dialog; a word may override them in the
    # user dictionary.  Defaults preserve the historical behaviour.
    "dictionary_match": {"case_sensitive": True, "exact": False,
                         "kana_fold": False},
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
    "lines_frequency": "weekly20",  # legacy preset, migrated to the
    # free interval/count settings below when a config predates them
    "lines_interval_value": 7,
    "lines_interval_unit": "days",   # hours | days
    "lines_count": 10,               # lines per recurring post, 3..10
    "lines_post_time_enabled": False,  # fixed daily posting time (1.11)
    "lines_post_time": "09:00",        # "HH:MM", used when enabled
    "lines_mode": "public",          # private | public | mix
    "lines_max": 200,                # cap on unlocked one-liners
    "active_profile": None,          # profile the settings last matched
    "active_profile_hash": None,     # config_hash at that moment
    "lines_prompt_generated_with": None,  # snapshot for mismatch detection
    "lines_chat": None,        # registered one-liner chat {chat_id, title, url}
    "lines_monitor_enabled": False,  # ひとこと監視モニター (opt-in)
    "lines_monitor_anchor_at": None,  # legacy key (nothing writes it
    # any more; kept so existing configs and profile hashes are
    # unchanged — it is in _PROFILE_VOLATILE_KEYS)
    "lines_monitor_geometry": None,  # monitor window normal rect {x,y,w,h}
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
    # State-image display form (1.10): the per-slot bool
    # state_image_flow becomes the 3-way state_image_form.  Legacy
    # True meant 流す (play as-is) -> "animation"; False meant
    # 現在の形 -> "auto" (the per-image decision is the new default).
    # An explicit state_image_form entry always wins.
    legacy_flow = cfg.pop("state_image_flow", None)
    if isinstance(legacy_flow, dict):
        form = cfg.setdefault("state_image_form", {})
        if isinstance(form, dict):
            for slot, flow in legacy_flow.items():
                form.setdefault(slot, "animation" if flow else "auto")
    if cfg.get("image_fit") == "cover":
        cfg["image_fit"] = "pan_scan"
    elif cfg.get("image_fit") == "contain":
        cfg["image_fit"] = "letterbox"

    # One-liner posting schedule (1.04): free interval/count settings
    # replace the weekly20/daily10 presets.  A config that only has
    # the legacy preset keeps its cadence (weekly20 -> every 7 days,
    # daily10 -> every day; the per-post count is clamped to the
    # 3..10 range, so both presets land on 10).
    if "lines_interval_value" not in user and \
            "lines_interval_unit" not in user:
        legacy = {"weekly20": (7, "days"), "daily10": (1, "days")}
        value, unit = legacy.get(cfg.get("lines_frequency"),
                                 legacy["weekly20"])
        cfg["lines_interval_value"] = value
        cfg["lines_interval_unit"] = unit
    if "lines_count" not in user:
        preset = FREQUENCY_PRESETS.get(cfg.get("lines_frequency"), {})
        cfg["lines_count"] = max(3, min(10, int(preset.get("count", 10))))
    # Per-post count floor (1.10): the minimum is 3 — with only one
    # or two lines per post the generator fell back to the same set
    # phrase every time.  A stored 1 or 2 is raised to 3.
    try:
        cfg["lines_count"] = max(3, min(10, int(cfg.get("lines_count", 10))))
    except (TypeError, ValueError):
        cfg["lines_count"] = 10

    # Monitor window geometry (1.10): the app remembers the
    # one-liner monitor window's normal-state rectangle itself
    # (Chromium's own --app placement loses the size under the
    # minimize-at-launch / close-while-minimized cycle).  Anything
    # unusable is dropped, leaving Chromium's placement in charge.
    cfg["lines_monitor_geometry"] = normalize_monitor_geometry(
        cfg.get("lines_monitor_geometry"))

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
    # Theme (1.10): named presets plus the "system" / random
    # selections.  The old dark/light values are preset names now,
    # so existing settings carry over with no appearance change.
    # Ids removed/renamed in the round-3 rebuild are rewritten to
    # their surviving theme (THEME_LEGACY_MAP) before validation.
    if appearance.get("theme") in THEME_LEGACY_MAP:
        appearance["theme"] = THEME_LEGACY_MAP[appearance["theme"]]
    if appearance.get("theme") not in THEME_SELECTIONS:
        appearance["theme"] = "system"
    show = appearance.setdefault("show", {})
    for key in DEFAULT_CONFIG["appearance"]["show"]:
        show[key] = bool(show.get(key, True))
    sizes = appearance.setdefault("sizes", {})
    for key in DEFAULT_CONFIG["appearance"]["sizes"]:
        if sizes.get(key) not in SIZE_SCALES:
            sizes[key] = "medium"
    appearance["date_format"] = date_format_setting(cfg)
    cfg["dictionary_match"] = dictionary_match_setting(cfg)
    raw_fonts = appearance.get("fonts")
    fonts = {}
    if isinstance(raw_fonts, dict):
        for target in FONT_TARGETS:
            entry = normalize_font_entry(raw_fonts.get(target))
            if entry:
                fonts[target] = entry
    appearance["fonts"] = fonts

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


def new_line_id(existing=()):
    """A fresh ID for a manually created row, before it has text.

    Text-derived IDs are fine for normalized/imported lines, but every
    blank editor row used to get line_id("") and keep it after typing,
    so deleting one manual row could delete another.
    """
    taken = set(existing)
    while True:
        candidate = uuid.uuid4().hex[:12]
        if candidate not in taken:
            return candidate


def _repair_duplicate_ids(lines):
    """Make line IDs unique in place, deterministically.

    IDs are only internal references (editor/card deletion, shuffle
    bag, current line); import de-duplication uses text and the
    separate seen_hashes list.  Locked lines claim their ID first,
    then lines in file order.  Later duplicates get an ID derived
    from the old ID and text (with a counter only if needed), so the
    same file always repairs the same way and a repaired file is
    stable on reload.
    """
    taken = set()
    duplicates = []
    for line in ([l for l in lines if l.get("locked")]
                 + [l for l in lines if not l.get("locked")]):
        lid = str(line.get("id") or line_id(str(line.get("text", ""))))
        line["id"] = lid
        if lid in taken:
            duplicates.append(line)
        else:
            taken.add(lid)
    for line in duplicates:
        counter = 1
        while True:
            seed = (f"yomuse-duplicate\0{line['id']}\0"
                    f"{line.get('text', '')}\0{counter}")
            candidate = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]
            if candidate not in taken:
                break
            counter += 1
        line["id"] = candidate
        taken.add(candidate)
    return lines


def normalize_line(raw, extra_enabled=False, allowed_emotions=None):
    """Validate one incoming line dict; return normalized or None.

    Normalized shape: id / text / emotion / category / conditions
    (list) / scene / scope / locked / enabled.  ``conditions`` is
    authoritative; ``scene`` is kept only for the v1 file format and
    is derived from it (a single time condition keeps that scene,
    everything else is "any"), so callers editing a line must pass
    category and conditions together rather than just a scene.

    Backward compatibility, in order:

    - A valid category with valid conditions wins as given.
      Conditions are de-duplicated into CONDITION_OPTIONS order and
      unknown values are dropped.  The one exception is a time list
      containing "any": that is not a real restriction, so it falls
      through to the scene rule below.
    - Otherwise the old ``scene`` decides, which is exactly how the
      line behaved before 1.03: a scene other than "any" becomes
      time/[scene], and "any" (or missing/invalid) becomes base.
      This covers v1 imports ({text, emotion, scene}, category
      missing or "base") and pre-1.03 lines whose non-base category
      was only a label and never gated anything -- those keep their
      prior behaviour instead of turning into dead lines that no
      condition can ever satisfy.

    So a normalized non-base line always has at least one valid
    condition, and a base line always has none.
    """
    if not isinstance(raw, dict):
        return None
    text = str(raw.get("text", "")).strip()
    if not text or len(text) > 200:
        return None
    emotion = raw.get("emotion", "neutral")
    if allowed_emotions is not None:
        # The effective enabled set (enabled_emotions): a line
        # tagged with an emotion outside it — e.g. one the user has
        # since disabled — falls back to neutral, exactly like an
        # unknown emotion.
        allowed = list(allowed_emotions)
    else:
        allowed = EMOTIONS + (EXTRA_EMOTIONS if extra_enabled else [])
    if emotion not in allowed:
        emotion = "neutral"
    scene = raw.get("scene", "any")
    if scene not in SCENES:
        scene = "any"
    scope = raw.get("scope")
    if scope not in ("private", "public", "tips"):
        scope = "public"
    category = raw.get("category", "base")
    if category not in CATEGORIES:
        category = "base"
    given = raw.get("conditions")
    if isinstance(given, str):
        given = [given]
    elif not isinstance(given, (list, tuple, set)):
        given = []
    conditions = [option for option in CONDITION_OPTIONS[category]
                  if option in given]
    if category == "time" and "any" in given:
        conditions = []
    if not conditions:
        # Base, empty/invalid conditions, or an old decorative
        # category: fall back to what the scene always meant.
        if scene != "any":
            category, conditions = "time", [scene]
        else:
            category, conditions = "base", []
    return {
        "id": raw.get("id") or line_id(text),
        "text": text,
        "emotion": emotion,
        "category": category,
        "conditions": conditions,
        "scene": (conditions[0]
                  if category == "time" and len(conditions) == 1
                  else "any"),
        "scope": scope,
        "locked": bool(raw.get("locked", False)),
        "enabled": bool(raw.get("enabled", True)),
    }


DEFAULT_LINES_MAX = 200
LINE_MODES = ["private", "public", "mix"]


def lines_cap(cfg):
    """Maximum number of unlocked one-liners (1.04).

    Locked lines never count toward the cap and are never removed
    by it.  Invalid values fall back to DEFAULT_LINES_MAX.
    """
    try:
        value = int((cfg or {}).get("lines_max", DEFAULT_LINES_MAX))
    except (TypeError, ValueError):
        value = DEFAULT_LINES_MAX
    return max(1, min(100000, value))


def lines_schedule(cfg):
    """Recurring-post schedule from the free interval/count settings.

    Returns {"value": int, "unit": "hours"|"days", "count": int}.
    Configs that only carry the legacy lines_frequency preset are
    migrated (weekly20 -> 7 days, daily10 -> 1 day, count clamped
    to 3..10), matching the load_config migration.
    """
    cfg = cfg or {}
    legacy = {"weekly20": (7, "days"), "daily10": (1, "days")}
    value = cfg.get("lines_interval_value")
    unit = cfg.get("lines_interval_unit")
    if unit not in ("hours", "days") or \
            not isinstance(value, int) or isinstance(value, bool) \
            or value < 1:
        value, unit = legacy.get(cfg.get("lines_frequency"),
                                 legacy["weekly20"])
    try:
        count = int(cfg.get("lines_count", 10))
    except (TypeError, ValueError):
        count = 10
    return {"value": value, "unit": unit,
            "count": max(3, min(10, count))}


def lines_post_time(cfg):
    """The fixed daily posting time as "HH:MM", or None (1.11).

    時刻指定 replaces the interval in the posting prompts: the
    posting side is asked to post every day at this time.  Returns
    None when the option is off or the stored value is not a valid
    HH:MM, so a broken value falls back to interval behaviour
    instead of baking nonsense into a prompt."""
    cfg = cfg or {}
    if not cfg.get("lines_post_time_enabled"):
        return None
    value = cfg.get("lines_post_time")
    if isinstance(value, str):
        match = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)",
                             value.strip())
        if match:
            return f"{match.group(1)}:{match.group(2)}"
    return None


def lines_mode(cfg):
    mode = (cfg or {}).get("lines_mode", "public")
    return mode if mode in LINE_MODES else "public"


def lines_posting_interval_sec(cfg):
    """The recurring-post interval in seconds (from lines_schedule)."""
    schedule = lines_schedule(cfg)
    return schedule["value"] * (3600 if schedule["unit"] == "hours"
                                else 86400)


def lines_sync_payload(cfg):
    """Settings-sync payload for the extension's one-liner side chat.

    Carries the registered lines chat id (the extension treats that
    chat as sync-only: no avatar state, no auto-read, marker posts
    still forwarded) and the monitor heartbeat period. The
    ひとこと監視モニター window is launched by the app itself, so
    no URL needs to reach the extension."""
    chat = (cfg or {}).get("lines_chat") or {}
    return {"chat_id": chat.get("chat_id") or None,
            "heartbeat_sec": lines_posting_interval_sec(cfg)}


def lines_monitor_should_launch(cfg, launched_url=None):
    """Whether an explicit trigger (app startup, settings apply /
    save, a registration change) should open the
    ひとこと監視モニター window: only while the monitor is enabled
    and a lines chat with a URL is registered, and that URL has not
    been launched yet this app session. Turning the monitor off
    never launches, and re-registering a different chat launches the
    new one. There is deliberately no liveness input: a window the
    user closed stays closed until the next app start, when this
    same trigger launches it again."""
    if not cfg or not cfg.get("lines_monitor_enabled", False):
        return False
    chat = cfg.get("lines_chat") or {}
    url = chat.get("url") or ""
    if not url:
        return False
    return url != launched_url


# Smallest edge (px) a window must have on both axes to count as a
# real browser window for the monitor launch watcher; Chromium's
# permission bubbles and other small fry fall below it.
MONITOR_WINDOW_MIN_EDGE = 300


def monitor_window_candidate_decision(hwnd, *, title, class_name,
                                      width, height, before, excluded,
                                      now, accept_after):
    """Judge one window seen by the monitor launch watcher.

    The watcher scans the visible top-level windows after launching
    the monitor's --app window and must pick out exactly that new
    window to minimize. A window's title can never be the identity
    key — every Muse page shares the same title — so identity is
    purely circumstantial: the window appeared after the pre-launch
    snapshot (`before`), it is not the main chat window (`excluded`,
    consulted live because that handle may arrive mid-scan), it is
    a Chromium window, and it is big enough to be a real browser
    window. Returns:

    - "reject": this window can never be the monitor window
      (already in the snapshot, the chat window, not Chromium, or
      too small);
    - "wait": it might become acceptable on a later scan — its
      title is still its URL (the page is still loading, so the
      window may yet turn out to be something else), or it is a
      clean new window but the post-launch grace period
      (`accept_after`, an absolute timestamp) has not elapsed, so
      an early transient window is not seized by mistake;
    - "accept": a clean new window once the grace has elapsed.
    """
    if hwnd in (before or ()) or hwnd in (excluded or ()):
        return "reject"
    if not (class_name or "").startswith("Chrome_WidgetWin"):
        return "reject"
    if width < MONITOR_WINDOW_MIN_EDGE \
            or height < MONITOR_WINDOW_MIN_EDGE:
        return "reject"
    if window_title_is_transient(title):
        return "wait"
    if now < accept_after:
        return "wait"
    return "accept"


def exit_window_close_set(chat_hwnd=None, monitor_hwnd=None,
                          chat_close_enabled=True,
                          monitor_enabled=False, monitor_launched=False):
    """Which app-opened browser windows to close when the app exits.

    Returns an ordered list of (role, hwnd): the main chat window
    first — only when 「終了時にチャット窓も閉じる」 is on — then
    the one-liner monitor window, only while the monitor is enabled
    and its window was launched by this app session. The two handles
    are tracked separately; a handle is closed at most once, so if
    the two ever collide the window is closed under the first role
    that claims it. Falsy handles are dropped: a window the user
    already closed simply is not there to close."""
    targets = []
    seen = set()
    if chat_close_enabled and chat_hwnd:
        targets.append(("chat", chat_hwnd))
        seen.add(chat_hwnd)
    if monitor_enabled and monitor_launched and monitor_hwnd \
            and monitor_hwnd not in seen:
        targets.append(("monitor", monitor_hwnd))
    return targets


def minimize_target_windows(windows, root_pid, child_pids=()):
    """Which enumerated windows the companion-app minimize watcher
    may minimize.

    `windows` is an iterable of (hwnd, pid) pairs for visible
    top-level windows. A window is a target when its owning process
    is the launched process (`root_pid`) or one of its known
    descendants (`child_pids`): some apps ignore the STARTUPINFO
    show-window hint, and launcher stubs hand off to a child process
    that owns the real window. Identification is by process id
    only, never by title, so YoMuse's own windows and the
    chat/monitor browser windows are never targets. Returns the
    target hwnds in enumeration order, de-duplicated. A falsy
    root_pid matches nothing."""
    wanted = {root_pid} | set(child_pids or ())
    wanted.discard(None)
    wanted.discard(0)
    if not wanted:
        return []
    targets = []
    seen = set()
    for hwnd, pid in windows:
        if pid in wanted and hwnd not in seen:
            seen.add(hwnd)
            targets.append(hwnd)
    return targets


_HOST_TITLE_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9.-]*\.[A-Za-z]{2,}([/:?#]|$)")


def window_title_is_transient(title):
    """True while a browser window's title is still its address.

    A freshly opened Chromium app window shows the URL (or the
    bare host) as its title until the page sets its own; only then
    does the title become the page/chat title the window watchers
    match on. A URL title is doubly treacherous for the chat
    watcher: the host ("muse.ai") contains "muse", so a still-
    loading one-liner monitor window passes the chat title
    heuristic, yet the URL never contains the monitor chat's
    title, so the monitor cannot be avoided by title until its
    title settles. Watchers therefore never match or classify a
    transient title — they keep waiting for the settled one (the
    title is re-read on every scan, so nothing is lost)."""
    if not title:
        return False
    if "://" in title:
        return True
    return bool(_HOST_TITLE_RE.match(title))


# How long the one-liner monitor launch waits for the main chat
# window to be captured before going ahead anyway (seconds).  It
# exceeds the chat watcher's own search deadline (15 s), so by the
# time a deferred monitor launch fires, the watcher has either
# captured the chat window or given up — the two windows can no
# longer be confused for each other.
MONITOR_LAUNCH_CHAT_TIMEOUT = 20.0


def monitor_launch_decision(chat_capture_pending, chat_deadline, now):
    """Whether the one-liner monitor window may launch now.

    The chat and monitor windows are both Chromium app windows with
    (initially) near-identical titles, so launching them back to
    back made their watchers race: the monitor window could be
    placed at the chat window's remembered geometry and the chat
    window itself never captured.  The launches are therefore
    serialised: while the main chat window's capture is pending
    (and its deadline has not passed), a monitor launch defers;
    once the chat window is captured — or the deadline passes, so
    a missing capture can never block the monitor forever — it
    proceeds.  Returns "defer" or "launch"."""
    if chat_capture_pending and now < chat_deadline:
        return "defer"
    return "launch"


def normalize_monitor_geometry(raw):
    """Clean a stored monitor-window rectangle {x, y, w, h}, or None.

    The rectangle is the monitor window's NORMAL-state bounds (the
    Win32 rcNormalPosition), captured while the window may be
    minimized, so it always describes where the window appears when
    restored — a minimized capture cannot poison it with the
    minimized position.  Non-numeric fields or sizes/positions
    outside a sane range make the whole value unusable: the app
    then leaves Chromium's own placement alone instead of restoring
    garbage."""
    if not isinstance(raw, dict):
        return None
    try:
        x, y = float(raw["x"]), float(raw["y"])
        w, h = float(raw["w"]), float(raw["h"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (100 <= w <= 10000 and 100 <= h <= 10000):
        return None
    if not (-10000 <= x <= 10000 and -10000 <= y <= 10000):
        return None
    return {"x": int(round(x)), "y": int(round(y)),
            "w": int(round(w)), "h": int(round(h))}


def monitor_geometry_changed(saved, current, tolerance=2):
    """Whether a freshly read monitor rectangle should replace the
    stored one.  `current` is normalized first: an unreadable
    current value never overwrites a stored one, and the first
    readable value always counts as a change.  Differences within
    `tolerance` pixels (DPI rounding between captures) do not."""
    current = normalize_monitor_geometry(current)
    if current is None:
        return False
    saved = normalize_monitor_geometry(saved)
    if saved is None:
        return True
    return any(abs(current[key] - saved[key]) > tolerance
               for key in ("x", "y", "w", "h"))


def monitor_launch_args(geometry):
    """Chromium command-line arguments that open an --app window
    at the remembered monitor rectangle, or [] when there is no
    usable rectangle.

    Round-3 #23: the saved rectangle WAS being captured (the real
    config held it), but the launch-time MoveWindow restore lost
    the race — Chromium applies its own saved --app bounds during
    page load, after the restore's verify loop had finished and
    the window had already been minimized, overwriting the normal
    position the restore had set.  Opening the window at the
    remembered size/position from the start makes Chromium's own
    placement agree with ours; the app-side restore (plus a
    post-settle re-check of rcNormalPosition) stays as the second
    line of defence."""
    geometry = normalize_monitor_geometry(geometry)
    if geometry is None:
        return []
    return ["--window-position=%d,%d" % (geometry["x"], geometry["y"]),
            "--window-size=%d,%d" % (geometry["w"], geometry["h"])]


# One-liner library/posting settings shared by every settings
# profile.  Profiles capture the remaining settings, including the
# one-liner mode and display interval (line_interval_sec).
PROFILE_COMMON_KEYS = ("lines_max", "lines_interval_value",
                       "lines_interval_unit", "lines_count",
                       "lines_prompt_generated_with", "lines_frequency")


def export_config(cfg, path):
    """Write the app settings (config dict only, no one-liners) to a
    JSON backup file.  Returns the Path written."""
    path = Path(path)
    save_json(path, cfg)
    return path


def import_config(path):
    """Read a settings backup file and return a full config.

    The file must contain a JSON object; anything else raises
    ValueError.  The object is merged over the defaults through the
    normal load_config path, so missing keys fall back safely and
    migrations apply.
    """
    raw = load_json(path, None)
    if not isinstance(raw, dict):
        raise ValueError("settings backup must be a JSON object")
    return load_config(path)


# ------------------------------------------------------- settings profiles
PROFILES_DIR_NAME = "profiles"


def profiles_dir(base=None):
    """Folder holding named settings profiles (next to config)."""
    return Path(base) if base else HERE / PROFILES_DIR_NAME


def sanitize_profile_name(name):
    """Make a profile name safe as a file name; "" if unusable."""
    name = str(name or "").strip()
    cleaned = "".join(ch for ch in name
                      if ch.isalnum() or ch in " -_().")
    cleaned = cleaned.strip().strip(".")
    return cleaned[:64]


def list_profiles(base=None):
    """Names of saved profiles, sorted."""
    folder = profiles_dir(base)
    if not folder.is_dir():
        return []
    return sorted(p.stem for p in folder.glob("*.json"))


def save_profile(cfg, name, base=None):
    """Save a config snapshot as a named profile.

    PROFILE_COMMON_KEYS are shared by all profiles and are stripped
    from the snapshot.  Returns the sanitised name.  Raises
    ValueError for a name with no usable characters.
    """
    clean = sanitize_profile_name(name)
    if not clean:
        raise ValueError("profile name has no usable characters")
    folder = profiles_dir(base)
    folder.mkdir(parents=True, exist_ok=True)
    snapshot = {key: value for key, value in (cfg or {}).items()
                if key not in PROFILE_COMMON_KEYS}
    save_json(folder / f"{clean}.json", snapshot)
    return clean


def apply_profile_overlay(current_cfg, loaded_cfg):
    """Apply a loaded profile without changing common settings.

    The result is a copy of ``loaded_cfg`` with every
    PROFILE_COMMON_KEY taken from ``current_cfg`` when present
    there.  Other loaded values, including lines_mode and the
    one-liner display interval, win as profile settings.
    """
    import copy
    result = copy.deepcopy(loaded_cfg or {})
    for key in PROFILE_COMMON_KEYS:
        if key in (current_cfg or {}):
            result[key] = copy.deepcopy(current_cfg[key])
    return result


def load_profile(name, base=None):
    """Load a named profile as a full config (defaults-merged).

    Raises ValueError for an invalid name or a file that is not a
    JSON object, FileNotFoundError when the profile does not exist.
    """
    clean = sanitize_profile_name(name)
    if not clean:
        raise ValueError("profile name has no usable characters")
    path = profiles_dir(base) / f"{clean}.json"
    if not path.exists():
        raise FileNotFoundError(str(path))
    return import_config(path)


def delete_profile(name, base=None):
    """Delete a named profile file.  Returns True when removed.

    Only the profile file is touched; the live config is never
    modified, so deleting a profile cannot lose current settings.
    """
    clean = sanitize_profile_name(name)
    if not clean:
        raise ValueError("profile name has no usable characters")
    path = profiles_dir(base) / f"{clean}.json"
    if path.exists():
        path.unlink()
        return True
    return False


# Keys that change on their own (runtime state, window geometry,
# timestamps) and must not make a profile look "modified".
_PROFILE_VOLATILE_KEYS = ("active_profile", "active_profile_hash",
                          "geometry", "update_last_check",
                          "update_dismissed_version",
                          "lines_last_received_at",
                          "lines_monitor_anchor_at")


def config_hash(cfg):
    """Stable hash of the settings a profile actually captures."""
    import hashlib
    data = json.loads(json.dumps(cfg or {}, ensure_ascii=False,
                                 default=str))
    for key in _PROFILE_VOLATILE_KEYS + PROFILE_COMMON_KEYS:
        data.pop(key, None)
    chat = data.get("chat")
    if isinstance(chat, dict):
        chat.pop("geometry", None)
    voice = data.get("voice")
    if isinstance(voice, dict):
        voice.pop("updated_at", None)
    blob = json.dumps(data, ensure_ascii=False, sort_keys=True,
                      default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def mark_active_profile(cfg, name):
    """Record ``name`` as the profile the current settings match."""
    cfg["active_profile"] = name or None
    cfg["active_profile_hash"] = config_hash(cfg) if name else None


def current_profile_name(cfg):
    """Active profile name while settings still match it, else None.

    None means the settings are a "custom" state: either no profile
    was ever applied, or they were changed after applying one.
    """
    name = (cfg or {}).get("active_profile")
    if not name:
        return None
    if cfg.get("active_profile_hash") != config_hash(cfg):
        return None
    return name


class LinesStore:
    """Hitokoto lines with lock protection and shuffle-bag picking."""

    def __init__(self, path=None, extra_enabled=False, max_lines=None,
                 allowed_emotions=None):
        self.path = Path(path) if path else HERE / "lines.json"
        self.extra_enabled = extra_enabled
        # The effective enabled emotion set (core.enabled_emotions)
        # the receiver validates against; None keeps the legacy
        # extra_enabled behaviour.  The app refreshes this whenever
        # the emotion settings change.
        self.allowed_emotions = (list(allowed_emotions)
                                 if allowed_emotions is not None
                                 else None)
        try:
            self.max_lines = int(max_lines)
        except (TypeError, ValueError):
            self.max_lines = DEFAULT_LINES_MAX
        self.max_lines = max(1, self.max_lines)
        data = load_json(self.path, {"version": 1, "lines": []})
        if not data.get("lines"):
            data = load_json(HERE / "lines.default.json",
                             {"version": 1, "lines": []})
        self.lines = _repair_duplicate_ids(
            [l for l in (self._normalize(x)
                         for x in data.get("lines", [])) if l])
        self.seen_hashes = list(data.get("seen_hashes", []))
        self._bag = []
        self._bag_cycle = set()
        self._last_id = None

    def _normalize(self, raw):
        return normalize_line(
            raw, self.extra_enabled,
            allowed_emotions=getattr(self, "allowed_emotions", None))

    def save(self):
        save_json(self.path, {"version": 1, "lines": self.lines,
                              "seen_hashes": self.seen_hashes[-200:]})

    def _reset_bag(self):
        self._bag = []
        self._bag_cycle = set()

    def _unlocked_count(self):
        """Lines counting toward the cap: unlocked and non-blank.

        Blank editor rows are transient (normalize_line drops them
        on load), so they neither count nor are trimmed.
        """
        return sum(1 for l in self.lines
                   if not l.get("locked") and str(l.get("text", "")).strip())

    def _trim_to_cap(self):
        """Delete oldest unlocked lines until the cap holds (1.04).

        Locked lines are never deleted and do not count.  Returns
        the list of removed lines, oldest first.
        """
        removed = []
        cap = getattr(self, "max_lines", DEFAULT_LINES_MAX)
        while self._unlocked_count() > cap:
            idx = next(i for i, l in enumerate(self.lines)
                       if not l.get("locked")
                       and str(l.get("text", "")).strip())
            removed.append(self.lines.pop(idx))
        if removed:
            self._reset_bag()
        return removed

    def add(self, raw):
        line = self._normalize(raw)
        if not line:
            return None
        if any(l["text"] == line["text"] for l in self.lines):
            return None  # duplicate
        self.lines.append(line)
        _repair_duplicate_ids(self.lines)
        self._trim_to_cap()
        self._reset_bag()
        return line

    def add_blank(self):
        """Append a blank editor row with its own stable ID.

        Blank rows are never eligible for display (see
        line_eligible) and normalize_line drops them on load, so an
        unfinished row does not survive a restart; keeping it in
        memory lets the editor finish the row it just created.
        """
        line = {"id": new_line_id(l["id"] for l in self.lines),
                "text": "", "category": "base", "emotion": "neutral",
                "scene": "any", "conditions": [], "scope": "public",
                "locked": False, "enabled": True}
        self.lines.append(line)
        return line

    def update(self, lid, raw):
        for i, l in enumerate(self.lines):
            if l["id"] == lid:
                if l["locked"]:
                    return False
                merged = {**l, **raw, "id": lid}
                # Gate fields must not leak across an edit: without
                # this, turning a morning line into base would merge
                # the old scene back in and normalize_line would
                # faithfully restore the morning gate.  Whichever of
                # conditions / scene the caller sent decides; a bare
                # category change starts from no conditions.
                if "conditions" in raw and "scene" not in raw:
                    merged["scene"] = "any"
                elif "scene" in raw and "conditions" not in raw:
                    merged["conditions"] = []
                elif (raw.get("category", l["category"]) != l["category"]
                        and "conditions" not in raw
                        and "scene" not in raw):
                    merged["conditions"], merged["scene"] = [], "any"
                new = self._normalize(merged)
                if not new:
                    return False
                new["locked"] = l["locked"]
                self.lines[i] = new
                # Filling a blank editor row can push the store over
                # the cap; trim oldest unlocked like add/import do.
                self._trim_to_cap()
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
                        "trimmed": 0, "already_seen": True}
            self.seen_hashes.append(source_hash)
        """Import with lock protection. Returns report dict."""
        incoming = [l for l in (self._normalize(x)
                                for x in raw_list) if l]
        locked_texts = {l["text"] for l in self.lines if l["locked"]}
        report = {"added": 0, "skipped_duplicate": 0,
                  "skipped_locked": 0, "removed": 0, "invalid":
                  len(raw_list) - len(incoming), "trimmed": 0}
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
        _repair_duplicate_ids(self.lines)
        report["trimmed"] = len(self._trim_to_cap())
        self._reset_bag()
        return report

    def pick(self, context=None, rng=None):
        """Pick one eligible line from the shuffle bag, or None.

        ``context`` is a line_context() dict.  Two older call shapes
        still work:

        - None: the context right now, with no weather data and the
          app assumed idle (no long_idle, since nothing says how
          long it has been idle).
        - A scene string, as pre-1.03 callers passed: that scene,
          plus the current season (the clock knows it either way),
          but no weather and no state -- a caller that only told us
          the scene has not told us it is raining or that the app is
          idle, so weather/state lines stay out rather than being
          guessed at.  An unknown scene counts as "any".

        The gate is applied at pick time and there is no fallback:
        when nothing is eligible this returns None instead of showing
        a line whose condition does not hold.  (Pre-1.03 pick fell
        back to any enabled line; that is the behaviour 1.03 drops,
        so callers must handle None.)  Bag entries that are stale or
        no longer eligible are discarded.  Lines that have just
        become eligible join the current bag at random positions,
        so a rain or thinking line need not wait for a refill; the
        bag refills from the current pool when none of it is left.
        """
        if context is None:
            context = line_context()
        elif isinstance(context, str):
            context = {"scene": context if context in SCENES else "any",
                       "season": current_season(),
                       "weather": set(), "states": set()}
        elif not isinstance(context, dict):
            raise TypeError(
                "pick context must be a line_context() dict, a scene "
                f"string, or None, not {type(context).__name__}")
        rng = random if rng is None else rng
        pool = [l for l in self.lines if line_eligible(l, context)]
        if not pool:
            return None
        by_id = {l["id"]: l for l in pool}
        # Prune before deciding the bag is empty: a bag holding only
        # lines that just stopped being eligible (the rain cleared)
        # must refill from today's pool, not come back empty.
        self._bag = [lid for lid in self._bag if lid in by_id]
        if not self._bag:
            self._bag = [l["id"] for l in pool]
            self._bag_cycle = set(self._bag)
            rng.shuffle(self._bag)
            if len(self._bag) > 1 and self._bag[-1] == self._last_id:
                self._bag[-1], self._bag[0] = self._bag[0], self._bag[-1]
        else:
            # A line whose condition has just started holding (rain,
            # thinking, long_idle) joins this cycle now.  Lines
            # already shown in the cycle stay out until the refill,
            # even if they stopped and started being eligible.
            self._bag_cycle.update(self._bag)
            newly = [l["id"] for l in pool
                     if l["id"] not in self._bag_cycle]
            rng.shuffle(newly)
            for lid in newly:
                self._bag.insert(rng.randrange(len(self._bag) + 1), lid)
                self._bag_cycle.add(lid)
        self._last_id = self._bag.pop()
        return by_id[self._last_id]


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


def current_season(now=None):
    """Season for an epoch time (default: now), by local month.

    Spring Mar-May, summer Jun-Aug, autumn Sep-Nov, winter Dec-Feb.
    """
    month = time.localtime(now).tm_mon
    if 3 <= month <= 5:
        return "spring"
    if 6 <= month <= 8:
        return "summer"
    if 9 <= month <= 11:
        return "autumn"
    return "winter"


# Open-Meteo weather_code -> gate condition.  Covers every code in
# WEATHER_CODES below, plus the standard snow codes it does not label
# (77 snow grains, 85/86 snow showers).  Freezing drizzle/rain
# (56/57/66/67) is deliberately unmapped: it is in neither the frozen
# 1.03 table nor WEATHER_CODES, so such a day gates on temperature
# only.
_WEATHER_CODE_CONDITIONS = {
    **{code: "clear" for code in (0, 1)},
    **{code: "cloudy" for code in (2, 3)},
    **{code: "fog" for code in (45, 48)},
    **{code: "rain" for code in (51, 53, 55, 61, 63, 65, 80, 81, 82)},
    **{code: "snow" for code in (71, 73, 75, 77, 85, 86)},
    **{code: "thunder" for code in (95, 96, 99)},
}
HOT_TEMP = 30.0
COLD_TEMP = 5.0


def _is_number(value):
    return (isinstance(value, (int, float))
            and not isinstance(value, bool) and math.isfinite(value))


def weather_conditions(data):
    """Gate conditions for a fetch_weather() dict, as a set.

    The weather code gives at most one of clear/cloudy/fog/rain/
    snow/thunder; temperature adds "hot" (>= 30) or "cold" (<= 5)
    on top, so a hot clear day is {"clear", "hot"}.  Missing or
    unusable data yields an empty set, which keeps every weather
    line out of the pool instead of guessing.  The two fields are
    judged separately, so an unknown code still lets a real
    temperature count.
    """
    if not isinstance(data, dict):
        return set()
    conditions = set()
    code = data.get("code")
    if _is_number(code) and code in _WEATHER_CODE_CONDITIONS:
        conditions.add(_WEATHER_CODE_CONDITIONS[code])
    temp = data.get("temp")
    if _is_number(temp):
        if temp >= HOT_TEMP:
            conditions.add("hot")
        elif temp <= COLD_TEMP:
            conditions.add("cold")
    return conditions


def line_context(now=None, weather=None, state="idle", state_since=None,
                 mode=None):
    """What holds right now, for line_eligible() / LinesStore.pick().

    ``now`` and ``state_since`` are epoch seconds (time.time()), the
    same convention as current_scene(); ``weather`` is a
    fetch_weather() dict or None.  ``mode`` is the configured
    one-liner mode, normalized through lines_mode(); leaving it out
    gives mode=None and no scope gate.  Returns:

        {"scene": str, "season": str, "weather": set,
         "states": set, "state": str or None, "mode": str or None}

    "states" is a set because long_idle does not replace idle: idle
    continuously for LONG_IDLE_SECONDS or more gives
    {"idle", "long_idle"}, so plain idle lines stay in the pool.
    Without a usable ``state_since`` long_idle is never claimed, and
    an unknown state gives an empty set rather than pretending to be
    idle.  Passing state="long_idle" directly is accepted and means
    idle plus long_idle.

    The scene is current_scene() unchanged, so "weekend" is still
    only weekend daytime -- a Saturday morning is "morning".
    """
    if now is None:
        now = time.time()
    if state == "long_idle":
        state, states = "idle", {"idle", "long_idle"}
    elif state in STATES:
        states = {state}
        if (state == "idle" and _is_number(state_since)
                and now - state_since >= LONG_IDLE_SECONDS):
            states.add("long_idle")
    else:
        state, states = None, set()
    return {"scene": current_scene(now),
            "season": current_season(now),
            "weather": weather_conditions(weather),
            "states": states,
            "state": state,
            "mode": (lines_mode({"lines_mode": mode})
                     if mode is not None else None)}


def line_eligible(line, context):
    """True when a normalized line may be shown in this context.

    ``enabled`` is part of the answer: a disabled line is never
    eligible, so pick() and any UI preview agree.  (A missing
    ``enabled`` counts as enabled, as in normalize_line.)  Base lines
    always pass; every other category needs at least one of its
    conditions to hold, so a context that says nothing about the
    weather keeps weather lines out.  Lines are expected normalized
    -- a non-base line with no conditions, or an unknown category,
    is simply never eligible rather than being repaired here.

    The context ``mode`` gates by ``scope``: mode "public" hides
    scope "private" lines and mode "private" hides scope "public"
    lines.  Scope "tips" (the shipped default tips) passes in every
    mode.  Mode "mix" or no mode applies no scope gate.
    """
    if (not isinstance(line, dict) or not line.get("enabled", True)
            or not str(line.get("text", "")).strip()):
        return False
    context = context if isinstance(context, dict) else {}
    mode = context.get("mode")
    if line.get("scope") != "tips":
        if mode == "public" and line.get("scope") == "private":
            return False
        if mode == "private" and line.get("scope") == "public":
            return False
    category = line.get("category", "base")
    if category == "base":
        return True
    conditions = line.get("conditions")
    if not isinstance(conditions, (list, tuple, set)):
        return False
    conditions = {c for c in conditions if isinstance(c, str)}
    if category == "time":
        return context.get("scene") in conditions
    if category == "season":
        return context.get("season") in conditions
    if category in ("weather", "state"):
        holding = context.get("weather" if category == "weather"
                              else "states")
        if isinstance(holding, str):
            holding = {holding}
        elif isinstance(holding, (list, tuple, set)):
            holding = {c for c in holding if isinstance(c, str)}
        else:
            holding = set()
        return bool(conditions & holding)
    return False


# ------------------------------------------------------- emotion scoring
NEGATIONS = ["ない", "ません", "じゃない", "ではない", "なく", "ぬ"]

# Trigger-word expressions (1.12).  A dictionary entry is usually a
# plain word, matched as a substring (which already behaves like
# *word*).  An entry may also be an expression:
#   terms joined by AND  (fullwidth ＆)  -- every term must appear
#   alternatives joined by OR  (fullwidth ｜) -- any one may appear
#   $avatar / $user macros               -- expanded from the
#     avatar name setting / the name registered in the dictionary
#     dialog ($avater is accepted as a spelling alias of $avatar)
# The operators are the fullwidth characters, inserted from the
# dialog's buttons: halfwidth & and | (and the word "and") stay
# literal word characters, so a word like Q&A registers as itself.
# An expression entry fires at most once (its weight once, the
# negation check on the tail after the last matched term); a plain
# word keeps the historical per-occurrence counting.  Script
# variants are distinct words (いく and イク do not mean the same
# thing, and katakana is often a deliberate choice), so there is
# no kana folding: bundle variants with OR (かわいい|カワイイ|可愛い).
# The extension's scorer mirrors this exactly.
_AND_SPLIT = re.compile(r"＆")
_OR_SPLIT = re.compile(r"｜")


def expand_trigger_macros(word, macros):
    """Expand $avatar / $user in a trigger entry.  An empty name
    expands to an empty term, which simply never matches."""
    if not macros or "$" not in word:
        return word
    for key in ("avatar", "user"):
        value = macros.get(key) or ""
        word = word.replace("$" + key, value)
        if key == "avatar":
            word = word.replace("$avater", value)
    return word


def _trigger_terms(word):
    """Split an entry into AND terms, each a list of OR
    alternatives (raw, macros not yet expanded).  Returns None
    for a plain single word.  A raw-empty term (a stray trailing
    "&", say) is dropped rather than silently disabling the
    entry; a term whose text expands to nothing (an unregistered
    $user, say) is kept and simply never matches."""
    parts = _AND_SPLIT.split(word)
    if len(parts) == 1 and not _OR_SPLIT.search(word):
        return None
    terms = []
    for part in parts:
        alternatives = [a.strip() for a in _OR_SPLIT.split(part)]
        alternatives = [a for a in alternatives if a]
        if alternatives:
            terms.append(alternatives)
    return terms


def format_trigger_display(word, and_word="かつ", or_word="または"):
    """Pretty-print a trigger entry for display: OR alternatives
    group first (the opposite of the IT convention), shown in
    parentheses when a term has several, and terms join with the
    AND word -- "$avatar ＆ かわいい｜可愛い" becomes
    "$avatar かつ （かわいい または 可愛い）".  Display only; the
    stored form never changes."""
    terms = _trigger_terms(word)
    if terms is None:
        return word
    parts = []
    for alternatives in terms:
        if len(alternatives) == 1:
            parts.append(alternatives[0])
        else:
            parts.append("（{}）".format(
                (" " + or_word + " ").join(alternatives)))
    return (" " + and_word + " ").join(parts)


# Match options (1.12).  Three toggles decide how an entry is
# matched: case sensitivity, exact (standalone-token) vs substring
# matching, and katakana/hiragana folding.  The global defaults
# live in the app config ("dictionary_match", edited from the
# dictionary dialog) so anything else can share them; a word may
# override any of them in the user dictionary.  The defaults
# preserve the historical behaviour exactly.
MATCH_SETTING_DEFAULTS = {"case_sensitive": True, "exact": False,
                          "kana_fold": False}


def dictionary_match_setting(cfg):
    """The validated global match options stored in the config."""
    stored = (cfg or {}).get("dictionary_match", {})
    if not isinstance(stored, dict):
        stored = {}
    return {key: bool(stored.get(key, default))
            for key, default in MATCH_SETTING_DEFAULTS.items()}


def effective_match_options(settings, overrides, word):
    """Global options with a word's own overrides applied."""
    options = dict(MATCH_SETTING_DEFAULTS)
    if isinstance(settings, dict):
        for key in options:
            if key in settings:
                options[key] = bool(settings[key])
    if isinstance(overrides, dict):
        own = overrides.get(word)
        if isinstance(own, dict):
            for key in options:
                if key in own:
                    options[key] = bool(own[key])
    return options


def fold_kana(text):
    """Fold katakana (ァ–ヶ) to hiragana; everything else passes
    through, including the long-vowel mark."""
    return "".join(
        chr(ord(c) - 0x60) if 0x30A1 <= ord(c) <= 0x30F6 else c
        for c in text)


_BOUNDARY_CHARS = set(
    "、。・，,.．!！?？:：;；/／\\()（）[]［］{}｛｝<>＜＞"
    "\"'“”‘’«»~〜…‥-―ー＝=+*&%#@")


def _bounded_find(text, needle):
    """Yield start indices where needle occurs as a standalone
    token: bounded by whitespace, punctuation or the string
    edges."""
    start = 0
    while True:
        idx = text.find(needle, start)
        if idx == -1:
            return
        end = idx + len(needle)
        before_ok = idx == 0 or text[idx - 1].isspace() \
            or text[idx - 1] in _BOUNDARY_CHARS
        after_ok = end == len(text) or text[end].isspace() \
            or text[end] in _BOUNDARY_CHARS
        if before_ok and after_ok:
            yield idx
        start = idx + 1


def _find_hits(text, needle, exact):
    if exact:
        yield from _bounded_find(text, needle)
        return
    start = 0
    while True:
        idx = text.find(needle, start)
        if idx == -1:
            return
        yield idx
        start = idx + len(needle)


def _match_variant(text, options, cache):
    key = (options["case_sensitive"], options["kana_fold"])
    if key not in cache:
        variant = text
        if options["kana_fold"]:
            variant = fold_kana(variant)
        if not options["case_sensitive"]:
            variant = variant.lower()
        cache[key] = variant
    return cache[key]


def _match_needle(raw, options):
    needle = raw
    if options["kana_fold"]:
        needle = fold_kana(needle)
    if not options["case_sensitive"]:
        needle = needle.lower()
    return needle


def score_emotions(text, dictionary, macros=None, settings=None,
                   overrides=None):
    """Reference keyword scoring (the real one runs in YoMuse).

    dictionary: {emotion: {keyword: weight}} or {emotion: [keywords]}
    settings/overrides: match options (see MATCH_SETTING_DEFAULTS).
    Returns (emotion, intensity 0..1) or (None, 0.0).
    """
    if isinstance(dictionary, dict) and "emotions" in dictionary:
        dictionary = dictionary["emotions"]
    scores = {}
    variants = {}
    for emotion, words in dictionary.items():
        if not isinstance(words, (dict, list)):
            continue
        if isinstance(words, list):
            words = {w: 1.0 for w in words}
        total = 0.0
        for word, weight in words.items():
            options = effective_match_options(settings, overrides,
                                              word)
            variant = _match_variant(text, options, variants)
            terms = _trigger_terms(word)
            if terms is None:
                needle = _match_needle(
                    expand_trigger_macros(word, macros), options)
                if not needle:
                    continue
                for idx in _find_hits(variant, needle,
                                      options["exact"]):
                    tail = variant[idx + len(needle):
                                   idx + len(needle) + 8]
                    if any(n in tail for n in NEGATIONS):
                        total -= weight
                    else:
                        total += weight
                continue
            # Expression entry: fires once when every AND term has
            # at least one OR alternative present.
            last_end = -1
            for alternatives in terms:
                hit_end = None
                for alternative in alternatives:
                    needle = _match_needle(
                        expand_trigger_macros(alternative, macros),
                        options)
                    if not needle:
                        continue
                    for idx in _find_hits(variant, needle,
                                          options["exact"]):
                        hit_end = idx + len(needle)
                        break
                    if hit_end is not None:
                        break
                if hit_end is None:
                    last_end = -1
                    break
                last_end = max(last_end, hit_end)
            if last_end >= 0:
                tail = variant[last_end: last_end + 8]
                if any(n in tail for n in NEGATIONS):
                    total -= weight
                else:
                    total += weight
        if total > 0:
            scores[emotion] = total
    if not scores:
        return None, 0.0
    emotion = max(scores, key=scores.get)
    intensity = min(1.0, scores[emotion] / 3.0)
    return emotion, intensity


# ------------------------------------------- user dictionary (1.12)
# Word -> emotion assignments differ from person to person, so the
# shipped dictionary is only the base: each user's own registrations
# live in dictionary.user.json and are merged OVER the base at load.
# A user-registered word moves to the registered emotion (assignment
# semantics: it is removed from every other emotion), and a word on
# the user's "disabled" list is removed entirely.  The shipped file
# is never modified; deleting a registration restores base behaviour.

USER_DICTIONARY_FILENAME = "dictionary.user.json"


def user_dictionary_path():
    return HERE / USER_DICTIONARY_FILENAME


def dictionary_emotions(data):
    """The {emotion: {word: weight}} mapping of a dictionary
    document, accepting both the wrapped {"emotions": ...} shape
    and a bare mapping."""
    if isinstance(data, dict):
        inner = data.get("emotions")
        if isinstance(inner, dict):
            return inner
        return data
    return {}


def load_user_dictionary(path=None):
    """Normalised {"emotions": {...}, "disabled": [...]}; unknown
    emotions and malformed entries are dropped, never fatal."""
    data = load_json(path or user_dictionary_path(), {})
    emotions = {}
    if isinstance(data, dict):
        raw = data.get("emotions")
        if isinstance(raw, dict):
            for emotion, words in raw.items():
                if emotion not in ALL_EMOTIONS \
                        or not isinstance(words, dict):
                    continue
                clean = {}
                for word, weight in words.items():
                    if isinstance(word, str) and word \
                            and isinstance(weight, (int, float)):
                        clean[word] = float(weight)
                if clean:
                    emotions[emotion] = clean
    disabled = []
    if isinstance(data, dict) and isinstance(data.get("disabled"), list):
        disabled = [w for w in data["disabled"]
                    if isinstance(w, str) and w]
    user_name = ""
    if isinstance(data, dict) and isinstance(data.get("user_name"), str):
        user_name = data["user_name"]
    overrides = {}
    if isinstance(data, dict) and isinstance(data.get("overrides"), dict):
        for word, own in data["overrides"].items():
            if isinstance(word, str) and word and isinstance(own, dict):
                clean = {key: bool(own[key])
                         for key in MATCH_SETTING_DEFAULTS
                         if key in own}
                if clean:
                    overrides[word] = clean
    return {"emotions": emotions, "disabled": disabled,
            "user_name": user_name, "overrides": overrides}


def save_user_dictionary(user, path=None):
    save_json(path or user_dictionary_path(), {
        "emotions": user.get("emotions", {}),
        "disabled": user.get("disabled", []),
        "user_name": user.get("user_name", ""),
        "overrides": user.get("overrides", {}),
    })


USER_DICTIONARY_BACKUP_KEEP = 5


def user_dictionary_backup_paths(path=None):
    """Snapshot files of the user dictionary, newest first.
    Snapshots live next to the dictionary as
    dictionary.user.backup-YYYYMMDD-HHMMSS.json."""
    path = Path(path) if path else user_dictionary_path()
    found = []
    for candidate in path.parent.glob(
            path.stem + ".backup-*.json"):
        found.append(candidate)
    return sorted(found, reverse=True)


def snapshot_user_dictionary(path=None, keep=USER_DICTIONARY_BACKUP_KEEP,
                             now=None):
    """Save the current user dictionary state as a snapshot and
    rotate old ones (newest `keep` survive). The whole dictionary
    state lives in this one file, so a snapshot restores it
    exactly. Returns the snapshot path."""
    path = Path(path) if path else user_dictionary_path()
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(
        "{}.backup-{}.json".format(path.stem, stamp))
    counter = 2
    while backup.exists():
        backup = path.with_name(
            "{}.backup-{}-{}.json".format(path.stem, stamp, counter))
        counter += 1
    save_user_dictionary(load_user_dictionary(path), backup)
    backups = user_dictionary_backup_paths(path)
    for old in backups[max(keep, 0):]:
        try:
            old.unlink()
        except OSError:
            pass
    return backup


def restore_user_dictionary_backup(backup_path, path=None):
    """Replace the user dictionary with a snapshot's contents
    (full restore, not a merge). Returns the restored dictionary,
    or None when the snapshot is unreadable."""
    backup_path = Path(backup_path)
    if not backup_path.exists():
        return None
    data = load_user_dictionary(backup_path)
    save_user_dictionary(data, path)
    return data


def user_dictionary_set_override(user, word, options):
    """Store a word's match-option overrides (only the keys in
    MATCH_SETTING_DEFAULTS are kept)."""
    clean = {key: bool(options[key])
             for key in MATCH_SETTING_DEFAULTS if key in options}
    overrides = user.setdefault("overrides", {})
    if clean:
        overrides[word] = clean
    else:
        overrides.pop(word, None)


def user_dictionary_clear_override(user, word):
    user.get("overrides", {}).pop(word, None)


def base_dictionary(dictionary_path=None):
    """The shipped-side dictionary: a dictionary.json placed next
    to the app replaces the bundled default entirely (the
    long-standing rule); otherwise dictionary.default.json."""
    path = Path(dictionary_path) if dictionary_path \
        else HERE / "dictionary.json"
    if path.exists():
        return load_json(path, {})
    return load_json(HERE / "dictionary.default.json", {})


def merged_dictionary(base, user):
    """Base dictionary with the user layer applied: disabled words
    removed everywhere, then each user word moved into its
    registered emotion with its registered weight."""
    merged = {}
    for emotion, words in dictionary_emotions(base).items():
        if isinstance(words, list):
            words = {w: 1.0 for w in words}
        if isinstance(words, dict):
            merged[emotion] = dict(words)
    user = user or {}
    disabled = set(user.get("disabled") or [])
    if disabled:
        for words in merged.values():
            for word in list(words):
                if word in disabled:
                    del words[word]
    for emotion, words in (user.get("emotions") or {}).items():
        for word, weight in (words or {}).items():
            for other in merged.values():
                other.pop(word, None)
            merged.setdefault(emotion, {})[word] = weight
    return {"emotions": merged}


def effective_dictionary(dictionary_path=None, user_path=None):
    """What the scorers actually use: base + user overrides."""
    return merged_dictionary(base_dictionary(dictionary_path),
                             load_user_dictionary(user_path))


def user_dictionary_set_word(user, word, emotion, weight):
    """Register (or move) a word to an emotion at a weight, in the
    user layer.  Also un-disables the word."""
    word = (word or "").strip()
    if not word or emotion not in ALL_EMOTIONS:
        return user
    for words in user["emotions"].values():
        words.pop(word, None)
    user["emotions"] = {e: w for e, w in user["emotions"].items() if w}
    user["emotions"].setdefault(emotion, {})[word] = float(weight)
    if word in user["disabled"]:
        user["disabled"].remove(word)
    return user


def user_dictionary_disable_word(user, word, base):
    """Delete a word for this user: drop any user registration,
    and when the base dictionary carries the word, record it as
    disabled so the base mapping stops applying too."""
    for words in user["emotions"].values():
        words.pop(word, None)
    user["emotions"] = {e: w for e, w in user["emotions"].items() if w}
    base_words = dictionary_emotions(base)
    if any(word in words for words in base_words.values()
           if isinstance(words, (dict, list))) \
            and word not in user["disabled"]:
        user["disabled"].append(word)
    return user


def user_dictionary_restore_word(user, word):
    """Undo a disable: the base mapping applies again."""
    if word in user["disabled"]:
        user["disabled"].remove(word)
    return user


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
        if (emotion not in ALL_EMOTIONS + STATE_IMAGE_STATES
                and not is_speaking_variant_key(emotion)):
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


def _emotion_id_list(cfg):
    """The emotion list baked into the posting prompts: the
    EFFECTIVE enabled set (enabled_emotions) — the standard five,
    the Extra master switch, and the per-emotion enable flags all
    applied.  What the prompt lists is exactly what the app can
    use, so enabling one more emotion changes the list (and the
    snapshot below notices)."""
    return " / ".join(enabled_emotions(cfg))


def _interval_text(schedule, language):
    value, unit = schedule["value"], schedule["unit"]
    if language == "ja":
        return f"{value}時間" if unit == "hours" else f"{value}日"
    if unit == "hours":
        return f"{value} hour" + ("s" if value != 1 else "")
    return f"{value} day" + ("s" if value != 1 else "")


def _lines_schema(language):
    if language == "ja":
        return """{
  "version": 1,
  "lines": [
    {"text": "ひとこと本文", "emotion": "neutral", "category": "base", "conditions": [], "scope": "public"},
    {"text": "朝のひとこと", "emotion": "smile", "category": "time", "conditions": ["morning"], "scope": "public"}
  ]
}"""
    return """{
  "version": 1,
  "lines": [
    {"text": "one-line message", "emotion": "neutral", "category": "base", "conditions": [], "scope": "public"},
    {"text": "a morning line", "emotion": "smile", "category": "time", "conditions": ["morning"], "scope": "public"}
  ]
}"""


def _category_rules(language):
    options = "; ".join(
        f"{cat}: {' / '.join(opts) if opts else '(none)'}"
        for cat, opts in CONDITION_OPTIONS.items())
    if language == "ja":
        return (f"- category は base / time / season / weather / state のいずれか。"
                f"conditions はカテゴリごとに次の値から選ぶ（複数可）: {options}。"
                f"base の conditions は空リストにしてください。\n"
                f"- 文面の大半は base にし、time / season / weather / state の"
                f"文面も少し混ぜてください。条件付きの文面は、その条件のときに"
                f"合う内容にしてください（例: weather/rain なら雨の日の文面）。\n"
                f"- scope は private / public のいずれか。"
                f"private はプライベートな場面だけで見せる文面、"
                f"public は誰が見てもよい一般的な文面"
                f"に付けてください。")
    return (f"- category must be one of: base / time / season / weather / state. "
            f"Pick conditions from the values for that category (multiple allowed): {options}. "
            f"Use an empty list for base.\n"
            f"- Make most lines base, and mix in some time / season / weather / state lines. "
            f"A conditioned line's text must fit its condition (e.g. weather/rain is a rainy-day line).\n"
            f"- scope must be one of: private / public. Use private "
            f"for lines only suited to private contexts, and public for "
            f"generic lines anyone could see.")


def _mode_rule(cfg, language):
    mode = lines_mode(cfg)
    if language == "ja":
        if mode == "private":
            return ("- プライベートモード: すべての行に scope として "
                    "\"private\" を付けてください。アバターの持ち主への"
                    "呼びかけや、持ち主との関係性を感じさせる文面（好意を"
                    "伝える文面など）を含めてかまいません。ただし住所・"
                    "予定など具体的な個人情報は入れないでください。")
        if mode == "mix":
            return ("- ミックスモード: 各行の内容に応じて scope を付けて"
                    "ください。持ち主への呼び名、持ち主との関係性、好意を"
                    "伝える内容は \"private\"、誰が見てもよい一般的な内容は "
                    "\"public\" とし、半々を目安に混ぜてください。具体的な"
                    "個人情報は入れないでください。")
        return ("- パブリックモード: すべての行に scope として "
                "\"public\" を付けてください。個人的な内容は入れず、"
                "誰が見てもよい一般的な挨拶や季節の文面にしてください。"
                "名前・住所・予定などの個人情報は入れないでください。")
    if mode == "private":
        return ("- Private mode: set \"scope\" to \"private\" on every "
                "line. Lines may address the avatar's owner and reflect "
                "the relationship with the owner (including affectionate "
                "lines). Still do not include concrete personal details "
                "such as addresses or schedules.")
    if mode == "mix":
        return ("- Mix mode: tag each line with \"scope\" according to "
                "its content. Use \"private\" for content involving the "
                "owner's call-name, the relationship with the owner, or "
                "affection; use \"public\" for generic content anyone "
                "could see. Mix them roughly half and half. Do not "
                "include concrete personal details.")
    return ("- Public mode: set \"scope\" to \"public\" on every line. "
            "Keep lines generic -- greetings and seasonal messages "
            "anyone could see. Do not include personal information "
            "(names, addresses, schedule details).")


def definition_prompt(cfg):
    schedule = lines_schedule(cfg)
    language = _prompt_language(cfg)
    interval = _interval_text(schedule, language)
    post_time = lines_post_time(cfg)
    count = schedule["count"]
    emotions = _emotion_id_list(cfg)
    if language != "ja":
        every = (f"every day at {post_time}" if post_time
                 else f"every {interval}")
        return f"""This chat is for YoMuse Home (an avatar display app).
Please regularly create and post one-line messages for the avatar "{cfg['avatar_name']}".

Important: post the one-liners directly as chat text in this chat. Do not create a file, attachment, download link, or document; the app can only read the chat text.

What to do:
1. First, post one test message now.
2. After that, post in the same format as a recurring task {every}.

Post format (the post itself must contain only this; a JSON code block is fine):
Line 1: [[YOMUSE-HOME-LINES v1]]
From line 2: JSON with this schema

{_lines_schema(language)}

Rules:
- {count} lines each time, in {LANGUAGE_NAMES[language]}, about 40 characters or fewer each.
- emotion must be one of: {emotions}
{_category_rules(language)}
{_mode_rule(cfg, language)}
- Check the recent posts in this chat and avoid repeating them; do not duplicate a line within the same post.
- Any confirmation that the recurring task was registered may be sent as a separate message; only the posts themselves must follow the format above."""
    span = (f"毎日{post_time}に" if post_time
            else f"{interval}ごとに")
    return f"""これは YoMuse Home（アバター表示アプリ）連携用のチャットです。
アバター「{cfg['avatar_name']}」のひとことメッセージを定期的に作って投稿してください。

重要: ひとことは、このチャットへの直接の文章投稿でのみ受け付けます。ファイル・添付・ダウンロードリンク・ドキュメントは作らないでください（アプリ側はチャット本文しか読めません）。

■ やってほしいこと
1. まず今すぐ、動作確認用のテスト投稿を1回してください。
2. その後は{span}定期タスクとして、同じ形式で投稿してください。

■ 投稿形式（投稿本文はこれだけにしてください。JSONはコードブロックでかまいません）
1行目: [[YOMUSE-HOME-LINES v1]]
2行目以降: 下記スキーマのJSON

{_lines_schema(language)}

■ ルール
- 1回に{count}件。日本語で、1件は40文字以内を目安に。
- emotion は次のいずれか: {emotions}
{_category_rules(language)}
{_mode_rule(cfg, language)}
- このチャットの直近の投稿を確認し、同じ文面の繰り返しを避けてください。同じ投稿の中での重複も禁止です。
- 定期タスクの登録確認などの連絡は、投稿とは別のメッセージでかまいません。形式を守る必要があるのは投稿本文だけです。"""


def change_prompt(cfg):
    schedule = lines_schedule(cfg)
    language = _prompt_language(cfg)
    interval = _interval_text(schedule, language)
    post_time = lines_post_time(cfg)
    count = schedule["count"]
    emotions = _emotion_id_list(cfg)
    if language != "ja":
        every = (f"every day at {post_time}" if post_time
                 else f"every {interval}")
        return f"""Please change the recurring YoMuse Home posts.
Frequency: {every} / Count: {count} lines each time / Mode: {lines_mode(cfg)}
Keep the same post format and rules (JSON lines with text / emotion / category / conditions / scope, posted directly as chat text).
- emotion must be one of: {emotions}
{_mode_rule(cfg, language)}
After changing it, post one test message."""
    span = (f"毎日{post_time}" if post_time
            else f"{interval}ごと")
    return f"""YoMuse Home 連携の定期投稿を変更してください。
頻度: {span} / 件数: 1回に{count}件 / モード: {lines_mode(cfg)}
投稿形式とルールは今まで通りです（text / emotion / category / conditions / scope のJSONを、チャットへ直接投稿）。
- emotion は次のいずれか: {emotions}
{_mode_rule(cfg, language)}
変更が終わったらテスト投稿を1回してください。"""


def stop_prompt(cfg=None):
    if _prompt_language(cfg or {}) != "ja":
        return """Please stop the recurring YoMuse Home posts.
Delete the recurring task set up in this chat."""
    return """YoMuse Home 連携の定期投稿を停止してください。
このチャットで設定した定期タスクを削除してください。"""


def download_prompt(cfg):
    schedule = lines_schedule(cfg)
    language = _prompt_language(cfg)
    count = schedule["count"]
    emotions = _emotion_id_list(cfg)
    if language != "ja":
        return f"""Please create {count} one-line messages for the avatar "{cfg['avatar_name']}"
and make them available as a downloadable JSON file (lines.json).

Format:
{_lines_schema(language)}

- In {LANGUAGE_NAMES[language]}, about 40 characters or fewer each.
- emotion must be one of: {emotions}
{_category_rules(language)}
{_mode_rule(cfg, language)}
- Do not duplicate lines within the file."""
    return f"""アバター「{cfg['avatar_name']}」のひとことメッセージを{count}件作って、
JSONファイル（lines.json）としてダウンロードできるようにしてください。

形式:
{_lines_schema(language)}

- 日本語で、1件は40文字以内を目安に。
- emotion は次のいずれか: {emotions}
{_category_rules(language)}
{_mode_rule(cfg, language)}
- ファイル内での文面の重複は禁止です。"""


def initial_lines_prompt(cfg):
    language = _prompt_language(cfg)
    name = cfg.get("avatar_name") or ("アバター" if language == "ja" else "Avatar")
    emotions = _emotion_id_list(cfg)
    if language != "ja":
        return f"""This is the initial one-line setup for a YoMuse Home avatar.
Please create 20 one-line messages to display on the gadget for the avatar "{name}" now.
Post them directly as chat text (no files or attachments). Do not add explanations or numbering; output only in this format:

[[YOMUSE-HOME-LINES v1]]
```json
{_lines_schema(language)}
```
[[/YOMUSE-HOME-LINES]]

Rules:
- In {LANGUAGE_NAMES[language]}, 40 characters or fewer each.
- emotion must be one of: {emotions}
{_category_rules(language)}
{_mode_rule(cfg, language)}"""
    return f"""YoMuse Homeのアバター用ひとこと初期登録です。
今すぐ、アバター「{name}」のガジェットに表示するひとことを20件作ってください。
このチャットへの直接の文章投稿で出してください（ファイル・添付は不可）。説明や番号は付けず、次の形式だけで出力してください。

[[YOMUSE-HOME-LINES v1]]
```json
{_lines_schema(language)}
```
[[/YOMUSE-HOME-LINES]]

■ ルール
- 1件40文字以内を目安に。
- emotion は次のいずれか: {emotions}
{_category_rules(language)}
{_mode_rule(cfg, language)}"""


def parse_initial_lines(raw):
    """Tolerantly extract one-liners from a Muse reply.

    Accepts the marker format, JSON, code fences, numbering, bullets,
    and plain one-per-line text.  The JSON form (1.04) returns full
    line dicts so category/conditions/emotion survive registration;
    the plain-text forms return de-duplicated text strings, as
    before.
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
            entries = []
            seen = set()
            for item in raw_lines:
                if isinstance(item, dict):
                    value = str(item.get("text") or "").strip()
                    if value and value not in seen:
                        seen.add(value)
                        entry = dict(item)
                        entry["text"] = value[:200]
                        entries.append(entry)
                else:
                    value = str(item or "").strip()
                    if value and value not in seen:
                        seen.add(value)
                        entries.append(value[:200])
            if entries:
                return entries[:100]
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
    schedule = lines_schedule(cfg)
    return {"lines_interval_value": schedule["value"],
            "lines_interval_unit": schedule["unit"],
            "lines_count": schedule["count"],
            "lines_post_time": lines_post_time(cfg),
            "lines_mode": lines_mode(cfg),
            "avatar_name": cfg.get("avatar_name"),
            "extra_enabled": bool(cfg.get("extra_enabled")),
            # The effective enabled emotion set baked into the
            # prompt's emotion list (1.10).  Older snapshots do not
            # have this key; the comparisons below only look at the
            # keys a snapshot actually carries, so they stay sane.
            "emotions": enabled_emotions(cfg)}


def prompt_mismatch(cfg):
    snap = cfg.get("lines_prompt_generated_with")
    if not snap:
        return False
    current = prompt_snapshot(cfg)
    # Compare key by key over the keys the snapshot carries: a
    # snapshot recorded before a key existed must not mismatch
    # forever just because the key is missing from it.
    return any(key in current and snap[key] != current[key]
               for key in snap)


def prompt_emotion_mismatch(cfg):
    """True when the emotion set recorded at prompt-issue time differs
    from the current effective set.  The prompt's emotion list is
    baked in at issue time, so the posting chat keeps using the old
    set until it is re-registered with the change prompt.

    Snapshots recorded with the effective set (1.10+) compare sets,
    so enabling or disabling a single emotion (Extra master switch
    or one emotion_enabled flag) is a difference.  Older snapshots
    carry only the Extra master switch and compare that.  Snapshots
    with neither key (never recorded) do not count.
    """
    snap = cfg.get("lines_prompt_generated_with")
    if not snap:
        return False
    if isinstance(snap.get("emotions"), list):
        return set(snap["emotions"]) != set(enabled_emotions(cfg))
    if "extra_enabled" in snap:
        return bool(snap["extra_enabled"]) != bool(cfg.get("extra_enabled"))
    return False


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
    # Speaking variants (1.12): image/<emotion>_speaking/ alongside.
    for emotion in EMOTIONS + (EXTRA_EMOTIONS if extra_enabled else []):
        image_dir(speaking_variant_key(emotion)).mkdir(
            parents=True, exist_ok=True)


SPEAKING_VARIANT_SUFFIX = "_speaking"


def speaking_variant_key(emotion):
    """Storage key of an emotion's speaking-variant image set
    (1.12): the images shown for that emotion while read-aloud is
    running, stored exactly like a slot of its own
    (image/<emotion>_speaking/ + emotion_images[<emotion>_speaking])."""
    return f"{emotion}{SPEAKING_VARIANT_SUFFIX}"


def is_speaking_variant_key(key):
    return (isinstance(key, str)
            and key.endswith(SPEAKING_VARIANT_SUFFIX)
            and key[:-len(SPEAKING_VARIANT_SUFFIX)] in ALL_EMOTIONS)


def slot_base_emotion(key):
    """The emotion a storage key belongs to: a speaking variant
    resolves to its emotion; any other key is itself."""
    if is_speaking_variant_key(key):
        return key[:-len(SPEAKING_VARIANT_SUFFIX)]
    return key


def resolve_speaking_slot(cfg, emotion):
    """Which image set speaks for ``emotion`` (1.12).

    Fallback chain: the emotion's own speaking variant, then the
    common "speaking" slot (the pre-1.12 behaviour, so existing
    registrations keep working untouched), then the emotion's
    normal images.  Returns (slot_key, paths); (None, []) when no
    set has images, leaving the caller's neutral/icon fallback."""
    if emotion not in ALL_EMOTIONS:
        emotion = "neutral"
    for key in (speaking_variant_key(emotion), "speaking", emotion):
        paths = emotion_image_paths(cfg, key)
        if paths:
            return key, paths
    return None, []


def image_slot_list(cfg):
    """Ordered image slots for the settings image tab: the standard
    face, thinking, then every emotion in scope (Extra included
    only when enabled), and the common speaking slot last — since
    1.12 it is the shared fallback for every emotion's speaking
    variant, a global position rather than one slot among the
    emotions."""
    emotions = EMOTIONS + (EXTRA_EMOTIONS if (cfg or {}).get(
        "extra_enabled") else [])
    return (["neutral", "thinking"]
            + [e for e in emotions if e != "neutral"]
            + ["speaking"])


STATE_IMAGE_FORMS = ("auto", "still", "animation")


def state_image_form(cfg, state):
    """Display form of an image slot: "auto" (the default — decided
    per image: stills get the motion effects, animations play
    as-is), "still" （静止画用効果 — force the motion treatment) or
    "animation" （アニメーション用効果 — force play-as-is).

    A legacy state_image_flow bool is honoured when no form is
    recorded for the slot: True -> "animation", False -> "auto",
    matching the load_config migration."""
    cfg = cfg or {}
    # A speaking variant shares its emotion's form setting (1.12:
    # one form per emotion, not per variant).
    state = slot_base_emotion(state)
    form = ((cfg.get("state_image_form") or {}).get(state))
    if form in STATE_IMAGE_FORMS:
        return form
    legacy = ((cfg.get("state_image_flow") or {}).get(state))
    if legacy is not None:
        return "animation" if legacy else "auto"
    return "auto"


def pick_state_image(paths, current):
    """Pick a state slot's next image from ``paths``.

    Always a random re-pick, excluding ``current`` when there is a
    choice, so consecutive cycles visibly differ.  A single registered
    image simply loops.  (A legacy ``state_image_rotation`` value in an
    old config is ignored: rotation is no longer configurable.)"""
    if not paths:
        return None
    if len(paths) == 1:
        return paths[0]
    choices = [p for p in paths if p != current] or list(paths)
    return random.choice(choices)


# Speaking-slot still switching (1.11): an animated image re-picks
# at its loop wrap, but a still has no loop, so before 1.11 a still
# picked in the speaking slot stayed until speaking ended.  A still
# now re-picks on a timer whose interval is drawn at random from
# this range each time a still is shown — no user setting (J:
# fine-grained settings are worse than a sensible randomised
# range).  The range is grounded in a typical read-aloud turn
# (roughly 30 s to 2 min): an average of ~15 s gives one to a few
# switches per turn without feeling like a slideshow.
SPEAKING_STILL_SWITCH_MIN_S = 10.0
SPEAKING_STILL_SWITCH_MAX_S = 20.0


def speaking_still_delay_s():
    """Seconds until the speaking slot's still image re-picks."""
    return random.uniform(SPEAKING_STILL_SWITCH_MIN_S,
                          SPEAKING_STILL_SWITCH_MAX_S)


def image_path_is_animated(path):
    """Whether a path names an animated-image format (GIF/WebP).

    The extension-level proxy the face canvas also applies before
    opening a QMovie.  A single-frame file in one of these formats
    still reports True; that is harmless for the switch decision,
    because a crossfade between stills is the normal face-change
    look anyway."""
    if not path:
        return False
    return str(path).lower().endswith((".gif", ".webp"))


def state_slot_switch_instant(form, next_path):
    """Whether switching a state slot's image must be instant.

    A switch that will play under the animation treatment — the
    form forces it (「アニメーション用効果」), or 「自動」 meets
    an animated image — fades (see state_slot_switch_mode).  Under
    the still treatment (「静止画用効果」, or 「自動」 meeting a
    still) the switch degrades to instant, as state-slot switches
    always were before the crossfade fix."""
    if form == "animation":
        return False
    if form == "still":
        return True
    return not image_path_is_animated(next_path)


def state_slot_switch_mode(form, next_path):
    """How a state slot's image switch plays: "fade" or "instant".

    "fade" is the slot's DEDICATED crossfade (round-3 #22): a
    plain 500 ms alpha blend between the outgoing and incoming
    animations, run by the canvas's fade overlay — never the
    configured general transition effect (切替エフェクト) or its
    duration, which belong to face/emotion changes.  Routing the
    round-2 fix through the general transition machinery made the
    speaking slot wipe/zoom/grid whenever the user had those
    effects enabled, which is exactly what J reported.  At a loop
    wrap the same fade carries the slot to its next pick — the
    same image (the fade then hides the loop seam) or a different
    one (a switch) — one mechanism for both cases."""
    return "instant" if state_slot_switch_instant(form, next_path) \
        else "fade"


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


def engine_for_health_port(health_port):
    """Voice-engine key whose health-check port matches, or None."""
    if isinstance(health_port, bool):
        return None
    try:
        port = int(health_port)
    except (TypeError, ValueError):
        return None
    for engine, info in VOICE_ENGINES.items():
        if info.get("port") == port:
            return engine
    return None


def sync_engine_registry_entry(registry, app, deleted=False):
    """Reflect one simultaneous-launch app entry in an engine registry.

    ``registry`` is the cfg voice.engines mapping.  An app whose
    health port belongs to an engine represents that engine's
    simultaneous-launch registration: editing it copies path and
    close_on_exit (and marks it registered, so the edit survives the
    voice-side save logic), while deleting it clears register.
    Non-engine entries do nothing.  Returns the engine key or None.
    """
    engine = engine_for_health_port((app or {}).get("health_port"))
    if engine is None:
        return None
    entry = registry.setdefault(engine, {})
    if deleted:
        entry["register"] = False
    else:
        entry["path"] = (app or {}).get("path", "")
        entry["close_on_exit"] = bool((app or {}).get("close_on_exit"))
        entry["register"] = True
    return engine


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
