#!/usr/bin/env python3
"""Make a retro sound effect as a 16-bit mono WAV file. Standard library only.

The same preset and seed always give the same file. Exit codes: 0 written, 2 wrong use.
"""

import argparse
import io
import math
import random
import sys
import wave
from dataclasses import dataclass, replace
from pathlib import Path

RATE = 44100


@dataclass(frozen=True)
class Sound:
    shape: str  # square, saw, sine or noise
    start: float  # Hz
    end: float  # Hz
    attack: float  # seconds
    hold: float
    decay: float
    vibrato: float = 0.0  # share of the pitch
    jump: float = 1.0  # pitch factor for the second half, as in a coin sound


PRESETS = {
    "jump": Sound("square", 220, 620, 0.01, 0.08, 0.16),
    "coin": Sound("square", 880, 880, 0.0, 0.10, 0.22, jump=1.5),
    "hit": Sound("noise", 900, 180, 0.0, 0.03, 0.14),
    "laser": Sound("saw", 1400, 180, 0.0, 0.05, 0.18),
    "explosion": Sound("noise", 420, 40, 0.0, 0.12, 0.65),
    "select": Sound("sine", 520, 520, 0.005, 0.05, 0.06, vibrato=0.02),
}


def vary(sound: Sound, seed: int) -> Sound:
    """Seed 0 is the plain preset. Other seeds move pitch and length a little."""
    if seed == 0:
        return sound
    rng = random.Random(seed)
    pitch, length = rng.uniform(0.75, 1.3), rng.uniform(0.8, 1.25)
    return replace(
        sound,
        start=sound.start * pitch,
        end=sound.end * pitch * rng.uniform(0.9, 1.1),
        hold=sound.hold * length,
        decay=sound.decay * length,
    )


def samples(sound: Sound, volume: float = 0.5, seed: int = 0) -> list[int]:
    rng = random.Random(seed)
    total = sound.attack + sound.hold + sound.decay
    count = round(total * RATE)
    phase, noise, result = 0.0, rng.uniform(-1, 1), []
    for n in range(count):
        time = n / RATE
        pitch = sound.start * (sound.end / sound.start) ** (n / count)
        if n >= count * 0.3:
            pitch *= sound.jump
        pitch *= 1 + sound.vibrato * math.sin(math.tau * 12 * time)
        phase += pitch / RATE
        if phase >= 1:
            phase -= 1
            noise = rng.uniform(-1, 1)
        value = {
            "square": 1.0 if phase < 0.5 else -1.0,
            "saw": 2 * phase - 1,
            "sine": math.sin(math.tau * phase),
            "noise": noise,
        }[sound.shape]
        if time < sound.attack:
            level = time / sound.attack
        elif time < sound.attack + sound.hold:
            level = 1.0
        else:
            level = max(0.0, (total - time) / sound.decay)
        result.append(round(value * level * volume * 32767))
    return result


def wav(data: list[int]) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(b"".join(value.to_bytes(2, "little", signed=True) for value in data))
    return buffer.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sfx.py", description="Make a retro sound effect as a WAV file.")
    parser.add_argument("preset", choices=sorted(PRESETS))
    parser.add_argument("output", help="the .wav file to write")
    parser.add_argument("--seed", type=int, default=0, help="0 is the plain preset, others are variations")
    parser.add_argument("--volume", type=float, default=0.5, help="0 to 1 (default 0.5)")
    parser.add_argument("--force", action="store_true", help="replace an existing file")
    args = parser.parse_args(argv)
    output = Path(args.output)
    if output.suffix.lower() != ".wav":
        parser.error("the output must end in .wav")
    if not 0 < args.volume <= 1:
        parser.error("--volume must be above 0 and at most 1")
    if output.exists() and not args.force:
        parser.error(f"{output} exists, use --force to replace it")
    data = samples(vary(PRESETS[args.preset], args.seed), args.volume, args.seed)
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(wav(data))
    except OSError as error:
        print(f"sfx: {error}", file=sys.stderr)
        return 2
    print(f"{output} {len(data) / RATE:.2f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
