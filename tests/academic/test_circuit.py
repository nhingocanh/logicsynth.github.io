"""Netlist, anh xa NAND/NOR, Verilog, so do, hazard, mo phong thoi gian."""
from __future__ import annotations

import shutil
import subprocess

import pytest
from conftest import incomplete_functions
from hypothesis import given
from hypothesis import strategies as st

from logicsynth import (BoolFunction, Cube, MultiFunction, check_netlist, hazard_free_sop,
                        map_library, minimize_pos, minimize_sop, pos_netlist, schematic_svg,
                        sop_netlist, static1_hazards, to_nand, to_nor, to_verilog)
from logicsynth.verilog import testbench as make_testbench
from logicsynth.hazard import adjacent_pairs
from logicsynth.netlist import Netlist, equivalent_masks, limit_fanin, nets_iter, simulate_transition
from logicsynth.verilog import reference_verilog, vid


@given(incomplete_functions(max_n=6), st.sampled_from(["aon", "nand", "nor"]),
       st.sampled_from([None, 2, 3]), st.booleans())
def test_mapping_preserves_function(fn, lib, fanin, pos):
    """Dinh ly 6.2e/f: anh xa sang NAND hoac NOR giu nguyen ham (vet can)."""
    n, on, dc = fn
    f = BoolFunction(n, on, dc)
    if pos:
        r = minimize_pos(f)
        nl = pos_netlist(f.names, [("f", r.cubes)])
    else:
        r = minimize_sop(f)
        nl = sop_netlist(f.names, [("f", r.cubes)])
    assert check_netlist(f, nl).ok
    m = map_library(nl, lib, fanin)
    assert check_netlist(f, m).ok
    types = {g.type for g in m.gates} - {"CONST0", "CONST1"}
    if lib == "nand":
        assert types <= {"NAND"}
    if lib == "nor":
        assert types <= {"NOR"}
    if fanin:
        assert all(len(g.inputs) <= fanin for g in m.gates)


def test_nand_nand_two_level_and_costs():
    f = BoolFunction.from_minterms(4, [0, 1, 4, 5, 6, 7, 13, 14, 15])
    nl = sop_netlist(f.names, [("f", minimize_sop(f).cubes)])
    m = to_nand(nl)
    assert m.depth() == 3 and m.stats()["gates"] == 6          # 2 dao + 3 NAND + 1 NAND
    assert m.stats({"NAND": (1, 0)})["cost"] == 6
    nor = to_nor(pos_netlist(f.names, [("f", minimize_pos(f).cubes)]))
    assert nor.depth() == 3 and check_netlist(f, nor).ok


def test_all_gate_types_mapping():
    nl = Netlist(["a", "b", "c"])
    t1 = nl.add("XOR", ["a", "b"])
    t2 = nl.add("NOR", ["a", "c"])
    t3 = nl.add("NAND", [t1, t2, "b"])
    t4 = nl.add("BUF", [t3])
    t5 = nl.add("CONST1", [])
    t6 = nl.add("AND", [t4, t5])
    nl.outputs = {"y": t6, "z": nl.add("CONST0", []), "w": nl.add("OR", [t1, "c"])}
    ref = nl.output_masks()
    for m in (to_nand(nl), to_nor(nl), limit_fanin(nl, 2)):
        assert m.output_masks() == ref
    assert equivalent_masks(ref, ref) == {k: 0 for k in ref}
    assert list(nets_iter(nl))[:3] == ["a", "b", "c"]
    with pytest.raises(ValueError):
        nl.add("MUX", ["a"])
    with pytest.raises(ValueError):
        limit_fanin(nl, 1)
    with pytest.raises(ValueError):
        map_library(nl, "xyz")
    bad = Netlist(["a"])
    bad.add("XOR", ["a", "a", "a"])
    bad.outputs = {"o": bad.gates[0].name}
    with pytest.raises(ValueError):
        to_nand(bad)
    with pytest.raises(ValueError):
        to_nor(bad)
    loop = Netlist(["a"], [])
    loop.gates = [__import__("logicsynth").netlist.Gate("p", "NOT", ["q"]),
                  __import__("logicsynth").netlist.Gate("q", "NOT", ["p"])]
    with pytest.raises(ValueError):
        loop.topo_order()


def test_multi_output_netlist_shares_terms():
    a, b = BoolFunction.from_minterms(3, [6, 7], name="p"), BoolFunction.from_minterms(3, [6, 7, 1], name="q")
    mf = MultiFunction(3, [a, b])
    nl = sop_netlist(mf.names, [("p", [Cube.from_str("11-")]), ("q", [Cube.from_str("11-"), Cube.from_str("001")])])
    assert sum(g.type == "AND" for g in nl.gates) == 2 and check_netlist(mf, nl).ok


def test_verilog_text_and_testbench():
    f = BoolFunction.from_minterms(3, [0, 1, 2, 5, 6, 7], [3])
    nl = to_nand(sop_netlist(f.names, [("f", minimize_sop(f).cubes)]))
    v = to_verilog(nl, "dut")
    assert v.startswith("//") and "module dut" in v and "nand g1" in v and "endmodule" in v
    tb = make_testbench(nl, {"f": f.on}, {"f": 0xFF & ~f.dc}, "dut")
    assert "8'he7" in tb and "PASS" in tb          # 11100111 = 0xe7
    assert vid("module") == "module_" and vid("1a") == "s_1a" and vid("x'") == "x_"
    c = Netlist(["x"])
    c.outputs = {"o": c.add("CONST1", [])}
    assert "1'b1" in to_verilog(c)


@pytest.mark.skipif(shutil.which("yowasp-yosys") is None and shutil.which("yosys") is None,
                    reason="khong co yosys")
@pytest.mark.parametrize("lib", ["nand", "nor"])
def test_verilog_equivalence_with_yosys(tmp_path, lib):
    """Kiem chung doc lap: yosys chung minh mach Verilog sinh ra tuong duong
    mo hinh bang (miter + SAT) - khong dung ma mo phong cua LogicSynth."""
    yosys = shutil.which("yosys") or shutil.which("yowasp-yosys")
    f = BoolFunction.from_minterms(4, [0, 2, 3, 5, 6, 7, 8, 9], [10, 11, 12, 13, 14, 15])
    nl = map_library(sop_netlist(f.names, [("f", minimize_sop(f).cubes)]), lib)
    circ = nl.output_masks()["f"]
    ref_on = (f.on & ~f.dc) | (circ & f.dc)            # diem dc lay theo mach
    (tmp_path / "dut.v").write_text(to_verilog(nl, "dut"))
    (tmp_path / "ref.v").write_text(reference_verilog(f.names, {"f": ref_on}, {"f": 0}, "reference"))
    script = ("read_verilog dut.v ref.v; proc; flatten; "
              "miter -equiv -flatten -make_assert reference dut miter; "
              "sat -verify -prove-asserts -show-ports miter")
    out = subprocess.run([yosys, "-q", "-p", script], cwd=tmp_path, capture_output=True, text=True,
                         timeout=300)
    assert out.returncode == 0, out.stdout + out.stderr


def test_schematic_svg():
    f = BoolFunction.from_minterms(3, [1, 3, 6, 7])
    nl = sop_netlist(f.names, [("f", minimize_sop(f).cubes)])
    for m in (nl, to_nand(nl), to_nor(nl)):
        svg = schematic_svg(m, "f")
        assert svg.startswith("<svg") and svg.endswith("</svg>")
    xn = Netlist(["a", "b"])
    xn.outputs = {"o": xn.add("XOR", ["a", "b"]), "k": xn.add("CONST0", [])}
    assert "<path" in schematic_svg(xn)


# ---------------------------------------------------------------- hazard
def test_hazard_textbook():
    f = BoolFunction.from_minterms(3, [1, 3, 6, 7])          # x'z + xy
    cubes = [Cube.from_str("0-1"), Cube.from_str("11-")]
    hz = static1_hazards(f, cubes)
    assert [(h.a, h.b, h.var) for h in hz] == [(3, 7, 0)]
    assert hz[0].describe(f.names) == "x doi: m3 <-> m7"
    fixed, ok = hazard_free_sop(f)
    assert ok and {str(c) for c in fixed} == {"0-1", "11-", "-11"}
    nl = sop_netlist(f.names, [("f", cubes)])
    w = simulate_transition(nl, {"x": 1, "y": 1, "z": 1}, {"x": 0, "y": 1, "z": 1})
    assert [v for _, v in w[nl.outputs["f"]]] == [1, 0, 1]   # xung nhieu 1 -> 0 -> 1
    nl2 = sop_netlist(f.names, [("f", fixed)])
    w2 = simulate_transition(nl2, {"x": 1, "y": 1, "z": 1}, {"x": 0, "y": 1, "z": 1})
    assert [v for _, v in w2[nl2.outputs["f"]]] == [1]
    assert hazard_free_sop(BoolFunction(2, 0)) == ([], True)


@given(incomplete_functions(max_n=5))
def test_hazard_free_cover_has_no_static1_hazard(fn):
    n, on, dc = fn
    f = BoolFunction(n, on, dc)
    cubes, _ = hazard_free_sop(f)
    assert not static1_hazards(f, cubes)
    from logicsynth import check_cubes
    assert check_cubes(f, cubes).ok


@given(incomplete_functions(min_n=2, max_n=4), st.data())
def test_glitch_only_if_static_hazard(fn, data):
    """Mo phong tre don vi: xung nhieu tren dau ra khi doi mot bien giua hai
    diem f = 1 chi xay ra neu cap do la hazard tinh-1 cua dang SOP."""
    n, on, dc = fn
    f = BoolFunction(n, on, dc)
    pairs = adjacent_pairs(f)
    if not pairs:
        return
    a, b, i = data.draw(st.sampled_from(pairs))
    cubes = minimize_sop(f).cubes
    nl = sop_netlist(f.names, [("f", cubes)])
    bits = lambda m: {f.names[k]: m >> (n - 1 - k) & 1 for k in range(n)}  # noqa: E731
    w = simulate_transition(nl, bits(a), bits(b))
    glitch = len(w[nl.outputs["f"]]) > 1
    hazardous = any((h.a, h.b) == (a, b) for h in static1_hazards(f, cubes))
    assert not glitch or hazardous
