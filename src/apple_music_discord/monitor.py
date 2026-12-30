from __future__ import annotations

from .sources import AppleScriptSource, NotificationSource, SourceError
from .track import Track


class Monitor:
    """Prints what each source reports, so they can be compared."""

    def __init__(self, applescript: AppleScriptSource | None = None):
        self._applescript = applescript or AppleScriptSource()
        self._notifications = NotificationSource(self.on_change)

    def run(self) -> None:
        self._print_applescript()
        print("Listening. Play, pause and skip some songs. Ctrl+C stops.", flush=True)
        self._notifications.run()

    def on_change(self, track: Track) -> None:
        print(f"[notification] {track}", flush=True)
        self._print_applescript()

    def _print_applescript(self) -> None:
        try:
            result = str(self._applescript.read())
        except SourceError as error:
            result = f"FAILED: {error}"
        print(f"[applescript ] {result}", flush=True)
