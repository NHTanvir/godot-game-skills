#!/usr/bin/env python3
"""Draw a placeholder PNG: a labelled sprite, a checked tile or a UI box. Standard library only.

Exit codes: 0 written, 2 wrong use or the file can't be written.
"""

import argparse
import re
import struct
import sys
import zlib
from pathlib import Path

MAX_SIDE = 2048
# 3x5 pixel font. Each letter is five rows of three bits.
_GLYPHS = """
A 25755 B 65656 C 34443 D 65556 E 74647 F 74644 G 34553 H 55755 I 72227 J 11152 K 55655 L 44447
M 57755 N 65555 O 25552 P 65644 Q 25563 R 65655 S 34216 T 72222 U 55557 V 55552 W 55775 X 55255
Y 55222 Z 71247 0 75557 1 26227 2 71747 3 71717 4 55711 5 74717 6 74757 7 71122 8 75757 9 75717
- 00700 _ 00007 . 00002 ! 22202 ? 71202 + 02720
""".split()
FONT = {_GLYPHS[i]: [int(c) for c in _GLYPHS[i + 1]] for i in range(0, len(_GLYPHS), 2)}

Color = tuple[int, int, int, int]


def parse_color(text: str) -> Color:
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a colour like #3366ff or #3366ffcc")
    value = bytes.fromhex(text.lstrip("#"))
    return (value[0], value[1], value[2], value[3] if len(value) == 4 else 255)


def parse_size(text: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d{1,5})(?:x(\d{1,5}))?", text)
    if not match:
        raise argparse.ArgumentTypeError(f"{text!r} is not a size like 32 or 32x48")
    size = (int(match[1]), int(match[2] or match[1]))
    if min(size) < 1 or max(size) > MAX_SIDE:
        raise argparse.ArgumentTypeError(f"sides must be 1 to {MAX_SIDE} pixels")
    return size


def shade(color: Color, factor: float) -> Color:
    r, g, b = (min(255, round(c * factor)) for c in color[:3])
    return (r, g, b, color[3])


class Canvas:
    def __init__(self, width: int, height: int):
        self.width, self.height = width, height
        self.pixels = bytearray(width * height * 4)

    def rect(self, x: int, y: int, width: int, height: int, color: Color) -> None:
        left, right = max(0, x), min(self.width, x + width)
        if left >= right:
            return
        row = bytes(color) * (right - left)
        for line in range(max(0, y), min(self.height, y + height)):
            start = (line * self.width + left) * 4
            self.pixels[start : start + len(row)] = row

    def label(self, text: str, color: Color) -> bool:
        """Centre the text as large as it fits. Return False when there is no room."""
        text = text.upper()
        columns = len(text) * 4 - 1
        scale = min((self.width - 4) // columns, (self.height - 4) // 5)
        if scale < 1:
            return False
        left, top = (self.width - columns * scale) // 2, (self.height - 5 * scale) // 2
        for index, char in enumerate(text):
            for row, bits in enumerate(FONT.get(char, [0] * 5)):
                for column in range(3):
                    if bits & (4 >> column):
                        x = left + (index * 4 + column) * scale
                        self.rect(x, top + row * scale, scale, scale, color)
        return True

    def png(self) -> bytes:
        def chunk(kind: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

        stride = self.width * 4
        rows = b"".join(b"\0" + self.pixels[y * stride : (y + 1) * stride] for y in range(self.height))
        header = struct.pack(">IIBBBBB", self.width, self.height, 8, 6, 0, 0, 0)
        return (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(rows, 9))
            + chunk(b"IEND", b"")
        )


def draw(kind: str, size: tuple[int, int], color: Color, label: str = "") -> tuple[bytes, bool]:
    width, height = size
    canvas = Canvas(width, height)
    edge = max(1, min(size) // 16)
    if kind == "tile":
        canvas.rect(0, 0, width, height, color)
        half_w, half_h = width // 2, height // 2
        canvas.rect(half_w, 0, width - half_w, half_h, shade(color, 0.85))
        canvas.rect(0, half_h, half_w, height - half_h, shade(color, 0.85))
    else:
        canvas.rect(0, 0, width, height, shade(color, 0.55))
        canvas.rect(edge, edge, width - 2 * edge, height - 2 * edge, color)
        if kind == "ui":
            canvas.rect(edge, edge, width - 2 * edge, edge, shade(color, 1.35))
        elif min(size) >= 8:
            for x in (0, width - edge):  # clear corners give the sprite a rounder look
                for y in (0, height - edge):
                    canvas.rect(x, y, edge, edge, (0, 0, 0, 0))
    light = sum(color[:3]) > 380
    fits = canvas.label(label, (20, 20, 20, 255) if light else (255, 255, 255, 255)) if label else True
    return canvas.png(), fits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="make_placeholder.py", description="Draw a placeholder PNG.")
    parser.add_argument("kind", choices=["sprite", "tile", "ui"])
    parser.add_argument("output", help="the .png file to write")
    parser.add_argument("--size", type=parse_size, default=(32, 32), help="32 or 32x48 (default 32)")
    parser.add_argument("--color", type=parse_color, default=(51, 102, 204, 255), help="#rrggbb or #rrggbbaa")
    parser.add_argument("--label", default="", help="short text, A-Z 0-9 - _ . ! ? +")
    parser.add_argument("--force", action="store_true", help="replace an existing file")
    args = parser.parse_args(argv)
    output = Path(args.output)
    if output.suffix.lower() != ".png":
        parser.error("the output must end in .png")
    if unknown := sorted(set(args.label.upper()) - set(FONT) - {" "}):
        parser.error(f"the label font has no {' '.join(unknown)}")
    if output.exists() and not args.force:
        parser.error(f"{output} exists, use --force to replace it")
    data, fits = draw(args.kind, args.size, args.color, args.label)
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
    except OSError as error:
        print(f"make_placeholder: {error}", file=sys.stderr)
        return 2
    if not fits:
        print("make_placeholder: the label does not fit and was left out", file=sys.stderr)
    print(f"{output} {args.size[0]}x{args.size[1]} {len(data)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
