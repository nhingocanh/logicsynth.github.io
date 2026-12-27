"""Actual repeatable MCNC PLA comparison. Never synthesizes reference figures.

python -m benchmarks.runner [--espresso /path/to/espresso] [--repeats 5]
"""
from __future__ import annotations
import argparse,csv,hashlib,json,platform,shutil,subprocess,statistics,sys
from pathlib import Path
from time import perf_counter
from .pla import parse_pla,literal_count
from backend.engine.minimize import minimize

ROOT=Path(__file__).resolve().parent
DATA=ROOT/"data"
def _time_stats(times):
    if not times: return None,None
    quartiles=statistics.quantiles(times,n=4,method="inclusive") if len(times)>1 else [times[0]]*3
    return round(statistics.median(times),3),round(quartiles[2]-quartiles[0],3)

def _equiv(spec,other):
    return len(spec["outputs"])==len(other["outputs"]) and all(
        len(a["values"])==len(b["values"]) and all(x not in (0,1) or y==x for x,y in zip(a["values"],b["values"]))
        for a,b in zip(spec["outputs"],other["outputs"])
    )

def _equiv_ours(spec,result):
    from backend.verification import vectors,evaluate_patterns,_pack
    bits,mask=vectors(spec["variables"])
    actual=evaluate_patterns(spec,result,bits,mask)
    return all(not ((_pack(o["values"])^actual[o["name"]])&_pack([v in (0,1) for v in o["values"]])) for o in spec["outputs"])

def run(espresso=None,repeats=5):
    executable=espresso or shutil.which("espresso")
    rows=[]; errors=[]
    for path in sorted(DATA.glob("*.pla")):
        spec,products=parse_pla(path.read_text(encoding="ascii"))
        our_times=[]; ref_times=[]; result=None; ref_result=None; err=None
        try:
            for _ in range(repeats):
                tick=perf_counter()
                result=minimize(spec,form="SOP",method="bnb",objective="literals",budget=0.75)
                our_times.append(1000*(perf_counter()-tick))
        except Exception as e: err=f"LogicSynth: {e}"
        if executable:
            try:
                for _ in range(repeats):
                    tick=perf_counter()
                    p=subprocess.run([executable,str(path)],capture_output=True,text=True,timeout=20)
                    ref_times.append(1000*(perf_counter()-tick))
                    if p.returncode: raise ValueError(p.stderr[:1000])
                    ref_spec,ref_products=parse_pla(p.stdout)
                    if not _equiv(spec,ref_spec): raise ValueError("Espresso output is not equivalent on care set")
                    ref_result=literal_count(ref_products)
            except (OSError,ValueError,subprocess.TimeoutExpired) as e:
                err=(err+"; " if err else "")+f"Espresso: {e}"; ref_result=None
        own_ms,own_iqr=_time_stats(our_times); ref_ms,ref_iqr=_time_stats(ref_times)
        patterns={(p,"1") for o in result["outputs"] for p in o["patterns"]} if result else []
        row={"name":path.stem,"variables":len(spec["variables"]),"outputs":len(spec["outputs"]),"source":"Espresso distribution MCNC (see data/NOTICE.txt)",
             "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"input_literals":literal_count(products),
             "our_literals":literal_count(patterns) if result else None,"reference_literals":ref_result,
             "our_ms":own_ms,"our_iqr_ms":own_iqr,"reference_ms":ref_ms,"reference_iqr_ms":ref_iqr,
             "our_status":result.get("status") if result else "error","our_equivalent":_equiv_ours(spec,result) if result else False,
             "reference_status":"pass" if ref_result is not None else "unavailable" if not executable else "error",
             "repeats":repeats,"error":err}
        for label,samples in [('our',our_times),('reference',ref_times)]:
            q=statistics.quantiles(samples,n=4,method="inclusive") if len(samples)>1 else [None]*3
            row[label+'_q1_ms']=round(q[0],3) if q[0] is not None else None
            row[label+'_q3_ms']=round(q[2],3) if q[2] is not None else None
        rows.append(row)
        print(json.dumps(row,ensure_ascii=False),flush=True)
    ok=bool(rows) and all(r["our_equivalent"] and r["reference_status"]=="pass" for r in rows)
    report={"status":"pass" if ok else "partial","tool":"Espresso logic minimizer (external executable)" if executable else None,
            "message":"So sánh thực nghiệm, chi phí input literals duy nhất; median/IQR, không gồm output-plane connections." if ok else "Kết quả chưa đủ: kiểm tra log, dữ liệu và công cụ tham chiếu.",
            "search_budget_seconds":0.75,"environment":{"python":sys.version.split()[0],"platform":platform.platform(),"processor":platform.processor(),"machine":platform.machine(),"cpu":next((l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")),None) if Path("/proc/cpuinfo").exists() else platform.processor(),"espresso_path":str(executable) if executable else None},
            "rows":rows}
    (ROOT/"results.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    if rows:
        with (ROOT/"results.csv").open("w",newline="",encoding="utf-8-sig") as f:
            wr=csv.DictWriter(f,fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
    return report
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--espresso"); parser.add_argument("--repeats",type=int,default=5,choices=range(1,31))
    args=parser.parse_args(); run(args.espresso,args.repeats)
