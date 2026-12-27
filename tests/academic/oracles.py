"""Loi giai doi chung bang vet can - viet doc lap voi thu vien loi
(chi dung dinh nghia toan hoc), khong goi QM hay cac bo giai phu."""
from __future__ import annotations

from itertools import product


def all_cubes(n: int):
    """Moi hoi so cap tren n bien duoi dang xau '0','1','-' (3^n cube)."""
    for t in product("01-", repeat=n):
        yield "".join(t)


def cube_points(s: str) -> list[int]:
    n = len(s)
    pts = []
    for m in range(1 << n):
        bits = format(m, f"0{n}b") if n else ""
        if all(c == "-" or c == b for c, b in zip(s, bits)):
            pts.append(m)
    return pts


def is_implicant(s: str, on: set[int], dc: set[int]) -> bool:
    return all(m in on or m in dc for m in cube_points(s))


def brute_primes(n: int, on: set[int], dc: set[int]) -> set[str]:
    """Dinh nghia 6.5: implicant ma xoa bat ky tu to nao thi khong con la implicant."""
    out = set()
    for s in all_cubes(n):
        if not is_implicant(s, on, dc):
            continue
        prime = True
        for i, ch in enumerate(s):
            if ch != "-":
                t = s[:i] + "-" + s[i + 1:]
                if is_implicant(t, on, dc):
                    prime = False
                    break
        if prime:
            out.add(s)
    return out


def brute_min_dnf(n: int, on: set[int], dc: set[int]) -> tuple[int, int]:
    """(so tu to, so hang tu) nho nhat cua mot DNF bang f, duyet tren MOI
    implicant (khong chi implicant nguyen to) bang quy hoach dong tren tap
    minterm da phu. Khong dua vao Dinh ly 6.5 nen la doi chung doc lap."""
    ones = sorted(on)
    idx = {m: k for k, m in enumerate(ones)}
    full = (1 << len(ones)) - 1
    cubes = []
    for s in all_cubes(n):
        if is_implicant(s, on, dc):
            mk = 0
            for m in cube_points(s):
                if m in idx:
                    mk |= 1 << idx[m]
            if mk:
                cubes.append((mk, sum(c != "-" for c in s)))
    INF = (10 ** 9, 10 ** 9)
    dp = [INF] * (full + 1)
    dp[0] = (0, 0)
    for mask in range(full + 1):
        if dp[mask] == INF:
            continue
        # phu minterm thap nhat chua phu (moi DNF phai co hang tu chua no)
        rest = full & ~mask
        if not rest:
            continue
        low = rest & -rest
        for mk, lit in cubes:
            if mk & low:
                nm = mask | mk
                cand = (dp[mask][0] + lit, dp[mask][1] + 1)
                if cand < dp[nm]:
                    dp[nm] = cand
    return dp[full]


def brute_cover(rows: list[int], costs: list[float], n_cols: int) -> float:
    """Chi phi phu nho nhat bang duyet moi tap con hang."""
    full = (1 << n_cols) - 1
    best = float("inf")
    R = len(rows)
    for s in range(1 << R):
        u = 0
        c = 0.0
        for r in range(R):
            if s >> r & 1:
                u |= rows[r]
                c += costs[r]
        if u & full == full and c < best:
            best = c
    return best
