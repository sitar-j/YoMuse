"""1.12: per-emotion speaking variants (通常用／会話用) with the
common speaking slot as fallback, and the avatar-pack / form
plumbing that has to understand the new storage keys."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import core  # noqa: E402


def _touch(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(b"x")
    return str(path)


class SpeakingVariantKeysTest(unittest.TestCase):
    def test_key_round_trip(self):
        self.assertEqual(core.speaking_variant_key("joy"), "joy_speaking")
        self.assertTrue(core.is_speaking_variant_key("joy_speaking"))
        self.assertEqual(core.slot_base_emotion("joy_speaking"), "joy")

    def test_non_variant_keys(self):
        for key in ("joy", "speaking", "thinking", "neutral", "",
                    "unknown_speaking", None):
            self.assertFalse(core.is_speaking_variant_key(key), key)
            self.assertEqual(core.slot_base_emotion(key), key)


class ResolveSpeakingSlotTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.variant = _touch(root / "variant.webp")
        self.common = _touch(root / "common.webp")
        self.normal = _touch(root / "normal.png")

    def tearDown(self):
        self.tmp.cleanup()

    def cfg(self, **images):
        return {"emotion_images": images}

    def test_variant_wins(self):
        cfg = self.cfg(joy_speaking=[self.variant],
                       speaking=[self.common], joy=[self.normal])
        key, paths = core.resolve_speaking_slot(cfg, "joy")
        self.assertEqual(key, "joy_speaking")
        self.assertEqual(paths, [self.variant])

    def test_common_fallback(self):
        cfg = self.cfg(speaking=[self.common], joy=[self.normal])
        key, paths = core.resolve_speaking_slot(cfg, "joy")
        self.assertEqual(key, "speaking")
        self.assertEqual(paths, [self.common])

    def test_normal_fallback(self):
        cfg = self.cfg(joy=[self.normal])
        key, paths = core.resolve_speaking_slot(cfg, "joy")
        self.assertEqual(key, "joy")
        self.assertEqual(paths, [self.normal])

    def test_nothing_registered(self):
        key, paths = core.resolve_speaking_slot(self.cfg(), "joy")
        self.assertIsNone(key)
        self.assertEqual(paths, [])

    def test_unknown_emotion_uses_neutral_chain(self):
        cfg = self.cfg(speaking=[self.common])
        key, _paths = core.resolve_speaking_slot(cfg, "not-an-emotion")
        self.assertEqual(key, "speaking")


class SpeakingFormTest(unittest.TestCase):
    def test_variant_shares_base_emotion_form(self):
        cfg = {"state_image_form": {"joy": "still"}}
        self.assertEqual(core.state_image_form(cfg, "joy_speaking"),
                         "still")
        self.assertEqual(core.state_image_form(cfg, "joy"), "still")

    def test_common_slot_keeps_own_form(self):
        cfg = {"state_image_form": {"speaking": "animation"}}
        self.assertEqual(core.state_image_form(cfg, "speaking"),
                         "animation")
        self.assertEqual(core.state_image_form(cfg, "joy_speaking"),
                         "auto")


class AvatarPackVariantTest(unittest.TestCase):
    def test_pack_accepts_variant_keys_only_for_real_emotions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _touch(root / "a.webp")
            _touch(root / "b.webp")
            pack = root / "avatar-pack.json"
            pack.write_text(
                '{"emotion_images": {'
                '"joy_speaking": ["a.webp"], '
                '"bogus_speaking": ["b.webp"], '
                '"joy": ["a.webp"]}}', encoding="utf-8")
            cfg = {}
            report = core.import_avatar_pack(cfg, str(pack))
            self.assertEqual(report.get("joy_speaking"), 1)
            self.assertEqual(report.get("joy"), 1)
            self.assertNotIn("bogus_speaking", report)
            self.assertNotIn("bogus_speaking",
                             cfg.get("emotion_images", {}))


class EnsureFoldersTest(unittest.TestCase):
    def test_variant_folders_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(core, "HERE", Path(tmp)):
                core.ensure_image_folders()
                self.assertTrue((Path(tmp) / "image" / "joy").is_dir())
                self.assertTrue(
                    (Path(tmp) / "image" / "joy_speaking").is_dir())
                self.assertTrue(
                    (Path(tmp) / "image" / "speaking").is_dir())
                # Extra variants follow the Extra master switch.
                self.assertFalse(
                    (Path(tmp) / "image" / "shy_speaking").exists())
                core.ensure_image_folders(extra_enabled=True)
                self.assertTrue(
                    (Path(tmp) / "image" / "shy_speaking").is_dir())


BASE = {"emotions": {
    "joy": {"嬉しい": 2.0, "やった": 1.0},
    "shy": {"恥ずかしい": 1.5},
    "anger": {"最悪": 1.0},
}}


class UserDictionaryTest(unittest.TestCase):
    def test_merge_moves_word_and_applies_weight(self):
        user = {"emotions": {"shy": {"嬉しい": 3.0}}, "disabled": []}
        merged = core.merged_dictionary(BASE, user)["emotions"]
        self.assertNotIn("嬉しい", merged["joy"])
        self.assertEqual(merged["shy"]["嬉しい"], 3.0)

    def test_merge_adds_new_word(self):
        user = {"emotions": {"joy": {"神": 2.0}}, "disabled": []}
        merged = core.merged_dictionary(BASE, user)["emotions"]
        self.assertEqual(merged["joy"]["神"], 2.0)
        self.assertEqual(merged["joy"]["嬉しい"], 2.0)

    def test_merge_disabled_removes_base_word(self):
        user = {"emotions": {}, "disabled": ["最悪"]}
        merged = core.merged_dictionary(BASE, user)["emotions"]
        self.assertNotIn("最悪", merged["anger"])

    def test_set_word_undisables_and_moves(self):
        user = {"emotions": {}, "disabled": ["嬉しい"]}
        core.user_dictionary_set_word(user, "嬉しい", "love", 1.0)
        self.assertEqual(user["disabled"], [])
        self.assertEqual(user["emotions"], {"love": {"嬉しい": 1.0}})

    def test_disable_base_word_records_disabled(self):
        user = {"emotions": {"joy": {"神": 2.0}}, "disabled": []}
        core.user_dictionary_disable_word(user, "最悪", BASE)
        self.assertEqual(user["disabled"], ["最悪"])
        core.user_dictionary_disable_word(user, "神", BASE)
        # A purely user word just loses its registration.
        self.assertEqual(user["emotions"], {})
        self.assertEqual(user["disabled"], ["最悪"])

    def test_restore_brings_base_back(self):
        user = {"emotions": {}, "disabled": ["最悪"]}
        core.user_dictionary_restore_word(user, "最悪")
        self.assertEqual(user["disabled"], [])
        merged = core.merged_dictionary(BASE, user)["emotions"]
        self.assertIn("最悪", merged["anger"])

    def test_load_normalises_and_drops_junk(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dictionary.user.json"
            path.write_text(
                '{"emotions": {"joy": {"a": 2, "b": "x"},'
                ' "nope": {"c": 1}, "anger": ["not-a-dict"]},'
                ' "disabled": ["最悪", 42, ""]}', encoding="utf-8")
            user = core.load_user_dictionary(path)
            self.assertEqual(user["emotions"], {"joy": {"a": 2.0}})
            self.assertEqual(user["disabled"], ["最悪"])

    def test_save_load_round_trip_and_effective(self):
        with tempfile.TemporaryDirectory() as tmp:
            user_path = Path(tmp) / "dictionary.user.json"
            base_path = Path(tmp) / "dictionary.json"
            base_path.write_text(
                '{"emotions": {"joy": {"嬉しい": 2.0}}}',
                encoding="utf-8")
            user = core.load_user_dictionary(user_path)
            core.user_dictionary_set_word(user, "嬉しい", "shy", 3.0)
            core.save_user_dictionary(user, user_path)
            effective = core.effective_dictionary(
                base_path, user_path)["emotions"]
            self.assertEqual(effective["shy"]["嬉しい"], 3.0)
            self.assertNotIn("嬉しい", effective.get("joy", {}))


class TriggerExpressionTest(unittest.TestCase):
    MACROS = {"avatar": "ルーシー", "user": "J"}

    def score(self, text, dictionary):
        return core.score_emotions(text, dictionary, macros=self.MACROS)

    def test_script_variants_are_distinct(self):
        # No kana folding (いく and イク are different words):
        # variants are bundled explicitly with OR.
        d = {"joy": {"かわいい": 2.0}}
        self.assertEqual(self.score("かわいい", d)[0], "joy")
        self.assertIsNone(self.score("カワイイ!", d)[0])
        bundled = {"joy": {"かわいい｜カワイイ｜可愛い": 2.0}}
        for text in ("かわいい", "カワイイ!", "可愛いね"):
            self.assertEqual(self.score(text, bundled)[0], "joy", text)

    def test_and_macro_or_combination(self):
        d = {"shy": {"$avatar ＆ かわいい｜可愛い": 3.0}}
        self.assertEqual(self.score("ルーシー、可愛いね", d)[0], "shy")
        self.assertEqual(self.score("ルーシー、かわいいね", d)[0], "shy")
        self.assertIsNone(self.score("可愛いね", d)[0])
        self.assertIsNone(self.score("ルーシー、すごいね", d)[0])

    def test_or_groups_before_and(self):
        # Grammar: OR alternatives group inside an AND term, so
        # "a｜b ＆ c" is (a or b) and c -- no parentheses anywhere.
        d = {"joy": {"赤｜青 ＆ 空": 3.0}}
        self.assertEqual(self.score("青い空", d)[0], "joy")
        self.assertEqual(self.score("赤と空", d)[0], "joy")
        self.assertIsNone(self.score("赤だけ", d)[0])
        self.assertIsNone(self.score("空だけ", d)[0])

    def test_empty_terms_are_forgiven(self):
        d = {"joy": {"すごい ＆": 2.0}}
        self.assertEqual(self.score("すごい", d)[0], "joy")
        never = {"joy": {"＆": 2.0, "｜": 2.0}}
        self.assertIsNone(self.score("すごい", never)[0])

    def test_avater_spelling_alias(self):
        d = {"shy": {"$avater ＆ 好き": 3.0}}
        self.assertEqual(self.score("ルーシー好き", d)[0], "shy")

    def test_empty_macro_never_fires(self):
        d = {"shy": {"$user ＆ 好き": 3.0}}
        emotion, _ = core.score_emotions(
            "J、好き", d, macros={"avatar": "ルーシー", "user": ""})
        self.assertIsNone(emotion)
        self.assertEqual(self.score("J、好き", d)[0], "shy")

    def test_expression_fires_once(self):
        d = {"shy": {"かわいい｜可愛い": 2.0}}
        emotion, intensity = self.score("かわいいし可愛い", d)
        self.assertEqual(emotion, "shy")
        self.assertAlmostEqual(intensity, 2.0 / 3.0)

    def test_plain_word_counts_each_occurrence(self):
        d = {"joy": {"すごい": 1.0}}
        _, intensity = self.score("すごい、すごい", d)
        self.assertAlmostEqual(intensity, 2.0 / 3.0)

    def test_operators_are_fullwidth_only(self):
        d = {"joy": {"空 ＆ 海": 3.0}}
        self.assertEqual(self.score("空と海", d)[0], "joy")
        self.assertIsNone(self.score("空だけ", d)[0])
        # Halfwidth & and the word "and" are literal word
        # characters, so such words register as themselves.
        qa = {"joy": {"Q&A": 2.0}}
        self.assertEqual(self.score("Q&Aコーナー", qa)[0], "joy")
        phrase = {"joy": {"空 and 海": 3.0}}
        self.assertEqual(self.score("空 and 海", phrase)[0], "joy")
        self.assertIsNone(self.score("空と海", phrase)[0])

    def test_format_trigger_display(self):
        f = core.format_trigger_display
        self.assertEqual(f("かわいい"), "かわいい")
        self.assertEqual(f("$avatar ＆ かわいい｜可愛い"),
                         "$avatar かつ （かわいい または 可愛い）")
        self.assertEqual(f("赤｜青"), "（赤 または 青）")
        self.assertEqual(f("a ＆ b", "and", "or"), "a and b")
        self.assertEqual(f("Q&A"), "Q&A")

    def test_user_name_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dictionary.user.json"
            user = core.load_user_dictionary(path)
            user["user_name"] = "J"
            core.save_user_dictionary(user, path)
            self.assertEqual(
                core.load_user_dictionary(path)["user_name"], "J")


class MatchOptionsTest(unittest.TestCase):
    """Global match options (config) + per-word overrides (1.12)."""

    def score(self, text, dictionary, settings=None, overrides=None):
        return core.score_emotions(text, dictionary,
                                   settings=settings,
                                   overrides=overrides)

    def test_defaults_preserve_historical_behaviour(self):
        d = {"joy": {"Lucy": 2.0, "かわいい": 2.0}}
        self.assertIsNone(self.score("lucy", d)[0])
        self.assertIsNone(self.score("カワイイ", d)[0])
        self.assertEqual(self.score("Lucy", d)[0], "joy")

    def test_case_insensitive_global(self):
        d = {"joy": {"Lucy": 2.0}}
        settings = {"case_sensitive": False}
        self.assertEqual(self.score("lucy!", d, settings)[0], "joy")
        self.assertEqual(self.score("LUCY", d, settings)[0], "joy")

    def test_kana_fold_global(self):
        d = {"joy": {"かわいい": 2.0}}
        settings = {"kana_fold": True}
        self.assertEqual(self.score("カワイイ!", d, settings)[0], "joy")
        self.assertEqual(self.score("かわいい", d, settings)[0], "joy")

    def test_exact_match_global(self):
        d = {"joy": {"cat": 2.0, "すごい": 2.0}}
        settings = {"exact": True}
        self.assertEqual(self.score("a cat!", d, settings)[0], "joy")
        self.assertIsNone(self.score("category", d, settings)[0])
        self.assertEqual(self.score("すごい。", d, settings)[0], "joy")
        self.assertIsNone(self.score("すごいね", d, settings)[0])
        # Substring (the default) matches both.
        self.assertEqual(self.score("category", d)[0], "joy")
        self.assertEqual(self.score("すごいね", d)[0], "joy")

    def test_override_beats_global(self):
        d = {"joy": {"Lucy": 2.0, "Bob": 2.0}}
        overrides = {"Lucy": {"case_sensitive": False}}
        self.assertEqual(
            self.score("lucy", d, overrides=overrides)[0], "joy")
        self.assertIsNone(self.score("bob", d, overrides=overrides)[0])

    def test_override_is_partial(self):
        # Only "exact" is overridden; case still follows the global.
        d = {"joy": {"Cat": 2.0}}
        overrides = {"Cat": {"exact": True}}
        settings = {"case_sensitive": False}
        self.assertEqual(
            self.score("a cat!", d, settings, overrides)[0], "joy")
        self.assertIsNone(
            self.score("category", d, settings, overrides)[0])
        self.assertIsNone(self.score("a cat!", d, overrides=overrides)[0])

    def test_expression_with_options(self):
        d = {"joy": {"Red｜Blue ＆ Sky": 3.0}}
        settings = {"case_sensitive": False}
        self.assertEqual(self.score("blue sky", d, settings)[0], "joy")
        self.assertIsNone(self.score("blue sky", d)[0])

    def test_setting_validation_and_config(self):
        self.assertEqual(core.dictionary_match_setting(None),
                         core.MATCH_SETTING_DEFAULTS)
        self.assertEqual(
            core.dictionary_match_setting(
                {"dictionary_match": {"exact": True, "junk": 1}}),
            {"case_sensitive": True, "exact": True,
             "kana_fold": False})
        cfg = core.load_config("/nonexistent/config.json")
        self.assertEqual(cfg["dictionary_match"],
                         core.MATCH_SETTING_DEFAULTS)

    def test_overrides_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dictionary.user.json"
            user = core.load_user_dictionary(path)
            core.user_dictionary_set_override(
                user, "Lucy", {"case_sensitive": False, "junk": True})
            core.save_user_dictionary(user, path)
            loaded = core.load_user_dictionary(path)
            self.assertEqual(loaded["overrides"],
                             {"Lucy": {"case_sensitive": False}})
            core.user_dictionary_clear_override(loaded, "Lucy")
            core.save_user_dictionary(loaded, path)
            self.assertEqual(
                core.load_user_dictionary(path)["overrides"], {})


class UserDictionarySnapshotTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = Path(self.tmp) / "dictionary.user.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _save(self, emotions, disabled=None, user_name=""):
        core.save_user_dictionary(
            {"emotions": emotions, "disabled": disabled or [],
             "user_name": user_name, "overrides": {}}, self.path)

    def test_snapshot_restore_round_trip(self):
        from datetime import datetime as _dt
        self._save({"joy": {"x": 2.0}}, user_name="J")
        backup = core.snapshot_user_dictionary(
            self.path, now=_dt(2026, 12, 27, 13, 50, 0))
        self.assertTrue(backup.exists())
        self._save({}, disabled=["x"])
        restored = core.restore_user_dictionary_backup(
            backup, self.path)
        self.assertEqual(restored["emotions"], {"joy": {"x": 2.0}})
        self.assertEqual(restored["disabled"], [])
        self.assertEqual(restored["user_name"], "J")
        self.assertEqual(
            core.load_user_dictionary(self.path)["emotions"],
            {"joy": {"x": 2.0}})

    def test_rotation_keeps_newest(self):
        from datetime import datetime as _dt
        self._save({"joy": {"x": 1.0}})
        for sec in range(7):
            core.snapshot_user_dictionary(
                self.path, keep=5,
                now=_dt(2026, 12, 27, 13, 50, sec))
        backups = core.user_dictionary_backup_paths(self.path)
        self.assertEqual(len(backups), 5)
        self.assertIn("135006", backups[0].name)
        self.assertIn("135002", backups[-1].name)

    def test_restore_missing_backup_returns_none(self):
        self.assertIsNone(core.restore_user_dictionary_backup(
            Path(self.tmp) / "nope.json", self.path))

    def test_snapshot_without_existing_file(self):
        from datetime import datetime as _dt
        backup = core.snapshot_user_dictionary(
            self.path, now=_dt(2026, 12, 27, 13, 50, 0))
        restored = core.restore_user_dictionary_backup(
            backup, self.path)
        self.assertEqual(restored["emotions"], {})


class GadgetHiddenEmotionsTest(unittest.TestCase):
    """Gadget pill-button hiding (1.12 #8): Extra emotions only,
    buttons only — the enabled set itself never changes."""

    def cfg(self, **kw):
        base = {"extra_enabled": True,
                "emotion_enabled": {"shy": True, "ecstasy": True}}
        base.update(kw)
        return base

    def test_default_nothing_hidden(self):
        cfg = self.cfg()
        self.assertEqual(core.gadget_hidden_emotions(cfg), [])
        self.assertEqual(core.gadget_button_emotions(cfg),
                         core.enabled_emotions(cfg))

    def test_hidden_extra_drops_from_buttons_only(self):
        cfg = self.cfg(gadget_hidden_emotions=["ecstasy", "shy"])
        self.assertEqual(core.gadget_hidden_emotions(cfg),
                         ["shy", "ecstasy"])
        buttons = core.gadget_button_emotions(cfg)
        self.assertNotIn("ecstasy", buttons)
        self.assertNotIn("shy", buttons)
        # Detection scope is untouched.
        self.assertIn("ecstasy", core.enabled_emotions(cfg))
        self.assertIn("shy", core.enabled_emotions(cfg))

    def test_standard_five_cannot_be_hidden(self):
        cfg = self.cfg(gadget_hidden_emotions=["joy", "neutral"])
        self.assertEqual(core.gadget_hidden_emotions(cfg), [])
        buttons = core.gadget_button_emotions(cfg)
        for e in core.EMOTIONS:
            self.assertIn(e, buttons)

    def test_unknown_and_disabled_entries_ignored(self):
        cfg = self.cfg(gadget_hidden_emotions=["bogus", "ecstasy"],
                       emotion_enabled={"ecstasy": False})
        self.assertEqual(core.gadget_hidden_emotions(cfg), ["ecstasy"])
        self.assertNotIn("ecstasy", core.gadget_button_emotions(cfg))
        self.assertNotIn("bogus", core.gadget_button_emotions(cfg))


if __name__ == "__main__":
    unittest.main()
