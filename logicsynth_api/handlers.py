"""Lop dich vu: ham thuan (dict -> dict) dung chung cho REST API (FastAPI)
va ban demo chay trong trinh duyet (Pyodide). Khong phu thuoc web framework.

Moi loi du lieu vao duoc bat va tra ve {"error": ...} thay vi lam dung dich vu
(yeu cau R6).
"""
from __future__ import annotations

import json
import time
from typing import Any

from logicsynth import (BoolFunction, Cube, MultiFunction, check_cubes, check_netlist,
                        function_from_expr, hazard_free_sop, kmap_svg, map_library,
                        minimize_multi, minimize_pos, minimize_sop, multi_from_exprs,
                        pos_netlist, qm_steps, read_pla, schematic_svg, sop_netlist,
                        static1_hazards, testbench, to_verilog)
from logicsynth.minimize import SOPResult, format_pos, format_sop
from logicsynth.netlist import simulate_transition
from logicsynth.waveform import waveform_svg

MAX_N = 16
METHODS = {"auto", "exact", "petrick", "greedy"}


class InputError(ValueError):
    pass


def _ints(v: Any, field: str) -> list[int]:
    if v is None or v == "":
        return []
    if isinstance(v, str):
        parts = [p for p in v.replace(";", ",").replace(" ", ",").split(",") if p.strip()]
        out: list[int] = []
        for p in parts:
            p = p.strip()
            if "-" in p[1:] and p.replace("-", "").isdigit():      # khoang a-b
                a, b = p.split("-", 1)
                out.extend(range(int(a), int(b) + 1))
            elif p.lstrip("-").isdigit():
                out.append(int(p))
            else:
                raise InputError(f"{field}: '{p}' khong phai so nguyen")
        return out
    if isinstance(v, list):
        try:
            return [int(x) for x in v]
        except (TypeError, ValueError):
            raise InputError(f"{field}: danh sach phai gom so nguyen")
    raise InputError(f"{field}: kieu du lieu khong hop le")


def _names(v: Any, n: int) -> list[str] | None:
    if not v:
        return None
    lst = v.replace(",", " ").split() if isinstance(v, str) else list(v)
    if len(lst) != n:
        raise InputError(f"can dung {n} ten bien, nhan duoc {len(lst)}")
    if len(set(lst)) != n:
        raise InputError("ten bien bi trung")
    return [str(x) for x in lst]


def build_function(req: dict) -> MultiFunction:
    """Doc dac ta ham tu yeu cau: minterms | maxterms | truth | expr | pla."""
    mode = req.get("mode", "minterms")
    if mode in ("minterms", "maxterms"):
        try:
            n = int(req.get("n", 0))
        except (TypeError, ValueError):
            raise InputError("so bien n phai la so nguyen")
        if not 1 <= n <= MAX_N:
            raise InputError(f"so bien phai trong [1, {MAX_N}]")
        names = _names(req.get("names"), n)
        dcs = _ints(req.get("dontcares"), "dont care")
        if mode == "minterms":
            f = BoolFunction.from_minterms(n, _ints(req.get("minterms"), "minterm"), dcs, names)
        else:
            f = BoolFunction.from_maxterms(n, _ints(req.get("maxterms"), "maxterm"), dcs, names)
        return MultiFunction(n, [f], f.names)
    if mode == "truth":
        cols = [c for c in str(req.get("truth", "")).replace(",", "\n").splitlines() if c.strip()]
        if not cols:
            raise InputError("chua nhap cot bang chan ly")
        fs = [BoolFunction.from_truth_table(c, name=f"f{k + 1}" if len(cols) > 1 else "f")
              for k, c in enumerate(cols)]
        n = fs[0].n
        if any(f.n != n for f in fs):
            raise InputError("cac cot phai cung do dai 2^n")
        if n > MAX_N:
            raise InputError(f"toi da {MAX_N} bien")
        names = _names(req.get("names"), n)
        return MultiFunction(n, fs, names or fs[0].names)
    if mode == "expr":
        mf = multi_from_exprs(str(req.get("expr", "")), bool(req.get("single_letter", True)),
                              str(req.get("dc_expr", "")))
        if mf.n > MAX_N:
            raise InputError(f"toi da {MAX_N} bien")
        return mf
    if mode == "pla":
        return read_pla(str(req.get("pla", "")), MAX_N)
    raise InputError(f"che do nhap khong hop le: {mode}")


def _cover_info(r: SOPResult) -> dict:
    c = r.cover
    return {"method": c.method, "optimal": c.optimal, "ub": c.cost, "lb": c.lower_bound,
            "gap": c.gap, "nodes": c.nodes, "seconds": round(c.seconds, 6),
            "stop": c.stop_reason, "log": c.log,
            "literals": r.literals, "literal_lb": r.literal_lower_bound}


def _single(f: BoolFunction, form: str, method: str, tl: float, hazard: bool) -> dict:
    r = minimize_pos(f, method, tl) if form == "POS" else minimize_sop(f, method, tl)
    base = f.complement() if form == "POS" else f
    ess = set(r.essential)
    chosen = set(r.cubes)
    out: dict[str, Any] = {
        "name": f.name, "form": form,
        "expression": r.expression(),
        "literals": r.literals, "terms": len(r.cubes),
        "canonical_literals": f.n * (bin(base.on).count("1")),
        "primes": [{"cube": str(p), "expr": p.to_expr(f.names),
                    "minterms": sorted(m for m in p.minterms() if base.on >> m & 1),
                    "essential": p in ess, "selected": p in chosen}
                   for p in sorted(r.primes, key=lambda c: (c.value, c.literals))],
        "selected": [str(c) for c in r.cubes],
        "alternatives": [(format_pos(a, f.names) if form == "POS" else format_sop(a, f.names))
                         for a in r.alternatives[:8]],
        "cover": _cover_info(r),
        "verified": check_cubes(f, r.cubes, pos=form == "POS").ok,
        "on": base.ones(),
    }
    if f.n <= 6:
        labels = [("(" + format_pos([c], f.names) + ")") if form == "POS" else c.to_expr(f.names)
                  for c in r.cubes]
        out["kmap_svg"] = kmap_svg(f, r.cubes, labels=labels)
        out["kmap_note"] = "o 0 duoc gom (dang POS)" if form == "POS" else ""
    if f.n <= 8:
        steps = qm_steps(base)
        out["qm_steps"] = [{"index": col.index,
                            "groups": {str(k): [e.__dict__ for e in v] for k, v in col.groups.items()}}
                           for col in steps]
    if hazard and form == "SOP":
        hz = static1_hazards(f, r.cubes)
        hf, ok = hazard_free_sop(f, tl)
        out["hazards"] = [h.describe(f.names) for h in hz]
        out["hazard_free"] = {"expression": format_sop(hf, f.names),
                              "literals": sum(c.literals for c in hf), "optimal": ok,
                              "selected": [str(c) for c in hf]}
    out["_cubes"] = r.cubes
    return out


def synthesize(req: dict) -> dict:
    t0 = time.perf_counter()
    mf = build_function(req)
    form = str(req.get("form", "SOP")).upper()
    if form not in ("SOP", "POS"):
        raise InputError("form phai la SOP hoac POS")
    method = str(req.get("method", "auto"))
    if method not in METHODS:
        raise InputError("phuong phap phai la auto, exact, petrick hoac greedy")
    if method == "exact":
        method = "bnb"
    tl = min(float(req.get("time_limit", 5.0)), 60.0)
    library = str(req.get("library", "nand"))
    fanin = req.get("max_fanin") or None
    fanin = int(fanin) if fanin else None
    hazard = bool(req.get("hazard", False))
    use_hf = bool(req.get("use_hazard_free", False)) and form == "SOP"
    objective = req.get("objective", "literals")
    if objective not in ("literals", "terms", "combined"):
        raise InputError("Hàm mục tiêu không hợp lệ.")
    if req.get("use_hazard_free") and form != "SOP":
        raise InputError("Phủ hazard tĩnh 1 yêu cầu SOP.")
    shared = bool(req.get("shared", True)) and mf.m > 1 and not use_hf
    multi = None
    # Use the bounded v2 solver for wide tables, shared POS and all non-default
    # objectives. Preserve the teaching API's detailed QM steps for small SOP.
    unified = mf.n > 8 or (shared and form == "POS") or objective != "literals"
    if unified:
        if use_hf or hazard:
            raise InputError("Dùng SOP tối ưu literal với tối đa 8 biến để phân tích hazard.")
        if method == "greedy":
            raise InputError("Chọn auto, exact hoặc petrick cho bài toán này.")
        from backend.engine.minimize import minimize
        spec = {"variables": mf.names, "outputs": [
            {"name": f.name, "values": ["X" if x == "-" else int(x) for x in f.truth_table()]}
            for f in mf.outputs]}
        groups = [spec] if shared else [dict(spec, outputs=[o]) for o in spec["outputs"]]
        results = []
        outs = []
        for group in groups:
            solution = minimize(group, form, method, objective, budget=tl)
            for out in solution["outputs"]:
                cubes = [Cube.from_str(p) for p in out["patterns"]]
                outs.append((out["name"], cubes))
                results.append({**out, "form":form, "selected":out["patterns"],
                                "literals":out["literal_count"], "terms":out["term_count"],
                                "cover":{"optimal":solution["status"]=="proven_optimal",
                                         "method":method,"objective":objective,
                                         "scope":"joint" if shared else "single",
                                         "lb":solution["lower_bound"], "ub":solution["upper_bound"],
                                         "gap":solution["gap"]}})
            if shared:
                multi = {"expressions":[o["name"]+" = "+o["expression"] for o in solution["outputs"]],
                         "distinct_terms":solution["term_count"], "distinct_literals":solution["literal_count"],
                         "optimal":solution["status"]=="proven_optimal", "chosen":"chia se"}
        nl = pos_netlist(mf.names, outs) if form == "POS" else sop_netlist(mf.names, outs)
    elif shared:
        results = [_single(f, form, method, tl, hazard) for f in mf.outputs]
        mr = minimize_multi(mf, True, method, tl, objective)
        ind = minimize_multi(mf, False, method, tl)
        multi = {"expressions": mr.expressions(), "gate_inputs": mr.gate_inputs,
                 "distinct_terms": len(mr.terms), "distinct_literals": mr.distinct_literals,
                 "independent_gate_inputs": ind.gate_inputs, "independent_terms": len(ind.terms),
                 "optimal": mr.cover.optimal, "mo_primes": len(mr.primes), "chosen":"chia se"}
        outs = [(f.name, t) for f, t in zip(mf.outputs, mr.per_output)]
        nl = sop_netlist(mf.names, outs)
    else:
        results = [_single(f, form, method, tl, hazard or use_hf) for f in mf.outputs]
        def cubes_of(res: dict) -> list[Cube]:
            if use_hf and "hazard_free" in res:
                return [Cube.from_str(s) for s in res["hazard_free"]["selected"]]
            return list(res["_cubes"])
        outs = [(f.name, cubes_of(res)) for f, res in zip(mf.outputs, results)]
        nl = pos_netlist(mf.names, outs) if form == "POS" else sop_netlist(mf.names, outs)
    nl.cleanup()
    mapped = map_library(nl, library, fanin)
    cost = req.get("cost") or None
    if cost:
        try:
            cost = {k.upper(): (float(v[0]), float(v[1])) for k, v in cost.items()}
        except (TypeError, ValueError, IndexError, AttributeError):
            raise InputError("bang chi phi phai co dang {LOAI: [co_dinh, moi_dau_vao]}")
    expected = {f.name: f.on for f in mf.outputs}
    care = {f.name: ((1 << (1 << mf.n)) - 1) & ~f.dc for f in mf.outputs}
    circuit = {
        "library": library, "max_fanin": fanin,
        "stats": mapped.stats(cost), "two_level_stats": nl.stats(cost),
        "svg": schematic_svg(mapped) if len(mapped.gates) <= 400 else "",
        "verilog": to_verilog(mapped),
        "testbench": testbench(mapped, expected, care),
        "verified": check_netlist(mf, mapped).ok,
        "verified_points": (1 << mf.n) * mf.m,
    }
    for r in results:
        r.pop("_cubes", None)
    return {"n": mf.n, "names": mf.names, "outputs": [f.name for f in mf.outputs],
            "truth_tables": {f.name: f.truth_table() if mf.n <= 10 else "" for f in mf.outputs},
            "results": results, "multi": multi, "circuit": circuit,
            "seconds": round(time.perf_counter() - t0, 4)}


def simulate(req: dict) -> dict:
    """Mo phong tre don vi khi doi mot bien: so sanh mach toi thieu va mach
    khong chay dua (chi cho ham mot dau ra, dang SOP)."""
    mf = build_function(req)
    if mf.m != 1 or str(req.get('form','SOP')).upper() != 'SOP':
        raise InputError('Chế độ so sánh yêu cầu SOP một đầu ra.')
    f = mf.outputs[0]
    before = req.get("before") or {}
    var = str(req.get("toggle", f.names[0]))
    if var not in f.names:
        raise InputError(f"bien {var} khong ton tai")
    try:
        a = {x: int(before.get(x, 0)) & 1 for x in f.names}
    except (TypeError, ValueError):
        raise InputError("gia tri dau vao phai la 0/1")
    b = dict(a)
    b[var] ^= 1
    if any(before.get(x,0) not in (0,1,"0","1") for x in f.names):
        raise InputError("Đầu vào phải là bit.")
    r = minimize_sop(f)
    hf, _ = hazard_free_sop(f)
    out = {}
    for label, cubes in (("minimal", r.cubes), ("hazard_free", hf)):
        nl = sop_netlist(f.names, [("f", cubes)])
        w = simulate_transition(nl, a, b)
        sig = nl.outputs["f"]
        wave_out = w[sig]
        glitch = len(wave_out) > 2 or (len(wave_out) == 2 and wave_out[0][1] == wave_out[-1][1])
        lit = {g.name: g.inputs[0] + "'" for g in nl.gates if g.type == "NOT"}
        label_of = {g.name: "".join(lit.get(i, i) for i in g.inputs)
                    for g in nl.gates if g.type == "AND"}
        label_of[sig] = "f"
        shown = [var] + [g.name for g in nl.gates if g.type == "AND"][:6] + [sig]
        out[label] = {"expression": format_sop(cubes, f.names), "glitch": glitch,
                      "svg": waveform_svg({label_of.get(s, s): w[s] for s in shown if s in w},
                                          title=format_sop(cubes, f.names))}
    return {"toggle": var, "before": a, "after": b, **out}


def call(name: str, payload: str) -> str:
    """Diem vao chung cho Pyodide: ten ham + JSON -> JSON."""
    try:
        req = json.loads(payload) if payload else {}
        fn = {"synthesize": synthesize, "simulate": simulate}[name]
        return json.dumps(fn(req))
    except (ValueError, KeyError, ArithmeticError) as e:
        return json.dumps({"error": str(e)})
