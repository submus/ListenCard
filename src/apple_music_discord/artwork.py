from __future__ import annotations

import json
import ssl
import urllib.parse
import urllib.request
from dataclasses import dataclass

import certifi

from .track import Track


@dataclass(frozen=True)
class Artwork:
    image: str | None = None
    link: str | None = None


class ArtworkFinder:
    """Looks up album art and a song link with Apple's public search."""

    URL = "https://itunes.apple.com/search"

    def __init__(self):
        self._found: dict[tuple, Artwork] = {}
        # A packaged app cannot rely on finding the certificates of the system.
        self._ssl = ssl.create_default_context()
        self._ssl.load_verify_locations(certifi.where())

    def find(self, track: Track) -> Artwork:
        """Return the artwork, or an empty Artwork if there is none."""
        key = (track.title, track.artist, track.album)
        if key not in self._found:
            try:
                results = self._search(f"{track.title} {track.artist or ''}")
            except (OSError, ValueError):
                return Artwork()  # not remembered, so a later play tries again
            self._found[key] = self.choose(track, results)
        return self._found[key]

    def _search(self, term: str) -> list[dict]:
        query = urllib.parse.urlencode(
            {"term": term, "media": "music", "entity": "song", "limit": 25})
        with urllib.request.urlopen(f"{self.URL}?{query}", timeout=5,
                                    context=self._ssl) as reply:
            return json.load(reply).get("results", [])

    @classmethod
    def choose(cls, track: Track, results: list[dict]) -> Artwork:
        """Pick the same song, from the same album if possible."""
        title, artist, album = map(cls._plain, (track.title, track.artist, track.album))
        matches = []
        for result in results:
            found = cls._plain(result.get("artistName"))
            same_artist = artist and found and (artist in found or found in artist)
            if same_artist and cls._plain(result.get("trackName")) == title:
                matches.append(result)
        if not matches:
            return Artwork()
        best = next((m for m in matches
                     if cls._plain(m.get("collectionName")) == album), matches[0])
        image = best.get("artworkUrl100")
        return Artwork(image and image.replace("100x100", "512x512"),
                       best.get("trackViewUrl"))

    @staticmethod
    def _plain(text: str | None) -> str:
        return "".join(c for c in (text or "").casefold() if c.isalnum())
