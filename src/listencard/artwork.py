from __future__ import annotations

import json
import re
import ssl
import sys
import unicodedata
import urllib.parse
import urllib.request
from dataclasses import dataclass, replace

import certifi

from .spotify import SpotifyFinder
from .track import Track


@dataclass(frozen=True)
class Artwork:
    image: str | None = None
    link: str | None = None         # the song, or its album if the song was not found
    artist_link: str | None = None
    album_link: str | None = None
    spotify_link: str | None = None  # the exact song, if we are sure


def user_region() -> str | None:
    """The two-letter country set on this computer, such as US."""
    if sys.platform == "darwin":
        from Foundation import NSLocale

        return NSLocale.currentLocale().countryCode()
    if sys.platform == "win32":
        import ctypes

        name = ctypes.create_unicode_buffer(16)
        ctypes.windll.kernel32.GetUserDefaultGeoName(name, len(name))
        # This can also be a number, for a region that is not a country.
        return name.value if len(name.value) == 2 else None
    return None


class ArtworkFinder:
    """Looks up album art and links with Apple's public search."""

    URL = "https://itunes.apple.com/search"
    # Each country has its own catalog, and some releases are only in Japan's.
    OTHER_STORES = ("US", "JP")

    # "Song (feat. Someone)" and "Album - EP" are often written differently.
    _GUESTS = re.compile(r"\s*[(\[](?:feat|ft|featuring|with)\b[^)\]]*[)\]]", re.I)
    _RELEASE = re.compile(r"\s+-\s+(?:EP|Single)$", re.I)

    def __init__(self, region: str | None = None):
        self._stores = list(dict.fromkeys(
            store.upper() for store in (region, *self.OTHER_STORES) if store))
        self._found: dict[tuple, Artwork] = {}
        # A packaged app cannot rely on finding the certificates of the system.
        self._ssl = ssl.create_default_context()
        self._ssl.load_verify_locations(certifi.where())
        self._spotify = SpotifyFinder(self._ssl, self._plain)

    def find(self, track: Track) -> Artwork:
        """Return the artwork, or an empty Artwork if there is none."""
        key = (track.title, track.artist, track.album)
        if key not in self._found:
            try:
                self._found[key] = replace(self._look_up(track),
                                           spotify_link=self._spotify.find(track))
            except (OSError, ValueError) as error:
                # Not remembered, so the next refresh tries again.
                print(f"Album art search failed: {error}", flush=True)
                return Artwork()
            if not self._found[key].image:
                print(f"No album art found for {track.title} by {track.artist} "
                      f"(stores: {', '.join(self._stores)})", flush=True)
        return self._found[key]

    def download(self, url: str) -> bytes:
        """Return the picture itself, or nothing if that fails."""
        try:
            with urllib.request.urlopen(url, timeout=5, context=self._ssl) as reply:
                return reply.read()
        except (OSError, ValueError):
            return b""

    def _look_up(self, track: Track) -> Artwork:
        searches = [("song", self._GUESTS.sub("", track.title or ""))]
        if track.album:
            searches.append(("album", self._RELEASE.sub("", track.album)))
        for entity, name in searches:
            for store in self._stores:
                results = self._search(f"{name} {track.artist or ''}", entity, store)
                artwork = self.choose(track, results)
                if artwork.image:
                    return artwork
        return Artwork()

    def _search(self, term: str, entity: str, store: str) -> list[dict]:
        query = urllib.parse.urlencode({"term": term, "media": "music", "entity": entity,
                                        "country": store, "limit": 25})
        with urllib.request.urlopen(f"{self.URL}?{query}", timeout=5,
                                    context=self._ssl) as reply:
            return json.load(reply).get("results", [])

    @classmethod
    def choose(cls, track: Track, results: list[dict]) -> Artwork:
        """Pick the same song, from the same album if possible, or else the album."""
        title, artist, album = map(cls._plain, (track.title, track.artist, track.album))
        best, best_score = None, 0
        for result in results:
            found = cls._plain(result.get("artistName"))
            if not (artist and found and (artist in found or found in artist)):
                continue
            same_album = bool(album) and cls._plain(result.get("collectionName")) == album
            if "trackName" in result:
                if cls._plain(result["trackName"]) != title:
                    continue
            elif not same_album:
                continue
            score = 2 if same_album else 1
            if score > best_score:
                best, best_score = result, score
        if best is None:
            return Artwork()
        image = best.get("artworkUrl100")
        album_link = best.get("collectionViewUrl")
        return Artwork(
            image and image.replace("100x100", "1024x1024"),
            best.get("trackViewUrl") or album_link,
            best.get("artistViewUrl"),
            # With a song, this link has ?i=... and would open that song instead.
            album_link and album_link.split("?")[0])

    @classmethod
    def _plain(cls, text: str | None) -> str:
        """Reduce a name to letters and digits, without guests or EP/Single."""
        text = unicodedata.normalize("NFKC", text or "")
        text = cls._RELEASE.sub("", cls._GUESTS.sub("", text))
        return "".join(c for c in text.casefold() if c.isalnum())
