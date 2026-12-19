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

# Animation treatment only: the slot crossfade duration.  One
# mechanism, one length (500 ms — round-3 #28: 600 felt neither
# here nor there to J): at a loop wrap the outgoing frame stays on
# screen fading out over whatever comes next — the restarted loop
# (the seam case: the fade hides the jump even for assets whose
# first/last frames differ) or a different image the slot picked
# (the switch case).  This fade is the state slot's DEDICATED
# crossfade (#22): it never borrows the configured general
# transition effect or its duration, which belong to face/emotion
# changes.
SEAM_FADE_MS = 500
SLOT_FADE_MS = SEAM_FADE_MS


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
        self._previous_state = None  # outgoing image's transform state
        self._transition_start = 0.0
        self._image_start = time.time()
        self._pattern = "linear"
        self._direction = (random.uniform(-1, 1), random.uniform(-1, 1))
        self._motion_started = False
        self.bob_scale = 1.0
        self.bob_dy = 0.0
        # Display form of the slot on screen, set by the app:
        # "auto" (decide per image — stills get the motion effects,
        # animations play as-is), "still" （静止画用効果, force the
        # motion treatment) or "animation" （アニメーション用効果,
        # force play-as-is: no Ken Burns, no breathing, no speaking
        # bob layered on top).
        self.form_mode = "auto"
        self.placeholder = ""
        self._movie = None
        self._movie_path = None
        self._movie_last_frame = -1
        # Called with no arguments each time the current animation
        # completes one full loop (frame number wraps to the start).
        # The app uses it to rotate multi-image state slots.
        self.cycle_callback = None
        # Loop-seam fade (animation treatment only): the pre-wrap
        # frame kept as a fading overlay over the restarted loop,
        # and when it began.
        self._seam_pixmap = None
        self._seam_start = None

    # ----------------------------------------------- display form
    @property
    def animation_treatment(self):
        """True when the current image is treated as an animation:
        played as-is, with no Ken Burns / breathing / bob on top.
        The "animation" form forces it, the "still" form forbids
        it, and "auto" decides per image (a running QMovie means
        the image is animated)."""
        if self.form_mode == "animation":
            return True
        if self.form_mode == "still":
            return False
        return self._movie is not None

    @property
    def animation_fx_active(self):
        """True while an animated image is shown under the animation
        treatment — the app cycles the face frame's border colour
        in this state (animation-side effect)."""
        return self.animation_treatment and self._movie is not None

    @property
    def flow_mode(self):
        """Legacy alias: the effective play-as-is treatment."""
        return self.animation_treatment

    @flow_mode.setter
    def flow_mode(self, value):
        self.form_mode = "animation" if value else "still"

    # ---------------------------------------------------------- API
    def _stop_movie(self):
        if self._movie is not None:
            self._movie.stop()
            self._movie.deleteLater()
            self._movie = None
            self._movie_path = None
        self._movie_last_frame = -1
        self._seam_pixmap = None
        self._seam_start = None

    # ------------------------------------------------- loop seam
    def _begin_seam_fade(self, pixmap):
        """Start the seam crossfade from ``pixmap`` (the last frame
        of the loop that just ended) over the restarted animation."""
        self._seam_pixmap = pixmap
        self._seam_start = time.time()

    def _seam_fade_opacity(self, now=None):
        """Opacity of the loop-seam overlay, 0 when no fade is live.

        Only the animation treatment smooths the seam: the still
        treatment layers Ken Burns / breathing / bob over the loop
        anyway, so the hard cut there is part of the existing look
        and stays untouched."""
        if not self.animation_treatment or self._seam_pixmap is None \
                or self._seam_start is None:
            return 0.0
        if now is None:
            now = time.time()
        progress = (now - self._seam_start) * 1000.0 / SEAM_FADE_MS
        if progress >= 1.0:
            self._seam_pixmap = None
            self._seam_start = None
            return 0.0
        return 1.0 - _ease(progress)

    def _movie_frame_changed(self, _frame):
        if self._movie is None:
            return
        wrapped = 0 <= _frame < self._movie_last_frame
        movie_before = self._movie
        path_before = self._movie_path
        last_pix = self._current
        if wrapped and self.cycle_callback is not None:
            try:
                self.cycle_callback()
            except Exception:
                pass
        self._movie_last_frame = _frame
        if self._movie is None:
            return
        if wrapped and self.animation_treatment \
                and self._movie is movie_before \
                and self._movie_path == path_before \
                and not last_pix.isNull():
            # The same animation looped under the animation
            # treatment: fade its last frame out over the restarted
            # loop so the seam does not jump. When the cycle
            # callback swapped the image on this wrap instead, the
            # switch is covered by set_image's slot fade — the same
            # overlay, started by the switch itself — so no seam
            # fade is started here either way.
            self._begin_seam_fade(last_pix)
        pix = QPixmap.fromImage(self._movie.currentImage())
        if not pix.isNull():
            self._current = pix
            self.update()

    def set_image(self, path, instant=False, slot_fade=False):
        if path and path == self._movie_path and self._movie is not None:
            return
        # The outgoing frame, kept for the slot crossfade before
        # _stop_movie clears the fade state.
        outgoing = self._current
        self._stop_movie()
        pix = QPixmap(path) if path else QPixmap()
        if pix.isNull():
            self._previous = QPixmap()
            self._previous_state = None
            self._current = QPixmap()
            self.update()
            return
        if slot_fade:
            # State-slot switch under the animation treatment: no
            # general transition (whatever effect/duration the user
            # configured for face changes) — the dedicated slot
            # crossfade below carries the switch instead.
            instant = True
        if not instant and not self._current.isNull() and self.transition_effects:
            candidates = [e for e in self.transition_effects
                          if e != self._active_transition] \
                or list(self.transition_effects)
            self._active_transition = random.choice(candidates)
            self._previous = self._current
            # Snapshot before the new image's start time / pattern /
            # direction replace the live ones below, so the outgoing
            # image keeps its own transform through the transition
            # instead of warping to the incoming image's.
            self._previous_state = self._transform_state()
            self._transition_start = time.time()
        else:
            self._previous = QPixmap()
            self._previous_state = None
        self._current = pix
        # Animated GIF/WebP: QMovie supplies each frame. Under the
        # still treatment the breathing/Ken Burns/bob painting
        # applies on top; under the animation treatment (the "auto"
        # default for animated images) frames play as-is.
        if path and Path(path).suffix.lower() in (".gif", ".webp"):
            movie = QMovie(path)
            if movie.isValid() and movie.frameCount() != 1:
                self._movie = movie
                self._movie_path = path
                movie.frameChanged.connect(self._movie_frame_changed)
                movie.start()
            else:
                movie.deleteLater()
        if not self._motion_started:
            # Start the Ken Burns clock once. It is deliberately NOT
            # reset on later image changes: keeping the outgoing
            # image's snapshot fixed was not enough, because the
            # incoming image restarted at its pattern's t=0 crop and
            # the crossfade still jumped/warped to that crop (and
            # instant thinking/speaking changes jumped outright).
            # One continuous clock/pattern/direction gives both
            # images the same transform through every change.
            self._image_start = time.time()
            self._pattern = random.choice(
                list(self.ken_patterns or KEN_BURNS_PATTERNS))
            self._direction = (random.uniform(-1, 1),
                               random.uniform(-1, 1))
            self._motion_started = True
        if slot_fade and not outgoing.isNull():
            # The dedicated slot crossfade: the outgoing image
            # fades out over the incoming one (a still frame or
            # the new animation's frames) through the same overlay
            # the loop-seam fade uses — one mechanism for seam and
            # switch alike, SLOT_FADE_MS long.
            self._begin_seam_fade(outgoing)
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
        if self._pattern not in self.ken_patterns:
            self._pattern = self.ken_patterns[0]
        tr = cfg.get("transition", {})
        effects = tr.get("effects")
        if not isinstance(effects, list):
            old = tr.get("effect", "crossfade")
            effects = [] if old == "none" else [old]
        self.transition_effects = [e for e in effects
                                   if e in TRANSITION_EFFECTS]
        self.transition_ms = tr.get("duration_ms", 200)

    # ------------------------------------------------------- motion
    def _transform_state(self):
        """Snapshot everything that places the live image, so an
        outgoing image can keep its exact transform through a
        transition. Breathing phase (wall clock) and the speaking
        bob are deliberately not in here: both are global, so the
        outgoing and incoming images share them."""
        return {"image_start": self._image_start,
                "pattern": self._pattern,
                "direction": self._direction,
                "motion": self.motion,
                "ken_intensity": self.ken_intensity,
                "fit_mode": self.fit_mode}

    def _ken_transform(self, t, state):
        """Return (scale, dx_ratio, dy_ratio) at cycle position t 0..1."""
        if state["motion"] != "ken_burns":
            return 1.0, 0.0, 0.0
        amp = 0.02 + state["ken_intensity"] * 0.012   # zoom amount
        pan = 0.008 + state["ken_intensity"] * 0.006  # pan amount
        e = _ease(t)
        dx, dy = state["direction"]
        pattern = state["pattern"]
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
                     extra_scale=1.0, offset_x=0.0, state=None):
        if pix.isNull():
            return
        if state is None:  # live image; outgoing one passes its snapshot
            state = self._transform_state()
        cycle = 24.0  # seconds per Ken Burns cycle, ping-pong
        now = time.time()
        elapsed = now - state["image_start"]
        phase = (elapsed % (cycle * 2)) / cycle
        t = phase if phase <= 1.0 else 2.0 - phase
        if self.animation_treatment:
            # Play the (animated) image as-is: identity transform and
            # no bob, whatever the motion settings say.
            scale, dx, dy = 1.0, 0.0, 0.0
            bob_scale, bob_dy = 1.0, 0.0
        else:
            scale, dx, dy = self._ken_transform(t, state)
            if state["motion"] == "breathing":
                # Original avatar-page motion: a slow, subtle 8-second breath.
                breath = 0.5 - 0.5 * math.cos(
                    (now % 8.0) / 8.0 * 2 * math.pi)
                scale *= 1.0 + 0.012 * breath
                dy -= 0.004 * breath
            bob_scale, bob_dy = self.bob_scale, self.bob_dy
        scale *= bob_scale * extra_scale
        w, h = rect.width(), rect.height()
        pan_scan = state["fit_mode"] != "letterbox"
        if pan_scan:  # fill, crop overflow
            base = max(w / pix.width(), h / pix.height())
        else:
            base = min(w / pix.width(), h / pix.height())
        dw, dh = pix.width() * base * scale, pix.height() * base * scale
        if pan_scan:
            # Never smaller than the frame, whatever the combined
            # motion/bob/transition scale came to (normally a no-op:
            # every factor is >= 1).
            cover = max(1.0, w / dw, h / dh)
            dw, dh = dw * cover, dh * cover
        x = rect.x() + (w - dw) / 2 + dx * w
        y = rect.y() + (h - dh) / 2 + dy * h + bob_dy * h
        if pan_scan:
            # Pan, breathing dy and bob can ask for more travel than
            # the current zoom's overflow allows (e.g. edge_scan pans
            # 1.5x the pan amount against half the zoom overflow), so
            # stop at the frame edge instead of showing background.
            # dw >= w and dh >= h above, so each interval is valid.
            x = max(rect.x() + w - dw, min(rect.x(), x))
            y = max(rect.y() + h - dh, min(rect.y(), y))
        # Transition offset goes on after the clamp: slide must still
        # carry the images in and out of the frame.
        x += offset_x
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
                self._previous_state = None
                progress = 1.0
        e = _ease(progress)

        if self._previous.isNull() or progress >= 1.0:
            self._draw_pixmap(painter, self._current, rect)
            # Animation-treatment slot fade overlay: the outgoing
            # frame fades out over what replaced it — the restarted
            # loop (seam) or the next image (switch).  _draw_pixmap
            # uses the identity transform under the animation
            # treatment, so the fade adds no Ken Burns / bob /
            # scale of its own.
            seam_opacity = self._seam_fade_opacity()
            if seam_opacity > 0.0:
                self._draw_pixmap(painter, self._seam_pixmap, rect,
                                  seam_opacity)
        elif effect == "crossfade":
            self._draw_pixmap(painter, self._previous, rect, 1.0 - e,
                              state=self._previous_state)
            self._draw_pixmap(painter, self._current, rect, e)
        elif effect == "zoom":
            self._draw_pixmap(painter, self._previous, rect, 1.0 - e,
                              extra_scale=1.0 + 0.15 * e,
                              state=self._previous_state)
            self._draw_pixmap(painter, self._current, rect, e,
                              extra_scale=1.15 - 0.15 * e)
        elif effect == "wipe":
            self._draw_pixmap(painter, self._previous, rect,
                              state=self._previous_state)
            painter.save()
            painter.setClipRect(QRectF(rect.x(), rect.y(),
                                       rect.width() * e, rect.height()))
            self._draw_pixmap(painter, self._current, rect)
            painter.restore()
        elif effect == "slide":
            self._draw_pixmap(painter, self._previous, rect,
                              offset_x=-rect.width() * e,
                              state=self._previous_state)
            self._draw_pixmap(painter, self._current, rect,
                              offset_x=rect.width() * (1.0 - e))
        elif effect == "grid":
            self._draw_pixmap(painter, self._previous, rect,
                              state=self._previous_state)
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
            self._draw_pixmap(painter, self._previous, rect,
                              state=self._previous_state)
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
                self._draw_pixmap(painter, self._previous, rect,
                                  state=self._previous_state)
                painter.fillRect(rect, QColor(0, 0, 0, int(255 * progress * 2)))
            else:
                self._draw_pixmap(painter, self._current, rect)
                painter.fillRect(rect,
                                 QColor(0, 0, 0, int(255 * (1 - progress) * 2)))
        else:
            self._draw_pixmap(painter, self._current, rect)
        painter.end()
