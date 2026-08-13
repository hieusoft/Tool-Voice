"""Tool Voice — GUI PySide6. Bám thiết kế Stitch Piper Studio (4 màn)."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QFont, QFontDatabase, QMouseEvent
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

import speak

HERE = Path(__file__).resolve().parent
OUT = speak.OUT_DIR
SIDEBAR_W = 260

D = {
    "surface": "#0f1115",
    "inverse": "#191c20",
    "card": "#1b1d24",
    "cardLow": "#23262f",
    "container": "#2a2d37",
    "containerHi": "#333744",
    "containerHi2": "#3b3f4e",
    "onSurface": "#eff0f6",
    "onVariant": "#b9bcc9",
    "outline": "#3b3f4e",
    "outlineSoft": "#2e3135",
    "primary": "#c3c0ff",
    "primaryBtn": "#4f46e5",
    "primaryHover": "#5a55ea",
    "onPrimary": "#ffffff",
    "pillBg": "#2e2a8a",
    "pillFg": "#c3c0ff",
    "lav": "#c3c0ff",
    "footer": "#1b1d24",
    "ok": "#4ade80",
    "bad": "#f87171",
    "shadow": "rgba(0,0,0,0.35)",
}

NAV = (
    ("Văn bản", "\uE8A5"),
    ("Đọc SRT", "\uE190"),
    ("Hội thoại", "\uE8F2"),
    ("Thư viện", "\uE8F1"),
)


def _icon_font(size: int = 16) -> QFont:
    for name in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
        if name in QFontDatabase.families():
            f = QFont(name, size)
            f.setStyleStrategy(QFont.PreferAntialias)
            return f
    return QFont("Segoe UI Symbol", size)


class NavItem(QFrame):
    clicked = Signal()

    def __init__(self, label: str, glyph: str, parent=None):
        super().__init__(parent)
        self.label = label
        self.glyph = glyph
        self.active = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(44)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 12, 0)
        lay.setSpacing(10)
        self.accent = QFrame()
        self.accent.setFixedWidth(4)
        self.accent.setStyleSheet("background:transparent;border:none;")
        self.ico = QLabel(glyph)
        self.ico.setFont(_icon_font(16))
        self.ico.setFixedWidth(22)
        self.ico.setAlignment(Qt.AlignCenter)
        self.txt = QLabel(label)
        self.txt.setStyleSheet("background:transparent;border:none;")
        lay.addWidget(self.accent)
        lay.addSpacing(8)
        lay.addWidget(self.ico)
        lay.addWidget(self.txt, 1)

    def mousePressEvent(self, ev: QMouseEvent):
        if ev.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(ev)

    def set_active(self, on: bool, pal: dict):
        self.active = on
        if on:
            self.setStyleSheet(
                f"background:rgba(79,70,229,0.22); border:none; border-radius:0 8px 8px 0;"
            )
            self.accent.setStyleSheet(f"background:{pal['lav']};border:none;")
            self.ico.setStyleSheet(f"color:{pal['lav']};background:transparent;border:none;")
            self.txt.setStyleSheet(
                f"color:{pal['lav']};font-size:15px;font-weight:600;background:transparent;border:none;"
            )
        else:
            self.setStyleSheet("background:transparent; border:none; border-radius:0 8px 8px 0;")
            self.accent.setStyleSheet("background:transparent;border:none;")
            self.ico.setStyleSheet(f"color:{pal['containerHi2']};background:transparent;border:none;")
            self.txt.setStyleSheet(
                f"color:{pal['containerHi2']};font-size:15px;font-weight:400;background:transparent;border:none;"
            )


def _ss(p):
    return f"""
QMainWindow, QWidget#root {{ background: {p["surface"]}; }}
QWidget {{ color: {p["onSurface"]}; font-size: 14px; font-family: "Segoe UI", Inter; }}
QFrame#sidebar {{ background: {p["inverse"]}; }}
QFrame#footer {{ background: {p["footer"]}; border-top: 1px solid {p["outline"]}; }}
QFrame#libBar {{ background: transparent; }}

QLabel#brand {{ font-size: 28px; font-weight: 700; letter-spacing: -0.02em; color: {p["lav"]}; }}
QLabel#pageHead {{ font-size: 24px; font-weight: 600; letter-spacing: -0.01em; color: {p["onSurface"]}; }}
QLabel#pageSub {{ font-size: 14px; color: {p["onVariant"]}; }}
QLabel#cardTitle {{ font-size: 18px; font-weight: 600; color: {p["onSurface"]}; }}
QLabel#fieldLbl {{ font-size: 14px; color: {p["onVariant"]}; }}
QLabel#pillVal {{ font-size: 12px; font-weight: 600; letter-spacing: 0.05em; color: {p["primary"]}; }}
QLabel#muted {{ color: {p["onVariant"]}; }}
QLabel#ok {{ color: {p["ok"]}; font-weight: 600; font-size: 12px; }}
QLabel#bad {{ color: {p["bad"]}; font-weight: 600; font-size: 12px; }}
QLabel#voiceName {{ font-size: 16px; font-weight: 600; color: {p["onSurface"]}; }}
QLabel#voiceMeta {{ font-size: 13px; color: {p["onVariant"]}; }}
QLabel#codeHint {{ font-size: 13px; color: {p["primary"]}; }}

QPushButton#nav {{
    background: transparent; color: {p["containerHi2"]}; border: none;
    border-left: 4px solid transparent; border-radius: 0 8px 8px 0;
    padding: 10px 16px; font-size: 16px; text-align: left; }}
QPushButton#nav:hover {{ background: rgba(79,70,229,0.10); }}

QFrame#card {{
    background: {p["card"]}; border: 1px solid {p["outlineSoft"]};
    border-radius: 12px; }}
QFrame#cardSoft {{
    background: {p["cardLow"]}; border: 1px solid {p["outlineSoft"]};
    border-radius: 12px; }}
QFrame#voiceChip {{
    background: {p["cardLow"]}; border: 1px solid {p["outline"]};
    border-radius: 8px; }}
QFrame#libRow {{
    background: {p["card"]}; border: 1px solid {p["outlineSoft"]};
    border-radius: 12px; }}
QFrame#libRow:hover {{ border-color: {p["lav"]}; }}

QPushButton#primary {{
    background: {p["primary"]}; color: {p["onPrimary"]}; border: none;
    padding: 14px 24px; font-size: 16px; font-weight: 600; border-radius: 12px; }}
QPushButton#primary:hover {{ background: {p["primaryHover"]}; }}
QPushButton#primary:disabled {{ background: {p["containerHi"]}; color: {p["onVariant"]}; }}

QPushButton#pillBtn {{
    background: {p["primary"]}; color: {p["onPrimary"]}; border: none;
    padding: 12px 28px; font-size: 15px; font-weight: 600; border-radius: 22px; }}
QPushButton#pillBtn:hover {{ background: {p["primaryHover"]}; }}
QPushButton#pillBtn:disabled {{ background: {p["lav"]}; color: {p["primary"]}; }}

QPushButton#ghost {{
    background: transparent; color: {p["onVariant"]};
    border: none; padding: 8px 12px; font-weight: 600; letter-spacing: 0.04em; }}
QPushButton#ghost:hover {{ color: {p["primary"]}; background: {p["cardLow"]}; border-radius: 8px; }}
QPushButton#ghost:disabled {{ color: {p["onVariant"]}; }}

QPushButton#outlineP {{
    background: transparent; color: {p["primary"]};
    border: 1px solid {p["primary"]}; border-radius: 8px; padding: 8px 14px; font-weight: 500; }}
QPushButton#outlineP:hover {{ background: rgba(79,70,229,0.06); }}

QPushButton#iconBtn {{
    background: transparent; color: {p["onVariant"]}; border: none;
    border-radius: 9999px; padding: 6px; min-width: 36px; min-height: 36px; }}
QPushButton#iconBtn:hover {{ background: {p["containerHi"]}; color: {p["primary"]}; }}

QPushButton#playCircle {{
    background: {p["pillBg"]}; color: {p["primary"]}; border: none;
    border-radius: 22px; min-width: 44px; max-width: 44px; min-height: 44px; font-size: 16px; }}
QPushButton#playCircle:hover {{ background: {p["primaryBtn"]}; color: white; }}
QPushButton#playCircle:disabled {{ background: {p["pillBg"]}; color: {p["primary"]}; }}

QPushButton#pill {{
    background: {p["card"]}; color: {p["onSurface"]};
    border: 1px solid {p["outline"]}; border-radius: 16px; padding: 6px 16px;
    font-size: 12px; font-weight: 600; letter-spacing: 0.04em; }}
QPushButton#pill:hover {{ background: {p["containerHi"]}; }}
QPushButton#pill[active="true"] {{
    background: {p["primary"]}; color: {p["onPrimary"]}; border-color: {p["primary"]}; }}

QComboBox, QLineEdit {{
    background: {p["cardLow"]}; border: none; border-radius: 8px;
    padding: 10px 12px; selection-background-color: {p["primaryBtn"]}; color: {p["onSurface"]}; }}
QComboBox:focus, QLineEdit:focus {{ border: 2px solid {p["primary"]}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{
    image: none; border-left: 4px solid transparent; border-right: 4px solid transparent;
    border-top: 5px solid {p["onVariant"]}; margin-right: 8px; }}
QLineEdit#search {{
    background: {p["containerHi2"]}; border: none; border-radius: 20px; padding: 8px 16px; }}

QPlainTextEdit {{
    background: transparent; border: none; padding: 4px;
    font-size: 16px; selection-background-color: {p["primaryBtn"]}; color: {p["onSurface"]}; }}
QPlainTextEdit#castEdit {{
    background: {p["surface"]}; border: none; border-radius: 8px;
    padding: 12px; font-size: 13px; }}

QProgressBar {{ background: {p["containerHi2"]}; border: none; border-radius: 4px;
    height: 4px; color: transparent; }}
QProgressBar::chunk {{ background: {p["primary"]}; border-radius: 4px; }}

QSlider::groove:horizontal {{ height: 4px; background: {p["pillBg"]}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {p["primary"]}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    width: 16px; height: 16px; margin: -6px 0; border-radius: 8px;
    background: {p["primary"]}; border: 2px solid {p["card"]}; }}

QCheckBox {{ spacing: 0; }}
QCheckBox::indicator {{
    width: 18px; height: 18px; border-radius: 3px;
    border: 2px solid {p["outline"]}; background: transparent; }}
QCheckBox::indicator:checked {{
    background: {p["primary"]}; border-color: {p["primary"]}; }}

QScrollArea {{ border: none; background: {p["surface"]}; }}
QScrollArea > QWidget > QWidget {{ background: {p["surface"]}; }}
QScrollBar:vertical {{ background: {p["surface"]}; width: 10px; margin: 4px 0; }}
QScrollBar::handle:vertical {{ background: {p["outline"]}; border-radius: 4px; min-height: 24px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: {p["surface"]}; }}

QMessageBox, QMessageBox QWidget {{
    background: {p["card"]}; color: {p["onSurface"]}; }}
QMessageBox QLabel {{
    color: {p["onSurface"]}; background: transparent; font-size: 14px; }}
QMessageBox QPushButton {{
    background: {p["primary"]}; color: {p["onPrimary"]}; border: none;
    border-radius: 8px; padding: 8px 18px; min-width: 84px; font-weight: 600; }}
QMessageBox QPushButton:hover {{ background: {p["primaryHover"]}; }}
QFileDialog, QFileDialog QWidget {{
    background: {p["card"]}; color: {p["onSurface"]}; }}
QFileDialog QLabel, QFileDialog QTreeView, QFileDialog QListView {{
    color: {p["onSurface"]}; background: {p["card"]}; }}
"""


def _fmt_ms(ms: int) -> str:
    s = max(0, int(ms // 1000))
    return f"{s // 60}:{s % 60:02d}"


class SeekBar(QProgressBar):
    seeked = Signal(float)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton and self.width() > 0:
            x = ev.position().x() if hasattr(ev, "position") else ev.x()
            self.seeked.emit(max(0.0, min(1.0, x / self.width())))
        super().mousePressEvent(ev)


class Worker(QThread):
    progress = Signal(dict)
    finished_ok = Signal(str, int)
    failed = Signal(str)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            out = self.fn(*self.args, **self.kwargs, on_progress=self.progress.emit)
            self.finished_ok.emit(str(out), Path(out).stat().st_size)
        except SystemExit as e:
            self.failed.emit(str(e) or "Thiếu piper-tts")
        except Exception as e:
            self.failed.emit(str(e))


def _card(name: str = "card") -> tuple[QFrame, QVBoxLayout]:
    f = QFrame()
    f.setFrameShape(QFrame.NoFrame)
    f.setObjectName(name)
    lay = QVBoxLayout(f)
    lay.setContentsMargins(24, 20, 24, 20)
    lay.setSpacing(14)
    return f, lay


def _chip(text: str, fg: str, bg: str, radius: int = 8) -> QLabel:
    lb = QLabel(text)
    lb.setAlignment(Qt.AlignCenter)
    lb.setStyleSheet(
        f"background:{bg};color:{fg};font-size:11px;font-weight:600;"
        f"letter-spacing:0.05em;padding:4px 10px;border-radius:{radius}px;"
    )
    return lb


def _avatar(letter: str, ready: bool, pal: dict) -> QLabel:
    lb = QLabel(letter[:1].upper())
    lb.setFixedSize(40, 40)
    lb.setAlignment(Qt.AlignCenter)
    if ready:
        bg, fg = pal["pillBg"], pal["primary"]
    else:
        bg, fg = pal["containerHi"], pal["onVariant"]
    lb.setStyleSheet(
        f"background:{bg};color:{fg};border-radius:20px;font-size:16px;font-weight:600;"
    )
    return lb


class LibRow(QFrame):
    toggled = Signal(str, bool)

    def __init__(self, voice: dict, ready: bool, pal: dict, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)
        self.setObjectName("libRow")
        self.vid = voice["id"]
        self.ready = ready
        self.gender = voice.get("gender", "")
        self.lang = voice.get("lang", "vi")
        self.search_text = f"{voice['name']} {voice['id']} {self.gender} {self.lang}".lower()

        h = QHBoxLayout(self)
        h.setContentsMargins(16, 12, 16, 12)
        h.setSpacing(14)

        av = _avatar(voice["name"], ready, pal)
        h.addWidget(av)

        col = QVBoxLayout()
        col.setSpacing(2)
        name = QLabel(voice["name"])
        name.setObjectName("voiceName")
        if not ready:
            name.setStyleSheet("color: inherit; opacity: 0.7;")
        col.addWidget(name)
        g = {"male": "Nam", "female": "Nữ"}.get(self.gender, "")
        meta = QLabel("  ·  ".join(x for x in (voice["id"], g) if x))
        meta.setObjectName("voiceMeta")
        col.addWidget(meta)
        h.addLayout(col, 1)

        dot = QLabel("●" if ready else "○")
        dot.setStyleSheet(f"color:{pal['primary'] if ready else pal['outline']};font-size:12px;")
        h.addWidget(dot)

        self.chk = QCheckBox()
        self.chk.setCursor(Qt.PointingHandCursor)
        self.chk.toggled.connect(lambda on: self.toggled.emit(self.vid, on))
        h.addWidget(self.chk)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.chk.toggle()
        super().mousePressEvent(ev)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Tool Voice — TTS tiếng Việt")
        self.resize(1280, 800)
        self.setMinimumSize(960, 620)
        self.worker: Worker | None = None
        self.last_out: Path | None = None
        self._nav: list[NavItem] = []
        self._lib_selected: set[str] = set()
        self._lib_rows: list[LibRow] = []
        self._filter = "all"
        self._play_busy = False
        self.stack = QStackedWidget()
        self._build_ui()
        self._init_player()
        self._apply_theme()
        self._set_piper_badge()
        self.load_voices()

    def pal(self):
        return D

    def _apply_theme(self):
        QApplication.instance().setStyleSheet(_ss(self.pal()))
        for b in self._nav:
            self._refresh_nav(b)
        self._restyle_chrome()
        self._refresh_library()

    def _restyle_chrome(self):
        p = self.pal()
        self.lbl_brand_top.setStyleSheet(
            f"color:{p['primary']};font-size:16px;font-weight:700;"
        )
        self.lbl_status_pill.setStyleSheet(
            f"background:{p['container']};color:{p['onVariant']};font-size:13px;"
            f"padding:6px 14px;border-radius:9999px;"
        )
        self._set_piper_badge()

    def _build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._build_sidebar(outer)

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        self._build_topbar(col)
        self.stack.addWidget(self._build_text_tab())
        self.stack.addWidget(self._build_srt_tab())
        self.stack.addWidget(self._build_dialogue_tab())
        self.stack.addWidget(self._build_library_tab())
        col.addWidget(self.stack, 1)
        self._build_footer(col)
        outer.addLayout(col, 1)
        self.switch_page(0)

    def _build_sidebar(self, outer: QHBoxLayout):
        side = QFrame()
        side.setFrameShape(QFrame.NoFrame)
        side.setObjectName("sidebar")
        side.setFixedWidth(SIDEBAR_W)
        v = QVBoxLayout(side)
        v.setContentsMargins(0, 32, 0, 16)
        v.setSpacing(4)

        brand = QLabel("Tool Voice")
        brand.setObjectName("brand")
        brand.setContentsMargins(24, 0, 16, 20)
        v.addWidget(brand)

        for i, (label, glyph) in enumerate(NAV):
            item = NavItem(label, glyph)
            item.clicked.connect(lambda idx=i: self.switch_page(idx))
            v.addWidget(item)
            self._nav.append(item)
        v.addStretch(1)
        outer.addWidget(side)

    def _refresh_nav(self, item: NavItem):
        item.set_active(item.active, self.pal())

    def switch_page(self, idx: int):
        for i, item in enumerate(self._nav):
            item.set_active(i == idx, self.pal())
        self.stack.setCurrentIndex(idx)
        self.top_left.setCurrentIndex(0 if idx in (0, 2) else (1 if idx == 1 else 2))
        self.footer.setVisible(idx != 3)
        self.lib_bar.setVisible(idx == 3)
        self._sync_footer_mode(idx)

    def _sync_footer_mode(self, idx: int):
        dialogue = idx == 2
        has_audio = bool(self.last_out and self.last_out.is_file())
        self.time_wrap.setVisible(dialogue or has_audio)
        self.btn_play.setVisible(not dialogue)
        self.btn_play_circle.setVisible(dialogue)
        self.lbl_ready.setVisible(True)

    def _build_topbar(self, col: QVBoxLayout):
        bar = QFrame()
        bar.setFixedHeight(64)
        h = QHBoxLayout(bar)
        h.setContentsMargins(24, 0, 24, 0)
        h.setSpacing(10)

        self.top_left = QStackedWidget()
        self.top_left.setFixedHeight(40)

        w0 = QWidget()
        r0 = QHBoxLayout(w0)
        r0.setContentsMargins(0, 0, 0, 0)
        self.lbl_brand_top = QLabel("Tool Voice")
        r0.addWidget(self.lbl_brand_top)
        r0.addStretch(1)
        self.top_left.addWidget(w0)

        w1 = QWidget()
        r1 = QHBoxLayout(w1)
        r1.setContentsMargins(0, 0, 0, 0)
        self.lbl_status_pill = QLabel("Trạng thái hệ thống: Ổn định")
        r1.addWidget(self.lbl_status_pill)
        r1.addStretch(1)
        self.top_left.addWidget(w1)

        w2 = QWidget()
        r2 = QHBoxLayout(w2)
        r2.setContentsMargins(0, 0, 0, 0)
        r2.addStretch(1)
        self.top_left.addWidget(w2)

        h.addWidget(self.top_left, 1)

        self.btn_piper = QPushButton()
        self.btn_piper.setCursor(Qt.PointingHandCursor)
        h.addWidget(self.btn_piper)
        col.addWidget(bar)

    def _build_footer(self, col: QVBoxLayout):
        wrap = QWidget()
        wv = QVBoxLayout(wrap)
        wv.setContentsMargins(0, 0, 0, 0)
        wv.setSpacing(0)

        self.footer = QFrame()
        self.footer.setObjectName("footer")
        self.footer.setFixedHeight(80)
        h = QHBoxLayout(self.footer)
        h.setContentsMargins(48, 12, 48, 12)
        h.setSpacing(16)

        left = QHBoxLayout()
        left.setSpacing(12)
        self.lbl_ready = QPushButton("●  Sẵn sàng")
        self.lbl_ready.setObjectName("ghost")
        self.lbl_ready.setCursor(Qt.ArrowCursor)
        left.addWidget(self.lbl_ready)
        self.lbl_status = QLabel("")
        self.lbl_status.setObjectName("muted")
        left.addWidget(self.lbl_status)
        h.addLayout(left, 1)

        self.time_wrap = QWidget()
        tw = QHBoxLayout(self.time_wrap)
        tw.setContentsMargins(0, 0, 0, 0)
        tw.setSpacing(10)
        self.lbl_t0 = QLabel("0:00")
        self.lbl_t0.setObjectName("muted")
        tw.addWidget(self.lbl_t0)
        self.progress = SeekBar()
        self.progress.setMaximum(100)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        self.progress.setMinimumWidth(180)
        self.progress.setCursor(Qt.PointingHandCursor)
        self.progress.seeked.connect(self._seek_play)
        tw.addWidget(self.progress, 1)
        self.lbl_t1 = QLabel("0:00")
        self.lbl_t1.setObjectName("muted")
        tw.addWidget(self.lbl_t1)
        self.time_wrap.setVisible(False)
        h.addWidget(self.time_wrap, 2)

        mid = QHBoxLayout()
        self.btn_play = QPushButton("▶  Nghe")
        self.btn_play.setObjectName("pillBtn")
        self.btn_play.setDisabled(True)
        self.btn_play.clicked.connect(self.toggle_play)
        mid.addWidget(self.btn_play)
        h.addLayout(mid)

        right = QHBoxLayout()
        btn_open = QPushButton("Mở thư mục")
        btn_open.setObjectName("ghost")
        btn_open.clicked.connect(self.open_outdir)
        right.addWidget(btn_open)
        self.btn_play_circle = QPushButton("▶")
        self.btn_play_circle.setObjectName("playCircle")
        self.btn_play_circle.setFixedSize(44, 44)
        self.btn_play_circle.setDisabled(True)
        self.btn_play_circle.clicked.connect(self.toggle_play)
        self.btn_play_circle.setVisible(False)
        right.addWidget(self.btn_play_circle)
        h.addLayout(right, 1)

        wv.addWidget(self.footer)

        self.lib_bar = QFrame()
        self.lib_bar.setObjectName("libBar")
        self.lib_bar.setFixedHeight(80)
        self.lib_bar.setVisible(False)
        lb = QHBoxLayout(self.lib_bar)
        lb.setContentsMargins(0, 8, 0, 20)
        lb.addStretch(1)
        inner = QFrame()
        inner.setObjectName("card")
        ih = QHBoxLayout(inner)
        ih.setContentsMargins(18, 10, 12, 10)
        ih.setSpacing(14)
        self.lbl_sel = QLabel("0 giọng đã chọn")
        self.lbl_sel.setStyleSheet("font-weight:600;")
        ih.addWidget(self.lbl_sel)
        self.btn_dl = QPushButton("Tải về máy")
        self.btn_dl.setObjectName("pillBtn")
        self.btn_dl.clicked.connect(self.download_selected)
        ih.addWidget(self.btn_dl)
        lb.addWidget(inner)
        lb.addStretch(1)
        wv.addWidget(self.lib_bar)

        col.addWidget(wrap)

    def _speed_block(self, parent_lay, attr_slider: str, attr_val: str):
        row = QHBoxLayout()
        lab = QLabel("Tốc độ")
        lab.setObjectName("fieldLbl")
        row.addWidget(lab)
        row.addStretch(1)
        val = QLabel("1.0x")
        val.setObjectName("pillVal")
        setattr(self, attr_val, val)
        row.addWidget(val)
        parent_lay.addLayout(row)
        sl = QSlider(Qt.Horizontal)
        setattr(self, attr_slider, sl)
        parent_lay.addWidget(sl)

    def _pitch_block(self, parent_lay, attr_slider: str, attr_val: str):
        row = QHBoxLayout()
        lab = QLabel("Cao độ")
        lab.setObjectName("fieldLbl")
        row.addWidget(lab)
        row.addStretch(1)
        val = QLabel("0")
        val.setObjectName("pillVal")
        setattr(self, attr_val, val)
        row.addWidget(val)
        parent_lay.addLayout(row)
        sl = QSlider(Qt.Horizontal)
        sl.setRange(-10, 10)
        sl.setValue(0)
        sl.valueChanged.connect(lambda v, lb=val: lb.setText(str(v)))
        setattr(self, attr_slider, sl)
        parent_lay.addWidget(sl)

    def _build_text_tab(self):
        w = QWidget()
        page = QHBoxLayout(w)
        page.setContentsMargins(32, 8, 32, 24)
        page.setSpacing(24)

        card, cl = _card()
        head = QHBoxLayout()
        title = QLabel("Cấu hình giọng")
        title.setObjectName("cardTitle")
        head.addWidget(title)
        head.addStretch(1)
        self.chip_vi = _chip("TIẾNG VIỆT", D["pillFg"], D["pillBg"], 4)
        head.addWidget(self.chip_vi)
        cl.addLayout(head)

        fl = QLabel("Giọng đọc")
        fl.setObjectName("fieldLbl")
        cl.addWidget(fl)
        self.vc_combo_text = QComboBox()
        cl.addWidget(self.vc_combo_text)
        self._speed_block(cl, "vc_speed_text", "vc_val_text")
        cl.addStretch(1)
        page.addWidget(card, 4)

        right = QVBoxLayout()
        right.setSpacing(16)
        box, bl = _card()
        self.edit_text = QPlainTextEdit()
        self.edit_text.setPlaceholderText("Nhập văn bản cần chuyển thành giọng nói tại đây...")
        self.edit_text.setMinimumHeight(280)
        bl.addWidget(self.edit_text, 1)
        right.addWidget(box, 1)
        self.btn_text = QPushButton("  Tạo tiếng nói")
        self.btn_text.setObjectName("primary")
        self.btn_text.clicked.connect(lambda: self.generate(0))
        right.addWidget(self.btn_text)
        page.addLayout(right, 8)
        return w

    def _build_srt_tab(self):
        w = QWidget()
        page = QVBoxLayout(w)
        page.setContentsMargins(32, 8, 32, 24)
        page.setSpacing(20)

        hd = QVBoxLayout()
        hd.setSpacing(4)
        h1 = QLabel("Đọc SRT")
        h1.setObjectName("pageHead")
        hd.addWidget(h1)
        sub = QLabel("Cấu hình giọng đọc và ghép nối tệp phụ đề SRT.")
        sub.setObjectName("pageSub")
        hd.addWidget(sub)
        page.addLayout(hd)

        row = QHBoxLayout()
        row.setSpacing(24)

        card, cl = _card()
        th = QHBoxLayout()
        t = QLabel("Cấu hình giọng")
        t.setObjectName("cardTitle")
        th.addWidget(t)
        th.addStretch(1)
        cl.addLayout(th)

        chip = QFrame()
        chip.setObjectName("voiceChip")
        ch = QVBoxLayout(chip)
        ch.setContentsMargins(14, 12, 14, 12)
        ch.setSpacing(10)
        top = QHBoxLayout()
        self.srt_avatar = _avatar("?", True, self.pal())
        top.addWidget(self.srt_avatar)
        nm = QVBoxLayout()
        nm.setSpacing(2)
        self.srt_name = QLabel("—")
        self.srt_name.setObjectName("voiceName")
        self.srt_sub = QLabel("Chọn giọng đọc")
        self.srt_sub.setObjectName("voiceMeta")
        nm.addWidget(self.srt_name)
        nm.addWidget(self.srt_sub)
        top.addLayout(nm, 1)
        ch.addLayout(top)
        badges = QHBoxLayout()
        self.srt_lang = _chip("Tiếng Việt", D["onVariant"], D["card"], 4)
        self.srt_gender = _chip("—", D["onVariant"], D["card"], 4)
        badges.addWidget(self.srt_lang)
        badges.addWidget(self.srt_gender)
        badges.addStretch(1)
        ch.addLayout(badges)
        cl.addWidget(chip)

        self.vc_combo_srt = QComboBox()
        self.vc_combo_srt.currentIndexChanged.connect(self._sync_srt_profile)
        cl.addWidget(self.vc_combo_srt)
        self._speed_block(cl, "vc_speed_srt", "vc_val_srt")
        self._pitch_block(cl, "vc_pitch_srt", "vc_pitch_val_srt")
        cl.addStretch(1)
        row.addWidget(card, 4)

        right = QVBoxLayout()
        right.setSpacing(16)
        box, bl = _card()
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)
        bar = QHBoxLayout()
        bar.setContentsMargins(16, 12, 16, 12)
        btn_pick = QPushButton("Chọn file .srt...")
        btn_pick.setObjectName("outlineP")
        btn_pick.clicked.connect(self.pick_srt)
        bar.addWidget(btn_pick)
        bar.addStretch(1)
        btn_clear = QPushButton("✕")
        btn_clear.setObjectName("iconBtn")
        btn_clear.setToolTip("Xóa")
        btn_clear.clicked.connect(lambda: self.edit_srt.clear())
        bar.addWidget(btn_clear)
        bl.addLayout(bar)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background:{D['outline']};")
        bl.addWidget(line)
        pad = QVBoxLayout()
        pad.setContentsMargins(20, 12, 20, 16)
        self.edit_srt = QPlainTextEdit()
        self.edit_srt.setPlaceholderText(
            "1\n00:00:00,000 → 00:00:05,000\nDán nội dung SRT của bạn vào đây..."
        )
        self.edit_srt.setMinimumHeight(320)
        pad.addWidget(self.edit_srt)
        bl.addLayout(pad, 1)
        right.addWidget(box, 1)

        btn_srt = QPushButton("  Ghép theo thời gian")
        btn_srt.setObjectName("pillBtn")
        btn_srt.clicked.connect(lambda: self.generate(1))
        self.btn_srt = btn_srt
        right.addWidget(btn_srt, 0, Qt.AlignRight)
        row.addLayout(right, 8)
        page.addLayout(row, 1)
        return w

    def _build_dialogue_tab(self):
        w = QWidget()
        page = QVBoxLayout(w)
        page.setContentsMargins(32, 8, 32, 24)
        page.setSpacing(16)

        hd = QVBoxLayout()
        hd.setSpacing(4)
        h1 = QLabel("Tạo kịch bản đa giọng")
        h1.setObjectName("pageHead")
        hd.addWidget(h1)
        sub = QLabel("Gán giọng nói riêng biệt cho từng nhân vật trong đoạn hội thoại.")
        sub.setObjectName("pageSub")
        hd.addWidget(sub)
        page.addLayout(hd)

        cfg, cfgl = _card()
        ht = QHBoxLayout()
        vt = QLabel("Cấu hình giọng nền (Mặc định)")
        vt.setObjectName("cardTitle")
        ht.addWidget(vt)
        ht.addStretch(1)
        ht.addWidget(_chip("Tiếng Việt", D["pillFg"], D["pillBg"], 999))
        ht.addWidget(_chip("Tự động", D["onVariant"], D["containerHi"], 999))
        cfgl.addLayout(ht)
        self.vc_combo_dial = QComboBox()
        cfgl.addWidget(self.vc_combo_dial)
        sliders = QHBoxLayout()
        sliders.setSpacing(24)
        left_s = QVBoxLayout()
        self._speed_block(left_s, "vc_speed_dial", "vc_val_dial")
        sliders.addLayout(left_s)
        right_s = QVBoxLayout()
        self._pitch_block(right_s, "vc_pitch_dial", "vc_pitch_val_dial")
        sliders.addLayout(right_s)
        cfgl.addLayout(sliders)
        page.addWidget(cfg)

        row = QHBoxLayout()
        row.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(16)
        sc, slc = _card("cardSoft")
        n = QLabel("Cú pháp")
        n.setObjectName("cardTitle")
        slc.addWidget(n)
        code = QLabel("Tên nhân vật: Lời thoại của nhân vật đó.")
        code.setWordWrap(True)
        code.setMinimumHeight(40)
        code.setContentsMargins(12, 10, 12, 10)
        code.setStyleSheet(
            f"background:{D['cardLow']};border:1px dashed {D['outline']};border-radius:8px;"
            f"color:{D['primary']};font-size:13px;"
        )
        slc.addWidget(code)
        hint = QLabel("Mỗi câu thoại trên một dòng. Hệ thống tự động phân tách theo dấu hai chấm.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        slc.addWidget(hint)
        left.addWidget(sc)

        cc, ccl = _card()
        n2 = QLabel("Định nghĩa giọng")
        n2.setObjectName("cardTitle")
        ccl.addWidget(n2)
        hint2 = QLabel("Gán tên nhân vật với mã giọng (ví dụ: adam1, ngoc_huyen). Viết mỗi gán trên một dòng.")
        hint2.setObjectName("muted")
        hint2.setWordWrap(True)
        ccl.addWidget(hint2)
        self.edit_cast = QPlainTextEdit()
        self.edit_cast.setObjectName("castEdit")
        self.edit_cast.setPlaceholderText("Nam=adam1\nNgọc Huyền=ngoc_huyen\nNgười dẫn=hoai_my")
        self.edit_cast.setFixedHeight(110)
        ccl.addWidget(self.edit_cast)
        left.addWidget(cc, 1)

        right = QVBoxLayout()
        sc2, sl2 = _card()
        sl2.setContentsMargins(0, 0, 0, 0)
        sl2.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(20, 14, 16, 14)
        n3 = QLabel("Nội dung kịch bản")
        n3.setObjectName("cardTitle")
        head.addWidget(n3)
        head.addStretch(1)
        btn_copy = QPushButton("Sao chép")
        btn_copy.setObjectName("ghost")
        btn_copy.clicked.connect(self._copy_script)
        head.addWidget(btn_copy)
        sl2.addLayout(head)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background:{D['outline']};")
        sl2.addWidget(line)
        pad = QVBoxLayout()
        pad.setContentsMargins(20, 12, 20, 16)
        self.edit_dialogue = QPlainTextEdit()
        self.edit_dialogue.setPlainText(
            "Nam: Chào Ngọc Huyền, dự án lần này tiến độ thế nào rồi?\n"
            "Ngọc Huyền: Dạ anh, mọi thứ đang theo đúng kế hoạch. Tối nay em sẽ gửi báo cáo chi tiết.\n"
            "Nam: Tuyệt vời, cố gắng hoàn thành sớm nhé."
        )
        pad.addWidget(self.edit_dialogue)
        sl2.addLayout(pad, 1)
        right.addWidget(sc2, 1)

        row.addLayout(left, 4)
        row.addLayout(right, 8)
        page.addLayout(row, 1)

        self.btn_dial = QPushButton("  Dựng hội thoại")
        self.btn_dial.setObjectName("pillBtn")
        self.btn_dial.clicked.connect(lambda: self.generate(2))
        page.addWidget(self.btn_dial, 0, Qt.AlignRight)
        return w

    def _build_library_tab(self):
        w = QWidget()
        page = QVBoxLayout(w)
        page.setContentsMargins(32, 8, 32, 8)
        page.setSpacing(14)

        top = QHBoxLayout()
        h1 = QLabel("Thư viện giọng nói")
        h1.setObjectName("pageHead")
        top.addWidget(h1)
        top.addStretch(1)
        self.lib_search = QLineEdit()
        self.lib_search.setObjectName("search")
        self.lib_search.setPlaceholderText("Tìm kiếm giọng nói...")
        self.lib_search.setClearButtonEnabled(True)
        self.lib_search.setFixedWidth(280)
        self.lib_search.setFixedHeight(36)
        self.lib_search.textChanged.connect(self._filter_library)
        top.addWidget(self.lib_search)
        page.addLayout(top)
        self._filter = "all"

        flt = QHBoxLayout()
        flt.setSpacing(8)
        self._filters = []
        for key, lbl in (
            ("all", "Tất cả"),
            ("vi", "Tiếng Việt"),
            ("male", "Nam"),
            ("female", "Nữ"),
            ("pending", "Chưa tải"),
        ):
            b = QPushButton(lbl)
            b.setObjectName("pill")
            b.setProperty("active", "true" if key == "all" else "false")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self._set_filter(k))
            flt.addWidget(b)
            self._filters.append((key, b))
        flt.addStretch(1)
        page.addLayout(flt)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.viewport().setAutoFillBackground(False)
        self.lib_host = QWidget()
        self.lib_host.setAutoFillBackground(False)
        self.lib_lay = QVBoxLayout(self.lib_host)
        self.lib_lay.setContentsMargins(0, 0, 8, 8)
        self.lib_lay.setSpacing(8)
        self.lib_lay.addStretch(1)
        scroll.setWidget(self.lib_host)
        page.addWidget(scroll, 1)
        self._set_filter("all")
        return w

    def _copy_script(self):
        QApplication.clipboard().setText(self.edit_dialogue.toPlainText())
        self.lbl_status.setText("Đã sao chép kịch bản.")

    def _setup_slider(self, s: QSlider, label: QLabel):
        s.setRange(50, 200)
        s.setValue(100)
        s.valueChanged.connect(lambda v: label.setText(f"{v / 100:.1f}x"))

    def _voice_rows(self):
        return speak.load_catalog()["voices"]

    def _combos(self):
        return (self.vc_combo_text, self.vc_combo_srt, self.vc_combo_dial)

    def load_voices(self):
        rows = self._voice_rows()
        cat = speak.load_catalog()
        for cb in self._combos():
            cb.blockSignals(True)
            cb.clear()
            for v in rows:
                g = {"male": "Nam", "female": "Nữ"}.get(v.get("gender"), "")
                cb.addItem(f"{v['name']}" + (f"  ({g})" if g else ""), v["id"])
            idx = cb.findData(cat.get("default", ""))
            if idx >= 0:
                cb.setCurrentIndex(idx)
            cb.blockSignals(False)
        for s, lb in (
            (self.vc_speed_text, self.vc_val_text),
            (self.vc_speed_srt, self.vc_val_srt),
            (self.vc_speed_dial, self.vc_val_dial),
        ):
            self._setup_slider(s, lb)
        self._sync_srt_profile()
        self._refresh_library()

    def _voice_by_id(self, vid: str) -> dict:
        for v in self._voice_rows():
            if v["id"] == vid:
                return v
        return {"id": vid or "", "name": vid or "—", "gender": "", "lang": "vi"}

    def _sync_srt_profile(self):
        vid = self.vc_combo_srt.currentData() or ""
        v = self._voice_by_id(vid)
        ready = bool(vid) and speak.is_ready(vid)
        p = self.pal()
        self.srt_name.setText(v["name"])
        self.srt_sub.setText("Sẵn sàng" if ready else "Cần tải model")
        g = {"male": "Nam", "female": "Nữ"}.get(v.get("gender"), "—")
        lang = "Tiếng Việt" if (v.get("lang") or "vi").startswith("vi") else "English"
        self.srt_lang.setText(lang)
        self.srt_gender.setText(g)
        letter = (v["name"] or "?")[:1].upper()
        bg = p["pillBg"] if ready else p["containerHi"]
        fg = p["primary"] if ready else p["onVariant"]
        self.srt_avatar.setText(letter)
        self.srt_avatar.setStyleSheet(
            f"background:{bg};color:{fg};border-radius:20px;font-size:16px;font-weight:600;"
        )

    def _refresh_library(self):
        while self.lib_lay.count():
            item = self.lib_lay.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self._lib_rows = []
        p = self.pal()
        n = 0
        for v in self._voice_rows():
            ready = speak.is_ready(v["id"])
            row = LibRow(v, ready, p)
            row.toggled.connect(self._on_lib_toggle)
            if v["id"] in self._lib_selected:
                row.chk.setChecked(True)
            self.lib_lay.addWidget(row)
            self._lib_rows.append(row)
            n += 1
        self.lib_lay.addStretch(1)
        self._apply_list_filter()
        self._update_sel_label()
        if self.stack.currentIndex() != 3:
            self.lbl_status.setText(f"Thư viện: {n} giọng.")

    def _on_lib_toggle(self, vid: str, on: bool):
        if on:
            self._lib_selected.add(vid)
        else:
            self._lib_selected.discard(vid)
        self._update_sel_label()

    def _update_sel_label(self):
        n = len(self._lib_selected)
        self.lbl_sel.setText(f"{n} giọng đã chọn")

    def _set_filter(self, key: str):
        self._filter = key
        p = self.pal()
        for k, b in self._filters:
            on = k == key
            b.setProperty("active", "true" if on else "false")
            if on:
                b.setStyleSheet(
                    f"background:{p['primary']};color:{p['onPrimary']};border:1px solid {p['primary']};"
                    f"border-radius:16px;padding:6px 16px;font-size:12px;font-weight:600;"
                )
            else:
                b.setStyleSheet(
                    f"background:{p['card']};color:{p['onSurface']};border:1px solid {p['outline']};"
                    f"border-radius:16px;padding:6px 16px;font-size:12px;font-weight:600;"
                )
        self._apply_list_filter()

    def _apply_list_filter(self):
        text = self.lib_search.text().strip().lower()
        for row in self._lib_rows:
            show = True
            if text and text not in row.search_text:
                show = False
            f = self._filter
            if show and f == "pending":
                show = not row.ready
            elif show and f == "male":
                show = row.gender == "male"
            elif show and f == "female":
                show = row.gender == "female"
            elif show and f == "vi":
                show = (row.lang or "vi").startswith("vi")
            row.setVisible(show)

    def _filter_library(self, _):
        self._apply_list_filter()

    def _set_piper_badge(self):
        p = self.pal()
        try:
            import piper  # noqa: F401
            self.btn_piper.setText("●  Piper sẵn sàng")
            self.btn_piper.setStyleSheet(
                f"background:{p['pillBg']};color:{p['primary']};font-size:12px;font-weight:600;"
                f"padding:8px 14px;border-radius:9999px;border:none;"
            )
            self.lbl_ready.setText("●  Sẵn sàng")
        except ImportError:
            self.btn_piper.setText("●  Thiếu piper-tts")
            self.btn_piper.setStyleSheet(
                "background:#dc2626;color:white;font-size:12px;font-weight:600;"
                "padding:8px 14px;border-radius:9999px;border:none;"
            )
            self.lbl_ready.setText("●  Thiếu piper")

    def current_voice(self) -> str:
        return self.vc_combo_text.currentData()

    def _alert(self, kind: str, title: str, text: str):
        p = self.pal()
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(text)
        box.setIcon({
            "error": QMessageBox.Critical,
            "warn": QMessageBox.Warning,
            "info": QMessageBox.Information,
        }.get(kind, QMessageBox.Information))
        box.setStyleSheet(
            f"QMessageBox {{ background: {p['card']}; color: {p['onSurface']}; }}"
            f"QMessageBox QLabel {{ color: {p['onSurface']}; background: transparent; font-size: 14px; }}"
            f"QPushButton {{ background: {p['primary']}; color: {p['onPrimary']}; border: none;"
            f"border-radius: 8px; padding: 8px 18px; min-width: 84px; font-weight: 600; }}"
            f"QPushButton:hover {{ background: {p['primaryHover']}; }}"
        )
        box.exec()

    def generate(self, idx: int):
        try:
            if idx == 0:
                self._gen_text()
            elif idx == 1:
                self._gen_srt()
            elif idx == 2:
                self._gen_dialogue()
        except Exception as e:
            self._alert("error", "Lỗi", str(e))

    def _init_player(self):
        self._audio = QAudioOutput(self)
        self._audio.setVolume(1.0)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)
        self._player.positionChanged.connect(self._on_play_pos)
        self._player.durationChanged.connect(self._on_play_dur)
        self._player.playbackStateChanged.connect(self._on_play_state)
        self._player.errorOccurred.connect(self._on_play_error)

    def _is_playing(self) -> bool:
        return self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    def _load_source(self, path: Path) -> None:
        self._player.stop()
        self._player.setSource(QUrl.fromLocalFile(str(path.resolve())))

    def toggle_play(self):
        if not self.last_out or not self.last_out.is_file():
            self._alert("info", "Chưa có", "Chưa có kết quả để nghe.")
            return
        if self._is_playing():
            self._player.pause()
            return
        src = Path(self._player.source().toLocalFile()) if self._player.source().isLocalFile() else None
        if src != self.last_out.resolve():
            self._load_source(self.last_out)
        self._player.play()
        self._sync_footer_mode(self.stack.currentIndex())

    def _seek_play(self, ratio: float):
        dur = self._player.duration()
        if dur > 0:
            self._player.setPosition(int(dur * ratio))

    def _on_play_pos(self, pos: int):
        if self._play_busy:
            return
        dur = self._player.duration() or 0
        self.lbl_t0.setText(_fmt_ms(pos))
        if dur:
            self.progress.setValue(int(pos / dur * 100))
            self.lbl_t1.setText(_fmt_ms(dur))

    def _on_play_dur(self, dur: int):
        self.lbl_t1.setText(_fmt_ms(dur))

    def _on_play_state(self, state):
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.btn_play.setText("⏸  Dừng" if playing else "▶  Nghe")
        self.btn_play_circle.setText("⏸" if playing else "▶")
        if playing:
            self.lbl_ready.setText("●  Đang phát")
        elif state == QMediaPlayer.PlaybackState.StoppedState:
            self.progress.setValue(0)
            self.lbl_t0.setText("0:00")
            if self.last_out:
                self.lbl_ready.setText("●  Sẵn sàng")
        else:
            self.lbl_ready.setText("●  Tạm dừng")

    def _on_play_error(self, _err, msg: str):
        if msg:
            self.lbl_status.setText(f"Không phát được: {msg}")

    def _stop_player(self):
        if hasattr(self, "_player"):
            self._player.stop()

    def _run(self, fn, *args, **kw):
        self._stop_player()
        self._play_busy = True
        self._set_buttons(False)
        self.progress.setValue(0)
        self.lbl_status.setText("Đang chuẩn bị…")
        self.lbl_ready.setText("●  Đang xử lý")
        self.worker = Worker(fn, *args, **kw)
        self.worker.progress.connect(self.on_progress)
        self.worker.finished_ok.connect(self.on_done)
        self.worker.finished.connect(self._worker_finished)
        self.worker.failed.connect(self.on_failed)
        self.worker.start()

    def _set_buttons(self, en: bool):
        self.btn_text.setEnabled(en)
        self.btn_srt.setEnabled(en)
        self.btn_dial.setEnabled(en)
        self.btn_dl.setEnabled(en)

    def _worker_finished(self):
        self._set_buttons(True)

    def _gen_text(self):
        vid = self.current_voice()
        text = self.edit_text.toPlainText().strip()
        if not text:
            self._alert("warn", "Chưa nhập", "Hãy nhập văn bản cần đọc.")
            return
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in vid)
        self._run(
            speak.synthesize,
            vid,
            text,
            OUT / f"{safe}.wav",
            speed=self.vc_speed_text.value() / 100.0,
        )

    def _gen_srt(self):
        vid = self.vc_combo_srt.currentData()
        content = self.edit_srt.toPlainText().strip()
        if not content:
            self._alert("warn", "Trống", "Chưa có nội dung SRT.")
            return
        OUT.mkdir(parents=True, exist_ok=True)
        tmp = OUT / "_gui_job.srt"
        tmp.write_text(content, encoding="utf-8")
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in vid)
        self._run(
            speak.synthesize_srt,
            vid,
            tmp,
            OUT / f"{safe}_srt.wav",
            speed=self.vc_speed_srt.value() / 100.0,
        )

    def _parse_cast(self) -> dict:
        raw = self.edit_cast.toPlainText().strip()
        if not raw:
            return {}
        # hỗ trợ cả "A=b, C=d" và mỗi dòng một gán
        parts = []
        for line in raw.replace(",", "\n").splitlines():
            line = line.strip()
            if line:
                parts.append(line)
        return speak.parse_cast(parts) if parts else {}

    def _gen_dialogue(self):
        vid = self.vc_combo_dial.currentData()
        script = self.edit_dialogue.toPlainText()
        if not script.strip():
            self._alert("warn", "Trống", "Chưa nhập kịch bản hội thoại.")
            return
        cast = self._parse_cast()
        self._run(
            speak.synthesize_dialogue,
            vid,
            script,
            cast,
            OUT / "hoi_thoai.wav",
            speed=self.vc_speed_dial.value() / 100.0,
        )

    def pick_srt(self):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn file SRT", "", "SRT (*.srt *.txt)")
        if path:
            self.edit_srt.setPlainText(Path(path).read_text(encoding="utf-8-sig", errors="replace"))

    def download_selected(self):
        vids = [vid for vid in self._lib_selected if not speak.is_ready(vid)]
        if not self._lib_selected:
            self._alert("info", "Chọn giọng", "Chọn một hoặc nhiều giọng để tải.")
            return
        if not vids:
            self._alert("info", "Đã có", "Các giọng đã chọn đều có sẵn model.")
            return
        self._dl_queue = list(vids)
        self._dl_next()

    def _dl_next(self):
        if not getattr(self, "_dl_queue", None):
            self._refresh_library()
            return
        vid = self._dl_queue.pop(0)
        self._run(speak.download, vid)

    def on_progress(self, info: dict):
        msg = info.get("message") or info.get("text") or info.get("stage") or ""
        got = info.get("got") or 0
        total = info.get("total") or 0
        if info.get("stage") == "load":
            self.lbl_status.setText(f"Đang nạp / tải model… {msg}")
        elif got and total:
            self.progress.setValue(int(got / total * 100))
            self.lbl_status.setText(f"Tải {info.get('file','')}  {got/1e6:.1f} / {total/1e6:.1f} MB")
        elif total:
            self.progress.setValue(int(info.get("current", 0) / total * 100))
            self.lbl_status.setText(f"[{info.get('current',0)}/{total}] {msg}")
        else:
            self.lbl_status.setText(msg or "Đang xử lý…")

    def on_done(self, out_path: str, size: int):
        self.progress.setValue(100)
        p = Path(out_path)
        if p.suffix.lower() == ".wav":
            self.last_out = p
            self._play_busy = False
            self.btn_play.setDisabled(False)
            self.btn_play_circle.setDisabled(False)
            self.lbl_status.setText(f"Hoàn tất: {p.name}  ·  {size/1024:.0f} KB")
            self._sync_footer_mode(self.stack.currentIndex())
            self._load_source(p)
            self._player.play()
        else:
            self._play_busy = False
            self.lbl_status.setText(f"Đã tải: {p.name}")
            if getattr(self, "_dl_queue", None):
                self._dl_next()
            else:
                self._refresh_library()
        self.lbl_ready.setText("●  Sẵn sàng")

    def on_failed(self, err: str):
        self._play_busy = False
        self.lbl_status.setText(f"Lỗi: {err}")
        self.lbl_ready.setText("●  Lỗi")
        self._alert("error", "Lỗi", err)

    def play_last(self):
        self.toggle_play()

    def open_outdir(self):
        OUT.mkdir(parents=True, exist_ok=True)
        import os

        os.startfile(str(OUT))


def main():
    app = QApplication(sys.argv)
    for family in ("Inter", "Segoe UI"):
        if family in QFontDatabase.families():
            app.setFont(QFont(family, 10))
            break
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    main()
