"""Bo phan tich cu phap, bia Karnaugh, PLA, lop dich vu va REST API."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

from logicsynth import BoolFunction, Cube, kmap_data, kmap_svg, read_pla, write_pla
from logicsynth.boolfunc import bits_of
from logicsynth.kmap import _intervals, gray, group_rects, layout
from logicsynth.parser import (Node, ParseError, evaluate_mask, function_from_expr,
                               multi_from_exprs, parse, to_string, tokenize, variables)
from logicsynth_api import handlers
from logicsynth_api.app import app

ROOT = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------- parser
@pytest.mark.parametrize("text,ones", [
    ("x'y' + yz' + xz", [0, 1, 2, 5, 6, 7]),
    ("!x & !y | y & !z | x & z", [0, 1, 2, 5, 6, 7]),
    ("¬x∧¬y ∨ y∧¬z ∨ x∧z", [0, 1, 2, 5, 6, 7]),
    ("x -> y -> z", [0, 1, 2, 3, 4, 5, 7]),          # ket hop phai: sai chi khi x=y=1, z=0
    ("(x <-> y) ^ z", [0, 3, 5, 6]),
    ("x nand y nand z", [0, 2, 4, 6, 7]),           # trai: (x nand y) nand z = xy + z'
    ("x ↓ y", [0, 1]),
    ("x(y + z)'", [4]),
    ("1 * x + 0 + y and z or not 1", [3, 4, 5, 6, 7]),
])
def test_parse_and_evaluate(text, ones):
    f = function_from_expr(text, ["x", "y", "z"], single_letter=True)
    assert f.ones() == ones


def test_parse_precedence_and_names():
    assert to_string(parse("a + b c")) == "(a+(b*c))"            # hoi viet lien uu tien cao
    assert to_string(parse("a ^ b + c")) == "((a^b)+c)"          # cung muc, ket hop trai
    assert to_string(parse("a -> b <-> c")) == "((a->b)<->c)"
    assert variables(parse("cin + a1 b")) == ["cin", "a1", "b"]
    assert variables(parse("ab'c", single_letter=True)) == ["a", "b", "c"]
    assert [t.kind for t in tokenize("x' => y")] == ["id", "post", "imp", "id", "end"]
    assert function_from_expr("1").n == 1                         # hang so -> 1 bien gia


@pytest.mark.parametrize("text,pos", [("x + (y", 6), ("x + ", 4), ("x $ y", 2), ("", 0),
                                      (")", 0), ("x y )", 4)])
def test_parse_errors_have_position(text, pos):
    with pytest.raises(ParseError) as e:
        parse(text)
    assert e.value.pos == pos


def test_parse_misc_errors():
    with pytest.raises(ValueError):
        evaluate_mask(parse("q"), ["x"])
    with pytest.raises(ValueError):
        function_from_expr(" + ".join(f"v{i}" for i in range(21)))
    with pytest.raises(ParseError):
        multi_from_exprs("  ;  ")
    mf = multi_from_exprs("s = a^b; c = ab", single_letter=True, dc_text="a'b'")
    assert [f.name for f in mf.outputs] == ["s", "c"] and mf.outputs[0].dc == 1
    assert multi_from_exprs("a <=> b; a + b").outputs[0].name == "f1"


names3 = ["a", "b", "c"]
leaf = st.one_of(st.sampled_from(names3).map(lambda v: Node("var", name=v)),
                 st.sampled_from([0, 1]).map(lambda c: Node("const", value=c)))
trees = st.recursive(leaf, lambda ch: st.one_of(
    ch.map(lambda a: Node("not", (a,))),
    st.tuples(st.sampled_from(["and", "or", "xor", "nand", "nor", "imp", "iff"]), ch, ch)
      .map(lambda t: Node(t[0], (t[1], t[2])))), max_leaves=12)


def _py_eval(node, env):
    o = node.op
    if o == "var":
        return env[node.name]
    if o == "const":
        return node.value
    if o == "not":
        return 1 - _py_eval(node.args[0], env)
    a, b = (_py_eval(x, env) for x in node.args)
    return {"and": a & b, "or": a | b, "xor": a ^ b, "nand": 1 - (a & b), "nor": 1 - (a | b),
            "imp": (1 - a) | b, "iff": 1 - (a ^ b)}[o]


@given(trees)
def test_printed_tree_reparses_identically(t):
    """Van pham khong nhap nhang: in day du ngoac roi doc lai duoc dung cay."""
    assert parse(to_string(t)) == t


@given(trees)
def test_bit_parallel_evaluation(t):
    mask = evaluate_mask(t, names3)
    for m in range(8):
        env = {v: m >> (2 - i) & 1 for i, v in enumerate(names3)}
        assert (mask >> m & 1) == _py_eval(t, env)


# ---------------------------------------------------------------- kmap
@given(st.integers(1, 3))
def test_gray_adjacency(k):
    g = gray(k)
    assert sorted(g) == list(range(1 << k))
    for i in range(len(g)):
        d = g[i] ^ g[(i + 1) % len(g)]
        assert d and d & (d - 1) == 0          # ke nhau (ca cuon vong) khac dung 1 bit


@given(st.integers(1, 6), st.data())
def test_kmap_layout_bijective_and_groups_exact(n, data):
    lay = layout(n, [f"v{i}" for i in range(n)])
    cells = [lay.minterm(p, r, c) for p in range(len(lay.pages))
             for r in range(len(lay.rows)) for c in range(len(lay.cols))]
    assert sorted(cells) == list(range(1 << n))
    s = data.draw(st.text(alphabet="01-", min_size=n, max_size=n))
    cube = Cube.from_str(s)
    covered = set()
    for p, r0, r1, c0, c1 in group_rects(lay, cube):
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                covered.add(lay.minterm(p, r, c))
    assert covered == set(cube.minterms())


def test_kmap_render():
    f = BoolFunction.from_minterms(4, [0, 1, 4, 5, 6, 7, 13, 14, 15], [2])
    d = kmap_data(f, [Cube.from_str("0-0-")])
    assert d["rows"] == ["00", "01", "11", "10"] and d["groups"][0]["rects"] == [(0, 0, 1, 0, 1)]
    svg = kmap_svg(f, [Cube.from_str("0-0-")])
    assert svg.count("<rect") > 16 and ">X<" in svg
    big = BoolFunction(6, 0b1011)
    assert "a b" not in kmap_svg(big) and kmap_data(big)["pages"] == ["00", "01", "11", "10"]
    with pytest.raises(ValueError):
        layout(7, ["a"] * 7)
    assert _intervals([0, 3], 4) == [(0, 0), (3, 3)] and _intervals([0, 1, 2, 3], 4) == [(0, 3)]


# ---------------------------------------------------------------- PLA
def test_pla_roundtrip_and_benchmarks():
    f = BoolFunction.from_minterms(3, [0, 1, 2, 5, 6, 7], [3])
    from logicsynth import MultiFunction
    mf = MultiFunction(3, [f])
    back = read_pla(write_pla(mf))
    assert back.outputs[0].on == f.on and back.outputs[0].dc == f.dc
    cubes = [Cube.from_str("00-"), Cube.from_str("11-")]
    assert read_pla(write_pla(mf, [cubes])).outputs[0].ones() == [0, 1, 6, 7]
    rd53 = read_pla((ROOT / "benchmarks/data/rd53.pla").read_text())
    assert rd53.n == 5 and rd53.m == 3
    bit_funcs = {k: [m for m in range(32) if bin(m).count("1") >> k & 1] for k in range(3)}
    assert sorted(f.ones() for f in rd53.outputs) == sorted(bit_funcs.values())  # rd53: cac bit cua trong so
    inc = read_pla((ROOT / "benchmarks/data/inc.pla").read_text())
    assert inc.n == 7 and inc.m == 9
    fr = read_pla(".i 2\n.o 1\n.type fr\n00 1\n11 0\n.e\n")
    assert fr.outputs[0].on == 1 and fr.outputs[0].dc == 0b0110
    for bad in (".o 1\n0 1\n", ".i 2\n.o 1\n0 1\n", ".i 2\n.o 1\nabc def ghi\n"):
        with pytest.raises(ValueError):
            read_pla(bad)
    with pytest.raises(ValueError):
        read_pla(".i 20\n.o 1\n.e\n", max_inputs=16)


# ---------------------------------------------------------------- API
client = TestClient(app)


def test_api_end_to_end():
    assert client.get("/api/health").json()["status"] == "ok"
    r = client.post("/api/synthesize", json={"mode": "minterms", "n": 4,
                                             "minterms": "0,1,4-7,13-15", "hazard": True})
    j = r.json()
    assert r.status_code == 200 and j["results"][0]["expression"] == "w'y' + xz + xy"
    assert j["circuit"]["verified"] and j["results"][0]["cover"]["optimal"]
    assert "kmap_svg" in j["results"][0] and j["results"][0]["qm_steps"]
    for body in ({"mode": "truth", "truth": "1110011-", "form": "POS", "library": "nor"},
                 {"mode": "expr", "expr": "s = a^b^c; co = ab+ac+bc", "library": "aon",
                  "max_fanin": 2, "cost": {"AND": [1, 1]}},
                 {"mode": "maxterms", "n": 3, "maxterms": [3, 4], "names": "p q r", "method": "greedy"},
                 {"mode": "pla", "pla": (ROOT / "benchmarks/data/rd53.pla").read_text(), "method": "exact"},
                 {"mode": "minterms", "n": 3, "minterms": "1,3,6,7", "use_hazard_free": True}):
        r = client.post("/api/synthesize", json=body)
        assert r.status_code == 200, r.text
        assert r.json()["circuit"]["verified"]
    s = client.post("/api/simulate", json={"mode": "expr", "expr": "x'z + xy",
                                           "before": {"x": 1, "y": 1, "z": 1}, "toggle": "x"})
    assert s.status_code == 200 and s.json()["minimal"]["glitch"] and not s.json()["hazard_free"]["glitch"]
    assert client.get("/").status_code == 200


@pytest.mark.parametrize("body", [
    {"mode": "minterms", "n": 0}, {"mode": "minterms", "n": "x"}, {"mode": "minterms", "n": 3, "minterms": "a"},
    {"mode": "minterms", "n": 3, "minterms": [1, "b"]}, {"mode": "minterms", "n": 3, "minterms": {"a": 1}},
    {"mode": "minterms", "n": 3, "minterms": "9"}, {"mode": "minterms", "n": 2, "names": "a"},
    {"mode": "minterms", "n": 2, "names": "a a"}, {"mode": "truth", "truth": ""},
    {"mode": "truth", "truth": "10\n1010"}, {"mode": "expr", "expr": "x +"}, {"mode": "pla", "pla": "junk"},
    {"mode": "nope"}, {"mode": "minterms", "n": 2, "form": "XYZ"}, {"mode": "minterms", "n": 2, "method": "x"},
    {"mode": "minterms", "n": 2, "minterms": "1", "cost": {"NAND": "x"}},
    {"mode": "minterms", "n": 2, "minterms": "1", "library": "tt"},
])
def test_api_rejects_bad_input_cleanly(body):
    r = client.post("/api/synthesize", json=body)
    assert r.status_code == 400 and r.json()["detail"]


def test_simulate_errors_and_pyodide_entry():
    assert client.post("/api/simulate", json={"mode": "expr", "expr": "x", "toggle": "q"}).status_code == 400
    assert client.post("/api/simulate", json={"mode": "expr", "expr": "x", "before": {"x": "a"}}).status_code == 400
    out = json.loads(handlers.call("synthesize", json.dumps({"mode": "minterms", "n": 3, "minterms": "1"})))
    assert out["results"][0]["expression"] == "x'y'z"
    assert "error" in json.loads(handlers.call("nope", "{}"))
    assert "error" in json.loads(handlers.call("synthesize", "{bad json"))


@given(st.dictionaries(st.sampled_from(["mode", "n", "minterms", "dontcares", "truth", "expr", "form",
                                        "method", "library", "max_fanin", "names"]),
                       st.one_of(st.text(max_size=12), st.integers(-3, 40), st.none(),
                                 st.lists(st.integers(-2, 20), max_size=5)), max_size=6))
def test_api_fuzz_never_crashes(body):
    """R6: du lieu vao sai dinh dang khong bao gio lam dich vu loi 500."""
    r = client.post("/api/synthesize", json=body)
    assert r.status_code in (200, 400)
