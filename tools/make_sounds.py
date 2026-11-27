"""Generate the short placeholder sound effects in src/pyobest/audio/sounds/.

Plain sine-tone blips made with the standard library, so there are no license
questions. Replace them with real sound design later.
"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src" / "pyobest" / "audio" / "sounds"
RATE = 22050

# name -> list of (frequency Hz, duration s)
SOUNDS = {
    "run": [(520, 0.06), (660, 0.06)],
    "success": [(660, 0.08), (880, 0.08), (1320, 0.14)],
    "almost": [(660, 0.08), (740, 0.12)],
    "error": [(330, 0.1), (250, 0.16)],
    "hint": [(990, 0.07), (1180, 0.09)],
    "level_complete": [(523, 0.1), (659, 0.1), (784, 0.1), (1047, 0.25)],
    "click": [(1200, 0.03)],
}


def tone(freq: float, seconds: float, volume: float = 0.35) -> list[int]:
    n = int(RATE * seconds)
    out = []
    for i in range(n):
        env = min(1.0, i / (RATE * 0.005)) * min(1.0, (n - i) / (RATE * 0.02))
        out.append(int(32767 * volume * env * math.sin(2 * math.pi * freq * i / RATE)))
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, notes in SOUNDS.items():
        samples: list[int] = []
        for freq, dur in notes:
            samples += tone(freq, dur)
        with wave.open(str(OUT / f"{name}.wav"), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(RATE)
            wav.writeframes(struct.pack(f"<{len(samples)}h", *samples))
        print(f"wrote {name}.wav")


if __name__ == "__main__":
    main()
