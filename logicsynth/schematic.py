"""Ve so do mach (SVG) cho netlist to hop.

Bo tri theo tang: dau vao o cot 0, cong o cot = do sau cua no. Trong moi
cot, cong duoc sap theo trong tam (barycenter) tung do cac dau vao de giam
so diem cat. Day noi dang gap khuc vuong goc, moi day mot "kenh" doc rieng.
"""
from __future__ import annotations

from html import escape

from .netlist import Netlist

GW, PIN = 46, 13          # be rong cong, khoang cach chan vao


def _gate_shape(typ: str, x: float, y: float, h: float) -> str:
    """Hinh cong tai (x, y) = goc tren trai, cao h, rong GW."""
    w = GW
    bubble = typ in ("NAND", "NOR", "NOT")
    body_w = w - (8 if bubble else 0)
    s = 'fill="white" stroke="#0f172a" stroke-width="1.6"'
    out = []
    if typ in ("AND", "NAND"):
        r = h / 2
        out.append(f'<path d="M{x},{y} H{x + body_w - r} A{r},{r} 0 0 1 {x + body_w - r},{y + h} '
                   f'H{x} Z" {s}/>')
    elif typ in ("OR", "NOR", "XOR"):
        out.append(f'<path d="M{x},{y} Q{x + body_w * 0.55},{y} {x + body_w},{y + h / 2} '
                   f'Q{x + body_w * 0.55},{y + h} {x},{y + h} Q{x + body_w * 0.28},{y + h / 2} {x},{y} Z" {s}/>')
        if typ == "XOR":
            out.append(f'<path d="M{x - 6},{y} Q{x + body_w * 0.28 - 6},{y + h / 2} {x - 6},{y + h}" '
                       f'fill="none" stroke="#0f172a" stroke-width="1.6"/>')
    elif typ in ("NOT", "BUF"):
        out.append(f'<path d="M{x},{y} L{x + body_w},{y + h / 2} L{x},{y + h} Z" {s}/>')
    else:   # hang so
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" {s}/>')
        out.append(f'<text x="{x + w / 2}" y="{y + h / 2 + 4}" text-anchor="middle" '
                   f'font-size="11">{"1" if typ == "CONST1" else "0"}</text>')
    if bubble:
        out.append(f'<circle cx="{x + body_w + 4}" cy="{y + h / 2}" r="4" {s}/>')
    return "".join(out)


def schematic_svg(nl: Netlist, title: str = "") -> str:
    order = nl.topo_order()
    lv = nl.levels()
    max_lv = max((lv[g.name] for g in order), default=0)
    col_gap = 150
    x_of = lambda L: 30 + L * col_gap          # noqa: E731
    pos: dict[str, tuple[float, float]] = {}   # tin hieu -> (x dau ra, y dau ra)
    height: dict[str, float] = {}
    # dau vao
    y = 50.0
    for i in nl.inputs:
        pos[i] = (x_of(0) + 30, y)
        y += 34
    # cong theo tang
    by_lv: dict[int, list] = {}
    for g in order:
        by_lv.setdefault(lv[g.name], []).append(g)
    ymax = y
    for L in range(1, max_lv + 1):
        gs = by_lv.get(L, [])
        gs.sort(key=lambda g: sum(pos[i][1] for i in g.inputs) / max(1, len(g.inputs)))
        cur = 40.0
        for g in gs:
            h = max(28.0, PIN * (len(g.inputs) + 1))
            want = sum(pos[i][1] for i in g.inputs) / max(1, len(g.inputs)) - h / 2
            top = max(cur, want)
            height[g.name] = h
            pos[g.name] = (x_of(L) + GW, top + h / 2)
            cur = top + h + 16
        ymax = max(ymax, cur)
    W = x_of(max_lv) + GW + 120
    H = ymax + 30
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
           f'font-family="DejaVu Sans, Arial, sans-serif" font-size="13">',
           '<rect width="100%" height="100%" fill="white"/>']
    if title:
        out.append(f'<text x="10" y="20" font-weight="bold">{escape(title)}</text>')
    for i in nl.inputs:
        x, yy = pos[i]
        out.append(f'<text x="{x - 8}" y="{yy + 4}" text-anchor="end">{escape(i)}</text>')
        out.append(f'<circle cx="{x}" cy="{yy}" r="3" fill="#0f172a"/>')
    # day noi
    wires = []
    channel_use: dict[int, int] = {}
    fan: dict[str, int] = {}
    for g in order:
        for s in g.inputs:
            fan[s] = fan.get(s, 0) + 1
    for g in order:
        L = lv[g.name]
        gx = x_of(L)
        gy_top = pos[g.name][1] - height[g.name] / 2
        k = len(g.inputs)
        for idx, s in enumerate(g.inputs):
            sx, sy = pos[s]
            py = gy_top + height[g.name] * (idx + 1) / (k + 1)
            slot = channel_use.get(L, 0)
            channel_use[L] = slot + 1
            cx = gx - 14 - (slot % 12) * 7
            cx = max(cx, sx + 8)
            wires.append(f'<path d="M{sx},{sy} H{cx} V{py} H{gx}" fill="none" '
                         f'stroke="#334155" stroke-width="1.2"/>')
            if fan.get(s, 0) > 1:
                wires.append(f'<circle cx="{cx}" cy="{sy}" r="2.2" fill="#334155"/>')
    out.extend(wires)
    for g in order:
        x = x_of(lv[g.name])
        h = height[g.name]
        yy = pos[g.name][1] - h / 2
        out.append(_gate_shape(g.type, x, yy, h))
    # dau ra
    for o, s in nl.outputs.items():
        sx, sy = pos[s]
        ex = x_of(max_lv) + GW + 40
        out.append(f'<path d="M{sx},{sy} H{ex}" stroke="#334155" stroke-width="1.2" fill="none"/>')
        out.append(f'<text x="{ex + 6}" y="{sy + 4}" font-weight="bold">{escape(o)}</text>')
    out.append("</svg>")
    return "\n".join(out)
