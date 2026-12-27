"""Huong mo rong: hien tuong chay dua tinh muc 1 (static-1 hazard) cua
mach AND-OR hai muc va dang tong cac tich khong chay dua toi thieu.

Mach SOP co hazard tinh-1 khi doi mot bien giua hai minterm ke nhau m, m'
cung co f = 1 ma KHONG hang tu nao chua ca hai (Eichelberger 1965;
McCluskey 1986): trong khoang chuyen tiep moi hang tu deu co the bang 0.
Dang khong chay dua: moi cap ke nhau {m, m'} trong on phai nam tron trong
mot hang tu -> van la bai toan phu, cot = minterm va cap ke nhau.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .boolfunc import BoolFunction, bits_of
from .cover import CoverProblem, solve
from .cube import Cube, literal_count
from .qm import prime_implicants


@dataclass
class Hazard:
    a: int            # minterm truoc
    b: int            # minterm sau (khac dung bien `var`)
    var: int

    def describe(self, names: Sequence[str]) -> str:
        return f"{names[self.var]} doi: m{self.a} <-> m{self.b}"


def adjacent_pairs(f: BoolFunction) -> list[tuple[int, int, int]]:
    """Moi cap (a, b, i) voi a < b, a XOR b = bit cua bien i, f(a)=f(b)=1."""
    out = []
    for a in bits_of(f.on):
        for i in range(f.n):
            bit = 1 << (f.n - 1 - i)
            b = a ^ bit
            if a < b and f.on >> b & 1:
                out.append((a, b, i))
    return out


def static1_hazards(f: BoolFunction, cubes: Sequence[Cube]) -> list[Hazard]:
    out = []
    for a, b, i in adjacent_pairs(f):
        if not any(c.contains_minterm(a) and c.contains_minterm(b) for c in cubes):
            out.append(Hazard(a, b, i))
    return out


def hazard_free_sop(f: BoolFunction, time_limit: float = 10.0) -> tuple[list[Cube], bool]:
    """Dang SOP toi thieu (so tu to) khong co hazard tinh-1.
    Tra ve (cac hang tu, da chung nhan toi uu hay chua)."""
    primes = prime_implicants(f.n, f.on, f.dc)
    req: list[Cube] = [Cube.minterm(f.n, m) for m in bits_of(f.on)]
    for a, b, _ in adjacent_pairs(f):
        merged = Cube.minterm(f.n, a).merge(Cube.minterm(f.n, b))
        assert merged is not None
        req.append(merged)
    if not req:
        return [], True
    w = len(primes) + 1
    rows = []
    for p in primes:
        mk = 0
        for j, r in enumerate(req):
            if p.contains(r):
                mk |= 1 << j
        rows.append(mk)
    prob = CoverProblem(rows, [p.literals * w + 1 for p in primes], len(req))
    res = solve(prob, "auto", time_limit)
    cubes = sorted((primes[r] for r in res.rows), key=lambda c: (c.literals, str(c)))
    return cubes, res.optimal


if __name__ == "__main__":
    f = BoolFunction.from_minterms(3, [1, 3, 6, 7])        # f = x'z + xy
    print(static1_hazards(f, [Cube.from_str("0-1"), Cube.from_str("11-")]))
    cubes, ok = hazard_free_sop(f)
    print([str(c) for c in cubes], literal_count(cubes), ok)  # them yz
