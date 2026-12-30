from __future__ import annotations

from dataclasses import dataclass

from .artwork import Artwork
from .track import Track


@dataclass(frozen=True)
class Status:
    """What the app is doing now, for people to read."""

    message: str
    track: Track | None = None  # the song, if one is playing
    artwork: Artwork = Artwork()
    on_discord: bool = False
    detail: str = ""            # the technical reason, if something is wrong
