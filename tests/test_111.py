"""Focused tests for the 1.11 additions: the speaking-slot still
switch timer range, the selectable date format, and the fixed
posting time (時刻指定) in the one-liner prompts.

Stdlib unittest, no GUI and no network:

    python -m unittest discover -s tests -v
"""
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import core  # noqa: E402

TM = time.struct_time((2026, 12, 26, 0, 0, 0, 5, 360, -1))


def cfg_with(**kw):
    cfg = {"avatar_name": "lucy", "language": "ja",
           "lines_interval_value": 7, "lines_interval_unit": "days",
           "lines_count": 10}
    cfg.update(kw)
    return cfg


class SpeakingStillDelayTests(unittest.TestCase):
    def test_delay_within_range(self):
        for _ in range(500):
            delay = core.speaking_still_delay_s()
            self.assertGreaterEqual(delay,
                                    core.SPEAKING_STILL_SWITCH_MIN_S)
            self.assertLessEqual(delay,
                                 core.SPEAKING_STILL_SWITCH_MAX_S)

    def test_range_is_10_to_20(self):
        self.assertEqual(core.SPEAKING_STILL_SWITCH_MIN_S, 10.0)
        self.assertEqual(core.SPEAKING_STILL_SWITCH_MAX_S, 20.0)


class DateFormatTests(unittest.TestCase):
    def fmt(self, order, month):
        cfg = {"appearance": {"date_format": {"order": order,
                                              "month": month}}}
        return core.format_date(cfg, TM)

    def test_numeric_orders(self):
        self.assertEqual(self.fmt("ymd", "num"), "2026.12.26")
        self.assertEqual(self.fmt("mdy", "num"), "12.26.2026")
        self.assertEqual(self.fmt("dmy", "num"), "26.12.2026")

    def test_name_orders(self):
        self.assertEqual(self.fmt("ymd", "name"), "2026 Dec 26")
        self.assertEqual(self.fmt("mdy", "name"), "Dec 26, 2026")
        self.assertEqual(self.fmt("dmy", "name"), "26 Dec 2026")

    def test_default_is_legacy_look(self):
        # No setting at all: the pre-1.11 display, unchanged.
        self.assertEqual(core.format_date({}, TM), "2026.12.26")
        self.assertEqual(core.format_date(None, TM), "2026.12.26")

    def test_invalid_setting_falls_back(self):
        cfg = {"appearance": {"date_format": {"order": "xyz",
                                              "month": "kanji"}}}
        self.assertEqual(core.format_date(cfg, TM), "2026.12.26")

    def test_load_config_normalizes(self):
        with mock.patch.object(
                core, "load_json",
                return_value={"appearance": {
                    "date_format": {"order": "dmy", "month": "name"}}}):
            cfg = core.load_config()
        self.assertEqual(cfg["appearance"]["date_format"],
                         {"order": "dmy", "month": "name"})
        with mock.patch.object(
                core, "load_json",
                return_value={"appearance": {
                    "date_format": {"order": "bad"}}}):
            cfg = core.load_config()
        self.assertEqual(cfg["appearance"]["date_format"],
                         {"order": "ymd", "month": "num"})


class PostTimeTests(unittest.TestCase):
    def test_off_by_default(self):
        self.assertIsNone(core.lines_post_time(cfg_with()))
        self.assertIsNone(core.lines_post_time(
            cfg_with(lines_post_time="21:30")))

    def test_valid_time(self):
        cfg = cfg_with(lines_post_time_enabled=True,
                       lines_post_time="21:30")
        self.assertEqual(core.lines_post_time(cfg), "21:30")

    def test_invalid_time_falls_back_to_none(self):
        for bad in ("25:00", "9:00", "2100", "", None, 2100):
            cfg = cfg_with(lines_post_time_enabled=True,
                           lines_post_time=bad)
            self.assertIsNone(core.lines_post_time(cfg), bad)

    def test_definition_prompt_interval_ja(self):
        text = core.definition_prompt(cfg_with())
        self.assertIn("7日ごとに定期タスクとして", text)

    def test_definition_prompt_time_ja(self):
        cfg = cfg_with(lines_post_time_enabled=True,
                       lines_post_time="21:30")
        text = core.definition_prompt(cfg)
        self.assertIn("毎日21:30に定期タスクとして", text)
        self.assertNotIn("7日ごとに", text)

    def test_definition_prompt_time_en(self):
        cfg = cfg_with(language="en",
                       lines_post_time_enabled=True,
                       lines_post_time="21:30")
        text = core.definition_prompt(cfg)
        self.assertIn("recurring task every day at 21:30", text)

    def test_change_prompt_time(self):
        cfg = cfg_with(lines_post_time_enabled=True,
                       lines_post_time="06:00")
        self.assertIn("頻度: 毎日06:00 /",
                      core.change_prompt(cfg))
        cfg_en = cfg_with(language="en",
                          lines_post_time_enabled=True,
                          lines_post_time="06:00")
        self.assertIn("Frequency: every day at 06:00 /",
                      core.change_prompt(cfg_en))

    def test_change_prompt_interval_unchanged(self):
        self.assertIn("頻度: 7日ごと /",
                      core.change_prompt(cfg_with()))

    def test_snapshot_carries_post_time(self):
        cfg = cfg_with(lines_post_time_enabled=True,
                       lines_post_time="21:30")
        self.assertEqual(core.prompt_snapshot(cfg)["lines_post_time"],
                         "21:30")
        self.assertIsNone(
            core.prompt_snapshot(cfg_with())["lines_post_time"])


if __name__ == "__main__":
    unittest.main()
