"""Giai doan 2: bai toan phu tap hop co trong so (unate covering).

Du lieu: R hang (implicant nguyen to), C cot (minterm can phu); hang r co
chi phi w_r > 0 va phu tap cot S_r (luu bang mat na bit tren C cot).
Tim tap hang X cuc tieu sum w_r sao cho hop S_r (r thuoc X) = {0..C-1}.

Cac thanh phan:
  reduce_table : chon hang thiet yeu, bo cot troi, bo hang bi troi (lap
                 den diem bat dong) - giu nguyen gia tri toi uu (Bo de 4.4).
  greedy_cover : tham lam Chvatal, ty so H(d) = sum_{i<=d} 1/i.
  petrick      : phuong phap Petrick (nhan cac tong, hap thu X v XY = X).
  branch_and_bound : nhanh can chinh xac, can duoi = tap cot doc lap
                 (khong chung hang nao), co gioi han thoi gian / so nut.
Ket qua mang LB, UB, gap theo yeu cau M4 cua bo de.
"""
from __future__ import annotations

import heapq
import math
import time
from dataclasses import dataclass, field
from typing import Sequence


@dataclass
class CoverResult:
    rows: list[int]                 # chi so hang duoc chon (tang dan)
    cost: float                     # UB: chi phi nghiem tot nhat tim duoc
    lower_bound: float              # LB: can duoi da chung minh
    optimal: bool                   # True <=> LB == UB (da chung nhan)
    method: str
    nodes: int = 0
    seconds: float = 0.0
    essential: list[int] = field(default_factory=list)
    log: list[str] = field(default_factory=list)
    alternatives: list[list[int]] = field(default_factory=list)
    stop_reason: str = "hoan tat"

    @property
    def gap(self) -> float:
        """gap = (UB - LB) / max(1e-9, |UB|) cho bai toan cuc tieu (M4)."""
        return (self.cost - self.lower_bound) / max(1e-9, abs(self.cost))


class CoverProblem:
    """Bang phu: rows[r] = mat na cot ma hang r phu; costs[r] = chi phi."""

    def __init__(self, rows: Sequence[int], costs: Sequence[float],
                 n_cols: int) -> None:
        if len(rows) != len(costs):
            raise ValueError("so hang va so chi phi khac nhau")
        self.rows = list(rows)
        self.costs = list(costs)
        self.n_cols = n_cols
        self.all_cols = (1 << n_cols) - 1
        union = 0
        for m in self.rows:
            union |= m
        if union & self.all_cols != self.all_cols:
            raise ValueError("bai toan khong co nghiem: co cot khong hang nao phu")

    def col_rows(self, active: Sequence[int], cols: int) -> dict[int, list[int]]:
        """Voi moi cot trong `cols`: danh sach hang (trong active) phu no."""
        out: dict[int, list[int]] = {}
        c = cols
        while c:
            low = c & -c
            j = low.bit_length() - 1
            out[j] = [r for r in active if self.rows[r] & low]
            c ^= low
        return out

    def is_cover(self, chosen: Sequence[int]) -> bool:
        u = 0
        for r in chosen:
            u |= self.rows[r]
        return u & self.all_cols == self.all_cols

    def cost_of(self, chosen: Sequence[int]) -> float:
        return sum(self.costs[r] for r in chosen)


@dataclass
class _State:
    active: list[int]
    uncovered: int
    chosen: list[int]


def reduce_table(p: CoverProblem, st: _State, log: list[str] | None = None,
                 essential_out: list[int] | None = None,
                 max_dom: int = 3000) -> bool:
    """Rut gon bang phu toi diem bat dong. Tra ve False neu vo nghiem."""
    changed = True
    first = True
    while changed:
        changed = False
        # (1) hang thiet yeu: cot chi con mot hang phu
        cr = p.col_rows(st.active, st.uncovered)
        for j, rs in cr.items():
            if not rs:
                return False
        ess = sorted({rs[0] for rs in cr.values() if len(rs) == 1})
        if ess:
            for r in ess:
                st.chosen.append(r)
                st.uncovered &= ~p.rows[r]
                if essential_out is not None and first:
                    essential_out.append(r)
            st.active = [r for r in st.active if r not in ess
                         and p.rows[r] & st.uncovered]
            if log is not None:
                log.append(f"chon {len(ess)} hang thiet yeu")
            changed = True
            continue
        first = False
        # bo hang khong con phu cot nao
        st.active = [r for r in st.active if p.rows[r] & st.uncovered]
        if len(st.active) > max_dom:
            break
        # (2) cot troi: neu rows(a) <= rows(b) thi phu a keo theo phu b -> bo b
        colmask: dict[int, int] = {}
        for j, rs in cr.items():
            mk = 0
            for r in rs:
                mk |= 1 << r
            colmask[j] = mk
        cols = sorted(colmask, key=lambda j: bin(colmask[j]).count("1"))
        removed = 0
        alive = set(cols)
        for a_i, a in enumerate(cols):
            if a not in alive:
                continue
            ma = colmask[a]
            for b in cols[a_i + 1:]:
                if b in alive and ma & colmask[b] == ma:
                    alive.discard(b)
                    st.uncovered &= ~(1 << b)
                    removed += 1
        if removed:
            if log is not None:
                log.append(f"bo {removed} cot troi")
            changed = True
            continue
        # (3) hang bi troi: cols(r) <= cols(s) va w_s <= w_r -> bo r
        act = sorted(st.active, key=lambda r: (-bin(p.rows[r] & st.uncovered).count("1"),
                                               p.costs[r], r))
        keep: list[int] = []
        dropped = 0
        for r in act:
            mr = p.rows[r] & st.uncovered
            if any(mr & ~(p.rows[s] & st.uncovered) == 0 and p.costs[s] <= p.costs[r]
                   for s in keep):
                dropped += 1
            else:
                keep.append(r)
        if dropped:
            st.active = sorted(keep)
            if log is not None:
                log.append(f"bo {dropped} hang bi troi")
            changed = True
    return True


def greedy_cover(p: CoverProblem, active: Sequence[int] | None = None,
                 uncovered: int | None = None) -> list[int]:
    """Tham lam Chvatal: chon hang co chi phi / so cot moi nho nhat."""
    act = list(range(len(p.rows))) if active is None else list(active)
    unc = p.all_cols if uncovered is None else uncovered
    chosen: list[int] = []
    # tham lam "luoi": ty so chi tang theo thoi gian nen chi can tinh lai
    # phan tu dau hang doi uu tien (cung ket qua voi ban quet toan bo)
    heap = []
    for r in act:
        k = bin(p.rows[r] & unc).count("1")
        if k:
            heap.append((p.costs[r] / k, r))
    heapq.heapify(heap)
    while unc:
        if not heap:
            raise ValueError("khong phu duoc")
        ratio, r = heapq.heappop(heap)
        k = bin(p.rows[r] & unc).count("1")
        if not k:
            continue
        cur = p.costs[r] / k
        if heap and cur > heap[0][0] + 1e-12:
            heapq.heappush(heap, (cur, r))
            continue
        chosen.append(r)
        unc &= ~p.rows[r]
    # loai hang thua (giu dang nghen - irredundant)
    for r in sorted(chosen, key=lambda r: -p.costs[r]):
        rest = [s for s in chosen if s != r]
        u = 0
        for s in rest:
            u |= p.rows[s]
        if uncovered is not None:
            ok = (u & uncovered) == uncovered
        else:
            ok = (u & p.all_cols) == p.all_cols
        if ok:
            chosen = rest
    return sorted(chosen)


def _lower_bound(p: CoverProblem, active: Sequence[int], unc: int) -> float:
    """Can duoi = max cua hai can hop le:
    (1) tap cot doi mot khong chung hang: moi cot can mot hang rieng;
    (2) nghiem doi ngau kha thi cua noi long LP (dual ascent): chon y_c >= 0
        sao cho moi hang r: sum_{c in S_r} y_c <= w_r; theo doi ngau yeu,
        sum y_c <= OPT_LP <= OPT."""
    if not unc:
        return 0.0
    cr = p.col_rows(active, unc)
    order = sorted(cr, key=lambda j: len(cr[j]))
    used_rows = 0
    lb_ind = 0.0
    for j in order:
        rs = cr[j]
        mk = 0
        for r in rs:
            mk |= 1 << r
        if mk & used_rows:
            continue
        used_rows |= mk
        lb_ind += min((p.costs[r] for r in rs), default=float("inf"))
    slack = {r: p.costs[r] for r in active}
    lb_dual = 0.0
    for j in order:
        rs = cr[j]
        if not rs:
            return float("inf")
        y = min(slack[r] for r in rs)
        if y > 0:
            lb_dual += y
            for r in rs:
                slack[r] -= y
    return max(lb_ind, lb_dual)


def lagrangian_bound(p: CoverProblem, active: Sequence[int], unc: int, ub: float,
                     iters: int = 300) -> tuple[float, dict[int, float]]:
    """Can duoi Lagrange (noi long rang buoc phu voi nhan tu u_c >= 0):
        L(u) = sum_c u_c + sum_r min(0, w_r - sum_{c in S_r} u_c) <= OPT
    voi moi u >= 0 (Fisher 1981). Toi uu u bang phuong phap duoi gradient
    (Held-Karp/Polyak), buoc lambda (UB - L) / ||g||^2."""
    cols = [j for j in range(p.n_cols) if unc >> j & 1]
    if not cols:
        return 0.0, {}
    idx = {j: k for k, j in enumerate(cols)}
    rows = [r for r in active if p.rows[r] & unc]
    rc = [[idx[j] for j in range(p.n_cols) if (p.rows[r] & unc) >> j & 1] for r in rows]
    w = [p.costs[r] for r in rows]
    u = [float("inf")] * len(cols)
    for k, cs in enumerate(rc):
        for c in cs:
            u[c] = min(u[c], w[k] / len(cs))
    if any(x == float("inf") for x in u):
        return float("inf"), {}
    best = 0.0
    best_red: dict[int, float] = {}
    lam = 2.0
    stall = 0
    for _ in range(iters):
        red = [w[k] - sum(u[c] for c in cs) for k, cs in enumerate(rc)]
        val = sum(u) + sum(min(0.0, x) for x in red)
        if val > best + 1e-9:
            best, stall = val, 0
            best_red = {rows[k]: red[k] for k in range(len(rows))}
        else:
            stall += 1
            if stall >= 20:
                lam /= 2
                stall = 0
        if lam < 1e-4:
            break
        g = [1.0] * len(cols)
        for k, cs in enumerate(rc):
            if red[k] < 0:
                for c in cs:
                    g[c] -= 1.0
        norm = sum(x * x for x in g)
        if norm == 0:
            break
        step = lam * max(ub - val, 1e-6) / norm
        u = [max(0.0, uc + step * gc) for uc, gc in zip(u, g)]
    return best, best_red


def branch_and_bound(p: CoverProblem, time_limit: float = 10.0,
                     node_limit: int = 2_000_000,
                     log: list[str] | None = None) -> CoverResult:
    """Nhanh can chinh xac tren bang da rut gon."""
    t0 = time.perf_counter()
    lg: list[str] = [] if log is None else log
    ess: list[int] = []
    root = _State(list(range(len(p.rows))), p.all_cols, [])
    if not reduce_table(p, root, lg, ess):
        raise ValueError("vo nghiem")
    base_cost = p.cost_of(root.chosen)
    # can tren ban dau: tham lam tren phan con lai
    g = greedy_cover(p, root.active, root.uncovered) if root.uncovered else []
    best_rows = sorted(root.chosen + g)
    best = p.cost_of(best_rows)
    root_lb = base_cost + _lower_bound(p, root.active, root.uncovered)
    if root.uncovered and best > root_lb + 1e-9 and len(root.active) <= 20000:
        ub_res = best - base_cost
        lag, red = lagrangian_bound(p, root.active, root.uncovered, ub_res)
        integral = all(float(c).is_integer() for c in p.costs)
        lag_lb = math.ceil(lag - 1e-6) if integral else lag   # chi phi nguyen -> lam tron len
        root_lb = max(root_lb, base_cost + lag_lb)
        # co dinh theo chi phi rut gon: buoc hang r vao nghiem lam can tang them
        # max(0, red_r); neu L + red_r vuot nghiem tot hon UB thi bo r (khong mat nghiem tot hon)
        thr = ub_res - (1.0 if integral else 1e-9)
        drop = {r for r, x in red.items() if lag + x > thr + 1e-6}
        if drop:
            root.active = [r for r in root.active if r not in drop]
            lg.append(f"co dinh theo chi phi rut gon Lagrange: bo {len(drop)} hang")
    lg.append(f"sau rut gon: {len(root.active)} hang, "
              f"{bin(root.uncovered).count('1')} cot; LB goc = {root_lb:g}, UB tham lam = {best:g}")
    nodes = 0
    stop = "hoan tat"
    open_lbs: list[float] = []

    def search(st: _State) -> None:
        nonlocal best, best_rows, nodes, stop
        if stop != "hoan tat":
            open_lbs.append(p.cost_of(st.chosen) + _lower_bound(p, st.active, st.uncovered))
            return
        nodes += 1
        if nodes > node_limit:
            stop = "gioi han so nut"
        elif time.perf_counter() - t0 > time_limit:
            stop = "gioi han thoi gian"
        if not reduce_table(p, st):
            return
        cur = p.cost_of(st.chosen)
        if not st.uncovered:
            if cur < best - 1e-9:
                best, best_rows = cur, sorted(st.chosen)
            return
        lb = cur + _lower_bound(p, st.active, st.uncovered)
        if lb >= best - 1e-9:
            return
        if stop != "hoan tat":
            open_lbs.append(lb)
            return
        cr = p.col_rows(st.active, st.uncovered)
        j = min(cr, key=lambda c: len(cr[c]))
        cand = sorted(cr[j], key=lambda r: (p.costs[r] / max(1, bin(p.rows[r] & st.uncovered).count("1")), r))
        excluded: list[int] = []
        for r in cand:
            # nhanh: chon r, loai cac hang da thu truoc do (tranh trung lap)
            act = [s for s in st.active if s != r and s not in excluded]
            child = _State(act, st.uncovered & ~p.rows[r], st.chosen + [r])
            search(child)
            excluded.append(r)

    if root.uncovered and root_lb < best - 1e-9:
        search(_State(list(root.active), root.uncovered, list(root.chosen)))
    complete = stop == "hoan tat"
    lb = best if complete else max(root_lb, min(open_lbs + [best]))
    return CoverResult(best_rows, best, lb, complete or lb >= best - 1e-9,
                       "nhanh can", nodes, time.perf_counter() - t0,
                       sorted(ess), lg, [], stop)


def petrick(p: CoverProblem, max_rows: int = 24, max_terms: int = 20000,
            log: list[str] | None = None) -> CoverResult:
    """Phuong phap Petrick tren phan loi sau khi chon hang thiet yeu.
    Tra ve moi nghiem toi thieu (theo chi phi) trong `alternatives`."""
    t0 = time.perf_counter()
    lg: list[str] = [] if log is None else log
    ess: list[int] = []
    st = _State(list(range(len(p.rows))), p.all_cols, [])
    # Petrick chi chon hang thiet yeu (khong dung troi) de giu moi nghiem
    cr = p.col_rows(st.active, st.uncovered)
    for rs in cr.values():
        if len(rs) == 1 and rs[0] not in ess:
            ess.append(rs[0])
    for r in ess:
        st.uncovered &= ~p.rows[r]
    core = [r for r in range(len(p.rows)) if r not in ess and p.rows[r] & st.uncovered]
    if len(core) > max_rows:
        raise ValueError(f"Petrick: phan loi co {len(core)} hang (> {max_rows})")
    cr = p.col_rows(core, st.uncovered)
    # P = prod_j (sum_{r phu j} r);  moi tich bieu dien bang mat na hang
    products: set[int] = {0}
    for j in sorted(cr, key=lambda c: len(cr[c])):
        clause = cr[j]
        new: set[int] = set()
        for prod in products:
            if any(prod >> r & 1 for r in clause):
                new.add(prod)                      # da thoa: X(X v Y) = X
            else:
                for r in clause:
                    new.add(prod | (1 << r))
        # hap thu: bo tich chua mot tich khac (X v XY = X)
        lst = sorted(new, key=lambda m: bin(m).count("1"))
        kept: list[int] = []
        for m in lst:
            if not any(k & m == k for k in kept):
                kept.append(m)
        products = set(kept)
        if len(products) > max_terms:
            raise ValueError("Petrick: so tich bung no, chuyen sang nhanh can")
    lg.append(f"Petrick: {len(cr)} tong, {len(products)} tich toi tieu sau hap thu")

    def rows_of(m: int) -> list[int]:
        return [r for r in core if m >> r & 1]
    sols = [sorted(ess + rows_of(m)) for m in products]
    costs = [p.cost_of(s) for s in sols]
    best = min(costs)
    alts = [s for s, c in zip(sols, costs) if abs(c - best) < 1e-9]
    alts.sort()
    return CoverResult(alts[0], best, best, True, "Petrick", len(products),
                       time.perf_counter() - t0, sorted(ess), lg, alts)


def solve(p: CoverProblem, method: str = "auto", time_limit: float = 10.0,
          log: list[str] | None = None) -> CoverResult:
    """Chon phuong phap: auto = Petrick neu nho, nguoc lai nhanh can;
    greedy = Chvatal (khong chung nhan, LB tu tap cot doc lap)."""
    if method == "greedy":
        t0 = time.perf_counter()
        rows = greedy_cover(p)
        lb = _lower_bound(p, list(range(len(p.rows))), p.all_cols)
        c = p.cost_of(rows)
        return CoverResult(rows, c, lb, abs(c - lb) < 1e-9, "tham lam",
                           0, time.perf_counter() - t0)
    if method in ("auto", "petrick"):
        try:
            return petrick(p, log=log)
        except ValueError:
            if method == "petrick":
                raise
    return branch_and_bound(p, time_limit=time_limit, log=log)


if __name__ == "__main__":
    # Vi du 6.7: 6 hang A..F, 6 cot m0,m1,m2,m5,m6,m7 (bang phu chu trinh)
    cols = {0: 0, 1: 1, 2: 2, 5: 3, 6: 4, 7: 5}
    cover = {"A": [0, 1], "B": [0, 2], "C": [1, 5], "D": [2, 6], "E": [5, 7], "F": [6, 7]}
    rows = [sum(1 << cols[m] for m in ms) for ms in cover.values()]
    prob = CoverProblem(rows, [2] * 6, 6)
    res = petrick(prob)
    names = list(cover)
    print([[names[r] for r in s] for s in res.alternatives])
    # >>> [['A', 'D', 'E'], ['B', 'C', 'F']]
