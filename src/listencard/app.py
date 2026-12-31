from __future__ import annotations

import sys
import time
from dataclasses import replace
from typing import Callable

from .artwork import Artwork, ArtworkFinder
from .discord import DiscordStatus, DiscordUnavailable
from .sources import NotificationSource, SourceError, create_player
from .status import Status
from .track import Track


class App:
    """Keeps the Discord status the same as what Music is playing."""

    CHECK_EVERY = 5     # seconds; catches seeking, Music closing
    SEND_GAP = 4        # Discord allows about 5 updates in 20 seconds
    REFRESH_EVERY = 30  # resend the same song, so a restarted Discord gets it back
    SEEK_TOLERANCE = 3  # seconds the song position can drift before we resend

    def __init__(self, discord: DiscordStatus, player=None,
                 artwork: ArtworkFinder | None = None, clock=time.monotonic,
                 on_status: Callable[[Status], None] | None = None):
        self._discord = discord
        self._player = player or create_player()
        self._artwork = artwork or ArtworkFinder()
        self._clock = clock
        self._on_status = on_status or self._print
        self._sharing = True
        self._last_heard: Track | None = None  # from the latest notification
        self._shown: Track | None = None       # what Discord has now
        self._started = 0.0                    # when the shown song began
        self._next_check = 0.0
        self._next_send = 0.0
        self._next_refresh = 0.0
        self._printed = ""

    def run(self) -> None:
        """Run in the terminal until Ctrl+C."""
        try:
            if sys.platform == "darwin":
                NotificationSource(self.on_change).run(self.on_tick)
            while True:
                self.on_tick()
                time.sleep(0.5)
        finally:
            self.close()

    def close(self) -> None:
        self._discord.close()

    @property
    def sharing(self) -> bool:
        return self._sharing

    @sharing.setter
    def sharing(self, value: bool) -> None:
        self._sharing = value
        self._next_check = 0.0

    def on_change(self, track: Track) -> None:
        self._last_heard = track
        self._next_check = 0.0

    def on_tick(self) -> None:
        now = self._clock()
        if now < max(self._next_check, self._next_send):
            return
        self._next_check = now + self.CHECK_EVERY
        self._sync(*self._current())

    def _current(self) -> tuple[Track, str]:
        """Return the song, and what to say if it is not playing."""
        if not self._sharing:
            return Track("off"), "Sharing is off."
        try:
            track = self._player.read()
            return track, "Paused." if track.state == "paused" else "Nothing playing."
        except SourceError as error:
            # Use the notification instead. It has no position, so no progress bar.
            if self._last_heard is not None:
                return self._last_heard, "Nothing playing."
            return Track("unknown"), f"Could not read the song: {error}"

    def _sync(self, track: Track, idle: str) -> None:
        artwork = Artwork()
        try:
            if track.is_playing:
                started = self._clock() - (track.position or 0)
                if (self._is_shown(track, started)
                        and self._clock() < self._next_refresh):
                    return
                artwork = self._artwork.find(track)
                if not self._sharing:  # turned off during the search
                    return
                if track.position is not None:
                    # The song kept playing during the search.
                    track = replace(track, position=self._clock() - started)
                self._discord.show(track, artwork)
                self._shown, self._started = track, started
                self._next_refresh = self._clock() + self.REFRESH_EVERY
                self._on_status(Status(f"Showing: {track.title} by {track.artist}",
                                       track, artwork, on_discord=True))
            else:
                if self._shown is None:
                    self._on_status(Status(idle))
                    return
                self._discord.clear()
                self._shown = None
                self._on_status(Status(idle))
            self._next_send = self._clock() + self.SEND_GAP
        except DiscordUnavailable as error:
            self._shown = None
            self._on_status(Status("Waiting for the Discord desktop app...",
                                   track if track.is_playing else None, artwork,
                                   detail=str(error)))

    def _is_shown(self, track: Track, started: float) -> bool:
        shown = self._shown
        if shown is None or (shown.title, shown.artist, shown.album) != (
                track.title, track.artist, track.album):
            return False
        if track.position is None:
            return True
        return (shown.position is not None
                and abs(started - self._started) <= self.SEEK_TOLERANCE)

    def _print(self, status: Status) -> None:
        text = f"{status.message} ({status.detail})" if status.detail else status.message
        if text != self._printed:
            self._printed = text
            print(text, flush=True)
