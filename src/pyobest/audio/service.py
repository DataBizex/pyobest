"""Audio service with three channels: effects, music and a reserved narration channel.

Pyobest ships sound effects only. The narration channel exists so voice-over can
be added later without changing callers; it is hidden from the settings and off.
Missing sound files, missing audio devices or a missing Qt multimedia module must
never raise: every call quietly does nothing in that case.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SOUNDS_DIR = Path(__file__).parent / "sounds"
EXTENSIONS = (".wav",)

# One short effect per key event (made by tools/make_sounds.py).
EFFECTS = (
    "run",
    "success",
    "almost",
    "error",
    "hint",
    "level_complete",
    "rank_up",
    "review_done",
    "click",
)


@dataclass
class Channel:
    name: str
    volume: float = 0.8
    enabled: bool = True
    hidden: bool = False
    _players: dict[str, Any] = field(default_factory=dict)


class AudioService:
    def __init__(self, sounds_dir: Path | None = None) -> None:
        self.sounds_dir = sounds_dir or SOUNDS_DIR
        self.channels = {
            "effects": Channel("effects", 0.7),
            "music": Channel("music", 0.4, enabled=False),
            "narration": Channel("narration", 0.9, enabled=False, hidden=True),
        }
        self.played: list[tuple[str, str]] = []  # (channel, name), for tests and debugging

    def visible_channels(self) -> list[Channel]:
        return [c for c in self.channels.values() if not c.hidden]

    def set_volume(self, channel: str, volume: float) -> None:
        if channel in self.channels:
            self.channels[channel].volume = max(0.0, min(1.0, volume))

    def set_enabled(self, channel: str, enabled: bool) -> None:
        if channel in self.channels:
            self.channels[channel].enabled = enabled

    def find(self, name: str) -> Path | None:
        for ext in EXTENSIONS:
            path = self.sounds_dir / f"{name}{ext}"
            if path.is_file():
                return path
        return None

    def play_effect(self, name: str) -> bool:
        return self._play("effects", name)

    def play_music(self, name: str) -> bool:
        return self._play("music", name)

    def play_narration(self, name: str) -> bool:
        """Reserved for future voice-over. Off by default."""
        return self._play("narration", name)

    def _play(self, channel_name: str, name: str) -> bool:
        channel = self.channels[channel_name]
        if not channel.enabled:
            return False
        path = self.find(name)
        if path is None:
            return False
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtMultimedia import QSoundEffect

            player = channel._players.get(name)
            if player is None:
                player = QSoundEffect()
                player.setSource(QUrl.fromLocalFile(str(path)))
                channel._players[name] = player
            player.setVolume(channel.volume)
            player.play()
            self.played.append((channel_name, name))
            return True
        except Exception:  # noqa: BLE001 - audio problems never break the game
            return False
