"""Pictures of words, offline: a dog for "dog", a red circle for "red".

They come from a data package with its own licence – by default
``ovos-teacher-data-pictures`` (Twemoji, CC BY 4.0) – found through
teacher-core's ``ovos.teacher.data`` entry point, never from this code.
Without it the course works as before, without pictures.

The course says which picture goes with a concept (``pictures:`` in
course.yaml, by the picture's Unicode name). A picture is put on the board
above the word, big, since Emkay can't be tapped yet: the child says or
types what it is.
"""
import gzip
import os
import re
from html import escape
from typing import Dict, Optional

from ovos_teacher_core import board as _board

DATA_NAME = "pictures"


class Pictures:
    def __init__(self, path: Optional[str] = None):
        if path is None:
            try:
                from ovos_teacher_core.data import get
                found = get(DATA_NAME)
            except Exception:  # noqa: BLE001
                found = None
            path = found["path"] if found else None
        self.path = path
        self._svg: Optional[Dict[str, str]] = None

    @property
    def available(self) -> bool:
        return bool(self.path) and os.path.isfile(os.path.join(self.path, "pictures.tsv.gz"))

    def svg(self, name: str) -> Optional[str]:
        """The picture by its name ("dog", "red apple"), or None."""
        if not name or not self.available:
            return None
        if self._svg is None:
            self._svg = {}
            with gzip.open(os.path.join(self.path, "pictures.tsv.gz"), "rt", encoding="utf-8") as f:
                for line in f:
                    parts = line.rstrip("\n").split("\t")
                    if len(parts) >= 4:
                        self._svg[parts[0]] = parts[3]
        return self._svg.get(name.lower())


def place(svg: str, x: float, y: float, size: float) -> str:
    """The picture drawn at (x, y), ``size`` wide and high, inside another SVG –
    as a group, which every SVG renderer draws (a nested <svg> is not)."""
    m = re.search(r'viewBox="([\d.\s-]+)"', svg)
    vx, vy, vw, vh = (float(v) for v in m.group(1).split()) if m else (0, 0, 36, 36)
    scale = size / max(vw, vh)
    dx, dy = x + (size - vw * scale) / 2 - vx * scale, y + (size - vh * scale) / 2 - vy * scale
    inner = re.sub(r"^\s*<svg[^>]*>|</svg>\s*$", "", svg)
    return f'<g transform="translate({dx:.1f} {dy:.1f}) scale({scale:.3f})">{inner}</g>'


def board_svg(board: dict, picture: str, width: int = 960, height: int = 600) -> str:
    """The board with a picture: the picture big at the top, the word (or the
    question) under it, and the line being said."""
    font = 'font-family="DejaVu Sans, Arial, sans-serif"'
    size = 300
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
           f'<rect width="{width}" height="{height}" fill="{_board.BACKGROUND}"/>',
           f'<rect x="16" y="16" width="{width - 32}" height="{height - 32}" rx="28" fill="{_board.CARD}" '
           f'stroke="{_board.LINE}" stroke-width="3"/>',
           place(picture, (width - size) / 2, 50, size)]
    y = 50 + size + 80
    title = board.get("title") or ""
    if title:
        tsize = 64 if len(title) <= 22 else max(36, int(64 * 22 / len(title)))
        out.append(f'<text x="{width / 2}" y="{y}" {font} font-size="{tsize}" font-weight="bold" '
                   f'fill="{_board.TEXT}" text-anchor="middle">{escape(title)}</text>')
        y += 70
    current = (board.get("current") or "").strip()
    if current and current != title:
        colour = _board.AMBER if board.get("asking") else _board.ACCENT
        csize = 34 if len(current) <= 44 else max(22, int(34 * 44 / len(current)))
        out.append(f'<text x="{width / 2}" y="{min(y, height - 40)}" {font} font-size="{csize}" '
                   f'fill="{colour}" text-anchor="middle">{escape(current)}</text>')
    out.append("</svg>")
    return "".join(out)
