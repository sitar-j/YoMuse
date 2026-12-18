"""Focused tests for the 1.03 one-liner category gate (core only).

Stdlib unittest, no GUI and no network:

    python -m unittest discover -s tests -v
"""
import json
import math
import random
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import core  # noqa: E402


def epoch(year, month, day, hour=12, minute=0, second=0):
    """Local epoch seconds, matching core's localtime convention."""
    return time.mktime((year, month, day, hour, minute, second, 0, 0, -1))


def line(text, **raw):
    raw.setdefault("text", text)
    normalized = core.normalize_line(raw)
    assert normalized is not None, raw
    return normalized


def make_store(*raw_lines):
    """A LinesStore with exactly these lines (no default-file fallback)."""
    store = core.LinesStore.__new__(core.LinesStore)
    store.path = Path(tempfile.gettempdir()) / "yomuse-test-lines.json"
    store.extra_enabled = False
    store.lines = [l for l in (core.normalize_line(r) for r in raw_lines) if l]
    store.seen_hashes = []
    store._bag = []
    store._bag_cycle = set()
    store._last_id = None
    return store


def gate(l):
    return l["category"], l["conditions"], l["scene"]


DRY_DAY = {"scene": "daytime", "season": "winter",
           "weather": {"clear"}, "states": {"idle"}}
RAIN_NIGHT = {"scene": "night", "season": "winter",
              "weather": {"rain", "cold"}, "states": {"idle", "long_idle"}}


class ContractTests(unittest.TestCase):
    def test_categories_and_condition_options(self):
        self.assertEqual(core.CATEGORIES,
                         ["base", "time", "season", "weather", "state"])
        self.assertEqual(core.CONDITION_OPTIONS, {
            "base": [],
            "time": ["morning", "daytime", "evening", "night", "weekend"],
            "season": ["spring", "summer", "autumn", "winter"],
            "weather": ["clear", "cloudy", "fog", "rain", "snow",
                        "thunder", "hot", "cold"],
            "state": ["idle", "thinking", "speaking", "long_idle"],
        })
        self.assertEqual(core.LONG_IDLE_SECONDS, 30 * 60)

    def test_normalized_shape(self):
        l = line("雨だね", category="weather", conditions=["rain"])
        self.assertEqual(list(l), ["id", "text", "emotion", "category",
                                   "conditions", "scene", "scope", "locked",
                                   "enabled"])


class NormalizationTests(unittest.TestCase):
    def test_v1_any_missing_and_invalid_scene_are_base(self):
        for raw in ({"text": "a", "emotion": "neutral", "scene": "any"},
                    {"text": "a", "emotion": "neutral"},
                    {"text": "a", "scene": "midnight"},
                    {"text": "a", "category": "base", "scene": "any"}):
            with self.subTest(raw=raw):
                self.assertEqual(gate(core.normalize_line(raw)),
                                 ("base", [], "any"))

    def test_v1_scene_becomes_time_even_without_or_with_base_category(self):
        for raw in ({"text": "a", "emotion": "smile", "scene": "morning"},
                    {"text": "a", "category": "base", "scene": "morning"},
                    {"text": "a", "category": "base", "conditions": [],
                     "scene": "morning"},
                    {"text": "a", "category": "nonsense",
                     "scene": "morning"}):
            with self.subTest(raw=raw):
                self.assertEqual(gate(core.normalize_line(raw)),
                                 ("time", ["morning"], "morning"))

    def test_explicit_conditions_deduped_in_option_order_invalid_dropped(self):
        l = line("a", category="weather",
                 conditions=["cold", "rain", "rain", "bogus", 42, None],
                 scene="morning")  # conditions win over the legacy scene
        self.assertEqual(gate(l), ("weather", ["rain", "cold"], "any"))

    def test_every_category_accepts_its_conditions(self):
        cases = [("time", ["weekend", "morning"], ["morning", "weekend"]),
                 ("season", ["winter", "spring"], ["spring", "winter"]),
                 ("weather", ["thunder"], ["thunder"]),
                 ("state", ["long_idle", "thinking"],
                  ["thinking", "long_idle"])]
        for category, given, expected in cases:
            with self.subTest(category=category):
                l = line("a", category=category, conditions=given)
                self.assertEqual((l["category"], l["conditions"]),
                                 (category, expected))

    def test_single_time_condition_keeps_scene_multi_does_not(self):
        self.assertEqual(gate(line("a", category="time",
                                   conditions=["night"])),
                         ("time", ["night"], "night"))
        self.assertEqual(gate(line("a", category="time",
                                   conditions=["morning", "night"])),
                         ("time", ["morning", "night"], "any"))

    def test_old_decorative_category_keeps_prior_behaviour(self):
        # Pre-1.03 the category was a label; only the scene gated.
        self.assertEqual(gate(line("a", category="season", scene="night")),
                         ("time", ["night"], "night"))
        self.assertEqual(gate(line("a", category="weather", scene="any")),
                         ("base", [], "any"))
        self.assertEqual(gate(line("a", category="state",
                                   conditions=["bogus"], scene="evening")),
                         ("time", ["evening"], "evening"))
        self.assertEqual(gate(line("a", category="weather", conditions=[])),
                         ("base", [], "any"))

    def test_time_any_or_empty_falls_back_to_scene_then_base(self):
        self.assertEqual(gate(line("a", category="time",
                                   conditions=["any"], scene="night")),
                         ("time", ["night"], "night"))
        self.assertEqual(gate(line("a", category="time", conditions=["any"])),
                         ("base", [], "any"))
        self.assertEqual(gate(line("a", category="time", conditions=[],
                                   scene="weekend")),
                         ("time", ["weekend"], "weekend"))
        self.assertEqual(gate(line("a", category="time", conditions=[])),
                         ("base", [], "any"))
        # "any" anywhere in the list is not a restriction.
        self.assertEqual(gate(line("a", category="time",
                                   conditions=["morning", "any"],
                                   scene="night")),
                         ("time", ["night"], "night"))
        self.assertEqual(gate(line("a", category="time",
                                   conditions=["morning", "any"])),
                         ("base", [], "any"))

    def test_base_never_keeps_conditions(self):
        self.assertEqual(gate(line("a", category="base",
                                   conditions=["rain", "morning"])),
                         ("base", [], "any"))

    def test_conditions_of_another_category_do_not_leak(self):
        self.assertEqual(gate(line("a", category="season",
                                   conditions=["rain"], scene="night")),
                         ("time", ["night"], "night"))

    def test_single_string_condition_is_tolerated(self):
        self.assertEqual(gate(line("a", category="weather",
                                   conditions="rain")),
                         ("weather", ["rain"], "any"))

    def test_identity_fields_preserved(self):
        l = core.normalize_line({
            "id": "keep-me", "text": "  やっほー  ", "emotion": "joy",
            "category": "state", "conditions": ["long_idle"],
            "locked": True, "enabled": False})
        self.assertEqual(l, {"id": "keep-me", "text": "やっほー",
                             "emotion": "joy", "category": "state",
                             "conditions": ["long_idle"], "scene": "any",
                             "scope": "public",
                             "locked": True, "enabled": False})

    def test_normalization_is_idempotent(self):
        # Conditions are authoritative on reload, multi-time included.
        raws = [{"text": "a"},
                {"text": "a", "scene": "morning"},
                {"text": "a", "category": "time",
                 "conditions": ["morning", "weekend"]},
                {"text": "a", "category": "weather",
                 "conditions": ["rain", "cold"], "scene": "morning"},
                {"text": "a", "category": "season", "conditions": ["winter"]},
                {"text": "a", "category": "state",
                 "conditions": ["idle", "long_idle"], "locked": True},
                {"text": "a", "category": "weather", "scene": "night"}]
        for raw in raws:
            with self.subTest(raw=raw):
                once = core.normalize_line(raw)
                self.assertEqual(core.normalize_line(dict(once)), once)
                if once["category"] != "base":
                    self.assertTrue(once["conditions"])

    def test_invalid_lines_still_rejected(self):
        self.assertIsNone(core.normalize_line({"text": "  "}))
        self.assertIsNone(core.normalize_line({"text": "x" * 201}))
        self.assertIsNone(core.normalize_line("just text"))


class SeasonTests(unittest.TestCase):
    def test_boundaries(self):
        cases = [((2026, 1, 15), "winter"), ((2026, 2, 28), "winter"),
                 ((2026, 3, 1), "spring"), ((2026, 5, 31), "spring"),
                 ((2026, 6, 1), "summer"), ((2026, 8, 31), "summer"),
                 ((2026, 9, 1), "autumn"), ((2026, 11, 30), "autumn"),
                 ((2026, 12, 1), "winter"), ((2026, 12, 31), "winter")]
        for (y, m, d), expected in cases:
            with self.subTest(date=(y, m, d)):
                self.assertEqual(core.current_season(epoch(y, m, d)),
                                 expected)


class WeatherTests(unittest.TestCase):
    def test_code_groups(self):
        groups = {"clear": (0, 1), "cloudy": (2, 3), "fog": (45, 48),
                  "rain": (51, 53, 55, 61, 63, 65, 80, 81, 82),
                  "snow": (71, 73, 75, 77, 85, 86),
                  "thunder": (95, 96, 99)}
        for expected, codes in groups.items():
            for code in codes:
                with self.subTest(code=code):
                    self.assertEqual(
                        core.weather_conditions({"code": code, "temp": 18}),
                        {expected})

    def test_every_labelled_weather_code_is_mapped(self):
        for code in core.WEATHER_CODES:
            with self.subTest(code=code):
                self.assertTrue(
                    core.weather_conditions({"code": code, "temp": 18}))

    def test_temperature_thresholds_and_coexistence(self):
        self.assertEqual(core.weather_conditions({"code": 0, "temp": 30}),
                         {"clear", "hot"})
        self.assertEqual(core.weather_conditions({"code": 0, "temp": 29.9}),
                         {"clear"})
        self.assertEqual(core.weather_conditions({"code": 61, "temp": 5}),
                         {"rain", "cold"})
        self.assertEqual(core.weather_conditions({"code": 61, "temp": 5.1}),
                         {"rain"})
        self.assertEqual(core.weather_conditions({"code": 71, "temp": -3}),
                         {"snow", "cold"})

    def test_unavailable_or_invalid_is_empty(self):
        for data in (None, {}, [], "rain", 61,
                     {"code": "61", "temp": "hot"},
                     {"code": None, "temp": None},
                     {"code": True, "temp": True},
                     {"code": math.nan, "temp": math.inf},
                     {"code": 1234, "temp": 18}):
            with self.subTest(data=data):
                self.assertEqual(core.weather_conditions(data), set())

    def test_unknown_code_still_lets_temperature_count(self):
        self.assertEqual(core.weather_conditions({"code": 66, "temp": 2}),
                         {"cold"})


class ContextTests(unittest.TestCase):
    def test_context_shape(self):
        # 2026-12-17 is a Thursday.
        ctx = core.line_context(now=epoch(2026, 12, 17, 19),
                                weather={"code": 61, "temp": 4},
                                state="idle")
        self.assertEqual(ctx, {"scene": "evening", "season": "winter",
                               "weather": {"rain", "cold"},
                               "states": {"idle"}, "state": "idle",
                               "mode": None})

    def test_no_weather_data_means_no_weather_conditions(self):
        self.assertEqual(core.line_context(now=epoch(2026, 7, 15))["weather"],
                         set())

    def test_weekend_scene_is_unchanged(self):
        # 2026-12-19 is a Saturday: daytime is weekend, morning is not.
        self.assertEqual(core.line_context(now=epoch(2026, 12, 19, 13))
                         ["scene"], "weekend")
        self.assertEqual(core.line_context(now=epoch(2026, 12, 19, 8))
                         ["scene"], "morning")

    def test_long_idle_threshold(self):
        now = epoch(2026, 12, 17, 19)
        for elapsed, expected in ((29 * 60 + 59, {"idle"}),
                                  (30 * 60, {"idle", "long_idle"}),
                                  (5 * 3600, {"idle", "long_idle"}),
                                  (-60, {"idle"})):  # clock skew
            with self.subTest(elapsed=elapsed):
                ctx = core.line_context(now=now, state="idle",
                                        state_since=now - elapsed)
                self.assertEqual(ctx["states"], expected)

    def test_long_idle_needs_a_usable_start_and_an_idle_app(self):
        now = epoch(2026, 12, 17, 19)
        for since in (None, "long ago", math.nan, True):
            with self.subTest(state_since=since):
                self.assertEqual(core.line_context(
                    now=now, state="idle", state_since=since)["states"],
                    {"idle"})
        for state in ("thinking", "speaking"):
            with self.subTest(state=state):
                self.assertEqual(core.line_context(
                    now=now, state=state,
                    state_since=now - 86400)["states"], {state})

    def test_direct_long_idle_and_unknown_state(self):
        now = epoch(2026, 12, 17, 19)
        ctx = core.line_context(now=now, state="long_idle")
        self.assertEqual((ctx["state"], ctx["states"]),
                         ("idle", {"idle", "long_idle"}))
        ctx = core.line_context(now=now, state="dancing",
                                state_since=now - 86400)
        self.assertEqual((ctx["state"], ctx["states"]), (None, set()))


class EligibilityTests(unittest.TestCase):
    def test_base_always_passes_but_disabled_never_does(self):
        self.assertTrue(core.line_eligible(line("a"), {}))
        self.assertTrue(core.line_eligible(line("a"), None))
        self.assertFalse(core.line_eligible(line("a", enabled=False),
                                            DRY_DAY))
        self.assertFalse(core.line_eligible(
            line("a", category="weather", conditions=["rain"],
                 enabled=False), RAIN_NIGHT))

    def test_each_gate(self):
        cases = [
            (line("a", scene="daytime"), DRY_DAY, True),
            (line("a", scene="night"), DRY_DAY, False),
            (line("a", category="season", conditions=["winter"]),
             DRY_DAY, True),
            (line("a", category="season", conditions=["summer"]),
             DRY_DAY, False),
            (line("a", category="weather", conditions=["rain"]),
             RAIN_NIGHT, True),
            (line("a", category="weather", conditions=["rain"]),
             DRY_DAY, False),
            (line("a", category="state", conditions=["long_idle"]),
             RAIN_NIGHT, True),
            (line("a", category="state", conditions=["long_idle"]),
             DRY_DAY, False),
            (line("a", category="state", conditions=["thinking"]),
             RAIN_NIGHT, False),
        ]
        for l, ctx, expected in cases:
            with self.subTest(line=gate(l), context=ctx):
                self.assertIs(core.line_eligible(l, ctx), expected)

    def test_multi_select_is_any_of(self):
        self.assertTrue(core.line_eligible(
            line("a", category="time", conditions=["morning", "night"]),
            RAIN_NIGHT))
        self.assertTrue(core.line_eligible(
            line("a", category="weather", conditions=["snow", "cold"]),
            RAIN_NIGHT))
        self.assertFalse(core.line_eligible(
            line("a", category="weather", conditions=["snow", "hot"]),
            RAIN_NIGHT))
        self.assertTrue(core.line_eligible(
            line("a", category="season", conditions=["summer", "winter"]),
            DRY_DAY))
        # long_idle keeps idle, so a plain idle line still shows.
        self.assertTrue(core.line_eligible(
            line("a", category="state", conditions=["idle"]), RAIN_NIGHT))

    def test_unavailable_context_keeps_gated_lines_out(self):
        bare = {"scene": "daytime", "season": "winter",
                "weather": set(), "states": set()}
        for l in (line("a", category="weather", conditions=["clear"]),
                  line("a", category="state", conditions=["idle"])):
            with self.subTest(line=gate(l)):
                self.assertFalse(core.line_eligible(l, bare))

    def test_unnormalized_junk_is_not_repaired_or_fatal(self):
        for l in ({"category": "weather", "conditions": []},
                  {"category": "weather"},
                  {"category": "mood", "conditions": ["rain"]},
                  {"category": "weather", "conditions": [{}]},
                  None, "a"):
            with self.subTest(line=l):
                self.assertFalse(core.line_eligible(l, RAIN_NIGHT))


class PickTests(unittest.TestCase):
    def test_empty_eligible_pool_never_falls_back(self):
        store = make_store(
            {"text": "rain", "category": "weather", "conditions": ["rain"]},
            {"text": "night", "scene": "night"},
            {"text": "summer", "category": "season",
             "conditions": ["summer"]},
            {"text": "off", "enabled": False})
        for _ in range(5):
            self.assertIsNone(store.pick(DRY_DAY, random.Random(1)))
        self.assertIn(store.pick(RAIN_NIGHT, random.Random(1))["text"],
                      ("rain", "night"))

    def test_only_eligible_lines_are_ever_picked(self):
        store = make_store(
            {"text": "base"},
            {"text": "rain", "category": "weather", "conditions": ["rain"]},
            {"text": "snow", "category": "weather", "conditions": ["snow"]},
            {"text": "thinking", "category": "state",
             "conditions": ["thinking"]})
        rng = random.Random(7)
        picked = {store.pick(RAIN_NIGHT, rng)["text"] for _ in range(30)}
        self.assertEqual(picked, {"base", "rain"})

    def test_shuffle_bag_exhausts_before_repeating(self):
        store = make_store({"text": "a"}, {"text": "b"}, {"text": "c"})
        rng = random.Random(3)
        first = [store.pick(DRY_DAY, rng)["text"] for _ in range(3)]
        self.assertEqual(sorted(first), ["a", "b", "c"])
        self.assertNotEqual(store.pick(DRY_DAY, rng)["text"], first[-1])

    def test_bag_respects_the_gate_at_pick_time(self):
        store = make_store(
            {"text": "base"},
            {"text": "rain", "category": "weather", "conditions": ["rain"]})
        base_id, rain_id = (l["id"] for l in store.lines)
        # Rain line next in the bag, but it stopped raining.
        store._bag = [base_id, rain_id]
        self.assertEqual(store.pick(DRY_DAY, random.Random(1))["text"],
                         "base")
        # Bag holding nothing but ineligible / stale ids refills.
        store._bag = ["gone", rain_id]
        self.assertEqual(store.pick(DRY_DAY, random.Random(1))["text"],
                         "base")
        store._bag = ["gone"]
        self.assertIn(store.pick(RAIN_NIGHT, random.Random(1))["text"],
                      ("base", "rain"))

    def test_newly_eligible_line_joins_the_current_bag(self):
        store = make_store(
            {"text": "a"}, {"text": "b"}, {"text": "c"},
            {"text": "rain", "category": "weather",
             "conditions": ["rain"]})
        rng = random.Random(5)
        first = store.pick(DRY_DAY, rng)["text"]
        rest = [store.pick(RAIN_NIGHT, rng)["text"] for _ in range(3)]
        self.assertEqual(sorted([first] + rest),
                         ["a", "b", "c", "rain"])

    def test_bag_survives_a_context_with_nothing_eligible(self):
        store = make_store(
            {"text": "rain", "category": "weather", "conditions": ["rain"]})
        self.assertIsNone(store.pick(DRY_DAY, random.Random(1)))
        self.assertEqual(store.pick(RAIN_NIGHT, random.Random(1))["text"],
                         "rain")

    def test_scene_string_is_backward_compatible(self):
        store = make_store(
            {"text": "base"},
            {"text": "morning", "scene": "morning"},
            {"text": "night", "scene": "night"},
            {"text": "winter", "category": "season",
             "conditions": ["winter"]},
            {"text": "summer", "category": "season",
             "conditions": ["summer"]},
            {"text": "rain", "category": "weather", "conditions": ["rain"]},
            {"text": "idle", "category": "state", "conditions": ["idle"]})
        with mock.patch.object(core, "current_season",
                               return_value="winter"):
            rng = random.Random(11)
            # Scene plus the clock's season; weather/state were never
            # told to us, so those lines stay out.
            picked = {store.pick("morning", rng)["text"] for _ in range(40)}
            self.assertEqual(picked, {"base", "morning", "winter"})
            store._bag = []
            picked = {store.pick("any", rng)["text"] for _ in range(20)}
            self.assertEqual(picked, {"base", "winter"})
            store._bag = []
            picked = {store.pick("bogus", rng)["text"] for _ in range(20)}
            self.assertEqual(picked, {"base", "winter"})

    def test_scene_string_with_nothing_eligible_is_none(self):
        store = make_store(
            {"text": "rain", "category": "weather", "conditions": ["rain"]},
            {"text": "idle", "category": "state", "conditions": ["idle"]})
        with mock.patch.object(core, "current_season",
                               return_value="winter"):
            self.assertIsNone(store.pick("morning", random.Random(1)))

    def test_none_context_uses_line_context(self):
        store = make_store(
            {"text": "rain", "category": "weather", "conditions": ["rain"]})
        with mock.patch.object(core, "line_context",
                               return_value=dict(RAIN_NIGHT)) as ctx:
            self.assertEqual(store.pick(rng=random.Random(1))["text"], "rain")
            ctx.assert_called_once_with()

    def test_bad_context_type_is_a_programming_error(self):
        store = make_store({"text": "base"})
        with self.assertRaises(TypeError):
            store.pick(42)

    def test_rng_is_honoured(self):
        raws = [{"text": t} for t in "abcdef"]
        sequences = []
        for _ in range(2):
            store = make_store(*raws)
            rng = random.Random(99)
            sequences.append([store.pick(DRY_DAY, rng)["text"]
                              for _ in range(6)])
        self.assertEqual(sequences[0], sequences[1])


class StoreTests(unittest.TestCase):
    def test_locked_lines_are_protected(self):
        store = make_store({"text": "keep", "locked": True},
                           {"text": "free"})
        keep = store.lines[0]["id"]
        self.assertFalse(store.delete(keep))
        self.assertFalse(store.update(keep, {"text": "changed"}))
        report = store.import_lines(
            [{"text": "keep", "category": "weather",
              "conditions": ["rain"]},
             {"text": "new"}], mode="replace")
        self.assertEqual((report["removed"], report["skipped_locked"],
                          report["added"]), (1, 1, 1))
        self.assertEqual([l["text"] for l in store.lines], ["keep", "new"])
        self.assertEqual(gate(store.lines[0]), ("base", [], "any"))

    def test_import_v1_and_new_together(self):
        store = make_store()
        report = store.import_lines([
            {"text": "v1 any", "emotion": "neutral", "scene": "any"},
            {"text": "v1 morning", "emotion": "smile", "scene": "morning"},
            {"text": "old label", "category": "season", "scene": "night"},
            {"text": "rain", "category": "weather",
             "conditions": ["rain", "cold"]},
            {"text": "alone", "category": "state",
             "conditions": ["long_idle"]},
            {"text": "winter", "category": "season",
             "conditions": ["winter"]},
            {"text": "rain", "category": "weather",
             "conditions": ["snow"]},          # duplicate text
            {"text": ""},                       # invalid
        ])
        self.assertEqual((report["added"], report["skipped_duplicate"],
                          report["invalid"]), (6, 1, 1))
        by_text = {l["text"]: gate(l) for l in store.lines}
        self.assertEqual(by_text, {
            "v1 any": ("base", [], "any"),
            "v1 morning": ("time", ["morning"], "morning"),
            "old label": ("time", ["night"], "night"),
            "rain": ("weather", ["rain", "cold"], "any"),
            "alone": ("state", ["long_idle"], "any"),
            "winter": ("season", ["winter"], "any"),
        })

    def test_update_gate_fields_do_not_leak(self):
        store = make_store({"text": "a", "scene": "morning"})
        lid = store.lines[0]["id"]
        # Text-only edit keeps the gate.
        self.assertTrue(store.update(lid, {"text": "b"}))
        self.assertEqual(gate(store.lines[0]),
                         ("time", ["morning"], "morning"))
        # New-UI edit to base, with no scene sent: the old morning
        # scene must not resurrect the gate.
        self.assertTrue(store.update(
            lid, {"category": "base", "conditions": []}))
        self.assertEqual(gate(store.lines[0]), ("base", [], "any"))
        self.assertTrue(store.update(
            lid, {"category": "weather", "conditions": ["rain", "snow"]}))
        self.assertEqual(gate(store.lines[0]),
                         ("weather", ["rain", "snow"], "any"))
        # Legacy scene-only edit drops the old conditions.
        self.assertTrue(store.update(lid, {"scene": "night"}))
        self.assertEqual(gate(store.lines[0]), ("time", ["night"], "night"))
        # Bare category change starts clean rather than keeping night.
        self.assertTrue(store.update(lid, {"category": "season"}))
        self.assertEqual(gate(store.lines[0]), ("base", [], "any"))

    def test_save_and_reload_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "lines.json"
            path.write_text(json.dumps({"version": 1, "lines": [
                {"text": "v1", "emotion": "neutral", "scene": "morning"},
                {"text": "multi", "category": "time",
                 "conditions": ["morning", "weekend"]},
                {"text": "rain", "category": "weather",
                 "conditions": ["rain", "cold"], "locked": True},
                {"text": "alone", "category": "state",
                 "conditions": ["long_idle"], "enabled": False},
            ]}, ensure_ascii=False), encoding="utf-8")
            store = core.LinesStore(path)
            store.save()
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["version"], 1)  # additive fields only
            self.assertEqual(core.LinesStore(path).lines, store.lines)
            self.assertEqual(gate(store.lines[1]),
                             ("time", ["morning", "weekend"], "any"))

    def test_v1_prompts_are_unchanged(self):
        # Superseded in 1.04: prompts now carry category/conditions
        # (see tests/test_lines_104.py); the v1 *receiver* format is
        # unchanged, which the other tests in this file cover.
        cfg = dict(core.DEFAULT_CONFIG, avatar_name="lucy", language="ja")
        for prompt in (core.definition_prompt(cfg),
                       core.download_prompt(cfg)):
            self.assertIn('"category"', prompt)
            self.assertIn('"conditions"', prompt)
            self.assertNotIn('"scene"', prompt)


class ManualRowDefectTests(unittest.TestCase):
    def test_blank_rows_get_unique_stable_ids_and_delete_targets_one(self):
        store = make_store({"text": "existing"})
        first = store.add_blank()
        second = store.add_blank()
        self.assertNotEqual(first["id"], second["id"])
        self.assertNotEqual(first["id"], core.line_id(""))
        self.assertNotEqual(second["id"], core.line_id(""))
        first["text"] = "season test"
        second["text"] = "later test"
        ids = (first["id"], second["id"])
        self.assertTrue(store.delete(second["id"]))
        self.assertEqual([l["text"] for l in store.lines],
                         ["existing", "season test"])
        self.assertEqual(store.lines[1]["id"], ids[0])

    def test_blank_and_whitespace_lines_are_never_eligible(self):
        store = make_store()
        blank = store.add_blank()
        spaces = store.add_blank()
        spaces["text"] = "   "
        self.assertFalse(core.line_eligible(blank, DRY_DAY))
        self.assertFalse(core.line_eligible(spaces, DRY_DAY))
        self.assertIsNone(store.pick(DRY_DAY, random.Random(1)))
        store.lines.append(line("real"))
        for _ in range(5):
            self.assertEqual(store.pick(DRY_DAY, random.Random(1))["text"],
                             "real")

    def test_duplicate_ids_repaired_on_load_locked_keeps_id(self):
        raw = {"version": 1, "seen_hashes": ["seen-1"], "lines": [
            {"id": core.line_id(""), "text": "manual one"},
            {"id": core.line_id(""), "text": "manual two"},
            {"id": core.line_id(""), "text": "locked", "locked": True},
        ]}
        repaired = []
        with tempfile.TemporaryDirectory() as folder:
            for name in ("a.json", "b.json"):
                path = Path(folder) / name
                path.write_text(json.dumps(raw), encoding="utf-8")
                store = core.LinesStore(path)
                repaired.append([l["id"] for l in store.lines])
                self.assertEqual(len(set(repaired[-1])), 3)
                self.assertEqual(store.lines[2]["id"], core.line_id(""))
                self.assertEqual(store.seen_hashes, ["seen-1"])
                # Hash-based import de-duplication is untouched.
                report = store.import_lines([{"text": "new"}],
                                            source_hash="seen-1")
                self.assertTrue(report["already_seen"])
                self.assertEqual(report["added"], 0)
            self.assertEqual(repaired[0], repaired[1])  # deterministic
            self.assertTrue(store.delete(store.lines[1]["id"]))
            self.assertEqual([l["text"] for l in store.lines],
                             ["manual one", "locked"])

    def test_import_and_add_repair_colliding_ids(self):
        store = make_store({"id": "same", "text": "existing"})
        report = store.import_lines([
            {"id": "same", "text": "imported"},
            {"id": "same", "text": "imported two"}])
        self.assertEqual(report["added"], 2)
        added = store.add({"id": "same", "text": "manual dialog"})
        self.assertIsNotNone(added)
        self.assertEqual(len({l["id"] for l in store.lines}), 4)
        self.assertEqual(store.lines[0]["id"], "same")
        self.assertTrue(store.delete(added["id"]))
        self.assertEqual([l["text"] for l in store.lines],
                         ["existing", "imported", "imported two"])


if __name__ == "__main__":
    unittest.main()
