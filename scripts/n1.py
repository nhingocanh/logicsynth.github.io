"""Independent scalar oracle, all widths, no production simulator for the expected answer."""
import sys, json, itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.main import analyze_data
from backend.circuit import map_circuit

def scalar(nodes,env):
    values={}
    for g in nodes:
        args=[values[x] for x in g['inputs']]
        op=g['type']
        if op=='INPUT':v=env[g['label']]
        elif op=='CONST':v=g['value']
        elif op=='OUTPUT':v=args[0]
        elif op=='NOT':v=not args[0]
        elif op=='AND':v=all(args)
        elif op=='OR':v=any(args)
        elif op=='NOR':v=not any(args)
        elif op=='NAND':v=not all(args)
        else:raise ValueError(op)
        values[g['id']]=v
    return v

for n in range(1,17):
    names=list('ABCDEFGHIJKLMNOP')[:n]
    expr='Y=A' if n==1 else 'Y=A XOR '+names[-1]
    data=analyze_data(dict(expression=expr,variables=names,library='nand'))
    report=data['verification']
    assert report['status']=='pass' and report['checked_combinations']==1<<n
    nets=[map_circuit(data['spec'],data['minimization'],lib)['nodes'] for lib in ['standard','nand','nor']]
    for bits in itertools.product([0,1],repeat=n):
        want=bits[0] if n==1 else bits[0]^bits[-1]
        env=dict(zip(names,bits))
        for nodes in nets:
            assert scalar(nodes,env)==want,(expr,bits,nodes)
    print(json.dumps(dict(n=n,rows=1<<n,expr=expr,independent=True,hdl=data['verilog']['compiler'])),flush=True)
    assert report['verilog_checked_combinations']==1<<n
