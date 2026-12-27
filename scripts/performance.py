"""Profile and compare the original vector generator with production, same inputs."""
import sys,platform,statistics,time,cProfile,pstats,json,io,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.verification import vectors,_pack

def baseline(variables):
    n=len(variables)
    rows=1<<n
    return {name:_pack([(i>>(n-1-j))&1 for i in range(rows)]) for j,name in enumerate(variables)},(1<<rows)-1

def profile(fn):
    pr=cProfile.Profile()
    pr.runcall(fn,list('ABCDEFGHIJKLMNOP'))
    out=io.StringIO()
    pstats.Stats(pr,stream=out).strip_dirs().sort_stats('cumulative').print_stats(8)
    return out.getvalue()

def measure():
    results=[]
    for n in (4,8,12,16):
        names=list('ABCDEFGHIJKLMNOP')[:n]
        assert baseline(names)==vectors(names)
        times=[[],[]]
        for k in range(11):
            for i in (k%2,1-k%2):
                start=time.perf_counter_ns()
                (baseline,vectors)[i](names)
                times[i].append((time.perf_counter_ns()-start)/1e6)
        for impl,t in zip(('before','after'),times):
            a,b,c=statistics.quantiles(t,n=4,method='inclusive')
            results.append(dict(n=n,impl=impl,Q1=a,median=b,Q3=c,IQR=c-a,raw_ms=t))
    return results
if __name__=='__main__':
    cpu=platform.processor()
    if Path('/proc/cpuinfo').exists():
        cpu=next((s.split(':')[-1].strip() for s in Path('/proc/cpuinfo').read_text().splitlines() if s.startswith('model name')),cpu)
    print(json.dumps(dict(cpu=cpu,os=platform.platform(),python=platform.python_version(),
        ramBytes=os.sysconf('SC_PAGE_SIZE')*os.sysconf('SC_PHYS_PAGES') if hasattr(os,'sysconf') else None,
        before=profile(baseline),after=profile(vectors),rows=measure()),indent=2))
