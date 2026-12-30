from __future__ import annotations

import argparse
import io
import subprocess
import sys
import threading

import pystray

from .app import App
from .artwork import ArtworkFinder, user_region
from .autostart import AutostartError, create_autostart
from .config import Config
from .discord import DiscordStatus
from .icon import draw_icon
from .lock import SingleInstance
from .sources import NotificationSource

NAME = "Apple Music Discord"
IS_MAC = sys.platform == "darwin"


class TrayApp:
    """The app: an icon with a menu, and a thread that keeps Discord up to date."""

    def __init__(self, app: App | None = None, autostart=None):
        self._app = app or App(DiscordStatus(Config().load()),
                              artwork=ArtworkFinder(user_region()),
                              on_message=self._on_message)
        self._autostart = autostart or create_autostart()
        self.message = "Starting..."
        self._stopping = threading.Event()
        self._worker = threading.Thread(target=self._work, daemon=True)
        self.failed = False
        self._icon = pystray.Icon("apple-music-discord", draw_icon(64), NAME, self._menu())

    def run(self, welcome: bool = True, seconds: float | None = None) -> None:
        """Show the icon until the person quits, or for some seconds in a test."""
        listener = NotificationSource(self._app.on_change) if IS_MAC else None
        if listener:
            listener.start()
        if seconds:
            timer = threading.Timer(seconds, lambda: self._on_main(self._icon.stop))
            timer.daemon = True
            timer.start()
        self._icon.run(setup=lambda icon: self._ready(welcome))
        self._stopping.set()
        self._worker.join(timeout=3)
        if listener:
            listener.stop()

    def _menu(self) -> pystray.Menu:
        item = pystray.MenuItem
        return pystray.Menu(
            item(lambda _: self.message, None, enabled=False),
            pystray.Menu.SEPARATOR,
            item("Show my song on Discord", self._toggle_sharing,
                 checked=lambda _: self._app.sharing),
            item("Start at login", self._toggle_autostart,
                 checked=lambda _: self._autostart.is_on()),
            pystray.Menu.SEPARATOR,
            item("Quit", lambda icon: icon.stop()),
        )

    def _ready(self, welcome: bool) -> None:
        self._on_main(self._show)
        self._worker.start()
        if welcome:
            place = "menu bar" if IS_MAC else "taskbar, near the clock"
            self._notify(f"Running. Look for the note icon in your {place}.")

    def _show(self) -> None:
        self._icon.visible = True
        if IS_MAC:
            self._sharpen()

    def _sharpen(self) -> None:
        """pystray draws the icon at low resolution, which looks blurry on a Mac."""
        import AppKit
        import Foundation

        data = io.BytesIO()
        draw_icon(54).save(data, "png")
        png = data.getvalue()
        image = AppKit.NSImage.alloc().initWithData_(
            Foundation.NSData.dataWithBytes_length_(png, len(png)))
        image.setSize_((18, 18))
        self._icon._status_item.button().setImage_(image)

    def _work(self) -> None:
        while not self._stopping.wait(0.5):
            try:
                self._app.on_tick()
            except Exception as error:  # keep the app alive, and say what is wrong
                self.failed = True
                self._on_message(f"Problem: {error}")
        self._app.close()

    def _on_message(self, message: str) -> None:
        if message == self.message:
            return
        self.message = message if len(message) <= 80 else message[:79] + "…"
        self._on_main(self._icon.update_menu)

    def _toggle_sharing(self) -> None:
        self._app.sharing = not self._app.sharing

    def _toggle_autostart(self) -> None:
        try:
            if self._autostart.is_on():
                self._autostart.turn_off()
            else:
                self._autostart.turn_on()
        except (AutostartError, OSError) as error:
            self._notify(str(error))

    def _notify(self, text: str) -> None:
        try:
            self._icon.notify(text, NAME)
        except (OSError, subprocess.SubprocessError):
            pass  # the icon still works without it

    @staticmethod
    def _on_main(action) -> None:
        """macOS only allows changes to the menu on the main thread."""
        if IS_MAC:
            from PyObjCTools import AppHelper
            AppHelper.callAfter(action)
        else:
            action()


def show_alert(text: str) -> None:
    if IS_MAC:
        subprocess.run(["osascript", "-e", "on run argv", "-e",
                        'display alert (item 1 of argv) message (item 2 of argv)',
                        "-e", "end run", NAME, text], capture_output=True)
    else:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, NAME, 0x40)


def main() -> None:
    parser = argparse.ArgumentParser(prog=NAME)
    parser.add_argument("--at-login", action="store_true", help="start without a message")
    parser.add_argument("--self-test", action="store_true",
                        help="run for a few seconds with no music, and fail if anything goes wrong")
    args = parser.parse_args()
    lock = SingleInstance()
    if not lock.acquire():
        if not args.at_login:
            show_alert("It is already running. Look for its icon, or if you started it "
                       "with the terminal command, stop that first (--login off).")
        sys.exit(1 if args.self_test else 0)
    if IS_MAC:
        import AppKit
        AppKit.NSApplication.sharedApplication().setActivationPolicy_(
            AppKit.NSApplicationActivationPolicyAccessory)  # no Dock icon
    tray = TrayApp()
    tray.run(welcome=not (args.at_login or args.self_test),
             seconds=10 if args.self_test else None)
    lock.release()
    if args.self_test and (tray.failed or tray.message != "Nothing playing."):
        sys.exit(f"Self-test failed: {tray.message}")


if __name__ == "__main__":
    main()
