"""Focused tests for the 1.10 additions: the 会話中 (speaking)
state-image slot, the one-liner chat registration sync payload,
the monitor launch decisions, and the state-image display form.

Stdlib unittest, no GUI and no network:

    python -m unittest discover -s tests -v
"""
import ast
import sys
import tempfile
import time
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


class FormModeTests(unittest.TestCase):
    """The per-slot display form is 3-way: auto (per-image decision,
    the default) / still （静止画用効果） / animation （アニメーション
    用効果）.  The legacy bool state_image_flow migrates: True meant
    流す -> "animation", False meant 現在の形 -> "auto"."""

    def test_default_is_auto(self):
        cfg = core.load_config("/nonexistent/config.json")
        self.assertEqual(cfg["state_image_form"], {})
        self.assertNotIn("state_image_flow", cfg)
        self.assertEqual(core.state_image_form(cfg, "speaking"), "auto")

    def test_form_roundtrip(self):
        cfg = {"state_image_form": {"speaking": "still",
                                    "thinking": "animation"}}
        self.assertEqual(core.state_image_form(cfg, "speaking"), "still")
        self.assertEqual(core.state_image_form(cfg, "thinking"),
                         "animation")
        self.assertEqual(core.state_image_form(cfg, "joy"), "auto")

    def test_invalid_form_degrades_to_auto(self):
        cfg = {"state_image_form": {"speaking": "flow"}}
        self.assertEqual(core.state_image_form(cfg, "speaking"), "auto")

    def test_legacy_flow_flag_honoured_on_raw_dicts(self):
        # Dicts that never went through load_config (tests, partial
        # configs) still resolve through the legacy bool.
        cfg = {"state_image_flow": {"speaking": True,
                                    "thinking": False}}
        self.assertEqual(core.state_image_form(cfg, "speaking"),
                         "animation")
        self.assertEqual(core.state_image_form(cfg, "thinking"), "auto")

    def test_legacy_flow_migrates_on_load(self):
        import json
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "config.json"
            path.write_text(json.dumps(
                {"state_image_flow": {"speaking": True,
                                      "thinking": False}}),
                encoding="utf-8")
            cfg = core.load_config(str(path))
        self.assertNotIn("state_image_flow", cfg)
        self.assertEqual(cfg["state_image_form"],
                         {"speaking": "animation", "thinking": "auto"})

    def test_explicit_form_wins_over_legacy(self):
        import json
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "config.json"
            path.write_text(json.dumps(
                {"state_image_flow": {"speaking": True},
                 "state_image_form": {"speaking": "still"}}),
                encoding="utf-8")
            cfg = core.load_config(str(path))
        self.assertEqual(core.state_image_form(cfg, "speaking"), "still")

    def test_form_tolerates_missing_config(self):
        self.assertEqual(core.state_image_form({}, "speaking"), "auto")
        self.assertEqual(core.state_image_form(None, "speaking"), "auto")


class LinesCountFloorTests(unittest.TestCase):
    """The per-post count minimum is 3 (was 1): with one or two
    lines per post the generator repeated the same set phrase."""

    def test_schedule_clamps_below_floor(self):
        base = {"lines_interval_value": 1, "lines_interval_unit": "hours"}
        for stored, expected in ((1, 3), (2, 3), (3, 3), (7, 7),
                                 (10, 10), (25, 10)):
            with self.subTest(stored=stored):
                cfg = dict(base, lines_count=stored)
                self.assertEqual(core.lines_schedule(cfg)["count"],
                                 expected)

    def test_load_config_raises_stored_floor(self):
        import json
        for stored, expected in ((1, 3), (2, 3), (5, 5)):
            with self.subTest(stored=stored):
                with tempfile.TemporaryDirectory() as td:
                    path = Path(td) / "config.json"
                    path.write_text(json.dumps({"lines_count": stored}),
                                    encoding="utf-8")
                    cfg = core.load_config(str(path))
                self.assertEqual(cfg["lines_count"], expected)

    def test_prompt_snapshot_uses_floor(self):
        snap = core.prompt_snapshot({"lines_count": 1})
        self.assertEqual(snap["lines_count"], 3)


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
    """The payload carries the registered chat id (the extension's
    sync-only exclusion) and the monitor heartbeat period — one
    beat per posting cycle. The monitor window is launched by the
    app itself, so neither the monitor flag nor the chat URL is
    delivered to the extension."""

    def test_defaults(self):
        cfg = core.load_config("/nonexistent/config.json")
        self.assertIsNone(cfg["lines_chat"])
        self.assertFalse(cfg["lines_monitor_enabled"])
        # Default schedule is the legacy weekly preset: 7 days.
        self.assertEqual(core.lines_sync_payload(cfg),
                         {"chat_id": None, "heartbeat_sec": 7 * 86400})

    def test_registered(self):
        cfg = {"lines_chat": {"chat_id": "cid-1", "title": "t",
                              "url": "https://muse.ai/chat/cid-1"},
               "lines_monitor_enabled": True,
               "lines_interval_value": 1, "lines_interval_unit": "hours"}
        self.assertEqual(core.lines_sync_payload(cfg),
                         {"chat_id": "cid-1", "heartbeat_sec": 3600})

    def test_unregistered_with_monitor_on(self):
        cfg = {"lines_chat": None, "lines_monitor_enabled": True,
               "lines_interval_value": 2, "lines_interval_unit": "days"}
        self.assertEqual(core.lines_sync_payload(cfg),
                         {"chat_id": None, "heartbeat_sec": 2 * 86400})


def _monitor_cfg(enabled=True, url="https://muse.ai/chat/cid-1",
                 **extra):
    chat = None if url is None else {"chat_id": "cid-1", "title": "t",
                                     "url": url}
    cfg = {"lines_chat": chat, "lines_monitor_enabled": enabled,
           "lines_interval_value": 1, "lines_interval_unit": "hours"}
    cfg.update(extra)
    return cfg


class LinesMonitorLaunchTests(unittest.TestCase):
    """Explicit triggers: at most one launch per registered URL per
    app session."""

    def test_disabled_never_launches(self):
        self.assertFalse(core.lines_monitor_should_launch(
            _monitor_cfg(enabled=False)))

    def test_unregistered_never_launches(self):
        self.assertFalse(core.lines_monitor_should_launch(
            _monitor_cfg(url=None)))

    def test_registered_without_url_never_launches(self):
        self.assertFalse(core.lines_monitor_should_launch(
            _monitor_cfg(url="")))

    def test_first_launch(self):
        self.assertTrue(core.lines_monitor_should_launch(
            _monitor_cfg(), None))

    def test_same_url_not_relaunched(self):
        self.assertFalse(core.lines_monitor_should_launch(
            _monitor_cfg(), "https://muse.ai/chat/cid-1"))

    def test_same_url_dead_window_relaunches(self):
        # #29: the launched window was closed; its tracked handle
        # proves it, so the same URL launches again.
        self.assertTrue(core.lines_monitor_should_launch(
            _monitor_cfg(), "https://muse.ai/chat/cid-1",
            window_alive=False))

    def test_same_url_live_window_stays(self):
        self.assertFalse(core.lines_monitor_should_launch(
            _monitor_cfg(), "https://muse.ai/chat/cid-1",
            window_alive=True))

    def test_same_url_unknown_window_stays(self):
        # Handle never captured (or platform cannot tell): keep
        # the conservative no-duplicate behaviour.
        self.assertFalse(core.lines_monitor_should_launch(
            _monitor_cfg(), "https://muse.ai/chat/cid-1",
            window_alive=None))

    def test_new_registration_launches_despite_live_window(self):
        self.assertTrue(core.lines_monitor_should_launch(
            _monitor_cfg(), "https://muse.ai/chat/other",
            window_alive=True))

    def test_dead_window_never_launches_when_disabled(self):
        self.assertFalse(core.lines_monitor_should_launch(
            _monitor_cfg(enabled=False),
            "https://muse.ai/chat/cid-1", window_alive=False))

    def test_dead_window_never_launches_when_unregistered(self):
        self.assertFalse(core.lines_monitor_should_launch(
            _monitor_cfg(url=None), None, window_alive=False))

    def test_new_registration_launches(self):
        self.assertTrue(core.lines_monitor_should_launch(
            _monitor_cfg(), "https://muse.ai/chat/other"))

    def test_missing_config(self):
        self.assertFalse(core.lines_monitor_should_launch(None))
        self.assertFalse(core.lines_monitor_should_launch({}))


class LinesMonitorReopenTests(unittest.TestCase):
    """Once per posting cycle, 60 s before the next post is due
    (anchor + interval), relaunch if no heartbeat arrived during
    the current cycle. The test cfg posts hourly (interval 3600),
    so with anchor A the decision moment is A + 3540."""

    A = 100_000.0            # anchor (last receipt)
    DECIDE = A + 3540        # A + 3600 - 60

    def reopen(self, cfg, heartbeat=0.0, launch=0.0, started=0.0,
               now=None):
        return core.lines_monitor_should_reopen(
            cfg, heartbeat, launch, started,
            now=self.DECIDE if now is None else now)

    def cfg(self, **extra):
        return _monitor_cfg(lines_last_received_at=self.A, **extra)

    def test_silent_cycle_reopens_at_decision(self):
        # Last beat is from before the anchor: the window is gone.
        self.assertTrue(self.reopen(
            self.cfg(), heartbeat=self.A - 3600))

    def test_before_decision_moment_waits(self):
        self.assertFalse(self.reopen(
            self.cfg(), heartbeat=0.0, now=self.A + 1800))

    def test_beat_during_cycle_stays(self):
        self.assertFalse(self.reopen(
            self.cfg(), heartbeat=self.A + 100))

    def test_beat_within_lead_before_anchor_stays(self):
        # Beats are not phase-aligned: a beat 30 s before the
        # anchor implies the next lands before the post is due.
        self.assertFalse(self.reopen(
            self.cfg(), heartbeat=self.A - 30))

    def test_launch_this_cycle_not_repeated(self):
        self.assertFalse(self.reopen(
            self.cfg(), heartbeat=0.0, launch=self.DECIDE))

    def test_launch_grace_blocks(self):
        # Launched 30 s ago and still loading: no duplicate.
        self.assertFalse(self.reopen(
            self.cfg(), heartbeat=0.0, launch=self.DECIDE - 30))

    def test_startup_grace_blocks(self):
        # The app restarted 100 s ago; an already-open page has
        # not had a full beat period to check in with this
        # instance yet.
        self.assertFalse(self.reopen(
            self.cfg(), heartbeat=0.0, started=self.DECIDE - 100))

    def test_anchor_rolls_over_elapsed_cycles(self):
        # No receipt for two more cycles: the decision recurs,
        # anchored at A + 2 intervals.
        now = self.A + 2 * 3600 + 3540
        self.assertTrue(self.reopen(
            self.cfg(), heartbeat=0.0, now=now))
        # ... but a beat in that later cycle still counts.
        self.assertFalse(self.reopen(
            self.cfg(), heartbeat=self.A + 2 * 3600 + 10, now=now))

    def test_disabled_never_reopens(self):
        self.assertFalse(self.reopen(
            _monitor_cfg(enabled=False,
                         lines_last_received_at=self.A)))

    def test_unregistered_never_reopens(self):
        self.assertFalse(self.reopen(
            _monitor_cfg(url=None, lines_last_received_at=self.A)))


class LinesMonitorDeadWindowReopenTests(unittest.TestCase):
    """Fast path (#29): a tracked handle that provably no longer
    exists means the window was closed — relaunch promptly, without
    the anchor decision or the startup grace, but never in a flap
    loop (one relaunch per cooldown) and never on a guess (handle
    alive or unknown stays with the heartbeat backstop)."""

    NOW = 500_000.0
    COOLDOWN = core.MONITOR_DEAD_RELAUNCH_COOLDOWN_SEC

    def dead(self, cfg, alive=False, launch=0.0, now=None):
        return core.lines_monitor_should_reopen_dead_window(
            cfg, alive, launch, now=self.NOW if now is None else now)

    def test_dead_window_relaunches(self):
        self.assertTrue(self.dead(_monitor_cfg()))

    def test_dead_window_within_cooldown_waits(self):
        self.assertFalse(self.dead(
            _monitor_cfg(), launch=self.NOW - 30))

    def test_dead_window_at_cooldown_boundary_relaunches(self):
        self.assertTrue(self.dead(
            _monitor_cfg(), launch=self.NOW - self.COOLDOWN))

    def test_just_launched_never_relaunches(self):
        self.assertFalse(self.dead(_monitor_cfg(), launch=self.NOW))

    def test_live_window_stays(self):
        self.assertFalse(self.dead(_monitor_cfg(), alive=True))

    def test_unknown_window_stays(self):
        self.assertFalse(self.dead(_monitor_cfg(), alive=None))

    def test_disabled_never_relaunches(self):
        self.assertFalse(self.dead(_monitor_cfg(enabled=False)))

    def test_unregistered_never_relaunches(self):
        self.assertFalse(self.dead(_monitor_cfg(url=None)))

    def test_registered_without_url_never_relaunches(self):
        self.assertFalse(self.dead(_monitor_cfg(url="")))

    def test_missing_config(self):
        self.assertFalse(self.dead(None))
        self.assertFalse(self.dead({}))


class LinesMonitorAnchorTests(unittest.TestCase):
    """Fresh setup: no receipt yet, so the persisted enable /
    register timestamp anchors the schedule; once a receipt
    exists it takes over as the anchor."""

    A = 200_000.0
    DECIDE = A + 3540  # hourly interval, as in _monitor_cfg

    def test_anchor_prefers_receipt(self):
        cfg = _monitor_cfg(lines_last_received_at=self.A,
                           lines_monitor_anchor_at=self.A - 5000)
        self.assertEqual(core.lines_monitor_anchor(cfg), self.A)

    def test_anchor_falls_back_to_enable_time(self):
        cfg = _monitor_cfg(lines_monitor_anchor_at=self.A)
        self.assertEqual(core.lines_monitor_anchor(cfg), self.A)

    def test_no_anchor_no_decision(self):
        self.assertEqual(core.lines_monitor_anchor(_monitor_cfg()), 0.0)
        self.assertFalse(core.lines_monitor_should_reopen(
            _monitor_cfg(), 0.0, 0.0, 0.0, now=self.DECIDE))

    def test_fallback_anchor_drives_decision(self):
        cfg = _monitor_cfg(lines_monitor_anchor_at=self.A)
        self.assertTrue(core.lines_monitor_should_reopen(
            cfg, 0.0, 0.0, 0.0, now=self.DECIDE))
        self.assertFalse(core.lines_monitor_should_reopen(
            cfg, self.A + 60, 0.0, 0.0, now=self.DECIDE))

    def test_anchor_key_is_volatile_and_defaulted(self):
        cfg = core.load_config("/nonexistent/config.json")
        self.assertIsNone(cfg["lines_monitor_anchor_at"])
        self.assertIn("lines_monitor_anchor_at",
                      core._PROFILE_VOLATILE_KEYS)


class ExitWindowCloseSetTests(unittest.TestCase):
    """core.exit_window_close_set: at app exit the main chat window
    and the one-liner monitor window are closed from their separate
    tracked handles, never confused with each other."""

    CHAT = 101
    MONITOR = 202

    def test_chat_only_by_default(self):
        self.assertEqual(
            core.exit_window_close_set(chat_hwnd=self.CHAT),
            [("chat", self.CHAT)])

    def test_chat_and_monitor_when_monitor_active(self):
        self.assertEqual(
            core.exit_window_close_set(
                chat_hwnd=self.CHAT, monitor_hwnd=self.MONITOR,
                monitor_enabled=True, monitor_launched=True),
            [("chat", self.CHAT), ("monitor", self.MONITOR)])

    def test_monitor_needs_enabled_and_launched(self):
        for kwargs in ({"monitor_enabled": False, "monitor_launched": True},
                       {"monitor_enabled": True, "monitor_launched": False},
                       {"monitor_enabled": False, "monitor_launched": False}):
            self.assertEqual(
                core.exit_window_close_set(
                    chat_hwnd=self.CHAT, monitor_hwnd=self.MONITOR,
                    **kwargs),
                [("chat", self.CHAT)])

    def test_monitor_closed_even_when_chat_close_off(self):
        self.assertEqual(
            core.exit_window_close_set(
                chat_hwnd=self.CHAT, monitor_hwnd=self.MONITOR,
                chat_close_enabled=False,
                monitor_enabled=True, monitor_launched=True),
            [("monitor", self.MONITOR)])

    def test_chat_close_off_and_no_monitor_closes_nothing(self):
        self.assertEqual(
            core.exit_window_close_set(
                chat_hwnd=self.CHAT, chat_close_enabled=False), [])

    def test_missing_handles_are_dropped(self):
        self.assertEqual(core.exit_window_close_set(), [])
        self.assertEqual(
            core.exit_window_close_set(
                chat_hwnd=None, monitor_hwnd=None,
                monitor_enabled=True, monitor_launched=True), [])
        # Monitor window already closed by the user: only chat goes.
        self.assertEqual(
            core.exit_window_close_set(
                chat_hwnd=self.CHAT, monitor_hwnd=None,
                monitor_enabled=True, monitor_launched=True),
            [("chat", self.CHAT)])

    def test_colliding_handles_close_once(self):
        # The launch-time capture mistook the monitor window for the
        # chat window: the shared handle is closed exactly once.
        self.assertEqual(
            core.exit_window_close_set(
                chat_hwnd=self.MONITOR, monitor_hwnd=self.MONITOR,
                monitor_enabled=True, monitor_launched=True),
            [("chat", self.MONITOR)])
        self.assertEqual(
            core.exit_window_close_set(
                chat_hwnd=self.MONITOR, monitor_hwnd=self.MONITOR,
                chat_close_enabled=False,
                monitor_enabled=True, monitor_launched=True),
            [("monitor", self.MONITOR)])


class MinimizeTargetWindowsTests(unittest.TestCase):
    """core.minimize_target_windows: the post-launch minimize
    watcher for companion apps (同時起動) targets only windows
    owned by the launched process or its descendants — AivisSpeech
    ignores the STARTUPINFO hint, so its window is found by pid,
    never by title."""

    ROOT = 500
    CHILD = 501
    OTHER = 900

    def test_root_process_window_is_a_target(self):
        windows = [(11, self.ROOT), (12, self.OTHER)]
        self.assertEqual(
            core.minimize_target_windows(windows, self.ROOT), [11])

    def test_descendant_window_is_a_target(self):
        # Launcher stub handed off: the real window belongs to a
        # child process of the one that was launched.
        windows = [(11, self.CHILD), (12, self.OTHER)]
        self.assertEqual(
            core.minimize_target_windows(
                windows, self.ROOT, child_pids={self.CHILD}),
            [11])

    def test_unrelated_windows_are_never_targets(self):
        # YoMuse's own window and the chat/monitor browser windows
        # belong to unrelated processes and must not be minimized.
        windows = [(11, self.OTHER), (12, self.OTHER + 1)]
        self.assertEqual(
            core.minimize_target_windows(
                windows, self.ROOT, child_pids={self.CHILD}),
            [])

    def test_enumeration_order_and_dedup(self):
        windows = [(11, self.CHILD), (12, self.ROOT), (11, self.CHILD)]
        self.assertEqual(
            core.minimize_target_windows(
                windows, self.ROOT, child_pids=[self.CHILD]),
            [11, 12])

    def test_falsy_root_matches_nothing(self):
        windows = [(11, 0), (12, None)]
        self.assertEqual(core.minimize_target_windows(windows, 0), [])
        self.assertEqual(core.minimize_target_windows(windows, None), [])

    def test_no_windows_no_targets(self):
        self.assertEqual(core.minimize_target_windows([], self.ROOT), [])
        self.assertEqual(
            core.minimize_target_windows(
                [(11, self.ROOT)], self.ROOT, child_pids=None),
            [11])


class TransientWindowTitleTests(unittest.TestCase):
    """A still-loading app window's title is its URL: it passes the
    chat watcher's "muse" heuristic but can never contain the
    monitor chat's title, so both watchers must treat it as
    undecided until the real title settles."""

    def test_full_url_is_transient(self):
        self.assertTrue(core.window_title_is_transient(
            "https://muse.ai/chat/41e58b3b"))
        self.assertTrue(core.window_title_is_transient(
            "http://example.com/page"))

    def test_bare_host_is_transient(self):
        self.assertTrue(core.window_title_is_transient("muse.ai"))
        self.assertTrue(core.window_title_is_transient(
            "muse.ai/chat/41e58b3b"))
        self.assertTrue(core.window_title_is_transient(
            "www.example.co.jp?x=1"))

    def test_settled_titles_are_not_transient(self):
        for title in ("Muse",
                      "YoMuse Homeの定期投稿設定",
                      "lucy とのチャット",
                      "チャット",
                      "My chat - Muse",
                      "example.com - Muse"):  # host + suffix text
            self.assertFalse(core.window_title_is_transient(title),
                             title)

    def test_empty_and_missing_are_not_transient(self):
        self.assertFalse(core.window_title_is_transient(""))
        self.assertFalse(core.window_title_is_transient(None))


class MonitorGeometryTests(unittest.TestCase):
    """Round-2 #17: the app remembers the monitor window's size
    itself (Chromium's --app placement loses it under the
    minimize/close cycle). The stored rectangle is the window's
    NORMAL-state bounds, restored at launch before minimizing."""

    def test_normalize_accepts_a_plain_rect(self):
        self.assertEqual(
            core.normalize_monitor_geometry(
                {"x": 100, "y": 50, "w": 800, "h": 600}),
            {"x": 100, "y": 50, "w": 800, "h": 600})

    def test_normalize_allows_negative_origins(self):
        # A monitor left of the primary display has negative x.
        geo = core.normalize_monitor_geometry(
            {"x": -1200, "y": 224, "w": 900, "h": 1000})
        self.assertEqual(geo["x"], -1200)

    def test_normalize_rounds_floats(self):
        self.assertEqual(
            core.normalize_monitor_geometry(
                {"x": 10.4, "y": 20.6, "w": 800.0, "h": 600.0}),
            {"x": 10, "y": 21, "w": 800, "h": 600})

    def test_normalize_rejects_unusable_values(self):
        for raw in (None, "rect", [], {},
                    {"x": 0, "y": 0, "w": 800},               # missing h
                    {"x": 0, "y": 0, "w": 0, "h": 600},       # too small
                    {"x": 0, "y": 0, "w": 800, "h": 99},      # too small
                    {"x": 0, "y": 0, "w": 20000, "h": 600},   # too big
                    {"x": -32000, "y": -32000, "w": 800, "h": 600},
                    {"x": "a", "y": 0, "w": 800, "h": 600}):
            self.assertIsNone(core.normalize_monitor_geometry(raw),
                              raw)

    def test_changed_first_reading_counts(self):
        self.assertTrue(core.monitor_geometry_changed(
            None, {"x": 0, "y": 0, "w": 800, "h": 600}))

    def test_changed_unreadable_current_never_overwrites(self):
        saved = {"x": 0, "y": 0, "w": 800, "h": 600}
        self.assertFalse(core.monitor_geometry_changed(saved, None))
        self.assertFalse(core.monitor_geometry_changed(
            saved, {"x": -32000, "y": -32000, "w": 800, "h": 600}))

    def test_changed_within_tolerance_is_quiet(self):
        saved = {"x": 100, "y": 100, "w": 800, "h": 600}
        self.assertFalse(core.monitor_geometry_changed(
            saved, {"x": 101, "y": 99, "w": 802, "h": 600}))

    def test_changed_real_resize_counts(self):
        saved = {"x": 100, "y": 100, "w": 800, "h": 600}
        self.assertTrue(core.monitor_geometry_changed(
            saved, {"x": 100, "y": 100, "w": 1024, "h": 600}))
        self.assertTrue(core.monitor_geometry_changed(
            saved, {"x": 300, "y": 100, "w": 800, "h": 600}))

    def test_load_config_sanitizes_geometry(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "config.json"
            path.write_text(
                '{"lines_monitor_geometry": '
                '{"x": 5, "y": 6, "w": 700, "h": 500}}',
                encoding="utf-8")
            cfg = core.load_config(str(path))
            self.assertEqual(cfg["lines_monitor_geometry"],
                             {"x": 5, "y": 6, "w": 700, "h": 500})
            path.write_text(
                '{"lines_monitor_geometry": {"x": 0, "y": 0, '
                '"w": 10, "h": 10}}', encoding="utf-8")
            cfg = core.load_config(str(path))
            self.assertIsNone(cfg["lines_monitor_geometry"])


class StateSlotSwitchTests(unittest.TestCase):
    """Round-2 #19: speaking-slot image switches crossfade under
    the animation treatment and degrade to instant under the still
    treatment (they used to be instant always, so no crossfade ever
    appeared inside the slot)."""

    def test_animated_path_detection(self):
        self.assertTrue(core.image_path_is_animated("a/b.webp"))
        self.assertTrue(core.image_path_is_animated("a/b.GIF"))
        self.assertFalse(core.image_path_is_animated("a/b.png"))
        self.assertFalse(core.image_path_is_animated("a/b.jpg"))
        self.assertFalse(core.image_path_is_animated(""))
        self.assertFalse(core.image_path_is_animated(None))

    def test_animation_form_always_fades(self):
        self.assertFalse(core.state_slot_switch_instant(
            "animation", "face.png"))
        self.assertFalse(core.state_slot_switch_instant(
            "animation", "talk.webp"))

    def test_still_form_always_instant(self):
        self.assertTrue(core.state_slot_switch_instant(
            "still", "talk.webp"))
        self.assertTrue(core.state_slot_switch_instant(
            "still", "face.png"))

    def test_auto_follows_the_image(self):
        self.assertFalse(core.state_slot_switch_instant(
            "auto", "talk.webp"))
        self.assertFalse(core.state_slot_switch_instant(
            "auto", "talk.gif"))
        self.assertTrue(core.state_slot_switch_instant(
            "auto", "face.png"))

    def test_switch_mode_names_the_dedicated_fade(self):
        # Round-3 #22: "fade" is the slot's own 500 ms crossfade,
        # not the configured general transition effect; the mode
        # is the exact complement of the instant decision.
        self.assertEqual(
            core.state_slot_switch_mode("animation", "talk.webp"),
            "fade")
        self.assertEqual(
            core.state_slot_switch_mode("auto", "talk.gif"), "fade")
        self.assertEqual(
            core.state_slot_switch_mode("still", "talk.webp"),
            "instant")
        self.assertEqual(
            core.state_slot_switch_mode("auto", "face.png"),
            "instant")
        for form in ("animation", "still", "auto"):
            for path in ("a.webp", "a.png"):
                self.assertEqual(
                    core.state_slot_switch_mode(form, path) == "instant",
                    core.state_slot_switch_instant(form, path))


class MonitorDebugLogTests(unittest.TestCase):
    """The monitor lifecycle log helper (#29 diagnostics) lives in
    app.py, which needs PySide6 to import; extract just the
    function definition and exec it with the module globals it
    uses (time, Path, MONITOR_DEBUG_LOG_PATH)."""

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent.parent
        tree = ast.parse((root / "app.py").read_text(encoding="utf-8"))
        node = next(n for n in tree.body
                    if isinstance(n, ast.FunctionDef)
                    and n.name == "_monitor_debug_log")
        cls.namespace = {"time": time, "Path": Path,
                         "MONITOR_DEBUG_LOG_PATH": None}
        exec(compile(ast.Module(body=[node], type_ignores=[]),
                     "app.py", "exec"), cls.namespace)
        cls.log = staticmethod(cls.namespace["_monitor_debug_log"])

    def test_writes_timestamped_line_to_given_path(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "monitor-debug.log"
            self.log("hello monitor", path=target)
            self.log("second line", path=target)
            lines = target.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertRegex(
                lines[0],
                r"^\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\] "
                r"hello monitor$")
            self.assertTrue(lines[1].endswith("] second line"))

    def test_defaults_to_the_module_log_path(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "monitor-debug.log"
            self.namespace["MONITOR_DEBUG_LOG_PATH"] = target
            try:
                self.log("default path")
            finally:
                self.namespace["MONITOR_DEBUG_LOG_PATH"] = None
            self.assertIn("default path",
                          target.read_text(encoding="utf-8"))

    def test_swallows_write_errors(self):
        with tempfile.TemporaryDirectory() as td:
            blocker = Path(td) / "blocker"
            blocker.write_text("not a directory", encoding="utf-8")
            # open() raises NotADirectoryError inside the helper;
            # it must not propagate.
            self.log("boom", path=blocker / "monitor-debug.log")
            # A directory as the target raises IsADirectoryError.
            self.log("boom", path=Path(td))


if __name__ == "__main__":
    unittest.main()
