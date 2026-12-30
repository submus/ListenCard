from __future__ import annotations

import json
import re
import ssl
import urllib.parse
import urllib.request
from typing import Callable

from .track import Track


class SpotifyFinder:
    """Finds the same song on Spotify, without an account or a key.

    ListenBrainz, a free music database, gives the possible songs. Spotify's own
    link preview then tells us the title, so a remix or cover is not picked.
    """

    LOOKUP = "https://labs.api.listenbrainz.org/spotify-id-from-metadata/json"
    PREVIEW = "https://open.spotify.com/oembed"
    TIMEOUT = 3
    MAX_CHECKS = 3
    _ID = re.compile(r"[A-Za-z0-9]{22}")

    def __init__(self, context: ssl.SSLContext, plain: Callable[[str | None], str]):
        self._ssl = context
        self._plain = plain  # reduces a title, so small differences do not matter

    def find(self, track: Track) -> str | None:
        """Return a link to the song, or None if we are not sure."""
        try:
            for song_id in self._candidates(track)[:self.MAX_CHECKS]:
                link = f"https://open.spotify.com/track/{song_id}"
                title = self._get(self.PREVIEW, {"url": link}).get("title")
                if title and self._plain(title) == self._plain(track.title):
                    return link
        except (OSError, ValueError, AttributeError):
            pass  # the card then gets a search button instead
        return None

    def _candidates(self, track: Track) -> list[str]:
        if not (track.title and track.artist):
            return []
        found = self._get(self.LOOKUP, {"artist_name": track.artist,
                                        "release_name": track.album or "",
                                        "track_name": track.title})
        ids = [i for match in found for i in match.get("spotify_track_ids") or []]
        return [i for i in dict.fromkeys(ids) if self._ID.fullmatch(i)]

    def _get(self, url: str, values: dict):
        request = urllib.request.Request(f"{url}?{urllib.parse.urlencode(values)}",
                                         headers={"User-Agent": "now-playing-card/1.0"})
        with urllib.request.urlopen(request, timeout=self.TIMEOUT,
                                    context=self._ssl) as reply:
            return json.load(reply)
