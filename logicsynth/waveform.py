"""Ve dang song so (SVG) tu ket qua mo phong thoi gian."""
from __future__ import annotations

from html import escape
from typing import Mapping, Sequence


def waveform_svg(waves: Mapping[str, Sequence[tuple[int, int]]], title: str = "",
                 t_end: int | None = None, unit: int = 46) -> str:
    """waves: ten tin hieu -> [(thoi diem, gia tri)] (diem doi gia tri)."""
    last = max((ev[-1][0] for ev in waves.values() if ev), default=0)
    T = t_end if t_end is not None else last + 2
    left, row = 110, 38
    W = left + T * unit + 20
    H = 34 + row * len(waves) + 24
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
           f'font-family="DejaVu Sans, Arial, sans-serif" font-size="12">',
           '<rect width="100%" height="100%" fill="white"/>']
    if title:
        out.append(f'<text x="8" y="16" font-weight="bold">{escape(title)}</text>')
    for t in range(T + 1):
        x = left + t * unit
        out.append(f'<line x1="{x}" y1="24" x2="{x}" y2="{H - 18}" stroke="#e2e8f0"/>')
        out.append(f'<text x="{x}" y="{H - 5}" text-anchor="middle" fill="#64748b">{t}</text>')
    for k, (name, ev) in enumerate(waves.items()):
        y0 = 34 + k * row
        hi, lo = y0 + 4, y0 + row - 12
        out.append(f'<text x="{left - 8}" y="{(hi + lo) / 2 + 4}" text-anchor="end">{escape(name)}</text>')
        pts = []
        v = ev[0][1] if ev else 0
        pts.append((left, hi if v else lo))
        for t, nv in ev[1:]:
            x = left + t * unit
            pts.append((x, hi if v else lo))
            pts.append((x, hi if nv else lo))
            v = nv
        pts.append((left + T * unit, hi if v else lo))
        color = "#dc2626" if name == "f" else "#1d4ed8"
        d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2"/>')
    out.append("</svg>")
    return "\n".join(out)
