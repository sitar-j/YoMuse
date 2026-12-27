#!/usr/bin/env python3
"""YoMuse Home — avatar residence app (PySide6).

Chat stays in the browser (YoMuse + login); this app is the avatar
window, the local state server, the simultaneous-app launcher, the
hitokoto editor, and the settings/explanation UI.

Run:  python app.py            (normal)
      python app.py --no-chat  (skip opening the chat window)
"""
import html
import json
import os
import shutil
import random
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import (QLibraryInfo, QLocale, QTime, Qt, QStandardPaths,
                            QTimer, QTranslator, Signal, QObject, QLockFile)
from PySide6.QtGui import (QAction, QColor, QFont, QFontDatabase,
                           QIcon, QLinearGradient, QPainter, QPalette,
                           QPixmap, QRadialGradient, QTextDocument)
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDialog,
    QDoubleSpinBox, QFileDialog, QFormLayout,
    QFrame, QGraphicsDropShadowEffect, QGridLayout, QHeaderView, QGroupBox, QHBoxLayout,
    QInputDialog, QLabel, QLayout,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
    QPushButton, QRadioButton, QScrollArea, QSizePolicy, QSpinBox,
    QStackedWidget, QStyle, QStyledItemDelegate, QStyleOptionViewItem,
    QTimeEdit,
    QSystemTrayIcon, QTableWidget,
    QTableWidgetItem, QTabWidget, QTextEdit, QVBoxLayout, QWidget,
)

import core
import effects
import i18n
import server as state_server

tr = i18n.tr

HERE = (Path(sys.executable).resolve().parent
        if getattr(sys, 'frozen', False)
        else Path(__file__).resolve().parent)
CONFIG_PATH = HERE / "config.json"
APP_NAME = "YoMuse"
GADGET_NAME = "YoMuse Home"
APP_VERSION = "1.12"

# Four layouts only: monitor orientation does not matter, the window
# shape does. 2 columns (face right/left) or 2 rows (face top/bottom).
LAYOUTS = {
    "landscape-1": ("2列（顔は右）", "landscape", 0.6),
    "landscape-2": ("2列（顔は左）", "landscape-rev", 0.6),
    "portrait-2": ("2行（顔は上）", "portrait-stack", 0.7),
    "portrait-3": ("2行（顔は下）", "portrait-stack-rev", 0.7),
}
def normalize_layout_key(key):
    return key if key in LAYOUTS else "landscape-1"
EMOTION_LABELS = i18n.EMOTION_LABELS["ja"]
STATE_LABELS = i18n.STATE_LABELS["ja"]


def emotion_label(emotion):
    return i18n.emotion_label(emotion)


def image_slot_label(slot):
    if slot == "speaking":
        # The speaking state-image slot is presented as 会話中 (the
        # status line's 喋ってる is a different label for the state).
        # Since 1.12 it is the COMMON speaking set: an emotion's own
        # speaking variant wins when registered, this slot is the
        # fallback for every emotion without one.
        return tr("会話中（共通）")
    if core.is_speaking_variant_key(slot):
        return tr("{label}（会話用）",
                  label=emotion_label(core.slot_base_emotion(slot)))
    if slot in core.STATE_IMAGE_STATES:
        return i18n.state_label(slot)
    return emotion_label(slot)


THEME_LABELS = {
    "dark": "Dark", "neon": "Neon", "sunset": "Sunset",
    "moss": "Moss", "abyss": "Abyss", "nord": "Nord",
    "plum": "Plum", "espresso": "Espresso",
    "light": "Light", "sakura": "Sakura", "sand": "Sand",
    "autumn": "Autumn", "aqua": "Aqua", "forest": "Forest",
    "snow": "Snow",
}


def theme_label(name):
    # Theme names are unified in English in every UI language
    # (round-3 #26, J's call): the old list mixed katakana with
    # two Latin-script names (Catppuccin / Nord), which read as
    # inconsistent — so all of them are English, deliberately NOT
    # passed through tr().
    return THEME_LABELS.get(name, name)


def theme_selection_label(selection):
    """Display label for a stored theme selection, including the
    non-theme values (system / random)."""
    if selection == "system":
        return tr("システム設定")
    if selection == "random":
        return tr("ランダム")
    if selection == "random_light":
        return tr("ランダム（ライト）")
    if selection == "random_dark":
        return tr("ランダム（ダーク）")
    return theme_label(selection)


def layout_label(key):
    return tr(LAYOUTS[key][0])


def engine_label(key):
    return tr(core.VOICE_ENGINES[key]["label"])


def make_group(title):
    return QGroupBox(tr(title))


def scroll_wrap(widget):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setWidget(widget)
    return area


def _system_scheme_name():
    """The OS colour scheme as "dark"/"light" (dark when unknown)."""
    app = QApplication.instance()
    if app is not None:
        try:
            scheme = app.styleHints().colorScheme()
            # Qt.ColorScheme: Unknown=0, Light=1, Dark=2
            if int(scheme) == 2:
                return "dark"
            if int(scheme) == 1:
                return "light"
        except Exception:
            pass
        try:
            window = app.palette().window().color()
            return "dark" if window.lightness() < 128 else "light"
        except Exception:
            pass
    return "dark"


_THEME_RESOLUTION = {"key": None, "name": "dark"}


def resolved_theme(cfg):
    """The concrete theme preset currently in effect (core.THEMES
    key) for the stored selection.

    A preset name resolves to itself; "system" follows the OS
    colour scheme; the random selections pick a theme.  The
    resolution is cached per (selection, OS scheme), so a random
    selection re-picks once per launch — and once when the
    selection changes — while every paint within the session
    agrees on one theme."""
    selection = cfg.get("appearance", {}).get("theme", "system")
    scheme = _system_scheme_name() if selection == "system" else None
    key = (selection, scheme)
    if _THEME_RESOLUTION["key"] != key:
        _THEME_RESOLUTION["key"] = key
        _THEME_RESOLUTION["name"] = core.resolve_theme_name(
            selection, scheme or "dark")
    return _THEME_RESOLUTION["name"]


def theme_scheme(cfg):
    """The dark/light scheme of the active theme (for the places
    that only have two variants: indicator arrows, gradient
    defaults)."""
    return core.theme_scheme(resolved_theme(cfg))


def theme_palette(cfg):
    return core.theme_definition(resolved_theme(cfg))


def ensure_indicator_icons():
    check = HERE / "indicator-check.png"
    dot = HERE / "indicator-dot.png"
    arrows = {name: HERE / f"indicator-{name}.png" for name in
              ("arrow-down-dark", "arrow-up-dark",
               "arrow-down-light", "arrow-up-light")}
    if check.exists() and dot.exists() and all(
            a.exists() for a in arrows.values()):
        return
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QImage, QPainter, QPen, QPolygonF
    # Real triangle images: the stylesheet border-triangle trick
    # renders as a solid square on some Windows/Qt combinations.
    for name, path in arrows.items():
        if path.exists():
            continue
        color = "#4fd8e8" if name.endswith("dark") else "#087f96"
        img = QImage(24, 16, QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        painter = QPainter(img)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor(color)); painter.setPen(Qt.NoPen)
        if "down" in name:
            points = [QPointF(3, 4), QPointF(21, 4), QPointF(12, 13)]
        else:
            points = [QPointF(3, 12), QPointF(21, 12), QPointF(12, 3)]
        painter.drawPolygon(QPolygonF(points))
        painter.end()
        img.save(str(path))
    if check.exists() and dot.exists():
        return
    img = QImage(36, 36, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    painter = QPainter(img)
    pen = QPen(QColor("#ffffff")); pen.setWidth(6)
    pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.drawLine(7, 19, 15, 27)
    painter.drawLine(15, 27, 30, 9)
    painter.end()
    img.save(str(check))
    img2 = QImage(36, 36, QImage.Format_ARGB32)
    img2.fill(Qt.transparent)
    painter = QPainter(img2)
    painter.setBrush(QColor("#ffffff")); painter.setPen(Qt.NoPen)
    painter.drawEllipse(10, 10, 16, 16)
    painter.end()
    img2.save(str(dot))


def app_stylesheet(cfg):
    ensure_indicator_icons()
    c = theme_palette(cfg)
    check_icon = (HERE / "indicator-check.png").as_posix()
    dot_icon = (HERE / "indicator-dot.png").as_posix()
    _theme = theme_scheme(cfg)
    arrow_down = (HERE / f"indicator-arrow-down-{_theme}.png").as_posix()
    arrow_up = (HERE / f"indicator-arrow-up-{_theme}.png").as_posix()
    return f"""
        QWidget {{ background:{c['bg']}; color:{c['text']}; font-size:13px; }}
        QPushButton {{ background:{c['surface2']}; color:{c['text']};
                      border:1px solid {c['border']};
                      border-radius:8px; padding:5px 9px; }}
        QPushButton:hover {{ background:{c['hover']}; border-color:{c['accent2']}; }}
        QPushButton:checked {{ background:{c['hover']}; border-color:{c['accent2']};
                              color:{c['accent2']}; }}
        QPushButton:disabled {{ color:{c['muted']}; }}
        QLineEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTimeEdit {{
            background:{c['surface']}; color:{c['text']};
            border:1px solid {c['border']};
            border-radius:6px; padding:4px 8px; }}
        QSpinBox, QDoubleSpinBox, QTimeEdit {{ padding-right:24px; }}
        QSpinBox::up-button, QDoubleSpinBox::up-button, QTimeEdit::up-button {{
            subcontrol-origin:border; subcontrol-position:top right;
            width:20px; background:{c['surface2']};
            border-left:1px solid {c['border']};
            border-bottom:1px solid {c['border']};
            border-top-right-radius:6px; }}
        QSpinBox::down-button, QDoubleSpinBox::down-button, QTimeEdit::down-button {{
            subcontrol-origin:border; subcontrol-position:bottom right;
            width:20px; background:{c['surface2']};
            border-left:1px solid {c['border']};
            border-bottom-right-radius:6px; }}
        QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
        QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover,
        QTimeEdit::up-button:hover, QTimeEdit::down-button:hover {{
            background:{c['hover']}; }}
        QSpinBox::up-arrow, QDoubleSpinBox::up-arrow, QTimeEdit::up-arrow {{
            image:url("{arrow_up}"); width:10px; height:7px; }}
        QSpinBox::down-arrow, QDoubleSpinBox::down-arrow, QTimeEdit::down-arrow {{
            image:url("{arrow_down}"); width:10px; height:7px; }}
        QCheckBox, QRadioButton {{ background:transparent; color:{c['text']};
                                   spacing:8px; padding:3px 2px; }}
        QCheckBox::indicator, QRadioButton::indicator {{
            width:18px; height:18px;
            background:{c['surface']};
            border:2px solid {c['muted']}; }}
        QCheckBox::indicator {{ border-radius:4px; }}
        QRadioButton::indicator {{ border-radius:10px; }}
        QCheckBox::indicator:hover, QRadioButton::indicator:hover {{
            background:{c['hover']}; border-color:{c['accent2']}; }}
        QCheckBox::indicator:checked {{
            background:{c['accent']}; border-color:{c['accent']};
            image:url("{check_icon}"); }}
        QRadioButton::indicator:checked {{
            background:{c['accent']}; border-color:{c['accent']};
            image:url("{dot_icon}"); }}
        QCheckBox::indicator:checked:hover,
        QRadioButton::indicator:checked:hover {{
            background:{c['accent2']}; border-color:{c['accent2']}; }}
        QCheckBox:checked, QRadioButton:checked {{
            color:{c['accent2']}; font-weight:600; }}
        QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{
            background:{c['surface2']}; border-color:{c['border']}; }}
        QCheckBox:disabled, QRadioButton:disabled {{ color:{c['muted']}; }}
        QComboBox::drop-down {{ subcontrol-origin:border;
                                subcontrol-position:top right; width:24px;
                                background:{c['surface2']};
                                border-left:1px solid {c['border']};
                                border-top-right-radius:6px;
                                border-bottom-right-radius:6px; }}
        QComboBox::down-arrow {{ image:url("{arrow_down}");
                                 width:12px; height:8px; }}
        QListWidget::item:selected {{ background:{c['accent']};
                                      color:#ffffff; }}
        QGroupBox {{ border:1px solid {c['border']}; border-radius:10px;
                    margin-top:10px; padding:10px 8px 8px 8px; }}
        QGroupBox::title {{ subcontrol-origin:margin; left:10px;
                           padding:0 5px; color:{c['accent2']};
                           font-weight:600; }}
        QTableWidget {{ background:{c['surface']}; color:{c['text']};
                       gridline-color:{c['border']}; }}
        QHeaderView::section {{ background:{c['surface2']}; color:{c['text']};
                               border:none; padding:6px; }}
        QTabWidget::pane {{ border:1px solid {c['border']}; }}
        QTabBar::tab {{ background:{c['surface']}; color:{c['text']};
                       padding:6px 12px; }}
        QTabBar::tab:selected {{ background:{c['hover']}; color:{c['accent2']};
                                border-bottom:3px solid {c['accent']}; }}
        QListWidget {{ background:{c['surface']}; color:{c['text']};
                      border:1px solid {c['border']}; border-radius:6px; }}
    """


# The concrete theme most recently applied to the running app
# (apply_app_theme records it).  The settings dialog's 「現在」
# reads this — NOT a resolution of the dialog's pending selection
# (round-3 #24: the two labels moved together because 「現在」
# resolved whatever the dropdowns currently held, so it never
# answered the question it exists for — which theme am I actually
# looking at, e.g. what a random selection picked at launch).
_APPLIED_THEME = {"name": None}


def applied_theme_name(cfg):
    """The concrete theme actually applied right now: the one
    apply_app_theme last put on the app (resolved at launch, or at
    the last Apply/Save that applied one).  Falls back to
    resolving the config when nothing has been applied yet."""
    return _APPLIED_THEME["name"] or resolved_theme(cfg)


def apply_app_theme(cfg):
    app = QApplication.instance()
    if app is not None:
        app.setStyleSheet(app_stylesheet(cfg))
        _APPLIED_THEME["name"] = resolved_theme(cfg)


_QT_TRANSLATORS = []


def refresh_qt_translations():
    """Make Qt's own dialogs follow the app's language.

    QColorDialog / QFileDialog / standard buttons are translated
    by Qt itself (qtbase_*.qm files bundled with PySide6), not by
    the app's i18n.  Load the qtbase translation for the locale the
    app's current language maps to (core.qt_translation_locale);
    a language Qt has no translation for simply keeps the dialogs
    in English — loading fails quietly and nothing breaks."""
    app = QApplication.instance()
    if app is None:
        return
    for translator in _QT_TRANSLATORS:
        app.removeTranslator(translator)
    _QT_TRANSLATORS.clear()
    locale_name = core.qt_translation_locale(
        i18n.current_language(), QLocale.system().name())
    try:
        path = QLibraryInfo.path(
            QLibraryInfo.LibraryPath.TranslationsPath)
    except Exception:
        return
    for base in ("qtbase", "qt"):
        translator = QTranslator(app)
        try:
            if translator.load(f"{base}_{locale_name}", path):
                app.installTranslator(translator)
                _QT_TRANSLATORS.append(translator)
        except Exception:
            pass



class HubBridge(QObject):
    """Thread-safe bridge from the HTTP server into Qt."""
    snapshot = Signal(dict)
    lines_received = Signal(object)
    weather = Signal(object)
    chat_geometry = Signal(dict)
    chat_hwnd = Signal(object)
    lines_monitor_hwnd = Signal(object)
    update_available = Signal(dict)


def app_icon_path(cfg):
    """Standard avatar image if registered, otherwise the YoMuse icon."""
    paths = core.emotion_image_paths(cfg, "neutral")
    if paths:
        return paths[0]
    for generic in (HERE / "icon.png",
                    HERE / "extension" / "icons" / "icon128.png"):
        if generic.exists():
            return str(generic)
    return None


class AboutDialog(QDialog):
    """About YoMuse / YoMuse Home."""

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle(tr("このソフトウェアについて"))
        self.resize(520, 460)
        layout = QVBoxLayout(self)
        icon = QLabel()
        icon.setAlignment(Qt.AlignCenter)
        icon_path = app_icon_path(cfg)
        if icon_path:
            pix = QPixmap(icon_path)
            if not pix.isNull():
                icon.setPixmap(pix.scaled(
                    96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout.addWidget(icon)
        title = QLabel(APP_NAME)
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size:32px; font-weight:700;")
        layout.addWidget(title)
        subtitle = QLabel(GADGET_NAME)
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("font-size:18px;")
        layout.addWidget(subtitle)
        version = QLabel(tr("バージョン {version}", version=APP_VERSION))
        version.setAlignment(Qt.AlignCenter)
        layout.addWidget(version)
        credit = QLabel(tr("制作者: sitarj と lucy"))
        credit.setAlignment(Qt.AlignCenter)
        layout.addWidget(credit)
        description = QLabel(tr(
            "Museのチャットを読み上げ、アバターの住処（ガジェット）に"
            "状態と感情を伝えるソフトウェアです。"))
        description.setWordWrap(True)
        description.setAlignment(Qt.AlignLeft)
        layout.addWidget(description)
        details = QLabel(tr(
            "ブラウザ拡張: YoMuse {version}\n"
            "ガジェット: YoMuse Home {version}\n\n"
            "ローカル音声エンジンを使う場合、読み上げテキストは"
            "このPC内のエンジンにだけ送られます。感情解析も"
            "ブラウザ拡張内で行われ、本文はガジェットへ送られません。\n\n"
            "ライセンス: MIT License", version=APP_VERSION))
        details.setWordWrap(True)
        details.setAlignment(Qt.AlignLeft)
        layout.addWidget(details)
        credit = QLabel(tr(
            "Ken Burns／切替エフェクトは {link} から移植しています。",
            link='<a href="https://github.com/sitar-j/Cinematic_Slideshow">'
                 'Cinematic Slideshow</a>'))
        credit.setWordWrap(True)
        credit.setAlignment(Qt.AlignLeft)
        credit.setOpenExternalLinks(True)
        layout.addWidget(credit)
        thanks = QLabel(tr(
            "Muse と、その開発チームへの感謝と敬意を込めて。"))
        thanks.setWordWrap(True)
        thanks.setAlignment(Qt.AlignLeft)
        layout.addWidget(thanks)
        link = QLabel(
            '<a href="https://github.com/sitar-j/YoMuse">'
            'github.com/sitar-j/YoMuse</a>')
        link.setAlignment(Qt.AlignCenter)
        link.setOpenExternalLinks(True)
        layout.addWidget(link)
        layout.addStretch(1)
        close = QPushButton(tr("閉じる"))
        close.clicked.connect(self.accept)
        layout.addWidget(close)


# --------------------------------------------------------------- dialogs
class LinesEditor(QDialog):
    def __init__(self, store, cfg, parent=None):
        super().__init__(parent)
        self.store = store
        self.cfg = cfg
        self.setWindowTitle(tr("ひとこと編集"))
        self.resize(980, 560)
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            [tr("本文"), tr("カテゴリ"), tr("感情"), tr("条件"), tr("公開範囲"), tr("ロック"), tr("有効"), ""])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for col, width in [(1, 100), (2, 90), (3, 190), (4, 110), (5, 48), (6, 48), (7, 40)]:
            self.table.setColumnWidth(col, width)
        self.table.itemChanged.connect(self._cell_changed)
        layout.addWidget(self.table)
        plus = QPushButton("+")
        plus.setFixedWidth(48)
        plus.clicked.connect(self.add_blank_line)
        layout.addWidget(plus)
        row = QHBoxLayout()
        for label, fn in [
                          (tr("ロック解除"), self.toggle_lock),
                          (tr("貼り付けインポート"), self.paste_import),
                          (tr("ファイルインポート"), self.file_import),
                          (tr("エクスポート"), self.export_lines),
                          (tr("適用"), self.apply_lines),
                          (tr("閉じる"), self.accept)]:
            btn = QPushButton(label)
            btn.clicked.connect(fn)
            row.addWidget(btn)
        layout.addLayout(row)
        note = QLabel(tr("ロック（削除・更新不可）の文面は、インポートや自動連携でも消えません。"))
        layout.addWidget(note)
        self.refresh()

    def refresh(self):
        self.table.blockSignals(True)
        try:
            self._refresh_rows()
        finally:
            self.table.blockSignals(False)

    def _refresh_rows(self):
        self.table.setRowCount(len(self.store.lines))
        for i, line in enumerate(self.store.lines):
            values = [line["text"], line["category"],
                      emotion_label(line["emotion"]),
                      ", ".join(line.get("conditions") or []), "", "", ""]
            for j, v in enumerate(values):
                item = QTableWidgetItem(v)
                if j != 0 or line["locked"]:
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if j >= 1:
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(i, j, item)
            lock_btn = QPushButton("🔒" if line["locked"] else "🔓")
            lock_btn.setFlat(True)
            lock_btn.clicked.connect(
                lambda _=False, r=i: self._lock_clicked(r))
            self.table.setCellWidget(i, 5, lock_btn)
            check = QCheckBox()
            check.setChecked(bool(line["enabled"]))
            holder = QWidget()
            holder_layout = QHBoxLayout(holder)
            holder_layout.setContentsMargins(0, 0, 0, 0)
            holder_layout.setAlignment(Qt.AlignCenter)
            holder_layout.addWidget(check)
            check.toggled.connect(
                lambda on, r=i: self._enabled_checked(r, on))
            self.table.setCellWidget(i, 6, holder)
            combo = QComboBox()
            combo.addItems(core.CATEGORIES)
            combo.setCurrentText(line["category"])
            combo.setEnabled(not line["locked"])
            combo.currentTextChanged.connect(
                lambda value, r=i: self._category_changed(r, value))
            self.table.setCellWidget(i, 1, combo)
            conditions = line.get("conditions") or []
            cond_btn = QPushButton(
                "—" if line["category"] == "base"
                else ", ".join(conditions) + "  ▾")
            cond_btn.setToolTip(", ".join(conditions))
            cond_btn.setEnabled(
                not line["locked"] and line["category"] != "base")
            cond_btn.clicked.connect(
                lambda _=False, r=i: self._conditions_dialog(r))
            self.table.setCellWidget(i, 3, cond_btn)
            emotions = core.EMOTIONS + (core.EXTRA_EMOTIONS
                                        if self.cfg.get("extra_enabled") else [])
            combo = QComboBox()
            for e in emotions:
                combo.addItem(emotion_label(e), e)
            combo.setCurrentIndex(max(0, emotions.index(line["emotion"])
                                      if line["emotion"] in emotions else 0))
            combo.setEnabled(not line["locked"])
            combo.currentIndexChanged.connect(
                lambda _idx, r=i, c=combo: self._combo_changed(
                    r, 2, c.currentData()))
            self.table.setCellWidget(i, 2, combo)
            scope = QComboBox()
            scope.addItem("public", "public")
            scope.addItem("private", "private")
            if line.get("scope") == "tips":
                # "tips" is reserved for the shipped default tips:
                # shown for those lines only, never selectable.
                scope.addItem("tips", "tips")
                tip_item = scope.model().item(scope.count() - 1)
                if tip_item is not None:
                    tip_item.setEnabled(False)
            scope.setCurrentIndex(
                max(0, scope.findData(line.get("scope", "public"))))
            scope.setEnabled(
                not line["locked"] and line.get("scope") != "tips")
            scope.currentIndexChanged.connect(
                lambda _idx, r=i, c=scope: self._scope_changed(
                    r, c.currentData()))
            self.table.setCellWidget(i, 4, scope)
            if line["locked"]:
                self.table.removeCellWidget(i, 7)
                continue
            delete_btn = QPushButton("×")
            delete_btn.setFocusPolicy(Qt.NoFocus)
            delete_btn.pressed.connect(
                lambda r=i: self._delete_row(r))
            self.table.setCellWidget(i, 7, delete_btn)

    def _lock_clicked(self, row):
        if not (0 <= row < len(self.store.lines)):
            return
        line = self.store.lines[row]
        if not line["locked"]:
            line["locked"] = True
            self.store.save(); self.refresh()

    def _enabled_checked(self, row, on):
        if 0 <= row < len(self.store.lines):
            self.store.lines[row]["enabled"] = bool(on)
            self.store.save()

    def _combo_changed(self, row, col, value):
        if not (0 <= row < len(self.store.lines)):
            return
        line = self.store.lines[row]
        if line["locked"]:
            return
        if col == 2:
            line["emotion"] = value
            self.store.save()

    def _scope_changed(self, row, value):
        if not (0 <= row < len(self.store.lines)):
            return
        line = self.store.lines[row]
        if line["locked"] or line.get("scope") == "tips":
            return
        if value in ("private", "public"):
            line["scope"] = value
            self.store.save()

    def _category_changed(self, row, value):
        if not (0 <= row < len(self.store.lines)):
            return
        line = self.store.lines[row]
        if line["locked"] or value not in core.CATEGORIES:
            return
        line["category"] = value
        options = core.CONDITION_OPTIONS.get(value, [])
        # Keep still-valid selections; never leave a non-base line
        # with no condition (it could never appear).
        kept = [c for c in options
                if c in (line.get("conditions") or [])]
        line["conditions"] = kept or (options[:1] if options else [])
        line["scene"] = (line["conditions"][0]
                         if value == "time"
                         and len(line["conditions"]) == 1 else "any")
        self.store.save(); self.refresh()

    def _conditions_dialog(self, row):
        if not (0 <= row < len(self.store.lines)):
            return
        line = self.store.lines[row]
        options = core.CONDITION_OPTIONS.get(line["category"], [])
        if line["locked"] or not options:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("条件"))
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel(tr(
            "選んだ条件のどれかに合う時だけ表示します。")))
        checks = {}
        for option in options:
            check = QCheckBox(option)
            check.setChecked(option in (line.get("conditions") or []))
            checks[option] = check
            layout.addWidget(check)
        buttons = QHBoxLayout()
        ok = QPushButton(tr("保存")); cancel = QPushButton(tr("取消"))
        ok.clicked.connect(dlg.accept); cancel.clicked.connect(dlg.reject)
        buttons.addWidget(ok); buttons.addWidget(cancel)
        layout.addLayout(buttons)

        def sync_ok():
            ok.setEnabled(any(c.isChecked() for c in checks.values()))
        for check in checks.values():
            check.toggled.connect(lambda _on: sync_ok())
        sync_ok()
        if dlg.exec() != QDialog.Accepted:
            return
        line["conditions"] = [o for o in options if checks[o].isChecked()]
        line["scene"] = (line["conditions"][0]
                         if line["category"] == "time"
                         and len(line["conditions"]) == 1 else "any")
        self.store.save(); self.refresh()

    def _delete_row(self, row):
        if 0 <= row < len(self.store.lines):
            line = self.store.lines[row]
            if line["locked"]:
                QMessageBox.information(self, tr("ロック中"),
                                        tr("先にロックを解除してください。"))
                return
            answer = QMessageBox.question(
                self, tr("削除確認"),
                tr("「{line_text}」を削除しますか？", line_text=line["text"]))
            if answer != QMessageBox.Yes:
                return
            self.store.delete(line["id"])
            self.store.save(); self.refresh()

    def apply_lines(self):
        self.store.save()
        parent = self.parent()
        if parent is not None and hasattr(parent, "next_line"):
            parent.next_line()

    def _cell_changed(self, item):
        row, col = item.row(), item.column()
        if not (0 <= row < len(self.store.lines)):
            return
        line = self.store.lines[row]
        if col == 0 and not line["locked"] and item.text().strip():
            line["text"] = item.text().strip()
        elif col == 5:
            if item.checkState() == Qt.Checked:
                line["locked"] = True
                self.refresh()
            else:
                item.setCheckState(Qt.Checked)
        elif col == 6:
            line["enabled"] = item.checkState() == Qt.Checked
        else:
            return
        self.store.save()

    def _selected(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.store.lines):
            return self.store.lines[row]
        return None

    def _edit_dialog(self, initial=None):
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("ひとこと"))
        form = QFormLayout(dlg)
        text = QLineEdit(initial["text"] if initial else "")
        category = QComboBox(); category.addItems(core.CATEGORIES)
        emotion = QComboBox()
        emotions = core.EMOTIONS + (core.EXTRA_EMOTIONS
                                    if self.cfg.get("extra_enabled") else [])
        for e in emotions:
            emotion.addItem(emotion_label(e), e)
        scope = QComboBox()
        scope.addItem("public", "public")
        scope.addItem("private", "private")
        if initial and initial.get("scope") == "tips":
            # "tips" is reserved for the shipped default tips: shown
            # for those lines only and not selectable, so an unrelated
            # edit keeps the line's scope untouched.
            scope.addItem("tips", "tips")
            tip_item = scope.model().item(scope.count() - 1)
            if tip_item is not None:
                tip_item.setEnabled(False)
            scope.setEnabled(False)
        cond_box = QWidget()
        cond_layout = QVBoxLayout(cond_box)
        cond_layout.setContentsMargins(0, 0, 0, 0)
        cond_checks = {}

        def rebuild_conditions(cat, selected=()):
            while cond_layout.count():
                item = cond_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            cond_checks.clear()
            options = core.CONDITION_OPTIONS.get(cat, [])
            for option in options:
                check = QCheckBox(option)
                check.setChecked(option in selected)
                cond_checks[option] = check
                cond_layout.addWidget(check)
            if options and not any(c.isChecked()
                                   for c in cond_checks.values()):
                cond_checks[options[0]].setChecked(True)
            cond_box.setVisible(bool(options))
        category.currentTextChanged.connect(
            lambda cat: rebuild_conditions(cat))
        locked = QCheckBox(tr("削除・更新不可（ロック）"))
        enabled = QCheckBox(tr("有効")); enabled.setChecked(True)
        if initial:
            category.setCurrentText(initial["category"])
            emotion.setCurrentIndex(max(0, emotions.index(initial["emotion"])
                                        if initial["emotion"] in emotions else 0))
            rebuild_conditions(initial["category"],
                               initial.get("conditions") or [])
            scope.setCurrentIndex(max(
                0, scope.findData(initial.get("scope", "public"))))
            locked.setChecked(initial["locked"])
            enabled.setChecked(initial["enabled"])
        form.addRow(tr("本文"), text)
        form.addRow(tr("カテゴリ"), category)
        form.addRow(tr("感情"), emotion)
        form.addRow(tr("公開範囲"), scope)
        if not initial:
            rebuild_conditions(category.currentText())
        form.addRow(tr("条件"), cond_box)
        form.addRow("", locked)
        form.addRow("", enabled)
        buttons = QHBoxLayout()
        ok = QPushButton(tr("保存")); cancel = QPushButton(tr("取消"))
        ok.clicked.connect(dlg.accept); cancel.clicked.connect(dlg.reject)
        buttons.addWidget(ok); buttons.addWidget(cancel)
        form.addRow(buttons)
        if dlg.exec() != QDialog.Accepted or not text.text().strip():
            return None
        cat = category.currentText()
        options = core.CONDITION_OPTIONS.get(cat, [])
        conditions = [o for o in options
                      if o in cond_checks and cond_checks[o].isChecked()]
        conditions = conditions or options[:1]
        return {"text": text.text().strip(),
                "category": cat,
                "conditions": conditions,
                "emotion": emotion.currentData(),
                "scope": scope.currentData(),
                "scene": (conditions[0] if cat == "time"
                          and len(conditions) == 1 else "any"),
                "locked": locked.isChecked(),
                "enabled": enabled.isChecked()}

    def add_blank_line(self):
        self.store.add_blank()
        self.refresh()
        row = len(self.store.lines) - 1
        self.table.setCurrentCell(row, 0)
        self.table.editItem(self.table.item(row, 0))

    def add_line(self):
        data = self._edit_dialog()
        if data:
            if self.store.add(data) is None:
                QMessageBox.information(self, tr("追加できません"),
                                        tr("同じ文面が既にあるか、内容が不正です。"))
            self.store.save(); self.refresh()

    def edit_line(self):
        line = self._selected()
        if not line:
            return
        if line["locked"]:
            QMessageBox.information(self, tr("ロック中"),
                                    tr("先にロックを解除してください。"))
            return
        data = self._edit_dialog(line)
        if data:
            locked = data.pop("locked")
            self.store.update(line["id"], data)
            self.store.set_locked(line["id"], locked)
            self.store.save(); self.refresh()

    def delete_line(self):
        line = self._selected()
        if not line:
            return
        if line["locked"]:
            QMessageBox.information(self, tr("ロック中"),
                                    tr("ロックされた文面は削除できません。"))
            return
        if QMessageBox.question(self, tr("削除"), tr("「{line_text}」を削除しますか？", line_text=line["text"])) \
                == QMessageBox.Yes:
            answer = QMessageBox.question(
                self, tr("削除確認"),
                tr("「{line_text}」を削除しますか？", line_text=line["text"]))
            if answer != QMessageBox.Yes:
                return
            self.store.delete(line["id"])
            self.store.save(); self.refresh()

    def toggle_lock(self):
        line = self._selected()
        if line:
            self.store.set_locked(line["id"], False)
            self.store.save(); self.refresh()

    def _do_import(self, raw_lines):
        mode, ok = QInputDialog.getItem(
            self, tr("インポート方法"),
            tr("ロック済みの文面はどちらの方法でも残ります。"),
            [tr("マージ（追加のみ）"), tr("置換（ロック以外を入れ替え）")], 0, False)
        if not ok:
            return
        # automatic backup before applying
        backup = HERE / f"lines.backup-{time.strftime('%Y%m%d%H%M%S')}.json"
        core.save_json(backup, {"version": 1, "lines": self.store.lines})
        report = self.store.import_lines(
            raw_lines,
            "replace" if mode == tr("置換（ロック以外を入れ替え）") else "merge")
        self.store.save(); self.refresh()
        QMessageBox.information(
            self, tr("インポート結果"),
            tr("追加 {added} / 重複スキップ {skipped} / ロック保護 {locked} / "
               "削除 {removed} / 不正 {invalid}\nバックアップ: {backup}",
               added=report["added"], skipped=report["skipped_duplicate"],
               locked=report["skipped_locked"], removed=report["removed"],
               invalid=report["invalid"], backup=backup.name))

    def paste_import(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("JSONを貼り付け"))
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel(tr("Museが出したJSON（または文面一覧）を貼り付けてください。")))
        edit = QTextEdit()
        layout.addWidget(edit)
        btn = QPushButton(tr("インポート"))
        btn.clicked.connect(dlg.accept)
        layout.addWidget(btn)
        if dlg.exec() != QDialog.Accepted:
            return
        try:
            data = json.loads(edit.toPlainText())
            raw = data["lines"] if isinstance(data, dict) else data
        except Exception as e:
            QMessageBox.warning(self, tr("読めません"), tr("JSONとして読めませんでした: {error}", error=e))
            return
        self._do_import(raw)

    def file_import(self):
        path, _ = QFileDialog.getOpenFileName(
            self, tr("lines JSONを選択"), "", "JSON (*.json)")
        if not path:
            return
        data = core.load_json(path, {})
        raw = data.get("lines", []) if isinstance(data, dict) else data
        self._do_import(raw)

    def export_lines(self):
        path, _ = QFileDialog.getSaveFileName(
            self, tr("エクスポート"), "lines.json", "JSON (*.json)")
        if path:
            core.save_json(path, {"version": 1, "lines": self.store.lines})


class PromptDialog(QDialog):
    """Explanation + copyable prompt text."""
    def __init__(self, title, body, prompt_text, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(640, 560)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(body))
        self.edit = QTextEdit()
        self.edit.setPlainText(prompt_text)
        self.edit.setReadOnly(True)
        layout.addWidget(self.edit)
        row = QHBoxLayout()
        copy_btn = QPushButton(tr("コピー"))
        copy_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(self.edit.toPlainText()))
        close_btn = QPushButton(tr("閉じる"))
        close_btn.clicked.connect(self.accept)
        row.addWidget(copy_btn); row.addWidget(close_btn)
        layout.addLayout(row)


class TriggerWordOverrideDialog(QDialog):
    """Per-word match-option overrides (1.12): the same three
    toggles as the dictionary dialog's global row, seeded with the
    word's effective values.  Saving stores explicit overrides;
    グローバルに戻す clears them."""

    def __init__(self, word, values, parent=None):
        super().__init__(parent)
        self.reset_requested = False
        self.setWindowTitle(tr("設定"))
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr(
            "「{word}」だけ、全体の判定設定を上書きします。").format(
                word=word)))
        self.checks = {}
        for key, label, tip in TriggerWordsDialog.MATCH_OPTIONS_UI:
            check = QCheckBox(tr(label))
            check.setToolTip(tr(tip))
            check.setChecked(bool(values.get(key, False)))
            if key == "kana_fold" \
                    and i18n.current_language() != "ja":
                check.setVisible(False)
            self.checks[key] = check
            layout.addWidget(check)
        row = QHBoxLayout()
        save_btn = QPushButton(tr("保存"))
        save_btn.clicked.connect(self.accept)
        row.addWidget(save_btn)
        reset_btn = QPushButton(tr("グローバルに戻す"))
        reset_btn.clicked.connect(self._reset)
        row.addWidget(reset_btn)
        cancel_btn = QPushButton(tr("キャンセル"))
        cancel_btn.clicked.connect(self.reject)
        row.addWidget(cancel_btn)
        layout.addLayout(row)

    def _reset(self):
        self.reset_requested = True
        self.accept()

    def values(self):
        return {key: check.isChecked()
                for key, check in self.checks.items()}


class _TriggerWordDelegate(QStyledItemDelegate):
    """Paints a trigger-word cell, colouring the $avatar / $user
    variables (and the $avater alias) with the palette's link
    colour so system variables stand out from plain words.
    Display only -- the item keeps the plain pretty text, so
    tooltips and double-click loading are unaffected."""

    VARIABLES = ("$avatar", "$avater", "$user")

    def paint(self, painter, option, index):
        text = index.data(Qt.DisplayRole) or ""
        if "$" not in text:
            super().paint(painter, option, index)
            return
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        widget = opt.widget
        style = widget.style() if widget is not None \
            else QApplication.style()
        opt.text = ""
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter,
                          widget)
        if opt.state & QStyle.State_Selected:
            colour = opt.palette.color(QPalette.HighlightedText)
        else:
            colour = opt.palette.color(QPalette.Text)
        link = opt.palette.color(QPalette.Link).name()
        body = html.escape(text)
        for var in self.VARIABLES:
            body = body.replace(
                var, '<span style="color:{}">{}</span>'.format(
                    link, var))
        doc = QTextDocument()
        doc.setDefaultFont(opt.font)
        doc.setHtml('<span style="color:{}">{}</span>'.format(
            colour.name(), body))
        doc.setTextWidth(max(1.0, opt.rect.width() - 4))
        painter.save()
        painter.setClipRect(opt.rect)
        painter.translate(
            opt.rect.left() + 2,
            opt.rect.top()
            + max(0.0, (opt.rect.height() - doc.size().height()) / 2))
        doc.drawContents(painter)
        painter.restore()


class TriggerWordsDialog(QDialog):
    """Trigger-word dictionary editor (1.12).

    One shared table for every entry point: the images tab opens
    it for the selected emotion, the main window's emotion
    right-click menu opens it filtered to that emotion.  Rows are
    the merged dictionary (standard words + the user's own layer);
    every edit writes dictionary.user.json immediately and takes
    effect at once, because both scorers re-read the dictionary
    for every judgement.  The shipped dictionary is never touched.
    """

    WEIGHT_STEPS = ((1.0, "弱い"), (2.0, "普通"), (3.0, "強い"))

    # (config key, label, tooltip) for the match options, shared
    # by the global one-line row and the per-word override modal.
    MATCH_OPTIONS_UI = (
        ("case_sensitive", "大文字小文字を区別",
         "Aとaを区別します"),
        ("exact", "完全一致",
         "一致判定を、～を含む、から、～と完全一致する、に変えます"),
        ("kana_fold", "かな/カナを同一視",
         "カワイイ と かわいい を同一視します"),
    )

    def __init__(self, parent=None, emotion_filter=None,
                 user_path=None, base=None, match_settings=None,
                 on_match_change=None, file_dir_state=None,
                 on_file_dir_change=None, avatar_name=None):
        super().__init__(parent)
        # Shown read-only in the bottom row, next to the $user
        # field: the name $avatar expands to.
        self.avatar_name = avatar_name or ""
        # Where the file dialogs start: the last folder used,
        # remembered in the app config; Documents before that.
        self.file_dir_state = file_dir_state
        self.on_file_dir_change = on_file_dir_change
        self.user_path = user_path
        self.base = base if base is not None else core.base_dictionary()
        self.user = core.load_user_dictionary(user_path)
        # The global match options live in the app config (so
        # anything can share them); this dialog edits that dict in
        # place and reports changes through on_match_change.
        self.match_settings = match_settings \
            if isinstance(match_settings, dict) else {}
        self.on_match_change = on_match_change
        self.setWindowTitle(tr("トリガー単語一覧"))
        # Its own window, independent of the settings dialog:
        # entries grow over time, so start large and stay
        # freely resizable.
        self.resize(760, 640)
        self.setMinimumSize(560, 420)
        layout = QVBoxLayout(self)
        match_row = QHBoxLayout()
        match_row.addWidget(QLabel(tr("判定の設定")))
        self.match_checks = {}
        for key, label, tip in self.MATCH_OPTIONS_UI:
            check = QCheckBox(tr(label))
            check.setToolTip(tr(tip))
            check.setChecked(bool(self.match_settings.get(
                key, core.MATCH_SETTING_DEFAULTS[key])))
            check.toggled.connect(
                lambda on, k=key: self._set_match_global(k, on))
            if key == "kana_fold" \
                    and i18n.current_language() != "ja":
                check.setVisible(False)
            self.match_checks[key] = check
            match_row.addWidget(check)
        match_row.addStretch(1)
        layout.addLayout(match_row)
        # How to write words: the dialog itself shows only the
        # link (to the README section); the explanation lives in
        # the tooltip, with line breaks, and in full in the README.
        syntax_link = QLabel(
            tr("単語の書き方") + "："
            + '<a href="https://github.com/sitar-j/YoMuse'
            '#trigger-wordsトリガー単語">'
            "https://github.com/sitar-j/YoMuse"
            "#trigger-wordsトリガー単語</a>")
        syntax_link.setOpenExternalLinks(True)
        syntax_link.setToolTip(tr(
            "そのまま書けば部分一致で判定します。\n"
            "＆ は全部含まれるときだけ反応します（AND）。\n"
            "｜ はどれか1つで反応します（OR）。\n"
            "演算子は下のボタンから挿入します\n"
            "（半角の & や | は単語の一部です）。\n"
            "$avatar はアバター名、$user はあなたの名前です。\n"
            "例: $avatar ＆ かわいい｜可愛い"))
        layout.addWidget(syntax_link)
        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel(tr("絞り込み")))
        self.filter_combo = QComboBox()
        self.filter_combo.addItem(tr("すべて"), None)
        for emotion in core.DICTIONARY_EMOTIONS:
            self.filter_combo.addItem(emotion_label(emotion), emotion)
        idx = self.filter_combo.findData(emotion_filter)
        if idx >= 0:
            self.filter_combo.setCurrentIndex(idx)
        self.filter_combo.currentIndexChanged.connect(
            lambda _i: self._rebuild())
        filter_row.addWidget(self.filter_combo)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(tr("単語で絞り込み"))
        self.search_edit.textChanged.connect(lambda _t: self._rebuild())
        filter_row.addWidget(self.search_edit, 1)
        self.search_exact = QCheckBox(tr("完全一致"))
        self.search_exact.toggled.connect(lambda _c: self._rebuild())
        filter_row.addWidget(self.search_exact)
        # All filters live on this one row (J's call): the
        # extra conditions follow the word search, each with a
        # small label, and every condition ANDs in _rebuild.
        filter_row.addWidget(QLabel(tr("強さ")))
        self.weight_filter = QComboBox()
        self.weight_filter.addItem(tr("すべて"), None)
        for w_value, label in self.WEIGHT_STEPS:
            self.weight_filter.addItem(tr(label), w_value)
        self.weight_filter.currentIndexChanged.connect(
            lambda _i: self._rebuild())
        filter_row.addWidget(self.weight_filter)
        filter_row.addWidget(QLabel(tr("辞書")))
        self.kind_filter = QComboBox()
        self.kind_filter.addItem(tr("すべて"), None)
        for kind in ("標準", "カスタム", "無効"):
            self.kind_filter.addItem(tr(kind), kind)
        self.kind_filter.currentIndexChanged.connect(
            lambda _i: self._rebuild())
        filter_row.addWidget(self.kind_filter)
        filter_row.addWidget(QLabel(tr("設定")))
        self.override_filter = QComboBox()
        self.override_filter.addItem(tr("すべて"), None)
        self.override_filter.addItem(tr("上書きあり"), True)
        self.override_filter.addItem(tr("上書きなし"), False)
        self.override_filter.currentIndexChanged.connect(
            lambda _i: self._rebuild())
        filter_row.addWidget(self.override_filter)
        layout.addLayout(filter_row)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            [tr("単語"), tr("感情"), tr("強さ"), tr("辞書"),
             tr("設定"), ""])
        for col, tip in enumerate((
                "判定に使う単語や式。",
                "この単語が反応する感情。",
                "ヒット時の得点（弱い1／普通2／強い3）。"
                "感情競合時の最終判定に使われる。",
                None,
                "この行だけ判定設定を上書き",
                None)):
            if tip is not None:
                self.table.horizontalHeaderItem(col).setToolTip(
                    tr(tip))
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(
            5, QHeaderView.Fixed)
        self.table.setColumnWidth(5, 36)
        self.table.setItemDelegateForColumn(
            0, _TriggerWordDelegate(self.table))
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.itemSelectionChanged.connect(self._sync_actions)
        self.table.cellDoubleClicked.connect(self._load_row_to_form)
        layout.addWidget(self.table, 1)
        action_row = QHBoxLayout()
        self.restore_btn = QPushButton(tr("有効"))
        self.restore_btn.clicked.connect(self._restore_selected)
        self.suspend_btn = QPushButton(tr("無効"))
        self.suspend_btn.setToolTip(tr("選択中の単語を無効化"))
        self.suspend_btn.clicked.connect(self._suspend_selected)
        action_row.addWidget(self.restore_btn)
        action_row.addWidget(self.suspend_btn)
        # The two variables, shown where they are used: $avatar
        # is read-only (it comes from the avatar name setting),
        # $user is edited here and saved at once.
        action_row.addWidget(QLabel("$avatar:"))
        action_row.addWidget(QLabel(
            self.avatar_name or tr("（未設定）")))
        action_row.addWidget(QLabel("$user:"))
        self.user_name_edit = QLineEdit(self.user.get("user_name", ""))
        self.user_name_edit.setPlaceholderText(tr(
            "単語の中で $user と書くと、この名前で判定します"))
        self.user_name_edit.editingFinished.connect(
            self._save_user_name)
        action_row.addWidget(self.user_name_edit, 1)
        action_row.addStretch(1)
        export_btn = QPushButton(tr("エクスポート…"))
        export_btn.setToolTip(tr(
            "辞書 JSONの出力。（アバター名や自分の名前は変数名のみ）"))
        export_btn.clicked.connect(self._export_dictionary)
        action_row.addWidget(export_btn)
        import_btn = QPushButton(tr("インポート…"))
        import_btn.setToolTip(tr(
            "エクスポートされた辞書 JSON の取り込み。"))
        import_btn.clicked.connect(self._import_dictionary)
        action_row.addWidget(import_btn)
        clear_btn = QPushButton(tr("辞書を全クリア…"))
        clear_btn.clicked.connect(self._show_clear_guide)
        action_row.addWidget(clear_btn)
        layout.addLayout(action_row)
        add_row = QHBoxLayout()
        self.word_edit = QLineEdit()
        self.word_edit.setPlaceholderText(tr("単語"))
        # Function buttons at the left end: they all insert
        # into the word field at the cursor.
        and_btn = QPushButton(tr("AND"))
        and_btn.setToolTip(tr("カーソル位置に ＆ を挿入。"))
        and_btn.clicked.connect(lambda: self.word_edit.insert(" ＆ "))
        add_row.addWidget(and_btn)
        or_btn = QPushButton(tr("OR"))
        or_btn.setToolTip(tr(
            "カーソル位置に ｜ を挿入。ANDより優先される。"))
        or_btn.clicked.connect(lambda: self.word_edit.insert(" ｜ "))
        add_row.addWidget(or_btn)
        paste_btn = QPushButton(tr("貼り付け"))
        paste_btn.setToolTip(tr(
            "クリップボードを単語欄カーソル位置へ貼り付け。"))
        paste_btn.clicked.connect(self._paste_word)
        add_row.addWidget(paste_btn)
        avatar_btn = QPushButton("$avatar")
        avatar_btn.setToolTip(tr(
            "カーソル位置に $avatar を挿入します。"
            "アバター名で判定します"))
        avatar_btn.clicked.connect(
            lambda: self.word_edit.insert("$avatar"))
        add_row.addWidget(avatar_btn)
        user_btn = QPushButton("$user")
        user_btn.setToolTip(tr(
            "カーソル位置に $user を挿入します。"
            "あなたの名前で判定します"))
        user_btn.clicked.connect(
            lambda: self.word_edit.insert("$user"))
        add_row.addWidget(user_btn)
        add_row.addWidget(self.word_edit, 1)
        self.add_emotion_combo = QComboBox()
        for emotion in core.DICTIONARY_EMOTIONS:
            self.add_emotion_combo.addItem(
                emotion_label(emotion), emotion)
        idx = self.add_emotion_combo.findData(emotion_filter)
        if idx >= 0:
            self.add_emotion_combo.setCurrentIndex(idx)
        self.add_emotion_combo.setToolTip(tr("感情を選択"))
        add_row.addWidget(self.add_emotion_combo)
        self.add_weight_combo = QComboBox()
        self.add_weight_combo.setToolTip(tr("強さを選択"))
        for weight, label in self.WEIGHT_STEPS:
            self.add_weight_combo.addItem(tr(label), weight)
        self.add_weight_combo.setCurrentIndex(1)
        add_row.addWidget(self.add_weight_combo)
        add_btn = QPushButton(tr("登録"))
        add_btn.clicked.connect(self._add_word)
        self.add_btn = add_btn
        add_row.addWidget(add_btn)
        layout.addLayout(add_row)
        close_row = QHBoxLayout()
        close_row.addStretch(1)
        close_btn = QPushButton(tr("閉じる"))
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        layout.addLayout(close_row)
        self._rebuild()

    # -- row model -------------------------------------------------
    def _rows(self):
        """(word, emotion, weight, kind) rows: the merged active
        words, then the disabled ones (emotion = their base one)."""
        merged = core.merged_dictionary(self.base, self.user)["emotions"]
        base_emotions = core.dictionary_emotions(self.base)
        user_words = {w for words in self.user["emotions"].values()
                      for w in words}
        rows = []
        for emotion in core.ALL_EMOTIONS:
            for word, weight in sorted(
                    (merged.get(emotion) or {}).items()):
                kind = "カスタム" if word in user_words else "標準"
                rows.append((word, emotion, weight, kind))
        for word in self.user["disabled"]:
            user_emotion = next(
                (e for e, words in self.user["emotions"].items()
                 if word in words), None)
            if user_emotion is not None:
                rows.append((word, user_emotion,
                             self.user["emotions"][user_emotion][word],
                             "無効"))
                continue
            base_emotion = next(
                (e for e, words in base_emotions.items()
                 if isinstance(words, (dict, list)) and word in words),
                None)
            weight = None
            if isinstance(base_emotions.get(base_emotion), dict):
                weight = base_emotions[base_emotion].get(word)
            rows.append((word, base_emotion, weight, "無効"))
        return rows

    def _rebuild(self):
        emotion_filter = self.filter_combo.currentData()
        query = self.search_edit.text().strip()
        exact = self.search_exact.isChecked()

        def _hit(word):
            if not query:
                return True
            return word == query if exact else query in word

        weight_filter = self.weight_filter.currentData()
        kind_filter = self.kind_filter.currentData()
        override_filter = self.override_filter.currentData()
        global_options = core.dictionary_match_setting(
            {"dictionary_match": self.match_settings})

        def _weight_step(weight):
            if weight is None:
                return None
            step = min(range(len(self.WEIGHT_STEPS)),
                       key=lambda i: abs(self.WEIGHT_STEPS[i][0]
                                         - float(weight)))
            return self.WEIGHT_STEPS[step][0]

        def _keep(row):
            word, emotion, weight, kind = row
            if emotion_filter is not None and emotion != emotion_filter:
                return False
            if not _hit(word):
                return False
            if weight_filter is not None \
                    and _weight_step(weight) != weight_filter:
                return False
            if kind_filter is not None and kind != kind_filter:
                return False
            if override_filter is not None:
                differs = core.effective_match_options(
                    global_options, self.user.get("overrides", {}),
                    word) != global_options
                if differs != override_filter:
                    return False
            return True

        self._visible = [row for row in self._rows() if _keep(row)]
        user_words = {w for words in self.user["emotions"].values()
                      for w in words}
        # Replaced cell widgets are not deleted by the table:
        # they linger on the viewport (stacked at its top-left)
        # and paint over the first cell, so drop them first.
        for r in range(self.table.rowCount()):
            for c in range(self.table.columnCount()):
                old = self.table.cellWidget(r, c)
                if old is not None:
                    self.table.removeCellWidget(r, c)
                    old.hide()
                    old.deleteLater()
        self.table.setRowCount(len(self._visible))
        for i, (word, emotion, weight, kind) in enumerate(self._visible):
            word_item = QTableWidgetItem(core.format_trigger_display(
                word, tr("and"), tr("or")))
            word_item.setFlags(word_item.flags() & ~Qt.ItemIsEditable)
            word_item.setToolTip(tr("ダブルクリックで編集できます"))
            self.table.setItem(i, 0, word_item)
            emotion_combo = QComboBox()
            for e in core.DICTIONARY_EMOTIONS:
                emotion_combo.addItem(emotion_label(e), e)
            if emotion not in core.DICTIONARY_EMOTIONS:
                # A legacy row pointing at an emotion the
                # dictionary no longer offers (e.g. neutral,
                # registered before report #24): keep it
                # listed so the row stays visible and can be
                # deleted or disabled.
                emotion_combo.addItem(emotion_label(emotion),
                                      emotion)
            idx = emotion_combo.findData(emotion)
            if idx >= 0:
                emotion_combo.setCurrentIndex(idx)
            emotion_combo.setEnabled(kind != "無効")
            emotion_combo.setToolTip(tr("感情を選択"))
            emotion_combo.currentIndexChanged.connect(
                lambda _idx, w=word, c=emotion_combo:
                    self._change_emotion(w, c))
            self.table.setCellWidget(i, 1, emotion_combo)
            weight_combo = QComboBox()
            for w_value, label in self.WEIGHT_STEPS:
                weight_combo.addItem(tr(label), w_value)
            if weight is not None:
                step = min(range(len(self.WEIGHT_STEPS)),
                           key=lambda s: abs(self.WEIGHT_STEPS[s][0]
                                             - float(weight)))
                weight_combo.setCurrentIndex(step)
            weight_combo.setEnabled(kind != "無効")
            weight_combo.setToolTip(tr("強さを選択"))
            weight_combo.currentIndexChanged.connect(
                lambda _idx, w=word, e=emotion, c=weight_combo:
                    self._change_weight(w, e, c))
            self.table.setCellWidget(i, 2, weight_combo)
            kind_item = QTableWidgetItem(tr(kind))
            kind_item.setFlags(kind_item.flags() & ~Qt.ItemIsEditable)
            kind_item.setToolTip(tr("ダブルクリックで編集できます"))
            if kind == "無効":
                kind_item.setForeground(QColor(150, 150, 150))
            self.table.setItem(i, 3, kind_item)
            override_btn = QPushButton(tr("編集"))
            global_options = core.dictionary_match_setting(
                {"dictionary_match": self.match_settings})
            effective_options = core.effective_match_options(
                global_options, self.user.get("overrides", {}), word)
            if effective_options != global_options:
                # This row's effective match options differ from
                # the global ones: mark the button blue.
                override_btn.setStyleSheet(
                    "background-color: #2f6fd0; color: white;")
            override_btn.clicked.connect(
                lambda _c, w=word: self._open_override(w))
            self.table.setCellWidget(i, 4, override_btn)
            if word in user_words:
                # Per-row delete, like the one-liner editor:
                # user registrations only -- a standard word is
                # stopped with 無効 instead.
                delete_btn = QPushButton("×")
                delete_btn.setFocusPolicy(Qt.NoFocus)
                delete_btn.clicked.connect(
                    lambda _c, w=word: self._delete_word(w))
                self.table.setCellWidget(i, 5, delete_btn)
        self._sync_actions()

    # -- mutations (saved immediately) ------------------------------
    def _save(self):
        core.save_user_dictionary(self.user, self.user_path)

    def _set_match_global(self, key, on):
        self.match_settings[key] = bool(on)
        if self.on_match_change:
            self.on_match_change()
        self._rebuild()

    def _open_override(self, word):
        effective = core.effective_match_options(
            core.dictionary_match_setting(
                {"dictionary_match": self.match_settings}),
            self.user.get("overrides", {}), word)
        dlg = TriggerWordOverrideDialog(word, effective, self)
        if dlg.exec() != QDialog.Accepted:
            return
        if dlg.reset_requested:
            core.user_dictionary_clear_override(self.user, word)
        else:
            core.user_dictionary_set_override(
                self.user, word, dlg.values())
        self._save()
        self._rebuild()

    def _save_user_name(self):
        self.user["user_name"] = self.user_name_edit.text().strip()
        self._save()

    def _change_emotion(self, word, combo):
        emotion = combo.currentData()
        row = next((r for r in self._visible if r[0] == word), None)
        if emotion is None or row is None or emotion == row[1]:
            return
        core.user_dictionary_set_word(
            self.user, word, emotion, row[2] or 2.0)
        self._save()
        self._rebuild()

    def _change_weight(self, word, emotion, combo):
        weight = combo.currentData()
        row = next((r for r in self._visible if r[0] == word), None)
        if weight is None or row is None or emotion is None:
            return
        if row[3] != "無効" and float(weight) == float(row[2] or 0):
            return
        core.user_dictionary_set_word(self.user, word, emotion, weight)
        self._save()
        self._rebuild()

    def _selected_row(self):
        row = self.table.currentRow()
        if 0 <= row < len(getattr(self, "_visible", [])):
            return self._visible[row]
        return None

    def _load_row_to_form(self, row, _column):
        """Double-clicking a row loads its raw entry back into the
        input form, so an expression can be edited and re-added
        (the original row is then removed with 削除)."""
        if not (0 <= row < len(self._visible)):
            return
        word, emotion, _weight, _kind = self._visible[row]
        self.word_edit.setText(word)
        idx = self.add_emotion_combo.findData(emotion)
        if idx >= 0:
            self.add_emotion_combo.setCurrentIndex(idx)
        self.word_edit.setFocus()

    def _sync_actions(self):
        row = self._selected_row()
        self.restore_btn.setEnabled(bool(row) and row[3] == "無効")
        self.suspend_btn.setEnabled(bool(row) and row[3] != "無効")

    def _delete_word(self, word):
        """Per-row ×: drop the user registration, with the same
        confirmation as the one-liner editor.  A word the base
        dictionary also carries stays disabled (its standard
        mapping must not come back); a custom-only word is
        removed outright, including a leftover disabled entry."""
        answer = QMessageBox.question(
            self, tr("削除確認"),
            tr("「{word}」を削除しますか？", word=word))
        if answer != QMessageBox.Yes:
            return
        core.user_dictionary_disable_word(self.user, word, self.base)
        base_words = core.dictionary_emotions(self.base)
        if not any(word in words for words in base_words.values()
                   if isinstance(words, (dict, list))) \
                and word in self.user["disabled"]:
            self.user["disabled"].remove(word)
        self._save()
        self._rebuild()

    def _suspend_selected(self):
        row = self._selected_row()
        if not row or row[3] == "無効":
            return
        core.user_dictionary_suspend_word(self.user, row[0], self.base)
        self._save()
        self._rebuild()

    def _restore_selected(self):
        row = self._selected_row()
        if not row or row[3] != "無効":
            return
        core.user_dictionary_restore_word(self.user, row[0])
        self._save()
        self._rebuild()

    def _paste_word(self):
        text = QApplication.clipboard().text().strip()
        if text:
            self.word_edit.insert(text.splitlines()[0].strip())

    def _duplicate_notice(self, word, target_emotion):
        """Warning text when registering `word` would collide with
        an existing entry, else None. A word lives in exactly one
        emotion, so a collision means a move, an overwrite of the
        strength, or re-enabling a disabled word."""
        row = next((r for r in self._rows() if r[0] == word), None)
        if row is None:
            return None
        _w, current, _weight, kind = row
        if kind == "無効":
            return tr("「{word}」は現在無効になっています。"
                      "「{emotion}」で有効化しますか？",
                      word=word,
                      emotion=emotion_label(target_emotion))
        if current != target_emotion:
            return tr("「{word}」は既に「{current}」に登録されています。"
                      "「{target}」へ移動しますか？",
                      word=word, current=emotion_label(current),
                      target=emotion_label(target_emotion))
        return tr("「{word}」は既に「{emotion}」に登録されています。"
                  "強さを上書きしますか？",
                  word=word, emotion=emotion_label(target_emotion))

    def _add_word(self):
        word = self.word_edit.text().strip()
        if not word:
            return
        target = self.add_emotion_combo.currentData()
        notice = self._duplicate_notice(word, target)
        if notice is not None:
            answer = QMessageBox.question(
                self, tr("登録済みの単語"), notice,
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
        core.user_dictionary_set_word(
            self.user, word, target,
            self.add_weight_combo.currentData())
        self._save()
        self.word_edit.clear()
        self._rebuild()

    # -- file dialog locations (#13) --------------------------------
    def _file_start_dir(self):
        remembered = (self.file_dir_state or {}).get(
            "last_dictionary_dir")
        if remembered and Path(remembered).is_dir():
            return remembered
        return QStandardPaths.writableLocation(
            QStandardPaths.DocumentsLocation) or ""

    def _remember_file_dir(self, path):
        if self.file_dir_state is None or not path:
            return
        self.file_dir_state["last_dictionary_dir"] = str(
            Path(path).parent)
        if self.on_file_dir_change:
            self.on_file_dir_change()

    # -- export / import -------------------------------------------
    def _export_dictionary(self):
        """Write the user dictionary (words, disabled list and
        per-word overrides) as JSON. Entries keep $avatar / $user
        as variable names, so a shared file works as-is for other
        users; the $user name itself is personal and stays out."""
        path, _filter = QFileDialog.getSaveFileName(
            self, tr("辞書をエクスポート"),
            str(Path(self._file_start_dir())
                / "yomuse-dictionary.json"),
            tr("JSON (*.json)"))
        if not path:
            return False
        payload = {
            "emotions": self.user["emotions"],
            "disabled": self.user["disabled"],
            "overrides": self.user["overrides"],
        }
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
        except OSError:
            QMessageBox.warning(
                self, tr("エクスポートできませんでした"),
                tr("ファイルへ書き出せませんでした"))
            return False
        self._remember_file_dir(path)
        return True

    def _confirm_import_collisions(self, collisions):
        """Ask what to do about imported words that already exist:
        "overwrite", "skip" (import only the new words) or
        "cancel"."""
        shown = "、".join(collisions[:5])
        if len(collisions) > 5:
            shown += " …"
        box = QMessageBox(
            QMessageBox.Question, tr("登録済みの単語があります"),
            tr("取り込む単語のうち{count}件が既に登録されています"
               "（{words}）。"
               "上書きしますか、それとも重複分を除いて取り込みますか？",
               count=len(collisions), words=shown), parent=self)
        overwrite_btn = box.addButton(
            tr("上書きして取り込む"), QMessageBox.AcceptRole)
        skip_btn = box.addButton(
            tr("重複分は除いて取り込む"), QMessageBox.ActionRole)
        box.addButton(tr("キャンセル"), QMessageBox.RejectRole)
        box.setDefaultButton(overwrite_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked is overwrite_btn:
            return "overwrite"
        if clicked is skip_btn:
            return "skip"
        return "cancel"

    def _ask_backup_export_before_import(self):
        """At import start, ask whether to export the current
        dictionary as a backup first (はい/いいえ).  Choosing はい
        runs the export; if that export is cancelled the import
        is aborted too, because the requested backup did not
        happen."""
        box = QMessageBox(
            QMessageBox.Question, tr("インポート"),
            tr("現在の辞書をバックアップとしてエクスポートしますか？"),
            parent=self)
        yes_btn = box.addButton(tr("はい"), QMessageBox.AcceptRole)
        box.addButton(tr("いいえ"), QMessageBox.ActionRole)
        box.setDefaultButton(yes_btn)
        box.exec()
        if box.clickedButton() is yes_btn:
            return bool(self._export_dictionary())
        return box.clickedButton() is not None

    def _choose_import_mode(self):
        """Merge or replace: returns "merge", "replace" or
        "cancel"."""
        box = QMessageBox(
            QMessageBox.Question, tr("インポート方法"),
            tr("取り込み方法を選んでください。"), parent=self)
        merge_btn = box.addButton(
            tr("マージして取り込む"), QMessageBox.AcceptRole)
        replace_btn = box.addButton(
            tr("置き換えて取り込む"), QMessageBox.ActionRole)
        box.addButton(tr("キャンセル"), QMessageBox.RejectRole)
        box.setDefaultButton(merge_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked is merge_btn:
            return "merge"
        if clicked is replace_btn:
            return "replace"
        return "cancel"

    def _confirm_replace_import(self):
        """Replace wipes the whole current user dictionary, so it
        needs its own warning + はい/いいえ confirmation."""
        box = QMessageBox(
            QMessageBox.Warning, tr("置き換えの確認"),
            tr("現在のユーザー辞書は全て消え、選択したファイルの"
               "内容に置き換わります。よろしいですか？"), parent=self)
        yes_btn = box.addButton(tr("はい"), QMessageBox.AcceptRole)
        box.addButton(tr("いいえ"), QMessageBox.RejectRole)
        box.setDefaultButton(yes_btn)
        box.exec()
        return box.clickedButton() is yes_btn

    def _import_dictionary(self):
        """Import an exported dictionary.  First the user is
        asked whether to export the current dictionary as a
        backup; then they choose merge or replace.  Merge asks
        about collisions (see _confirm_import_collisions);
        replace wipes the current user dictionary first (the
        $user name is not part of an export, so it is kept)."""
        if not self._ask_backup_export_before_import():
            return
        path, _filter = QFileDialog.getOpenFileName(
            self, tr("辞書をインポート"), self._file_start_dir(),
            tr("JSON (*.json)"))
        if not path:
            return
        self._remember_file_dir(path)
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except json.JSONDecodeError as exc:
            QMessageBox.warning(
                self, tr("インポートできませんでした"),
                tr("JSONの形式が正しくありません"
                   "（{line}行目 {col}列目付近）",
                   line=exc.lineno, col=exc.colno))
            return
        except OSError:
            QMessageBox.warning(
                self, tr("インポートできませんでした"),
                tr("ファイルが読めませんでした"))
            return
        except ValueError:
            QMessageBox.warning(
                self, tr("インポートできませんでした"),
                tr("辞書ファイルの形式が違います"))
            return
        if not isinstance(data, dict):
            QMessageBox.warning(
                self, tr("インポートできませんでした"),
                tr("辞書ファイルの形式が違います"))
            return
        mode = self._choose_import_mode()
        if mode == "cancel":
            return
        if mode == "replace" and not self._confirm_replace_import():
            return
        emotions = core.dictionary_emotions(data)
        disabled = data.get("disabled")
        if not isinstance(disabled, list):
            disabled = []
        skip = set()
        if mode == "replace":
            self.user["emotions"] = {}
            self.user["disabled"] = []
            self.user["overrides"] = {}
        else:
            imported_words = set()
            for emotion, words in emotions.items():
                if emotion in core.ALL_EMOTIONS \
                        and isinstance(words, dict):
                    imported_words.update(words)
            imported_words.update(
                w for w in disabled if isinstance(w, str))
            existing = {row[0] for row in self._rows()}
            collisions = sorted(imported_words & existing)
            if collisions:
                choice = self._confirm_import_collisions(collisions)
                if choice == "cancel":
                    return
                if choice == "skip":
                    skip = set(collisions)
        count = 0
        for emotion, words in emotions.items():
            if emotion not in core.ALL_EMOTIONS \
                    or not isinstance(words, dict):
                continue
            for word, weight in words.items():
                if word in skip:
                    continue
                core.user_dictionary_set_word(
                    self.user, word, emotion, weight)
                count += 1
        for word in disabled:
            if isinstance(word, str) and word not in skip:
                core.user_dictionary_disable_word(
                    self.user, word, self.base)
        overrides = data.get("overrides")
        if isinstance(overrides, dict):
            for word, options in overrides.items():
                if isinstance(options, dict) and word not in skip:
                    core.user_dictionary_set_override(
                        self.user, word, options)
        self._save()
        self._rebuild()
        if skip:
            message = tr("{count}件の単語を取り込みました"
                         "（重複{skipped}件は除きました）",
                         count=count, skipped=len(skip))
        else:
            message = tr("{count}件の単語を取り込みました",
                         count=count)
        QMessageBox.information(
            self, tr("インポートしました"), message)

    def _user_dictionary_file(self):
        return Path(self.user_path) if self.user_path \
            else core.user_dictionary_path()

    def _show_clear_guide(self):
        """Full clear is deliberately manual: the user dictionary
        is one file, so this dialog only shows where it lives and
        how to delete it. The app itself deletes nothing here."""
        path = self._user_dictionary_file()
        box = QMessageBox(
            QMessageBox.Information, tr("辞書を全クリアするには"),
            tr("ユーザー辞書はこのファイルに保存されています:\n"
               "{path}\n\n"
               "全クリアするには、YoMuse を終了してからこのファイルを"
               "削除してください。次回起動時は空の辞書で始まります。",
               path=str(path)), parent=self)
        box.setTextInteractionFlags(Qt.TextSelectableByMouse)
        box.exec()


class ImageEditDialog(QDialog):
    """Thumbnail manager for one emotion's images.

    Add by drag & drop or file dialog (copied into image/<emotion>/),
    delete via hover x with confirmation, or delete all.
    """

    def __init__(self, cfg, emotion, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.emotion = emotion
        self.setWindowTitle(
            tr("{label}（{emotion}）の画像", label=image_slot_label(emotion), emotion=emotion))
        self.resize(640, 520)
        self.setAcceptDrops(True)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            tr("画像をここへドラッグ＆ドロップ、または「追加」から選択してください。"
               "\n保存先: image\\{emotion}\\", emotion=emotion)))
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        layout.addWidget(self.grid_host, 1)
        row = QHBoxLayout()
        add = QPushButton(tr("追加…"))
        add.clicked.connect(self._add_files)
        delete_all = QPushButton(tr("全削除"))
        delete_all.clicked.connect(self._delete_all)
        close = QPushButton(tr("閉じる"))
        close.clicked.connect(self.accept)
        row.addWidget(add); row.addWidget(delete_all)
        row.addStretch(1); row.addWidget(close)
        layout.addLayout(row)
        self._refresh()

    def _paths(self):
        return core.emotion_image_paths(self.cfg, self.emotion)

    def _refresh(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        paths = self._paths()
        if not paths:
            self.grid.addWidget(QLabel(tr("（未登録）")), 0, 0)
            return
        for i, path in enumerate(paths):
            cell = QWidget()
            cell_layout = QVBoxLayout(cell)
            cell_layout.setContentsMargins(2, 2, 2, 2)
            thumb = QLabel()
            pix = QPixmap(path)
            if not pix.isNull():
                thumb.setPixmap(pix.scaled(120, 120, Qt.KeepAspectRatio,
                                           Qt.SmoothTransformation))
            thumb.setAlignment(Qt.AlignCenter)
            delete_btn = QPushButton("×", cell)
            delete_btn.setFixedSize(24, 24)
            delete_btn.move(100, 0)
            delete_btn.setStyleSheet(
                "QPushButton { background:rgba(0,0,0,160); color:white;"
                " border-radius:12px; font-weight:bold; }")
            delete_btn.clicked.connect(
                lambda _=False, p=path: self._delete_one(p))
            # Fixed width, middle-elided: a long file name
            # must not stretch its grid column (the full name
            # stays available as the tooltip).
            full_name = Path(path).name
            name = QLabel()
            name.setFixedWidth(120)
            name.setText(name.fontMetrics().elidedText(
                full_name, Qt.ElideMiddle, 120))
            name.setToolTip(full_name)
            name.setAlignment(Qt.AlignCenter)
            cell_layout.addWidget(thumb)
            cell_layout.addWidget(name)
            delete_btn.raise_()
            self.grid.addWidget(cell, i // 4, i % 4)

    def _add_paths(self, paths):
        added = 0
        for path in paths:
            if Path(path).suffix.lower() in core.IMAGE_EXTENSIONS:
                core.add_emotion_image(self.emotion, path)
                added += 1
        if added:
            self._refresh()

    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, tr("画像を選択"), "",
            tr("画像 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)"))
        if paths:
            self._add_paths(paths)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [url.toLocalFile() for url in event.mimeData().urls()
                 if url.isLocalFile()]
        if paths:
            self._add_paths(paths)

    def _delete_one(self, path):
        answer = QMessageBox.question(
            self, tr("削除確認"),
            tr("この画像を削除しますか？\n{name}", name=Path(path).name))
        if answer != QMessageBox.Yes:
            return
        folder = core.image_dir(self.emotion).resolve()
        target = Path(path)
        if target.resolve().parent == folder:
            target.unlink(missing_ok=True)
        else:
            registered = self.cfg.get("emotion_images", {}).get(
                self.emotion, [])
            if path in registered:
                registered.remove(path)
                core.save_json(CONFIG_PATH, self.cfg)
        self._refresh()

    def _delete_all(self):
        paths = self._paths()
        if not paths:
            return
        label = image_slot_label(self.emotion)
        answer = QMessageBox.question(
            self, tr("全削除確認"),
            tr("{label}の画像を全て削除しますか？（{count}枚）", label=label, count=len(paths)))
        if answer != QMessageBox.Yes:
            return
        folder = core.image_dir(self.emotion).resolve()
        for path in paths:
            target = Path(path)
            if target.resolve().parent == folder:
                target.unlink(missing_ok=True)
        self.cfg.get("emotion_images", {})[self.emotion] = []
        core.save_json(CONFIG_PATH, self.cfg)
        self._refresh()


def play_test_voice(parent, voice_cfg, name, set_status, side="agent"):
    """Synthesize and play a test utterance in a thread.

    The agent side introduces itself by the avatar name; the user
    side uses a neutral phrase instead (a self-introduction sounds
    odd spoken in the user's own voice).
    """
    if side == "user":
        text = tr("声のテストです。こんな感じの声で読み上げます。")
    else:
        text = tr("こんにちは、{name}です。声のテストです。",
                  name=name or "YoMuse")
    play_voice_text(parent, voice_cfg, text, set_status)


def play_voice_text(parent, voice_cfg, text, set_status=None):
    if set_status:
        set_status(tr("音声を合成中…"))
    result = {}

    def work():
        try:
            result["wav"] = core.synthesize_test(voice_cfg, text)
        except Exception as e:
            result["error"] = str(e)

    threading.Thread(target=work, daemon=True).start()
    timer = QTimer(parent)

    def check():
        if "wav" not in result and "error" not in result:
            return
        timer.stop()
        if "error" in result:
            if set_status:
                set_status("✗ " + tr(result["error"]))
            return
        import tempfile
        fd, path = tempfile.mkstemp(suffix=".wav", prefix="yomuse-test-")
        with os.fdopen(fd, "wb") as f:
            f.write(result["wav"])
        try:
            if sys.platform == "win32":
                import winsound
                winsound.PlaySound(path, winsound.SND_FILENAME
                                   | winsound.SND_ASYNC)
            else:
                for player in ("paplay", "aplay", "ffplay"):
                    if shutil.which(player):
                        args = [player, path] if player != "ffplay" else \
                            [player, "-nodisp", "-autoexit", path]
                        subprocess.Popen(args, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL)
                        break
                else:
                    raise RuntimeError("再生プレイヤーが見つかりません")
            if set_status:
                set_status("✓ " + tr("テスト音声を再生しました"))
        except Exception as e:
            if set_status:
                set_status("✗ " + tr("再生に失敗しました: {error}", error=e))

    timer.timeout.connect(check)
    timer.start(200)


class FontPickerDialog(QDialog):
    """The app's own font picker (replaces QFontDialog).

    QFontDialog failed two rounds in a row on the target machine:
    confirmed picks never reached the settings there, and its
    writing-system combo opened on 「すべて」 with no sample text —
    Qt offers no supported way to preselect a writing system.  This
    dialog is plain widgets end to end, so what the user confirms
    is exactly what lands in the settings: a family list (families
    supporting the app language's writing system by default, with
    a show-all toggle), standard point sizes plus a spin box,
    bold / italic toggles, and a live sample preview rendered in
    the app language.  The picked values use the same storage
    shape as before ({family, size, bold, italic})."""

    SIZES = (6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 22, 24, 28,
             32, 36, 48, 60, 72)

    def __init__(self, entry, parent=None):
        super().__init__(parent)
        entry = entry or {}
        self.setWindowTitle(tr("フォントを選択"))
        self.resize(540, 500)
        self._language = i18n.current_language()
        system_name = core.font_writing_system(self._language)
        try:
            ws = getattr(QFontDatabase.WritingSystem, system_name)
        except AttributeError:
            ws = QFontDatabase.WritingSystem.Any
        try:
            self._system_families = list(QFontDatabase.families(ws))
        except Exception:
            self._system_families = []
        try:
            self._all_families = list(QFontDatabase.families())
        except Exception:
            self._all_families = list(self._system_families)

        layout = QVBoxLayout(self)
        self.family_list = QListWidget()
        self.family_list.currentTextChanged.connect(
            lambda _text: self._update_preview())
        layout.addWidget(self.family_list, 1)
        self.show_all = QCheckBox(tr("すべてのフォントを表示"))
        self.show_all.toggled.connect(self._reload_families)
        layout.addWidget(self.show_all)

        mid = QHBoxLayout()
        self.size_list = QListWidget()
        for size in self.SIZES:
            self.size_list.addItem(f"{size:g}")
        self.size_list.setMaximumHeight(118)
        self.size_list.currentTextChanged.connect(self._size_picked)
        mid.addWidget(self.size_list, 1)
        side = QVBoxLayout()
        size_row = QHBoxLayout()
        size_row.addWidget(QLabel(tr("サイズ（pt）")))
        self.size_spin = QDoubleSpinBox()
        self.size_spin.setRange(4.0, 200.0)
        self.size_spin.setDecimals(1)
        self.size_spin.setSingleStep(0.5)
        self.size_spin.valueChanged.connect(self._size_spun)
        size_row.addWidget(self.size_spin)
        side.addLayout(size_row)
        self.bold_check = QCheckBox(tr("太字"))
        self.bold_check.toggled.connect(
            lambda _on: self._update_preview())
        side.addWidget(self.bold_check)
        self.italic_check = QCheckBox(tr("斜体"))
        self.italic_check.toggled.connect(
            lambda _on: self._update_preview())
        side.addWidget(self.italic_check)
        side.addStretch(1)
        mid.addLayout(side)
        layout.addLayout(mid)

        self.preview = QLabel(core.font_sample_text(self._language))
        self.preview.setFrameShape(QFrame.Box)
        self.preview.setWordWrap(True)
        self.preview.setMinimumHeight(72)
        self.preview.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.preview)

        row = QHBoxLayout()
        row.addStretch(1)
        ok_btn = QPushButton(tr("OK"))
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton(tr("キャンセル"))
        cancel_btn.clicked.connect(self.reject)
        row.addWidget(ok_btn)
        row.addWidget(cancel_btn)
        layout.addLayout(row)

        # Initial state from the stored entry.  A stored family
        # outside the writing-system filter turns show-all on, so
        # the current pick is always visible and selected; a system
        # with no font for the writing system at all (a minimal
        # Linux install) also starts from show-all, not an empty
        # list.
        family = entry.get("family") or ""
        if not self._system_families:
            self.show_all.setChecked(True)
        if family and family not in self._system_families:
            self.show_all.setChecked(True)
        self._reload_families()
        if not family:
            family = self._system_families[0] \
                if self._system_families else ""
        self._select_family(family)
        size = entry.get("size") or 12.0
        self.size_spin.setValue(float(size))
        self._sync_size_list(float(size))
        self.bold_check.setChecked(bool(entry.get("bold")))
        self.italic_check.setChecked(bool(entry.get("italic")))
        self._update_preview()

    # -- family list
    def _reload_families(self):
        current = self.family_list.currentItem()
        keep = current.text() if current else ""
        families = core.font_families_for_display(
            self._all_families, self._system_families,
            self.show_all.isChecked())
        self.family_list.clear()
        self.family_list.addItems(families)
        if keep:
            self._select_family(keep)

    def _select_family(self, family):
        if not family:
            return
        for i in range(self.family_list.count()):
            if self.family_list.item(i).text() == family:
                self.family_list.setCurrentRow(i)
                return

    # -- size list <-> spin
    def _size_picked(self, text):
        try:
            value = float(text)
        except (TypeError, ValueError):
            return
        if abs(self.size_spin.value() - value) > 0.001:
            self.size_spin.setValue(value)
        self._update_preview()

    def _size_spun(self, value):
        self._sync_size_list(value)
        self._update_preview()

    def _sync_size_list(self, value):
        for i in range(self.size_list.count()):
            if abs(float(self.size_list.item(i).text()) - value) < 0.001:
                self.size_list.setCurrentRow(i)
                return
        self.size_list.setCurrentRow(-1)

    # -- result / preview
    def picked_entry(self):
        """The confirmed pick, in the appearance.fonts storage
        shape.  {} when no family is available at all."""
        item = self.family_list.currentItem()
        if item is None:
            return {}
        return {"family": item.text(),
                "size": float(self.size_spin.value()),
                "bold": self.bold_check.isChecked(),
                "italic": self.italic_check.isChecked()}

    def _update_preview(self):
        picked = self.picked_entry()
        if not picked:
            return
        font = QFont(picked["family"])
        # The preview caps the rendered size so a 72 pt pick does
        # not blow up the dialog; the stored size is untouched.
        font.setPointSizeF(min(picked["size"], 40.0))
        font.setBold(picked["bold"])
        font.setItalic(picked["italic"])
        self.preview.setFont(font)


class SettingsDialog(QDialog):
    def __init__(self, cfg, main_window, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.main = main_window
        self.setWindowTitle(tr("設定"))
        # Size against the largest screen (the gadget may live on a
        # small portrait monitor), and remember manual resizing.
        screens = QApplication.screens()
        available = max(
            (sc.availableGeometry() for sc in screens),
            key=lambda g: g.width() * g.height(), default=None)
        saved = self.cfg.get("settings_dialog_size") or {}
        if available:
            width = min(saved.get("w", 1280), int(available.width() * 0.96))
            height = min(saved.get("h", 960), int(available.height() * 0.96))
            self.resize(max(900, width), max(700, height))
        else:
            self.resize(1280, 960)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        tabs.addTab(self._basic_tab(), tr("基本"))
        tabs.addTab(self._design_tab(), tr("見た目"))
        tabs.addTab(self._voice_tab(), tr("音声"))
        tabs.addTab(self._apps_tab(), tr("同時起動アプリ"))
        tabs.addTab(self._images_tab(), tr("感情と画像"))
        tabs.addTab(self._lines_tab(), tr("ひとこと連携"))
        # The generation-request buttons show the avatar's name;
        # keep them in step with the name field as it is edited.
        self.avatar_name.textChanged.connect(
            lambda _text: self._refresh_gen_buttons())
        for child_layout in self.findChildren(QLayout):
            child_layout.setSpacing(6)
            margins = child_layout.contentsMargins()
            if margins.left() > 8 or margins.top() > 8:
                child_layout.setContentsMargins(8, 8, 8, 8)
        row = QHBoxLayout()
        about = QPushButton(tr("このソフトウェアについて"))
        about.clicked.connect(
            lambda: AboutDialog(self.cfg, self).exec())
        row.addWidget(about)
        wizard_btn = QPushButton(tr("初期設定ウィザードを再実行"))
        wizard_btn.clicked.connect(self._rerun_wizard)
        row.addWidget(wizard_btn)
        row.addStretch(1)
        apply_btn = QPushButton(tr("適用"))
        apply_btn.clicked.connect(lambda: self._save(close=False))
        save = QPushButton(tr("保存"))
        save.clicked.connect(lambda: self._save(close=True))
        cancel = QPushButton(tr("取消"))
        cancel.clicked.connect(self.reject)
        row.addWidget(apply_btn); row.addWidget(save); row.addWidget(cancel)
        layout.addLayout(row)
        self._apply_tooltips()


    def _apply_tooltips(self):
        """Explanatory tooltips on essentially every setting."""
        tips = {
            "chat_auto": "アプリ起動時にチャット窓を自動で開きます",
            "chat_close_exit": "アプリを完全終了する時、アプリが開いたチャット窓も閉じます",
            "chat_geo_use": "チャット窓の位置と大きさを覚えて、次回も同じ場所に開きます",
            "chat_geo_x": "チャット窓の左端の位置（ピクセル）",
            "chat_geo_y": "チャット窓の上端の位置（ピクセル）",
            "close_tray": "×ボタンで終了せず、トレイに隠れます。終了はトレイメニューから",
            "detection": "Museの発言を拡張内で解析して顔の感情を変えます。本文はブラウザの外に出ません",
            "extra": "標準5種以外の感情22種を使えるようにします。画面共有時はオフがおすすめ",
            "frequency": "ひとこと自動連携でClaudeに作らせる頻度と件数",
            "weather_enabled": "ガジェットに天気と気温を表示します（Open-Meteo）",
            "weather_place": "天気を表示する地名。入力後に「座標を取得」を押してください",
            "weather_lat": "天気取得に使う緯度",
            "weather_lon": "天気取得に使う経度",
            "apps_list": "アプリ起動時に一緒に開くアプリの一覧",
            "voice_status": "音声エンジンの接続確認や話者取得の結果",
        }
        for attr, tip in tips.items():
            widget = getattr(self, attr, None)
            if widget is not None and hasattr(widget, "setToolTip"):
                widget.setToolTip(tr(tip))
        for attr in ("geo_x", "geo_y", "geo_w", "geo_h"):
            widget = getattr(self, attr, None)
            if widget is not None:
                widget.setToolTip(tr("ガジェット窓の位置と大きさ（ピクセル）"))
        for attr in ("chat_geo_w", "chat_geo_h"):
            widget = getattr(self, attr, None)
            if widget is not None:
                widget.setToolTip(tr("チャット窓の大きさ（ピクセル）"))
        for combo, tip in (
                (getattr(self, "theme_combo_basic", None),
                 "テーマの基本選択（ダーク／ライト／システム設定／ランダム）"),
                (getattr(self, "theme_combo_light", None),
                 "明るいテーマから選ぶ（一番下はライト系ランダム）"),
                (getattr(self, "theme_combo_dark", None),
                 "暗いテーマから選ぶ（一番下はダーク系ランダム）")):
            if combo is not None:
                combo.setToolTip(tr(tip))
        group_tips = [
            (getattr(self, "motion_radios", {}),
             {"breathing": "ゆっくり拡大縮小する呼吸のような動き",
              "ken_burns": "画像がゆっくりパン・ズームする動き",
              "none": "待機中は静止画のまま"}),
        ]
        for group, mapping in group_tips:
            for value, widget in group.items():
                if value in mapping:
                    widget.setToolTip(tr(mapping[value]))
        for widget in getattr(self, "kb_pattern_checks", {}).values():
            widget.setToolTip(tr("Ken Burnsの動き方。複数選ぶとランダムに切り替わります"))
        for widget in getattr(self, "tr_effect_checks", {}).values():
            widget.setToolTip(tr("顔画像が切り替わる時のエフェクト。複数選ぶとランダム"))
        for widget in getattr(self, "appearance_show", {}).values():
            widget.setToolTip(tr("ガジェットにこの項目を表示するかどうか"))
        for widget in getattr(self, "appearance_sizes", {}).values():
            widget.setToolTip(tr("この項目の表示サイズ"))
        voice_tips = {
            "engine": "読み上げに使う音声エンジン",
            "speaker": "話者。一覧取得で名前から選べます。IDの直接入力も可",
            "fetch_speakers": "エンジンから話者一覧を取得します（エンジン起動中のみ）",
            "web_voice": "ブラウザ標準の音声名。空欄で自動選択",
            "openai_base_url": "OpenAI互換APIのベースURL",
            "openai_api_key": "APIキー。設定ファイルに保存されます",
            "openai_model": "TTSモデル名",
            "openai_voice": "声の名前",
            "speed": "読み上げの速さ",
            "volume": "読み上げの音量",
            "pause": "文と文の間の長さ（秒）",
            "auto_read": "新しい発言を自動で読み上げます",
            "check": "エンジンに接続できるか確認します",
            "launch": "エンジンの実行ファイルを起動します",
            "test": "今の設定でテスト音声を再生します",
        }
        for controls in getattr(self, "voice_controls", {}).values():
            for key, widget in controls.items():
                if key in voice_tips and hasattr(widget, "setToolTip"):
                    widget.setToolTip(tr(voice_tips[key]))
        for controls in getattr(self, "engine_registry", {}).values():
            if "path" in controls:
                controls["path"].setToolTip(tr(
                    "エンジンの実行ファイル。空欄なら自動検出を試みます"))
            if "register" in controls:
                controls["register"].setToolTip(tr(
                    "アプリ起動時にこのエンジンも自動で起こします"))
            if "close_on_exit" in controls:
                controls["close_on_exit"].setToolTip(tr(
                    "アプリ終了時にこのエンジンも終了します"
                    "（アプリが起動したものだけ）"))
        # Buttons by label, for anything not covered above.
        button_tips = {
            tr("適用"): "設定を保存してガジェットへ反映します（画面は閉じません）",
            tr("保存"): "設定を保存して画面を閉じます",
            tr("取消"): "保存せずに画面を閉じます",
            tr("このソフトウェアについて"): "バージョンとライセンス情報",
            tr("初期設定ウィザードを再実行"): "初期設定ウィザードをもう一度実行します",
            tr("参照…"): "ファイルを選んでパスを入力します",
            tr("現在の位置を数値に反映"): "今のガジェット窓の位置と大きさを数値欄へ入れます",
            tr("座標を取得"): "地名から緯度・経度を取得します",
            tr("追加"): "新しい項目を追加します",
            tr("編集"): "選択中の項目を編集します",
            tr("削除"): "選択中の項目を削除します",
        }
        for button in self.findChildren(QPushButton):
            if not button.toolTip() and button.text() in button_tips:
                button.setToolTip(button_tips[button.text()])
        # Width audit: text fields and combos shrink with the dialog
        # instead of forcing it wider (long paths, URLs, other
        # languages' longer labels). Spins stay compact.
        for edit in self.findChildren(QLineEdit):
            edit.setMinimumWidth(60)
            edit.setMaximumWidth(460)
            edit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        for combo in self.findChildren(QComboBox):
            if 0 < combo.minimumWidth() == combo.maximumWidth():
                continue  # already pinned to a fixed width on purpose
            combo.setMinimumWidth(60)
            combo.setMaximumWidth(360)
            combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # Engine paths keep taking the surplus width.
        for controls in getattr(self, "engine_registry", {}).values():
            controls["path"].setMaximumWidth(16777215)
            controls["path"].setSizePolicy(
                QSizePolicy.Ignored, QSizePolicy.Fixed)
        for spin in self.findChildren(QSpinBox):
            spin.setMaximumWidth(110)
        for spin in self.findChildren(QDoubleSpinBox):
            spin.setMaximumWidth(110)
        # Basic-tab compaction: the packed one-row groups keep their
        # widths despite the audit above (fixed geometry spins and
        # short weather fields, a capped profile combo, and a
        # natural-width language combo).
        for attr in ("chat_geo_x", "chat_geo_y", "chat_geo_w",
                     "chat_geo_h", "geo_x", "geo_y", "geo_w", "geo_h"):
            spin = getattr(self, attr, None)
            if spin is not None:
                spin.setFixedWidth(92)
        for attr, width in (("weather_lat", 110), ("weather_lon", 110),
                            ("weather_place", 240)):
            field = getattr(self, attr, None)
            if field is not None:
                field.setFixedWidth(width)
        combo = getattr(self, "profile_combo", None)
        if combo is not None:
            combo.setMaximumWidth(240)
        combo = getattr(self, "language_combo", None)
        if combo is not None:
            combo.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        # Design tab: the layout and image-fit combos keep their
        # natural width, left-aligned, instead of stretching across
        # their group (the layout combo is additionally capped so a
        # long layout name cannot force the dialog wide).
        for attr in ("layout_combo", "fit_combo"):
            combo = getattr(self, attr, None)
            if combo is not None:
                combo.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        combo = getattr(self, "layout_combo", None)
        if combo is not None:
            combo.setMaximumWidth(320)

    # -- basic
    def _basic_tab(self):
        w = QWidget(); layout = QVBoxLayout(w)

        avatar = make_group(tr("アバター"))
        avatar_row = QHBoxLayout(avatar)
        self.avatar_name = QLineEdit(self.cfg["avatar_name"])
        self.avatar_name.setToolTip(tr("アバターの名前。ロゴと声のテスト、ひとことの{name}に使われます"))
        self.window_title = QLineEdit(self.cfg["window_title"])
        self.window_title.setToolTip(tr("ガジェット内のロゴ横に表示されるタイトル"))
        self.language_combo = QComboBox()
        self.language_combo.setToolTip(tr("アプリの表示言語"))
        for code, label in i18n.LANGUAGES:
            self.language_combo.addItem(label, code)
        idx = self.language_combo.findData(self.cfg.get("language", "system"))
        self.language_combo.setCurrentIndex(max(0, idx))
        # Label+value pairs: small gap inside a pair, a larger gap
        # before the next pair (the dialog-wide pass normalizes layout
        # spacing to the small gap; addSpacing carries the larger one).
        avatar_row.addWidget(QLabel(tr("アバター名")))
        avatar_row.addWidget(self.avatar_name, 1)
        avatar_row.addSpacing(18)
        avatar_row.addWidget(QLabel(tr("表示タイトル")))
        avatar_row.addWidget(self.window_title, 1)
        avatar_row.addSpacing(18)
        avatar_row.addWidget(QLabel(tr("言語")))
        avatar_row.addWidget(self.language_combo)
        layout.addWidget(avatar)

        chat = make_group(tr("チャット窓"))
        chat_layout = QVBoxLayout(chat)
        self.chat_auto = QCheckBox(tr("起動時にチャット窓を開く"))
        self.chat_auto.setChecked(self.cfg["chat"].get("auto_open", True))
        self.chat_close_exit = QCheckBox(tr("終了時にチャット窓も閉じる"))
        self.chat_close_exit.setChecked(
            self.cfg["chat"].get("close_on_exit", True))
        self.chat_geo_use = QCheckBox(tr("チャット窓の位置を覚える"))
        self.chat_geo_use.setChecked(
            self.cfg["chat"].get("remember_geometry", True))
        self.browser_path = QLineEdit(self.cfg["chat"].get("browser_path", ""))
        self.browser_path.setToolTip(tr("空欄ならBrave／Chrome／Edgeを自動検出します"))
        self.browser_path.setPlaceholderText(
            tr("空欄＝Brave／Chrome／Edgeを自動検出"))
        browse = QPushButton(tr("参照…"))
        browse.clicked.connect(lambda: self._browse_into(self.browser_path))
        chat_checks = QHBoxLayout()
        chat_checks.addWidget(self.chat_auto)
        chat_checks.addWidget(self.chat_close_exit)
        chat_checks.addWidget(self.chat_geo_use)
        chat_checks.addSpacing(18)
        chat_checks.addWidget(QLabel(tr("ブラウザ")))
        chat_checks.addWidget(self.browser_path, 1)
        chat_checks.addWidget(browse)
        chat_layout.addLayout(chat_checks)
        chat_geo = self.cfg["chat"].get("geometry") or {}
        main_geo = self.main.geometry()
        self.chat_geo_x, self.chat_geo_y = QSpinBox(), QSpinBox()
        self.chat_geo_w, self.chat_geo_h = QSpinBox(), QSpinBox()
        for spin, val in [
                (self.chat_geo_x, chat_geo.get("x", main_geo.x())),
                (self.chat_geo_y, chat_geo.get(
                    "y", main_geo.y() + main_geo.height())),
                (self.chat_geo_w, chat_geo.get("w", main_geo.width())),
                (self.chat_geo_h, chat_geo.get("h", main_geo.height()))]:
            spin.setRange(-10000, 10000); spin.setValue(val)
        geo_row = QHBoxLayout()
        geo_row.addWidget(QLabel(tr("位置・大きさ(px)")))
        for i, (label, spin) in enumerate([
                ("X", self.chat_geo_x), ("Y", self.chat_geo_y),
                (tr("幅"), self.chat_geo_w),
                (tr("高さ"), self.chat_geo_h)]):
            if i:
                geo_row.addSpacing(18)
            geo_row.addWidget(QLabel(label)); geo_row.addWidget(spin)
        geo_row.addStretch(1)
        chat_layout.addLayout(geo_row)
        layout.addWidget(chat)

        gadget = make_group(tr("ガジェット窓"))
        gadget_layout = QVBoxLayout(gadget)
        geo = self.main.geometry()
        self.geo_x, self.geo_y = QSpinBox(), QSpinBox()
        self.geo_w, self.geo_h = QSpinBox(), QSpinBox()
        for spin, val in [(self.geo_x, geo.x()), (self.geo_y, geo.y()),
                          (self.geo_w, geo.width()), (self.geo_h, geo.height())]:
            spin.setRange(-10000, 10000); spin.setValue(val)
        gadget_row = QHBoxLayout()
        gadget_row.addWidget(QLabel(tr("位置・大きさ(px)")))
        for i, (label, spin) in enumerate([
                ("X", self.geo_x), ("Y", self.geo_y),
                (tr("幅"), self.geo_w), (tr("高さ"), self.geo_h)]):
            if i:
                gadget_row.addSpacing(18)
            gadget_row.addWidget(QLabel(label)); gadget_row.addWidget(spin)
        gadget_row.addSpacing(18)
        reflect = QPushButton(tr("現在の位置を数値に反映"))
        reflect.clicked.connect(self._reflect_geometry)
        gadget_row.addWidget(reflect)
        gadget_row.addStretch(1)
        gadget_layout.addLayout(gadget_row)
        gadget_checks = QHBoxLayout()
        self.close_tray = QCheckBox(tr("閉じるボタンでトレイに隠す"))
        self.close_tray.setChecked(self.cfg.get("close_to_tray", True))
        gadget_checks.addWidget(self.close_tray)
        gadget_checks.addSpacing(18)
        self.autostart_os = QCheckBox(tr("Windows起動時にYoMuseを起動"))
        self.autostart_os.setChecked(self._autostart_initial_state())
        if sys.platform != "win32":
            self.autostart_os.setEnabled(False)
            self.autostart_os.setToolTip(
                tr("Windowsでのみ利用できます"))
        else:
            self.autostart_os.setToolTip(tr(
                "Windowsのログオン時にYoMuseを自動で起動します"
                "（ユーザーのRunキーに登録）"))
        gadget_checks.addWidget(self.autostart_os)
        gadget_checks.addStretch(1)
        gadget_layout.addLayout(gadget_checks)
        layout.addWidget(gadget)

        weather_group = make_group(tr("天気"))
        weather_layout = QVBoxLayout(weather_group)
        weather = self.cfg.get("weather", {})
        self.weather_enabled = QCheckBox(tr("天気・気温を表示（Open-Meteo）"))
        self.weather_enabled.setChecked(weather.get("enabled", True))
        self.weather_place = QLineEdit(weather.get("place_name", ""))
        self.weather_place.setPlaceholderText(tr("例: 交野、大阪、Kyoto"))
        lat, lon = weather.get("latitude"), weather.get("longitude")
        self.weather_lat = QLineEdit("" if lat is None else str(lat))
        self.weather_lon = QLineEdit("" if lon is None else str(lon))
        geocode_btn = QPushButton(tr("座標を取得"))
        geocode_btn.clicked.connect(self._geocode_weather_place)
        weather_row = QHBoxLayout()
        weather_row.addWidget(self.weather_enabled)
        weather_row.addSpacing(18)
        weather_row.addWidget(QLabel(tr("天気の地名")))
        weather_row.addWidget(self.weather_place)
        weather_row.addWidget(geocode_btn)
        weather_row.addSpacing(18)
        weather_row.addWidget(QLabel(tr("緯度")))
        weather_row.addWidget(self.weather_lat)
        weather_row.addSpacing(18)
        weather_row.addWidget(QLabel(tr("経度")))
        weather_row.addWidget(self.weather_lon)
        weather_row.addStretch(1)
        weather_layout.addLayout(weather_row)
        self.weather_geo_status = QLabel("")
        weather_layout.addWidget(self.weather_geo_status)
        layout.addWidget(weather_group)

        profile_group = make_group(tr("設定プロファイル"))
        profile_group.setToolTip(tr(
            "現在の設定を名前付きプロファイルとして保存し、切り替えできます。"
            "プロファイルは設定のみで、ひとこと（lines.json）は含まれません。"
            "ひとこと上限・投稿間隔・1回の件数は全プロファイル共通です。"))
        profile_layout = QVBoxLayout(profile_group)
        self.profile_state_label = QLabel("")
        profile_row = QHBoxLayout()
        profile_row.addWidget(self.profile_state_label)
        self.profile_combo = QComboBox()
        self._refresh_profile_combo()
        profile_row.addWidget(self.profile_combo, 1)
        switch_btn = QPushButton(tr("切替"))
        switch_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        switch_btn.clicked.connect(self._switch_profile)
        profile_row.addWidget(switch_btn)
        delete_btn = QPushButton(tr("削除"))
        delete_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        delete_btn.clicked.connect(self._delete_profile)
        profile_row.addWidget(delete_btn)
        profile_row.addSpacing(18)
        save_as_btn = QPushButton(tr("名前を付けて保存"))
        save_as_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        save_as_btn.clicked.connect(self._save_profile_as)
        profile_row.addWidget(save_as_btn)
        export_btn = QPushButton(tr("エクスポート"))
        export_btn.setToolTip(tr("設定をファイルへエクスポートします"))
        export_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        export_btn.clicked.connect(self._export_settings_file)
        profile_row.addWidget(export_btn)
        import_btn = QPushButton(tr("インポート"))
        import_btn.setToolTip(tr("設定をファイルからインポートします"))
        import_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        import_btn.clicked.connect(self._import_settings_file)
        profile_row.addWidget(import_btn)
        profile_row.addStretch(1)
        profile_layout.addLayout(profile_row)
        layout.addWidget(profile_group)
        layout.addStretch(1)
        return scroll_wrap(w)

    # -- OS boot auto-start (Windows Run key, HKCU)
    def _autostart_command(self):
        if getattr(sys, "frozen", False):
            return core.autostart_command(sys.executable, frozen=True)
        return core.autostart_command(sys.executable, str(HERE / "app.py"))

    def _autostart_initial_state(self):
        """The checkbox mirrors the registry, not just the config:
        ON iff the Run entry exists and points at this app."""
        if sys.platform == "win32":
            return core.autostart_is_on(core.autostart_read(),
                                        self._autostart_command())
        return bool(self.cfg.get("autostart_os", False))

    def _apply_autostart_setting(self):
        check = getattr(self, "autostart_os", None)
        if check is None:
            return
        enabled = check.isChecked()
        self.cfg["autostart_os"] = enabled
        if sys.platform != "win32":
            return
        try:
            if enabled:
                # Writing on toggle-on also repairs a stale path.
                core.autostart_write(self._autostart_command())
            else:
                core.autostart_remove()
        except OSError as e:
            QMessageBox.warning(
                self, tr("自動起動"),
                tr("自動起動の設定に失敗しました: {error}", error=e))

    def _select_ken_burns(self, *_args):
        radio = getattr(self, "motion_radios", {}).get("ken_burns")
        if radio is not None and not radio.isChecked():
            radio.setChecked(True)

    def _update_motion_controls(self):
        # Strength/patterns stay editable even while breathing is selected;
        # changing either one switches the motion to Ken Burns.
        if hasattr(self, "kb_intensity"):
            self.kb_intensity.setEnabled(True)
        for check in getattr(self, "kb_pattern_checks", {}).values():
            check.setEnabled(True)

    def _geocode_weather_place(self):
        name = self.weather_place.text().strip()
        if not name:
            self.weather_geo_status.setText(tr("地名を入れてください"))
            return
        self.weather_geo_status.setText(tr("検索中…"))
        self._geo_result = None

        def work():
            self._geo_result = core.geocode_place(name)

        threading.Thread(target=work, daemon=True).start()
        timer = QTimer(self)

        def check():
            if self._geo_result is None:
                return
            timer.stop()
            results = self._geo_result
            if not results:
                self.weather_geo_status.setText(
                    tr("見つかりませんでした。地名を変えてみてください"))
                return
            top = results[0]
            self.weather_lat.setText(str(top["latitude"]))
            self.weather_lon.setText(str(top["longitude"]))
            label = " ".join(x for x in (top["name"], top["admin1"],
                                          top["country"]) if x)
            extra = (tr("（他に{count}件の候補）", count=len(results) - 1)
                     if len(results) > 1 else "")
            self.weather_geo_status.setText(f"✓ {label}{extra}")

        timer.timeout.connect(check)
        timer.start(200)

    def done(self, result):
        self.cfg["settings_dialog_size"] = {
            "w": self.width(), "h": self.height()}
        core.save_json(CONFIG_PATH, self.cfg)
        super().done(result)

    def _rerun_wizard(self):
        if SetupWizard(self.cfg, self.main.hub, self, store=getattr(self.main, "store", None)).exec() == QDialog.Accepted:
            QMessageBox.information(self, tr("完了"), tr("初期設定を保存しました。"))

    # -- settings profiles / backup (1.04)
    def _refresh_profile_state(self):
        if not hasattr(self, "profile_state_label"):
            return
        name = core.current_profile_name(self.cfg)
        self.profile_state_label.setText(
            tr("現在: {name}", name=name or tr("カスタム")))

    def _refresh_profile_combo(self):
        current = self.profile_combo.currentText() \
            if hasattr(self, "profile_combo") else ""
        self.profile_combo.clear()
        self.profile_combo.addItems(core.list_profiles())
        idx = self.profile_combo.findText(current)
        if idx >= 0:
            self.profile_combo.setCurrentIndex(idx)
        self._refresh_profile_state()

    def _save_profile_as(self):
        name, ok = QInputDialog.getText(
            self, tr("設定プロファイル"), tr("プロファイル名"))
        if not ok or not name.strip():
            return
        clean_preview = core.sanitize_profile_name(name)
        if clean_preview and clean_preview in core.list_profiles():
            if QMessageBox.question(
                    self, tr("設定プロファイル"),
                    tr("プロファイル「{name}」は既にあります。"
                       "上書きしますか？", name=clean_preview)
                    ) != QMessageBox.Yes:
                return
        # Save the settings as currently shown in the dialog first,
        # so the profile matches what the user sees.
        self._save(close=False)
        try:
            clean = core.save_profile(self.cfg, name)
        except ValueError:
            QMessageBox.warning(
                self, tr("設定プロファイル"),
                tr("その名前は使えません。別の名前を指定してください。"))
            return
        core.mark_active_profile(self.cfg, clean)
        core.save_json(CONFIG_PATH, self.cfg)
        self._refresh_profile_combo()
        self.profile_combo.setCurrentText(clean)
        QMessageBox.information(
            self, tr("設定プロファイル"),
            tr("プロファイル「{name}」を保存しました。", name=clean))

    def _apply_loaded_config(self, loaded, source_label,
                             profile_name=None):
        if core.current_profile_name(self.cfg) is None:
            # Custom state: the current settings exist in no profile,
            # so switching away loses them for good.  Say so plainly.
            question = tr(
                "現在の設定はカスタムです"
                "（どのプロファイルにも保存されていません）。\n"
                "「{name}」に切り替えると、現在の設定は失われます。"
                "切り替えますか？\n"
                "置き換えた設定は保存され、この設定画面は閉じます。"
                "完全な反映にはアプリの再起動が必要です。",
                name=source_label)
        else:
            question = tr(
                "現在の設定を「{name}」で置き換えますか？\n"
                "置き換えた設定は保存され、この設定画面は閉じます。"
                "完全な反映にはアプリの再起動が必要です。",
                name=source_label)
        if QMessageBox.question(
                self, tr("設定プロファイル"),
                question) != QMessageBox.Yes:
            return
        loaded = core.apply_profile_overlay(self.cfg, loaded)
        self.cfg.clear()
        self.cfg.update(loaded)
        core.mark_active_profile(self.cfg, profile_name)
        core.save_json(CONFIG_PATH, self.cfg)
        if getattr(self, "main", None) is not None and \
                hasattr(self.main, "refresh_from_settings"):
            self.main.refresh_from_settings()
        QMessageBox.information(
            self, tr("設定プロファイル"),
            tr("設定を切り替えました。再起動すると完全に反映されます。"))
        self.accept()

    def _switch_profile(self):
        name = self.profile_combo.currentText()
        if not name:
            QMessageBox.information(
                self, tr("設定プロファイル"),
                tr("保存済みプロファイルがありません。"))
            return
        try:
            loaded = core.load_profile(name)
        except (ValueError, FileNotFoundError) as exc:
            QMessageBox.warning(
                self, tr("設定プロファイル"),
                tr("プロファイルを読み込めませんでした: {error}", error=exc))
            return
        self._apply_loaded_config(loaded, name, profile_name=name)

    def _delete_profile(self):
        name = self.profile_combo.currentText()
        if not name:
            return
        if QMessageBox.question(
                self, tr("設定プロファイル"),
                tr("プロファイル「{name}」を削除しますか？\n"
                   "現在の設定そのものは削除されません。",
                   name=name)) != QMessageBox.Yes:
            return
        try:
            core.delete_profile(name)
        except ValueError:
            QMessageBox.warning(
                self, tr("設定プロファイル"),
                tr("その名前は使えません。別の名前を指定してください。"))
            return
        if self.cfg.get("active_profile") == name:
            core.mark_active_profile(self.cfg, None)
            core.save_json(CONFIG_PATH, self.cfg)
        self._refresh_profile_combo()

    def _export_settings_file(self):
        path, _ = QFileDialog.getSaveFileName(
            self, tr("設定をエクスポート"), "yomuse-settings.json",
            tr("JSONファイル (*.json)"))
        if not path:
            return
        self._save(close=False)
        core.export_config(self.cfg, path)
        QMessageBox.information(
            self, tr("設定プロファイル"),
            tr("設定をエクスポートしました。"))

    def _import_settings_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, tr("設定をインポート"), "",
            tr("JSONファイル (*.json)"))
        if not path:
            return
        try:
            loaded = core.import_config(path)
        except ValueError as exc:
            QMessageBox.warning(
                self, tr("設定プロファイル"),
                tr("設定ファイルとして読み込めませんでした: {error}",
                   error=exc))
            return
        name, ok = QInputDialog.getText(
            self, tr("設定プロファイル"),
            tr("インポートした設定をプロファイルとして保存します。名前"))
        saved_name = None
        if ok and name.strip():
            try:
                saved_name = core.save_profile(loaded, name)
                self._refresh_profile_combo()
            except ValueError:
                QMessageBox.warning(
                    self, tr("設定プロファイル"),
                    tr("その名前は使えません。別の名前を指定してください。"))
                return
        self._apply_loaded_config(loaded, Path(path).name,
                                  profile_name=saved_name)

    def _reflect_geometry(self):
        geo = self.main.geometry()
        self.geo_x.setValue(geo.x()); self.geo_y.setValue(geo.y())
        self.geo_w.setValue(geo.width()); self.geo_h.setValue(geo.height())

    def _browse_into(self, edit):
        path, _ = QFileDialog.getOpenFileName(self, tr("実行ファイルを選択"))
        if path:
            edit.setText(path)

    # -- appearance (simple settings; font/colour detail is next version)
    def _avatar_display_group(self):
        display = make_group(tr("アバター表示設定"))
        display_layout = QVBoxLayout(display)
        display_row = QHBoxLayout()
        self.fit_combo = QComboBox()
        self.fit_combo.setToolTip(tr("パン＆スキャンは枠いっぱいに切り取り、レターボックスは全体を表示します"))
        self.fit_combo.addItem(tr("パン＆スキャン（枠いっぱい・切れる）"),
                               "pan_scan")
        self.fit_combo.addItem(tr("レターボックス（全体表示・余白は黒）"),
                               "letterbox")
        self.fit_combo.setCurrentIndex(
            1 if self.cfg.get("image_fit") == "letterbox" else 0)
        fit_label = QLabel(tr("画像の表示方法"))
        display_row.addWidget(fit_label)
        display_row.addWidget(self.fit_combo)
        display_row.addWidget(QLabel(tr("動き")))
        self.motion_radios = {}
        motion_group = QButtonGroup(self)
        for value, label in [("breathing", tr("呼吸")),
                             ("ken_burns", "Ken Burns"),
                             ("none", tr("なし"))]:
            radio = QRadioButton(tr(label))
            radio.setChecked(self.cfg.get("avatar_motion", "breathing") == value)
            radio.toggled.connect(self._update_motion_controls)
            motion_group.addButton(radio)
            self.motion_radios[value] = radio
            display_row.addWidget(radio)
        display_row.addStretch(1)
        display_layout.addLayout(display_row)

        kb = self.cfg.get("ken_burns", {})
        kb_row = QHBoxLayout()
        kb_label = QLabel(tr("Ken Burns強さ"))
        kb_row.addWidget(kb_label)
        self.kb_intensity = QSpinBox(); self.kb_intensity.setRange(1, 10)
        self.kb_intensity.setToolTip(tr("Ken Burnsの動きの大きさ。変えると動きがKen Burnsに切り替わります"))
        self.kb_intensity.setValue(kb.get("intensity", 3))
        self.kb_intensity.valueChanged.connect(self._select_ken_burns)
        kb_row.addWidget(self.kb_intensity)
        kb_row.addWidget(QLabel(tr("Ken Burnsパターン")))
        self.kb_pattern_checks = {}
        selected_patterns = set(kb.get("patterns") or [])
        for value, label in [("linear", tr("リニア")), ("arc", tr("アーク")),
                             ("wave", tr("ウェーブ")), ("spiral_in", tr("スパイラル")),
                             ("zigzag", tr("ジグザグ")),
                             ("edge_scan", tr("エッジスキャン"))]:
            check = QCheckBox(tr(label))
            check.setChecked(value in selected_patterns)
            check.toggled.connect(self._select_ken_burns)
            self.kb_pattern_checks[value] = check
            kb_row.addWidget(check)
        kb_row.addStretch(1)
        display_layout.addLayout(kb_row)

        transition = self.cfg.get("transition", {})
        tr_row = QHBoxLayout()
        tr_label = QLabel(tr("切替エフェクト"))
        tr_row.addWidget(tr_label)
        self.tr_effect_checks = {}
        selected_effects = set(transition.get("effects") or [])
        for value, label in [("crossfade", tr("クロスフェード")),
                             ("zoom", tr("ズーム")), ("wipe", tr("ワイプ")),
                             ("grid", tr("グリッド")), ("shutter", tr("シャッター")),
                             ("slide", tr("スライド")), ("fade_black", tr("黒フェード"))]:
            check = QCheckBox(tr(label))
            check.setChecked(value in selected_effects)
            self.tr_effect_checks[value] = check
            tr_row.addWidget(check)
        tr_row.addWidget(QLabel(tr("切替時間(ms)")))
        self.tr_duration = QSpinBox(); self.tr_duration.setRange(0, 3000)
        self.tr_duration.setToolTip(tr("顔画像が切り替わるエフェクトの時間"))
        self.tr_duration.setValue(transition.get("duration_ms", 200))
        tr_row.addWidget(self.tr_duration)
        tr_row.addStretch(1)
        display_layout.addLayout(tr_row)
        # The three rows share one leading-label column width, so
        # each row's first control starts at the same x (the labels
        # differ in length, which used to stagger the controls).
        # The checkbox flows keep their natural widths: forcing
        # them into shared columns would widen the group past the
        # tab width.
        label_width = max(fit_label.sizeHint().width(),
                          kb_label.sizeHint().width(),
                          tr_label.sizeHint().width())
        for label in (fit_label, kb_label, tr_label):
            label.setMinimumWidth(label_width)
        self._update_motion_controls()
        return display


    def _theme_combo_changed(self, combo):
        """The last-operated theme dropdown wins: its value becomes
        the one stored selection."""
        value = combo.currentData()
        if value:
            self._theme_selection = value
        self._refresh_theme_state_label()

    def _refresh_theme_state_label(self):
        if not hasattr(self, "theme_state_label"):
            return
        # 「選択」 follows the dropdowns (the pending selection);
        # 「現在」 is the theme actually applied to the app right
        # now (applied_theme_name — the launch resolution, or the
        # last Apply/Save).  Changing a dropdown must not move
        # 「現在」 (#24); it moves only when a theme is applied,
        # and _save refreshes this label right after applying.
        self.theme_state_label.setText(tr(
            "選択: {selected} ／ 現在: {current}",
            selected=theme_selection_label(self._theme_selection),
            current=theme_label(applied_theme_name(self.cfg))))

    def _design_tab(self):
        w = QWidget(); layout = QVBoxLayout(w)
        appearance = self.cfg.get("appearance", {})

        # Theme selection: three dropdowns — 基本 (the scheme-level
        # choices), ライト and ダーク (the individual presets of
        # each family, with that family's random last).  Whichever
        # dropdown was operated last IS the selection (one stored
        # value overall); the label at the right shows the selected
        # theme and the theme actually in effect now, which is
        # what a random / system selection resolved to.
        theme_group = make_group(tr("テーマ"))
        theme_row = QHBoxLayout(theme_group)
        self._theme_selection = appearance.get("theme", "system")
        if self._theme_selection not in core.THEME_SELECTIONS:
            self._theme_selection = "system"
        self.theme_combo_basic = QComboBox()
        for value in ("dark", "light", "system", "random"):
            self.theme_combo_basic.addItem(
                theme_selection_label(value), value)
        self.theme_combo_light = QComboBox()
        for value in core.themes_in_family("light"):
            self.theme_combo_light.addItem(theme_label(value), value)
        self.theme_combo_light.addItem(
            theme_selection_label("random_light"), "random_light")
        self.theme_combo_dark = QComboBox()
        for value in core.themes_in_family("dark"):
            self.theme_combo_dark.addItem(theme_label(value), value)
        self.theme_combo_dark.addItem(
            theme_selection_label("random_dark"), "random_dark")
        for caption, combo in ((tr("基本"), self.theme_combo_basic),
                               (tr("ライト"), self.theme_combo_light),
                               (tr("ダーク"), self.theme_combo_dark)):
            theme_row.addWidget(QLabel(caption))
            combo.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            idx = combo.findData(self._theme_selection)
            combo.setCurrentIndex(idx if idx >= 0 else 0)
            combo.currentIndexChanged.connect(
                lambda _idx=0, c=combo: self._theme_combo_changed(c))
            theme_row.addWidget(combo)
        # One shared width for the three dropdowns (the widest
        # content wins), so the row reads as one aligned control
        # set instead of three unrelated widths.
        combo_width = max(
            combo.sizeHint().width()
            for combo in (self.theme_combo_basic,
                          self.theme_combo_light,
                          self.theme_combo_dark))
        for combo in (self.theme_combo_basic, self.theme_combo_light,
                      self.theme_combo_dark):
            combo.setFixedWidth(combo_width)
        self.theme_state_label = QLabel("")
        theme_row.addWidget(self.theme_state_label)
        theme_row.addStretch(1)
        self._refresh_theme_state_label()
        layout.addWidget(theme_group)

        layout_group = make_group(tr("レイアウト"))
        layout_row = QHBoxLayout(layout_group)
        self.layout_combo = QComboBox()
        self.layout_combo.setToolTip(tr("顔と情報の配置。窓の形に合わせて選んでください"))
        for key in LAYOUTS:
            self.layout_combo.addItem(layout_label(key), key)
        idx = self.layout_combo.findData(
            normalize_layout_key(self.cfg.get("layout_template")))
        self.layout_combo.setCurrentIndex(max(0, idx))
        layout_row.addWidget(self.layout_combo)
        layout_row.addStretch(1)
        layout.addWidget(layout_group)
        layout.addWidget(self._avatar_display_group())

        # Show/hide + font / text colour per target, merged into
        # one group (1.10): the old separate 表示する項目 group
        # duplicated this group's item list, and its grid made the
        # tab force horizontal scrolling.  The rows form one grid
        # with shared columns (round-3 #27): the item name, then
        # the EFFECTIVE font family and size in separate columns —
        # always the real values in force (the built-in default's
        # own name/size for an untouched target), never a bare
        # 「既定」 — then the buttons, then the show/hide checkbox
        # immediately after the button cluster (buttons + 表示
        # read as one group; the slack goes to a trailing stretch
        # column at the row's far right, not into a dead void
        # between the buttons and the checkbox).  The checkbox's
        # label states the state in words: 「表示」 when checked,
        # 「非表示」 when not.  The show items that are not font
        # targets （日付 / 状態表示 / 設定ボタン） get name +
        # labelled 表示 rows in the same grid, so every row's
        # columns line up.  The avatar name (logo) takes gradient
        # start/end colours instead of one colour.  Unset targets
        # keep the size-scale sizing and theme colours.
        fonts_group = make_group(tr("表示とフォント"))
        fonts_layout = QGridLayout(fonts_group)
        self.appearance_show = {}
        show = appearance.get("show", {})
        self.appearance_fonts = {}
        stored_fonts = appearance.get("fonts", {})
        if isinstance(stored_fonts, dict):
            for target in core.FONT_TARGETS:
                entry = core.normalize_font_entry(stored_fonts.get(target))
                if entry:
                    self.appearance_fonts[target] = entry
        self.font_status = {}
        self.font_buttons = {}

        def show_check(key):
            check = QCheckBox()
            check.setToolTip(tr("この項目を表示するかどうか"))
            check.setChecked(show.get(key, True))
            check.toggled.connect(
                lambda on, c=check: c.setText(
                    tr("表示") if on else tr("非表示")))
            check.setText(tr("表示") if check.isChecked()
                          else tr("非表示"))
            self.appearance_show[key] = check
            return check

        row_idx = 0
        for key, label in [
                ("logo", tr("アバター名")), ("clock", tr("時計")),
                ("weather", tr("天気")), ("message", tr("ひとこと")),
                ("emotion_buttons", tr("感情ボタン"))]:
            check = show_check(key)
            fonts_layout.addWidget(QLabel(label), row_idx, 0)
            family_label = QLabel("")
            family_label.setMinimumWidth(170)
            size_label = QLabel("")
            size_label.setMinimumWidth(86)
            self.font_status[key] = (family_label, size_label)
            fonts_layout.addWidget(family_label, row_idx, 1)
            fonts_layout.addWidget(size_label, row_idx, 2)
            font_btn = QPushButton(tr("フォント"))
            font_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            font_btn.setToolTip(tr("フォント（種類・大きさ・太字・斜体）を選ぶ"))
            font_btn.clicked.connect(
                lambda _=False, k=key: self._pick_font(k))
            self.font_buttons[key] = font_btn
            fonts_layout.addWidget(font_btn, row_idx, 3)
            if key == "logo":
                color_cell = QWidget()
                color_row = QHBoxLayout(color_cell)
                color_row.setContentsMargins(0, 0, 0, 0)
                color_row.setSpacing(6)
                start_btn = QPushButton(tr("開始色"))
                start_btn.setSizePolicy(
                    QSizePolicy.Fixed, QSizePolicy.Fixed)
                start_btn.setToolTip(tr("アバター名グラデーションの開始色"))
                start_btn.clicked.connect(
                    lambda _=False: self._pick_gradient_color(
                        "gradient_start"))
                color_row.addWidget(start_btn)
                end_btn = QPushButton(tr("終了色"))
                end_btn.setSizePolicy(
                    QSizePolicy.Fixed, QSizePolicy.Fixed)
                end_btn.setToolTip(tr("アバター名グラデーションの終了色"))
                end_btn.clicked.connect(
                    lambda _=False: self._pick_gradient_color("gradient_end"))
                color_row.addWidget(end_btn)
                fonts_layout.addWidget(color_cell, row_idx, 4)
            else:
                color_btn = QPushButton(tr("文字色"))
                color_btn.setSizePolicy(
                    QSizePolicy.Fixed, QSizePolicy.Fixed)
                color_btn.setToolTip(tr("文字の色を選ぶ"))
                color_btn.clicked.connect(
                    lambda _=False, k=key: self._pick_text_color(k))
                fonts_layout.addWidget(color_btn, row_idx, 4)
            reset_btn = QPushButton(tr("リセット"))
            reset_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            reset_btn.setToolTip(tr("この項目のフォント・色を既定に戻す"))
            reset_btn.clicked.connect(
                lambda _=False, k=key: self._reset_font(k))
            fonts_layout.addWidget(reset_btn, row_idx, 5)
            fonts_layout.addWidget(check, row_idx, 6)
            self._refresh_font_status(key)
            row_idx += 1
        for key, label in [("date", tr("日付")), ("status", tr("状態表示")),
                           ("settings_buttons", tr("設定ボタン"))]:
            check = show_check(key)
            fonts_layout.addWidget(QLabel(label), row_idx, 0)
            if key == "date":
                # Date format (1.11): field order + month style,
                # on the date row itself so label and values stay
                # paired.  Stored under appearance.date_format.
                stored_df = core.date_format_setting(self.cfg)
                self.date_order_combo = QComboBox()
                for data, text in [("ymd", tr("年・月・日")),
                                   ("mdy", tr("月・日・年")),
                                   ("dmy", tr("日・月・年"))]:
                    self.date_order_combo.addItem(text, data)
                idx = self.date_order_combo.findData(stored_df["order"])
                self.date_order_combo.setCurrentIndex(max(0, idx))
                self.date_order_combo.setToolTip(
                    tr("日付の並び順"))
                fonts_layout.addWidget(self.date_order_combo, row_idx, 1)
                self.date_month_combo = QComboBox()
                for data, text in [("num", tr("月は数字")),
                                   ("name", tr("月は英語名（Dec）"))]:
                    self.date_month_combo.addItem(text, data)
                idx = self.date_month_combo.findData(stored_df["month"])
                self.date_month_combo.setCurrentIndex(max(0, idx))
                self.date_month_combo.setToolTip(
                    tr("月の表記"))
                fonts_layout.addWidget(self.date_month_combo, row_idx, 2)
            fonts_layout.addWidget(check, row_idx, 6)
            row_idx += 1
        # Slack lands in the trailing column, after the 表示
        # checkbox — the buttons and the checkbox stay one group.
        fonts_layout.setColumnStretch(7, 1)
        layout.addWidget(fonts_group)
        layout.addStretch(1)
        return scroll_wrap(w)

    # -- custom fonts (design tab)
    def _fonts_probe_cfg(self):
        """self.cfg with the dialog's in-progress font overrides
        in place of the saved ones, so effective values resolve
        against what the user is looking at right now."""
        probe = dict(self.cfg)
        probe["appearance"] = {
            **self.cfg.get("appearance", {}),
            "fonts": self.appearance_fonts}
        return probe

    def _default_font_family(self):
        """The app's runtime default font family — the family an
        untouched target is really rendered in."""
        app = QApplication.instance()
        return app.font().family() if app is not None else ""

    def _effective_font(self, key):
        return core.effective_font(
            self._fonts_probe_cfg(), key, self._default_font_family())

    def _refresh_font_status(self, key):
        """Row status (#27): the EFFECTIVE font, always — family
        in its own column, size in the next, resolved over the
        built-in default, so an untouched target shows the actual
        default font name and size in force (never 「既定」).
        The chosen colour is not shown as a code anywhere: the
        family/size text itself is rendered in it (the avatar
        name uses its gradient start colour).  No colour set =
        the normal text colour."""
        labels = getattr(self, "font_status", {}).get(key)
        if labels is None:
            return
        family_label, size_label = labels
        eff = self._effective_font(key)
        family_label.setText(eff["family"] or "—")
        bits = [f"{eff['size']:g}pt"]
        if eff["bold"]:
            bits.append(tr("太字"))
        if eff["italic"]:
            bits.append(tr("斜体"))
        size_label.setText(" ".join(bits))
        if key == "logo":
            colour = eff["gradient_start"] or eff["gradient_end"]
        else:
            colour = eff["color"]
        for label in (family_label, size_label):
            label.setStyleSheet(
                f"color:{colour}" if colour else "")

    def _pick_font(self, key):
        # The app's own picker (FontPickerDialog): QFontDialog
        # lost confirmed picks on the target machine and its
        # writing system could not be preselected.  The picker
        # opens SEEDED with the effective font (#27) — the stored
        # override resolved over the built-in default — so the
        # user adjusts from the current state instead of a blank
        # slate.  A confirmed pick is merged over the stored entry
        # (colour / gradient keys survive) and the row status
        # updates immediately.
        entry = dict(self.appearance_fonts.get(key, {}))
        eff = self._effective_font(key)
        seed = {"family": eff["family"], "size": eff["size"],
                "bold": eff["bold"], "italic": eff["italic"]}
        seed.update({k: entry[k] for k in
                     ("color", "gradient_start", "gradient_end")
                     if k in entry})
        dlg = FontPickerDialog(seed, self)
        if dlg.exec() != QDialog.Accepted:
            return
        picked = dlg.picked_entry()
        if not picked:
            return
        entry.update(picked)
        self.appearance_fonts[key] = entry
        self._refresh_font_status(key)

    def _pick_text_color(self, key):
        entry = dict(self.appearance_fonts.get(key, {}))
        current = QColor(entry.get("color")
                         or theme_palette(self.cfg)["text"])
        color = QColorDialog.getColor(current, self, tr("文字色を選択"))
        if not color.isValid():
            return
        entry["color"] = color.name()
        self.appearance_fonts[key] = entry
        self._refresh_font_status(key)

    def _pick_gradient_color(self, which):
        entry = dict(self.appearance_fonts.get("logo", {}))
        defaults = core.LOGO_GRADIENT_DEFAULTS[theme_scheme(self.cfg)]
        rgb = defaults[0] if which == "gradient_start" else defaults[2]
        current = QColor(entry.get(which)
                         or "#%02x%02x%02x" % rgb)
        color = QColorDialog.getColor(
            current, self,
            tr("グラデーションの開始色") if which == "gradient_start"
            else tr("グラデーションの終了色"))
        if not color.isValid():
            return
        entry[which] = color.name()
        self.appearance_fonts["logo"] = entry
        self._refresh_font_status("logo")

    def _reset_font(self, key):
        self.appearance_fonts.pop(key, None)
        self._refresh_font_status(key)

    # -- voice (per side; synced with the YoMuse extension)
    def _voice_tab(self):
        w = QWidget(); layout = QVBoxLayout(w)
        note = QLabel(tr(
            "Muse側と自分側で、エンジン・話者・速さ・音量・文の間を"
            "個別に設定できます。変更はYoMuse拡張と同期します。"))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.voice_controls = {}
        # One shared, full-width status line below both frames. Long
        # messages wrap here instead of widening one side's grid.
        self.voice_status = QLabel(tr("未確認"))
        self.voice_status.setWordWrap(True)
        self.voice_status.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.voice_status.setMinimumHeight(44)
        self.voice_status.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.voice_status.setFrameShape(QFrame.StyledPanel)
        sides = QHBoxLayout()
        for side, title in [("agent", tr("Muse側")), ("user", tr("自分側"))]:
            sides.addWidget(self._voice_side_group(side, title), 1)
        layout.addLayout(sides)
        self.stop_on_send = QCheckBox(tr("投稿したら読み上げを止める"))
        self.stop_on_send.setToolTip(tr("チャットに投稿した時点で、読み上げとキューを止めて思考中に切り替えます"))
        self.stop_on_send.setChecked(
            self.cfg.get("voice", {}).get("stop_on_send", True))
        layout.addWidget(self.stop_on_send)
        layout.addWidget(self._engine_registry_group())
        layout.addWidget(self.voice_status)
        layout.addStretch(1)
        return scroll_wrap(w)

    def _engine_registry_group(self):
        group = make_group(tr("エンジン登録（共通）"))
        grid = QGridLayout(group)
        # Path column takes all surplus width; everything else is fixed.
        grid.setColumnStretch(1, 1)
        self.engine_registry = {}
        registry = self.cfg.get("voice", {}).get("engines", {})
        for row, engine in enumerate(
                ("voicevox", "aivisspeech", "coeiroink")):
            entry = registry.get(engine, {})
            path = QLineEdit(entry.get("path", "")
                             or core.find_engine_executable(engine) or "")
            path.setPlaceholderText(tr("自動検出できなければ参照から選択"))
            # Dynamic width: shrink/grow with the dialog, never force
            # it wider than the other (fixed) items need.
            path.setMinimumWidth(60)
            path.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            browse = QPushButton(tr("参照…"))
            browse.clicked.connect(
                lambda _=False, edit=path: self._browse_into(edit))
            register = QCheckBox(tr("同時起動"))
            register.setChecked(entry.get("register", False))
            close_exit = QCheckBox(tr("一緒に終了"))
            close_exit.setChecked(entry.get("close_on_exit", False))
            self.engine_registry[engine] = {
                "path": path, "browse": browse, "register": register,
                "close_on_exit": close_exit}
            name_label = QLabel(engine_label(engine))
            name_label.setFixedWidth(110)
            browse.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            register.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            close_exit.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            grid.addWidget(name_label, row, 0)
            grid.addWidget(path, row, 1)
            grid.addWidget(browse, row, 2)
            grid.addWidget(register, row, 3)
            grid.addWidget(close_exit, row, 4)
        return group

    def _engine_registry_cfg(self):
        return {engine: {
                    "path": controls["path"].text().strip(),
                    "register": controls["register"].isChecked(),
                    "close_on_exit": controls["close_on_exit"].isChecked()}
                for engine, controls in self.engine_registry.items()}

    def _sync_engine_registry_from_app(self, app, deleted=False):
        """Keep the voice-tab engine registry in step with apps tab.

        Deleting (or editing away) the last simultaneous-launch
        entry for an engine clears its register flag in both the
        widgets and cfg, so the entry cannot resurrect on save.
        Editing an entry copies its path / close_on_exit into the
        registry.  Non-engine entries are ignored.
        """
        engine = core.engine_for_health_port((app or {}).get("health_port"))
        if engine is None:
            return
        if deleted:
            remaining = next(
                (other for other in self.cfg.get("apps", [])
                 if core.engine_for_health_port(
                     other.get("health_port")) == engine), None)
            if remaining is not None:
                self._sync_engine_registry_from_app(remaining)
                return
        registry = self.cfg.setdefault("voice", {}).setdefault(
            "engines", {})
        core.sync_engine_registry_entry(registry, app, deleted=deleted)
        controls = getattr(self, "engine_registry", {}).get(engine)
        if controls is None:
            return
        entry = registry.get(engine, {})
        if deleted:
            controls["register"].setChecked(False)
        else:
            controls["path"].setText(entry.get("path", ""))
            controls["close_on_exit"].setChecked(
                bool(entry.get("close_on_exit")))
            controls["register"].setChecked(True)

    def _voice_side_group(self, side, title):
        cfg = self.cfg.get("voice", {}).get(side, {})
        group = make_group(title)
        group.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        grid = QGridLayout(group)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        controls = {}

        engine = QComboBox()
        engine.setMinimumWidth(80)
        engine.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        for key in core.VOICE_ENGINES:
            engine.addItem(engine_label(key), key)
        idx = engine.findData(cfg.get("engine", "voicevox"))
        engine.setCurrentIndex(max(0, idx))
        controls["engine"] = engine
        grid.addWidget(QLabel(tr("音声エンジン")), 0, 0)
        grid.addWidget(engine, 0, 1, 1, 3)

        speaker = QComboBox()
        speaker.setEditable(True)
        speaker.setMinimumWidth(60)
        speaker.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        speaker.addItem(str(cfg.get("speaker_id", 3)), cfg.get("speaker_id", 3))
        controls["speaker"] = speaker
        fetch = QPushButton(tr("一覧取得"))
        controls["fetch_speakers"] = fetch
        speaker_row = QHBoxLayout()
        speaker_row.addWidget(QLabel(tr("話者")))
        speaker_row.addWidget(speaker, 1)
        speaker_row.addWidget(fetch)
        speaker_host = QWidget(); speaker_host.setLayout(speaker_row)
        controls["speaker_row"] = speaker_host
        grid.addWidget(speaker_host, 1, 0, 1, 4)

        web_voice = QLineEdit(cfg.get("web_voice", ""))
        web_voice.setPlaceholderText(tr("ブラウザ標準の音声名（空欄で自動）"))
        controls["web_voice"] = web_voice
        web_row = QHBoxLayout()
        web_row.addWidget(QLabel(tr("ブラウザ標準の声")))
        web_row.addWidget(web_voice, 1)
        web_host = QWidget(); web_host.setLayout(web_row)
        controls["web_row"] = web_host
        grid.addWidget(web_host, 2, 0, 1, 4)

        openai_fields = {}
        openai_host = QWidget()
        openai_layout = QVBoxLayout(openai_host)
        openai_layout.setContentsMargins(0, 0, 0, 0)
        for pair in [[("openai_base_url", tr("ベースURL"), False),
                      ("openai_api_key", tr("APIキー"), True)],
                     [("openai_model", tr("モデル"), False),
                      ("openai_voice", tr("声"), False)]]:
            pair_row = QHBoxLayout()
            for key, label, password in pair:
                edit = QLineEdit(cfg.get(key, ""))
                if password:
                    edit.setEchoMode(QLineEdit.Password)
                openai_fields[key] = edit
                controls[key] = edit
                pair_row.addWidget(QLabel(tr(label)))
                pair_row.addWidget(edit, 1)
            openai_layout.addLayout(pair_row)
        controls["openai_row"] = openai_host
        grid.addWidget(openai_host, 3, 0, 1, 4)

        numbers = {}
        numbers_row = QHBoxLayout()
        for col, (key, label, minimum, maximum, step, value) in enumerate([
                ("speed", tr("速さ"), 0.5, 2.0, 0.05, cfg.get("speed", 1.0)),
                ("volume", tr("音量"), 0.0, 2.0, 0.05, cfg.get("volume", 1.0)),
                ("pause", tr("文の間（秒）"), 0.0, 0.5, 0.05,
                 cfg.get("pause", 0.1))]):
            spin = QDoubleSpinBox()
            spin.setFixedWidth(92)
            spin.setRange(minimum, maximum)
            spin.setSingleStep(step)
            spin.setDecimals(2)
            spin.setValue(value)
            numbers[key] = spin
            controls[key] = spin
            numbers_row.addWidget(QLabel(tr(label)))
            numbers_row.addWidget(spin, 1)
        grid.addLayout(numbers_row, 4, 0, 1, 4)

        auto = QCheckBox(tr("自動"))
        auto.setChecked(cfg.get("auto_read", False))
        controls["auto_read"] = auto
        controls["status"] = self.voice_status
        check = QPushButton(tr("接続"))
        launch = QPushButton(tr("起動"))
        controls["check"] = check
        controls["launch"] = launch
        test = QPushButton(tr("テスト"))
        controls["test"] = test
        action_row = QHBoxLayout()
        action_row.addWidget(auto)
        action_row.addWidget(check, 1)
        action_row.addWidget(launch, 1)
        action_row.addWidget(test, 1)
        grid.addLayout(action_row, 5, 0, 1, 4)

        self.voice_controls[side] = controls
        engine.currentIndexChanged.connect(
            lambda _=False, s=side: self._voice_side_changed(s))
        fetch.clicked.connect(lambda _=False, s=side: self._fetch_speakers(s))
        check.clicked.connect(lambda _=False, s=side: self._check_voice_side(s))
        launch.clicked.connect(lambda _=False, s=side: self._launch_voice_side(s))
        test.clicked.connect(lambda _=False, s=side: self._test_voice_side(s))
        self._voice_side_changed(side)
        return group

    def _voice_side_cfg(self, side):
        c = self.voice_controls[side]
        speaker_text = c["speaker"].currentText().strip()
        speaker_id = c["speaker"].currentData()
        if speaker_id is None:
            digits = "".join(ch for ch in speaker_text if ch.isdigit())
            speaker_id = int(digits) if digits else 3
        return {
            "engine": c["engine"].currentData(),
            "speaker_id": int(speaker_id),
            "web_voice": c["web_voice"].text().strip(),
            "openai_base_url": c["openai_base_url"].text().strip(),
            "openai_api_key": c["openai_api_key"].text().strip(),
            "openai_model": c["openai_model"].text().strip(),
            "openai_voice": c["openai_voice"].text().strip(),
            "speed": c["speed"].value(),
            "volume": c["volume"].value(),
            "pause": c["pause"].value(),
            "auto_read": c["auto_read"].isChecked(),
        }

    def _voice_side_changed(self, side):
        c = self.voice_controls[side]
        engine = c["engine"].currentData()
        local = engine in ("voicevox", "aivisspeech", "coeiroink")
        c["speaker"].setEnabled(local)
        c["fetch_speakers"].setEnabled(local)
        if "speaker_row" in c:
            c["speaker_row"].setVisible(local)
        if "web_row" in c:
            c["web_row"].setVisible(engine == "webspeech")
        if "openai_row" in c:
            c["openai_row"].setVisible(engine == "openai")
        c["web_voice"].setEnabled(engine == "webspeech")
        for key in ("openai_base_url", "openai_api_key", "openai_model",
                    "openai_voice"):
            c[key].setEnabled(engine == "openai")
        c["launch"].setEnabled(local)
        c["auto_read"].setEnabled(engine != "none")

    def _set_voice_status(self, side, text):
        title = tr("Muse側") if side == "agent" else tr("自分側")
        self.voice_status.setText(f"{title}: {text}")

    def _check_voice_side(self, side):
        cfg = self._voice_side_cfg(side)
        ok, message, params = core.check_voice_engine(cfg["engine"], cfg)
        self._set_voice_status(
            side, ("✓ " if ok else "✗ ") + tr(message, **params))
        return ok

    def _launch_voice_side(self, side):
        engine = self.voice_controls[side]["engine"].currentData()
        exe = self.engine_registry.get(engine, {}).get(
            "path", QLineEdit()).text().strip()
        if not exe or not Path(exe).exists():
            exe = core.find_engine_executable(engine)
        if not exe:
            info = core.VOICE_ENGINES.get(engine, {})
            self._set_voice_status(side, tr(
                "{engine} が見つかりません。入手先: {url}",
                engine=engine_label(engine), url=info.get("url", "")))
            return
        try:
            subprocess.Popen([exe], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            self._set_voice_status(side, tr("起動しました。少し待って接続確認してください"))
        except Exception as e:
            self._set_voice_status(side, tr("起動失敗: {error}", error=e))

    def _test_voice_side(self, side):
        play_test_voice(
            self, self._voice_side_cfg(side),
            self.cfg.get("avatar_name", ""),
            lambda text, s=side: self._set_voice_status(s, text),
            side=side)

    def _fetch_speakers(self, side):
        engine = self.voice_controls[side]["engine"].currentData()
        self._set_voice_status(side, tr("話者一覧を取得中…"))
        result = {}

        def work():
            result["speakers"] = core.fetch_speakers(engine)

        threading.Thread(target=work, daemon=True).start()
        timer = QTimer(self)

        def check():
            if "speakers" not in result:
                return
            timer.stop()
            speakers = result["speakers"]
            if not speakers:
                self._set_voice_status(side, tr(
                    "話者一覧を取得できませんでした。エンジンは起動していますか？"))
                return
            combo = self.voice_controls[side]["speaker"]
            current = self._voice_side_cfg(side)["speaker_id"]
            combo.clear()
            for speaker in speakers:
                combo.addItem(speaker["label"], speaker["id"])
            idx = combo.findData(current)
            combo.setCurrentIndex(max(0, idx))
            self._set_voice_status(side, tr(
                "話者を{count}件取得しました", count=len(speakers)))

        timer.timeout.connect(check)
        timer.start(200)

    # -- simultaneous apps
    def _apps_tab(self):
        w = QWidget(); layout = QVBoxLayout(w)
        layout.addWidget(QLabel(
            tr("起動時に一緒に開くアプリ（音声エンジン等）。"
            "終了時に閉じるのは、このアプリが起動したものだけです。")))
        self.apps_list = QListWidget()
        layout.addWidget(self.apps_list)
        self._refresh_apps()
        row = QHBoxLayout()
        for label, fn in [(tr("＋ 追加"), self._add_app), (tr("編集"), self._edit_app),
                          (tr("削除"), self._delete_app)]:
            btn = QPushButton(label); btn.clicked.connect(fn); row.addWidget(btn)
        layout.addLayout(row)
        return w

    def _refresh_apps(self):
        self.apps_list.clear()
        for app in self.cfg.get("apps", []):
            mark = tr("終了時クローズ") if app.get("close_on_exit") else tr("開いたまま")
            item = QListWidgetItem(f"{app.get('name','')} — {app.get('path','')}（{mark}）")
            self.apps_list.addItem(item)

    def _app_dialog(self, initial=None):
        dlg = QDialog(self); dlg.setWindowTitle(tr("同時起動アプリ"))
        form = QFormLayout(dlg)
        name = QLineEdit(initial.get("name", "") if initial else "")
        path = QLineEdit(initial.get("path", "") if initial else "")
        browse = QPushButton(tr("参照…"))
        browse.clicked.connect(lambda: self._browse_into(path))
        path_row = QHBoxLayout(); path_row.addWidget(path); path_row.addWidget(browse)
        args = QLineEdit(initial.get("args", "") if initial else "")
        delay = QSpinBox(); delay.setRange(0, 120)
        delay.setValue(initial.get("delay", 0) if initial else 0)
        minimized = QCheckBox(tr("最小化・背面で起動"))
        minimized.setChecked(initial.get("minimized", True) if initial else True)
        close_exit = QCheckBox(tr("アプリ終了時に一緒に閉じる"))
        close_exit.setChecked(initial.get("close_on_exit", False) if initial else False)
        enabled = QCheckBox(tr("有効"))
        enabled.setChecked(initial.get("enabled", True) if initial else True)
        health = QSpinBox(); health.setRange(0, 65535)
        health.setValue(initial.get("health_port", 0) if initial else 0)
        form.addRow(tr("名前"), name)
        form.addRow(tr("パス"), path_row)
        form.addRow(tr("引数"), args)
        form.addRow(tr("起動遅延(秒)"), delay)
        form.addRow(tr("ヘルスチェック用ポート(0=なし)"), health)
        form.addRow("", minimized); form.addRow("", close_exit); form.addRow("", enabled)
        row = QHBoxLayout()
        ok = QPushButton(tr("保存")); cancel = QPushButton(tr("取消"))
        ok.clicked.connect(dlg.accept); cancel.clicked.connect(dlg.reject)
        row.addWidget(ok); row.addWidget(cancel)
        form.addRow(row)
        if dlg.exec() != QDialog.Accepted or not path.text().strip():
            return None
        return {"name": name.text().strip() or Path(path.text()).stem,
                "path": path.text().strip(), "args": args.text().strip(),
                "delay": delay.value(), "minimized": minimized.isChecked(),
                "close_on_exit": close_exit.isChecked(),
                "enabled": enabled.isChecked(), "health_port": health.value()}

    def _add_app(self):
        data = self._app_dialog()
        if data:
            self.cfg.setdefault("apps", []).append(data)
            self._refresh_apps()

    def _edit_app(self):
        row = self.apps_list.currentRow()
        if 0 <= row < len(self.cfg.get("apps", [])):
            old = self.cfg["apps"][row]
            data = self._app_dialog(old)
            if data:
                self.cfg["apps"][row] = data
                if core.engine_for_health_port(old.get("health_port")) != \
                        core.engine_for_health_port(data.get("health_port")):
                    self._sync_engine_registry_from_app(old, deleted=True)
                self._sync_engine_registry_from_app(data)
                self._refresh_apps()

    def _delete_app(self):
        row = self.apps_list.currentRow()
        if 0 <= row < len(self.cfg.get("apps", [])):
            old = self.cfg["apps"][row]
            del self.cfg["apps"][row]
            self._sync_engine_registry_from_app(old, deleted=True)
            self._refresh_apps()

    # -- emotions / images / per-chat base
    def _images_tab(self):
        w = QWidget(); layout = QVBoxLayout(w)
        self.detection = QCheckBox(tr("チャット感情検出（YoMuse拡張内で解析・既定ON）"))
        self.detection.setChecked(self.cfg.get("emotion_detection", True))
        layout.addWidget(self.detection)
        self.extra = QCheckBox(tr("Extra感情を有効化（照れ・好意・安心など22種）"))
        self.extra.setChecked(self.cfg.get("extra_enabled", False))
        self.extra.toggled.connect(self._toggle_extra)
        layout.addWidget(self.extra)
        help_label = QLabel(
            tr("感情ごとの画像。チップを選ぶと、下でその画像を編集できます。"
               "image\\感情名\\ フォルダに置くか、「編集」から追加できます"
               "（未登録なら通常で代用）。感情ごとに会話用も登録でき、"
               "読み上げ中はその感情の会話用が優先されます。"))
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        # Slot chips: every slot (standard face, state slots, then
        # emotions incl. Extra when enabled), several per row.
        self._image_slot = "neutral"
        self.image_chips = {}
        self.chips_host = QWidget()
        self.chips_grid = QGridLayout(self.chips_host)
        self.chips_grid.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.chips_host)
        # Editor for the selected slot.
        editor = make_group(tr("選択中の画像"))
        editor_layout = QVBoxLayout(editor)
        head = QHBoxLayout()
        self.img_enable = QCheckBox(tr("有効"))
        self.img_enable.setToolTip(tr("この感情を有効にする"))
        self.img_enable.toggled.connect(
            lambda checked: self._toggle_emotion_enabled(
                self._image_slot, checked)
            if self._image_slot not in core.STATE_IMAGE_STATES
            and self._image_slot != "neutral" else None)
        head.addWidget(self.img_enable)
        self.img_title = QLabel("")
        head.addWidget(self.img_title)
        self.img_count = QLabel("")
        head.addWidget(self.img_count)
        head.addStretch(1)
        # Shown positively ("display the button") at the right
        # end; the stored form stays the hidden list, so the
        # checkbox state is its inverse.
        self.img_hide_gadget = QCheckBox(tr("ガジェットボタン表示"))
        self.img_hide_gadget.setToolTip(tr(
            "ガジェット下部の感情ボタン一覧にこの感情を表示します"
            "（拡張感情のみ）。検出や顔の表示には影響しません"))
        self.img_hide_gadget.toggled.connect(
            lambda checked: self._toggle_gadget_hidden(
                self._image_slot, not checked)
            if self._image_slot in core.EXTRA_EMOTIONS else None)
        head.addWidget(self.img_hide_gadget)
        editor_layout.addLayout(head)
        # Two columns (report #21): the controls on the left,
        # thumbnails and trigger words on the right, so the
        # group is not a tall left-aligned stack with its
        # right half empty.
        cols = QHBoxLayout()
        cols.setSpacing(16)
        left_col = QVBoxLayout()
        right_col = QVBoxLayout()
        cols.addLayout(left_col)
        col_sep = QFrame()
        col_sep.setFrameShape(QFrame.VLine)
        col_sep.setFrameShadow(QFrame.Sunken)
        cols.addWidget(col_sep)
        cols.addLayout(right_col, 1)
        editor_layout.addLayout(cols)
        self.img_form_row = QWidget()
        form_row = QHBoxLayout(self.img_form_row)
        form_row.setContentsMargins(0, 0, 0, 0)
        form_row.addWidget(QLabel(tr("表示方法")))
        self.img_form = QComboBox()
        self.img_form.addItem(tr("自動"), "auto")
        self.img_form.addItem(tr("静止画用効果"), "still")
        self.img_form.addItem(tr("アニメーション用効果"), "animation")
        self.img_form.setToolTip(tr(
            "自動: 画像ごとに判定します（静止画にはエフェクト、"
            "アニメーションはそのまま再生）。"))
        self.img_form.currentIndexChanged.connect(
            lambda _idx=0: self._set_state_image_form(
                self._image_slot, self.img_form.currentData()))
        form_row.addWidget(self.img_form)
        form_row.addStretch(1)
        left_col.addWidget(self.img_form_row)
        # Normal / speaking variant toggle (1.12): emotion slots
        # carry two image sets; the speaking set is what read-aloud
        # shows for that emotion.  State slots have a single set.
        self._image_variant = "normal"
        self.img_variant_row = QWidget()
        variant_row = QHBoxLayout(self.img_variant_row)
        variant_row.setContentsMargins(0, 0, 0, 0)
        variant_row.addWidget(QLabel(tr("用途")))
        self.img_variant_normal = QPushButton(tr("通常用"))
        self.img_variant_speaking = QPushButton(tr("会話用"))
        for btn, variant in ((self.img_variant_normal, "normal"),
                             (self.img_variant_speaking, "speaking")):
            btn.setCheckable(True)
            btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            btn.clicked.connect(
                lambda _=False, v=variant: self._select_image_variant(v))
            variant_row.addWidget(btn)
        variant_row.addStretch(1)
        left_col.addWidget(self.img_variant_row)
        self.img_thumbs = QHBoxLayout()
        right_col.addLayout(self.img_thumbs)
        btn_row = QHBoxLayout()
        self.img_edit_btn = QPushButton(tr("編集"))
        self.img_edit_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.img_edit_btn.clicked.connect(
            lambda: self._edit_images(self._effective_image_slot()))
        btn_row.addWidget(self.img_edit_btn)
        self.img_gen_image_btn = QPushButton()
        self.img_gen_image_btn.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.img_gen_image_btn.setToolTip(tr(
            "この表情・状態の画像をMuseに作ってもらうための"
            "依頼文を表示します"))
        self.img_gen_image_btn.clicked.connect(
            lambda: self._generation_request("image"))
        btn_row.addWidget(self.img_gen_image_btn)
        self.img_gen_video_btn = QPushButton()
        self.img_gen_video_btn.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.img_gen_video_btn.setToolTip(tr(
            "この表情・状態の動画をMuseに作ってもらうための"
            "依頼文を表示します（ループするアニメーションWebP用）"))
        self.img_gen_video_btn.clicked.connect(
            lambda: self._generation_request("video"))
        btn_row.addWidget(self.img_gen_video_btn)
        self._refresh_gen_buttons()
        btn_row.addStretch(1)
        left_col.addStretch(1)
        # The button row is a full-width bottom row (report
        # #23): the trigger-words list button joins its right
        # end below, so the words row keeps its full width.
        row_sep = QFrame()
        row_sep.setFrameShape(QFrame.HLine)
        row_sep.setFrameShadow(QFrame.Sunken)
        editor_layout.addWidget(row_sep)
        editor_layout.addLayout(btn_row)
        # Trigger words for the selected emotion (1.12): shown
        # where the emotion's images are edited; the full table
        # (every emotion, change / delete / register) opens in the
        # shared dialog, filtered to this emotion.
        dict_row = QHBoxLayout()
        self.dict_caption_label = QLabel(tr("トリガー単語"))
        dict_row.addWidget(self.dict_caption_label)
        self.dict_words_label = QLabel()
        self.dict_words_label.setWordWrap(True)
        self.dict_words_label.setMinimumWidth(160)
        dict_row.addWidget(self.dict_words_label, 1)
        self.dict_open_btn = QPushButton(tr("トリガー単語一覧…"))
        self.dict_open_btn.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.dict_open_btn.clicked.connect(self._open_trigger_words)
        btn_row.addWidget(self.dict_open_btn)
        right_col.addLayout(dict_row)
        right_col.addStretch(1)
        layout.addWidget(editor)
        self._refresh_images()
        pack_row = QHBoxLayout()
        pack = QPushButton(tr("アバターパックをまとめて取り込む"))
        pack.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        pack.clicked.connect(self._import_pack)
        pack_row.addWidget(pack)
        pack_row.addStretch(1)
        layout.addLayout(pack_row)
        layout.addWidget(QLabel(
            tr("チャット別ベース感情: 感情ボタンの右クリックからも登録できます。")))
        self.chat_table = QTableWidget(0, 3)
        self.chat_table.setHorizontalHeaderLabels([tr("チャット"), tr("ラベル"), tr("ベース感情")])
        chat_header = self.chat_table.horizontalHeader()
        chat_header.setSectionResizeMode(0, QHeaderView.Stretch)
        chat_header.setSectionResizeMode(1, QHeaderView.Stretch)
        chat_header.setSectionResizeMode(2, QHeaderView.Fixed)
        self.chat_table.setColumnWidth(2, 150)
        layout.addWidget(self.chat_table)
        self._refresh_chats()
        row2 = QHBoxLayout()
        reg = QPushButton(tr("現在のチャットを登録"))
        reg.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        reg.clicked.connect(self._register_chat)
        delbtn = QPushButton(tr("選択を削除"))
        delbtn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        delbtn.clicked.connect(self._delete_chat)
        row2.addWidget(reg); row2.addWidget(delbtn)
        row2.addStretch(1)
        layout.addLayout(row2)
        return scroll_wrap(w)

    def _toggle_extra(self, checked):
        self.cfg["extra_enabled"] = checked
        if checked:
            core.ensure_image_folders(extra_enabled=True)
        self._refresh_images()
        self._refresh_chats()
        if hasattr(self, "emotion_state_label"):
            self._update_mismatch()

    def _emotions(self):
        return core.EMOTIONS + (core.EXTRA_EMOTIONS
                                if self.cfg.get("extra_enabled") else [])

    def _refresh_images(self):
        """Rebuild the slot chips and the selected slot's editor."""
        slots = core.image_slot_list(self.cfg)
        if self._image_slot not in slots:
            self._image_slot = "neutral"
        while self.chips_grid.count():
            item = self.chips_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.image_chips = {}
        per_row = 8
        for i, slot in enumerate(slots):
            chip = QPushButton(image_slot_label(slot))
            chip.setCheckable(True)
            chip.setChecked(slot == self._image_slot)
            chip.clicked.connect(
                lambda _=False, s=slot: self._select_image_slot(s))
            self.image_chips[slot] = chip
            self.chips_grid.addWidget(chip, i // per_row, i % per_row)
        self._refresh_image_editor()

    def _select_image_slot(self, slot):
        self._image_slot = slot
        self._image_variant = "normal"
        for name, chip in self.image_chips.items():
            chip.setChecked(name == slot)
        self._refresh_image_editor()

    def _select_image_variant(self, variant):
        self._image_variant = variant
        self._refresh_image_editor()

    def _effective_image_slot(self):
        """The storage key the editor acts on: an emotion's
        speaking variant while the 会話用 toggle is on; the slot
        itself otherwise (state slots have no variants)."""
        slot = self._image_slot
        if slot in core.STATE_IMAGE_STATES or \
                getattr(self, "_image_variant", "normal") != "speaking":
            return slot
        return core.speaking_variant_key(slot)

    def _refresh_image_editor(self):
        self._refresh_gen_buttons()
        slot = self._image_slot
        eff = self._effective_image_slot()
        paths = core.emotion_image_paths(self.cfg, eff)
        self.img_title.setText(
            f"{image_slot_label(eff)} ({eff})")
        is_state = slot in core.STATE_IMAGE_STATES
        # Variant toggle: emotion slots only (incl. the standard
        # face); state slots keep their single set.
        self.img_variant_row.setVisible(not is_state)
        self.img_variant_normal.setChecked(
            getattr(self, "_image_variant", "normal") == "normal")
        self.img_variant_speaking.setChecked(
            getattr(self, "_image_variant", "normal") == "speaking")
        # Enable checkbox: emotions only (not the standard face,
        # not the state slots) — same semantics as the old rows.
        self.img_enable.setVisible(not is_state and slot != "neutral")
        self.img_enable.blockSignals(True)
        self.img_enable.setChecked(
            self.cfg.get("emotion_enabled", {}).get(
                slot, slot in core.EMOTIONS))
        self.img_enable.blockSignals(False)
        # Gadget-button hiding: Extra emotions only — the standard
        # five always show, so the checkbox itself is not offered.
        self.img_hide_gadget.setVisible(slot in core.EXTRA_EMOTIONS)
        self.img_hide_gadget.blockSignals(True)
        self.img_hide_gadget.setChecked(
            slot not in core.gadget_hidden_emotions(self.cfg))
        self.img_hide_gadget.blockSignals(False)
        # Display-form combo: every slot.  For an emotion the
        # form is per emotion, shared by its normal and
        # speaking variants (core.state_image_form resolves a
        # variant to the base emotion); state slots keep their
        # own.  Until 1.12 the row was state-slots-only, which
        # left emotions fixed at 自動 with no way to change it.
        self.img_form_row.setVisible(True)
        self.img_form.blockSignals(True)
        self.img_form.setCurrentIndex(max(0, self.img_form.findData(
            core.state_image_form(self.cfg, slot))))
        self.img_form.blockSignals(False)
        # Trigger words belong to the emotion itself, not to the
        # normal/speaking variant; state slots have none, and
        # neither does neutral — it is the no-hit default, not
        # a dictionary target (report #24).
        is_state_slot = slot in core.STATE_IMAGE_STATES
        has_dict = not is_state_slot and slot != "neutral"
        self.dict_caption_label.setVisible(has_dict)
        self.dict_words_label.setVisible(has_dict)
        self.dict_open_btn.setVisible(has_dict)
        if has_dict:
            words = (core.effective_dictionary()["emotions"]
                     .get(slot) or {})
            self.dict_words_label.setText(
                "、".join(core.format_trigger_display(
                    w, tr("and"), tr("or"))
                    for w in sorted(words)) if words else tr("（未登録）"))
        if paths:
            self.img_count.setText(tr("{count}枚", count=len(paths)))
        elif eff != slot:
            self.img_count.setText(tr("未登録（共通の会話中か通常で代用）"))
        elif is_state:
            self.img_count.setText(tr("未登録（現在の顔で代用）"))
        else:
            self.img_count.setText(tr("未登録（通常で代用）"))
        while self.img_thumbs.count():
            item = self.img_thumbs.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for path in paths[:4]:
            thumb = QLabel()
            pix = QPixmap(path)
            if not pix.isNull():
                thumb.setPixmap(pix.scaled(40, 40, Qt.KeepAspectRatio,
                                           Qt.SmoothTransformation))
            self.img_thumbs.addWidget(thumb)
        self.img_thumbs.addStretch(1)

    def _refresh_gen_buttons(self):
        """The generation-request buttons carry the avatar's name
        (「{name}に生成依頼」), refreshed from the name field so a
        rename shows immediately."""
        name = self.cfg.get("avatar_name") or "YoMuse"
        field = getattr(self, "avatar_name", None)
        if field is not None and field.text().strip():
            name = field.text().strip()
        self.img_gen_image_btn.setText(
            tr("{name}に生成依頼（画像）", name=name))
        self.img_gen_video_btn.setText(
            tr("{name}に生成依頼（動画）", name=name))

    def _open_trigger_words(self):
        slot = self._image_slot
        emotion = slot if slot in core.DICTIONARY_EMOTIONS else None
        TriggerWordsDialog(
            self, emotion_filter=emotion,
            match_settings=self.cfg.setdefault(
                "dictionary_match", {}),
            file_dir_state=self.cfg,
            avatar_name=self.cfg.get("avatar_name", "")).exec()
        self._refresh_image_editor()

    def _generation_request(self, media="image"):
        """Ready-to-paste prompt asking the user's Muse to
        generate an image — or a short video — for the selected
        slot."""
        slot = self._effective_image_slot()
        variant = core.is_speaking_variant_key(slot)
        name = self.cfg.get("avatar_name") or "YoMuse"
        label = image_slot_label(slot)
        if slot in core.STATE_IMAGE_STATES:
            kind = tr("状態画像")
        else:
            kind = tr("表情画像")
        if media == "video":
            lines = [
                tr("YoMuse Homeのアバター「{name}」の{kind}用の"
                   "短い動画を生成し、ループ再生するアニメーション"
                   "WebPに変換してください。",
                   name=name, kind=kind),
                tr("対象: {label}（{slot}）", label=label, slot=slot),
                tr("・正方形（1:1）の短い動画にしてください"),
                tr("・今のアバターと同じキャラクター・画風で、"
                   "この表情・状態に合った動きにしてください"),
            ]
            if variant:
                lines.append(tr(
                    "・会話中（読み上げ中）に、その感情のまま表示する"
                    "動画です。その感情を保ったまま喋っている動きに"
                    "してください（口元の動きを中心に）"))
            lines += [
                tr("・アニメーションWebPはループ再生で使うので、"
                   "最初と最後が自然につながる動きにしてください"),
                tr("・変換したアニメーションWebPをファイルに保存し、"
                   "保存先のパスを教えてください（YoMuse Homeの"
                   "設定「感情と画像」からそのまま登録します）"),
            ]
            title = tr("生成依頼（動画）")
        else:
            lines = [
                tr("YoMuse Homeのアバター「{name}」の{kind}を生成してください。",
                   name=name, kind=kind),
                tr("対象: {label}（{slot}）", label=label, slot=slot),
                tr("・正方形（1:1）の画像にしてください"),
                tr("・今のアバターと同じキャラクター・画風で、"
                   "顔がよく分かる構図にしてください"),
            ]
            if variant:
                lines.append(tr(
                    "・会話中（読み上げ中）に、その感情のまま表示する"
                    "画像です。喋っている途中の表情（口が少し開いた"
                    "瞬間など）にしてください"))
            elif slot == "speaking":
                lines.append(tr(
                    "・会話中（読み上げ中）に表示する画像です。可能なら、"
                    "口元が動くアニメーションWebP（ループ）にしてください"))
            elif slot == "thinking":
                lines.append(tr("・考え中（推論中）に表示する画像です"))
            lines.append(tr(
                "・生成した画像はファイルに保存し、保存先のパスを教えてください"
                "（YoMuse Homeの設定「感情と画像」から登録します）"))
            title = tr("生成依頼（画像）")
        dlg = PromptDialog(
            title,
            tr("コピーして、Museのチャットに貼り付けてください。"),
            "\n".join(lines), self)
        dlg.exec()

    def _toggle_emotion_enabled(self, emotion, checked):
        self.cfg.setdefault("emotion_enabled", {})[emotion] = checked
        core.save_json(CONFIG_PATH, self.cfg)
        if getattr(self, "main", None) is not None and hasattr(self.main, "refresh_from_settings"):
            self.main.refresh_from_settings()

    def _toggle_gadget_hidden(self, emotion, hidden):
        """Hide/show one Extra emotion's pill button on the gadget
        (1.12).  Buttons only — detection and the face are
        unaffected.  Hiding also un-fixes the emotion: a fixed
        state with no button to release it would be a trap."""
        hidden_list = core.gadget_hidden_emotions(self.cfg)
        if hidden and emotion not in hidden_list:
            hidden_list.append(emotion)
        if not hidden and emotion in hidden_list:
            hidden_list.remove(emotion)
        self.cfg["gadget_hidden_emotions"] = hidden_list
        if hidden:
            fixed = list(self.cfg.get("fixed_emotions", []))
            if emotion in fixed:
                fixed.remove(emotion)
                self.cfg["fixed_emotions"] = fixed
        core.save_json(CONFIG_PATH, self.cfg)
        if getattr(self, "main", None) is not None and hasattr(self.main, "refresh_from_settings"):
            self.main.refresh_from_settings()

    def _set_state_image_form(self, state, mode):
        if mode not in core.STATE_IMAGE_FORMS:
            mode = "auto"
        self.cfg.setdefault("state_image_form", {})[state] = mode
        core.save_json(CONFIG_PATH, self.cfg)
        if getattr(self, "main", None) is not None and hasattr(self.main, "refresh_from_settings"):
            self.main.refresh_from_settings()

    def _edit_images(self, emotion):
        ImageEditDialog(self.cfg, emotion, self).exec()
        self._refresh_images()

    def _import_pack(self):
        path, _ = QFileDialog.getOpenFileName(
            self, tr("avatar-pack.json を選択"), "", "JSON (*.json)")
        if not path:
            return
        report = core.import_avatar_pack(self.cfg, path)
        self._refresh_images()
        total = sum(report.values())
        QMessageBox.information(
            self, tr("取り込み結果"),
            tr("{count}枚を取り込みました。", count=total) if total else
            tr("取り込める画像がありませんでした（既に登録済みか、ファイルが見つかりません）。"))

    def _refresh_chats(self):
        items = list(self.cfg.get("chat_base_emotions", {}).items())
        self.chat_table.setRowCount(len(items))
        for i, (cid, info) in enumerate(items):
            self.chat_table.setItem(i, 0, QTableWidgetItem(cid))
            self.chat_table.setItem(i, 1, QTableWidgetItem(info.get("label", "")))
            self.chat_table.setItem(
                i, 2, QTableWidgetItem(emotion_label(info.get("emotion"))))

    def _register_chat(self):
        cid = self.main.hub.chat_id
        if not cid:
            QMessageBox.information(
                self, tr("未検出"),
                tr("現在のチャットがまだ検出できていません。"
                "YoMuse連携が有効なタブを開いてから試してください。"))
            return
        label, ok = QInputDialog.getText(self, tr("ラベル"), tr("このチャットの呼び名:"))
        if not ok:
            return
        names = [f"{emotion_label(e)} ({e})" for e in self._emotions()]
        choice, ok = QInputDialog.getItem(self, tr("ベース感情"), tr("基本の顔:"),
                                          names, 0, False)
        if not ok:
            return
        emotion = self._emotions()[names.index(choice)]
        self.cfg.setdefault("chat_base_emotions", {})[cid] = {
            "label": label, "emotion": emotion}
        self._refresh_chats()

    def _delete_chat(self):
        row = self.chat_table.currentRow()
        keys = list(self.cfg.get("chat_base_emotions", {}).keys())
        if 0 <= row < len(keys):
            del self.cfg["chat_base_emotions"][keys[row]]
            self._refresh_chats()

    # -- lines linkage explanation
    def _lines_tab(self):
        w = QWidget(); layout = QVBoxLayout(w)
        layout.addWidget(QLabel(
            tr("トリガー自動連携を有効にするには、Museでサイドチャットを新規作成し、"
            "下の定義文を投稿してください。\n"
            "ただし自動連携は100%を保証しません（タブが開いていない等）。"
            "届かない時は、JSONダウンロード用プロンプトや直接編集がフォールバックになります。\n"
            "転送されるのはトリガー付きメッセージだけで、送信先はこのPC内のみです。")))
        schedule = core.lines_schedule(self.cfg)
        # Label+value pairs: small gap inside a pair, a larger gap
        # before the next pair (the dialog-wide pass normalizes layout
        # spacing to the small gap; addSpacing carries the larger one).
        post_group = make_group(tr("投稿設定"))
        post_layout = QVBoxLayout(post_group)
        post_row = QHBoxLayout()
        post_row.addWidget(QLabel(tr("間隔")))
        self.lines_interval_value = QSpinBox()
        self.lines_interval_value.setRange(1, 999)
        self.lines_interval_value.setValue(schedule["value"])
        post_row.addWidget(self.lines_interval_value)
        self.lines_interval_unit = QComboBox()
        self.lines_interval_unit.addItem(tr("時間"), "hours")
        self.lines_interval_unit.addItem(tr("日"), "days")
        self.lines_interval_unit.setCurrentIndex(
            max(0, self.lines_interval_unit.findData(schedule["unit"])))
        post_row.addWidget(self.lines_interval_unit)
        post_row.addWidget(QLabel(tr("ごとに")))
        post_row.addSpacing(18)
        post_row.addWidget(QLabel(tr("1回の件数")))
        self.lines_count = QSpinBox()
        self.lines_count.setRange(3, 10)
        self.lines_count.setValue(schedule["count"])
        post_row.addWidget(self.lines_count)
        post_row.addSpacing(18)
        # Fixed posting time (1.11): when checked, the prompts ask
        # for a daily post at this time instead of the interval.
        # The time field is editable only while checked.
        self.lines_time_enabled = QCheckBox(tr("時刻指定"))
        self.lines_time_enabled.setChecked(
            bool(self.cfg.get("lines_post_time_enabled", False)))
        post_row.addWidget(self.lines_time_enabled)
        self.lines_time_edit = QTimeEdit()
        self.lines_time_edit.setDisplayFormat("HH:mm")
        stored_time = QTime.fromString(
            str(self.cfg.get("lines_post_time", "09:00")), "HH:mm")
        self.lines_time_edit.setTime(
            stored_time if stored_time.isValid() else QTime(9, 0))
        self.lines_time_edit.setEnabled(
            self.lines_time_enabled.isChecked())
        self.lines_time_enabled.toggled.connect(
            self.lines_time_edit.setEnabled)
        post_row.addWidget(self.lines_time_edit)
        post_row.addStretch(1)
        post_layout.addLayout(post_row)
        layout.addWidget(post_group)
        lines_group = make_group(tr("ひとこと設定"))
        lines_layout = QVBoxLayout(lines_group)
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel(tr("モード")))
        self.lines_mode = QComboBox()
        self.lines_mode.addItem(tr("プライベート"), "private")
        self.lines_mode.addItem(tr("パブリック"), "public")
        self.lines_mode.addItem(tr("ミックス"), "mix")
        self.lines_mode.setCurrentIndex(
            max(0, self.lines_mode.findData(core.lines_mode(self.cfg))))
        mode_row.addWidget(self.lines_mode)
        mode_row.addSpacing(18)
        mode_row.addWidget(QLabel(tr("ひとこと上限（ロック除く）")))
        self.lines_max = QSpinBox()
        self.lines_max.setRange(1, 100000)
        self.lines_max.setValue(core.lines_cap(self.cfg))
        mode_row.addWidget(self.lines_max)
        mode_row.addSpacing(18)
        mode_row.addWidget(QLabel(tr("つぶやき間隔")))
        self.line_interval = QSpinBox()
        self.line_interval.setRange(15, 300)
        try:
            interval_sec = int(self.cfg.get("line_interval_sec", 30))
        except (TypeError, ValueError):
            interval_sec = 30
        self.line_interval.setValue(max(15, min(300, interval_sec)))
        mode_row.addWidget(self.line_interval)
        mode_row.addWidget(QLabel(tr("秒")))
        mode_row.addSpacing(18)
        edit_btn = QPushButton(tr("ひとこと編集"))
        edit_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        edit_btn.clicked.connect(self._open_lines_editor)
        mode_row.addWidget(edit_btn)
        mode_row.addStretch(1)
        lines_layout.addLayout(mode_row)
        layout.addWidget(lines_group)
        link_group = make_group(tr("Muse連携"))
        link_layout = QVBoxLayout(link_group)
        first_label = QLabel(tr("初回・新規サブチャット"))
        active_label = QLabel(tr("動作中サブチャット"))
        # Align both rows' buttons: give the two row labels one width.
        label_width = max(first_label.sizeHint().width(),
                          active_label.sizeHint().width())
        first_label.setMinimumWidth(label_width)
        active_label.setMinimumWidth(label_width)
        first_row = QHBoxLayout()
        first_row.addWidget(first_label)
        definition_btn = QPushButton(tr("定義文を表示（コピーして投稿）"))
        definition_btn.setSizePolicy(
            QSizePolicy.Fixed, QSizePolicy.Fixed)
        definition_btn.clicked.connect(
            lambda _=False: self._show_prompt("definition"))
        first_row.addWidget(definition_btn)
        first_row.addStretch(1)
        link_layout.addLayout(first_row)
        prompt_row = QHBoxLayout()
        prompt_row.addWidget(active_label)
        for label, kind in [(tr("変更プロンプトを表示"), "change"),
                            (tr("停止プロンプトを表示"), "stop"),
                            (tr("JSONダウンロード用プロンプトを表示"), "download")]:
            btn = QPushButton(label)
            btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            btn.clicked.connect(lambda _=False, k=kind: self._show_prompt(k))
            prompt_row.addWidget(btn)
        prompt_row.addStretch(1)
        link_layout.addLayout(prompt_row)
        self.emotion_state_label = QLabel("")
        self.emotion_state_label.setWordWrap(True)
        link_layout.addWidget(self.emotion_state_label)
        self.mismatch_label = QLabel("")
        self.mismatch_label.setWordWrap(True)
        link_layout.addWidget(self.mismatch_label)
        self._update_mismatch()
        layout.addWidget(link_group)
        chat_group = make_group(tr("連携チャット"))
        chat_layout = QVBoxLayout(chat_group)
        reg_row = QHBoxLayout()
        self.lines_chat_label = QLabel("")
        reg_row.addWidget(self.lines_chat_label)
        reg_row.addSpacing(18)
        reg_btn = QPushButton(tr("現在のチャットを連携先に登録"))
        reg_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        reg_btn.clicked.connect(self._register_lines_chat)
        reg_row.addWidget(reg_btn)
        clear_btn = QPushButton(tr("解除"))
        clear_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        clear_btn.clicked.connect(self._clear_lines_chat)
        reg_row.addWidget(clear_btn)
        reg_row.addStretch(1)
        chat_layout.addLayout(reg_row)
        self.lines_monitor = QCheckBox(tr("ひとこと監視モニターを使う"))
        self.lines_monitor.setChecked(
            bool(self.cfg.get("lines_monitor_enabled", False)))
        self.lines_monitor.toggled.connect(self._toggle_lines_monitor)
        chat_layout.addWidget(self.lines_monitor)
        chat_layout.addWidget(QLabel(tr(
            "有効にすると、登録したチャットを小さな最小化ウィンドウで開いて、"
            "新しい投稿を自動で取り込みます（タブを開いておく必要がなくなります）。")))
        layout.addWidget(chat_group)
        self._refresh_lines_chat_label()
        layout.addStretch(1)
        last = self.main.hub.last_lines_at
        layout.addWidget(QLabel(tr(
            "最終受信: {time}",
            time=(time.strftime("%Y-%m-%d %H:%M", time.localtime(last))
                  if last else tr("まだありません")))))
        return w

    def _open_lines_editor(self):
        LinesEditor(self.main.store, self.cfg, self).exec()
        if hasattr(self.main, "next_line"):
            self.main.next_line()

    def _refresh_lines_chat_label(self):
        chat = self.cfg.get("lines_chat") or {}
        title = chat.get("title") or ""
        if title:
            self.lines_chat_label.setText(
                tr("登録済み: {title}", title=title))
        else:
            self.lines_chat_label.setText(tr("未登録"))

    def _register_lines_chat(self):
        cid = self.main.hub.chat_id
        if not cid:
            QMessageBox.information(
                self, tr("未検出"),
                tr("現在のチャットがまだ検出できていません。"
                "YoMuse連携が有効なタブを開いてから試してください。"))
            return
        self.cfg["lines_chat"] = {
            "chat_id": cid,
            "title": self.main.hub.chat_title or "",
            "url": self.main.hub.chat_url or ""}
        core.save_json(CONFIG_PATH, self.cfg)
        self._refresh_lines_chat_label()
        # With the monitor on, a (re-)registration launches the
        # newly registered chat's window right away.
        self.main.launch_lines_monitor()

    def _clear_lines_chat(self):
        self.cfg["lines_chat"] = None
        core.save_json(CONFIG_PATH, self.cfg)
        self._refresh_lines_chat_label()

    def _toggle_lines_monitor(self, checked):
        # The checkbox only records the setting (#30): the monitor
        # window launches when the dialog is committed (適用/保存,
        # see _save), not the moment the box is ticked. Turning it
        # off never closes a window already open.
        self.cfg["lines_monitor_enabled"] = bool(checked)
        core.save_json(CONFIG_PATH, self.cfg)

    def _update_mismatch(self):
        # The display follows the EFFECTIVE enabled set (standard
        # + the Extra emotions actually switched on), not the
        # fixed "22種" of the master toggle alone.
        enabled = core.enabled_emotions(self.cfg)
        extra_on = [e for e in enabled if e not in core.EMOTIONS]
        if extra_on:
            self.emotion_state_label.setText(tr(
                "現在の感情設定: 標準{std}種＋Extra感情{extra}種"
                "（合計{total}種）",
                std=len(core.EMOTIONS), extra=len(extra_on),
                total=len(enabled)))
        else:
            self.emotion_state_label.setText(
                tr("現在の感情設定: 標準{std}種",
                   std=len(core.EMOTIONS)))
        if core.prompt_mismatch(self.cfg):
            text = tr("⚠ 未反映の変更があります。変更プロンプトを投稿してください。")
            if core.prompt_emotion_mismatch(self.cfg):
                text += "\n" + tr(
                    "有効な感情の種類が登録時と異なります。"
                    "変更プロンプトで再登録してください。")
            self.mismatch_label.setText(text)
        else:
            self.mismatch_label.setText("")

    def _sync_lines_settings(self):
        self.cfg["lines_interval_value"] = self.lines_interval_value.value()
        self.cfg["lines_interval_unit"] = \
            self.lines_interval_unit.currentData()
        self.cfg["lines_count"] = self.lines_count.value()
        self.cfg["lines_post_time_enabled"] = \
            self.lines_time_enabled.isChecked()
        self.cfg["lines_post_time"] = \
            self.lines_time_edit.time().toString("HH:mm")
        self.cfg["lines_mode"] = self.lines_mode.currentData()
        self.cfg["lines_max"] = self.lines_max.value()

    def _show_prompt(self, kind):
        self._sync_lines_settings()
        prompt_cfg = dict(self.cfg)
        prompt_cfg["language"] = i18n.current_language()
        texts = {"definition": core.definition_prompt(prompt_cfg),
                 "change": core.change_prompt(prompt_cfg),
                 "stop": core.stop_prompt(prompt_cfg),
                 "download": core.download_prompt(prompt_cfg)}
        titles = {"definition": tr("定義文"), "change": tr("変更プロンプト"),
                  "stop": tr("停止プロンプト"), "download": tr("JSONダウンロード用")}
        dlg = PromptDialog(
            titles[kind],
            tr("コピーして、連携用サイドチャットに投稿してください。"),
            texts[kind], self)
        dlg.exec()
        if kind in ("definition", "change"):
            self.cfg["lines_prompt_generated_with"] = core.prompt_snapshot(self.cfg)
            self._update_mismatch()

    def _save(self, close=True):
        for engine, entry in self._engine_registry_cfg().items():
            if entry["register"]:
                exe = entry["path"] or core.find_engine_executable(engine)
                if not exe or not Path(exe).exists():
                    QMessageBox.warning(
                        self, tr("エンジン実行ファイル"),
                        tr("同時起動に登録する場合は、エンジン実行ファイルを"
                           "指定してください。"))
                    return
        motion = next((value for value, radio in self.motion_radios.items()
                       if radio.isChecked()), "breathing")
        patterns = [value for value, check in self.kb_pattern_checks.items()
                    if check.isChecked()]
        if motion == "ken_burns" and not patterns:
            QMessageBox.warning(
                self, tr("Ken Burnsパターン"),
                tr("Ken Burnsを使う場合は、パターンを1つ以上選んでください。"))
            return
        self.cfg["avatar_name"] = self.avatar_name.text().strip()
        self.cfg["window_title"] = self.window_title.text().strip()
        self.cfg["language"] = self.language_combo.currentData()
        self.cfg["layout_template"] = self.layout_combo.currentData()
        self.cfg["chat"]["auto_open"] = self.chat_auto.isChecked()
        self.cfg["chat"]["browser_path"] = self.browser_path.text().strip()
        self.cfg["chat"]["remember_geometry"] = self.chat_geo_use.isChecked()
        self.cfg["chat"]["geometry"] = (
            {"x": self.chat_geo_x.value(), "y": self.chat_geo_y.value(),
             "w": self.chat_geo_w.value(), "h": self.chat_geo_h.value()}
            if self.chat_geo_use.isChecked() else None)
        self.cfg["geometry"] = {"x": self.geo_x.value(), "y": self.geo_y.value(),
                                "w": self.geo_w.value(), "h": self.geo_h.value()}
        self.cfg["close_to_tray"] = self.close_tray.isChecked()
        self.cfg["chat"]["close_on_exit"] = self.chat_close_exit.isChecked()
        self.cfg["image_fit"] = self.fit_combo.currentData()
        self.cfg["avatar_motion"] = motion
        self.cfg["ken_burns"] = {"intensity": self.kb_intensity.value(),
                                 "patterns": patterns}
        self.cfg["transition"] = {
            "effects": [value for value, check
                        in self.tr_effect_checks.items() if check.isChecked()],
            "duration_ms": self.tr_duration.value()}
        theme = getattr(self, "_theme_selection", None) \
            or self.cfg.get("appearance", {}).get("theme", "system")
        if theme not in core.THEME_SELECTIONS:
            theme = "system"
        self.cfg["appearance"] = {
            "theme": theme,
            "show": {key: check.isChecked()
                     for key, check in self.appearance_show.items()},
            # The size scales stay stored as the fallback behind
            # any custom font; the selectors themselves are gone.
            "sizes": dict(self.cfg.get("appearance", {}).get("sizes", {})),
            "fonts": {key: dict(entry)
                      for key, entry in self.appearance_fonts.items()
                      if entry},
            "date_format": {
                "order": (self.date_order_combo.currentData()
                          if hasattr(self, "date_order_combo")
                          else core.date_format_setting(self.cfg)["order"]),
                "month": (self.date_month_combo.currentData()
                          if hasattr(self, "date_month_combo")
                          else core.date_format_setting(self.cfg)["month"]),
            },
        }
        self._apply_autostart_setting()

        def _coord(edit):
            try:
                return float(edit.text())
            except ValueError:
                return None
        self.cfg["weather"] = {
            "enabled": self.weather_enabled.isChecked(),
            "place_name": self.weather_place.text().strip(),
            "latitude": _coord(self.weather_lat),
            "longitude": _coord(self.weather_lon),
        }
        voice = {"sync": True, "updated_at": time.time(),
                 "stop_on_send": self.stop_on_send.isChecked(),
                 "engines": self._engine_registry_cfg()}
        for side in ("agent", "user"):
            voice[side] = self._voice_side_cfg(side)
        apps = self.cfg.setdefault("apps", [])
        for engine, entry in voice["engines"].items():
            info = core.VOICE_ENGINES[engine]
            exe = entry["path"] or core.find_engine_executable(engine)
            if entry["register"] and exe and Path(exe).exists():
                entry["path"] = exe
                existing = next((a for a in apps
                                 if a.get("path") == exe
                                 or a.get("health_port") == info["port"]),
                                None)
                if existing is None:
                    apps.append({
                        "name": info["label"], "path": exe, "args": "",
                        "delay": 0, "minimized": True,
                        "close_on_exit": entry["close_on_exit"],
                        "enabled": True, "health_port": info["port"]})
                else:
                    existing["path"] = exe
                    existing["close_on_exit"] = entry["close_on_exit"]
                    existing["health_port"] = info["port"]
            elif not entry["register"]:
                apps[:] = [a for a in apps
                           if a.get("health_port") != info["port"]]
        self.cfg["voice"] = voice
        self.cfg["emotion_detection"] = self.detection.isChecked()
        self.cfg["extra_enabled"] = self.extra.isChecked()
        self._sync_lines_settings()
        self.cfg["line_interval_sec"] = self.line_interval.value()
        core.save_json(CONFIG_PATH, self.cfg)
        self._refresh_profile_state()
        i18n.set_language(self.cfg.get("language", "system"),
                          QLocale.system().name())
        refresh_qt_translations()
        apply_app_theme(self.cfg)
        self._refresh_theme_state_label()
        # 適用 (Apply) keeps this dialog open, and the voice <->
        # companion-apps sync above has already run at cfg level:
        # reflect it in the still-open tabs, so the sync does not
        # look like it only happens on 保存 (Save) + reopen.
        self._refresh_apps()
        self._refresh_engine_registry_widgets()
        if getattr(self, "main", None) is not None and hasattr(self.main, "refresh_from_settings"):
            self.main.refresh_from_settings()
        # Committing the dialog is what launches the one-liner
        # monitor window (#30): the checkbox alone only records the
        # setting. launch_lines_monitor itself gates on the monitor
        # being enabled and the URL not yet launched this session.
        if getattr(self, "main", None) is not None \
                and hasattr(self.main, "launch_lines_monitor"):
            self.main.launch_lines_monitor()
        if close:
            self.accept()

    def _refresh_engine_registry_widgets(self):
        """Push cfg's engine registry back into the voice-tab
        widgets — the counterpart of _engine_registry_cfg, used
        after a save so auto-detected paths and register flags the
        sync resolved are visible without reopening the dialog."""
        registry = self.cfg.get("voice", {}).get("engines", {})
        for engine, controls in getattr(self, "engine_registry",
                                        {}).items():
            entry = registry.get(engine, {})
            if entry.get("path"):
                controls["path"].setText(entry["path"])
            controls["register"].setChecked(
                bool(entry.get("register")))
            controls["close_on_exit"].setChecked(
                bool(entry.get("close_on_exit")))


class LayoutPreview(QWidget):
    """Simple diagram of the selected gadget layout."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout_key = "landscape-1"
        self.setMinimumSize(360, 240)

    def set_layout(self, key):
        self.layout_key = key
        self.update()

    def paintEvent(self, event):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QPainterPath
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        kind = LAYOUTS[normalize_layout_key(self.layout_key)][1]
        monitor = QRectF(20, 10, self.width() - 40, self.height() - 20)
        path = QPainterPath()
        path.addRoundedRect(monitor, 14, 14)
        painter.fillPath(path, QColor("#161b2c"))
        painter.setPen(QColor("#4fd8e8"))
        painter.drawPath(path)
        inner = monitor.adjusted(12, 12, -12, -12)
        if kind == "portrait-stack":
            face = QRectF(inner.x(), inner.y(), inner.width(),
                          inner.height() * 0.68)
            info = QRectF(inner.x(), face.bottom() + 8, inner.width(),
                          inner.height() * 0.32 - 8)
        elif kind == "portrait-stack-rev":
            info = QRectF(inner.x(), inner.y(), inner.width(),
                          inner.height() * 0.32)
            face = QRectF(inner.x(), info.bottom() + 8, inner.width(),
                          inner.height() * 0.68 - 8)
        elif kind == "landscape-rev":
            face = QRectF(inner.x(), inner.y(), inner.width() * 0.62,
                          inner.height())
            info = QRectF(face.right() + 8, inner.y(),
                          inner.width() * 0.38 - 8, inner.height())
        else:  # landscape
            info = QRectF(inner.x(), inner.y(), inner.width() * 0.38,
                          inner.height())
            face = QRectF(info.right() + 8, inner.y(),
                          inner.width() * 0.62 - 8, inner.height())
        for rect, color, label in [
                (face, QColor(122, 111, 240, 190), tr("顔")),
                (info, QColor(79, 216, 232, 130), tr("情報"))]:
            p = QPainterPath()
            p.addRoundedRect(rect, 10, 10)
            painter.fillPath(p, color)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(rect, Qt.AlignCenter, label)
        painter.end()


class ImageDropPage(QWidget):
    """Wizard page accepting one dropped image file."""

    def __init__(self, on_drop, parent=None):
        super().__init__(parent)
        self._on_drop = on_drop
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet(
                "ImageDropPage { border: 2px dashed #4fd8e8; }")

    def dragLeaveEvent(self, event):
        self.setStyleSheet("")

    def dropEvent(self, event):
        self.setStyleSheet("")
        paths = [url.toLocalFile() for url in event.mimeData().urls()
                 if url.isLocalFile()]
        if paths and self._on_drop(paths):
            event.acceptProposedAction()


class SetupWizard(QDialog):
    """First-run setup: avatar, layout, images, chat, voice, extension,
    optional one-liner import."""

    def __init__(self, cfg, hub, parent=None, store=None):
        super().__init__(parent)
        self.cfg = cfg
        self.hub = hub
        self.store = store or core.LinesStore(
            extra_enabled=cfg.get("extra_enabled", False),
            max_lines=core.lines_cap(cfg),
            allowed_emotions=core.enabled_emotions(cfg))
        self.setWindowTitle(tr("初期設定ウィザード"))
        self.resize(720, 620)
        self._state = {
            "name": cfg.get("avatar_name", ""),
            "title": cfg.get("window_title", ""),
            "language": cfg.get("language", "system"),
            "layout": normalize_layout_key(cfg.get("layout_template")),
            "images": {},
            "chat_auto": cfg.get("chat", {}).get("auto_open", True),
            "chat_remember": cfg.get("chat", {}).get(
                "remember_geometry", True),
            "chat_close": cfg.get("chat", {}).get("close_on_exit", True),
            "voice": dict(cfg.get("voice", {}).get("agent", {})),
            "register_engine": True,
            "close_engine_on_exit": False,
            "engine_paths": {},
            "lines_paste": "",
            "lines_checked": [],
        }
        _registry = cfg.get("voice", {}).get("engines", {})
        for _eng, _entry in _registry.items():
            if _entry.get("path"):
                self._state["engine_paths"][_eng] = _entry["path"]
        _cur = _registry.get(self._state["voice"].get("engine", ""), {})
        if _cur:
            self._state["register_engine"] = bool(_cur.get("register", True))
            self._state["close_engine_on_exit"] = bool(
                _cur.get("close_on_exit", False))
        self._applied_images = {}
        self._loading_voice = False
        self._last_image_dir = (
            QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
            or str(Path.home()))
        layout = QVBoxLayout(self)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        row = QHBoxLayout()
        self.back_btn = QPushButton(tr("戻る"))
        self.back_btn.clicked.connect(lambda: self._move(-1))
        self.next_btn = QPushButton(tr("次へ"))
        self.next_btn.clicked.connect(lambda: self._move(1))
        skip = QPushButton(tr("後で設定する"))
        skip.clicked.connect(self.reject)
        self.page_label = QLabel("")
        row.addWidget(skip); row.addStretch(1)
        row.addWidget(self.page_label)
        row.addWidget(self.back_btn); row.addWidget(self.next_btn)
        layout.addLayout(row)
        self._build_pages(0)
        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self._poll_extension)
        self.poll_timer.start(1500)

    # -- page construction / state
    def _build_pages(self, index=0):
        while self.stack.count():
            widget = self.stack.widget(0)
            self.stack.removeWidget(widget)
            widget.deleteLater()
        self.image_controls = {}
        self.pages = [
            self._page_welcome(),
            self._page_layout(),
            self._page_image("neutral", standard=True),
            self._page_image("joy", progress=(1, 4)),
            self._page_image("anger", progress=(2, 4)),
            self._page_image("sadness", progress=(3, 4)),
            self._page_image("smile", progress=(4, 4)),
            self._page_chat(),
            self._page_voice(),
            self._page_extension(),
            self._page_lines(),
            self._page_finish(),
        ]
        for page in self.pages:
            self.stack.addWidget(page)
        self.stack.setCurrentIndex(min(index, len(self.pages) - 1))
        self._update_nav()

    def _capture_state(self):
        if hasattr(self, "w_name"):
            self._state["name"] = self.w_name.text()
            self._state["title"] = self.w_title.text()
            self._state["language"] = self.w_language.currentData()
        if hasattr(self, "w_layout"):
            self._state["layout"] = self.w_layout.currentData()
        if hasattr(self, "w_chat_auto"):
            self._state["chat_auto"] = self.w_chat_auto.isChecked()
            self._state["chat_remember"] = self.w_chat_remember.isChecked()
            self._state["chat_close"] = self.w_chat_close.isChecked()
        if hasattr(self, "w_engine"):
            self._state["voice"] = self._voice_cfg()
            self._state["register_engine"] = \
                self.w_register_engine.isChecked()
            self._state["close_engine_on_exit"] = \
                self.w_close_engine.isChecked()
        if hasattr(self, "w_lines_paste"):
            self._state["lines_paste"] = self.w_lines_paste.toPlainText()
            checked = []
            for i in range(self.w_lines_list.count()):
                item = self.w_lines_list.item(i)
                if item.checkState() == Qt.Checked:
                    data = item.data(Qt.UserRole)
                    entry = dict(data) if isinstance(data, dict) \
                        else {"text": item.text()}
                    entry["text"] = item.text()  # list edits win
                    checked.append(entry)
            if checked:
                self._state["lines_checked"] = checked

    def _language_changed(self):
        self._capture_state()
        self.cfg["language"] = self._state["language"]
        i18n.set_language(self.cfg["language"], QLocale.system().name())
        refresh_qt_translations()
        self.setWindowTitle(tr("初期設定ウィザード"))
        self.back_btn.setText(tr("戻る"))
        self._build_pages(0)

    def _move(self, delta):
        try:
            with open(HERE / "wizard-debug.log", "a", encoding="utf-8") as f:
                f.write(f"move delta={delta} index={self.stack.currentIndex()} pages={len(self.pages)}\n")
        except Exception:
            pass
        try:
            self._move_inner(delta)
        except Exception as exc:
            import traceback
            QMessageBox.critical(
                self, tr("エラー"),
                f"{exc}\n\n{traceback.format_exc()[-1500:]}")

    def _move_inner(self, delta):
        current = self.stack.currentIndex()
        self._capture_state()
        if delta > 0:
            if current == 8 and not self._validate_voice_page():
                return
            self._save_progress()
        index = current + delta
        if index >= len(self.pages):
            self._finish()
            return
        self.stack.setCurrentIndex(max(0, index))
        self._update_nav()

    def _validate_voice_page(self):
        voice_state = self._state.get("voice", {})
        if self._state["register_engine"] and voice_state.get("engine") in (
                "voicevox", "aivisspeech", "coeiroink"):
            exe = voice_state.get("engine_path") or \
                core.find_engine_executable(voice_state["engine"])
            if not exe or not Path(exe).exists():
                QMessageBox.warning(
                    self, tr("エンジン実行ファイル"),
                    tr("同時起動に登録する場合は、エンジン実行ファイルを"
                       "指定してください。"))
                return False
        return True

    def _save_progress(self):
        """Apply captured state to cfg and save, so quitting the wizard
        midway keeps everything set so far."""
        self.cfg["avatar_name"] = self._state["name"].strip()
        self.cfg["window_title"] = self._state["title"].strip()
        self.cfg["language"] = self._state["language"]
        self.cfg["layout_template"] = self._state["layout"]
        self.cfg["chat"]["auto_open"] = self._state["chat_auto"]
        self.cfg["chat"]["remember_geometry"] = self._state["chat_remember"]
        self.cfg["chat"]["close_on_exit"] = self._state["chat_close"]
        for emotion, path in self._state["images"].items():
            if path and Path(path).exists() and \
                    self._applied_images.get(emotion) != path:
                core.add_emotion_image(emotion, path)
                self._applied_images[emotion] = path
        voice = self.cfg.setdefault("voice", {})
        agent = dict(voice.get("agent", {}))
        agent.update(self._state.get("voice", {}))
        engine_path = agent.pop("engine_path", "")
        # Choosing an engine in the wizard means read-aloud on.
        agent["auto_read"] = agent.get("engine") != "none"
        voice["agent"] = agent
        if not self.cfg.get("first_run_done"):
            user = dict(voice.get("user", {}))
            for key in ("engine", "speaker_id", "web_voice",
                        "openai_base_url", "openai_api_key",
                        "openai_model", "openai_voice"):
                user[key] = agent.get(key, user.get(key, ""))
            user["auto_read"] = False
            voice["user"] = user
        voice["sync"] = True
        voice["updated_at"] = time.time()
        engine = agent.get("engine")
        if engine in ("voicevox", "aivisspeech", "coeiroink"):
            engines = voice.setdefault("engines", {})
            entry = engines.setdefault(engine, {})
            if engine_path:
                entry["path"] = engine_path
            entry["register"] = bool(self._state["register_engine"])
            entry["close_on_exit"] = bool(
                self._state["close_engine_on_exit"])
            exe = engine_path or core.find_engine_executable(engine)
            info = core.VOICE_ENGINES[engine]
            apps = self.cfg.setdefault("apps", [])
            existing = next((a for a in apps if exe and
                             a.get("path") == exe), None)
            if self._state["register_engine"] and exe and \
                    Path(exe).exists():
                if existing is None:
                    apps.append({
                        "name": info["label"], "path": exe, "args": "",
                        "delay": 0, "minimized": True,
                        "close_on_exit": bool(
                            self._state["close_engine_on_exit"]),
                        "enabled": True, "health_port": info["port"]})
                else:
                    existing["close_on_exit"] = bool(
                        self._state["close_engine_on_exit"])
                    existing["enabled"] = True
            elif existing is not None and not self._state["register_engine"]:
                apps.remove(existing)
        checked = self._state.get("lines_checked", [])
        if checked:
            self.store.import_lines(
                [entry if isinstance(entry, dict)
                 else {"text": entry} for entry in checked], "merge")
            self.store.save()
        core.ensure_image_folders(self.cfg.get("extra_enabled", False))
        core.save_json(CONFIG_PATH, self.cfg)

    def _update_nav(self):
        index = self.stack.currentIndex()
        if hasattr(self, "page_label"):
            self.page_label.setText(f"{index + 1} / {len(self.pages)}")
        self.back_btn.setEnabled(index > 0)
        self.next_btn.setText(
            tr("完了") if index == len(self.pages) - 1 else tr("次へ"))
        if hasattr(self, "w_lines_prompt"):
            cfg = dict(self.cfg)
            cfg["avatar_name"] = self.w_name.text().strip() \
                if hasattr(self, "w_name") else self._state["name"]
            cfg["language"] = i18n.current_language()
            self.w_lines_prompt.setPlainText(core.initial_lines_prompt(cfg))

    def _page_welcome(self):
        w = QWidget(); form = QFormLayout(w)
        intro = QLabel(tr(
            "YoMuse Home へようこそ。\n"
            "アバターの住処（ガジェット）を一緒に整えましょう。"))
        intro.setWordWrap(True)
        form.addRow(intro)
        self.w_language = QComboBox()
        for code, label in i18n.LANGUAGES:
            self.w_language.addItem(label, code)
        idx = self.w_language.findData(self._state["language"])
        self.w_language.setCurrentIndex(max(0, idx))
        self.w_language.currentIndexChanged.connect(self._language_changed)
        self.w_name = QLineEdit(self._state["name"])
        self.w_title = QLineEdit(self._state["title"])
        form.addRow(tr("言語"), self.w_language)
        form.addRow(tr("アバター名"), self.w_name)
        form.addRow(tr("表示タイトル"), self.w_title)
        return w

    def _page_layout(self):
        w = QWidget(); layout = QVBoxLayout(w)
        guide = QLabel(tr(
            "ガジェットのレイアウトを選択してください。後からも変更可能です。"))
        guide.setWordWrap(True)
        layout.addWidget(guide)
        self.w_layout = QComboBox()
        for key in LAYOUTS:
            self.w_layout.addItem(layout_label(key), key)
        idx = self.w_layout.findData(self._state["layout"])
        self.w_layout.setCurrentIndex(max(0, idx))
        layout.addWidget(self.w_layout)
        self.w_layout_preview = LayoutPreview()
        self.w_layout_preview.set_layout(self.w_layout.currentData())
        self.w_layout.currentIndexChanged.connect(
            lambda: self.w_layout_preview.set_layout(
                self.w_layout.currentData()))
        layout.addWidget(self.w_layout_preview, 1)
        return w

    def _page_image(self, emotion, standard=False, progress=None):
        w = ImageDropPage(
            lambda paths, e=emotion: self._drop_image(e, paths))
        layout = QVBoxLayout(w)
        label = emotion_label(emotion)
        if standard:
            title = tr("アバターの標準画像を選択してください。")
            guide = tr("通常の顔として表示されます。後から追加・変更もできます。"
                       "画像ファイルをここへドラッグ＆ドロップしても選択できます。")
        else:
            title = tr("{emotion}の画像を選択してください。({current}/{total})",
                       emotion=label, current=progress[0], total=progress[1])
            guide = tr(
                "任意です。後から追加・変更できます。"
                "選択しなければ標準画像が表示されます。"
                "画像ファイルをここへドラッグ＆ドロップしても選択できます。")
        title_label = QLabel(title)
        title_label.setStyleSheet("font-size:18px; font-weight:600;")
        layout.addWidget(title_label)
        guide_label = QLabel(guide)
        guide_label.setWordWrap(True)
        layout.addWidget(guide_label)
        preview = QLabel(tr("（未選択）"))
        preview.setAlignment(Qt.AlignCenter)
        preview.setMinimumSize(320, 300)
        preview.setFrameShape(QFrame.StyledPanel)
        layout.addWidget(preview, 1)
        path_label = QLabel("")
        path_label.setWordWrap(True)
        layout.addWidget(path_label)
        row = QHBoxLayout()
        select = QPushButton(tr("画像を選択…"))
        clear = QPushButton(tr("選択を解除"))
        row.addWidget(select); row.addWidget(clear); row.addStretch(1)
        layout.addLayout(row)
        self.image_controls[emotion] = {
            "preview": preview, "path": path_label, "clear": clear}
        select.clicked.connect(
            lambda _=False, e=emotion: self._select_image(e))
        clear.clicked.connect(
            lambda _=False, e=emotion: self._clear_image(e))
        self._refresh_image_preview(emotion)
        return w

    def _select_image(self, emotion):
        path, _ = QFileDialog.getOpenFileName(
            self, tr("画像を選択"), self._last_image_dir,
            tr("画像 (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif *.gif *.avif)"))
        if not path:
            return
        self._last_image_dir = str(Path(path).parent)
        self._state["images"][emotion] = path
        self._refresh_image_preview(emotion)

    def _drop_image(self, emotion, paths):
        for path in paths:
            if Path(path).suffix.lower() in core.IMAGE_EXTENSIONS \
                    and Path(path).exists():
                self._last_image_dir = str(Path(path).parent)
                self._state["images"][emotion] = path
                self._refresh_image_preview(emotion)
                return True
        controls = self.image_controls.get(emotion)
        if controls:
            controls["path"].setText(
                tr("対応する画像ファイルをドロップしてください"))
        return False

    def _clear_image(self, emotion):
        self._state["images"].pop(emotion, None)
        self._refresh_image_preview(emotion)

    def _refresh_image_preview(self, emotion):
        controls = self.image_controls.get(emotion)
        if not controls:
            return
        selected = self._state["images"].get(emotion)
        existing = core.emotion_image_paths(self.cfg, emotion)
        path = selected or (existing[0] if existing else None)
        preview = controls["preview"]
        if path:
            pix = QPixmap(path)
            if not pix.isNull():
                preview.setPixmap(pix.scaled(
                    420, 320, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                preview.setText(tr("画像を読み込めません"))
        else:
            preview.setPixmap(QPixmap())
            preview.setText(tr("（未選択）"))
        if selected:
            controls["path"].setText(selected)
        elif existing:
            controls["path"].setText(tr("登録済みの画像を表示しています"))
        else:
            controls["path"].setText("")
        controls["clear"].setEnabled(bool(selected))

    def _page_chat(self):
        w = QWidget(); form = QFormLayout(w)
        form.addRow(QLabel(tr(
            "チャットはブラウザ窓で開きます。ブラウザは自動検出されます。")))
        self.w_chat_auto = QCheckBox(tr("起動時にチャット窓を開く"))
        self.w_chat_auto.setChecked(self._state["chat_auto"])
        self.w_chat_remember = QCheckBox(tr("チャット窓の位置を覚える"))
        self.w_chat_remember.setChecked(self._state["chat_remember"])
        self.w_chat_close = QCheckBox(tr("終了時にチャット窓も閉じる"))
        self.w_chat_close.setChecked(self._state["chat_close"])
        form.addRow("", self.w_chat_auto)
        form.addRow("", self.w_chat_remember)
        form.addRow("", self.w_chat_close)
        return w

    def _page_voice(self):
        w = QWidget(); form = QFormLayout(w)
        guide = QLabel(tr(
            "Muse側の音声エンジンと声を選択してください。"
            "自分側や速さ・音量などの細かい設定は、後から設定の「音声」"
            "タブで変更できます。"))
        guide.setWordWrap(True)
        form.addRow(guide)
        voice = self._state.get("voice", {})
        self.w_engine = QComboBox()
        for key in core.VOICE_ENGINES:
            self.w_engine.addItem(engine_label(key), key)
        idx = self.w_engine.findData(voice.get("engine", "voicevox"))
        self.w_engine.setCurrentIndex(max(0, idx))
        self.w_engine.currentIndexChanged.connect(self._voice_changed)
        form.addRow(tr("Muse側の音声エンジン"), self.w_engine)
        self.w_speaker = QComboBox()
        self.w_speaker.setEditable(True)
        _sid = voice.get("speaker_id", 3)
        self.w_speaker.addItem(str(_sid), _sid)
        self.w_fetch_speakers = QPushButton(tr("話者一覧を取得"))
        self.w_fetch_speakers.clicked.connect(self._fetch_wizard_speakers)
        speaker_row = QHBoxLayout()
        speaker_row.addWidget(self.w_speaker, 1)
        speaker_row.addWidget(self.w_fetch_speakers)
        form.addRow(tr("話者"), speaker_row)
        self.w_web_voice = QLineEdit(voice.get("web_voice", ""))
        self.w_web_voice.setPlaceholderText(
            tr("ブラウザ標準の音声名（空欄で自動）"))
        form.addRow(tr("ブラウザ標準の声"), self.w_web_voice)
        self.w_engine_path = QLineEdit(
            self._state["engine_paths"].get(voice.get("engine", "voicevox"), "")
            or core.find_engine_executable(voice.get("engine", "voicevox"))
            or "")
        self.w_engine_path.textChanged.connect(self._engine_path_edited)
        self.w_engine_path.setPlaceholderText(
            tr("自動検出できなければ参照から選択"))
        self.w_browse_engine = QPushButton(tr("参照…"))
        self.w_browse_engine.clicked.connect(
            lambda: self._browse_engine_path())
        engine_path_row = QHBoxLayout()
        engine_path_row.addWidget(self.w_engine_path, 1)
        engine_path_row.addWidget(self.w_browse_engine)
        form.addRow(tr("エンジン実行ファイル"), engine_path_row)
        self.w_openai_url = QLineEdit(voice.get("openai_base_url", ""))
        self.w_openai_url.setPlaceholderText("https://api.openai.com/v1")
        self.w_openai_key = QLineEdit(voice.get("openai_api_key", ""))
        self.w_openai_key.setEchoMode(QLineEdit.Password)
        self.w_openai_model = QLineEdit(voice.get("openai_model", ""))
        self.w_openai_voice = QLineEdit(voice.get("openai_voice", ""))
        form.addRow(tr("ベースURL"), self.w_openai_url)
        form.addRow(tr("APIキー"), self.w_openai_key)
        form.addRow(tr("モデル"), self.w_openai_model)
        form.addRow(tr("声"), self.w_openai_voice)
        form.addRow(QLabel(tr(
            "APIキーは設定ファイルに保存されます。"
            "クラウドAPIでは文章が外部に送られます。")))
        self.w_voice_status = QLabel(tr("未確認"))
        check = QPushButton(tr("接続"))
        check.clicked.connect(self._check_voice)
        self.w_launch_engine = QPushButton(tr("エンジンを起動"))
        self.w_launch_engine.clicked.connect(self._launch_engine)
        self.w_test_voice = QPushButton(tr("声のテスト"))
        self.w_test_voice.clicked.connect(self._test_wizard_voice)
        row = QHBoxLayout()
        row.addWidget(check); row.addWidget(self.w_launch_engine)
        row.addWidget(self.w_test_voice)
        form.addRow(tr("状態"), self.w_voice_status)
        form.addRow("", row)
        self.w_register_engine = QCheckBox(
            tr("次回から同時起動アプリとして自動で起こす"))
        self.w_register_engine.setChecked(self._state["register_engine"])
        form.addRow("", self.w_register_engine)
        self.w_close_engine = QCheckBox(
            tr("YoMuse終了時に一緒に終了"))
        self.w_close_engine.setChecked(
            self._state["close_engine_on_exit"])
        form.addRow("", self.w_close_engine)
        self._voice_changed()
        return w

    def _voice_cfg(self):
        base = dict(self._state.get("voice", {}))
        speaker_id = self.w_speaker.currentData()
        if speaker_id is None:
            digits = "".join(
                ch for ch in self.w_speaker.currentText() if ch.isdigit())
            speaker_id = int(digits) if digits else 3
        base.update({
            "engine": self.w_engine.currentData(),
            "speaker_id": int(speaker_id),
            "web_voice": self.w_web_voice.text().strip(),
            "engine_path": self.w_engine_path.text().strip(),
            "openai_base_url": self.w_openai_url.text().strip(),
            "openai_api_key": self.w_openai_key.text().strip(),
            "openai_model": self.w_openai_model.text().strip(),
            "openai_voice": self.w_openai_voice.text().strip(),
        })
        return base

    def _engine_path_edited(self, text):
        if not self._loading_voice and hasattr(self, "w_engine"):
            self._state["engine_paths"][self.w_engine.currentData()] = \
                text.strip()

    def _voice_changed(self):
        engine = self.w_engine.currentData()
        registry = self.cfg.get("voice", {}).get("engines", {})
        entry = registry.get(engine, {})
        self._loading_voice = True
        self.w_engine_path.setText(
            self._state["engine_paths"].get(engine, "")
            or entry.get("path", "")
            or core.find_engine_executable(engine) or "")
        if hasattr(self, "w_register_engine"):
            self.w_register_engine.setChecked(
                bool(entry.get("register", True)) if entry
                else self._state["register_engine"])
            self.w_close_engine.setChecked(
                bool(entry.get("close_on_exit", False)) if entry
                else self._state["close_engine_on_exit"])
        self._loading_voice = False
        is_openai = engine == "openai"
        for edit in (self.w_openai_url, self.w_openai_key,
                     self.w_openai_model, self.w_openai_voice):
            edit.setEnabled(is_openai)
        local = engine in ("voicevox", "aivisspeech", "coeiroink")
        if hasattr(self, "w_speaker"):
            self.w_speaker.setEnabled(local)
            self.w_fetch_speakers.setEnabled(local)
            self.w_web_voice.setEnabled(engine == "webspeech")
            if local:
                self._fetch_wizard_speakers(quiet=True)
        self.w_launch_engine.setEnabled(local)
        self.w_register_engine.setEnabled(local)
        self.w_close_engine.setEnabled(local)
        self.w_engine_path.setEnabled(local)
        self.w_browse_engine.setEnabled(local)

    def _fetch_wizard_speakers(self, quiet=False):
        engine = self.w_engine.currentData()
        if engine not in ("voicevox", "aivisspeech", "coeiroink"):
            return
        if not quiet:
            self.w_voice_status.setText(tr("話者一覧を取得中…"))
        result = {}

        def work():
            result["speakers"] = core.fetch_speakers(engine)

        threading.Thread(target=work, daemon=True).start()
        timer = QTimer(self)

        def check():
            if "speakers" not in result:
                return
            timer.stop()
            speakers = result["speakers"]
            if not speakers:
                if not quiet:
                    self.w_voice_status.setText(tr(
                        "話者一覧を取得できませんでした。"
                        "エンジンは起動していますか？"))
                return
            current = self._voice_cfg()["speaker_id"]
            self.w_speaker.clear()
            for speaker in speakers:
                self.w_speaker.addItem(speaker["label"], speaker["id"])
            idx = self.w_speaker.findData(current)
            self.w_speaker.setCurrentIndex(max(0, idx))
            if not quiet:
                self.w_voice_status.setText(tr(
                    "話者を{count}件取得しました", count=len(speakers)))

        timer.timeout.connect(check)
        timer.start(200)

    def _browse_engine_path(self):
        path, _ = QFileDialog.getOpenFileName(
            self, tr("実行ファイルを選択"))
        if path:
            self.w_engine_path.setText(path)

    def _check_voice(self):
        ok, message, params = core.check_voice_engine(
            self.w_engine.currentData(), self._voice_cfg())
        self.w_voice_status.setText(("✓ " if ok else "✗ ") + tr(message, **params))
        return ok

    def _test_wizard_voice(self):
        name = self.w_name.text().strip() if hasattr(self, "w_name") \
            else self._state.get("name", "")
        play_test_voice(self, self._voice_cfg(), name,
                        self.w_voice_status.setText)

    def _launch_engine(self):
        engine = self.w_engine.currentData()
        exe = self.w_engine_path.text().strip()
        if not exe or not Path(exe).exists():
            exe = core.find_engine_executable(engine)
        if not exe:
            info = core.VOICE_ENGINES.get(engine, {})
            self.w_voice_status.setText(tr(
                "{engine} が見つかりません。入手先: {url}",
                engine=engine_label(engine), url=info.get("url", "")))
            return
        try:
            subprocess.Popen([exe], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            self.w_voice_status.setText(
                tr("起動しました。少し待って接続確認してください"))
        except Exception as e:
            self.w_voice_status.setText(tr("起動失敗: {error}", error=e))

    def _extension_folder(self):
        for cand in (HERE / "extension", HERE.parent / "extension"):
            if (cand / "manifest.json").exists():
                return cand
        return HERE / "extension"

    def _page_extension(self):
        w = QWidget(); layout = QVBoxLayout(w)
        guide = QLabel(tr(
            "読み上げとアバター連携にはブラウザ拡張（YoMuse）が必要です。\n"
            "1. ブラウザの拡張機能ページを開く\n"
            "2. デベロッパーモードをONにする\n"
            "3.「パッケージ化されていない拡張機能を読み込む」で下のフォルダを選ぶ\n"
            "4. muse.ai を開くと、ここに接続が表示されます"))
        guide.setWordWrap(True)
        layout.addWidget(guide)
        folder = self._extension_folder()
        self.w_ext_path = QLineEdit(str(folder))
        self.w_ext_path.setReadOnly(True)
        layout.addWidget(self.w_ext_path)
        row = QHBoxLayout()
        copy_btn = QPushButton(tr("パスをコピー"))
        copy_btn.clicked.connect(
            lambda: QApplication.clipboard().setText(str(folder)))
        open_btn = QPushButton(tr("フォルダを開く"))
        open_btn.clicked.connect(lambda: self._open_path(folder))
        page_btn = QPushButton(tr("拡張機能ページを開く"))
        page_btn.clicked.connect(self._open_extensions_page)
        row.addWidget(copy_btn); row.addWidget(open_btn); row.addWidget(page_btn)
        layout.addLayout(row)
        self.w_ext_status = QLabel(tr("拡張の接続待ち…（後回しでも構いません）"))
        layout.addWidget(self.w_ext_status)
        layout.addStretch(1)
        return w

    def _open_path(self, path):
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606
        else:
            subprocess.Popen(["xdg-open", str(path)])

    def _open_extensions_page(self):
        for exe, url in [
                (r"%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe",
                 "brave://extensions"),
                (r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
                 "chrome://extensions"),
                (r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
                 "edge://extensions"),
                (r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
                 "edge://extensions")]:
            expanded = os.path.expandvars(exe)
            if Path(expanded).exists():
                subprocess.Popen([expanded, url])
                return
        QMessageBox.information(
            self, tr("拡張機能ページ"),
            tr("ブラウザで chrome://extensions（Braveは brave://extensions、Edgeは edge://extensions）"
               "を開いてください。"))

    def _poll_extension(self):
        seen = getattr(self.hub, "extension_seen_at", None)
        if seen and time.time() - seen < 120 and hasattr(self, "w_ext_status"):
            self.w_ext_status.setText(
                tr("✓ 拡張と接続できています。設定が反映されます"))

    def _page_lines(self):
        w = QWidget(); layout = QVBoxLayout(w)
        guide = QLabel(tr(
            "ひとことは任意です。登録する場合は、Museでサイドチャットを"
            "作成し、下の文言を投稿してください。次にClaudeの出力を"
            "貼り付けて、内容を確認してから登録します。"))
        guide.setWordWrap(True)
        layout.addWidget(guide)
        self.w_lines_prompt = QTextEdit()
        self.w_lines_prompt.setReadOnly(True)
        self.w_lines_prompt.setMaximumHeight(130)
        layout.addWidget(self.w_lines_prompt)
        copy_btn = QPushButton(tr("文言をコピー"))
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(
            self.w_lines_prompt.toPlainText()))
        layout.addWidget(copy_btn)
        self.w_lines_paste = QTextEdit()
        self.w_lines_paste.setPlaceholderText(
            tr("Museの出力をここに貼り付けてください"))
        self.w_lines_paste.setPlainText(self._state["lines_paste"])
        self.w_lines_paste.setMaximumHeight(110)
        layout.addWidget(self.w_lines_paste)
        parse_btn = QPushButton(tr("内容を確認"))
        parse_btn.clicked.connect(self._parse_lines_preview)
        layout.addWidget(parse_btn)
        self.w_lines_status = QLabel(tr("未登録のままでも進めます。"))
        layout.addWidget(self.w_lines_status)
        self.w_lines_list = QListWidget()
        for entry in self._state["lines_checked"]:
            self.w_lines_list.addItem(self._line_item(entry))
        layout.addWidget(self.w_lines_list, 1)
        return w

    @staticmethod
    def _line_item(entry):
        """Wizard preview item; the full parsed line (with emotion /
        category / conditions) rides in Qt.UserRole, text stays
        editable in the list."""
        if isinstance(entry, dict):
            data = dict(entry)
            text = str(entry.get("text", ""))
        else:
            data = {"text": str(entry)}
            text = str(entry)
        item = QListWidgetItem(text)
        item.setData(Qt.UserRole, data)
        item.setFlags(item.flags() | Qt.ItemIsUserCheckable
                      | Qt.ItemIsEditable)
        item.setCheckState(Qt.Checked)
        return item

    def _parse_lines_preview(self):
        entries = core.parse_initial_lines(self.w_lines_paste.toPlainText())
        self.w_lines_list.clear()
        for entry in entries:
            self.w_lines_list.addItem(self._line_item(entry))
        self._state["lines_checked"] = [
            self.w_lines_list.item(i).data(Qt.UserRole)
            for i in range(self.w_lines_list.count())]
        self.w_lines_status.setText(
            tr("{count}件を読み取りました。不要なものはチェックを外してください。",
               count=len(entries)) if entries else
            tr("読み取れるひとことがありませんでした。未登録のまま進めます。"))

    def _page_finish(self):
        w = QWidget(); layout = QVBoxLayout(w)
        layout.addWidget(QLabel(tr(
            "これで初期設定は完了です。「完了」を押すと保存されます。")))
        layout.addStretch(1)
        return w

    def _finish(self, close=True):
        self._capture_state()
        if not self._validate_voice_page():
            self.stack.setCurrentIndex(8)
            self._update_nav()
            return
        self.cfg["image_fit"] = "pan_scan"
        self._save_progress()
        self.cfg["first_run_done"] = True
        core.save_json(CONFIG_PATH, self.cfg)
        i18n.set_language(self.cfg["language"], QLocale.system().name())
        apply_app_theme(self.cfg)
        if getattr(self, "main", None) is not None and hasattr(self.main, "refresh_from_settings"):
            self.main.refresh_from_settings()
        if close:
            self.accept()


# ------------------------------------------------------------ main window
class StageWidget(QWidget):
    """Gradient stage matching the original avatar page design."""

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg

    def paintEvent(self, event):
        painter = QPainter(self)
        rect = self.rect()
        palette = theme_palette(self.cfg)
        base = QLinearGradient(0, 0, rect.width(), rect.height())
        base.setColorAt(0.0, QColor(palette["stage1"]))
        base.setColorAt(0.55, QColor(palette["stage2"]))
        base.setColorAt(1.0, QColor(palette["stage3"]))
        painter.fillRect(rect, base)
        for cx, cy, radius, color in [
                (0.85, 0.25, 0.75, QColor(122, 111, 240, 76)),
                (0.08, 0.90, 0.60, QColor(79, 216, 232, 38))]:
            glow = QRadialGradient(rect.width() * cx, rect.height() * cy,
                                   max(rect.width(), rect.height()) * radius)
            glow.setColorAt(0.0, color)
            glow.setColorAt(1.0, QColor(0, 0, 0, 0))
            painter.fillRect(rect, glow)
        painter.end()


class WaveWidget(QWidget):
    """Speaking wave bars, ported from the original page."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(64, 36)
        self.phase = 0.0
        self.active = False

    def paintEvent(self, event):
        if not self.active:
            return
        import math
        painter = QPainter(self)
        delays = [0, .08, .16, .24, .12, .3, .05]
        for i, delay in enumerate(delays):
            t = (self.phase / 0.7 + delay) % 1.0
            height_ratio = 0.18 + 0.78 * (0.5 - 0.5 * math.cos(t * 2 * math.pi))
            h = max(4, int(self.height() * height_ratio))
            x = i * 9 + 2
            y = (self.height() - h) // 2
            grad = QLinearGradient(0, y, 0, y + h)
            grad.setColorAt(0.0, QColor("#f2a7d8"))
            grad.setColorAt(1.0, QColor("#4fd8e8"))
            painter.setPen(Qt.NoPen)
            painter.setBrush(grad)
            painter.drawRoundedRect(x, y, 5, h, 2, 2)
        painter.end()


class AvatarWindow(QMainWindow):
    def __init__(self, cfg, store, hub, bridge):
        super().__init__()
        self.cfg = cfg
        self.store = store
        self.hub = hub
        self.bridge = bridge
        self.state = "idle"
        self._state_since = time.time()
        self._current_line_id = None
        self.emotion = cfg.get("base_emotion", "neutral")
        self.manual_until = 0
        self.chat_emotion_until = 0  # chat emotion lock expiry
        self._last_emotion_at = 0
        self._line_emotion = None    # current one-liner emotion (None=base)
        self.launched = []  # (app_cfg, Popen) we started ourselves
        self._lines_monitor_url = None  # monitor URL launched this session
        self._lines_monitor_hwnd = None  # its window handle, once found
        # Chat-window capture gate (startup identity): while a chat
        # launch's window has not been captured yet, the one-liner
        # monitor launch is deferred, so the two windows can never
        # be mistaken for each other (see launch_lines_monitor).
        self._chat_capture_pending = False
        self._chat_capture_deadline = 0.0
        self._monitor_launch_deferred = False
        self._monitor_defer_timer = QTimer(self)
        self._monitor_defer_timer.setInterval(500)
        self._monitor_defer_timer.timeout.connect(
            self._flush_deferred_monitor_launch)
        self.setWindowTitle(GADGET_NAME)
        self._build_ui()
        self._apply_geometry()
        bridge.snapshot.connect(self._on_snapshot)
        bridge.lines_received.connect(self._on_lines)
        bridge.weather.connect(self._on_weather)
        bridge.chat_geometry.connect(self._on_chat_geometry)
        bridge.chat_hwnd.connect(self._on_chat_hwnd_captured)
        bridge.lines_monitor_hwnd.connect(
            lambda hwnd: setattr(self, "_lines_monitor_hwnd", hwnd))
        self.weather_data = None
        self._line_count = 0
        self.weather_timer = QTimer(self)
        self.weather_timer.timeout.connect(self._fetch_weather)
        self.weather_timer.start(30 * 60 * 1000)
        self._fetch_weather()
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._tick)
        self.clock_timer.start(1000)
        self._anim_start = time.time()
        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self._animate)
        self.anim_timer.start(50)
        self.line_timer = QTimer(self)
        self.line_timer.timeout.connect(self.next_line)
        self.line_timer.start(self._line_interval_ms())
        # Speaking-slot still switching (1.11): a still has no
        # animation loop to drive the re-pick, so a one-shot timer
        # drawn at random (core.speaking_still_delay_s) stands in
        # for the loop wrap while a still is on screen.
        self._speaking_still_timer = QTimer(self)
        self._speaking_still_timer.setSingleShot(True)
        self._speaking_still_timer.timeout.connect(
            self._on_speaking_still_timer)
        self._update_info = None
        bridge.update_available.connect(self._on_update_available)
        QTimer.singleShot(10000, self._check_update)
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(self._check_update)
        self.update_timer.start(24 * 60 * 60 * 1000)
        self.next_line()
        self._setup_tray()

    def _appearance(self):
        return self.cfg.get("appearance", {})

    def _show_item(self, key):
        return self._appearance().get("show", {}).get(key, True)

    def _size_scale(self, key):
        return core.SIZE_SCALES.get(
            self._appearance().get("sizes", {}).get(key, "medium"), 1.0)

    # -- custom fonts (appearance.fonts): a set entry wins over the
    # size scale / theme colour; unset keeps the stock appearance.
    def _font_entry(self, key):
        return core.custom_font(self.cfg, key)

    def _font_px(self, key, base_px):
        return core.font_size_px(self._font_entry(key), base_px,
                                 self._size_scale(key))

    def _font_color(self, key, fallback):
        return core.font_text_color(self._font_entry(key), fallback)

    def _font_qfont(self, key, base_px):
        """QFont carrying a target's custom family/size/style, or
        None when the entry has no font properties (a colour-only
        entry must not touch the widget font).

        The stylesheet fragment (_font_css) already carries the
        same values; the widget font is set as well so the choice
        applies through both Qt mechanisms — on some platforms the
        stylesheet alone left family/size unapplied while the
        colour (same fragment) went through."""
        entry = self._font_entry(key)
        if not entry:
            return None
        if not any(k in entry
                   for k in ("family", "size", "bold", "italic")):
            return None
        font = QFont()
        if entry.get("family"):
            font.setFamily(entry["family"])
        if entry.get("size"):
            font.setPointSizeF(entry["size"])
        else:
            font.setPixelSize(self._font_px(key, base_px))
        if "bold" in entry:
            font.setBold(bool(entry["bold"]))
        if entry.get("italic"):
            font.setItalic(True)
        return font

    def _apply_target_font(self, widget, key, base_px):
        font = self._font_qfont(key, base_px)
        if font is not None:
            widget.setFont(font)

    def _font_css(self, key, base_px, fallback_color, weight=None):
        """Stylesheet fragment for a text target: family/size/style
        from the custom font when set, else the scale-based size;
        colour from the custom font when set, else the fallback."""
        entry = self._font_entry(key)
        parts = [f"font-size:{self._font_px(key, base_px)}px"]
        if entry:
            if entry.get("family"):
                parts.append(f"font-family:'{entry['family']}'")
            if "bold" in entry:
                parts.append(
                    f"font-weight:{700 if entry['bold'] else 400}")
            elif weight is not None:
                parts.append(f"font-weight:{weight}")
            if entry.get("italic"):
                parts.append("font-style:italic")
        elif weight is not None:
            parts.append(f"font-weight:{weight}")
        parts.append(f"color:{self._font_color(key, fallback_color)}")
        return "; ".join(parts) + "; "

    # -- UI construction (matches the original avatar page design)
    def _build_ui(self):
        central = StageWidget(self.cfg)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(28, 24, 28, 14)
        root.setSpacing(12)
        _, kind, _ = LAYOUTS[normalize_layout_key(
            self.cfg.get("layout_template"))]
        if kind.startswith("portrait-stack"):
            content = QVBoxLayout()
            face = self._face_panel()
            info = self._info_panel()
            info.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
            first, second = (face, info) if kind == "portrait-stack" \
                else (info, face)
            # Face frame absorbs all extra height when the window grows.
            content.addWidget(first, 1 if first is face else 0)
            content.addWidget(second, 1 if second is face else 0)
        else:
            content = QHBoxLayout()
            content.setSpacing(28)
            first, second = (self._info_panel(), self._face_panel()) \
                if kind in ("portrait", "landscape") else \
                (self._face_panel(), self._info_panel())
            # original page: info 36% / face 64%
            content.addWidget(first, 36); content.addWidget(second, 64)
        root.addLayout(content, 1)
        self.controls_bar = self._controls_bar()
        root.addWidget(self.controls_bar)
        self._refresh_face()

    def _face_panel(self):
        frame = QFrame()
        self.face_frame = frame
        palette = theme_palette(self.cfg)
        frame.setStyleSheet(
            f"QFrame {{ border:3px solid {palette['accent']}; "
            f"border-radius:30px; background:{palette['face_bg']}; }}")
        shadow = QGraphicsDropShadowEffect(frame)
        shadow.setBlurRadius(64)
        shadow.setColor(QColor(122, 111, 240, 140))
        shadow.setOffset(0, 10)
        frame.setGraphicsEffect(shadow)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        self.face_canvas = effects.FaceCanvas()
        self.face_canvas.setSizePolicy(QSizePolicy.Expanding,
                                       QSizePolicy.Expanding)
        self.face_canvas.configure(self.cfg)
        self.face_canvas.cycle_callback = self._on_face_cycle
        layout.addWidget(self.face_canvas)
        return frame

    def _logo_html(self):
        # Per-letter gradient pink -> violet -> cyan, like the web page.
        # Custom gradient colours (appearance font for the logo target)
        # replace the scheme defaults via core.logo_gradient_stops.
        name = self.cfg["avatar_name"] or "YoMuse"
        stops = core.logo_gradient_stops(self.cfg, theme_scheme(self.cfg))
        spans = []
        for i, ch in enumerate(name):
            t = i / max(1, len(name) - 1)
            seg = 0 if t < 0.5 else 1
            local = t * 2 if seg == 0 else (t - 0.5) * 2
            a, b = stops[seg], stops[seg + 1]
            rgb = tuple(round(a[k] + (b[k] - a[k]) * local) for k in range(3))
            spans.append(f'<span style="color:rgb{rgb};">{ch}</span>')
        return "".join(spans)

    def _info_panel(self):
        palette = theme_palette(self.cfg)
        panel = QWidget()
        panel.setStyleSheet("background:transparent;")
        panel.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        layout = QVBoxLayout(panel)
        layout.setSpacing(18)
        layout.addStretch(1)
        self.clock_label = QLabel("--:--")
        self.clock_label.setStyleSheet(
            self._font_css("clock", 64, palette["text"], weight=200)
            + "background:transparent;")
        self._apply_target_font(self.clock_label, "clock", 64)
        self.clock_label.setVisible(self._show_item("clock"))
        layout.addWidget(self.clock_label)
        self.date_label = QLabel("")
        self.date_label.setStyleSheet(
            f"font-size:15px; color:{palette['muted']}; "
            "letter-spacing:3px; background:transparent;")
        self.date_label.setVisible(self._show_item("date"))
        layout.addWidget(self.date_label)
        self.weather_label = QLabel("")
        self.weather_label.setStyleSheet(
            self._font_css("weather", 16, palette["text"])
            + "letter-spacing:1px; background:transparent;")
        self._apply_target_font(self.weather_label, "weather", 16)
        self.weather_label.setVisible(self._show_item("weather"))
        layout.addWidget(self.weather_label)

        logo_widget = QWidget()
        logo_widget.setStyleSheet("background:transparent;")
        logo_row = QHBoxLayout(logo_widget)
        logo_row.setContentsMargins(0, 0, 0, 0)
        self.name_label = QLabel(self._logo_html())
        self.name_label.setStyleSheet(
            self._font_css("logo", 72, palette["text"], weight=700)
            + "background:transparent;")
        self._apply_target_font(self.name_label, "logo", 72)
        role = QLabel(self.cfg.get("window_title") or "YoMuse<br>HOME")
        role.setStyleSheet(
            f"font-size:12px; color:{palette['muted']}; "
            "letter-spacing:4px; background:transparent;")
        logo_row.addWidget(self.name_label)
        logo_row.addWidget(role)
        logo_row.addStretch(1)
        logo_widget.setVisible(self._show_item("logo"))
        layout.addWidget(logo_widget)

        card = QFrame()
        card.setStyleSheet(
            f"QFrame {{ border:1px solid {palette['border']};"
            f" border-radius:20px; background:{palette['card']}; }}")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(22, 18, 22, 14)
        cat = QLabel("O N E   M E S S A G E")
        cat.setStyleSheet(
            f"font-size:12px; color:{palette['accent2']}; border:none;"
            " background:transparent;")
        self.line_label = QLabel("")
        self.line_label.setWordWrap(True)
        # The card's minimum height follows the effective message
        # font size: exactly the old scale formula when no custom
        # font size is set, proportional to it when one is.
        _msg_entry = self._font_entry("message")
        if _msg_entry and _msg_entry.get("size"):
            self.line_label.setMinimumHeight(
                round(84 * self._font_px("message", 21) / 21))
        else:
            self.line_label.setMinimumHeight(
                round(84 * self._size_scale("message")))
        self.line_label.setStyleSheet(
            self._font_css("message", 21, palette["text"])
            + "line-height:1.5; border:none; background:transparent;")
        self._apply_target_font(self.line_label, "message", 21)
        hint = QLabel(tr("クリックで次のひとこと"))
        hint.setStyleSheet(
            f"font-size:11px; color:{palette['muted']}; border:none;"
            " background:transparent;")
        cat_row = QHBoxLayout()
        cat_row.setContentsMargins(0, 0, 0, 0)
        cat_row.addWidget(cat)
        cat_row.addStretch(1)
        self.line_speak_btn = QPushButton(
            "🔊" if self.cfg.get("lines_speak") else "🔇")
        self.line_speak_btn.setCheckable(True)
        self.line_speak_btn.setChecked(bool(self.cfg.get("lines_speak")))
        self.line_speak_btn.setToolTip(tr(
            "ひとこと読み上げ（Muse側の声）。"
            "チャット読み上げ・思考中は自動でスキップします"))
        self.line_speak_btn.setStyleSheet(
            "QPushButton { border:none; background:transparent;"
            " font-size:16px; padding:2px 6px; }")
        self.line_speak_btn.toggled.connect(self._toggle_line_speak)
        cat_row.addWidget(self.line_speak_btn)
        self.line_delete_btn = QPushButton("×")
        self.line_delete_btn.setToolTip(tr("このひとことを削除"))
        self.line_delete_btn.setStyleSheet(
            "QPushButton { border:none; background:transparent;"
            f" color:{palette['muted']}; font-size:18px; padding:2px 6px; }}")
        self.line_delete_btn.clicked.connect(self._delete_current_line)
        self.line_delete_btn.setVisible(False)
        cat_row.addWidget(self.line_delete_btn)
        card_layout.addLayout(cat_row)
        card_layout.addWidget(self.line_label)
        card_layout.addWidget(hint)
        self.update_row = QWidget()
        self.update_row.setStyleSheet("background:transparent;")
        update_layout = QHBoxLayout(self.update_row)
        update_layout.setContentsMargins(0, 4, 0, 0)
        self.update_btn = QPushButton("")
        self.update_btn.setStyleSheet(
            f"QPushButton {{ border:1px solid {palette['accent2']};"
            f" border-radius:12px; background:transparent;"
            f" color:{palette['accent2']}; font-size:13px;"
            " padding:4px 12px; text-align:left; }")
        self.update_btn.clicked.connect(self._open_update)
        update_close = QPushButton("×")
        update_close.setToolTip(tr("この版の通知を閉じる"))
        update_close.setStyleSheet(
            "QPushButton { border:none; background:transparent;"
            f" color:{palette['muted']}; font-size:16px; padding:2px 6px; }}")
        update_close.clicked.connect(self._dismiss_update)
        update_layout.addWidget(self.update_btn, 1)
        update_layout.addWidget(update_close)
        self.update_row.setVisible(False)
        card_layout.addWidget(self.update_row)
        self._refresh_update_row()
        card.mousePressEvent = lambda _e: self.next_line()
        card.setVisible(self._show_item("message"))
        layout.addWidget(card)

        status_widget = QWidget()
        status_widget.setStyleSheet("background:transparent;")
        pill_row = QHBoxLayout(status_widget)
        pill_row.setContentsMargins(0, 0, 0, 0)
        self.status_label = QLabel("● " + i18n.state_label("idle"))
        self.status_label.setStyleSheet(
            f"font-size:15px; color:{palette['text']}; letter-spacing:2px;"
            f" border:1px solid {palette['border']}; border-radius:18px;"
            f" background:{palette['pill']}; padding:7px 18px;")
        pill_row.addWidget(self.status_label)
        self.wave = WaveWidget()
        pill_row.addWidget(self.wave)
        pill_row.addStretch(1)
        status_widget.setVisible(self._show_item("status"))
        layout.addWidget(status_widget)
        layout.addStretch(1)
        return panel

    def _available_emotions(self):
        return core.enabled_emotions(self.cfg)

    def _controls_bar(self):
        # Slim pill controls along the bottom, like the original page.
        # Emotion buttons are fixed-frame toggles; leftmost is 自動.
        palette = theme_palette(self.cfg)
        bar = QWidget()
        bar.setStyleSheet("background:transparent;")
        outer = QVBoxLayout(bar)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)
        font_size = self._font_px("emotion_buttons", 13)
        btn_entry = self._font_entry("emotion_buttons")
        family_css = (f" font-family:'{btn_entry['family']}';"
                      if btn_entry and btn_entry.get("family") else "")
        pill_style = (
            f"QPushButton {{ background:{palette['pill']}; "
            f"color:{self._font_color('emotion_buttons', palette['text'])};"
            f" border:1px solid {palette['border']}; border-radius:16px;"
            f" padding:6px 13px; font-size:{font_size}px;{family_css} }}"
            f"QPushButton:hover {{ border-color:{palette['accent2']}; "
            f"color:{palette['accent2']}; }}"
            f"QPushButton:checked {{ background:{palette['hover']};"
            f" border-color:{palette['accent2']}; "
            f"color:{palette['accent2']}; }}")
        self.emotion_buttons = {}
        buttons = []
        if self._show_item("emotion_buttons"):
            auto_btn = QPushButton(tr("自動"))
            auto_btn.setToolTip(tr("感情の固定を解除します"))
            auto_btn.setCheckable(True)
            auto_btn.setStyleSheet(pill_style)
            self._apply_target_font(auto_btn, "emotion_buttons", 13)
            auto_btn.clicked.connect(self._set_auto_emotion)
            self.auto_button = auto_btn
            buttons.append(auto_btn)
            for e in core.gadget_button_emotions(self.cfg):
                btn = QPushButton(emotion_label(e))
                btn.setToolTip(tr(
                    "押すとこの感情の枠に固定します（複数選択可）。"
                    "右クリックで現在のチャットのベース感情に登録"))
                btn.setCheckable(True)
                btn.setStyleSheet(pill_style)
                self._apply_target_font(btn, "emotion_buttons", 13)
                btn.clicked.connect(
                    lambda _=False, em=e: self._toggle_fixed_emotion(em))
                btn.setContextMenuPolicy(Qt.CustomContextMenu)
                btn.customContextMenuRequested.connect(
                    lambda pos, em=e, b=btn: self._emotion_context_menu(b, em))
                self.emotion_buttons[e] = btn
                buttons.append(btn)
        else:
            self.auto_button = None
        settings_buttons = []
        if self._show_item("settings_buttons"):
            for label, fn, tip in [
                    (tr("ひとこと編集"), self.open_lines_editor,
                     tr("ひとことの追加・編集・ロック")),
                    (tr("トリガー単語一覧"),
                     lambda _=False: self.open_trigger_words(),
                     tr("感情のトリガー単語の登録・編集")),
                    (tr("チャット再起動"), self.restart_chat,
                     tr("チャット窓を開き直します。最後に開いていたチャットから再開します")),
                    (tr("設定"), self.open_settings, tr("設定画面を開きます"))]:
                btn = QPushButton(label)
                btn.setToolTip(tip)
                btn.setStyleSheet(pill_style)
                btn.clicked.connect(fn)
                settings_buttons.append(btn)
        all_buttons = buttons + settings_buttons
        per_row = 14
        for i in range(0, len(all_buttons), per_row):
            row = QHBoxLayout()
            row.setSpacing(8)
            chunk = all_buttons[i:i + per_row]
            for btn in chunk:
                row.addWidget(btn)
            if i + per_row >= len(all_buttons):
                row.addStretch(1)
            outer.addLayout(row)
        bar.setVisible(bool(all_buttons))
        self._sync_emotion_buttons()
        return bar

    def _sync_emotion_buttons(self):
        fixed = set(self.cfg.get("fixed_emotions", []))
        if getattr(self, "auto_button", None) is not None:
            self.auto_button.setChecked(not fixed)
        for emotion, btn in getattr(self, "emotion_buttons", {}).items():
            btn.setChecked(emotion in fixed)

    def _set_auto_emotion(self):
        self.cfg["fixed_emotions"] = []
        core.save_json(CONFIG_PATH, self.cfg)
        self._sync_emotion_buttons()

    def _toggle_fixed_emotion(self, emotion):
        fixed = list(self.cfg.get("fixed_emotions", []))
        if emotion in fixed:
            fixed.remove(emotion)
        else:
            fixed.append(emotion)
        # All (visible) buttons selected == auto.
        if set(fixed) >= set(core.gadget_button_emotions(self.cfg)):
            fixed = []
        self.cfg["fixed_emotions"] = fixed
        core.save_json(CONFIG_PATH, self.cfg)
        self._sync_emotion_buttons()
        if fixed and self.emotion not in fixed:
            self._set_emotion(emotion)

    def _emotion_context_menu(self, button, emotion):
        menu = QMenu(self)
        cid = self.hub.chat_id
        title = getattr(self.hub, "chat_title", None)
        if cid:
            header = menu.addAction(tr("現在のチャット: {title}", title=title or cid))
        else:
            header = menu.addAction(tr("現在のチャット: 未検出"))
        header.setEnabled(False)
        menu.addSeparator()
        register = menu.addAction(
            tr("このチャットのベース感情にする（{label}）", label=emotion_label(emotion)))
        register.setEnabled(bool(cid))
        clear = menu.addAction(tr("このチャットのベースを解除"))
        clear.setEnabled(bool(cid) and cid in self.cfg.get(
            "chat_base_emotions", {}))
        menu.addSeparator()
        words = menu.addAction(tr("トリガー単語編集"))
        chosen = menu.exec(button.mapToGlobal(button.rect().bottomLeft()))
        if chosen is words:
            self.open_trigger_words(emotion)
        elif chosen is register and cid:
            self.cfg.setdefault("chat_base_emotions", {})[cid] = {
                "label": title or cid, "emotion": emotion}
            core.save_json(CONFIG_PATH, self.cfg)
            self._set_emotion(emotion)
        elif chosen is clear and cid:
            self.cfg.get("chat_base_emotions", {}).pop(cid, None)
            core.save_json(CONFIG_PATH, self.cfg)

    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = None
            return
        self.tray = QSystemTrayIcon(self)
        icon_path = app_icon_path(self.cfg)
        if icon_path:
            icon = QIcon(icon_path)
        else:
            # A tray icon with no image does not appear on Windows.
            pixmap = QPixmap(64, 64)
            pixmap.fill(QColor("#7c5cff"))
            icon = QIcon(pixmap)
        self.tray.setIcon(icon)
        self.setWindowIcon(icon)
        self.tray.activated.connect(
            lambda reason: self.showNormal()
            if reason == QSystemTrayIcon.DoubleClick else None)
        menu = QMenu()
        show = QAction(tr("表示"), self); show.triggered.connect(self.showNormal)
        restart = QAction(tr("チャット再起動"), self)
        restart.triggered.connect(self.restart_chat)
        settings = QAction(tr("設定"), self); settings.triggered.connect(self.open_settings)
        about = QAction(tr("このソフトウェアについて"), self)
        about.triggered.connect(lambda: AboutDialog(self.cfg, self).exec())
        quit_act = QAction(tr("終了"), self); quit_act.triggered.connect(self.quit_app)
        menu.addAction(show); menu.addAction(restart)
        menu.addAction(settings); menu.addAction(about)
        menu.addAction(quit_act)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip(self.cfg["window_title"] or GADGET_NAME)
        self.tray.show()

    # -- geometry
    def _apply_geometry(self):
        geo = self.cfg.get("geometry")
        if geo:
            self.setGeometry(geo["x"], geo["y"], geo["w"], geo["h"])
        else:
            self.resize(600, 800)

    def _save_geometry(self):
        geo = self.geometry()
        self.cfg["geometry"] = {"x": geo.x(), "y": geo.y(),
                                "w": geo.width(), "h": geo.height()}
        core.save_json(CONFIG_PATH, self.cfg)

    # -- emotion / state
    def _line_interval_ms(self):
        try:
            sec = int(self.cfg.get("line_interval_sec", 30))
        except (TypeError, ValueError):
            sec = 30
        return max(15, min(300, sec)) * 1000

    def _apply_line_emotion(self):
        """One-liner emotion wins unless a chat emotion is locked."""
        if time.time() < self.chat_emotion_until:
            return
        self._set_emotion(self._line_emotion or self.base_emotion())

    def base_emotion(self):
        chat = self.cfg.get("chat_base_emotions", {}).get(self.hub.chat_id)
        if chat and chat.get("emotion") in self._available_emotions():
            return chat["emotion"]
        base = self.cfg.get("base_emotion", "neutral")
        return base if base in self._available_emotions() else "neutral"

    def _set_emotion(self, incoming):
        """Apply an emotion change under the fixed frame."""
        if incoming not in core.ALL_EMOTIONS:
            return
        if incoming not in self._available_emotions():
            incoming = "neutral"
        fixed = [e for e in self.cfg.get("fixed_emotions", [])
                 if e in self._available_emotions()]
        resolved = core.apply_fixed_emotion(fixed, self.emotion, incoming)
        if resolved != self.emotion:
            self.emotion = resolved
            self._face_emotion = None  # force image re-pick
        self._update_status()
        self._refresh_face()

    def _update_status(self):
        if not hasattr(self, "status_label"):
            return
        dot_colors = {"idle": "#4fd8e8", "thinking": "#f2a7d8",
                      "speaking": "#7a6ff0"}
        self.status_label.setText(
            f'<span style="color:{dot_colors.get(self.state, "#4fd8e8")};">●</span> '
            f"{i18n.state_label(self.state)} ・ "
            f"{emotion_label(self.emotion)}")

    def _on_snapshot(self, snap):
        chat_url = snap.get("chat_url")
        if chat_url and chat_url != self.cfg.get("chat", {}).get("last_url"):
            # Remember the chat currently open so チャット再起動 can
            # resume it after an accidental close. URL/title only,
            # stored locally in the config file.
            self.cfg.setdefault("chat", {})["last_url"] = chat_url
            self.cfg["chat"]["last_title"] = snap.get("chat_title") or ""
            core.save_json(CONFIG_PATH, self.cfg)
        new_state = snap.get("state", "idle")
        if new_state != getattr(self, "_last_logged_state", None):
            print(f"[yomuse-home] state: {self.state} -> {new_state} "
                  f"(source={snap.get('source')})")
            self._last_logged_state = new_state
        if new_state != self.state:
            self._state_since = time.time()
        self.state = new_state
        now = time.time()
        detected = snap.get("emotion")
        try:
            detected_at = int(snap.get("emotion_at") or 0)
        except (TypeError, ValueError):
            detected_at = 0
        if (detected and detected_at > self._last_emotion_at
                and self.cfg.get("emotion_detection", True)):
            # New detection: lock the face for 10s. Heartbeats carrying
            # the same detection must not extend the lock.
            self._last_emotion_at = detected_at
            self.chat_emotion_until = now + 10
            self._set_emotion(detected)
        elif now >= self.chat_emotion_until:
            if self.state == "thinking" and not core.emotion_image_paths(
                    self.cfg, "thinking"):
                self._set_emotion("focused")
            elif self.state == "idle":
                self._apply_line_emotion()
        self._update_status()
        self._refresh_face()

    def _refresh_face(self):
        if not hasattr(self, "face_canvas"):
            return
        self.face_canvas.configure(self.cfg)
        slot = self.emotion
        existing = []
        if self.state == "thinking":
            existing = core.emotion_image_paths(self.cfg, "thinking")
            if existing:
                slot = "thinking"
        if self.state != "speaking":
            self._speaking_slot = None
        if not existing and self.state == "speaking":
            # Speaking speaks with the current emotion's voice
            # (1.12): its speaking variant first, the common
            # speaking slot as fallback, then its normal images.
            key, paths = core.resolve_speaking_slot(
                self.cfg, self.emotion)
            self._speaking_slot = key if paths else None
            if paths:
                existing = paths
                slot = key
        if not existing:
            existing = core.emotion_image_paths(self.cfg, self.emotion)
        if not existing:
            existing = core.emotion_image_paths(self.cfg, "neutral")
            slot = "neutral"
        # Display form comes from the slot's setting; "auto" (the
        # default for slots without one) lets the canvas decide per
        # image — stills get the motion effects, animations play
        # as-is with the border colour cycle.
        self.face_canvas.form_mode = core.state_image_form(self.cfg, slot)
        if existing:
            # Keep the same picture until the emotion/state slot changes.
            if getattr(self, "_face_emotion", None) != slot or \
                    getattr(self, "_face_path", None) not in existing:
                first = getattr(self, "_face_path", None) is None
                self._face_emotion = slot
                speaking_face = (
                    self.state == "speaking"
                    and getattr(self, "_speaking_slot", None) is not None
                    and slot == self._speaking_slot)
                if speaking_face:
                    # Multi-image speaking slots re-pick at random,
                    # excluding the image shown last time the slot was
                    # active, so consecutive showings differ.
                    self._face_path = core.pick_state_image(
                        existing,
                        getattr(self, "_speaking_last_path", None))
                    self._speaking_last_path = self._face_path
                else:
                    self._face_path = random.choice(existing)
                slot_fade = False
                if speaking_face:
                    # Entering the speaking slot fades when the
                    # switch plays under the animation treatment —
                    # the slot's dedicated 500 ms crossfade, not
                    # the configured face-change transition (#22);
                    # only the still treatment (and the very first
                    # image) stays instant.
                    instant = first or core.state_slot_switch_instant(
                        self.face_canvas.form_mode, self._face_path)
                    slot_fade = not instant
                else:
                    instant = first or slot == "thinking" \
                        or self.state == "speaking"
                self.face_canvas.set_image(self._face_path,
                                           instant=instant,
                                           slot_fade=slot_fade)
            self._sync_speaking_still_timer()
            return
        icon = app_icon_path(self.cfg)
        if icon:
            self._face_emotion = slot
            self._face_path = icon
            self.face_canvas.set_image(icon, instant=True)
            return
        self._face_emotion = slot
        self._face_path = None
        initial = (self.cfg["avatar_name"][:1] or "?").upper()
        self.face_canvas.placeholder = (
            f"{initial}\n{image_slot_label(slot)}")
        self.face_canvas.set_image(None)

    def _on_face_cycle(self):
        """The speaking slot's animation completed one loop: advance
        to a randomly re-picked image (never the one just shown, when
        there is a choice). Other slots keep looping the same image,
        as before."""
        slot = getattr(self, "_speaking_slot", None)
        if self.state != "speaking" or not slot or \
                getattr(self, "_face_emotion", None) != slot:
            return
        existing = core.emotion_image_paths(self.cfg, slot)
        if len(existing) <= 1:
            return
        nxt = core.pick_state_image(existing, self._face_path)
        if nxt and nxt != self._face_path:
            self._face_path = nxt
            self._speaking_last_path = nxt
            # Re-picks fade between the two animations under the
            # animation treatment — the same dedicated slot
            # crossfade that covers same-image loop wraps (the
            # seam), never the configured face-change transition
            # (#22); the still treatment keeps the historical
            # instant swap.
            mode = core.state_slot_switch_mode(
                self.face_canvas.form_mode, nxt)
            self.face_canvas.set_image(
                nxt, instant=(mode == "instant"),
                slot_fade=(mode == "fade"))
        self._sync_speaking_still_timer()

    def _sync_speaking_still_timer(self):
        """Run the still-switch timer exactly while the speaking
        slot shows a still image (1.11).

        An animated image re-picks at its loop wrap via
        _on_face_cycle; a still has no loop, so this timer stands
        in.  The interval is drawn fresh on every call, so each
        still gets its own random 10–20 s.  Any other state — not
        speaking, another slot, an animation playing, or a single
        registered image — stops the timer."""
        timer = getattr(self, "_speaking_still_timer", None)
        if timer is None:
            return
        slot = getattr(self, "_speaking_slot", None)
        active = (
            self.state == "speaking"
            and bool(slot)
            and getattr(self, "_face_emotion", None) == slot
            and hasattr(self, "face_canvas")
            and getattr(self.face_canvas, "_movie", None) is None
            and len(core.emotion_image_paths(self.cfg, slot)) > 1)
        if active:
            timer.start(int(core.speaking_still_delay_s() * 1000))
        else:
            timer.stop()

    def _on_speaking_still_timer(self):
        """The still's drawn interval elapsed: re-pick exactly as
        a loop wrap would.  _on_face_cycle re-arms (or stops) the
        timer for whatever image comes next."""
        self._on_face_cycle()

    def _animate(self):
        """Speaking bob / wave bars / frame hue; Ken Burns motion is
        handled inside FaceCanvas."""
        import math
        t = time.time() - self._anim_start
        if hasattr(self, "face_canvas"):
            if self.state == "speaking" and \
                    not getattr(self.face_canvas, "animation_treatment",
                                False):
                phase = (t / 0.46) % 1.0
                wave = 0.5 - 0.5 * math.cos(phase * 2 * math.pi)
                self.face_canvas.bob_scale = 1.0 + 0.04 * wave
                self.face_canvas.bob_dy = -0.014 * wave
            else:
                # Ease the speaking bob out instead of snapping up to
                # 4% scale / 1.4% offset back in one 50ms frame when
                # speaking ends (often the same moment the face
                # changes), which read as a warp.
                canvas = self.face_canvas
                canvas.bob_scale = 1.0 + (canvas.bob_scale - 1.0) * 0.65
                canvas.bob_dy *= 0.65
                if abs(canvas.bob_scale - 1.0) < 0.0005:
                    canvas.bob_scale = 1.0
                    canvas.bob_dy = 0.0
            self.face_canvas.update()
        if hasattr(self, "wave"):
            self.wave.active = self.state == "speaking"
            self.wave.phase = t
            self.wave.update()
        if hasattr(self, "face_frame"):
            # Animation-side effect: while an animated image plays
            # under the animation treatment (any slot), the frame
            # border steps through clearly distinct colours, as it
            # does for the thinking/speaking states.  The steps are
            # discrete (about 1.25 s each, derived from the theme's
            # accent hues — core.frame_step_color): the old slow
            # 60-degree hue drift was imperceptible in practice.
            anim_fx = hasattr(self, "face_canvas") and \
                getattr(self.face_canvas, "animation_fx_active", False)
            palette = theme_palette(self.cfg)
            if self.state in ("thinking", "speaking") or anim_fx:
                border = core.frame_step_color(
                    palette["accent"], palette["accent2"], t)
            else:
                border = palette["accent"]
            if getattr(self, "_frame_border", None) != border:
                self._frame_border = border
                self.face_frame.setStyleSheet(
                    f"QFrame {{ border:3px solid {border};"
                    f" border-radius:30px;"
                    f" background:{palette['face_bg']}; }}")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_H and hasattr(self, "controls_bar"):
            self.controls_bar.setVisible(not self.controls_bar.isVisible())
        super().keyPressEvent(event)

    def _schedule_geometry_save(self):
        if not hasattr(self, "_geo_timer"):
            self._geo_timer = QTimer(self)
            self._geo_timer.setSingleShot(True)
            self._geo_timer.timeout.connect(self._save_geometry)
        self._geo_timer.start(800)

    def moveEvent(self, event):
        super().moveEvent(event)
        self._schedule_geometry_save()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh_face()
        self._schedule_geometry_save()

    # -- weather (Open-Meteo, ported from the original page)
    def _fetch_weather(self):
        cfg_w = self.cfg.get("weather", {})
        if not cfg_w.get("enabled", True):
            return
        if cfg_w.get("latitude") is None or cfg_w.get("longitude") is None:
            return  # place not set yet
        import threading

        def work():
            data = core.fetch_weather(cfg_w["latitude"],
                                      cfg_w["longitude"])
            if data:
                self.bridge.weather.emit(data)

        threading.Thread(target=work, daemon=True).start()

    def _on_weather(self, data):
        self.weather_data = data
        place = self.cfg.get("weather", {}).get("place_name", "")
        precip = tr("　降水 {percent}%", percent=round(data["precip"])) \
            if data.get("precip") is not None else ""
        if hasattr(self, "weather_label"):
            self.weather_label.setText(
                f"{place} {tr(data['text'])} {round(data['temp'])}°"
                f"（{round(data['low'])}〜{round(data['high'])}°）{precip}")

    def _on_chat_geometry(self, geo):
        if not self.cfg.get("chat", {}).get("remember_geometry", True):
            return
        if self.cfg["chat"].get("geometry") != geo:
            self.cfg["chat"]["geometry"] = geo
            core.save_json(CONFIG_PATH, self.cfg)
            print(f"[yomuse-home] chat geometry remembered: {geo}")

    # -- lines
    def _toggle_line_speak(self, on):
        self.cfg["lines_speak"] = bool(on)
        self.line_speak_btn.setText("🔊" if on else "🔇")
        core.save_json(CONFIG_PATH, self.cfg)
        if on:
            self._speak_line(self.line_label.text())

    def _speak_line(self, text):
        if not self.cfg.get("lines_speak") or not text:
            return
        if self.state in ("speaking", "thinking"):
            return  # chat voice wins
        voice = self.cfg.get("voice", {}).get("agent", {})
        if voice.get("engine") in (None, "none", "webspeech"):
            return
        play_voice_text(self, voice, text)

    def _refresh_line_delete_btn(self):
        btn = getattr(self, "line_delete_btn", None)
        if btn is None:
            return
        line = next((l for l in self.store.lines
                     if l["id"] == self._current_line_id), None)
        btn.setVisible(bool(line and not line["locked"]))

    def _delete_current_line(self):
        line = next((l for l in self.store.lines
                     if l["id"] == self._current_line_id), None)
        if not line or line["locked"]:
            return
        # Capture the displayed line now and hold auto-advance while
        # the modal confirmation runs its nested event loop, so the
        # card cannot change underneath the question.
        lid, text = line["id"], line["text"]
        timer = getattr(self, "line_timer", None)
        if timer is not None:
            timer.stop()
        try:
            answer = QMessageBox.question(
                self, tr("削除確認"),
                tr("「{line_text}」を削除しますか？", line_text=text))
        finally:
            if timer is not None:
                timer.start()
        if answer != QMessageBox.Yes or not self.store.delete(lid):
            return
        self.store.save()
        self._current_line_id = None
        self.next_line(allow_dynamic=False)

    def _restart_line_timer(self):
        # Every line change restarts the full display interval, no
        # matter who called next_line (timer, card click, editor
        # close, settings refresh) — otherwise a line shown by a
        # non-timer call could be replaced almost immediately by a
        # pending timer tick.
        timer = getattr(self, "line_timer", None)
        if timer is not None:
            timer.start(self._line_interval_ms())

    def next_line(self, allow_dynamic=True):
        self._line_count = getattr(self, "_line_count", 0) + 1
        # Mix a live weather line in every tenth message (1.11:
        # was every fourth — at the 30 s display interval the same
        # 30-minute weather data repeated about every 2 minutes,
        # which read as insistent; a tenth keeps each facet to one
        # or two showings per data refresh).
        if (allow_dynamic and self._line_count % 10 == 0
                and getattr(self, "weather_data", None)):
            place = self.cfg.get("weather", {}).get("place_name", "")
            if i18n.current_language() == "ja":
                dynamic = core.weather_lines(self.weather_data, place)
            else:
                data = self.weather_data
                dynamic = [tr(
                    "{place}: {condition}, {temp}°.",
                    place=place, condition=tr(data["text"]),
                    temp=round(data["temp"])), tr(
                    "Today: high {high}°, low {low}°.",
                    high=round(data["high"]), low=round(data["low"]))]
            if dynamic:
                self._current_line_id = None
                self._refresh_line_delete_btn()
                text = random.choice(dynamic)
                self.line_label.setText(text)
                self._speak_line(text)
                self._line_emotion = None
                if self.state != "speaking":
                    self._apply_line_emotion()
                self._restart_line_timer()
                return
        line = self.store.pick(core.line_context(
            weather=getattr(self, "weather_data", None),
            state=self.state,
            state_since=getattr(self, "_state_since", None),
            mode=core.lines_mode(self.cfg)))
        if not line:
            self._current_line_id = None
            self._refresh_line_delete_btn()
            self.line_label.setText(
                tr("（ひとことが未登録です）") if not self.store.lines
                else tr("（今の条件に合うひとことがありません）"))
            self._line_emotion = None
            if self.state != "speaking":
                self._apply_line_emotion()
            self._restart_line_timer()
            return
        self._current_line_id = line["id"]
        self._refresh_line_delete_btn()
        text = tr(line["text"]).replace("{name}", self.cfg["avatar_name"])
        self.line_label.setText(text)
        self._speak_line(text)
        # Hitokoto drives the face while idle; during conversation the
        # chat-detected emotion wins.
        emotion = line["emotion"]
        if emotion == "neutral":
            user_dict = core.load_user_dictionary()
            detected, _ = core.score_emotions(
                text, core.effective_dictionary(), macros={
                    "avatar": self.cfg.get("avatar_name", ""),
                    "user": user_dict.get("user_name", ""),
                }, settings=core.dictionary_match_setting(self.cfg),
                overrides=user_dict.get("overrides", {}))
            emotion = detected or "neutral"
        self._line_emotion = emotion if emotion != "neutral" else None
        if self.state != "speaking":
            self._apply_line_emotion()
        self._restart_line_timer()

    def _on_lines(self, report):
        # import itself happens in the server thread; here we only
        # update the UI (Qt widgets are main-thread only).
        if isinstance(report, dict):
            self.status_label.setText(tr(
                "ひとことを受信しました（追加 {count}件）",
                count=report.get("added", 0)))

    def open_trigger_words(self, emotion=None):
        """The shared trigger-word table, filtered to one emotion
        when opened from that emotion's right-click menu (1.12)."""
        TriggerWordsDialog(
            self, emotion_filter=emotion,
            match_settings=self.cfg.setdefault("dictionary_match", {}),
            on_match_change=lambda: core.save_json(
                CONFIG_PATH, self.cfg),
            file_dir_state=self.cfg,
            on_file_dir_change=lambda: core.save_json(
                CONFIG_PATH, self.cfg),
            avatar_name=self.cfg.get("avatar_name", "")).exec()

    def open_lines_editor(self):
        LinesEditor(self.store, self.cfg, self).exec()
        self.next_line()

    def refresh_from_settings(self):
        self.setWindowTitle(GADGET_NAME)
        geo = self.cfg.get("geometry")
        if geo:
            self.setGeometry(geo["x"], geo["y"], geo["w"], geo["h"])
        self.line_timer.setInterval(self._line_interval_ms())
        self.store.max_lines = core.lines_cap(self.cfg)
        # The receiver validates line emotions against the same
        # effective enabled set the prompts now carry.
        self.store.extra_enabled = bool(self.cfg.get("extra_enabled"))
        self.store.allowed_emotions = core.enabled_emotions(self.cfg)
        self._build_ui()  # reflect layout / emotion buttons / title
        self._face_path = None
        self._face_emotion = None
        self._refresh_face()
        self.next_line()
        self._refresh_face()

    def open_settings(self):
        SettingsDialog(self.cfg, self, self).exec()

    # -- update notice (one-liner card)
    @staticmethod
    def _version_tuple(text):
        parts = []
        for chunk in str(text or "").strip().lstrip("vV").split("."):
            digits = "".join(ch for ch in chunk if ch.isdigit())
            parts.append(int(digits) if digits else 0)
        return tuple(parts) or (0,)

    def _check_update(self):
        now = time.time()
        try:
            last = float(self.cfg.get("update_last_check", 0))
        except (TypeError, ValueError):
            last = 0
        if now - last < 20 * 60 * 60:
            return
        self.cfg["update_last_check"] = now
        core.save_json(CONFIG_PATH, self.cfg)

        def work():
            try:
                req = urllib.request.Request(
                    "https://api.github.com/repos/sitar-j/YoMuse"
                    "/releases/latest",
                    headers={"Accept": "application/vnd.github+json",
                             "User-Agent": f"YoMuse/{APP_VERSION}"})
                with urllib.request.urlopen(req, timeout=10) as res:
                    data = json.loads(res.read().decode("utf-8"))
                tag = str(data.get("tag_name") or "")
                url = str(data.get("html_url") or "")
                if (self._version_tuple(tag)
                        > self._version_tuple(APP_VERSION)
                        and url.startswith("https://github.com/")):
                    self.bridge.update_available.emit(
                        {"version": tag.lstrip("vV"), "url": url})
            except Exception:
                pass  # offline / rate limited: stay silent

        threading.Thread(target=work, daemon=True).start()

    def _on_update_available(self, info):
        if info.get("version") == self.cfg.get("update_dismissed_version"):
            return
        self._update_info = info
        self._refresh_update_row()

    def _refresh_update_row(self):
        row = getattr(self, "update_row", None)
        if row is None:
            return
        info = getattr(self, "_update_info", None)
        if info:
            self.update_btn.setText(tr(
                "YoMuse {version} が出てるよ（クリックで開く）",
                version=info["version"]))
            row.setVisible(True)
        else:
            row.setVisible(False)

    def _open_update(self):
        if self._update_info:
            webbrowser.open(self._update_info["url"])

    def _dismiss_update(self):
        if self._update_info:
            self.cfg["update_dismissed_version"] = \
                self._update_info["version"]
            core.save_json(CONFIG_PATH, self.cfg)
        self._update_info = None
        self._refresh_update_row()

    def _tick(self):
        now = time.localtime()
        self.clock_label.setText(
            time.strftime("%H:%M", now)
            + f'<span style="font-size:24px; color:#8b94b3;">'
              f'{now.tm_sec:02d}</span>')
        locale = QLocale(i18n.current_language())
        self.date_label.setText(
            core.format_date(self.cfg, now)
            + "  " + locale.dayName(now.tm_wday + 1, QLocale.LongFormat))
        if (self.chat_emotion_until
                and time.time() >= self.chat_emotion_until
                and self.state == "idle"):
            self.chat_emotion_until = 0
            self._apply_line_emotion()

    # -- simultaneous apps / chat window
    def launch_apps(self):
        for app in self.cfg.get("apps", []):
            if not app.get("enabled", True):
                continue
            path = os.path.expandvars(app.get("path", ""))
            if app.get("health_port") and _port_open(app["health_port"]):
                continue  # already running; not ours to close
            if not Path(path).exists():
                print(f"[yomuse-home] app not found: {app.get('name')} {path}")
                continue
            delay = app.get("delay", 0)
            if delay:
                QTimer.singleShot(delay * 1000,
                                  lambda a=app, p=path: self._launch_one(a, p))
            else:
                self._launch_one(app, path)

    def _launch_one(self, app, path):
        args = [path] + (app.get("args", "").split() if app.get("args") else [])
        kwargs = {}
        if app.get("minimized", True) and sys.platform == "win32":
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 7  # SW_SHOWMINNOACTIVE
            kwargs["startupinfo"] = startup
        try:
            # Keep child output out of our console (Electron apps are chatty).
            proc = subprocess.Popen(
                args, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kwargs)
            self.launched.append((app, proc))
        except Exception as e:
            print(f"[yomuse-home] failed to launch {app.get('name')}: {e}")
            return
        if app.get("minimized", True) and sys.platform == "win32":
            # The STARTUPINFO hint above is only a hint: some apps
            # (AivisSpeech) ignore it and present their window
            # anyway. Watch for the launched process's window and
            # minimize it once it appears.
            threading.Thread(
                target=_minimize_app_window,
                args=(proc.pid, app.get("name") or ""),
                daemon=True).start()

    def restart_chat(self):
        """Close the chat window this app opened and open a fresh one
        at the remembered geometry."""
        last_url = self.cfg.get("chat", {}).get("last_url") or None
        hwnd = self._resolve_chat_hwnd()
        if hwnd and sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)
            self._chat_hwnd = None
            QTimer.singleShot(
                800, lambda: self.launch_chat(force=True, url=last_url))
        else:
            self.launch_chat(force=True, url=last_url)

    def launch_chat(self, force=False, url=None):
        chat = self.cfg.get("chat", {})
        if not force and not chat.get("auto_open", True):
            return
        browser = _resolve_browser(chat)
        # The chat window always opens Muse's top page; a legacy
        # chat.url value in old configs is ignored.
        url = url or "https://muse.ai/"
        if browser:
            args = [browser, f"--app={url}"]
            geo = chat.get("geometry")
            if geo:
                args += [f"--window-position={geo['x']},{geo['y']}",
                         f"--window-size={geo['w']},{geo['h']}"]
            # Chromium ignores --window-position when the browser is
            # already running and mangles sizes across mixed-DPI
            # monitors, so snapshot existing windows first and force
            # the new chat window into place afterwards (Windows).
            before = _win32_window_handles() \
                if sys.platform == "win32" else set()
            try:
                subprocess.Popen(args)
            except Exception as e:
                print(f"[yomuse-home] chat launch failed: {e}")
            else:
                if sys.platform == "win32":
                    # Until this window is captured, the one-liner
                    # monitor launch defers (startup identity gate).
                    self._chat_capture_pending = True
                    self._chat_capture_deadline = (
                        time.time()
                        + core.MONITOR_LAUNCH_CHAT_TIMEOUT)
                    # Place at the remembered geometry, then keep
                    # watching so manual moves are remembered too.
                    # The one-liner monitor window is another Muse
                    # app window launched right after this one; keep
                    # the watcher from mistaking it for the chat
                    # window (by handle once known, by its title
                    # until then).
                    threading.Thread(
                        target=_watch_chat_window,
                        args=(before, geo, self.bridge),
                        kwargs={
                            "exclude": lambda: (
                                {self._lines_monitor_hwnd}
                                if getattr(self, "_lines_monitor_hwnd",
                                           None) else set()),
                            "avoid_title":
                                (self.cfg.get("lines_chat") or {})
                                .get("title") or "",
                        },
                        daemon=True).start()
                return
        # fallback: default browser
        import webbrowser
        webbrowser.open(url)

    def _on_chat_hwnd_captured(self, hwnd):
        """The chat watcher found the chat window: record the
        identity, lift the capture gate, and flush any one-liner
        monitor launch that was deferred behind the capture."""
        self._chat_hwnd = hwnd
        self._chat_capture_pending = False
        self._flush_deferred_monitor_launch()

    def _flush_deferred_monitor_launch(self):
        if not self._monitor_launch_deferred:
            self._monitor_defer_timer.stop()
            return
        if core.monitor_launch_decision(
                self._chat_capture_pending,
                self._chat_capture_deadline,
                time.time()) == "defer":
            return  # still waiting for the chat window
        self._monitor_launch_deferred = False
        self._monitor_defer_timer.stop()
        self._do_launch_lines_monitor()

    def launch_lines_monitor(self):
        """Open the registered one-liner chat as a minimized app
        window (ひとこと監視モニター), so new posts keep arriving
        without the user keeping a tab open. The app launches it
        itself, the same way as the main chat window (--app): the
        extension cannot create a true app window, nor keep one
        minimized on Windows. Explicit triggers (app startup, a
        registration, settings apply/save) launch at most once per
        registered URL per app session; there is no liveness
        monitoring, so a window the user closed stays closed until
        the next app start launches it again. Turning the setting
        off only stops future launches; it does not close a window
        already open. On app exit, though, the monitor window this
        app launched is closed together with the chat window while
        the monitor is enabled (see _close_exit_windows)."""
        if not core.lines_monitor_should_launch(
                self.cfg, self._lines_monitor_url):
            return
        # Startup identity gate: while the chat window launched
        # just before this one has not been captured yet, defer.
        # The two launches used to race — each watcher snapshotted
        # the window set before the other window existed, so the
        # monitor could be placed at the chat's geometry and vice
        # versa.  Serialising the launches makes the identities
        # deterministic: the chat watcher starts before the monitor
        # process exists, and the monitor's own pre-launch snapshot
        # already contains the captured chat window.  A deadline
        # (core.monitor_launch_decision) keeps a failed capture
        # from blocking the monitor forever.
        if core.monitor_launch_decision(
                self._chat_capture_pending,
                self._chat_capture_deadline,
                time.time()) == "defer":
            self._monitor_launch_deferred = True
            if not self._monitor_defer_timer.isActive():
                self._monitor_defer_timer.start()
            print("[yomuse-home] lines monitor launch deferred "
                  "until the chat window is captured")
            return
        self._do_launch_lines_monitor()

    def _do_launch_lines_monitor(self):
        chat = self.cfg.get("lines_chat") or {}
        url = chat.get("url") or ""
        browser = _resolve_browser(self.cfg.get("chat", {}))
        if not browser:
            # fallback: default browser (a plain tab, not minimized)
            import webbrowser
            webbrowser.open(url)
            self._lines_monitor_url = url
            self._lines_monitor_hwnd = None  # no handle is tracked
            return
        before = _win32_window_handles() \
            if sys.platform == "win32" else set()
        # The app's remembered rectangle (when one exists) goes to
        # Chromium as launch arguments as well as to the app-side
        # restore below (#23): a window opened at the remembered
        # size/position from the start leaves Chromium's own --app
        # placement nothing to fight over.
        restore_rect = core.normalize_monitor_geometry(
            self.cfg.get("lines_monitor_geometry"))
        try:
            subprocess.Popen([browser, f"--app={url}"]
                             + core.monitor_launch_args(restore_rect))
        except Exception as e:
            print(f"[yomuse-home] lines monitor launch failed: {e}")
            return
        self._lines_monitor_url = url
        # The previous window's handle belongs to a launch that is
        # being replaced; the minimizer below reports the new one.
        self._lines_monitor_hwnd = None
        if sys.platform == "win32":
            # Chromium may restore the window after launch; find
            # the new window and minimize it once it shows up. The
            # found handle is reported back so the window's identity
            # is tracked separately from the main chat window's.
            # The app's remembered rectangle (when one exists) is
            # restored first: Chromium's own --app placement loses
            # the size under this minimize/close cycle.
            threading.Thread(
                target=_minimize_new_window,
                args=(before,),
                kwargs={
                    "on_found": self.bridge.lines_monitor_hwnd.emit,
                    "exclude": lambda: (
                        {self._chat_hwnd}
                        if getattr(self, "_chat_hwnd", None) else set()),
                    "restore_rect": restore_rect,
                },
                daemon=True).start()

    def _capture_monitor_geometry(self):
        """Remember the monitor window's normal-state rectangle.

        GetWindowPlacement's rcNormalPosition reports the bounds
        the window returns to when restored, even while it is
        minimized, so capturing can happen any time the window
        exists and a minimized window cannot poison the value.
        Runs once at exit (from _close_exit_windows, before the
        window is closed), so a resize the user made while the
        window was up is what the next launch restores. The config
        is only rewritten when the rectangle actually changed
        (core.monitor_geometry_changed). Windows only; a no-op
        everywhere else."""
        if sys.platform != "win32":
            return
        hwnd = getattr(self, "_lines_monitor_hwnd", None)
        if not hwnd:
            return
        import ctypes
        from ctypes import wintypes

        class WINDOWPLACEMENT(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint),
                        ("flags", ctypes.c_uint),
                        ("showCmd", ctypes.c_uint),
                        ("ptMinPosition", wintypes.POINT),
                        ("ptMaxPosition", wintypes.POINT),
                        ("rcNormalPosition", wintypes.RECT)]

        user32 = ctypes.windll.user32
        if not user32.IsWindow(hwnd):
            return
        placement = WINDOWPLACEMENT()
        placement.length = ctypes.sizeof(WINDOWPLACEMENT)
        if not user32.GetWindowPlacement(hwnd,
                                         ctypes.byref(placement)):
            return
        rc = placement.rcNormalPosition
        current = {"x": rc.left, "y": rc.top,
                   "w": rc.right - rc.left, "h": rc.bottom - rc.top}
        if core.monitor_geometry_changed(
                self.cfg.get("lines_monitor_geometry"), current):
            self.cfg["lines_monitor_geometry"] = \
                core.normalize_monitor_geometry(current)
            core.save_json(CONFIG_PATH, self.cfg)

    def close_launched_apps(self):
        for app, proc in self.launched:
            if not app.get("close_on_exit"):
                continue
            if proc.poll() is not None:
                continue
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    def _find_chat_hwnd(self, exclude=None):
        # Fallback when the launch-time handle was not captured (e.g.
        # the browser reused an existing process): the Muse window
        # sitting at the remembered chat geometry. Handles in
        # `exclude` (e.g. the one-liner monitor window) never match.
        if sys.platform != "win32":
            return None
        geo = self.cfg.get("chat", {}).get("geometry") or {}
        if not geo:
            return None
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        for hwnd, title, cls in _win32_windows():
            if exclude and hwnd in exclude:
                continue
            if cls != "Chrome_WidgetWin_1" or "muse" not in title.lower():
                continue
            rect = wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                continue
            if (abs(rect.left - geo.get("x", 0)) <= 60
                    and abs(rect.top - geo.get("y", 0)) <= 60
                    and abs((rect.right - rect.left)
                            - geo.get("width", 0)) <= 80):
                return hwnd
        return None

    def _resolve_chat_hwnd(self):
        """The main chat window's handle, never the monitor window's.

        The launch-time capture can still collide with the one-liner
        monitor window (a second Muse app window); if the tracked
        handle turns out to be the monitor's, discard it and fall
        back to the geometry search with the monitor excluded."""
        monitor = getattr(self, "_lines_monitor_hwnd", None)
        hwnd = getattr(self, "_chat_hwnd", None)
        if hwnd and monitor and hwnd == monitor:
            hwnd = None
        if not hwnd:
            hwnd = self._find_chat_hwnd(
                exclude={monitor} if monitor else None)
        return hwnd

    def _close_exit_windows(self):
        """Close the app-opened browser windows that exit owns: the
        main chat window (when 「終了時にチャット窓も閉じる」 is
        on) and, while the monitor is enabled, the one-liner monitor
        window this app launched. The close set is decided by
        core.exit_window_close_set from the separately tracked
        handles; a window the user already closed is skipped."""
        if sys.platform != "win32":
            return
        # Last chance to remember the monitor window's size before
        # it is closed (it saves the config itself when changed).
        self._capture_monitor_geometry()
        import ctypes
        user32 = ctypes.windll.user32
        targets = core.exit_window_close_set(
            chat_hwnd=self._resolve_chat_hwnd(),
            monitor_hwnd=getattr(self, "_lines_monitor_hwnd", None),
            chat_close_enabled=self.cfg.get(
                "chat", {}).get("close_on_exit", True),
            monitor_enabled=bool(
                self.cfg.get("lines_monitor_enabled", False)),
            monitor_launched=bool(
                getattr(self, "_lines_monitor_url", None)))
        for role, hwnd in targets:
            if not user32.IsWindow(hwnd):
                continue  # the user already closed it; nothing to do
            if role == "monitor":
                # The monitor handle was captured at launch and is
                # never re-verified during the session, so by exit
                # Windows may have reused the number for an
                # unrelated window. Only close it when it is still
                # a Chromium window.
                cls = ctypes.create_unicode_buffer(256)
                if not user32.GetClassNameW(hwnd, cls, 256) \
                        or not cls.value.startswith(
                            "Chrome_WidgetWin"):
                    continue
            # WM_CLOSE: only the windows this app opened.
            user32.PostMessageW(hwnd, 0x0010, 0, 0)

    def quit_app(self):
        self._save_geometry()
        self._close_exit_windows()
        self.close_launched_apps()
        QApplication.quit()

    def closeEvent(self, event):
        self._save_geometry()
        if self.cfg.get("close_to_tray", True) and self.tray:
            event.ignore()
            self.hide()
        else:
            self._close_exit_windows()
            self.close_launched_apps()
            event.accept()


# ------------------------------------------------------------ win32 placement
def _resolve_browser(chat):
    """The configured chat browser, or the first auto-detected
    Chromium. Auto-detection lets windows open as independent app
    windows (--app) instead of tabs in an existing browser window.
    Returns "" when nothing usable is found."""
    browser = os.path.expandvars((chat or {}).get("browser_path", ""))
    if browser and Path(browser).exists():
        return browser
    candidates = [
        r"%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe",
        r"%ProgramFiles(x86)%\BraveSoftware\Brave-Browser\Application\brave.exe",
        r"%LocalAppData%\BraveSoftware\Brave-Browser\Application\brave.exe",
        r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
        r"%LocalAppData%\Google\Chrome\Application\chrome.exe",
        r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
        r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
        r"%LocalAppData%\Microsoft\Edge\Application\msedge.exe",
        "/usr/bin/brave-browser", "/usr/bin/google-chrome",
        "/usr/bin/chromium", "/usr/bin/chromium-browser",
    ]
    for cand in candidates:
        expanded = os.path.expandvars(cand)
        if Path(expanded).exists():
            return expanded
    return ""


def _win32_window_pids():
    """Visible top-level windows as (hwnd, pid) pairs."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _cb(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        if user32.GetWindowTextLengthW(hwnd) <= 0:
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        found.append((hwnd, pid.value))
        return True

    user32.EnumWindows(_cb, 0)
    return found


def _win32_descendant_pids(root_pid):
    """All descendant process ids of root_pid (Windows only).

    Uses a Toolhelp process snapshot. The parent ids it records are
    those from process creation, so children of a short-lived
    launcher are still found after the launcher itself has exited
    (its children keep reporting the original parent id)."""
    if sys.platform != "win32" or not root_pid:
        return set()
    import ctypes
    from ctypes import wintypes

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD),
                    ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", wintypes.LONG),
                    ("dwFlags", wintypes.DWORD),
                    ("szExeFile", wintypes.WCHAR * 260)]

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    snap = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)
    if not snap or snap == ctypes.c_void_p(-1).value:
        return set()
    parents = {}
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
    try:
        if kernel32.Process32FirstW(snap, ctypes.byref(entry)):
            while True:
                parents[entry.th32ProcessID] = entry.th32ParentProcessID
                if not kernel32.Process32NextW(snap,
                                               ctypes.byref(entry)):
                    break
    finally:
        kernel32.CloseHandle(snap)
    found = set()
    frontier = {root_pid}
    while frontier:
        nxt = {pid for pid, ppid in parents.items()
               if ppid in frontier and pid != root_pid
               and pid not in found}
        found |= nxt
        frontier = nxt
    return found


def _minimize_app_window(pid, name=""):
    """Minimize a just-launched companion app's window (Windows
    only; run in a thread).

    The STARTUPINFO hint in _launch_one is only a hint: some apps
    (AivisSpeech) ignore it and present their window anyway. Watch
    for a window owned by the launched process — or by a descendant
    it handed off to, as launcher stubs do — and minimize the
    largest such window once with SW_SHOWMINNOACTIVE (no focus
    steal). Identification is by process id (see
    core.minimize_target_windows), never by title, so YoMuse's own
    windows and the chat/monitor browser windows are never touched.
    Best effort: gives up quietly after about 15 seconds, and stops
    at the first successful minimize — a window the user restores
    afterwards is left alone."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    try:
        # Per-monitor DPI aware: coordinates are physical pixels.
        user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        pass

    def area(hwnd):
        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return 0
        return (rect.right - rect.left) * (rect.bottom - rect.top)

    def big_enough(hwnd):
        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return False
        return (rect.right - rect.left) >= 300 \
            and (rect.bottom - rect.top) >= 300

    label = name or f"pid {pid}"
    deadline = time.time() + 15
    while time.time() < deadline:
        children = _win32_descendant_pids(pid)
        candidates = [hwnd for hwnd in core.minimize_target_windows(
            _win32_window_pids(), pid, children) if big_enough(hwnd)]
        if candidates:
            hwnd = max(candidates, key=area)
            user32.ShowWindow(hwnd, 7)  # SW_SHOWMINNOACTIVE
            print(f"[yomuse-home] minimized {label} window")
            return
        time.sleep(0.5)
    print(f"[yomuse-home] {label} window not found; minimize skipped")


def _minimize_new_window(before, on_found=None,
                         exclude=None, restore_rect=None):
    """Minimize the browser window that appeared after the `before`
    handle snapshot (Windows only; run in a thread).

    Used for the one-liner monitor window. Which window that is
    cannot be told from its title — every Muse page shares the
    same title — so each visible window is judged by
    core.monitor_window_candidate_decision: a window that is new
    (not in the snapshot), is not the main chat window, is a
    Chromium window and is big enough counts once its page has
    loaded (title no longer its URL) and a short grace period has
    passed. Best effort: gives up quietly after about 15 seconds.
    The minimized window's handle is reported through on_found
    (if given); it is kept only so the app can close the window at
    exit and remember its size — never to monitor its liveness.

    `exclude` is an optional callable returning window handles to
    never mistake for the monitor window (the main chat window,
    once its handle is known); it is consulted on every scan.

    `restore_rect` ({x, y, w, h} or None) is the app's remembered
    normal-state rectangle for this window: when given, the found
    window is moved/sized to it (with retries — Chromium applies
    its own saved placement right after launch, like with the chat
    window) BEFORE being minimized, so the size the user chose is
    what comes back on every launch. The restore happens only
    here, at launch; the window is never moved again afterwards.
    A post-settle re-check (settle(), below) guards the case the
    retries cannot see: Chromium's own bounds landing after the
    minimize, which is what round-3 #23 turned out to be."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    try:
        # Per-monitor DPI aware: coordinates are physical pixels.
        user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        pass

    def place(hwnd):
        if not restore_rect:
            return
        end = time.time() + 2.0
        while True:
            user32.MoveWindow(hwnd, restore_rect["x"],
                              restore_rect["y"], restore_rect["w"],
                              restore_rect["h"], True)
            rect = wintypes.RECT()
            if user32.GetWindowRect(hwnd, ctypes.byref(rect)) \
                    and abs(rect.left - restore_rect["x"]) <= 8 \
                    and abs(rect.top - restore_rect["y"]) <= 8 \
                    and abs((rect.right - rect.left)
                            - restore_rect["w"]) <= 8 \
                    and abs((rect.bottom - rect.top)
                            - restore_rect["h"]) <= 8:
                return
            if time.time() >= end:
                return
            time.sleep(0.2)

    def settle(hwnd):
        """Re-assert the remembered rectangle once Chromium has
        settled (#23).  Chromium applies its own saved --app
        bounds during page load — after place()'s verify loop has
        finished and the window is already minimized — overwriting
        the normal position place() set; when the user later
        restores the window, it comes back at Chromium's size
        instead of the remembered one.  A few seconds after the
        minimize the placement is final: if rcNormalPosition has
        drifted from the remembered rectangle, rewrite just that
        field with SetWindowPlacement, the API that sets a
        minimized window's restore bounds without un-minimizing
        it.  The launch arguments (core.monitor_launch_args) make
        the drift unlikely; this is the second line of defence."""
        if not restore_rect:
            return

        def run():
            time.sleep(4.0)
            if not user32.IsWindow(hwnd):
                return

            class WINDOWPLACEMENT(ctypes.Structure):
                _fields_ = [("length", ctypes.c_uint),
                            ("flags", ctypes.c_uint),
                            ("showCmd", ctypes.c_uint),
                            ("ptMinPosition", wintypes.POINT),
                            ("ptMaxPosition", wintypes.POINT),
                            ("rcNormalPosition", wintypes.RECT)]

            placement = WINDOWPLACEMENT()
            placement.length = ctypes.sizeof(WINDOWPLACEMENT)
            if not user32.GetWindowPlacement(
                    hwnd, ctypes.byref(placement)):
                return
            rc = placement.rcNormalPosition
            current = {"x": rc.left, "y": rc.top,
                       "w": rc.right - rc.left,
                       "h": rc.bottom - rc.top}
            if not core.monitor_geometry_changed(restore_rect,
                                                 current):
                return
            placement.rcNormalPosition.left = restore_rect["x"]
            placement.rcNormalPosition.top = restore_rect["y"]
            placement.rcNormalPosition.right = \
                restore_rect["x"] + restore_rect["w"]
            placement.rcNormalPosition.bottom = \
                restore_rect["y"] + restore_rect["h"]
            user32.SetWindowPlacement(hwnd, ctypes.byref(placement))

        threading.Thread(target=run, daemon=True).start()

    deadline = time.time() + 15
    accept_after = deadline - 9  # grace: judge new windows from 6 s in
    while time.time() < deadline:
        excluded = exclude() if exclude else set()
        for cand, title, cls in _win32_windows():
            rect = wintypes.RECT()
            if user32.GetWindowRect(cand, ctypes.byref(rect)):
                width = rect.right - rect.left
                height = rect.bottom - rect.top
            else:
                width = height = 0
            if core.monitor_window_candidate_decision(
                    cand, title=title, class_name=cls,
                    width=width, height=height, before=before,
                    excluded=excluded, now=time.time(),
                    accept_after=accept_after) != "accept":
                continue  # rejected outright, or still loading /
                # still inside the grace period: a later scan may
                # accept it
            place(cand)
            user32.ShowWindow(cand, 7)  # SW_SHOWMINNOACTIVE
            settle(cand)
            if on_found:
                on_found(cand)
            return
        time.sleep(0.5)
    print("[yomuse-home] lines monitor window not found; "
          "minimize skipped")


def _win32_windows():
    """Visible top-level windows as (hwnd, title, class_name)."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _cb(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        found.append((hwnd, buf.value, cls.value))
        return True

    user32.EnumWindows(_cb, 0)
    return found


def _win32_window_handles():
    return {hwnd for hwnd, _title, _cls in _win32_windows()}


def _watch_chat_window(before, geo, bridge, exclude=None,
                       avoid_title=""):
    """Place the new chat window at geo, then remember manual moves.

    Chromium restores its saved size/position after launch and mixed
    DPI scaling shrinks the window, so measure and retry until the
    actual rect matches, like the earlier PowerShell launcher did.
    Afterwards poll the rect; when the user moves/resizes it and it
    settles, report the new geometry so it is saved for next launch.

    `exclude` is an optional callable returning window handles to
    never mistake for the chat window (the one-liner monitor window,
    once its handle is known); it is consulted on every scan because
    that handle may arrive while this watcher is still looking.
    A new window whose title contains `avoid_title` (the monitor
    chat's title) is likewise deprioritised to a last-resort
    fallback, so the back-to-back monitor launch cannot win the
    title heuristic race before its handle is known. A window
    whose title is still its URL (see
    core.window_title_is_transient) is never matched or avoided
    either: the URL passes the title heuristic but cannot contain
    `avoid_title`, so the still-loading monitor window would
    otherwise be captured here.
    """
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    try:
        # Per-monitor DPI aware: coordinates are physical pixels.
        user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        pass

    def rect_of(hwnd):
        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return None
        return (rect.left, rect.top,
                rect.right - rect.left, rect.bottom - rect.top)

    # Wait for the new browser window to appear.
    hwnd = None
    deadline = time.time() + 15
    while time.time() < deadline and hwnd is None:
        fallback = None
        avoided = None
        excluded = exclude() if exclude else set()
        for cand, title, cls in _win32_windows():
            if cand in before or cand in excluded \
                    or not cls.startswith("Chrome_WidgetWin"):
                continue
            rect = rect_of(cand)
            if not rect or rect[2] < 300 or rect[3] < 300:
                continue  # permission bubbles and other small fry
            if core.window_title_is_transient(title):
                # Still loading: the title is the URL, which passes
                # the "muse" heuristic yet can never contain
                # avoid_title — matching now could capture the
                # monitor window before its real title settles.
                # Last-resort fallback only; the title is re-read
                # on the next scan.
                fallback = fallback or cand
                continue
            if avoid_title and avoid_title in title:
                avoided = avoided or cand  # likely the monitor window
                continue
            low = title.lower()
            if any(k in low for k in ("muse", "lucy")) or tr("チャット") in title:
                hwnd = cand
                break
            fallback = fallback or cand
        if hwnd is None and time.time() > deadline - 9:
            # Title never matched; take the new window (a window we
            # avoided only as the very last resort).
            hwnd = fallback or avoided
        if hwnd is None:
            time.sleep(0.5)
    if hwnd is None:
        print("[yomuse-home] chat window not found; placement skipped")
        return
    bridge.chat_hwnd.emit(hwnd)

    if geo:
        x, y, w, h = geo["x"], geo["y"], geo["w"], geo["h"]
        for attempt in range(1, 9):
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.MoveWindow(hwnd, x, y, w, h, True)
            time.sleep(0.7)
            rect = rect_of(hwnd)
            print(f"[yomuse-home] chat placement try {attempt}: {rect} "
                  f"target=({x}, {y}, {w}, {h})")
            if rect and all(abs(a - b) <= 2
                            for a, b in zip(rect, (x, y, w, h))):
                print("[yomuse-home] chat window placed")
                break
        else:
            print("[yomuse-home] chat placement did not settle")

    # Remember where the user leaves it.
    last = rect_of(hwnd)
    pending = None
    while user32.IsWindow(hwnd):
        time.sleep(3)
        if user32.IsIconic(hwnd):
            continue
        rect = rect_of(hwnd)
        if not rect or rect[2] < 300 or rect[3] < 300:
            continue
        if rect == last:
            pending = None
            continue
        if rect == pending:
            last = rect
            pending = None
            bridge.chat_geometry.emit(
                {"x": rect[0], "y": rect[1], "w": rect[2], "h": rect[3]})
        else:
            pending = rect


def _poll_state_server(bridge, host, port):
    """Fallback when another state server already holds the port
    (e.g. the older lucy_server.py): mirror its /state."""
    import urllib.request
    last = None
    while True:
        try:
            with urllib.request.urlopen(
                    f"http://{host}:{port}/state", timeout=2) as res:
                snap = json.loads(res.read().decode("utf-8"))
            if snap.get("state") != last:
                last = snap.get("state")
                bridge.snapshot.emit(snap)
        except Exception:
            pass
        time.sleep(0.7)


def _port_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.3):
            return True
    except OSError:
        return False


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setQuitOnLastWindowClosed(False)
    # Single instance: a second copy would save settings to file while
    # the first copy's server keeps serving stale ones to the extension.
    lock = QLockFile(str(Path(QStandardPaths.writableLocation(
        QStandardPaths.TempLocation)) / "yomuse-home.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(
            None, APP_NAME,
            tr("YoMuseは既に起動しています。トレイのアイコンから開いてください。"))
        return 0
    cfg = core.load_config(CONFIG_PATH)
    i18n.set_language(cfg.get("language", "system"), QLocale.system().name())
    refresh_qt_translations()
    apply_app_theme(cfg)
    print(f"[yomuse-home] config: {CONFIG_PATH} "
          f"(exists={CONFIG_PATH.exists()}, "
          f"first_run_done={cfg.get('first_run_done')})")
    store = core.LinesStore(extra_enabled=cfg.get("extra_enabled", False),
                            max_lines=core.lines_cap(cfg),
                            allowed_emotions=core.enabled_emotions(cfg))
    hub = state_server.StateHub()
    try:
        hub.last_lines_at = float(cfg.get("lines_last_received_at"))
    except (TypeError, ValueError):
        hub.last_lines_at = None
    bridge = HubBridge()
    hub.listeners.append(bridge.snapshot.emit)

    def _import_lines(raw, source_hash=None):
        report = store.import_lines(raw, "merge", source_hash)
        store.save()
        cfg["lines_last_received_at"] = time.time()
        core.save_json(CONFIG_PATH, cfg)
        bridge.lines_received.emit(report)
        return report

    hub.lines_listener = _import_lines

    def _settings_provider():
        disk = core.load_json(CONFIG_PATH, {})
        disk_voice = disk.get("voice", {}) if isinstance(disk, dict) else {}
        if disk_voice.get("updated_at", 0) > \
                cfg.get("voice", {}).get("updated_at", 0):
            cfg["voice"] = disk_voice
        return {"voice": cfg.get("voice", {}),
                "avatar_sync": True,
                "extra_enabled": cfg.get("extra_enabled", False),
                "lines_sync": core.lines_sync_payload(cfg)}

    def _settings_listener(payload):
        incoming = payload.get("voice") or {}
        current = cfg.get("voice", {})
        if incoming.get("updated_at", 0) >= current.get("updated_at", 0):
            merged = json.loads(json.dumps(current))
            core._deep_merge(merged, incoming)
            cfg["voice"] = merged
            core.save_json(CONFIG_PATH, cfg)
            print("[yomuse-home] voice settings updated from extension")
        return cfg.get("voice", {})

    hub.settings_provider = _settings_provider
    hub.names_provider = lambda: {"avatar": cfg.get("avatar_name", "")}
    hub.match_provider = lambda: core.dictionary_match_setting(cfg)
    hub.settings_listener = _settings_listener
    core.ensure_image_folders(cfg.get("extra_enabled", False))
    host = cfg.get("host", "127.0.0.1")
    port = cfg.get("port", 8931)
    try:
        state_server.serve(hub, host, port)
        print(f"[yomuse-home] state server on http://{host}:{port}")
    except OSError as e:
        print(f"[yomuse-home] state server failed ({e}); "
              "another instance may be running - polling it instead")
        threading.Thread(target=_poll_state_server,
                         args=(bridge, host, port), daemon=True).start()
    window = AvatarWindow(cfg, store, hub, bridge)
    try:
        app.styleHints().colorSchemeChanged.connect(
            lambda _scheme: (apply_app_theme(cfg), window._build_ui())
            if cfg.get("appearance", {}).get("theme") == "system" else None)
    except Exception:
        pass
    # Qt's event loop swallows Ctrl+C; route SIGINT to a clean quit
    # and wake Python periodically so the handler actually runs.
    signal.signal(signal.SIGINT, lambda *_: window.quit_app())
    wake = QTimer()
    wake.timeout.connect(lambda: None)
    wake.start(200)
    window.show()
    window.launch_apps()
    if "--no-chat" not in argv:
        window.launch_chat()
        window.launch_lines_monitor()
    if not cfg.get("first_run_done") or "--wizard" in argv:
        if SetupWizard(cfg, hub, window, store=store).exec() != QDialog.Accepted:
            cfg["first_run_done"] = True
            core.save_json(CONFIG_PATH, cfg)
        window._build_ui()
        window.next_line()
        window._refresh_face()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
