"""Toi thieu hoa hai muc: dang tong cac tich (SOP), tich cac tong (POS)
va ham nhieu dau ra co chia se implicant.

Ham muc tieu (Dinh nghia 6.6 cua giao trinh): dang toi thieu la dang nghen
co TONG SO TU TO nho nhat; khi bang nhau, uu tien it hoi so cap hon.
Ma hoa thanh mot chi phi duy nhat cho moi implicant K:
        w(K) = lit(K) * W + 1,   W = (so implicant nguyen to) + 1,
nen thu tu theo w trung voi thu tu tu dien (so tu to, so hang tu).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

from .boolfunc import BoolFunction, MultiFunction, bits_of
from .cover import CoverProblem, CoverResult, solve
from .cube import Cube, literal_count
from .qm import prime_implicants


@dataclass
class SOPResult:
    function: BoolFunction
    primes: list[Cube]
    essential: list[Cube]
    cubes: list[Cube]                     # cac implicant duoc chon
    cover: CoverResult
    alternatives: list[list[Cube]] = field(default_factory=list)
    form: str = "SOP"                     # 'SOP' hoac 'POS'

    @property
    def literals(self) -> int:
        return literal_count(self.cubes)

    @property
    def literal_lower_bound(self) -> int:
        """Can duoi ve so tu to suy tu LB cua bai toan phu."""
        w = len(self.primes) + 1
        return int(self.cover.lower_bound // w)

    @property
    def certified(self) -> bool:
        return self.cover.optimal

    def expression(self, names: Sequence[str] | None = None,
                   style: str = "ascii") -> str:
        nm = list(names or self.function.names)
        return format_sop(self.cubes, nm, style) if self.form == "SOP" \
            else format_pos(self.cubes, nm, style)


def format_sop(cubes: Sequence[Cube], names: Sequence[str],
               style: str = "ascii") -> str:
    if not cubes:
        return "0"
    if style == "latex":
        def lit(i: int, pos: bool) -> str:
            return names[i] if pos else r"\bar{" + names[i] + "}"
        terms = ["".join(lit(i, p) for i, p in c.literal_list()) or "1" for c in cubes]
        return r" \vee ".join(terms)
    sep, join = ("", " + ") if style == "ascii" else ("", " ∨ ")
    neg = "'"
    return join.join(c.to_expr(names, neg, sep) for c in cubes)


def format_pos(clauses: Sequence[Cube], names: Sequence[str],
               style: str = "ascii") -> str:
    """Moi 'cube' c o day la mot implicant cua f' ; tong tuong ung la
    phu dinh cua no theo De Morgan: (x y' z)' = x' + y + z'."""
    if not clauses:
        return "1"
    out = []
    for c in clauses:
        lits = [names[i] + ("'" if pos else "") for i, pos in c.literal_list()]
        if not lits:
            return "0"
        out.append("(" + " + ".join(lits) + ")" if len(lits) > 1 else lits[0])
    return "".join(out) if style == "ascii" else "·".join(out)


def _cover_for(f: BoolFunction, primes: list[Cube], method: str,
               time_limit: float) -> tuple[CoverProblem | None, list[int], CoverResult]:
    ones = f.ones()
    if not ones:
        empty = CoverResult([], 0.0, 0.0, True, "hang 0")
        return None, ones, empty
    col = {m: j for j, m in enumerate(ones)}
    w = len(primes) + 1
    rows, costs = [], []
    for c in primes:
        mk = 0
        for m in c.minterms():
            j = col.get(m)
            if j is not None:
                mk |= 1 << j
        rows.append(mk)
        costs.append(c.literals * w + 1)
    # implicant chi phu dc (khong phu minterm nao cua on) van giu de chi so
    # hang khop voi `primes`; chung khong bao gio duoc chon vi mat na rong.
    prob = CoverProblem(rows, costs, len(ones))
    log: list[str] = []
    res = solve(prob, method, time_limit, log)
    res.log = log
    return prob, ones, res


def minimize_sop(f: BoolFunction, method: str = "auto",
                 time_limit: float = 10.0) -> SOPResult:
    """Quine-McCluskey + phu: tra ve dang tong cac tich toi thieu."""
    primes = prime_implicants(f.n, f.on, f.dc)
    _, _, res = _cover_for(f, primes, method, time_limit)
    order = lambda cs: sorted(cs, key=lambda c: (c.value, c.literals))  # noqa: E731
    cubes = order(primes[r] for r in res.rows)
    ess = order(primes[r] for r in res.essential)
    alts = [order(primes[r] for r in a) for a in res.alternatives]
    return SOPResult(f, primes, ess, cubes, res, alts, "SOP")


def minimize_pos(f: BoolFunction, method: str = "auto",
                 time_limit: float = 10.0) -> SOPResult:
    """Dang tich cac tong: toi thieu SOP cua f' roi ap dung De Morgan."""
    r = minimize_sop(f.complement(), method, time_limit)
    r.function = f
    r.form = "POS"
    return r


# ----------------------------------------------------------------------
# Ham nhieu dau ra: implicant nguyen to nhieu dau ra (co nhan)
# ----------------------------------------------------------------------
@dataclass
class MOPrime:
    cube: Cube
    tag: frozenset[int]            # cac dau ra j ma cube <= on_j v dc_j


@dataclass
class MultiResult:
    function: MultiFunction
    primes: list[MOPrime]
    terms: list[Cube]                          # cac cong AND dung chung
    per_output: list[list[Cube]]               # tap hang tu noi vao moi OR
    cover: CoverResult
    shared: bool

    @property
    def distinct_literals(self) -> int:
        return literal_count(self.terms)

    @property
    def total_literals(self) -> int:
        return sum(literal_count(t) for t in self.per_output)

    @property
    def gate_inputs(self) -> int:
        """Chi phi so dau vao cong: dau vao AND (hang tu >= 2 tu to)
        + dau vao OR (dau ra co >= 2 hang tu)."""
        and_in = sum(c.literals for c in self.terms if c.literals >= 2)
        or_in = sum(len(t) for t in self.per_output if len(t) >= 2)
        return and_in + or_in

    def expressions(self) -> list[str]:
        nm = self.function.names
        return [f"{f.name} = {format_sop(t, nm)}"
                for f, t in zip(self.function.outputs, self.per_output)]


def multi_output_primes(mf: MultiFunction) -> list[MOPrime]:
    """QM co nhan: cube K co nhan T(K) = {j : K <= on_j v dc_j}.
    K la nguyen to nhieu dau ra neu khong co cube K' lon hon voi T(K') >= T(K).
    Gop hai cube ke nhau cho nhan = giao hai nhan (neu khac rong)."""
    n = mf.n
    full = (1 << n) - 1
    care_sets = [f.on | f.dc for f in mf.outputs]
    level: dict[tuple[int, int], frozenset[int]] = {}
    for m in range(1 << n):
        t = frozenset(j for j, s in enumerate(care_sets) if s >> m & 1)
        if t:
            level[(full, m)] = t
    out: list[MOPrime] = []
    while level:
        by_care: dict[int, dict[int, frozenset[int]]] = {}
        for (c, v), t in level.items():
            by_care.setdefault(c, {})[v] = t
        nxt: dict[tuple[int, int], frozenset[int]] = {}
        covered: set[tuple[int, int]] = set()
        for c, vals in by_care.items():
            bits = [1 << p for p in range(n) if c >> p & 1]
            for v, t in vals.items():
                for b in bits:
                    if v & b:
                        continue
                    u = vals.get(v | b)
                    if u is None:
                        continue
                    tt = t & u
                    if not tt:
                        continue
                    key = (c & ~b, v)
                    nxt[key] = nxt.get(key, frozenset()) | tt
                    if tt == t:
                        covered.add((c, v))
                    if tt == u:
                        covered.add((c, v | b))
        for key, t in level.items():
            if key not in covered:
                out.append(MOPrime(Cube(n, key[0], key[1]), t))
        level = nxt
    return out


def minimize_multi(mf: MultiFunction, shared: bool = True,
                   method: str = "auto", time_limit: float = 10.0,
                   objective: str = "combined") -> MultiResult:
    """shared=False: toi thieu tung dau ra doc lap (moc so sanh).
    shared=True : phu cac cot (j, m) bang implicant nguyen to nhieu dau ra;
    chi phi hang = lit(K) + 1 (mot cong AND dung chung), sau do moi dau ra
    chon tap hang tu nho nhat trong cac cong da chon (phu tap tung dau ra)."""
    if not shared:
        per: list[list[Cube]] = []
        crs = []
        for f in mf.outputs:
            r = minimize_sop(f, method, time_limit)
            per.append(r.cubes)
            crs.append(r.cover)
        terms = sorted({c for t in per for c in t}, key=lambda c: (c.literals, str(c)))
        agg = CoverResult([], sum(c.cost for c in crs), sum(c.lower_bound for c in crs),
                          all(c.optimal for c in crs), "tung dau ra")
        return MultiResult(mf, [], terms, per, agg, False)

    if objective not in ('combined','terms','literals'):
        raise ValueError('Unknown objective')
    primes = multi_output_primes(mf)
    radix = 1 + sum(1 + p.cube.literals for p in primes)
    cols: dict[tuple[int, int], int] = {}
    for j, f in enumerate(mf.outputs):
        for m in bits_of(f.on):
            cols[(j, m)] = len(cols)
    rows, costs = [], []
    for p in primes:
        mk = 0
        for m in p.cube.minterms():
            for j in p.tag:
                k = cols.get((j, m))
                if k is not None:
                    mk |= 1 << k
        rows.append(mk)
        costs.append(p.cube.literals * radix + 1 if objective == 'literals' else
                     radix + p.cube.literals if objective == 'terms' else p.cube.literals + 1)
    if not cols:
        empty = CoverResult([], 0.0, 0.0, True, "hang 0")
        return MultiResult(mf, primes, [], [[] for _ in mf.outputs], empty, True)
    prob = CoverProblem(rows, costs, len(cols))
    log: list[str] = []
    res = solve(prob, "auto" if method == "auto" else method, time_limit, log)
    res.log = log
    chosen = [primes[r] for r in res.rows]
    per_output: list[list[Cube]] = []
    for j, f in enumerate(mf.outputs):
        cand = [p.cube for p in chosen if j in p.tag and any(f.on >> m & 1 for m in p.cube.minterms())]
        ones = bits_of(f.on)
        if not ones:
            per_output.append([])
            continue
        colj = {m: k for k, m in enumerate(ones)}
        sub_rows = [sum(1 << colj[m] for m in c.minterms() if m in colj) for c in cand]
        sub = CoverProblem(sub_rows, [1.0] * len(cand), len(ones))
        sres = solve(sub, "auto", time_limit)
        per_output.append(sorted((cand[r] for r in sres.rows), key=lambda c: (c.literals, str(c))))
    terms = sorted({c for t in per_output for c in t}, key=lambda c: (c.literals, str(c)))
    return MultiResult(mf, primes, terms, per_output, res, True)


if __name__ == "__main__":
    f = BoolFunction.from_minterms(4, [0, 1, 4, 5, 6, 7, 13, 14, 15])
    r = minimize_sop(f)
    print(r.expression(), r.literals)          # >>> w'y' + xy + xz 6
    print(minimize_pos(f).expression())
