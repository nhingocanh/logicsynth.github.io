"""Xuat netlist ra Verilog cau truc (cong nguyen thuy) va testbench tu sinh.

Testbench duyet vet can 2^n to hop, so voi bang chan ly mong doi (bo qua
cac diem khong xac dinh) va in PASS / FAIL - chay duoc voi Icarus Verilog
(iverilog) hoac bat ky trinh mo phong Verilog-2001 nao.
"""
from __future__ import annotations

import re
from typing import Mapping, Sequence

from .netlist import Netlist

_KEYWORDS = {"module", "endmodule", "input", "output", "wire", "assign", "and", "or",
             "not", "nand", "nor", "xor", "buf", "reg", "begin", "end", "initial",
             "integer", "always", "if", "else", "for", "case", "default", "tb"}


def vid(s: str) -> str:
    """Ten hop le trong Verilog."""
    t = re.sub(r"[^A-Za-z0-9_]", "_", s)
    if not t or t[0].isdigit():
        t = "s_" + t
    if t in _KEYWORDS:
        t = t + "_"
    return t


def to_verilog(nl: Netlist, module: str = "logicsynth_top") -> str:
    ins = [vid(i) for i in nl.inputs]
    outs = [vid(o) for o in nl.outputs]
    lines = ["// Sinh tu dong boi LogicSynth - mach to hop cau truc",
             f"module {vid(module)} (",
             ",\n".join([f"    input  wire {i}" for i in ins] + [f"    output wire {o}" for o in outs]),
             ");"]
    wires = [vid(g.name) for g in nl.gates]
    if wires:
        lines.append("    wire " + ", ".join(wires) + ";")
    prim = {"NOT": "not", "BUF": "buf", "AND": "and", "OR": "or", "NAND": "nand",
            "NOR": "nor", "XOR": "xor"}
    for k, g in enumerate(nl.topo_order()):
        if g.type == "CONST0":
            lines.append(f"    assign {vid(g.name)} = 1'b0;")
        elif g.type == "CONST1":
            lines.append(f"    assign {vid(g.name)} = 1'b1;")
        else:
            args = ", ".join([vid(g.name)] + [vid(i) for i in g.inputs])
            lines.append(f"    {prim[g.type]} g{k + 1} ({args});")
    for o, s in nl.outputs.items():
        lines.append(f"    assign {vid(o)} = {vid(s)};")
    lines.append("endmodule")
    return "\n".join(lines) + "\n"


def _hex(mask: int, width: int) -> str:
    # Large numeric tokens overflow the fixed scanner buffer in Icarus.
    # Concatenation is MSB-first and retains the exact declared bit width.
    if width > 4096:
        words = [_hex((mask >> offset) & ((1 << 4096) - 1), min(4096, width - offset))
                 for offset in range(0, width, 4096)]
        return "{" + ",\n        ".join(reversed(words)) + "}"
    digits = max(1, (width + 3) // 4)
    return f"{width}'h{mask:0{digits}x}"


def testbench(nl: Netlist, expected: Mapping[str, int], care: Mapping[str, int],
              module: str = "logicsynth_top") -> str:
    """expected[o], care[o]: mat na 2^n bit (bit m = gia tri tai minterm m)."""
    n = len(nl.inputs)
    size = 1 << n
    outs = list(nl.outputs)
    lines = ["`timescale 1ns/1ps",
             "// Testbench vet can sinh tu dong boi LogicSynth",
             "module tb;",
             f"    reg  [{max(n - 1, 0)}:0] v;",
             "    integer i, loi;"]
    for o in outs:
        lines.append(f"    wire observed_{vid(o)};")
        lines.append(f"    reg [{size - 1}:0] kv_{vid(o)} = {_hex(expected[o], size)};")
        lines.append(f"    reg [{size - 1}:0] cs_{vid(o)} = {_hex(care[o], size)};")
    # bien thu i <=> bit (n-1-i) cua chi so minterm
    conns = [f".{vid(x)}(v[{n - 1 - i}])" for i, x in enumerate(nl.inputs)]
    conns += [f".{vid(o)}(observed_{vid(o)})" for o in outs]
    lines.append(f"    {vid(module)} dut ({', '.join(conns)});")
    lines += ["    initial begin",
              "        loi = 0;",
              f"        for (i = 0; i < {size}; i = i + 1) begin",
              f"            v = i; #1;"]
    for o in outs:
        w = vid(o)
        lines.append(f"            if (cs_{w}[i] && (observed_{w} !== kv_{w}[i])) begin")
        lines.append(f"                loi = loi + 1; $display(\"SAI {w} tai minterm %0d\", i);")
        lines.append("            end")
    lines += ["        end",
              "        if (loi == 0) $display(\"PASS\"); else $display(\"FAIL: %0d loi\", loi);",
              "        $finish;",
              "    end",
              "endmodule"]
    return "\n".join(lines) + "\n"


def reference_verilog(names: Sequence[str], outputs: Mapping[str, int],
                      care: Mapping[str, int], module: str = "reference") -> str:
    """Mo hinh tham chieu dang tong minterm - dung cho kiem chung tuong duong
    bang yosys (miter + sat) trong tests. Diem khong xac dinh lay theo mach."""
    n = len(names)
    lines = [f"module {vid(module)} (" + ", ".join(
        [f"input wire {vid(x)}" for x in names] + [f"output wire {vid(o)}" for o in outputs]) + ");",
        f"    wire [{max(n - 1, 0)}:0] v = {{" + ", ".join(vid(x) for x in names) + "};"]
    for o, mask in outputs.items():
        terms = [f"(v == {n}'d{m})" for m in range(1 << n) if mask >> m & 1]
        # OR thu gon tren mot phep ghep (cay cu phap nong, tranh tran ngan xep cua yosys)
        lines.append(f"    assign {vid(o)} = " + ("|{" + ", ".join(terms) + "}" if terms else "1'b0") + ";")
    lines.append("endmodule")
    return "\n".join(lines) + "\n"
