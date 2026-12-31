from __future__ import annotations

import argparse
import io
import sys
import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QIcon, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from .app import App
from .artwork import ArtworkFinder, user_region
from .autostart import AutostartError, create_autostart
from .config import Config
from .discord import DiscordStatus
from .icon import draw_icon
from .lock import SingleInstance
from .sources import NotificationSource
from .status import Status
from .window import StatusWindow

NAME = "ListenCard"
CHANNEL = "io.github.submus.listencard"  # how a second copy finds the first
IS_MAC = sys.platform == "darwin"


class Worker(QObject):
    """Keeps Discord up to date on its own thread, and reports with signals."""

    status = Signal(object)
    picture = Signal(bytes)

    def __init__(self, config: Config | None = None):
        super().__init__()
        self._config = config or Config()
        self._artwork = ArtworkFinder(user_region())
        self._picture_url = None
        self._stopping = threading.Event()
        self._thread = threading.Thread(target=self._work, daemon=True)
        self.app = App(DiscordStatus(self._config.load()), artwork=self._artwork,
                       on_status=self._on_status)
        self.app.sharing = self._config.sharing
        self.failed = False

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        if self._thread.is_alive():
            self._thread.join(timeout=3)

    def set_sharing(self, on: bool) -> None:
        self.app.sharing = on
        self._config.sharing = on  # so it stays off after a restart

    def _work(self) -> None:
        while not self._stopping.wait(0.5):
            try:
                self.app.on_tick()
            except Exception as error:  # keep the app alive, and say what is wrong
                self.failed = True
                self.status.emit(Status(f"Problem: {error}"))
        self.app.close()

    def _on_status(self, status: Status) -> None:
        self.status.emit(status)
        url = status.artwork.image
        if url != self._picture_url:
            data = self._artwork.download(url) if url else b""
            self._picture_url = url if data or not url else None  # try again if it failed
            self.picture.emit(data)


class TrayApp(QObject):
    """The app: an icon with a menu, and a small window."""

    def __init__(self, worker: Worker | None = None, autostart=None):
        super().__init__()
        self._worker = worker or Worker()
        self._autostart = autostart or create_autostart()
        self.message = "Starting..."
        self.window = StatusWindow(NAME)
        self.window.sharing_changed.connect(self._set_sharing)
        self.window.autostart_changed.connect(self._set_autostart)
        self._build_menu()
        self._worker.status.connect(self._show_status)
        self._worker.picture.connect(self.window.cover.set_picture)
        self._show_status(Status(self.message))
        self._refresh_settings()

    @property
    def failed(self) -> bool:
        return self._worker.failed

    def run(self, show_window: bool = True, seconds: float | None = None) -> None:
        """Run until the person quits, or for some seconds in a test."""
        qt = QApplication.instance()
        listener = NotificationSource(self._worker.app.on_change) if IS_MAC else None
        if listener:
            listener.start()
        self._listen_for_second_copy()
        self.icon.show()
        if show_window:
            self.open_window()
        if IS_MAC:  # opening the app again only activates the running copy
            QTimer.singleShot(3000, lambda: qt.applicationStateChanged.connect(self._activated))
        if seconds:
            QTimer.singleShot(int(seconds * 1000), qt.quit)
        self._worker.start()
        qt.exec()
        self.icon.hide()
        self._worker.stop()
        if listener:
            listener.stop()

    def open_window(self) -> None:
        self._refresh_settings()
        self.window.showNormal()
        if IS_MAC:  # an app without a Dock icon does not come to the front by itself
            import AppKit
            AppKit.NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
        self.window.raise_()
        self.window.activateWindow()

    def _build_menu(self) -> None:
        self.menu = QMenu()
        self._line = self.menu.addAction("")
        self._line.setEnabled(False)
        self.menu.addSeparator()
        self.menu.addAction("Open window", self.open_window)
        self._sharing = QAction("Show my song on Discord", self.menu, checkable=True)
        self._sharing.triggered.connect(self._set_sharing)
        self._login = QAction("Start at login", self.menu, checkable=True)
        self._login.triggered.connect(self._set_autostart)
        self.menu.addActions([self._sharing, self._login])
        self.menu.addSeparator()
        self.menu.addAction("Quit", QApplication.quit)
        self.icon = QSystemTrayIcon(make_icon())
        self.icon.setToolTip(NAME)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self._icon_clicked)

    def _icon_clicked(self, reason) -> None:
        # On a Mac, a click opens the menu instead.
        if not IS_MAC and reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.open_window()

    def _activated(self, state) -> None:
        if state == Qt.ApplicationState.ApplicationActive and not self.window.isVisible():
            self.open_window()

    def _show_status(self, status: Status) -> None:
        self.message = status.message
        short = status.message if len(status.message) <= 80 else status.message[:79] + "…"
        self._line.setText(short.replace("&", "&&"))  # a single & marks a shortcut key
        self.window.show_status(status)

    def _refresh_settings(self) -> None:
        sharing, login = self._worker.app.sharing, self._autostart.is_on()
        self._sharing.setChecked(sharing)
        self._login.setChecked(login)
        self.window.show_settings(sharing, login)

    def _set_sharing(self, on: bool) -> None:
        try:
            self._worker.set_sharing(on)
        except OSError as error:
            show_alert(f"This setting could not be saved: {error}")
        self._refresh_settings()

    def _set_autostart(self, on: bool) -> None:
        try:
            self._autostart.turn_on() if on else self._autostart.turn_off()
        except (AutostartError, OSError) as error:
            show_alert(str(error))
        self._refresh_settings()

    def _listen_for_second_copy(self) -> None:
        QLocalServer.removeServer(CHANNEL)
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._second_copy)
        self._server.listen(CHANNEL)

    def _second_copy(self) -> None:
        self._server.nextPendingConnection().deleteLater()
        self.open_window()


def make_icon() -> QIcon:
    data = io.BytesIO()
    draw_icon(128).save(data, "png")
    pixmap = QPixmap()
    pixmap.loadFromData(data.getvalue())
    return QIcon(pixmap)


def show_alert(text: str) -> None:
    QMessageBox.information(None, NAME, text)


def ask_running_copy_to_open() -> bool:
    socket = QLocalSocket()
    socket.connectToServer(CHANNEL)
    return socket.waitForConnected(1000)


def main() -> None:
    parser = argparse.ArgumentParser(prog=NAME)
    parser.add_argument("--at-login", action="store_true", help="start without the window")
    parser.add_argument("--self-test", action="store_true",
                        help="run for a few seconds with no music, and fail if anything goes wrong")
    args = parser.parse_args()
    qt = QApplication(sys.argv[:1])
    qt.setApplicationName(NAME)
    qt.setWindowIcon(make_icon())
    qt.setQuitOnLastWindowClosed(False)
    if not IS_MAC:
        qt.setStyle("Fusion")  # the older Windows style has no dark mode
    qt.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    lock = SingleInstance()
    if not lock.acquire():
        if not args.at_login and not ask_running_copy_to_open():
            show_alert("The terminal command is already running. Stop it first, "
                       "with Ctrl+C or --login off.")
        sys.exit(1 if args.self_test else 0)
    if IS_MAC:
        import AppKit
        AppKit.NSApplication.sharedApplication().setActivationPolicy_(
            AppKit.NSApplicationActivationPolicyAccessory)  # no Dock icon
    tray = TrayApp()
    tray.run(show_window=not args.at_login, seconds=10 if args.self_test else None)
    lock.release()
    if args.self_test and (tray.failed or tray.message != "Nothing playing."):
        sys.exit(f"Self-test failed: {tray.message}")
    if args.self_test and tray.window.palette().window().color().lightness() > 127:
        sys.exit("Self-test failed: the window is not dark")


if __name__ == "__main__":
    main()
