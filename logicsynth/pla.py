"""Doc / ghi dinh dang PLA cua Espresso (Berkeley) - dung cho bo mach chuan
MCNC va de doi chung voi espresso / ABC.

Ho tro .i .o .ilb .ob .p .type (f, fd, fr, fdr) .e; dau '|' phan cach.
Ngu nghia (type fd mac dinh): ky tu dau ra '1' -> on, '-' hoac '2' -> dc,
'0' hoac '~' -> khong mang thong tin. Voi type fr/fdr: '0' -> off.
Tap on duoc tru di dc (giong espresso khi on va dc giao nhau).
"""
from __future__ import annotations

from typing import Sequence

from .boolfunc import BoolFunction, MultiFunction, full_mask
from .cube import Cube


def _cube_mask(n: int, s: str) -> int:
    return Cube.from_str(s.replace("~", "-")).mask() if n else 1


def read_pla(text: str, max_inputs: int = 16) -> MultiFunction:
    ni = no = -1
    ilb: list[str] = []
    ob: list[str] = []
    typ = "fd"
    rows: list[tuple[str, str]] = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("."):
            parts = line.split()
            key = parts[0]
            if key == ".i":
                ni = int(parts[1])
            elif key == ".o":
                no = int(parts[1])
            elif key == ".ilb":
                ilb = parts[1:]
            elif key == ".ob":
                ob = parts[1:]
            elif key == ".type":
                typ = parts[1]
            elif key == ".e" or key == ".end":
                break
            continue
        flat = "".join(line.replace("|", " ").split())    # bo moi khoang trang
        if ni < 0 or no < 0 or len(flat) != ni + no:
            raise ValueError(f"dong PLA khong hop le: {raw!r}")
        rows.append((flat[:ni], flat[ni:]))
    if ni < 0 or no < 0:
        raise ValueError("thieu .i hoac .o")
    if ni > max_inputs:
        raise ValueError(f"PLA co {ni} dau vao (> {max_inputs})")
    on = [0] * no
    dc = [0] * no
    off = [0] * no
    for inp, outp in rows:
        mk = _cube_mask(ni, inp)
        for j, ch in enumerate(outp):
            if ch in "14":
                on[j] |= mk
            elif ch in "-2":
                dc[j] |= mk
            elif ch == "0" and "r" in typ:
                off[j] |= mk
    names = ilb if len(ilb) == ni else [f"x{i + 1}" for i in range(ni)]
    onames = ob if len(ob) == no else [f"f{j + 1}" for j in range(no)]
    full = full_mask(ni)
    outs = []
    for j in range(no):
        if typ in ("fr",):
            d = full & ~on[j] & ~off[j]
        else:
            d = dc[j]
        outs.append(BoolFunction(ni, on[j] & ~d, d & full, list(names), onames[j]))
    return MultiFunction(ni, outs, list(names))


def write_pla(mf: MultiFunction, per_output: Sequence[Sequence[Cube]] | None = None) -> str:
    """Ghi PLA: neu co per_output thi ghi dang da toi thieu, nguoc lai ghi
    bang chan ly day du (type fd)."""
    lines = [f".i {mf.n}", f".o {mf.m}",
             ".ilb " + " ".join(mf.names), ".ob " + " ".join(f.name for f in mf.outputs)]
    body = []
    if per_output is not None:
        terms: dict[str, list[str]] = {}
        for j, cubes in enumerate(per_output):
            for c in cubes:
                key = str(c) if mf.n else ""
                terms.setdefault(key, ["0"] * mf.m)[j] = "1"
        for k, outs in terms.items():
            body.append(f"{k} {''.join(outs)}")
    else:
        for m in range(1 << mf.n):
            col = "".join(f.value(m) for f in mf.outputs)
            if col.strip("0"):
                body.append(f"{format(m, f'0{mf.n}b')} {col}")
    lines.append(f".p {len(body)}")
    lines.extend(body)
    lines.append(".e")
    return "\n".join(lines) + "\n"
