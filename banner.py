#!/usr/bin/env python3
"""Solid block banner generator for adbx.

Renders text as a solid Unicode block banner (█ / ▓ / ░) using a built-in
5x7 bitmap font. Standard library only, Python 3.8+.

Usage:
    python3 banner.py [TEXT] [--style solid|shade|outline] [--width N]

Default text is "ADBX". Used by the `adbx banner` command and the menu.
"""

import sys

# 5x7 bitmap font. Each glyph is 7 rows of 5 chars: '#' = filled cell.
FONT = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'B': ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    'C': ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    'D': ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'I': ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    'J': ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    'K': ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'N': ["10001", "11001", "11001", "10101", "10011", "10011", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'Q': ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'V': ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    'W': ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    'X': ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    'Y': ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    'Z': ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    '0': ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    '1': ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    '2': ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    '3': ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    '4': ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    '5': ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    '6': ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    '7': ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    '8': ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    '9': ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    '!': ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    '?': ["01110", "10001", "00001", "00010", "00100", "00000", "00100"],
    '.': ["00000", "00000", "00000", "00000", "00000", "00000", "00100"],
    '-': ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    '=': ["00000", "00000", "11111", "00000", "11111", "00000", "00000"],
    ':': ["00000", "00100", "00000", "00000", "00000", "00100", "00000"],
    '/': ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    ' ': ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}

GLYPH_W = 5
GLYPH_H = 7
KERNING = 1  # blank columns between glyphs


def render_rows(text):
    """Return a list of GLYPH_H strings of '0'/'1' cells for the text."""
    glyphs = []
    for ch in text.upper():
        if ch not in FONT:
            raise ValueError("unsupported character: {!r}".format(ch))
        glyphs.append(FONT[ch])

    rows = []
    for r in range(GLYPH_H):
        parts = []
        for g in glyphs:
            parts.append(g[r])
            parts.append('0' * KERNING)
        rows.append(''.join(parts).rstrip('0') or '0')
    width = max(len(r) for r in rows)
    return [r.ljust(width, '0') for r in rows]


def make_banner(text, style="solid"):
    """Render `text` as a solid block banner string (no trailing newline)."""
    rows = render_rows(text)

    if style == "solid":
        fill, edge = "█", "▓"
    elif style == "shade":
        fill, edge = "▓", "░"
    elif style == "outline":
        fill, edge = None, "█"
    else:
        raise ValueError("unknown style: {!r}".format(style))

    h = len(rows)
    w = len(rows[0])

    def filled(r, c):
        if r < 0 or r >= h or c < 0 or c >= w:
            return False
        return rows[r][c] == '1'

    lines = []
    for r in range(h):
        line = []
        for c in range(w):
            if filled(r, c):
                if style == "outline":
                    interior = all(filled(r + dr, c + dc)
                                   for dr in (-1, 0, 1) for dc in (-1, 0, 1))
                    line.append(fill if interior else edge)
                else:
                    line.append(fill)
            else:
                line.append(" ")
        lines.append("".join(line).rstrip())

    return "\n".join(lines)


def main(argv):
    args = list(argv[1:])
    text = "ADBX"
    style = "solid"
    if args:
        text = args[0]
        args = args[1:]
    i = 0
    while i < len(args):
        if args[i] == "--style" and i + 1 < len(args):
            style = args[i + 1]
            i += 2
        elif args[i].startswith("--style="):
            style = args[i].split("=", 1)[1]
            i += 1
        else:
            print("unknown option: {}".format(args[i]), file=sys.stderr)
            return 2
        continue
    try:
        print(make_banner(text, style))
    except ValueError as e:
        print("error: {}".format(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
