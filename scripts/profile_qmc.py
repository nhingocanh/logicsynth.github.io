"""Profile and measure naive pairwise QMC vs neighbor-index implementation.
Seeded synthetic dataset—not MCNC, no claim about external baselines."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cProfile,io,pstats,itertools,platform,random,statistics,time,json
from backend.engine.minimize import combine,qmc,binary

def naive(target,n):
    current={binary(i,n) for i in target}
    primes=set()
    while current:
        used=set();merged=set()
        for a,b in itertools.combinations(current,2):
            p=combine(a,b)
            if p is not None:
                used.update([a,b]);merged.add(p)
        primes.update(current-used)
        current=merged
    return primes

def indexed(target,n):
    result=qmc(target,set(),n)
    assert result['complete']
    return set(result['primes'])

def measure(fn,target,n,repeats=9):
    durations=[]
    for _ in range(repeats):
        start=time.perf_counter();fn(target,n);durations.append((time.perf_counter()-start)*1000)
    quartiles=statistics.quantiles(durations,n=4)
    profiler=cProfile.Profile();profiler.enable();fn(target,n);profiler.disable()
    out=io.StringIO();pstats.Stats(profiler,stream=out).strip_dirs().sort_stats('cumulative').print_stats(8)
    return {'runs_ms':[round(v,4) for v in durations],'median_ms':round(statistics.median(durations),4),'q1_ms':round(quartiles[0],4),'q3_ms':round(quartiles[2],4),'profile':out.getvalue()}

if __name__=='__main__':
    seed=20261227;n=8
    target=set(random.Random(seed).sample(range(2**n),128))
    assert naive(target,n)==indexed(target,n)
    old=measure(naive,target,n);new=measure(indexed,target,n)
    report={'seed':seed,'dataset':'synthetic 8-variable, 128 distinct ON cells, no DC','environment':platform.platform(),'python':platform.python_version(),'primes_verified_equal':len(naive(target,n)),'pairwise_baseline':old,'neighbor_index_actual':new,'median_speedup':round(old['median_ms']/new['median_ms'],3)}
    path=Path(__file__).resolve().parents[1]/'docs'/'qmc_performance.json'
    path.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
