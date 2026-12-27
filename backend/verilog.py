"""Generate portable Verilog-2005 and deterministic exhaustive testbench.

Expected outputs are derived directly from original truth table, independently
of minimized terms and selected technology. Don't-care rows are masked.
"""
from __future__ import annotations
import shutil
import subprocess
import tempfile
from pathlib import Path

def _truth_function(name, values, n):
    """Generate independent decision DAG from the unminimized truth table.

    Reduction merges equal subtrees; this avoids giant Verilog integer
    constants and expensive variable indexing over 65,536-bit packed words.
    """
    nodes=[]
    memo={}
    def build(vals,bit):
        if len(vals)==1:
            return int(vals[0])
        if vals.count(vals[0])==len(vals):
            return int(vals[0])
        mid=len(vals)//2
        lo,hi=build(vals[:mid],bit-1),build(vals[mid:],bit-1)
        if lo==hi: return lo
        key=(bit,lo,hi)
        if key not in memo:
            memo[key]=len(nodes)+2
            nodes.append(key)
        return memo[key]
    root=build(bytes(values),n-1)
    def ref(i):
        return f"1'b{i}" if i<2 else f"d[{i-2}]"
    lines=[f"  function {name};",f"    input [{max(n-1,0)}:0] idx;"]
    if nodes: lines.append(f"    reg [{len(nodes)-1}:0] d;")
    lines.append("    begin")
    for i,(b,lo,hi) in enumerate(nodes):
        lines.append(f"      d[{i}] = idx[{b}] ? {ref(hi)} : {ref(lo)};")
    lines.extend([f"      {name} = {ref(root)};","    end","  endfunction"])
    return lines

def _interface(spec):
    # Deliberately numbered port names avoid Verilog keywords, collisions,
    # non-ASCII, and injection through user-defined names.
    return [f"v{i}" for i,_ in enumerate(spec["variables"])],[f"y{i}" for i,_ in enumerate(spec["outputs"])]

def _module_header(name,ports_in,ports_out):
    decl=[f"input wire {x}" for x in ports_in]+[f"output wire {x}" for x in ports_out]
    return f"module {name}({', '.join(decl)});"

def generate_verilog(spec,circuit,compile_if_available=True):
    ins,outs=_interface(spec)
    mapping="// Inputs: "+", ".join(f"{p} = {name}" for p,name in zip(ins,spec["variables"]))+"\n// Outputs: "+", ".join(f"{p} = {o['name']}" for p,o in zip(outs,spec["outputs"]))
    mapping=mapping.replace("\r"," ").replace("\x00"," ")
    # Strip comment-breaking newline in labels.
    safe_names=[str(n).replace("\n"," ").replace("\r"," ") for n in spec["variables"]]
    safe_outputs=[str(o["name"]).replace("\n"," ").replace("\r"," ") for o in spec["outputs"]]
    mapping="// Inputs: "+", ".join(f"{p} = {name}" for p,name in zip(ins,safe_names))+"\n// Outputs: "+", ".join(f"{p} = {name}" for p,name in zip(outs,safe_outputs))
    n=len(ins); rows=1<<n
    index="{"+", ".join(ins)+"}" if ins else "0"
    behavioral=[mapping,_module_header("logic_behavioral",ins,outs)]
    for i,o in enumerate(spec["outputs"]):
        behavior_values=[int(v==1) for v in o["values"]]
        care=[int(v in (0,1)) for v in o["values"]]
        if n:
            behavioral.extend(_truth_function(f"t{i}",behavior_values,n))
            behavioral.extend(_truth_function(f"c{i}",care,n))
            behavioral.append(f"  assign {outs[i]} = c{i}({index}) ? t{i}({index}) : 1'bx;")
        else:
            val = str(o["values"][0]).lower()
            behavioral.append(f"  assign {outs[i]} = 1'b{val};")
    behavioral.append("endmodule")
    structural=[mapping,_module_header("logic_structural",ins,outs)]
    node_to_wire={}
    for node in circuit["nodes"]:
        if node["type"]=="INPUT":
            node_to_wire[node["id"]]=ins[spec["variables"].index(node["label"])]
        elif node["type"]=="OUTPUT":
            node_to_wire[node["id"]]=outs[[o["name"] for o in spec["outputs"]].index(node["label"])]
            structural.append(f"  assign {node_to_wire[node['id']]} = {node_to_wire[node['inputs'][0]]};")
        elif node["type"]=="CONST":
            node_to_wire[node["id"]]=f"1'b{node['value']}"
        else:
            w=f"w{len(node_to_wire)}"
            node_to_wire[node["id"]]=w
            structural.append(f"  wire {w};")
            args=", ".join([w]+[node_to_wire[p] for p in node["inputs"]])
            structural.append(f"  {node['type'].lower()} u_{w}({args});")
    structural.append("endmodule")
    tb=["`timescale 1ns/1ps","module tb;"]
    if ins: tb.append("  reg "+", ".join(ins)+";")
    for i in range(len(outs)):
        tb.append(f"  wire b{i}, s{i};")
    tb.append("  logic_behavioral ref_impl("+", ".join([f".{x}({x})" for x in ins]+[f".{x}(b{i})" for i,x in enumerate(outs)])+");")
    tb.append("  logic_structural dut("+", ".join([f".{x}({x})" for x in ins]+[f".{x}(s{i})" for i,x in enumerate(outs)])+");")
    for i,o in enumerate(spec["outputs"]):
        tb.extend(_truth_function(f"exp{i}",[int(v==1) for v in o["values"]],n))
        tb.extend(_truth_function(f"care{i}",[int(v in (0,1)) for v in o["values"]],n))
    tb.extend(["  integer i; integer errors;","  initial begin","    errors = 0;",f"    for (i=0; i<{rows}; i=i+1) begin"])
    if ins: tb.append(f"      {index} = i;")
    tb.append("      #1;")
    for i in range(len(outs)):
        tb.extend([f"      if (care{i}(i) && ((s{i} !== exp{i}(i)) || (b{i} !== exp{i}(i)))) begin",
                   f'        $display("FAIL row=%0d output={i} expected=%b actual=%b", i, exp{i}(i), s{i});',
                   "        errors = errors+1;","      end"])
    tb.extend(["    end",f'    if (errors == 0) $display("PASS: {rows} combinations");','    else $display("FAIL: %0d mismatches", errors);',"    $finish;","  end","endmodule"])
    files={"behavioral.v":"\n".join(behavioral)+"\n","structural.v":"\n".join(structural)+"\n","testbench.v":"\n".join(tb)+"\n"}
    # CSV is the canonical independent expected test data (care mask per output).
    header=",".join([*ins,*outs])
    dataset=[header]
    for r in range(rows):
        inp=[str((r>>(n-1-j))&1) for j in range(n)]
        dataset.append(",".join(inp+[str(o["values"][r]) for o in spec["outputs"]]))
    files["expected.csv"]="\n".join(dataset)+"\n"
    report=compile_verilog(files) if compile_if_available else {"status":"not_run","log":"Chưa yêu cầu chạy Icarus Verilog."}
    return {"behavioral":files["behavioral.v"],"structural":files["structural.v"],"testbench":files["testbench.v"],"files":files,"compiler":report,
            "port_mapping":{"inputs":dict(zip(ins,safe_names)),"outputs":dict(zip(outs,safe_outputs))}}

def compile_verilog(files):
    compiler=shutil.which("iverilog"); runner=shutil.which("vvp")
    if not compiler or not runner:
        return {"status":"unavailable","log":"Không tìm thấy iverilog và vvp trong PATH. Có thể biên dịch thủ công sau khi cài Icarus Verilog."}
    try:
        with tempfile.TemporaryDirectory(prefix="logicsynth-verilog-") as d:
            path=Path(d)
            for name in ("behavioral.v","structural.v","testbench.v"):
                (path/name).write_text(files[name],encoding="utf-8")
            c=subprocess.run([compiler,"-g2005","-s","tb","-o","a.out","behavioral.v","structural.v","testbench.v"],cwd=d,capture_output=True,text=True,timeout=12)
            log=c.stdout+c.stderr
            if c.returncode:
                return {"status":"fail","log":log[:16000],"returncode":c.returncode}
            r=subprocess.run([runner,"a.out"],cwd=d,capture_output=True,text=True,timeout=15)
            log+=r.stdout+r.stderr
            return {"status":"pass" if r.returncode==0 and "PASS:" in r.stdout and "FAIL" not in r.stdout else "fail","log":log[:16000],"returncode":r.returncode}
    except subprocess.TimeoutExpired:
        return {"status":"resource_limit_reached","log":"Icarus Verilog đã vượt thời gian cho phép."}
    except OSError as e:
        return {"status":"error","log":str(e)}
