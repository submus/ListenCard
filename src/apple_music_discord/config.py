from __future__ import annotations

from pathlib import Path


class Config:
    """Remembers the Discord Application ID between runs."""

    # The "Apple Music" app on Discord. This ID is public, not a secret.
    DEFAULT_ID = "1587731443721830412"

    def __init__(self, path: Path | None = None):
        self._path = path or Path.home() / ".config/apple-music-discord/client_id"

    @staticmethod
    def is_valid(client_id: str) -> bool:
        return client_id.isascii() and client_id.isdigit() and 17 <= len(client_id) <= 20

    def load(self) -> str:
        try:
            saved = self._path.read_text().strip()
        except OSError:
            return self.DEFAULT_ID
        return saved if self.is_valid(saved) else self.DEFAULT_ID

    def save(self, client_id: str) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(client_id + "\n")
