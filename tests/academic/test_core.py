"""Kiem thu don vi + thuoc tinh cho cube, ham Boole, QM va bai toan phu."""
from __future__ import annotations

import math

import pytest
from conftest import incomplete_functions
from hypothesis import given
from hypothesis import strategies as st
from oracles import brute_cover, brute_primes

from logicsynth import BoolFunction, CoverProblem, Cube, prime_implicants, prime_implicants_naive
from logicsynth.boolfunc import bits_of, default_names, full_mask, mask_of, var_mask
from logicsynth.cover import _State, branch_and_bound, greedy_cover, petrick, reduce_table, solve
from logicsynth.qm import qm_steps


# ------------------------------------------------------------------ cube
def test_cube_basics():
    c = Cube.from_str("1-0")
    assert str(c) == "1-0" and c.literals == 2 and c.size == 2
    assert sorted(c.minterms()) == [4, 6]
    assert c.contains_minterm(6) and not c.contains_minterm(5)
    assert c.to_expr(["x", "y", "z"]) == "xz'"
    assert Cube.universe(3).to_expr(["x", "y", "z"]) == "1"
    assert Cube.from_str("1-0").contains(Cube.from_str("110"))
    assert not Cube.from_str("110").contains(Cube.from_str("1-0"))
    assert Cube.from_str("1x0") == c
    with pytest.raises(ValueError):
        Cube.from_str("1?0")
    with pytest.raises(ValueError):
        Cube(2, 1, 2)
    with pytest.raises(ValueError):
        Cube.minterm(2, 4)


def test_merge_rules():
    assert str(Cube.from_str("010").merge(Cube.from_str("011"))) == "01-"
    assert Cube.from_str("010").merge(Cube.from_str("001")) is None   # khac 2 bit
    assert Cube.from_str("01-").merge(Cube.from_str("0-1")) is None   # khac mat na
    assert Cube.from_str("01-").merge(Cube.from_str("01-")) is None   # trung nhau
    assert Cube.from_str("01").merge(Cube.from_str("011")) is None    # khac n


@given(st.text(alphabet="01-", min_size=1, max_size=8))
def test_cube_roundtrip_and_size(s):
    c = Cube.from_str(s)
    assert str(c) == s
    pts = list(c.minterms())
    assert len(pts) == len(set(pts)) == c.size == 2 ** s.count("-")
    assert all(c.contains_minterm(m) for m in pts)
    assert c.mask() == mask_of(pts)


@given(st.text(alphabet="01-", min_size=1, max_size=7), st.data())
def test_merge_lemma(s, data):
    """Bo de gop (muc 6.3.1): x^s K v x^{1-s} K = K, tren tap diem."""
    free = [i for i, ch in enumerate(s) if ch == "-"]
    if not free:
        return
    i = data.draw(st.sampled_from(free))
    a = Cube.from_str(s[:i] + "0" + s[i + 1:])
    b = Cube.from_str(s[:i] + "1" + s[i + 1:])
    k = a.merge(b)
    assert k == Cube.from_str(s)
    assert set(k.minterms()) == set(a.minterms()) | set(b.minterms())


# ------------------------------------------------------------- boolfunc
def test_boolfunc_constructors():
    f = BoolFunction.from_minterms(3, [0, 1, 2, 5, 6, 7])
    assert f.truth_table() == "11100111" and f.names == ["x", "y", "z"]
    g = BoolFunction.from_maxterms(3, [3, 4])
    assert g.on == f.on
    h = BoolFunction.from_truth_table("1-0 1")
    assert h.n == 2 and h.ones() == [0, 3] and h.dont_cares() == [1]
    assert f.complement().on == f.off
    assert default_names(4) == ["w", "x", "y", "z"] and default_names(5)[0] == "a"
    assert default_names(8)[0] == "x1"
    for bad in (lambda: BoolFunction.from_truth_table("101"),
                lambda: BoolFunction.from_truth_table("1a"),
                lambda: BoolFunction.from_minterms(2, [5]),
                lambda: BoolFunction(2, 1, 1),
                lambda: BoolFunction(2, 1, 0, ["a"]),
                lambda: BoolFunction.from_maxterms(2, [1], [1]),
                lambda: BoolFunction(25, 0)):
        with pytest.raises(ValueError):
            bad()


@given(st.integers(1, 9), st.data())
def test_var_mask(n, data):
    i = data.draw(st.integers(0, n - 1))
    vm = var_mask(n, i)
    for m in range(1 << n):
        assert (vm >> m & 1) == (m >> (n - 1 - i) & 1)
    assert vm & ~full_mask(n) == 0


# ------------------------------------------------------------------ QM
def test_qm_textbook_example_6_5():
    f = BoolFunction.from_minterms(3, [0, 1, 2, 5, 6, 7])
    assert {str(c) for c in prime_implicants(3, f.on)} == \
        {"00-", "0-0", "-10", "-01", "1-1", "11-"}


def test_qm_exhaustive_all_3var_incomplete_functions():
    """Doi chung vet can tren MOI ham 3 bien khong day du (3^8 = 6561 ham)."""
    for code in range(3 ** 8):
        on = dc = 0
        x = code
        for m in range(8):
            v = x % 3
            x //= 3
            if v == 1:
                on |= 1 << m
            elif v == 2:
                dc |= 1 << m
        got = {str(c) for c in prime_implicants(3, on, dc)}
        assert got == brute_primes(3, set(bits_of(on)), set(bits_of(dc)))


@given(incomplete_functions(max_n=6))
def test_qm_fast_equals_naive(fn):
    n, on, dc = fn
    assert prime_implicants(n, on, dc) == prime_implicants_naive(n, on, dc)


@given(incomplete_functions(max_n=4))
def test_qm_level_invariant(fn):
    """Bat bien vong lap cua giai doan gop: cot k = moi implicant co n-k tu to."""
    from oracles import all_cubes, is_implicant
    n, on, dc = fn
    f = BoolFunction(n, on, dc)
    cols = qm_steps(f, max_entries=10 ** 6)
    S_on, S_dc = set(bits_of(on)), set(bits_of(dc))
    for k in range(n + 1):
        want = {s for s in all_cubes(n) if s.count("-") == k and is_implicant(s, S_on, S_dc)}
        got = {e.cube for g in (cols[k].groups.values() if k < len(cols) else []) for e in g}
        assert got == want


def test_qm_edge_cases():
    assert prime_implicants(3, 0) == []
    assert [str(c) for c in prime_implicants(2, 0b1111)] == ["--"]
    assert [str(c) for c in prime_implicants(2, 0, 0b1111)] == ["--"]
    assert prime_implicants_naive(0, 1) == [Cube(0, 0, 0)] and prime_implicants_naive(0, 0) == []
    assert qm_steps(BoolFunction(6, full_mask(6)), max_entries=10) == []


def test_qm_lower_bound_family():
    """Ham nguong [n/3, 2n/3] co dung n!/((n/3)!)^3 implicant nguyen to (Menh de 4.7)."""
    for n in (3, 6, 9):
        on = mask_of(m for m in range(1 << n) if n // 3 <= bin(m).count("1") <= 2 * n // 3)
        k = n // 3
        expect = math.factorial(n) // math.factorial(k) ** 3
        ps = prime_implicants(n, on)
        assert len(ps) == expect
        assert all(str(p).count("1") == k and str(p).count("0") == k for p in ps)


# --------------------------------------------------------------- cover
def _textbook_cover():
    cols = {0: 0, 1: 1, 2: 2, 5: 3, 6: 4, 7: 5}
    cov = [[0, 1], [0, 2], [1, 5], [2, 6], [5, 7], [6, 7]]
    return CoverProblem([sum(1 << cols[m] for m in ms) for ms in cov], [2.0] * 6, 6)


def test_petrick_textbook():
    res = petrick(_textbook_cover())
    assert res.alternatives == [[0, 3, 4], [1, 2, 5]] and res.cost == 6 and res.optimal


def test_cover_errors_and_greedy_bound_tight():
    with pytest.raises(ValueError):
        CoverProblem([1], [1.0, 2.0], 1)
    with pytest.raises(ValueError):
        CoverProblem([1], [1.0], 2)
    cyc = CoverProblem([(1 << i) | (1 << ((i + 1) % 30)) for i in range(30)], [1.0] * 30, 30)
    with pytest.raises(ValueError):
        petrick(cyc, max_rows=10)
    r = solve(cyc, "auto")             # loi chu trinh 30 hang: Petrick nhuong nhanh can
    assert r.method == "nhanh can" and r.cost == 15 and r.optimal


cover_problems = st.integers(1, 7).flatmap(lambda C: st.tuples(
    st.just(C),
    st.lists(st.integers(1, (1 << C) - 1), min_size=1, max_size=9),
    st.lists(st.integers(1, 6), min_size=9, max_size=9)))


def _mk(C, rows, costs):
    full = (1 << C) - 1
    u = 0
    for r in rows:
        u |= r
    rows = rows + [full & ~u] if u != full else rows
    return CoverProblem(rows, [float(c) for c in costs[:len(rows)]] +
                        [1.0] * (len(rows) - len(costs[:len(rows)])), C)


@given(cover_problems)
def test_branch_and_bound_is_optimal(t):
    p = _mk(*t)
    res = branch_and_bound(p)
    assert p.is_cover(res.rows)
    assert res.optimal and math.isclose(res.cost, brute_cover(p.rows, p.costs, p.n_cols))
    assert res.lower_bound <= res.cost + 1e-9


@given(cover_problems)
def test_petrick_all_alternatives_optimal(t):
    p = _mk(*t)
    res = petrick(p)
    opt = brute_cover(p.rows, p.costs, p.n_cols)
    assert math.isclose(res.cost, opt)
    for a in res.alternatives:
        assert p.is_cover(a) and math.isclose(p.cost_of(a), opt)


@given(cover_problems)
def test_greedy_chvatal_bound(t):
    """Dinh ly Chvatal (1979): tham lam <= H(d) * OPT, d = |S_r| lon nhat."""
    p = _mk(*t)
    g = greedy_cover(p)
    assert p.is_cover(g)
    d = max(bin(r).count("1") for r in p.rows)
    H = sum(1 / i for i in range(1, d + 1))
    assert p.cost_of(g) <= H * brute_cover(p.rows, p.costs, p.n_cols) + 1e-9
    res = solve(p, "greedy")
    assert res.lower_bound <= brute_cover(p.rows, p.costs, p.n_cols) + 1e-9


@given(cover_problems)
def test_reduction_preserves_optimum(t):
    """Bo de 4.4: chon thiet yeu + bo cot troi + bo hang bi troi giu nguyen OPT."""
    p = _mk(*t)
    st_ = _State(list(range(len(p.rows))), p.all_cols, [])
    assert reduce_table(p, st_)
    rest = _cover_subset(p, st_) if st_.uncovered else 0.0
    assert math.isclose(p.cost_of(st_.chosen) + rest, brute_cover(p.rows, p.costs, p.n_cols))


def _cover_subset(p, s):
    best = float("inf")
    act = s.active
    for mask in range(1 << len(act)):
        u = 0
        c = 0.0
        for k, r in enumerate(act):
            if mask >> k & 1:
                u |= p.rows[r]
                c += p.costs[r]
        if u & s.uncovered == s.uncovered:
            best = min(best, c)
    return best


def test_branch_and_bound_limits_report_bounds():
    """Khi dung som (gioi han nut), LB <= OPT <= UB va optimal=False neu LB < UB."""
    import random
    rnd = random.Random(7)
    C = 40
    rows = [sum(1 << j for j in rnd.sample(range(C), 4)) for _ in range(60)]
    p = _mk(C, rows, [1] * 60)
    res = branch_and_bound(p, node_limit=3)
    assert p.is_cover(res.rows) and res.lower_bound <= res.cost
    assert res.stop_reason != "hoan tat"
    full = branch_and_bound(p, time_limit=30)
    assert res.lower_bound <= full.cost + 1e-9 <= res.cost + 1e-9


# ------------------------------------------------- bo sung (tu kiem thu dot bien)
from logicsynth.cover import CoverResult, _lower_bound, lagrangian_bound  # noqa: E402


def test_cover_problem_validation_messages():
    with pytest.raises(ValueError, match="so hang va so chi phi khac nhau"):
        CoverProblem([1], [1.0, 2.0], 1)
    with pytest.raises(ValueError, match="co cot khong hang nao phu"):
        CoverProblem([0b10], [1.0], 2)          # cot 0 khong duoc phu
    p = CoverProblem([0b01, 0b10, 0b11], [1.0, 1.0, 3.0], 2)
    assert p.is_cover([2]) and p.is_cover([0, 1])
    assert not p.is_cover([0]) and not p.is_cover([1]) and not p.is_cover([])
    assert p.cost_of([0, 2]) == 4.0 and p.all_cols == 0b11
    assert p.col_rows([0, 1, 2], 0b11) == {0: [0, 2], 1: [1, 2]}


def test_reduce_table_steps_and_log():
    # cot 0 chi do hang 0 phu (thiet yeu); hang 2 bi hang 1 troi; cot 3 troi cot 2
    rows = [0b0001, 0b1110, 0b0110, 0b1000]
    p = CoverProblem(rows, [1.0, 1.0, 2.0, 5.0], 4)
    st_ = _State(list(range(4)), p.all_cols, [])
    log: list[str] = []
    ess: list[int] = []
    assert reduce_table(p, st_, log, ess)
    assert 0 in st_.chosen and 0 in ess and st_.uncovered == 0 and set(st_.chosen) == {0, 1}
    joined = " | ".join(log)
    assert "thiet yeu" in joined and ("bi troi" in joined or "cot troi" in joined)
    res = branch_and_bound(p)
    assert res.rows == [0, 1] and res.cost == 2.0 and res.optimal and res.essential == [0]
    assert res.stop_reason == "hoan tat" and res.method == "nhanh can"


def test_result_gap_and_methods():
    r = CoverResult([0], 12.0, 10.0, False, "x")
    assert abs(r.gap - 2 / 12) < 1e-12
    assert CoverResult([], 0.0, 0.0, True, "x").gap == 0.0
    p = _textbook_cover()
    assert solve(p, "greedy").method == "tham lam"
    assert solve(p, "petrick").method == "Petrick"
    assert solve(p, "bnb").method == "nhanh can" and solve(p, "bnb").cost == 6.0
    assert _lower_bound(p, list(range(6)), 0) == 0.0
    assert _lower_bound(p, list(range(6)), p.all_cols) <= 6.0


@given(cover_problems)
def test_lagrangian_bound_is_valid(t):
    """Doi ngau yeu: L(u) <= OPT voi moi u >= 0 (va do do can Lagrange <= OPT)."""
    p = _mk(*t)
    opt = brute_cover(p.rows, p.costs, p.n_cols)
    val, red = lagrangian_bound(p, list(range(len(p.rows))), p.all_cols, opt + 5)
    assert val <= opt + 1e-6
    assert set(red) <= set(range(len(p.rows)))
