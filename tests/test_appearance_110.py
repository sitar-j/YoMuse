"""1.10 appearance work: colour themes, custom fonts, the image
slot list behind the redesigned 感情と画像 tab, and the Windows
boot auto-start helpers.

The registry tests use a fake registry object and a patched
sys.platform — the real registry is never touched.
"""
import random
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import core  # noqa: E402


def _luminance(hex_color):
    rgb = [int(hex_color[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
    rgb = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
           for c in rgb]
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def _contrast(a, b):
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


class ThemeTests(unittest.TestCase):
    def test_every_theme_defines_every_role(self):
        for name, theme in core.THEMES.items():
            self.assertEqual(set(theme["colors"]), set(core.THEME_ROLES),
                             name)
            self.assertIn(theme["scheme"], ("dark", "light"), name)

    def test_preset_count_and_names(self):
        # Roughly ten presets per family (1.10 expansion).
        self.assertEqual(len(core.themes_in_family("dark")), 10)
        self.assertEqual(len(core.themes_in_family("light")), 10)
        for name in ("dark", "light", "neon", "pastel", "sunset",
                     "moon", "architecture", "catppuccin", "nord",
                     "spring", "summer", "autumn", "winter",
                     "aqua", "forest"):
            self.assertIn(name, core.THEMES)

    def test_every_theme_has_a_family_matching_its_scheme(self):
        for name, theme in core.THEMES.items():
            self.assertEqual(theme["family"], theme["scheme"], name)
            self.assertIn(theme["family"], core.THEME_FAMILIES, name)

    def test_dark_themes_are_tinted_not_pure_black(self):
        # Dark panels always carry a hue: never pure black, never
        # an untinted grey, on the main surfaces.
        for name in core.themes_in_family("dark"):
            colors = core.THEMES[name]["colors"]
            for role in ("bg", "surface", "face_bg"):
                value = colors[role]
                self.assertNotEqual(value, "#000000", (name, role))
                rgb = [int(value[i:i + 2], 16) for i in (1, 3, 5)]
                self.assertGreaterEqual(
                    max(rgb) - min(rgb), 4, (name, role, value))

    def test_resolve_theme_name(self):
        rng = random.Random(42)
        self.assertEqual(core.resolve_theme_name("neon"), "neon")
        self.assertEqual(
            core.resolve_theme_name("system", "light"), "light")
        self.assertEqual(
            core.resolve_theme_name("system", "dark"), "dark")
        self.assertEqual(
            core.resolve_theme_name("bogus", "light"), "light")
        for _ in range(30):
            self.assertIn(core.resolve_theme_name("random", rng=rng),
                          core.THEMES)
            self.assertIn(
                core.theme_family(
                    core.resolve_theme_name("random_light", rng=rng)),
                ("light",))
            self.assertIn(
                core.theme_family(
                    core.resolve_theme_name("random_dark", rng=rng)),
                ("dark",))

    def test_load_config_accepts_random_selections(self):
        for selection in ("random", "random_light", "random_dark",
                          "catppuccin"):
            with mock.patch.object(
                    core, "load_json",
                    return_value={"appearance": {"theme": selection}}):
                self.assertEqual(
                    core.load_config()["appearance"]["theme"], selection)

    def test_dark_light_match_the_pre_theme_palettes(self):
        # Existing users must see no change: the dark/light presets
        # reproduce the palettes theme_palette() used to hardcode.
        self.assertEqual(core.THEMES["dark"]["colors"]["bg"], "#101218")
        self.assertEqual(core.THEMES["dark"]["colors"]["accent"], "#7a6ff0")
        self.assertEqual(core.THEMES["dark"]["colors"]["card"],
                         "rgba(16,22,42,215)")
        self.assertEqual(core.THEMES["light"]["colors"]["bg"], "#f4f6fb")
        self.assertEqual(core.THEMES["light"]["colors"]["accent"], "#6558d3")
        self.assertEqual(core.THEMES["light"]["colors"]["card"],
                         "rgba(255,255,255,225)")

    def test_text_contrast_is_readable(self):
        for name, theme in core.THEMES.items():
            colors = theme["colors"]
            self.assertGreaterEqual(
                _contrast(colors["text"], colors["bg"]), 4.5, name)
            self.assertGreaterEqual(
                _contrast(colors["text"], colors["surface"]), 4.5, name)
            self.assertGreaterEqual(
                _contrast(colors["muted"], colors["bg"]), 3.0, name)

    def test_definition_returns_a_copy(self):
        palette = core.theme_definition("dark")
        palette["bg"] = "#000000"
        self.assertNotEqual(core.THEMES["dark"]["colors"]["bg"], "#000000")
        self.assertIsNone(core.theme_definition("nope"))
        self.assertEqual(core.theme_scheme("pastel"), "light")
        self.assertEqual(core.theme_scheme("neon"), "dark")

    def test_load_config_theme_validation(self):
        with mock.patch.object(core, "load_json",
                               return_value={"appearance":
                                             {"theme": "dark"}}):
            self.assertEqual(core.load_config()["appearance"]["theme"],
                             "dark")
        with mock.patch.object(core, "load_json",
                               return_value={"appearance":
                                             {"theme": "sunset"}}):
            self.assertEqual(core.load_config()["appearance"]["theme"],
                             "sunset")
        with mock.patch.object(core, "load_json",
                               return_value={"appearance":
                                             {"theme": "bogus"}}):
            self.assertEqual(core.load_config()["appearance"]["theme"],
                             "system")


class FontTests(unittest.TestCase):
    def test_normalize_drops_junk(self):
        self.assertIsNone(core.normalize_font_entry(None))
        self.assertIsNone(core.normalize_font_entry({"family": "  "}))
        self.assertIsNone(core.normalize_font_entry({"size": 9999}))
        entry = core.normalize_font_entry(
            {"family": " Meiryo ", "size": 14, "bold": True,
             "color": "#FF0000", "junk": 1})
        self.assertEqual(entry, {"family": "Meiryo", "size": 14.0,
                                 "bold": True, "color": "#ff0000"})

    def test_size_fallback_matches_scale_behaviour(self):
        # Unset: exactly the old round(base * scale).
        self.assertEqual(core.font_size_px(None, 21, 1.25), round(21 * 1.25))
        self.assertEqual(core.font_size_px({}, 64, 0.8), round(64 * 0.8))
        # Custom points win over the scale (96dpi conversion).
        self.assertEqual(core.font_size_px({"size": 18.0}, 21, 1.25), 24)

    def test_text_color_fallback(self):
        self.assertEqual(core.font_text_color(None, "#111111"), "#111111")
        self.assertEqual(
            core.font_text_color({"color": "#abcdef"}, "#111111"),
            "#abcdef")

    def test_gradient_defaults_unchanged(self):
        cfg = {"appearance": {}}
        self.assertEqual(core.logo_gradient_stops(cfg, "dark"),
                         core.LOGO_GRADIENT_DEFAULTS["dark"])
        self.assertEqual(core.logo_gradient_stops(cfg, "light"),
                         core.LOGO_GRADIENT_DEFAULTS["light"])

    def test_gradient_custom_ends_blend_the_middle(self):
        cfg = {"appearance": {"fonts": {"logo": {
            "gradient_start": "#000000", "gradient_end": "#ffffff"}}}}
        stops = core.logo_gradient_stops(cfg, "dark")
        self.assertEqual(stops[0], (0, 0, 0))
        self.assertEqual(stops[2], (255, 255, 255))
        self.assertEqual(stops[1], (128, 128, 128))

    def test_load_config_sanitizes_fonts(self):
        raw = {"appearance": {"fonts": {
            "message": {"family": "Yu Gothic", "size": 15,
                        "color": "not-a-color"},
            "bogus_target": {"family": "X"},
            "clock": {"size": "big"}}}}
        with mock.patch.object(core, "load_json", return_value=raw):
            fonts = core.load_config()["appearance"]["fonts"]
        self.assertEqual(fonts, {"message": {"family": "Yu Gothic",
                                             "size": 15.0}})


class ImageSlotListTests(unittest.TestCase):
    def test_without_extra(self):
        self.assertEqual(
            core.image_slot_list({}),
            ["neutral", "thinking", "speaking",
             "joy", "anger", "sadness", "smile"])

    def test_with_extra(self):
        slots = core.image_slot_list({"extra_enabled": True})
        self.assertEqual(slots[:3], ["neutral", "thinking", "speaking"])
        self.assertEqual(len(slots), 1 + 2 + len(core.EMOTIONS) - 1
                         + len(core.EXTRA_EMOTIONS))
        self.assertIn("amae", slots)
        self.assertEqual(len(slots), len(set(slots)))


class FakeKey:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeRegistry:
    HKEY_CURRENT_USER = "HKCU"
    REG_SZ = 1
    KEY_SET_VALUE = 0x2

    def __init__(self):
        self.values = {}

    def OpenKey(self, hive, path, reserved=0, access=0):
        return FakeKey()

    def CreateKey(self, hive, path):
        return FakeKey()

    def QueryValueEx(self, key, name):
        if name not in self.values:
            raise OSError("missing")
        return self.values[name], self.REG_SZ

    def SetValueEx(self, key, name, reserved, kind, value):
        self.values[name] = value

    def DeleteValue(self, key, name):
        if name not in self.values:
            raise OSError("missing")
        del self.values[name]


class AutostartTests(unittest.TestCase):
    def test_command_shapes(self):
        self.assertEqual(
            core.autostart_command(r"C:\Apps\YoMuse.exe", frozen=True),
            r'"C:\Apps\YoMuse.exe"')
        self.assertEqual(
            core.autostart_command(r"C:\Python\python.exe",
                                   r"C:\dev\app.py"),
            r'"C:\Python\python.exe" "C:\dev\app.py"')

    def test_entry_matches_our_executable(self):
        command = core.autostart_command(r"C:\Apps\YoMuse.exe", frozen=True)
        self.assertTrue(core.autostart_entry_matches(
            r'"C:\Apps\YoMuse.exe"', command))
        self.assertTrue(core.autostart_entry_matches(
            r"c:\apps\yomuse.exe", command))  # case / unquoted
        self.assertFalse(core.autostart_entry_matches(
            r'"C:\Apps\Other.exe"', command))
        self.assertFalse(core.autostart_entry_matches("", command))
        self.assertFalse(core.autostart_entry_matches(None, command))
        # A source-style entry pointing at our interpreter matches a
        # source-style command for the same interpreter.
        src = core.autostart_command(r"C:\Python\python.exe", r"D:\x\app.py")
        self.assertTrue(core.autostart_entry_matches(
            r'"C:\Python\python.exe" "D:\old\app.py"', src))

    def test_registry_roundtrip_with_fake(self):
        registry = FakeRegistry()
        command = core.autostart_command(r"C:\Apps\YoMuse.exe", frozen=True)
        with mock.patch.object(core.sys, "platform", "win32"):
            self.assertIsNone(core.autostart_read(registry))
            self.assertFalse(core.autostart_is_on(
                core.autostart_read(registry), command))
            self.assertTrue(core.autostart_write(command, registry))
            self.assertEqual(core.autostart_read(registry), command)
            self.assertTrue(core.autostart_is_on(
                core.autostart_read(registry), command))
            self.assertTrue(core.autostart_remove(registry))
            self.assertIsNone(core.autostart_read(registry))
            self.assertFalse(core.autostart_remove(registry))

    def test_off_windows_is_inert(self):
        registry = FakeRegistry()
        self.assertIsNone(core.autostart_read(registry))
        self.assertFalse(core.autostart_write("x", registry))
        self.assertFalse(core.autostart_remove(registry))
        self.assertEqual(registry.values, {})


class MonitorLaunchGateTests(unittest.TestCase):
    """#1: the monitor launch defers only while a chat capture is
    genuinely pending inside its deadline."""

    def test_no_capture_pending_launches(self):
        self.assertEqual(
            core.monitor_launch_decision(False, 0.0, 100.0), "launch")

    def test_pending_within_deadline_defers(self):
        self.assertEqual(
            core.monitor_launch_decision(True, 200.0, 100.0), "defer")

    def test_pending_past_deadline_launches(self):
        self.assertEqual(
            core.monitor_launch_decision(True, 200.0, 200.0), "launch")
        self.assertEqual(
            core.monitor_launch_decision(True, 200.0, 250.0), "launch")


class FrameStepColorTests(unittest.TestCase):
    """#9: discrete, clearly separated frame colours."""

    def test_stable_within_a_step_and_hex(self):
        first = core.frame_step_color("#7c5cff", "#4fd8e8", 0.1)
        self.assertEqual(first,
                         core.frame_step_color("#7c5cff", "#4fd8e8", 1.2))
        self.assertRegex(first, r"^#[0-9a-f]{6}$")

    def test_steps_differ(self):
        colors = {core.frame_step_color("#7c5cff", "#4fd8e8", t)
                  for t in (0.0, 1.3, 2.6, 3.9, 5.2, 6.5)}
        self.assertGreaterEqual(len(colors), 4)

    def test_cycle_repeats(self):
        self.assertEqual(core.frame_step_color("#7c5cff", "#4fd8e8", 0.0),
                         core.frame_step_color("#7c5cff", "#4fd8e8", 7.5))


class QtTranslationLocaleTests(unittest.TestCase):
    """#11: app language -> Qt translation locale."""

    def test_known_languages(self):
        self.assertEqual(core.qt_translation_locale("ja"), "ja_JP")
        self.assertEqual(core.qt_translation_locale("en"), "en_US")
        self.assertEqual(core.qt_translation_locale("zh-CN"), "zh_CN")
        self.assertEqual(core.qt_translation_locale("ko"), "ko_KR")

    def test_system_and_unknown_fall_back(self):
        self.assertEqual(
            core.qt_translation_locale("system", "de_DE"), "de_DE")
        self.assertEqual(
            core.qt_translation_locale("bogus", "fr_FR"), "fr_FR")
        self.assertEqual(core.qt_translation_locale("system"), "ja_JP")


class FontPipelineTests(unittest.TestCase):
    """#12 regression (core layer): a stored font entry keeps its
    family/size/style through load_config, and the size converts
    points -> pixels for the stylesheet."""

    def test_entry_round_trip_and_px(self):
        raw = {"appearance": {"fonts": {
            "clock": {"family": "Test Sans", "size": 24,
                      "bold": True, "italic": False},
            "logo": {"color": "#55ffff"}}}}
        with mock.patch.object(core, "load_json", return_value=raw):
            cfg = core.load_config()
        entry = core.custom_font(cfg, "clock")
        self.assertEqual(entry["family"], "Test Sans")
        self.assertEqual(core.font_size_px(entry, 64, 1.0), 32)
        # A colour-only entry must not invent a size.
        logo = core.custom_font(cfg, "logo")
        self.assertEqual(core.font_size_px(logo, 72, 1.0), 72)
        self.assertEqual(core.font_text_color(logo, "#ffffff"),
                         "#55ffff")


class FontPickerDataTests(unittest.TestCase):
    """Round-2 #20/#21: the app's own font picker replaced
    QFontDialog (confirmed picks never reached the settings on the
    target machine, and its writing system could not be
    preselected). These cover the picker's data decisions in core:
    which writing system a language picks from, the sample text,
    and the family-list filtering."""

    def test_writing_system_per_language(self):
        self.assertEqual(core.font_writing_system("ja"), "Japanese")
        self.assertEqual(core.font_writing_system("ko"), "Korean")
        self.assertEqual(core.font_writing_system("zh-CN"),
                         "SimplifiedChinese")
        self.assertEqual(core.font_writing_system("zh-TW"),
                         "TraditionalChinese")
        for code in ("en", "es", "fr", "de", "pt", "it", "", None):
            self.assertEqual(core.font_writing_system(code), "Latin",
                             code)

    def test_sample_text_for_every_app_language(self):
        import i18n
        for code in i18n.LANGUAGE_CODES:
            text = core.font_sample_text(code)
            self.assertTrue(text, code)
        self.assertEqual(core.font_sample_text("xx"),
                         core.font_sample_text("en"))

    def test_filtered_list_is_system_families_only(self):
        self.assertEqual(
            core.font_families_for_display(
                ["Arial", "Yu Gothic", "Meiryo"],
                ["Yu Gothic", "Meiryo"], False),
            ["Yu Gothic", "Meiryo"])

    def test_show_all_puts_system_families_first(self):
        self.assertEqual(
            core.font_families_for_display(
                ["Arial", "Yu Gothic", "Courier", "Meiryo"],
                ["Yu Gothic", "Meiryo"], True),
            ["Yu Gothic", "Meiryo", "Arial", "Courier"])

    def test_family_display_dedupes(self):
        self.assertEqual(
            core.font_families_for_display(
                ["Arial", "Arial"], ["Arial"], True), ["Arial"])
        self.assertEqual(
            core.font_families_for_display([], [], False), [])


class GenerationPromptTests(unittest.TestCase):
    """Round-2 #18: the 動画 generation request must ask for the
    finished animated WebP as the deliverable (an mp4 cannot be
    registered in 感情と画像）, not a video file the user would
    have to convert. The prompt is built in app.py's settings
    dialog, so this checks the source text and its EN translation
    rather than importing the GUI module."""

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent.parent
        cls.app_src = (root / "app.py").read_text(encoding="utf-8")
        cls.i18n_src = (root / "i18n.py").read_text(encoding="utf-8")

    def test_video_prompt_delivers_webp(self):
        self.assertIn("短い動画を生成し、ループ再生するアニメーション",
                      self.app_src)
        self.assertIn("WebPに変換してください", self.app_src)
        self.assertIn("変換したアニメーションWebPをファイルに保存し",
                      self.app_src)
        self.assertIn("そのまま登録します", self.app_src)

    def test_video_prompt_no_longer_delivers_a_video_file(self):
        self.assertNotIn("生成した動画はファイルに保存し",
                         self.app_src)

    def test_video_prompt_en_translation_follows(self):
        self.assertIn("convert it into a looping animated WebP",
                      self.i18n_src)
        self.assertIn("save the converted animated WebP as a file",
                      self.i18n_src)


if __name__ == "__main__":
    unittest.main()
