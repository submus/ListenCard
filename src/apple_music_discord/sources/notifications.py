from __future__ import annotations

from typing import Callable

from ..track import Track


class NotificationSource:
    """Listens for the message Music sends on each play, pause and song change."""

    NAME = "com.apple.Music.playerInfo"

    def __init__(self, on_change: Callable[[Track], None]):
        self._on_change = on_change

    def run(self, on_tick: Callable[[], None] = lambda: None) -> None:
        """Listen until Ctrl+C, calling on_tick about twice a second."""
        from Foundation import (NSDate, NSDistributedNotificationCenter,
                                NSOperationQueue, NSRunLoop)

        def received(note):
            self._on_change(self.parse(note.userInfo() or {}))

        center = NSDistributedNotificationCenter.defaultCenter()
        observer = center.addObserverForName_object_queue_usingBlock_(
            self.NAME, None, NSOperationQueue.mainQueue(), received)
        try:
            while True:
                NSRunLoop.currentRunLoop().runUntilDate_(
                    NSDate.dateWithTimeIntervalSinceNow_(0.5))
                on_tick()
        finally:
            center.removeObserver_(observer)

    @staticmethod
    def parse(info) -> Track:
        total = info.get("Total Time")  # milliseconds
        return Track(
            state=str(info.get("Player State", "unknown")).lower(),
            title=info.get("Name"),
            artist=info.get("Artist"),
            album=info.get("Album"),
            duration=total / 1000 if total else None,
        )
