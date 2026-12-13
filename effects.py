"""Avatar face canvas: Ken Burns + transition effects.

Ported in spirit from CinematicSlideshow (by J): Ken Burns patterns
(linear/arc/wave/spiral_in/zigzag/edge_scan) and transition effects
(crossfade/zoom/wipe/grid/shutter/slide/fade_black), reimplemented
for PySide6 custom painting. Free to use; respect to Muse.
"""
import math
import random
from pathlib import Path
import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QMovie, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

KEN_BURNS_PATTERNS = ["linear", "arc", "wave", "spiral_in", "zigzag",
                      "edge_scan"]
TRANSITION_EFFECTS = ["crossfade", "zoom", "wipe", "grid", "shutter",
                      "slide", "fade_black"]


def _ease(t):
    return 0.5 - 0.5 * math.cos(max(0.0, min(1.0, t)) * math.pi)


class FaceCanvas(QWidget):
    """Paints the avatar image with fit mode, Ken Burns motion,
    speaking bob, and transition effects between images."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(120, 120)
        self.fit_mode = "pan_scan"      # pan_scan | letterbox
        self.motion = "breathing"       # breathing | ken_burns | none
        self.ken_intensity = 3          # 1..10
        self.ken_patterns = list(KEN_BURNS_PATTERNS)
        self.transition_effects = ["crossfade"]
        self.transition_ms = 600
        self._active_transition = "crossfade"
        self._current = QPixmap()
        self._previous = QPixmap()
        self._transition_start = 0.0
        self._image_start = time.time()
        self._pattern = "linear"
        self._direction = (random.uniform(-1, 1), random.uniform(-1, 1))
        self.bob_scale = 1.0
        self.bob_dy = 0.0
        self.placeholder = ""
        self._movie = None
        self._movie_path = None

    # ---------------------------------------------------------- API
    def _stop_movie(self):
        if self._movie is not None:
            self._movie.stop()
            self._movie.deleteLater()
            self._movie = None
            self._movie_path = None

    def _movie_frame_changed(self, _frame):
        if self._movie is None:
            return
        pix = QPixmap.fromImage(self._movie.currentImage())
        if not pix.isNull():
            self._current = pix
            self.update()

    def set_image(self, path, instant=False):
        if path and path == self._movie_path and self._movie is not None:
            return
        self._stop_movie()
        pix = QPixmap(path) if path else QPixmap()
        if pix.isNull():
            self._previous = QPixmap()
            self._current = QPixmap()
            self.update()
            return
        if not instant and not self._current.isNull() and self.transition_effects:
            candidates = [e for e in self.transition_effects
                          if e != self._active_transition] \
                or list(self.transition_effects)
            self._active_transition = random.choice(candidates)
            self._previous = self._current
            self._transition_start = time.time()
        else:
            self._previous = QPixmap()
        self._current = pix
        # Animated GIF/WebP: QMovie supplies each frame; the existing
        # breathing/Ken Burns/bob/transition painting applies on top.
        if path and Path(path).suffix.lower() in (".gif", ".webp"):
            movie = QMovie(path)
            if movie.isValid() and movie.frameCount() != 1:
                self._movie = movie
                self._movie_path = path
                movie.frameChanged.connect(self._movie_frame_changed)
                movie.start()
            else:
                movie.deleteLater()
        self._image_start = time.time()
        candidates = [p for p in self.ken_patterns if p != self._pattern] \
            or list(self.ken_patterns or KEN_BURNS_PATTERNS)
        self._pattern = random.choice(candidates)
        self._direction = (random.uniform(-1, 1), random.uniform(-1, 1))
        self.update()

    def configure(self, cfg):
        self.fit_mode = cfg.get("image_fit", "pan_scan")
        self.motion = cfg.get("avatar_motion", "breathing")
        if self.motion not in ("breathing", "ken_burns", "none"):
            self.motion = "breathing"
        kb = cfg.get("ken_burns", {})
        self.ken_intensity = kb.get("intensity", 3)
        patterns = kb.get("patterns") or []
        self.ken_patterns = [p for p in patterns
                             if p in KEN_BURNS_PATTERNS] \
            or list(KEN_BURNS_PATTERNS)
        tr = cfg.get("transition", {})
        effects = tr.get("effects")
        if not isinstance(effects, list):
            old = tr.get("effect", "crossfade")
            effects = [] if old == "none" else [old]
        self.transition_effects = [e for e in effects
                                   if e in TRANSITION_EFFECTS]
        self.transition_ms = tr.get("duration_ms", 200)

    # ------------------------------------------------------- motion
    def _ken_transform(self, t):
        """Return (scale, dx_ratio, dy_ratio) at cycle position t 0..1."""
        if self.motion != "ken_burns":
            return 1.0, 0.0, 0.0
        amp = 0.02 + self.ken_intensity * 0.012   # zoom amount
        pan = 0.008 + self.ken_intensity * 0.006  # pan amount
        e = _ease(t)
        dx, dy = self._direction
        pattern = self._pattern
        if pattern == "arc":
            angle = e * math.pi
            return (1.0 + amp * math.sin(angle),
                    pan * math.cos(angle) * dx,
                    pan * math.sin(angle) * dy)
        if pattern == "wave":
            return (1.0 + amp * e,
                    pan * math.sin(e * math.pi * 2) * dx,
                    pan * (e - 0.5) * dy)
        if pattern == "spiral_in":
            angle = e * math.pi * 1.5
            r = pan * (1.0 - e)
            return (1.0 + amp * e, r * math.cos(angle), r * math.sin(angle))
        if pattern == "zigzag":
            tri = abs((e * 3) % 2 - 1) - 0.5
            return (1.0 + amp * e, pan * 2 * tri * dx, pan * (e - 0.5) * dy)
        if pattern == "edge_scan":
            return (1.0 + amp, pan * 3 * (e - 0.5) * (1 if dx >= 0 else -1),
                    pan * 0.5 * (e - 0.5) * dy)
        # linear: slow zoom in (or out) with a gentle drift
        zoom_in = dx >= 0
        scale = 1.0 + amp * (e if zoom_in else 1.0 - e)
        return scale, pan * (e - 0.5) * dx, pan * (e - 0.5) * dy

    def _draw_pixmap(self, painter, pix, rect, opacity=1.0,
                     extra_scale=1.0, offset_x=0.0):
        if pix.isNull():
            return
        cycle = 24.0  # seconds per Ken Burns cycle, ping-pong
        elapsed = time.time() - self._image_start
        phase = (elapsed % (cycle * 2)) / cycle
        t = phase if phase <= 1.0 else 2.0 - phase
        scale, dx, dy = self._ken_transform(t)
        if self.motion == "breathing":
            # Original avatar-page motion: a slow, subtle 8-second breath.
            breath = 0.5 - 0.5 * math.cos(
                (time.time() % 8.0) / 8.0 * 2 * math.pi)
            scale *= 1.0 + 0.012 * breath
            dy -= 0.004 * breath
        scale *= self.bob_scale * extra_scale
        w, h = rect.width(), rect.height()
        if self.fit_mode == "letterbox":
            base = min(w / pix.width(), h / pix.height())
        else:  # pan_scan: fill, crop overflow
            base = max(w / pix.width(), h / pix.height())
        dw, dh = pix.width() * base * scale, pix.height() * base * scale
        x = rect.x() + (w - dw) / 2 + dx * w + offset_x
        y = rect.y() + (h - dh) / 2 + dy * h + self.bob_dy * h
        painter.save()
        painter.setOpacity(max(0.0, min(1.0, opacity)))
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawPixmap(QRectF(x, y, dw, dh), pix, QRectF(pix.rect()))
        painter.restore()

    # -------------------------------------------------------- paint
    def paintEvent(self, event):
        painter = QPainter(self)
        rect = QRectF(self.rect())
        # rounded-corner clip to match the frame
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        path.addRoundedRect(rect, 27, 27)
        painter.setClipPath(path)
        painter.fillRect(rect, QColor("#000000")
                         if self.fit_mode == "letterbox"
                         else QColor("#05070f"))
        if self._current.isNull():
            painter.setPen(QColor("#e8ecf8"))
            painter.drawText(rect, Qt.AlignCenter, self.placeholder)
            painter.end()
            return

        effect = self._active_transition
        progress = 1.0
        if not self._previous.isNull() and self.transition_ms > 0:
            progress = (time.time() - self._transition_start) * 1000 \
                / self.transition_ms
            if progress >= 1.0:
                self._previous = QPixmap()
                progress = 1.0
        e = _ease(progress)

        if self._previous.isNull() or progress >= 1.0:
            self._draw_pixmap(painter, self._current, rect)
        elif effect == "crossfade":
            self._draw_pixmap(painter, self._previous, rect, 1.0 - e)
            self._draw_pixmap(painter, self._current, rect, e)
        elif effect == "zoom":
            self._draw_pixmap(painter, self._previous, rect, 1.0 - e,
                              extra_scale=1.0 + 0.15 * e)
            self._draw_pixmap(painter, self._current, rect, e,
                              extra_scale=1.15 - 0.15 * e)
        elif effect == "wipe":
            self._draw_pixmap(painter, self._previous, rect)
            painter.save()
            painter.setClipRect(QRectF(rect.x(), rect.y(),
                                       rect.width() * e, rect.height()))
            self._draw_pixmap(painter, self._current, rect)
            painter.restore()
        elif effect == "slide":
            self._draw_pixmap(painter, self._previous, rect,
                              offset_x=-rect.width() * e)
            self._draw_pixmap(painter, self._current, rect,
                              offset_x=rect.width() * (1.0 - e))
        elif effect == "grid":
            self._draw_pixmap(painter, self._previous, rect)
            cols, rows = 6, 8
            cw, ch = rect.width() / cols, rect.height() / rows
            for r in range(rows):
                for c in range(cols):
                    delay = (r * cols + c) / (cols * rows) * 0.6
                    local = max(0.0, min(1.0, (progress - delay) / 0.4))
                    if local <= 0:
                        continue
                    painter.save()
                    painter.setClipRect(QRectF(rect.x() + c * cw,
                                               rect.y() + r * ch,
                                               cw * local, ch))
                    self._draw_pixmap(painter, self._current, rect)
                    painter.restore()
        elif effect == "shutter":
            self._draw_pixmap(painter, self._previous, rect)
            bands = 8
            bh = rect.height() / bands
            for i in range(bands):
                painter.save()
                painter.setClipRect(QRectF(rect.x(), rect.y() + i * bh,
                                           rect.width(), bh * e))
                self._draw_pixmap(painter, self._current, rect)
                painter.restore()
        elif effect == "fade_black":
            if progress < 0.5:
                self._draw_pixmap(painter, self._previous, rect)
                painter.fillRect(rect, QColor(0, 0, 0, int(255 * progress * 2)))
            else:
                self._draw_pixmap(painter, self._current, rect)
                painter.fillRect(rect,
                                 QColor(0, 0, 0, int(255 * (1 - progress) * 2)))
        else:
            self._draw_pixmap(painter, self._current, rect)
        painter.end()
