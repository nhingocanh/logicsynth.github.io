"""Kiem chung tuong duong bang duyet toan bo bang chan ly (yeu cau N1).

Moi kiem chung la mot phep so sanh hai so nguyen 2^n bit (song song bit):
mach dung <=> ((gia tri mach XOR f.on) AND care) = 0, voi care = on v off.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .boolfunc import BoolFunction, MultiFunction, full_mask
from .cube import Cube
from .netlist import Netlist


@dataclass
class VerifyReport:
    ok: bool
    checked_points: int
    counterexample: dict[str, int] | None = None   # ten dau ra -> minterm sai dau tien

    def __bool__(self) -> bool:
        return self.ok


def sop_mask(n: int, cubes: Sequence[Cube]) -> int:
    """Bang chan ly cua mot dang tuyen chuan tac (song song bit)."""
    from .boolfunc import var_mask
    full = full_mask(n)
    vm = [var_mask(n, i) for i in range(n)]
    out = 0
    for c in cubes:
        t = full
        for i, pos in c.literal_list():
            t &= vm[i] if pos else full & ~vm[i]
        out |= t
    return out


def check_cubes(f: BoolFunction, cubes: Sequence[Cube], pos: bool = False) -> VerifyReport:
    """pos=False: cubes la SOP cua f. pos=True: cubes la SOP cua f' (dang POS)."""
    full = full_mask(f.n)
    val = sop_mask(f.n, cubes)
    if pos:
        val = full & ~val
    care = full & ~f.dc
    diff = (val ^ f.on) & care
    cex = None
    if diff:
        cex = {f.name: (diff & -diff).bit_length() - 1}
    return VerifyReport(diff == 0, 1 << f.n, cex)


def check_netlist(mf: MultiFunction | BoolFunction, nl: Netlist) -> VerifyReport:
    funcs = mf.outputs if isinstance(mf, MultiFunction) else [mf]
    vals = nl.output_masks()
    full = full_mask(funcs[0].n)
    cex: dict[str, int] = {}
    for f in funcs:
        diff = (vals[f.name] ^ f.on) & full & ~f.dc
        if diff:
            cex[f.name] = (diff & -diff).bit_length() - 1
    return VerifyReport(not cex, (1 << funcs[0].n) * len(funcs), cex or None)
