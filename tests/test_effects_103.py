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


if __name__ == "__main__":
    unittest.main()
