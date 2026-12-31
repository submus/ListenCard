from __future__ import annotations

import ssl
import urllib.request

import certifi


class Web:
    """Reads from the web, only over HTTPS and never more than a sensible amount."""

    MAX_BYTES = 10_000_000

    def __init__(self):
        # A packaged app cannot rely on finding the certificates of the system.
        self._ssl = ssl.create_default_context()
        self._ssl.load_verify_locations(certifi.where())

    def get(self, url: str, timeout: float) -> bytes:
        """Return the reply. Raises OSError or ValueError if that fails."""
        self._check(url)  # urlopen would also open files on this computer
        request = urllib.request.Request(url, headers={"User-Agent": "ListenCard"})
        with urllib.request.urlopen(request, timeout=timeout, context=self._ssl) as reply:
            self._check(reply.url)  # it may have sent us somewhere else
            data = reply.read(self.MAX_BYTES + 1)
        if len(data) > self.MAX_BYTES:
            raise ValueError("The reply is too large.")
        return data

    @staticmethod
    def _check(url: str) -> None:
        if not url.startswith("https://"):
            raise ValueError("Only https links are allowed.")
