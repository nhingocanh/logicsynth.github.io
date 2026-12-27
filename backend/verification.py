"""Exhaustive independent truth-table comparison using packed truth vectors.

Each bit corresponds to exactly one truth-table index (MSB first).
Packing makes checking all 65536 assignments affordable without sampling.
"""
from __future__ import annotations
from time import perf_counter
from .circuit import eval_gate

def _pack(values):
    data = bytearray((len(values)+7)//8)
    for i,v in enumerate(values):
        if v == 1: data[i//8] |= 1 << (i%8)
    return int.from_bytes(data,'little')

def vectors(variables):
    n=len(variables)
    rows=1<<n
    mask=(1<<rows)-1
    # Column j repeats 2^k zeros then 2^k ones (least significant bit = row 0).
    # Duplicate the entire period by shifts, without scanning each row in Python.
    columns={}
    for j,name in enumerate(variables):
        run=1<<(n-1-j)
        value=((1<<run)-1)<<run
        period=2*run
        while period<rows:
            value |= value<<period
            period *= 2
        columns[name]=value
    return columns,mask

def evaluate_patterns(spec,result,bits,mask):
    outs={}
    for o in result["outputs"]:
        cover=0
        for p in o["patterns"]:
            cube=mask
            if len(p)!=len(spec["variables"]) or any(c not in "01-" for c in p):
                raise ValueError("Cube không hợp lệ.")
            for var,ch in zip(spec["variables"],p):
                if ch=="1": cube &= bits[var]
                elif ch=="0": cube &= bits[var]^mask
            cover |= cube
        outs[o["name"]]=cover if result["form"]=="SOP" else cover^mask
    return outs

def evaluate_circuit(circuit,bits,mask):
    vals={}
    for node in circuit["nodes"]:
        kind=node["type"]
        if kind=="INPUT": v=bits[node["label"]]
        elif kind=="CONST": v=mask if node["value"] else 0
        else: v=eval_gate(kind,[vals[p] for p in node["inputs"]],mask)
        vals[node["id"]]=v
    return {o["name"]:vals[o["node"]] for o in circuit["outputs"]}

def verify(spec,minimization,circuits,counterexample_limit=16):
    start=perf_counter()
    if len(spec["variables"])>16: raise ValueError("Kiểm chứng hỗ trợ tối đa 16 biến.")
    rows=1<<len(spec["variables"])
    bits,mask=vectors(spec["variables"])
    expected={o["name"]:(_pack(o["values"]),_pack([v in (0,1) for v in o["values"]])) for o in spec["outputs"]}
    pairs=[("minimized",evaluate_patterns(spec,minimization,bits,mask))]
    pairs.extend((name,evaluate_circuit(c,bits,mask)) for name,c in circuits.items())
    checks=[]; examples=[]; count=0; checked_outputs=0; assignments_union=0
    for label,actual in pairs:
        mismatches=0
        for out,(want,care) in expected.items():
            bad=(want^actual[out])&care
            mismatches+=bad.bit_count(); count+=bad.bit_count(); assignments_union|=bad
            checked_outputs+=care.bit_count()
            while bad and len(examples)<counterexample_limit:
                b=bad&-bad; idx=b.bit_length()-1; bad^=b
                assignment={v:(idx>>(len(bits)-1-j))&1 for j,v in enumerate(bits)}
                examples.append(dict(assignment=assignment,index=idx,output=out,expected=(want>>idx)&1,actual=(actual[out]>>idx)&1,source=label))
        checks.append({"name":label,"status":"pass" if not mismatches else "fail","mismatches":mismatches})
    return {"status":"pass" if count==0 else "fail","checked_combinations":rows,
            "checked_outputs":checked_outputs,"mismatches":count,"failed_assignments":assignments_union.bit_count(),
            "counterexamples":examples,"checks":checks,"elapsed_ms":round((perf_counter()-start)*1000,3),"strategy":"exhaustive packed bitsets"}
