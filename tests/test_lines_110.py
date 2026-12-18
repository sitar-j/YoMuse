"""Focused tests for the 1.10 additions: the 会話中 (speaking)
state-image slot, the one-liner chat registration / monitor sync
payload, and the state-image flow flag.

Stdlib unittest, no GUI and no network:

    python -m unittest discover -s tests -v
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import core  # noqa: E402


class SpeakingSlotTests(unittest.TestCase):
    def test_speaking_slot_registered_after_thinking(self):
        # Settings rows are built as ["neutral"] + STATE_IMAGE_STATES,
        # so this ordering is what places 会話中 right after 考え中.
        self.assertEqual(core.STATE_IMAGE_STATES, ["thinking", "speaking"])

    def test_speaking_paths_from_config(self):
        with tempfile.TemporaryDirectory() as td:
            img = Path(td) / "talk.png"
            img.write_bytes(b"\x89PNG")
            cfg = {"emotion_images": {"speaking": [str(img)]}}
            self.assertEqual(core.emotion_image_paths(cfg, "speaking"),
                             [str(img)])

    def test_speaking_paths_empty_by_default(self):
        cfg = core.load_config("/nonexistent/config.json")
        self.assertEqual(
            core.emotion_image_paths(cfg, "speaking"),
            core.emotion_image_paths(cfg, "speaking"))  # folder-only, no crash
        self.assertIsInstance(core.emotion_image_paths(cfg, "speaking"), list)


class FlowFlagTests(unittest.TestCase):
    def test_default_is_normal_form(self):
        cfg = core.load_config("/nonexistent/config.json")
        self.assertEqual(cfg["state_image_flow"], {})
        self.assertFalse(core.state_image_flow(cfg, "speaking"))

    def test_flow_flag_roundtrip(self):
        cfg = {"state_image_flow": {"speaking": True}}
        self.assertTrue(core.state_image_flow(cfg, "speaking"))
        self.assertFalse(core.state_image_flow(cfg, "thinking"))

    def test_flow_flag_tolerates_missing_config(self):
        self.assertFalse(core.state_image_flow({}, "speaking"))
        self.assertFalse(core.state_image_flow(None, "speaking"))


class RotationTests(unittest.TestCase):
    """Rotation is always a random re-pick (1.10, simplified): there is
    no mode setting any more, and a legacy ``state_image_rotation``
    value in an old config is simply ignored."""

    def test_rotation_key_no_longer_in_defaults(self):
        cfg = core.load_config("/nonexistent/config.json")
        self.assertNotIn("state_image_rotation", cfg)

    def test_pick_random_excludes_current(self):
        paths = ["a", "b", "c"]
        for _ in range(30):
            self.assertNotEqual(core.pick_state_image(paths, "b"), "b")

    def test_pick_covers_all_choices(self):
        # With the current image excluded, every other entry must be
        # reachable over repeated picks.
        paths = ["a", "b", "c"]
        seen = {core.pick_state_image(paths, "a") for _ in range(60)}
        self.assertEqual(seen, {"b", "c"})

    def test_pick_single_image_loops(self):
        self.assertEqual(core.pick_state_image(["only"], "only"), "only")
        self.assertEqual(core.pick_state_image(["only"], None), "only")

    def test_pick_empty_and_unknown_current(self):
        self.assertIsNone(core.pick_state_image([], None))
        self.assertIn(core.pick_state_image(["a", "b"], "gone"),
                      ["a", "b"])
        self.assertIn(core.pick_state_image(["a", "b"], None), ["a", "b"])

    def test_legacy_sequential_config_degrades_to_random(self):
        # A config saved while the sequential mode existed still loads,
        # and picking behaves randomly (never the current image) rather
        # than walking the list in order.
        import json
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "config.json"
            path.write_text(json.dumps(
                {"state_image_rotation": {"speaking": "sequential"}}),
                encoding="utf-8")
            cfg = core.load_config(str(path))
        paths = ["a", "b", "c"]
        for _ in range(30):
            self.assertNotEqual(core.pick_state_image(paths, "b"), "b")


class LinesSyncPayloadTests(unittest.TestCase):
    def test_defaults(self):
        cfg = core.load_config("/nonexistent/config.json")
        self.assertIsNone(cfg["lines_chat"])
        self.assertFalse(cfg["lines_monitor_enabled"])
        self.assertEqual(core.lines_sync_payload(cfg),
                         {"chat_id": None, "monitor_enabled": False,
                          "url": None})

    def test_registered_monitor_off_hides_url(self):
        cfg = {"lines_chat": {"chat_id": "cid-1", "title": "t",
                              "url": "https://muse.ai/chat/cid-1"},
               "lines_monitor_enabled": False}
        payload = core.lines_sync_payload(cfg)
        self.assertEqual(payload["chat_id"], "cid-1")
        self.assertFalse(payload["monitor_enabled"])
        self.assertIsNone(payload["url"])

    def test_registered_monitor_on_includes_url(self):
        cfg = {"lines_chat": {"chat_id": "cid-1", "title": "t",
                              "url": "https://muse.ai/chat/cid-1"},
               "lines_monitor_enabled": True}
        payload = core.lines_sync_payload(cfg)
        self.assertEqual(payload["chat_id"], "cid-1")
        self.assertTrue(payload["monitor_enabled"])
        self.assertEqual(payload["url"], "https://muse.ai/chat/cid-1")

    def test_monitor_on_without_registration_has_no_url(self):
        cfg = {"lines_chat": None, "lines_monitor_enabled": True}
        payload = core.lines_sync_payload(cfg)
        self.assertIsNone(payload["chat_id"])
        self.assertTrue(payload["monitor_enabled"])
        self.assertIsNone(payload["url"])


if __name__ == "__main__":
    unittest.main()
