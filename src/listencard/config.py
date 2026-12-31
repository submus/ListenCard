from __future__ import annotations

from pathlib import Path


class Config:
    """Remembers the Discord Application ID and the sharing setting between runs."""

    # ListenCard's app on Discord. This ID is public, not a secret.
    DEFAULT_ID = "1587731443721830412"

    def __init__(self, path: Path | None = None):
        self._path = path or Path.home() / ".config/listencard/client_id"
        self._sharing_off = self._path.with_name("sharing_off")

    @staticmethod
    def is_valid(client_id: str) -> bool:
        return client_id.isascii() and client_id.isdigit() and 17 <= len(client_id) <= 20

    def load(self) -> str:
        try:
            saved = self._path.read_text().strip()
        except (OSError, ValueError):
            return self.DEFAULT_ID
        return saved if self.is_valid(saved) else self.DEFAULT_ID

    def save(self, client_id: str) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(client_id + "\n")

    @property
    def sharing(self) -> bool:
        return not self._sharing_off.exists()

    @sharing.setter
    def sharing(self, on: bool) -> None:
        if on:
            self._sharing_off.unlink(missing_ok=True)
        else:
            self._sharing_off.parent.mkdir(parents=True, exist_ok=True)
            self._sharing_off.touch()
