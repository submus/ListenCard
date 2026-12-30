from __future__ import annotations

import asyncio
import time
import urllib.parse

from pypresence import Presence
from pypresence.exceptions import InvalidID, PyPresenceException, ServerError
from pypresence.types import ActivityType, StatusDisplayType

from .artwork import Artwork
from .track import Track


class DiscordUnavailable(Exception):
    """Discord is closed or stopped answering. Trying again later may work."""


class BadClientID(Exception):
    """Discord does not know this Application ID."""


class DiscordStatus:
    """Sets and clears the "Listening to" status in the Discord desktop app."""

    # The icon of Apple's own Music app, from its App Store page.
    ICON = ("https://is1-ssl.mzstatic.com/image/thumb/Purple221/v4/ef/cf/1e/"
            "efcf1ef2-c20a-0363-c9eb-4f1de6bad7ec/"
            "musicValkyrie-0-0-1x_U007epad-0-1-0-85-220.png/512x512bb.jpg")
    MAX_LINK = 256         # characters Discord takes for a link on text or a picture
    MAX_BUTTON_LINK = 512

    def __init__(self, client_id: str):
        self._client_id = client_id
        self._rpc: Presence | None = None

    def show(self, track: Track, artwork: Artwork) -> None:
        start = end = None
        if track.position is not None and track.duration:
            start = int(time.time() - track.position)
            end = int(start + track.duration)
        self._send(lambda rpc: rpc.update(
            activity_type=ActivityType.LISTENING,
            status_display_type=StatusDisplayType.DETAILS,
            details=self._fit(track.title),
            details_url=self._link(artwork.link),
            state=self._fit(track.artist),
            state_url=self._link(artwork.artist_link),
            large_image=artwork.image or self.ICON,
            large_text=self._fit(track.album),
            large_url=self._link(artwork.album_link),
            small_image=self.ICON if artwork.image else None,
            small_text="Apple Music" if artwork.image else None,
            buttons=self._buttons(track, artwork),
            start=start,
            end=end,
        ))

    def clear(self) -> None:
        self._send(lambda rpc: rpc.clear())

    def close(self) -> None:
        """Disconnect. Discord removes the status when this happens."""
        rpc, self._rpc = self._rpc, None
        if rpc is None:
            return
        try:
            if rpc.sock_writer is not None:
                rpc.sock_writer.close()
                # On Windows this is a plain transport, which has no wait_closed.
                closed = getattr(rpc.sock_writer, "wait_closed", None)
                rpc.loop.run_until_complete(closed() if closed else asyncio.sleep(0.05))
        except OSError:
            pass
        finally:
            rpc.loop.close()

    def _send(self, action) -> None:
        try:
            if self._rpc is None:
                self._rpc = Presence(self._client_id, connection_timeout=5,
                                     response_timeout=5)
                # Not rpc.connect(): it leaks an event loop on every attempt.
                self._rpc.loop.run_until_complete(self._rpc.handshake())
            action(self._rpc)
        except InvalidID:
            self.close()
            raise BadClientID(f"Discord does not know the Application ID {self._client_id}.")
        except ServerError as error:
            # Discord is fine but refused this song, so retrying will not help.
            print(f"Discord refused this update: {error}", flush=True)
        except (PyPresenceException, OSError, ValueError) as error:
            self.close()
            raise DiscordUnavailable(str(error))

    @classmethod
    def _buttons(cls, track: Track, artwork: Artwork) -> list[dict] | None:
        """Up to two buttons. Discord shows them to other people, not to you."""
        words = urllib.parse.quote(f"{track.title} {track.artist or ''}".strip(), safe="")
        buttons = [("Play on Apple Music", artwork.link),
                   ("Find on Spotify", f"https://open.spotify.com/search/{words}")]
        return [{"label": label, "url": url} for label, url in buttons
                if url and len(url) <= cls.MAX_BUTTON_LINK] or None

    @classmethod
    def _link(cls, url: str | None) -> str | None:
        return url if url and len(url) <= cls.MAX_LINK else None

    @staticmethod
    def _fit(text: str | None) -> str | None:
        """Discord only takes text of 2 to 128 characters."""
        if not text:
            return None
        return text[:127] + "…" if len(text) > 128 else text.ljust(2, "\u200b")
