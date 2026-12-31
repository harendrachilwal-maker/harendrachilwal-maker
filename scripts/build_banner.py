#!/usr/bin/env python3
"""Draw the name at the top of the profile as a terminal-style banner (FIGlet "ANSI Shadow" lettering).

Two pictures are written to banner/: desk.svg (the name on one line, 820 wide) and phone.svg (two lines, 320 wide).
The colour reads on both GitHub's light and dark themes, so one picture serves both. The name comes from
profile.json. The banner only changes when the name does, so it is drawn once and committed; the scheduled job
never needs pyfiglet.

    pip install pyfiglet && python3 scripts/build_banner.py
"""

import json
import os

import pyfiglet

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLOUR = "#D77757"
BLOCK = "█"
# Each double-line corner, as the two sides of its cell that it reaches: (-1 up or +1 down, -1 left or +1 right).
CORNERS = {"╔": (1, 1), "╗": (1, -1), "╚": (-1, 1), "╝": (-1, -1)}


def lettering(words):
    rows = pyfiglet.figlet_format(words, font="ansi_shadow", width=2000).split("\n")
    rows = [r.rstrip() for r in rows if r.strip()]
    return rows


def shapes(rows, top, cell_w, cell_h):
    """SVG rects for one block of lettering whose first row starts at y = top."""
    gap = cell_w * 0.22  # each of the two shadow lines sits this far from the middle of its cell
    pen = max(0.5, cell_w * 0.14)  # how thick a shadow line is
    out = []

    def box(x1, y1, x2, y2):
        x, y, w, h = min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)
        out.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}"/>')

    def across(y, x1, x2):
        box(x1, y - pen / 2, x2, y + pen / 2)

    def down(x, y1, y2):
        box(x - pen / 2, y1, x + pen / 2, y2)

    for r, row in enumerate(rows):
        y = top + r * cell_h
        mid_y = y + cell_h / 2
        c = 0
        while c < len(row):
            ch = row[c]
            x = c * cell_w
            mid_x = x + cell_w / 2
            if ch == BLOCK:  # a run of solid cells is one rect, so no hairlines show between them
                start = c
                while c < len(row) and row[c] == BLOCK:
                    c += 1
                box(start * cell_w, y, c * cell_w, y + cell_h)
                continue
            if ch == "═":
                across(mid_y - gap, x, x + cell_w)
                across(mid_y + gap, x, x + cell_w)
            elif ch == "║":
                down(mid_x - gap, y, y + cell_h)
                down(mid_x + gap, y, y + cell_h)
            elif ch in CORNERS:
                v, h = CORNERS[ch]
                edge_y = y + cell_h if v > 0 else y
                edge_x = x + cell_w if h > 0 else x
                for side in (-1, 1):  # -1: the outer line of the corner, +1: the inner one
                    turn_x, turn_y = mid_x + side * h * gap, mid_y + side * v * gap
                    down(turn_x, turn_y - v * pen / 2, edge_y)  # starts half a pen early, so the corner is square
                    across(turn_y, turn_x - h * pen / 2, edge_x)
            c += 1

    # Where solid cells sit on top of each other, the rects above meet edge to edge and a browser shows a hairline
    # between them. One more rect down each such stack covers those joins.
    for c in range(max(len(row) for row in rows)):
        r = 0
        while r < len(rows):
            if c < len(rows[r]) and rows[r][c] == BLOCK:
                start = r
                while r < len(rows) and c < len(rows[r]) and rows[r][c] == BLOCK:
                    r += 1
                if r - start > 1:
                    box(c * cell_w, top + start * cell_h, (c + 1) * cell_w, top + r * cell_h)
                continue
            r += 1
    return "".join(out)


def banner(blocks, width):
    """blocks: the name's lines, each drawn as one row of lettering, scaled so the widest fills `width`."""
    drawn = [lettering(b) for b in blocks]
    cols = max(len(row) for rows in drawn for row in rows)
    cell_w = width / cols
    cell_h = cell_w * 2  # a terminal's cells are twice as tall as wide
    between = cell_h * 0.6
    body, y = [], 0.0
    for rows in drawn:
        body.append(shapes(rows, y, cell_w, cell_h))
        y += len(rows) * cell_h + between
    height = y - between
    style = ("<style>@keyframes arrive{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}"
             "g{animation:arrive .55s cubic-bezier(.2,.7,.2,1) both}"
             "@media (prefers-reduced-motion:reduce){g{animation:none}}</style>")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height:.0f}" '
            f'viewBox="0 0 {width} {height:.2f}">{style}<g fill="{COLOUR}">{"".join(body)}</g></svg>')


if __name__ == "__main__":
    name = json.load(open(os.path.join(ROOT, "profile.json"), encoding="utf-8"))["name"].upper()
    os.makedirs(os.path.join(ROOT, "banner"), exist_ok=True)
    for file, blocks, width in (("desk", [name], 820), ("phone", name.split(), 320)):
        with open(os.path.join(ROOT, "banner", file + ".svg"), "w", encoding="utf-8") as f:
            f.write(banner(blocks, width))
    print("drew banner/desk.svg and banner/phone.svg")
