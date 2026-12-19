"""Focused tests for the 1.04 one-liner cap, prompts, profiles.

Stdlib unittest, no GUI and no network:

    python -m unittest discover -s tests -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import core  # noqa: E402


def make_store(raw_lines=(), max_lines=200):
    store = core.LinesStore.__new__(core.LinesStore)
    store.path = Path(tempfile.gettempdir()) / "yomuse-test-lines104.json"
    store.extra_enabled = False
    store.max_lines = max_lines
    store.lines = [l for l in (core.normalize_line(r) for r in raw_lines)
                   if l]
    store.seen_hashes = []
    store._bag = []
    store._bag_cycle = set()
    store._last_id = None
    return store


def texts(store):
    return [l["text"] for l in store.lines]


class CapTests(unittest.TestCase):
    def test_add_trims_oldest_unlocked(self):
        store = make_store(max_lines=3)
        for t in ["a", "b", "c", "d"]:
            store.add({"text": t})
        self.assertEqual(texts(store), ["b", "c", "d"])

    def test_locked_never_trimmed_and_not_counted(self):
        store = make_store(
            [{"text": "keep1", "locked": True},
             {"text": "keep2", "locked": True}], max_lines=2)
        for t in ["a", "b", "c"]:
            store.add({"text": t})
        self.assertEqual(texts(store), ["keep1", "keep2", "b", "c"])

    def test_import_merge_trims_and_reports(self):
        store = make_store([{"text": "old"}], max_lines=3)
        report = store.import_lines(
            [{"text": "n1"}, {"text": "n2"}, {"text": "n3"}], "merge")
        self.assertEqual(report["added"], 3)
        self.assertEqual(report["trimmed"], 1)
        self.assertEqual(texts(store), ["n1", "n2", "n3"])

    def test_import_replace_keeps_locked_then_trims(self):
        store = make_store(
            [{"text": "keep", "locked": True}, {"text": "gone"}],
            max_lines=2)
        report = store.import_lines(
            [{"text": "x"}, {"text": "y"}, {"text": "z"}], "replace")
        self.assertEqual(report["removed"], 1)
        self.assertEqual(report["trimmed"], 1)
        self.assertEqual(texts(store), ["keep", "y", "z"])

    def test_blank_rows_excluded_from_cap(self):
        store = make_store([{"text": "a"}], max_lines=1)
        blank = store.add_blank()
        self.assertEqual(store._unlocked_count(), 1)
        # Filling the blank row pushes over the cap: oldest goes.
        self.assertTrue(store.update(blank["id"], {"text": "b"}))
        self.assertEqual(texts(store), ["b"])


class PromptTests(unittest.TestCase):
    CFG = {"avatar_name": "lucy", "language": "ja",
           "lines_interval_value": 3, "lines_interval_unit": "days",
           "lines_count": 5, "lines_mode": "private"}

    def test_definition_prompt_schema_mode_schedule(self):
        prompt = core.definition_prompt(self.CFG)
        self.assertIn('"category": "base"', prompt)
        self.assertIn('"conditions"', prompt)
        self.assertIn('"scope": "public"', prompt)
        self.assertIn("scope は private / public のいずれか", prompt)
        self.assertIn("public は誰が見てもよい一般的な文面", prompt)
        self.assertNotIn('"scope": "both"', prompt)
        self.assertNotIn("both", prompt)
        self.assertIn("weather", prompt)
        self.assertIn("3日", prompt)
        self.assertIn("1回に5件", prompt)
        self.assertIn("プライベートモード", prompt)
        self.assertIn('すべての行に scope として "private"', prompt)
        self.assertNotIn('"scene"', prompt)

    def test_definition_prompt_english_public(self):
        cfg = dict(self.CFG, language="en", lines_mode="public",
                   lines_interval_value=12, lines_interval_unit="hours",
                   lines_count=2)
        prompt = core.definition_prompt(cfg)
        self.assertIn("every 12 hours", prompt)
        self.assertIn("Public mode", prompt)
        self.assertIn('set "scope" to "public" on every line', prompt)
        self.assertIn("scope must be one of: private / public",
                      prompt)
        self.assertNotIn("both", prompt)
        self.assertIn('"category"', prompt)

    def test_change_and_download_prompts(self):
        change = core.change_prompt(self.CFG)
        self.assertIn("3日", change)
        self.assertIn("private", change)
        self.assertIn("scope", change)
        self.assertIn('すべての行に scope として "private"', change)
        download = core.download_prompt(self.CFG)
        self.assertIn('"conditions"', download)
        self.assertIn('"scope": "public"', download)
        self.assertIn("5件", download)

    def test_public_mode_tags_everything_public(self):
        cfg = dict(self.CFG, lines_mode="public")
        prompt = core.definition_prompt(cfg)
        self.assertIn('すべての行に scope として "public"', prompt)

    def test_mix_prompt_tags_each_line_by_content(self):
        cfg = dict(self.CFG, lines_mode="mix")
        prompt = core.definition_prompt(cfg)
        self.assertIn("各行の内容に応じて scope", prompt)
        self.assertIn("半々を目安", prompt)
        self.assertIn('一般的な内容は "public"', prompt)
        cfg_en = dict(cfg, language="en")
        prompt_en = core.definition_prompt(cfg_en)
        self.assertIn('tag each line with "scope"', prompt_en)
        self.assertIn("roughly half and half", prompt_en)
        self.assertIn('use "public" for generic content', prompt_en)

    def test_initial_prompt_is_json_with_mode(self):
        prompt = core.initial_lines_prompt(self.CFG)
        self.assertIn('"category": "base"', prompt)
        self.assertIn('"scope": "public"', prompt)
        self.assertIn("プライベートモード", prompt)


class InitialParseTests(unittest.TestCase):
    def test_json_form_returns_dicts_with_attributes(self):
        raw = ("[[YOMUSE-HOME-LINES v1]]\n```json\n"
               + json.dumps({"version": 1, "lines": [
                   {"text": "雨の日だね", "emotion": "smile",
                    "category": "weather", "conditions": ["rain"],
                    "scope": "private"},
                   {"text": "おはよう", "emotion": "joy",
                    "category": "time", "conditions": ["morning"]}]})
               + "\n```\n[[/YOMUSE-HOME-LINES]]")
        entries = core.parse_initial_lines(raw)
        self.assertEqual(len(entries), 2)
        self.assertIsInstance(entries[0], dict)
        self.assertEqual(entries[0]["category"], "weather")
        self.assertEqual(entries[0]["conditions"], ["rain"])
        self.assertEqual(core.normalize_line(entries[0])["scope"],
                         "private")
        line = core.normalize_line(entries[1])
        self.assertEqual((line["category"], line["conditions"]),
                         ("time", ["morning"]))

    def test_plain_text_still_returns_strings(self):
        entries = core.parse_initial_lines("ひとこと1\nひとこと2")
        self.assertEqual(entries, ["ひとこと1", "ひとこと2"])


class ScopeTests(unittest.TestCase):
    def test_scope_normalization_and_default(self):
        self.assertEqual(
            core.normalize_line({"text": "a", "scope": "private"})["scope"],
            "private")
        self.assertEqual(
            core.normalize_line({"text": "a", "scope": "public"})["scope"],
            "public")
        self.assertEqual(
            core.normalize_line({"text": "a", "scope": "tips"})["scope"],
            "tips")
        for raw in ({"text": "a"}, {"text": "a", "scope": "bogus"},
                    {"text": "a", "scope": "both"},
                    {"text": "a", "scope": "common"},
                    {"text": "a", "scope": None}):
            with self.subTest(raw=raw):
                self.assertEqual(core.normalize_line(raw)["scope"],
                                 "public")
        store = make_store()
        self.assertEqual(store.add_blank()["scope"], "public")

    def test_display_gate_by_mode(self):
        public = core.normalize_line(
            {"text": "public", "scope": "public"})
        private = core.normalize_line(
            {"text": "private", "scope": "private"})
        tips = core.normalize_line(
            {"text": "tip", "scope": "tips", "locked": True})
        legacy = {"text": "legacy", "enabled": True, "category": "base"}
        # (mode, public ok, private ok): "tips" lines and scope-less
        # legacy lines pass in every mode.
        for mode, public_ok, private_ok in (("public", True, False),
                                            ("private", False, True),
                                            ("mix", True, True)):
            with self.subTest(mode=mode):
                context = core.line_context(mode=mode)
                self.assertEqual(core.line_eligible(public, context),
                                 public_ok)
                self.assertEqual(core.line_eligible(private, context),
                                 private_ok)
                self.assertTrue(core.line_eligible(tips, context))
                self.assertTrue(core.line_eligible(legacy, context))
        self.assertEqual(core.line_context(mode="bogus")["mode"],
                         "public")
        self.assertIsNone(core.line_context()["mode"])

    def test_pick_respects_scope_gate_and_legacy_context(self):
        store = make_store(
            [{"text": "secret", "scope": "private"}])
        self.assertIsNone(store.pick(core.line_context(mode="public")))
        self.assertEqual(
            store.pick(core.line_context(mode="private"))["text"],
            "secret")
        store = make_store(
            [{"text": "secret", "scope": "private"}])
        self.assertEqual(store.pick()["text"], "secret")
        store = make_store(
            [{"text": "open", "scope": "public"}])
        self.assertIsNone(store.pick(core.line_context(mode="private")))
        self.assertEqual(
            store.pick(core.line_context(mode="public"))["text"],
            "open")

    def test_pick_tips_line_in_any_mode(self):
        for mode in ("public", "private", "mix"):
            with self.subTest(mode=mode):
                store = make_store(
                    [{"text": "tip", "scope": "tips", "locked": True}])
                self.assertEqual(
                    store.pick(core.line_context(mode=mode))["text"],
                    "tip")


class DefaultTipsTests(unittest.TestCase):
    def test_eight_locked_tips_last_is_animated_image(self):
        data = json.loads((Path(core.HERE) / "lines.default.json")
                          .read_text(encoding="utf-8"))
        lines = data["lines"]
        self.assertEqual(len(lines), 8)
        for raw in lines:
            self.assertTrue(raw["locked"])
            self.assertEqual(raw["scope"], "tips")
            line = core.normalize_line(raw)
            self.assertIsNotNone(line)
            self.assertEqual(line["emotion"], "neutral")
            self.assertEqual(line["category"], "base")
            self.assertEqual(line["scope"], "tips")
        last = lines[-1]["text"]
        self.assertIn("GIF", last)
        self.assertIn("WebP", last)

    def test_store_falls_back_to_default_tips(self):
        with tempfile.TemporaryDirectory() as td:
            store = core.LinesStore(Path(td) / "lines.json")
            self.assertEqual(len(store.lines), 8)
            self.assertTrue(all(l["locked"] for l in store.lines))


class ProfileCommonTests(unittest.TestCase):
    BASE_CFG = {
        "avatar_name": "lucy",
        "lines_max": 321,
        "lines_interval_value": 9,
        "lines_interval_unit": "hours",
        "lines_count": 4,
        "lines_prompt_generated_with": {"lines_count": 4},
        "lines_frequency": "daily10",
        "lines_mode": "private",
        "line_interval_sec": 45,
    }

    def test_common_key_split(self):
        self.assertEqual(core.PROFILE_COMMON_KEYS,
                         ("lines_max", "lines_interval_value",
                          "lines_interval_unit", "lines_count",
                          "lines_prompt_generated_with",
                          "lines_frequency"))
        self.assertNotIn("lines_mode", core.PROFILE_COMMON_KEYS)
        self.assertNotIn("line_interval_sec", core.PROFILE_COMMON_KEYS)

    def test_save_profile_strips_only_common_keys(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "profiles"
            core.save_profile(self.BASE_CFG, "main", base)
            saved = json.loads((base / "main.json").read_text(
                encoding="utf-8"))
            for key in core.PROFILE_COMMON_KEYS:
                self.assertNotIn(key, saved)
            self.assertEqual(saved["lines_mode"], "private")
            self.assertEqual(saved["line_interval_sec"], 45)
            self.assertEqual(saved["avatar_name"], "lucy")

    def test_overlay_preserves_only_common_settings(self):
        current = dict(self.BASE_CFG)
        loaded = {"avatar_name": "other", "lines_max": 999,
                  "lines_interval_value": 1,
                  "lines_interval_unit": "days", "lines_count": 9,
                  "lines_prompt_generated_with": {"lines_count": 9},
                  "lines_frequency": "weekly20",
                  "lines_mode": "public", "line_interval_sec": 90}
        applied = core.apply_profile_overlay(current, loaded)
        for key in core.PROFILE_COMMON_KEYS:
            self.assertEqual(applied[key], current[key])
        self.assertEqual(applied["lines_mode"], "public")
        self.assertEqual(applied["line_interval_sec"], 90)
        self.assertEqual(applied["avatar_name"], "other")
        self.assertEqual(loaded["lines_max"], 999)  # inputs unchanged

    def test_hash_ignores_common_but_not_per_profile_lines(self):
        base = dict(self.BASE_CFG)
        common_changed = dict(base, lines_max=999,
                              lines_interval_value=2,
                              lines_interval_unit="days", lines_count=8,
                              lines_prompt_generated_with=None,
                              lines_frequency="weekly20")
        self.assertEqual(core.config_hash(base),
                         core.config_hash(common_changed))
        self.assertNotEqual(
            core.config_hash(base),
            core.config_hash(dict(base, lines_mode="public")))
        self.assertNotEqual(
            core.config_hash(base),
            core.config_hash(dict(base, line_interval_sec=60)))

    def test_export_config_keeps_full_config(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "backup.json"
            core.export_config(self.BASE_CFG, path)
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved, self.BASE_CFG)


class EngineSyncTests(unittest.TestCase):
    def test_engine_for_health_port(self):
        self.assertEqual(core.engine_for_health_port(10101),
                         "aivisspeech")
        self.assertEqual(core.engine_for_health_port("50021"),
                         "voicevox")
        self.assertIsNone(core.engine_for_health_port(0))
        self.assertIsNone(core.engine_for_health_port(None))
        self.assertIsNone(core.engine_for_health_port(True))

    def test_registry_edit_and_delete_sync(self):
        registry = {"voicevox": {"path": "old", "register": False,
                                 "close_on_exit": False}}
        app = {"path": "new", "close_on_exit": True,
               "health_port": 50021}
        self.assertEqual(
            core.sync_engine_registry_entry(registry, app), "voicevox")
        self.assertEqual(registry["voicevox"],
                         {"path": "new", "register": True,
                          "close_on_exit": True})
        self.assertEqual(
            core.sync_engine_registry_entry(registry, app, deleted=True),
            "voicevox")
        self.assertFalse(registry["voicevox"]["register"])
        self.assertIsNone(core.sync_engine_registry_entry(
            registry, {"path": "x", "health_port": 12345}))


class AppearanceSizeTests(unittest.TestCase):
    def test_size_scale_mapping(self):
        self.assertEqual(core.SIZE_SCALES,
                         {"xsmall": 0.65, "small": 0.8, "medium": 1.0,
                          "large": 1.25, "xlarge": 1.5})

    def test_size_validation_accepts_new_levels_and_weather(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "config.json"
            path.write_text(json.dumps({"appearance": {"sizes": {
                "logo": "xsmall", "clock": "xlarge",
                "weather": "xsmall", "message": "bogus",
                "emotion_buttons": "large"}}}), encoding="utf-8")
            sizes = core.load_config(path)["appearance"]["sizes"]
            self.assertEqual(sizes["logo"], "xsmall")
            self.assertEqual(sizes["clock"], "xlarge")
            self.assertEqual(sizes["weather"], "xsmall")
            self.assertEqual(sizes["message"], "medium")
            self.assertEqual(sizes["emotion_buttons"], "large")

    def test_weather_size_defaults_to_medium(self):
        self.assertEqual(
            core.DEFAULT_CONFIG["appearance"]["sizes"]["weather"],
            "medium")


class MigrationTests(unittest.TestCase):
    def _load(self, user_cfg):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "config.json"
            path.write_text(json.dumps(user_cfg), encoding="utf-8")
            return core.load_config(path)

    def test_weekly20_migrates_to_7_days_10(self):
        cfg = self._load({"lines_frequency": "weekly20"})
        self.assertEqual(core.lines_schedule(cfg),
                         {"value": 7, "unit": "days", "count": 10})

    def test_daily10_migrates_to_1_day_10(self):
        cfg = self._load({"lines_frequency": "daily10"})
        self.assertEqual(core.lines_schedule(cfg),
                         {"value": 1, "unit": "days", "count": 10})

    def test_snapshot_uses_new_settings(self):
        snap = core.prompt_snapshot(dict(PromptTests.CFG))
        self.assertEqual(snap["lines_interval_value"], 3)
        self.assertEqual(snap["lines_count"], 5)
        self.assertEqual(snap["lines_mode"], "private")
        self.assertNotIn("lines_frequency", snap)


class PromptEmotionMismatchTests(unittest.TestCase):
    def _cfg(self, extra, snap_extra="same"):
        cfg = dict(PromptTests.CFG)
        cfg["extra_enabled"] = extra
        if snap_extra == "same":
            cfg["lines_prompt_generated_with"] = core.prompt_snapshot(cfg)
        elif snap_extra is None:
            cfg["lines_prompt_generated_with"] = None
        else:
            snap = core.prompt_snapshot(cfg)
            snap["extra_enabled"] = snap_extra
            cfg["lines_prompt_generated_with"] = snap
        return cfg

    def test_snapshot_records_extra_enabled(self):
        self.assertFalse(core.prompt_snapshot(
            self._cfg(False))["extra_enabled"])
        self.assertTrue(core.prompt_snapshot(
            self._cfg(True))["extra_enabled"])

    def test_no_snapshot_no_emotion_mismatch(self):
        cfg = self._cfg(True, snap_extra=None)
        self.assertFalse(core.prompt_emotion_mismatch(cfg))

    def test_snapshot_without_key_no_emotion_mismatch(self):
        cfg = self._cfg(True)
        snap = dict(cfg["lines_prompt_generated_with"])
        del snap["extra_enabled"]
        cfg["lines_prompt_generated_with"] = snap
        self.assertFalse(core.prompt_emotion_mismatch(cfg))

    def test_matching_extra_no_emotion_mismatch(self):
        for extra in (False, True):
            cfg = self._cfg(extra)
            self.assertFalse(core.prompt_emotion_mismatch(cfg))
            self.assertFalse(core.prompt_mismatch(cfg))

    def test_toggled_extra_is_emotion_mismatch(self):
        # Legacy snapshots (no effective-set key) compare the Extra
        # master switch, as they always did.
        for recorded, current in ((False, True), (True, False)):
            cfg = self._cfg(current, snap_extra=recorded)
            snap = dict(cfg["lines_prompt_generated_with"])
            del snap["emotions"]
            cfg["lines_prompt_generated_with"] = snap
            self.assertTrue(core.prompt_emotion_mismatch(cfg))
            # An emotion difference always implies a general mismatch.
            self.assertTrue(core.prompt_mismatch(cfg))

    def test_toggled_extra_with_enabled_emotion_is_mismatch(self):
        # New snapshots record the effective set: turning Extra on
        # changes the set when an Extra emotion is enabled.
        cfg = self._cfg(False)
        cfg["emotion_enabled"] = {"relieved": True}
        cfg["lines_prompt_generated_with"] = core.prompt_snapshot(cfg)
        cfg["extra_enabled"] = True
        self.assertTrue(core.prompt_emotion_mismatch(cfg))
        self.assertTrue(core.prompt_mismatch(cfg))

    def test_single_emotion_flag_change_is_mismatch(self):
        cfg = self._cfg(True)
        cfg["emotion_enabled"] = {"relieved": True}
        cfg["lines_prompt_generated_with"] = core.prompt_snapshot(cfg)
        cfg["emotion_enabled"] = {}
        self.assertTrue(core.prompt_emotion_mismatch(cfg))
        self.assertTrue(core.prompt_mismatch(cfg))

    def test_master_toggle_alone_keeps_effective_set(self):
        # With no Extra emotion enabled, the master switch alone
        # does not change the effective set the prompt carries.
        cfg = self._cfg(False)
        cfg["lines_prompt_generated_with"] = core.prompt_snapshot(cfg)
        cfg["extra_enabled"] = True
        self.assertFalse(core.prompt_emotion_mismatch(cfg))


class ProfileTests(unittest.TestCase):
    def test_round_trip_multiple_and_delete(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "profiles"
            core.save_profile({"avatar_name": "lucy"}, "main", base)
            core.save_profile({"avatar_name": "yuka"}, "sub", base)
            self.assertEqual(core.list_profiles(base), ["main", "sub"])
            loaded = core.load_profile("main", base)
            self.assertEqual(loaded["avatar_name"], "lucy")
            self.assertTrue(core.delete_profile("main", base))
            self.assertEqual(core.list_profiles(base), ["sub"])
            self.assertFalse(core.delete_profile("main", base))

    def test_invalid_names(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "profiles"
            with self.assertRaises(ValueError):
                core.save_profile({}, "///", base)
            with self.assertRaises(ValueError):
                core.load_profile("///", base)
            clean = core.sanitize_profile_name("../evil/name")
            self.assertNotIn("/", clean)
            self.assertNotIn("\\", clean)
            with self.assertRaises(FileNotFoundError):
                core.load_profile("missing", base)

    def test_current_profile_name_and_custom(self):
        cfg = {"avatar_name": "lucy", "lines_mode": "public",
               "voice": {"updated_at": 1, "sync": True}}
        self.assertIsNone(core.current_profile_name(cfg))
        core.mark_active_profile(cfg, "日常")
        self.assertEqual(core.current_profile_name(cfg), "日常")
        cfg["lines_mode"] = "private"  # per-profile change -> custom
        self.assertIsNone(core.current_profile_name(cfg))
        core.mark_active_profile(cfg, "日常")
        # Volatile runtime keys do not break the match.
        cfg["update_last_check"] = 123456
        cfg["geometry"] = {"x": 1, "y": 2, "w": 3, "h": 4}
        cfg["voice"]["updated_at"] = 999
        self.assertEqual(core.current_profile_name(cfg), "日常")
        core.mark_active_profile(cfg, None)
        self.assertIsNone(core.current_profile_name(cfg))

    def test_lines_last_received_at_is_volatile(self):
        cfg = {"avatar_name": "lucy", "lines_mode": "public"}
        core.mark_active_profile(cfg, "日常")
        cfg["lines_last_received_at"] = 1766000000.0
        # Receipt timestamps change on their own; they must not flip
        # the active-profile display to custom.
        self.assertEqual(core.current_profile_name(cfg), "日常")
        self.assertEqual(core.config_hash(cfg),
                         core.config_hash({"avatar_name": "lucy",
                                           "lines_mode": "public",
                                           "active_profile": "日常"}))

    def test_export_import_round_trip(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "backup.json"
            core.export_config({"avatar_name": "lucy",
                                "lines_count": 4}, path)
            loaded = core.import_config(path)
            self.assertEqual(loaded["avatar_name"], "lucy")
            self.assertEqual(loaded["lines_count"], 4)
            bad = Path(td) / "bad.json"
            bad.write_text("[1, 2]", encoding="utf-8")
            with self.assertRaises(ValueError):
                core.import_config(bad)


class EffectiveEmotionSetTests(unittest.TestCase):
    """1.10 #8: prompts and the receiver follow the effective
    enabled set (core.enabled_emotions), not just the Extra
    master toggle."""

    def _cfg(self, **over):
        cfg = dict(PromptTests.CFG)
        cfg.update(over)
        return cfg

    def test_definition_prompt_lists_only_enabled(self):
        cfg = self._cfg(extra_enabled=True,
                        emotion_enabled={"relieved": True})
        prompt = core.definition_prompt(cfg)
        self.assertIn("relieved", prompt)
        self.assertNotIn("ecstasy", prompt)
        cfg = self._cfg(extra_enabled=True, emotion_enabled={})
        self.assertNotIn("relieved", core.definition_prompt(cfg))

    def test_normalize_line_uses_allowed_set(self):
        line = {"text": "x", "emotion": "relieved"}
        kept = core.normalize_line(
            line, True, allowed_emotions=["neutral", "relieved"])
        self.assertEqual(kept["emotion"], "relieved")
        dropped = core.normalize_line(
            line, True, allowed_emotions=["neutral", "happy"])
        self.assertEqual(dropped["emotion"], "neutral")

    def test_store_routes_through_allowed_set(self):
        store = make_store()
        store.allowed_emotions = ["neutral", "happy"]
        store.add({"text": "a", "emotion": "relieved"})
        self.assertEqual(store.lines[-1]["emotion"], "neutral")
        store.allowed_emotions = ["neutral", "relieved"]
        store.add({"text": "b", "emotion": "relieved"})
        self.assertEqual(store.lines[-1]["emotion"], "relieved")


if __name__ == "__main__":
    unittest.main()
