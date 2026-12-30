from __future__ import annotations

from dataclasses import dataclass


def _clock(value: float | None) -> str:
    return "?" if value is None else f"{int(value) // 60}:{int(value) % 60:02d}"


@dataclass(frozen=True)
class Track:
    """What Music is doing now. Times are in seconds."""

    state: str
    title: str | None = None
    artist: str | None = None
    album: str | None = None
    duration: float | None = None
    position: float | None = None

    @property
    def is_playing(self) -> bool:
        return self.state == "playing" and bool(self.title)

    def __str__(self) -> str:
        if not self.title:
            return self.state
        text = (f"{self.state}: {self.title} | {self.artist} | {self.album}"
                f" | length {_clock(self.duration)}")
        if self.position is not None:
            text += f" | at {_clock(self.position)}"
        return text
