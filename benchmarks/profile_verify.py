"""N1 performance comparison: independent scalar traversal vs packed bitsets."""
from pathlib import Path
import cProfile,pstats,io,json,platform,statistics
from time import perf_counter
from backend.circuit import map_circuit,simulate
from backend.verification import evaluate_circuit,vectors,_pack

def workload():
    variables=list("ABCDEFGHIJKLMNOP")
    values=[int(bool(i&0x8000 and i&0x4000) or bool(i&0x2000)!=bool(i&0x1000)) for i in range(65536)]
    spec={"variables":variables,"outputs":[{"name":"Y","values":values}]}
    cube={"form":"SOP","outputs":[{"name":"Y","patterns":["11"+"-"*14,"--01"+"-"*12,"--10"+"-"*12]}]}
    return spec,map_circuit(spec,cube)

def scalar(spec,circuit):
    count=0
    for i,expected in enumerate(spec["outputs"][0]["values"]):
        assignment={v:(i>>(15-j))&1 for j,v in enumerate(spec["variables"])}
        count+=simulate(circuit,assignment)["outputs"]["Y"]!=expected
    return count

def packed(spec,circuit):
    v,mask=vectors(spec["variables"])
    result=evaluate_circuit(circuit,v,mask)["Y"]
    return (result^_pack(spec["outputs"][0]["values"])).bit_count()

def stats(samples):
    q=statistics.quantiles(samples,n=4,method="inclusive")
    return {"samples_ms":[round(x,3) for x in samples],"median_ms":round(statistics.median(samples),3),"iqr_ms":round(q[2]-q[0],3)}

def main():
    spec,circuit=workload()
    r={"environment":platform.platform(),"workload":"16 variables, 65,536 rows, F=AB+C XOR D, one standard netlist", "runs":5}
    for func in (scalar,packed):
        samples=[]
        for _ in range(5):
            t=perf_counter(); mismatch=func(spec,circuit); samples.append((perf_counter()-t)*1000)
            assert mismatch==0
        r[func.__name__]=stats(samples)
    r["speedup"]=round(r["scalar"]["median_ms"]/r["packed"]["median_ms"],2)
    prof=cProfile.Profile();prof.enable();scalar(spec,circuit);prof.disable()
    s=io.StringIO()
    pstats.Stats(prof,stream=s).sort_stats("cumulative").print_stats(12)
    r["scalar_profile"]=s.getvalue()
    path=Path(__file__).resolve().parent/"verification_profile.json"
    path.write_text(json.dumps(r,ensure_ascii=False,indent=2))
    print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
