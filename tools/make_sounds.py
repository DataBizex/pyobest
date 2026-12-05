"""Generate the short sound effects in src/pyobest/audio/sounds/.

Small synthesized tones made with the standard library only (a sine with a soft
second harmonic and a short decay), so nothing is downloaded and there are no license
questions. One effect per key event: run, success, almost, error, hint, level complete,
rank up, review done and click. The audio service lists the same names (EFFECTS).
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
    "rank_up": [(523, 0.09), (659, 0.09), (784, 0.09), (1047, 0.12), (1319, 0.3)],
    "review_done": [(784, 0.1), (1047, 0.22)],
}


def tone(freq: float, seconds: float, volume: float = 0.32) -> list[int]:
    n = int(RATE * seconds)
    out = []
    for i in range(n):
        t = i / RATE
        # Quick attack, gentle exponential decay and a short fade at the end (no clicks).
        env = min(1.0, i / (RATE * 0.005)) * min(1.0, (n - i) / (RATE * 0.02))
        env *= math.exp(-3.0 * t / max(seconds, 0.05))
        wave_ = math.sin(2 * math.pi * freq * t) + 0.25 * math.sin(4 * math.pi * freq * t)
        out.append(int(32767 * volume * env * wave_ / 1.25))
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
