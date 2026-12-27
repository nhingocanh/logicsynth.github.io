"""Reproducible targeted mutation analysis; every mutant is run in its own temp copy.
This is not a full automatic mutation-testing tool: the mutation set is explicit."""
from pathlib import Path
import shutil, tempfile, subprocess, sys, json, time
ROOT=Path(__file__).resolve().parents[1]
MUTANTS=[
    ('QMC neighbor', 'minimize.py', "if c!='0':continue", "if c!='1':continue"),
    ('Merge difference count', 'minimize.py', 'if len(diff)!=1:return None', 'if len(diff)>1:return None'),
    ('Wrong target polarity', 'minimize.py', "target_value=1 if form=='SOP' else 0", "target_value=0 if form=='SOP' else 1"),
    ('Forget forbidden output cells', 'minimize.py', 'if mask&on_masks[j] and not mask&off_masks[j]', 'if mask&on_masks[j]'),
    ('Petrick maximize instead of minimize', 'minimize.py', 'best=min(choices,key=', 'best=max(choices,key='),
    ('Unsafe B&B prune', 'minimize.py', 'if lower>=score(best,patterns,objective):','if lower<=score(best,patterns,objective):'),
    ('Wrong bit order', 'boolean.py', 'idx>>(n-1-j)', 'idx>>j'),
    ('Wrong POS literal polarity', 'minimize.py', "v if bit=='0' else f\"{v}'\"", "v if bit=='1' else f\"{v}'\""),
]
results=[]
for name,module,old,new in MUTANTS:
    with tempfile.TemporaryDirectory(prefix='logicsynth_mutant_') as tmp:
        dst=Path(tmp)
        shutil.copytree(ROOT/'backend'/'engine',dst/'backend'/'engine',ignore=shutil.ignore_patterns('__pycache__'))
        (dst/'backend'/'__init__.py').touch()
        (dst/'tests').mkdir()
        shutil.copy(ROOT/'tests'/'test_engine.py',dst/'tests'/'test_engine.py')
        path=dst/'backend'/'engine'/module
        src=path.read_text()
        if old not in src:
            results.append({'mutant':name,'status':'invalid (source changed)'})
            continue
        path.write_text(src.replace(old,new,1))
        start=time.perf_counter()
        try:
            p=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-p','test_engine.py'],cwd=dst,capture_output=True,text=True,timeout=60)
            # Count assertion failures, never an import error or a broken test runner.
            status='survived' if p.returncode==0 else ('killed' if 'FAIL: test_' in p.stderr else 'review')
            result={'mutant':name,'status':status,'seconds':round(time.perf_counter()-start,3)}
        except subprocess.TimeoutExpired:
            result={'mutant':name,'status':'timeout (not counted as killed)','seconds':60}
        results.append(result)
        print(json.dumps(result),flush=True)
valid=sum(x['status'] in ('killed','survived') for x in results)
killed=sum(x['status']=='killed' for x in results)
summary={'mutations':results,'killed':killed,'executed_without_timeout':valid,'mutation_score_percent':round(killed*100/valid,2) if valid else None}
(ROOT/'docs'/'engine_mutation_results.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))

if valid != len(MUTANTS) or killed != valid: raise SystemExit(1)
