from __future__ import annotations

import html
import time

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (QCheckBox, QFrame, QGraphicsOpacityEffect, QHBoxLayout,
                               QLabel, QProgressBar, QVBoxLayout, QWidget)

from .status import Status


class Cover(QWidget):
    """The album art with rounded corners, or a note when there is none."""

    SIZE = 96

    def __init__(self):
        super().__init__()
        self.setFixedSize(self.SIZE, self.SIZE)
        self._picture = QPixmap()

    def set_picture(self, data: bytes) -> None:
        self._picture = QPixmap()
        self._picture.loadFromData(data)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing
                               | QPainter.RenderHint.SmoothPixmapTransform)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(self.rect()), 10, 10)
        painter.setClipPath(shape)
        if self._picture.isNull():
            painter.fillPath(shape, QColor(128, 128, 128, 50))
            font = painter.font()
            font.setPixelSize(40)
            painter.setFont(font)
            painter.setPen(QColor(128, 128, 128))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "\u266a")
        else:
            painter.drawPixmap(self.rect(), self._picture)


class Line(QLabel):
    """One line of text that ends in … when it does not fit."""

    def __init__(self, size: int, bold: bool = False, soft: bool = False):
        super().__init__()
        font = self.font()
        font.setPixelSize(size)
        font.setBold(bold)
        self.setFont(font)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setMinimumWidth(1)
        if soft:
            # Unlike a fixed color, this follows a switch between light and dark mode.
            effect = QGraphicsOpacityEffect(self)
            effect.setOpacity(0.65)
            self.setGraphicsEffect(effect)
        self._full = ""

    def set_full_text(self, text: str | None) -> None:
        self._full = text or ""
        # Tooltips read HTML, so a song title could otherwise load a picture from anywhere.
        self.setToolTip(f"<span>{html.escape(self._full)}</span>" if self._full else "")
        self._fit()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        self.setText(QFontMetrics(self.font()).elidedText(
            self._full, Qt.TextElideMode.ElideRight, self.width()))


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


class StatusWindow(QWidget):
    """The small window: the current song, and the two settings.

    Closing it only hides it. The app keeps running in the menu bar.
    """

    sharing_changed = Signal(bool)
    autostart_changed = Signal(bool)

    def __init__(self, title: str):
        super().__init__()
        self.setWindowTitle(title)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowTitleHint
                            | Qt.WindowType.WindowCloseButtonHint
                            | Qt.WindowType.WindowMinimizeButtonHint)
        self._track = None
        self._received = 0.0

        self.cover = Cover()
        self.title = Line(16, bold=True)
        self.artist = Line(13)
        self.album = Line(13, soft=True)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(4)
        self.progress.setStyleSheet(
            "QProgressBar {border: 0; border-radius: 2px; background: rgba(128,128,128,70)}"
            "QProgressBar::chunk {border-radius: 2px; background: #7a4df0}")
        self.times = Line(11, soft=True)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        self.sharing = QCheckBox("Show my song on Discord")
        self.autostart = QCheckBox("Start at login")
        self.sharing.clicked.connect(self.sharing_changed)
        self.autostart.clicked.connect(self.autostart_changed)

        song = QVBoxLayout()
        song.setSpacing(3)
        song.addStretch()
        for widget in (self.title, self.artist, self.album):
            song.addWidget(widget)
        song.addSpacing(6)
        song.addWidget(self.progress)
        song.addWidget(self.times)
        song.addStretch()
        top = QHBoxLayout()
        top.setSpacing(14)
        top.addWidget(self.cover)
        top.addLayout(song, 1)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background: rgba(128,128,128,70)")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)
        layout.addLayout(top)
        layout.addWidget(self.message)
        layout.addWidget(line)
        layout.addWidget(self.sharing)
        layout.addWidget(self.autostart)
        self.setFixedWidth(380)

        timer = QTimer(self)
        timer.timeout.connect(self._move_progress)
        timer.start(1000)

    def show_status(self, status: Status) -> None:
        self._track, self._received = status.track, time.monotonic()
        track = status.track
        self.title.set_full_text(track.title if track else "No song")
        self.artist.set_full_text(track.artist if track else "Play something in Apple Music")
        self.album.set_full_text(track.album if track else "")
        self.message.setText("\u2713 Showing on your Discord profile" if status.on_discord
                             else status.message)
        self._move_progress()

    def show_settings(self, sharing: bool, autostart: bool) -> None:
        self.sharing.setChecked(sharing)
        self.autostart.setChecked(autostart)

    def _move_progress(self) -> None:
        track = self._track
        known = bool(track and track.duration and track.position is not None)
        self.progress.setVisible(known)
        self.times.setVisible(known)
        if known:
            now = min(track.position + time.monotonic() - self._received, track.duration)
            self.progress.setMaximum(int(track.duration))
            self.progress.setValue(int(now))
            self.times.set_full_text(f"{clock(now)} / {clock(track.duration)}")
