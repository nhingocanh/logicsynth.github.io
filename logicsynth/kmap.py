"""Bia Karnaugh (den 6 bien) va ve cac nhom gop duoi dang SVG.

Bo tri: cac bien dau (n > 4) chon "trang" bia 4 bien; tiep theo la bien
hang, cuoi cung la bien cot. Nhan hang/cot theo ma Gray (muc 3.7.2) nen
hai o ke nhau (ke ca cuon vong) khac dung mot bien.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from html import escape
from typing import Sequence

from .boolfunc import BoolFunction
from .cube import Cube

PALETTE = ["#2563eb", "#dc2626", "#16a34a", "#9333ea", "#ea580c",
           "#0891b2", "#be185d", "#4d7c0f", "#7c2d12", "#1e3a8a"]


def gray(k: int) -> list[int]:
    """Ma Gray k bit: g(i) = i XOR (i >> 1)."""
    return [i ^ (i >> 1) for i in range(1 << k)]


@dataclass
class KMapLayout:
    n: int
    page_vars: int
    row_vars: int
    col_vars: int
    names: list[str]
    pages: list[int] = field(default_factory=list)     # gia tri bien trang
    rows: list[int] = field(default_factory=list)      # gia tri Gray cua hang
    cols: list[int] = field(default_factory=list)

    def minterm(self, page: int, r: int, c: int) -> int:
        return ((self.pages[page] << (self.row_vars + self.col_vars))
                | (self.rows[r] << self.col_vars) | self.cols[c])


def layout(n: int, names: Sequence[str]) -> KMapLayout:
    if not 1 <= n <= 6:
        raise ValueError("bia Karnaugh ho tro 1..6 bien")
    page = max(0, n - 4)
    rest = n - page
    rv = rest // 2
    cv = rest - rv
    lay = KMapLayout(n, page, rv, cv, list(names))
    lay.pages = gray(page) if page else [0]
    lay.rows = gray(rv) if rv else [0]
    lay.cols = gray(cv)
    return lay


def _intervals(idx: list[int], size: int) -> list[tuple[int, int]]:
    """Tach tap chi so (tren vong tron do dai size) thanh cac doan lien tiep."""
    s = set(idx)
    if len(s) == size:
        return [(0, size - 1)]
    runs: list[tuple[int, int]] = []
    i = 0
    while i < size:
        if i in s:
            j = i
            while j + 1 < size and j + 1 in s:
                j += 1
            runs.append((i, j))
            i = j + 1
        else:
            i += 1
    return runs


def group_rects(lay: KMapLayout, cube: Cube) -> list[tuple[int, int, int, int, int]]:
    """Cac hinh chu nhat (trang, r0, r1, c0, c1) bieu dien nhom cua cube."""
    out = []
    for p in range(len(lay.pages)):
        rows = [r for r in range(len(lay.rows))
                if any(cube.contains_minterm(lay.minterm(p, r, c)) for c in range(len(lay.cols)))]
        cols = [c for c in range(len(lay.cols))
                if any(cube.contains_minterm(lay.minterm(p, r, c)) for r in range(len(lay.rows)))]
        if not rows or not cols:
            continue
        for r0, r1 in _intervals(rows, len(lay.rows)):
            for c0, c1 in _intervals(cols, len(lay.cols)):
                out.append((p, r0, r1, c0, c1))
    return out


def kmap_data(f: BoolFunction, groups: Sequence[Cube] = ()) -> dict:
    """Du lieu JSON cho giao dien."""
    lay = layout(f.n, f.names)
    cells = [[[{"m": lay.minterm(p, r, c), "v": f.value(lay.minterm(p, r, c))}
               for c in range(len(lay.cols))] for r in range(len(lay.rows))]
             for p in range(len(lay.pages))]
    return {
        "n": f.n,
        "page_vars": f.names[:lay.page_vars],
        "row_vars": f.names[lay.page_vars:lay.page_vars + lay.row_vars],
        "col_vars": f.names[lay.page_vars + lay.row_vars:],
        "pages": [format(v, f"0{lay.page_vars}b") if lay.page_vars else "" for v in lay.pages],
        "rows": [format(v, f"0{lay.row_vars}b") if lay.row_vars else "" for v in lay.rows],
        "cols": [format(v, f"0{lay.col_vars}b") for v in lay.cols],
        "cells": cells,
        "groups": [{"cube": str(g), "rects": group_rects(lay, g)} for g in groups],
    }


def kmap_svg(f: BoolFunction, groups: Sequence[Cube] = (), cell: int = 46,
             labels: Sequence[str] | None = None) -> str:
    """Ve bia Karnaugh kem cac nhom (SVG doc lap)."""
    lay = layout(f.n, f.names)
    nr, nc = len(lay.rows), len(lay.cols)
    left, top = 70, 58
    page_w = left + nc * cell + 30
    W = page_w * len(lay.pages) + 10
    per_row = max(1, int((W - 10) // 140))
    H = top + nr * cell + 30 + (22 * ((len(groups) + per_row - 1) // per_row) if groups else 0)
    rv = "".join(f.names[lay.page_vars:lay.page_vars + lay.row_vars])
    cv = "".join(f.names[lay.page_vars + lay.row_vars:])
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
           f'viewBox="0 0 {W} {H}" font-family="DejaVu Sans, Arial, sans-serif" font-size="14">',
           '<rect width="100%" height="100%" fill="white"/>']
    for p in range(len(lay.pages)):
        ox = p * page_w
        if lay.page_vars:
            pv = "".join(f.names[:lay.page_vars])
            out.append(f'<text x="{ox + left + nc * cell / 2}" y="16" text-anchor="middle" '
                       f'font-weight="bold">{escape(pv)} = {format(lay.pages[p], f"0{lay.page_vars}b")}</text>')
        # nhan
        out.append(f'<text x="{ox + left - 8}" y="{top - 8}" text-anchor="end" font-size="12" '
                   f'fill="#444">{escape(rv)}\\{escape(cv)}</text>')
        for c in range(nc):
            out.append(f'<text x="{ox + left + c * cell + cell / 2}" y="{top - 8}" '
                       f'text-anchor="middle" fill="#444">{format(lay.cols[c], f"0{lay.col_vars}b")}</text>')
        for r in range(nr):
            lab = format(lay.rows[r], f"0{lay.row_vars}b") if lay.row_vars else ""
            out.append(f'<text x="{ox + left - 8}" y="{top + r * cell + cell / 2 + 5}" '
                       f'text-anchor="end" fill="#444">{lab}</text>')
        # o
        for r in range(nr):
            for c in range(nc):
                m = lay.minterm(p, r, c)
                v = f.value(m)
                x, y = ox + left + c * cell, top + r * cell
                fill = "#fef9c3" if v == "1" else ("#f1f5f9" if v == "-" else "white")
                out.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" '
                           f'fill="{fill}" stroke="#94a3b8"/>')
                txt = {"1": "1", "-": "X", "0": "0"}[v]
                col = "#111" if v != "0" else "#cbd5e1"
                out.append(f'<text x="{x + cell / 2}" y="{y + cell / 2 + 5}" text-anchor="middle" '
                           f'fill="{col}" font-weight="{"bold" if v == "1" else "normal"}">{txt}</text>')
                out.append(f'<text x="{x + cell - 3}" y="{y + 11}" text-anchor="end" '
                           f'font-size="9" fill="#94a3b8">{m}</text>')
        out.append(f'<rect x="{ox + left}" y="{top}" width="{nc * cell}" height="{nr * cell}" '
                   f'fill="none" stroke="#334155" stroke-width="1.5"/>')
    # nhom
    for gi, g in enumerate(groups):
        color = PALETTE[gi % len(PALETTE)]
        inset = 4 + (gi % 4) * 3
        for p, r0, r1, c0, c1 in group_rects(lay, g):
            ox = p * page_w
            x = ox + left + c0 * cell + inset
            y = top + r0 * cell + inset
            w = (c1 - c0 + 1) * cell - 2 * inset
            h = (r1 - r0 + 1) * cell - 2 * inset
            out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{color}" '
                       f'fill-opacity="0.10" stroke="{color}" stroke-width="2.5"/>')
    if groups:
        names = list(labels) if labels else [g.to_expr(f.names) for g in groups]
        for gi, txt in enumerate(names):
            color = PALETTE[gi % len(PALETTE)]
            x = 10 + (gi % per_row) * 140
            y = top + nr * cell + 26 + (gi // per_row) * 22
            out.append(f'<rect x="{x}" y="{y - 11}" width="14" height="14" rx="3" fill="{color}"/>')
            out.append(f'<text x="{x + 20}" y="{y + 1}">{escape(txt)}</text>')
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    f = BoolFunction.from_minterms(4, [0, 1, 4, 5, 6, 7, 13, 14, 15])
    print(group_rects(layout(4, f.names), Cube.from_str("0-0-")))
    # >>> [(0, 0, 1, 0, 1)]
