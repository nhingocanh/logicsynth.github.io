"""Giai doan 1 cua Quine-McCluskey: tim moi implicant nguyen to.

Hai cai dat:
  * prime_implicants_naive : dung nguyen van Thuat toan 6.1 cua giao trinh
    (xau '0','1','-', so sanh moi cap) - O(N^2 n) moi cot. Giu lai lam
    phien ban "truoc toi uu" cho muc R8 va lam loi giai doi chung.
  * prime_implicants       : ban toi uu. Cube = (care, value) so nguyen;
    hai cube gop duoc <=> cung care va value khac dung mot bit b.
    Voi moi cube ta chi tra bang bam value ^ b voi moi bit b trong care,
    nen moi cot ton O(N n) thay vi O(N^2 n).
Ca hai tra ve cung mot tap (kiem thu doi chung trong tests/test_qm.py).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations

from .boolfunc import BoolFunction, bits_of
from .cube import Cube


def prime_implicants(n: int, on: int, dc: int = 0) -> list[Cube]:
    """Moi implicant nguyen to cua ham co tap on, dc (mat na 2^n bit).

    Bat bien vong lap (chung minh o bao cao, Dinh ly 4.2): sau buoc k,
    `level` la tap MOI implicant co dung n-k tu to cua ham (on v dc),
    va `primes` la tap moi implicant nguyen to co hon n-k tu to.
    """
    full = (1 << n) - 1
    level: set[tuple[int, int]] = {(full, m) for m in bits_of(on | dc)}
    primes: list[tuple[int, int]] = []
    while level:
        by_care: dict[int, set[int]] = defaultdict(set)
        for care, value in level:
            by_care[care].add(value)
        nxt: set[tuple[int, int]] = set()
        used: set[tuple[int, int]] = set()
        for care, values in by_care.items():
            bits = [1 << p for p in range(n) if care >> p & 1]
            for v in values:
                for b in bits:
                    if not v & b and (v | b) in values:
                        nxt.add((care & ~b, v))
                        used.add((care, v))
                        used.add((care, v | b))
        primes.extend(c for c in level if c not in used)
        level = nxt
    return sorted((Cube(n, c, v) for c, v in primes),
                  key=lambda c: (c.literals, str(c)))


# ----------------------------------------------------------------------
# Phien ban nguyen van giao trinh (Thuat toan 6.1) - dung lam moc so sanh
# ----------------------------------------------------------------------
def _gop(a: str, b: str) -> str | None:
    """Neu a, b khac dung mot vi tri (khong phai '-') thi tra ve xau gop."""
    kh = [i for i in range(len(a)) if a[i] != b[i]]
    if len(kh) != 1:
        return None
    i = kh[0]
    if a[i] == "-" or b[i] == "-":
        return None
    return a[:i] + "-" + a[i + 1:]


def prime_implicants_naive(n: int, on: int, dc: int = 0) -> list[Cube]:
    hien_tai = {format(m, f"0{n}b") if n else "" for m in bits_of(on | dc)}
    pi: set[str] = set()
    while hien_tai:
        moi: set[str] = set()
        da_dung: set[str] = set()
        for a, b in combinations(sorted(hien_tai), 2):
            g = _gop(a, b)
            if g is not None:
                moi.add(g)
                da_dung.add(a)
                da_dung.add(b)
        pi |= hien_tai - da_dung
        hien_tai = moi
    if n == 0:
        return [Cube(0, 0, 0)] if on | dc else []
    return sorted((Cube.from_str(s) for s in pi),
                  key=lambda c: (c.literals, str(c)))


# ----------------------------------------------------------------------
# Bang gop tung buoc (de hien thi tren giao dien, nhu Hinh 6.7)
# ----------------------------------------------------------------------
@dataclass
class QMEntry:
    cube: str
    minterms: list[int]
    used: bool
    ones: int


@dataclass
class QMColumn:
    index: int
    groups: dict[int, list[QMEntry]] = field(default_factory=dict)


def qm_steps(f: BoolFunction, max_entries: int = 400) -> list[QMColumn]:
    """Cac cot cua giai doan gop, moi cot nhom theo so bit 1.
    Tra ve [] neu bang qua lon de hien thi."""
    n = f.n
    full = (1 << n) - 1
    level = {(full, m) for m in bits_of(f.on | f.dc)}
    cols: list[QMColumn] = []
    k = 0
    while level:
        if len(level) > max_entries:
            return []
        by_care: dict[int, set[int]] = defaultdict(set)
        for c, v in level:
            by_care[c].add(v)
        nxt: set[tuple[int, int]] = set()
        used: set[tuple[int, int]] = set()
        for c, values in by_care.items():
            for v in values:
                for p in range(n):
                    b = 1 << p
                    if c & b and not v & b and (v | b) in values:
                        nxt.add((c & ~b, v))
                        used.update({(c, v), (c, v | b)})
        col = QMColumn(k)
        for c, v in sorted(level, key=lambda t: (bin(t[1]).count("1"), -t[0], t[1])):
            cube = Cube(n, c, v)
            ones = bin(v).count("1")
            col.groups.setdefault(ones, []).append(
                QMEntry(str(cube), sorted(cube.minterms()), (c, v) in used, ones))
        cols.append(col)
        level = nxt
        k += 1
    return cols


if __name__ == "__main__":
    f = BoolFunction.from_minterms(3, [0, 1, 2, 5, 6, 7])
    print([str(c) for c in prime_implicants(3, f.on)])
    # >>> ['-01', '-10', '0-0', '00-', '1-1', '11-']
