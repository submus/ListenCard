from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from ..track import Track
from .base import SourceError


class WindowsMediaSource:
    """Asks Windows what the Apple Music app is playing.

    Windows keeps this for its own media controls, for every player.
    """

    APP = "applemusic"  # the full ID is AppleInc.AppleMusicWin_nzyj5cx40ttqa!App
    STATES = {0: "closed", 1: "opened", 2: "changing", 3: "stopped", 4: "playing", 5: "paused"}

    def __init__(self, app: str = APP):
        self._app = app

    def read(self) -> Track:
        try:
            return asyncio.run(self._read())
        except (OSError, ImportError, asyncio.TimeoutError) as error:
            raise SourceError(f"Windows did not report the song: {error!r}")

    async def _read(self) -> Track:
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as Manager)

        manager = await asyncio.wait_for(Manager.request_async(), 10)
        sessions = [s for s in manager.get_sessions()
                    if self._app in s.source_app_user_model_id.lower()]
        if not sessions:
            return Track("not running")
        session = sessions[0]
        song = await asyncio.wait_for(session.try_get_media_properties_async(), 10)
        state = self.STATES.get(int(session.get_playback_info().playback_status), "unknown")
        times = session.get_timeline_properties()
        duration = (times.end_time - times.start_time).total_seconds()
        position = (times.position - times.start_time).total_seconds()
        return self.parse(state, song.title, song.artist, song.album_title,
                          duration, position, times.last_updated_time)

    @staticmethod
    def parse(state: str, title: str, artist: str, album: str, duration: float,
              position: float, updated: datetime, now: datetime | None = None) -> Track:
        # Apple Music leaves the album empty and reports "Artist — Album" as the artist.
        if not album and " — " in artist:
            artist, album = artist.split(" — ", 1)
        if duration <= 0:  # no times reported, so there is no progress bar
            return Track(state, title or None, artist or None, album or None)
        if state == "playing":
            # The position was right when it was reported, so add the time since then.
            position += ((now or datetime.now(timezone.utc)) - updated).total_seconds()
        known = 0 <= position <= duration + 2
        return Track(state, title or None, artist or None, album or None, duration,
                     min(position, duration) if known else None)
