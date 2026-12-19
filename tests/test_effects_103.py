"""Ken Burns transition continuity (YoMuse 1.03).

PySide6 is stubbed before importing effects so the real transform and
set_image code runs headlessly everywhere.
"""
import sys
import types
import unittest
from pathlib import Path

for _name in ("PySide6", "PySide6.QtCore", "PySide6.QtGui",
              "PySide6.QtWidgets"):
    sys.modules.setdefault(_name, types.ModuleType(_name))


class _QRectF:
    def __init__(self, x=0, y=0, w=0, h=0):
        if hasattr(x, "x"):
            x, y, w, h = x.x(), x.y(), x.width(), x.height()
        self._x, self._y, self._w, self._h = x, y, w, h

    def x(self):
        return self._x

    def y(self):
        return self._y

    def width(self):
        return self._w

    def height(self):
        return self._h


class _QPixmap:
    def __init__(self, path=None):
        self._null = not path
        self._w, self._h = 800, 1200

    def isNull(self):
        return self._null

    def width(self):
        return self._w

    def height(self):
        return self._h

    def rect(self):
        return _QRectF(0, 0, self._w, self._h)


class _Dummy:
    SmoothPixmapTransform = 1

    def __init__(self, *args, **kwargs):
        pass


class _QWidget:
    def __init__(self, *args, **kwargs):
        pass

    def setMinimumSize(self, *args):
        pass

    def update(self):
        pass


sys.modules["PySide6.QtCore"].QRectF = _QRectF
sys.modules["PySide6.QtCore"].Qt = _Dummy
for _n in ("QColor", "QMovie", "QPainter"):
    setattr(sys.modules["PySide6.QtGui"], _n, _Dummy)
sys.modules["PySide6.QtGui"].QPixmap = _QPixmap
sys.modules["PySide6.QtWidgets"].QWidget = _QWidget
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import effects  # noqa: E402


class _Painter:
    def __init__(self):
        self.calls = []
        self.opacity = 1.0

    def save(self):
        pass

    def restore(self):
        pass

    def setOpacity(self, value):
        self.opacity = value

    def setRenderHint(self, *args):
        pass

    def drawPixmap(self, rect, pix, source):
        self.calls.append((rect.x(), rect.y(),
                           rect.width(), rect.height()))


class KenBurnsContinuity(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0
        self._real_time = effects.time.time
        effects.time.time = lambda: self.now
        self.canvas = effects.FaceCanvas()
        self.canvas.motion = "ken_burns"
        self.canvas.ken_intensity = 10
        self.canvas.fit_mode = "pan_scan"
        self.canvas.transition_effects = ["crossfade"]
        self.canvas.transition_ms = 200
        self.rect = _QRectF(0, 0, 600, 800)

    def tearDown(self):
        effects.time.time = self._real_time

    def _geometry(self, pix, state=None):
        painter = _Painter()
        self.canvas._draw_pixmap(painter, pix, self.rect, state=state)
        return painter.calls[0]

    def test_image_change_keeps_clock_pattern_and_direction(self):
        self.canvas.set_image("a.png")
        started = (self.canvas._image_start, self.canvas._pattern,
                   self.canvas._direction)
        self.now += 18.0
        before = self._geometry(self.canvas._current)
        self.canvas.set_image("b.png")
        self.assertEqual(started, (self.canvas._image_start,
                                   self.canvas._pattern,
                                   self.canvas._direction))
        # Outgoing snapshot and incoming image share the transform:
        # no jump at the start of the crossfade.
        self.assertEqual(before, self._geometry(
            self.canvas._previous, self.canvas._previous_state))
        self.assertEqual(before, self._geometry(self.canvas._current))

    def test_instant_change_is_also_continuous(self):
        # Thinking/speaking changes use instant=True in app.py.
        self.canvas.set_image("a.png")
        self.now += 24.0
        before = self._geometry(self.canvas._current)
        self.canvas.set_image("b.png", instant=True)
        self.assertEqual(before, self._geometry(self.canvas._current))

    def test_every_pattern_is_continuous_across_change(self):
        for pattern in effects.KEN_BURNS_PATTERNS:
            with self.subTest(pattern=pattern):
                self.setUp()
                self.canvas.ken_patterns = [pattern]
                self.canvas.set_image("a.png")
                self.now += 12.0
                before = self._geometry(self.canvas._current)
                self.canvas.set_image("b.png")
                self.assertEqual(before,
                                 self._geometry(self.canvas._current))
                self.tearDown()


class _FakeMovie:
    """Stand-in for QMovie: only currentImage() is used by the
    frame-changed handler."""

    def currentImage(self):
        return object()


class _FramePixmap(_QPixmap):
    @staticmethod
    def fromImage(_image):
        return _QPixmap("frame.png")


class LoopSeamFade(unittest.TestCase):
    """Flow form: a looped animation fades its last frame out over
    the restarted loop (player-side seam smoothing, 1.10)."""

    def setUp(self):
        self.now = 2000.0
        self._real_time = effects.time.time
        effects.time.time = lambda: self.now
        self._real_pixmap = effects.QPixmap
        effects.QPixmap = _FramePixmap
        self.canvas = effects.FaceCanvas()
        self.canvas.flow_mode = True
        self.canvas._movie = _FakeMovie()
        self.canvas._movie_path = "a.webp"
        self.canvas._movie_last_frame = 7
        self.canvas._current = _QPixmap("last.png")

    def tearDown(self):
        effects.time.time = self._real_time
        effects.QPixmap = self._real_pixmap

    def test_wrap_starts_fade_and_opacity_decays(self):
        last = self.canvas._current
        self.canvas._movie_frame_changed(0)
        self.assertIs(self.canvas._seam_pixmap, last)
        self.assertEqual(self.canvas._seam_fade_opacity(), 1.0)
        self.now += effects.SEAM_FADE_MS / 2000.0
        self.assertAlmostEqual(self.canvas._seam_fade_opacity(), 0.5)
        self.now += effects.SEAM_FADE_MS / 1000.0
        self.assertEqual(self.canvas._seam_fade_opacity(), 0.0)
        self.assertIsNone(self.canvas._seam_pixmap)

    def test_cycle_callback_still_fires_on_wrap(self):
        calls = []
        self.canvas.cycle_callback = lambda: calls.append(1)
        self.canvas._movie_frame_changed(0)
        self.assertEqual(calls, [1])
        # Same image kept looping: the seam fade applies as well.
        self.assertIsNotNone(self.canvas._seam_pixmap)

    def test_no_fade_outside_flow_mode(self):
        self.canvas.flow_mode = False
        self.canvas._movie_frame_changed(0)
        self.assertIsNone(self.canvas._seam_pixmap)
        self.assertEqual(self.canvas._seam_fade_opacity(), 0.0)

    def test_no_fade_when_callback_swaps_image(self):
        def swap():
            self.canvas._movie = _FakeMovie()
            self.canvas._movie_path = "other.webp"

        self.canvas.cycle_callback = swap
        self.canvas._movie_frame_changed(0)
        # An image change is covered by set_image itself (its slot
        # fade); the seam fade must not be started on top of it.
        self.assertIsNone(self.canvas._seam_pixmap)

    def test_no_fade_without_wrap(self):
        self.canvas._movie_last_frame = 2
        self.canvas._movie_frame_changed(3)
        self.assertIsNone(self.canvas._seam_pixmap)


class DisplayFormTests(unittest.TestCase):
    """The display form is per-slot config on the canvas: "auto"
    decides per image (a running movie = animation treatment),
    "still" forces the motion treatment, "animation" forces
    play-as-is.  The seam fade and the border-cycle flag follow
    the effective treatment."""

    def setUp(self):
        self.now = 3000.0
        self._real_time = effects.time.time
        effects.time.time = lambda: self.now
        self._real_pixmap = effects.QPixmap
        effects.QPixmap = _FramePixmap
        self.canvas = effects.FaceCanvas()
        self.canvas._current = _QPixmap("last.png")

    def tearDown(self):
        effects.time.time = self._real_time
        effects.QPixmap = self._real_pixmap

    def _arm_movie(self):
        self.canvas._movie = _FakeMovie()
        self.canvas._movie_path = "a.webp"
        self.canvas._movie_last_frame = 7

    def test_default_form_is_auto(self):
        self.assertEqual(self.canvas.form_mode, "auto")
        # No movie running: a still gets the still treatment.
        self.assertFalse(self.canvas.animation_treatment)
        self.assertFalse(self.canvas.animation_fx_active)

    def test_auto_treats_movie_as_animation(self):
        self._arm_movie()
        self.assertTrue(self.canvas.animation_treatment)
        self.assertTrue(self.canvas.animation_fx_active)
        # ... and the loop seam fade applies in auto mode too.
        self.canvas._movie_frame_changed(0)
        self.assertIsNotNone(self.canvas._seam_pixmap)

    def test_manual_still_forces_motion_treatment_on_movie(self):
        self._arm_movie()
        self.canvas.form_mode = "still"
        self.assertFalse(self.canvas.animation_treatment)
        self.assertFalse(self.canvas.animation_fx_active)
        self.canvas._movie_frame_changed(0)
        self.assertIsNone(self.canvas._seam_pixmap)

    def test_manual_animation_on_still_has_no_border_fx(self):
        # Play-as-is is forced, but the border colour cycle is an
        # animation-side effect: no movie, no cycle.
        self.canvas.form_mode = "animation"
        self.assertTrue(self.canvas.animation_treatment)
        self.assertFalse(self.canvas.animation_fx_active)

    def test_flow_mode_property_compat(self):
        self.canvas.flow_mode = True
        self.assertEqual(self.canvas.form_mode, "animation")
        self.assertTrue(self.canvas.flow_mode)
        self.canvas.flow_mode = False
        self.assertEqual(self.canvas.form_mode, "still")
        self.assertFalse(self.canvas.flow_mode)


class SlotFadeSwitchTests(unittest.TestCase):
    """Round-3 #22/#28: a state-slot switch under the animation
    treatment runs the slot's DEDICATED crossfade — the fade
    overlay at 500 ms — never the configured general transition
    effect/duration (which round 2 mistakenly routed it through,
    so the speaking slot wiped/zoomed at the user's transition
    settings)."""

    def setUp(self):
        self.now = 4000.0
        self._real_time = effects.time.time
        effects.time.time = lambda: self.now
        self.canvas = effects.FaceCanvas()
        self.canvas.form_mode = "animation"
        # A configured general effect + duration that must NOT be
        # used for the slot switch.
        self.canvas.transition_effects = ["wipe"]
        self.canvas.transition_ms = 3000
        self.canvas.set_image("a.png", instant=True)

    def tearDown(self):
        effects.time.time = self._real_time

    def test_fade_duration_is_500ms(self):
        self.assertEqual(effects.SLOT_FADE_MS, 500)
        self.assertEqual(effects.SEAM_FADE_MS, 500)

    def test_slot_fade_uses_overlay_not_general_transition(self):
        outgoing = self.canvas._current
        self.canvas.set_image("b.png", slot_fade=True)
        # No general transition was armed (no outgoing snapshot
        # for the wipe/zoom machinery)...
        self.assertTrue(self.canvas._previous.isNull())
        # ...the dedicated overlay carries the outgoing frame and
        # decays over SLOT_FADE_MS.
        self.assertIs(self.canvas._seam_pixmap, outgoing)
        self.assertEqual(self.canvas._seam_fade_opacity(), 1.0)
        self.now += effects.SLOT_FADE_MS / 2000.0
        self.assertAlmostEqual(self.canvas._seam_fade_opacity(), 0.5)
        self.now += effects.SLOT_FADE_MS / 1000.0
        self.assertEqual(self.canvas._seam_fade_opacity(), 0.0)
        self.assertIsNone(self.canvas._seam_pixmap)

    def test_plain_change_still_uses_general_transition(self):
        self.canvas.set_image("b.png")
        self.assertFalse(self.canvas._previous.isNull())
        self.assertIsNone(self.canvas._seam_pixmap)


if __name__ == "__main__":
    unittest.main()
