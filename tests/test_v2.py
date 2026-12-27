"""Cross-version regressions exercised through the public entry points."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import app, analyze_data
from benchmarks.pla import parse_pla
from logicsynth.cli import main
from logicsynth_api.handlers import synthesize

client = TestClient(app)


@pytest.mark.parametrize('objective,expected', [('literals',(4,4)),('terms',(5,3)),('combined',(5,3))])
@pytest.mark.parametrize('method', ['auto','bnb','petrick'])
def test_joint_objectives(objective,expected,method):
    data = dict(variables=list('ABC'),outputs=[dict(name='Y',values='00-1-011'),
                dict(name='Z',values='11011111')],method=method,objective=objective,compile_verilog=False)
    res = analyze_data(data)
    r = res['minimization']
    assert r['status']=='proven_optimal' and r['gap']==0
    assert (r['literal_count'],r['term_count'])==expected
    assert res['verification']['status']=='pass'
    donor = synthesize(dict(mode='truth',truth='00-1-011,11011111',objective=objective))['multi']
    assert (donor['distinct_literals'],donor['distinct_terms'])==expected


@pytest.mark.parametrize('lib',['standard','nand','nor'])
def test_consensus(lib):
    result=analyze_data(dict(expression="F=AB+A'C; G=A",library=lib,compile_verilog=False))
    alt=result['hazard']
    assert alt['risks']==[dict(output='F',variable='A',pair=[3,7])]
    assert '-11' in alt['outputs'][0]['patterns']
    assert alt['verification']['status']=='pass'
    assert alt['outputs'][1]['patterns']==['1--']


@pytest.mark.parametrize('req',[dict(mode='expr',expr='v=ab'),
                                  dict(mode='minterms',n=13,minterms=[1,2]),
                                  dict(mode='minterms',n=16,minterms=[0,65535])])
def test_hdl_collision_and_width(req,tmp_path):
    circuit=synthesize(req)['circuit']
    assert circuit['testbench'] and circuit['verified']
    if not shutil.which('iverilog'):
        pytest.skip('Icarus required for HDL simulation')
    source=tmp_path/'combined.v'
    source.write_text(circuit['verilog']+circuit['testbench'])
    subprocess.run(['iverilog','-g2012','-o','tb',source],cwd=tmp_path,check=True)
    run=subprocess.run(['vvp','tb'],cwd=tmp_path,check=True,capture_output=True,text=True)
    assert 'PASS' in run.stdout and 'FAIL' not in run.stdout


def test_pla_import_and_default_dc():
    spec=client.post('/api/pla',json={'text':'.i 1\n.o 2\n0|1-\n1 0 1\n.e'}).json()
    assert spec['outputs'][1]['values']==['X',1]
    assert client.post('/api/pla',json={'text':'no'}).status_code==422
    assert client.post('/api/analyze',json=spec).json()['verification']['status']=='pass'
    files=list((Path(__file__).parents[1]/'benchmarks/data').glob('*.pla'))
    assert len(files)==30
    for path in files:
        spec,rows=parse_pla(path.read_text())
        assert rows and spec['outputs']


def test_cli_maxterms_and_pos(capsys):
    assert main(['--maxterms','0,3','-n','2','--form','POS','--json'])==0
    assert json.loads(capsys.readouterr().out)['circuit']['verified']
    result=synthesize(dict(mode='truth',truth='1010,1010',form='POS'))
    assert result['multi']['distinct_terms']==1 and result['circuit']['verified']
    for payload in [dict(form='POS',expr='xy'),dict(expr='f=xy;g=x'),dict(expr='xy',before={'x':3})]:
        assert client.post('/api/simulate',json=dict(mode='expr',**payload)).status_code==400
