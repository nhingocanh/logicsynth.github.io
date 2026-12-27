"""Giao dien dong lenh.

Vi du:
  python -m logicsynth.cli -n 4 -m 0,1,4,5,6,7,13,14,15
  python -m logicsynth.cli -e "x'y'z' + x'y'z + xyz" --single-letter --form POS
  python -m logicsynth.cli --pla benchmarks/data/rd53.pla --library nand --verilog out.v
"""
from __future__ import annotations

import argparse
import json
import sys

from logicsynth_api import handlers


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="logicsynth", description="Tong hop mach logic to hop")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--maxterms")
    src.add_argument("-m", "--minterms", help="danh sach minterm, vd 0,1,2,5-7")
    src.add_argument("-e", "--expr", help="bieu thuc (nhieu dau ra: 'f = ...; g = ...')")
    src.add_argument("-t", "--truth", help="cot bang chan ly, vd 11100111")
    src.add_argument("--pla", help="tep PLA (dinh dang Espresso)")
    ap.add_argument("-n", type=int, default=0, help="so bien (khi dung --minterms)")
    ap.add_argument("-d", "--dontcares", default="", help="danh sach dont care")
    ap.add_argument("--names", default="", help="ten bien, cach nhau boi dau phay")
    ap.add_argument("--single-letter", action="store_true", help="xy'z = x.y'.z")
    ap.add_argument("--form", default="SOP", choices=["SOP", "POS"])
    ap.add_argument("--objective", choices=["literals","terms","combined"], default="literals")
    ap.add_argument("--method", default="auto", choices=sorted(handlers.METHODS))
    ap.add_argument("--library", default="nand", choices=["aon", "nand", "nor"])
    ap.add_argument("--max-fanin", type=int, default=0)
    ap.add_argument("--verilog", help="ghi Verilog ra tep")
    ap.add_argument("--testbench", help="ghi testbench ra tep")
    ap.add_argument("--json", action="store_true", help="in toan bo ket qua JSON")
    a = ap.parse_args(argv)
    req: dict = {"form": a.form, "method": a.method, "library": a.library,
                 "max_fanin": a.max_fanin or None, "names": a.names or None}
    req["objective"] = a.objective
    if a.maxterms is not None:
        req.update(mode="maxterms", n=a.n, maxterms=a.maxterms, dontcares=a.dontcares)
    elif a.minterms is not None:
        req.update(mode="minterms", n=a.n, minterms=a.minterms, dontcares=a.dontcares)
    elif a.expr is not None:
        req.update(mode="expr", expr=a.expr, single_letter=a.single_letter)
    elif a.truth is not None:
        req.update(mode="truth", truth=a.truth)
    else:
        with open(a.pla, encoding="utf-8") as fh:
            req.update(mode="pla", pla=fh.read())
    try:
        res = handlers.synthesize(req)
    except (ValueError, KeyError) as e:
        print(f"Loi: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        for r in res["results"]:
            c = r["cover"]
            tag = "toi uu (da chung nhan)" if c["optimal"] else f"LB={c.get('lb',0)}"
            print(f"{r['name']} = {r['expression']}   [{r['literals']} tu to, {tag}, {c['method']}]")
        if res["multi"]:
            print("Chia se implicant:", "; ".join(res["multi"]["expressions"]))
        st = res["circuit"]["stats"]
        print(f"Mach ({a.library}): {st['gates']} cong, {st['gate_inputs']} dau vao, do sau {st['depth']}, "
              f"chi phi {st['cost']:g}; kiem chung vet can: {'DUNG' if res['circuit']['verified'] else 'SAI'}")
    if a.verilog:
        with open(a.verilog, "w", encoding="utf-8") as fh:
            fh.write(res["circuit"]["verilog"])
    if a.testbench and res["circuit"]["testbench"]:
        with open(a.testbench, "w", encoding="utf-8") as fh:
            fh.write(res["circuit"]["testbench"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
