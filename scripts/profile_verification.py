"""Reproducible bit-packed vs scalar exhaustive verification study."""
from __future__ import annotations
import cProfile, io, json, platform, pstats, statistics, sys
from pathlib import Path
from time import perf_counter
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.engine.boolean import normalize
from backend.engine.minimize import minimize, matches
from backend.circuit import map_circuit, simulate, LIBRARIES
from backend.verification import verify

def scalar(spec, result, maps):
    mismatches = 0
    variables = spec["variables"]
    for i in range(1 << len(variables)):
        bits = {v:(i >> (len(variables)-j-1)) & 1 for j,v in enumerate(variables)}
        outputs = {o["name"]:int(any(matches(p,i) for p in o["patterns"])) ^ (result["form"] == "POS") for o in result["outputs"]}
        candidates = [outputs] + [simulate(c,bits)["outputs"] for c in maps.values()]
        for actual in candidates:
            for out in spec["outputs"]:
                want = out["values"][i]
                mismatches += int(want in (0,1) and actual[out["name"]] != want)
    return mismatches

def packed(spec,result,maps):
    return verify(spec,result,maps)["mismatches"]

def run(fn, args, repeats):
    times=[]
    for _ in range(repeats):
        start=perf_counter(); errors=fn(*args); times.append((perf_counter()-start)*1000)
        assert errors==0
    quartiles=statistics.quantiles(times,n=4,method="inclusive")
    return {"median_ms":round(statistics.median(times),3),"q1_ms":round(quartiles[0],3),"q3_ms":round(quartiles[2],3),"samples_ms":[round(x,3) for x in times],"repeats":repeats}

def main():
    rows=[]
    for n in [8,12,16]:
        spec=normalize({"expression":"Y = A","variables":[chr(65+i) for i in range(n)]})
        result=minimize(spec); maps={lib:map_circuit(spec,result,lib) for lib in LIBRARIES}
        args=(spec,result,maps)
        # Exactly the same function, input, output and four comparisons.
        a=run(scalar,args,5); b=run(packed,args,5)
        rows.append({"variables":n,"combinations":1<<n,"scalar":a,"packed":b,"ratio":round(a["median_ms"]/max(b["median_ms"],.001),2)})
    profile=cProfile.Profile()
    profile.enable(); scalar(*args); profile.disable()
    out=io.StringIO(); pstats.Stats(profile,stream=out).sort_stats("cumulative").print_stats(12)
    result={"study":"Equivalent exhaustive verification on projection Y=A, n=8/12/16; input vector and all 3 netlists verified; scalar oracle vs production packed bitset.","python":platform.python_version(),"platform":platform.platform(),"processor":platform.processor(),"rows":rows,"scalar_profile":out.getvalue()}
    path=Path(__file__).resolve().parents[1]/"benchmarks"/"verification_projection_profile.json"; path.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
