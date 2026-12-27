"""Tinh dung, tinh nguyen to, tinh nghen va tinh toi thieu cua dang SOP/POS
va ham nhieu dau ra (doi chung vet can + kiem thu thuoc tinh)."""
from __future__ import annotations

from conftest import incomplete_functions
from hypothesis import given
from hypothesis import strategies as st
from oracles import brute_min_dnf, brute_primes

from logicsynth import (BoolFunction, MultiFunction, check_cubes, minimize_multi,
                        minimize_pos, minimize_sop, multi_output_primes)
from logicsynth.boolfunc import bits_of
from logicsynth.minimize import format_pos, format_sop
from logicsynth.verify import sop_mask


def test_textbook_examples():
    f66 = BoolFunction.from_minterms(4, [0, 1, 4, 5, 6, 7, 13, 14, 15])
    r = minimize_sop(f66)
    assert r.expression() == "w'y' + xz + xy" and r.literals == 6 and r.certified
    f67 = BoolFunction.from_minterms(3, [0, 1, 2, 5, 6, 7])
    r = minimize_sop(f67)
    assert r.literals == 6 and len(r.alternatives) == 2 and not r.essential
    assert {format_sop(a, f67.names) for a in r.alternatives} == \
        {"x'y' + yz' + xz", "x'z' + y'z + xy"}
    bcd = BoolFunction.from_minterms(4, [1, 3, 5, 7, 9], range(10, 16))
    assert minimize_sop(bcd).expression() == "z"
    assert minimize_sop(BoolFunction.from_minterms(4, [1, 3, 5, 7, 9])).expression() == "w'z + x'y'z"


def test_constants_and_pos():
    zero = BoolFunction(3, 0)
    assert minimize_sop(zero).expression() == "0" and minimize_pos(zero).expression() == "0"
    one = BoolFunction(3, 0xFF)
    assert minimize_sop(one).expression() == "1" and minimize_pos(one).expression() == "1"
    f = BoolFunction.from_minterms(4, [0, 1, 4, 5, 6, 7, 13, 14, 15])
    p = minimize_pos(f)
    assert p.expression() == "(x + y')(w' + x)(w' + y + z)"
    assert check_cubes(f, p.cubes, pos=True).ok
    assert format_pos([], ["x"]) == "1"
    assert "·" in p.expression(style="unicode") and r"\bar" in minimize_sop(f).expression(style="latex")


@given(incomplete_functions(max_n=6), st.sampled_from(["auto", "bnb", "greedy"]))
def test_sop_correct_prime_irredundant(fn, method):
    n, on, dc = fn
    f = BoolFunction(n, on, dc)
    r = minimize_sop(f, method)
    assert check_cubes(f, r.cubes).ok                     # dung bang f tren tap care
    primes = {str(p) for p in r.primes}
    assert all(str(c) in primes for c in r.cubes)         # chi gom implicant nguyen to
    for i in range(len(r.cubes)):                         # dang nghen
        rest = r.cubes[:i] + r.cubes[i + 1:]
        assert (sop_mask(n, rest) & on) != on
    assert r.literal_lower_bound <= r.literals


@given(incomplete_functions(max_n=4))
def test_sop_is_minimum(fn):
    """Doi chung voi quy hoach dong tren MOI implicant (khong chi nguyen to)."""
    n, on, dc = fn
    f = BoolFunction(n, on, dc)
    r = minimize_sop(f)
    best = brute_min_dnf(n, set(bits_of(on)), set(bits_of(dc)))
    assert (r.literals, len(r.cubes)) == best
    assert r.certified


@given(incomplete_functions(max_n=5))
def test_pos_correct_and_minimum(fn):
    n, on, dc = fn
    f = BoolFunction(n, on, dc)
    p = minimize_pos(f)
    assert check_cubes(f, p.cubes, pos=True).ok
    if n <= 4:
        off = set(bits_of(f.off))
        assert (p.literals, len(p.cubes)) == brute_min_dnf(n, off, set(bits_of(dc)))


@st.composite
def multi_functions(draw):
    n = draw(st.integers(1, 4))
    m = draw(st.integers(1, 3))
    outs = []
    for j in range(m):
        size = 1 << n
        vals = draw(st.lists(st.sampled_from("0011-"), min_size=size, max_size=size))
        on = sum(1 << k for k, v in enumerate(vals) if v == "1")
        dc = sum(1 << k for k, v in enumerate(vals) if v == "-")
        outs.append(BoolFunction(n, on, dc, name=f"f{j}"))
    return MultiFunction(n, outs)


@given(multi_functions())
def test_multi_output_primes_definition(mf):
    """K la MO-prime <=> khong co cube K' lon hon voi nhan T(K') chua T(K)."""
    from oracles import all_cubes, cube_points
    care = [set(bits_of(f.on | f.dc)) for f in mf.outputs]

    def tag(s):
        pts = cube_points(s)
        return frozenset(j for j in range(mf.m) if all(p in care[j] for p in pts))
    want = set()
    for s in all_cubes(mf.n):
        t = tag(s)
        if not t:
            continue
        bigger = [s[:i] + "-" + s[i + 1:] for i, ch in enumerate(s) if ch != "-"]
        if not any(t <= tag(b) for b in bigger):
            want.add((s, t))
    got = {(str(p.cube), p.tag) for p in multi_output_primes(mf)}
    assert got == want


@given(multi_functions())
def test_multi_output_minimize(mf):
    shared = minimize_multi(mf, True)
    indep = minimize_multi(mf, False)
    for res in (shared, indep):
        for f, cubes in zip(mf.outputs, res.per_output):
            assert check_cubes(f, cubes).ok
    # muc tieu cua phu chia se (sum lit+1 tren hang tu phan biet) khong lon hon doc lap
    obj = lambda r: sum(c.literals + 1 for c in r.terms)      # noqa: E731
    assert obj(shared) <= obj(indep) or not shared.cover.optimal
    assert len(shared.expressions()) == mf.m


def test_multi_single_output_matches_primes():
    f = BoolFunction.from_minterms(3, [0, 1, 2, 5, 6, 7], [3])
    mf = MultiFunction(3, [f])
    got = {str(p.cube) for p in multi_output_primes(mf)}
    assert got == brute_primes(3, set(f.ones()), {3})
    empty = MultiFunction(2, [BoolFunction(2, 0, name="g")])
    r = minimize_multi(empty)
    assert r.per_output == [[]] and r.gate_inputs == 0
