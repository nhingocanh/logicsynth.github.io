"""Independent enumeration of ternary cubes and coverage obligations."""
import itertools as it
import shutil
import unittest
from hypothesis import given, settings, strategies as st
from backend.engine.minimize import minimize, qmc, kmap, combine, chart_for
from backend.verification import vectors, verify
from backend.circuit import map_circuit, simulate
from backend.verilog import generate_verilog

def cells(p):
    return {i for i in range(2**len(p)) if all(c=='-' or int(c)==b
        for c,b in zip(p,map(int,format(i,f'0{len(p)}b'))))}

def oracle(spec,form):
    n=len(spec['variables'])
    target=int(form=='SOP')
    outs=[o['values'] for o in spec['outputs']]
    need=frozenset((j,i) for j,row in enumerate(outs) for i,v in enumerate(row) if v==target)
    dp={frozenset():(0,0)}
    for p in map(''.join,it.product('01-',repeat=n)):
        c=cells(p)
        covered=frozenset((j,i) for j,row in enumerate(outs) if all(row[t] in (target,'X') for t in c)
                          for i in c if row[i]==target)
        if covered:
            for s,(l,k) in list(dp.items()):
                dest=s|covered
                dp[dest]=min(dp.get(dest,(999,999)),(l+n-p.count('-'),k+1))
    return dp[need]

class Academic(unittest.TestCase):
    def test_columns(self):
        for n in range(1,17):
            names=list(range(n))
            cols,mask=vectors(names)
            self.assertEqual(mask,(1<<(1<<n))-1)
            for j in names:
                self.assertEqual(format(cols[j],f'0{1<<n}b')[::-1],
                    ''.join(str((r>>(n-j-1))&1) for r in range(1<<n)))

    @settings(max_examples=100,derandomize=True,deadline=None)
    @given(st.lists(st.sampled_from([0,1,'X']),min_size=16,max_size=16),st.booleans())
    def test_prime_essential_gray(self,row,pos):
        target=int(not pos)
        on={i for i,v in enumerate(row) if v==target}
        dc={i for i,v in enumerate(row) if v=='X'}
        legal={p:cells(p) for p in map(''.join,it.product('01-',repeat=4)) if cells(p)<=on|dc and cells(p)&on}
        primes={p for p in legal if not any(legal[p]<s for s in legal.values())}
        self.assertEqual(set(qmc(on,dc,4)['primes']),primes)
        essential={p for p in primes if any(sum(i in legal[q] for q in primes)==1 for i in legal[p]&on)}
        self.assertEqual(set(chart_for(sorted(primes),on)[1]),essential)
        spec=dict(variables=list('ABCD'),outputs=[dict(name='Y',values=row)])
        result=minimize(spec,'POS' if pos else 'SOP')
        self.assertTrue(essential<=set(result['outputs'][0]['patterns']))
        m=kmap(spec,result)['outputs'][0]
        self.assertEqual(set().union(*(set(g['indices']) for g in m['groups']))-dc,on)
        for g in m['groups']:
            self.assertEqual(set(g['indices']),cells(g['pattern']))
            self.assertTrue(g['valid'])
        for axis in ('rows','cols'):
            a=m['layers'][0][axis]
            self.assertTrue(all(sum(x!=y for x,y in zip(u,v))==1 for u,v in zip(a,a[1:]+a[:1])))

    @settings(max_examples=80,derandomize=True,deadline=None)
    @given(st.text(alphabet='01-',min_size=1,max_size=6),st.integers(0,5))
    def test_cube_law(self,p,k):
        k%=len(p)
        a,b,c=[p[:k]+t+p[k+1:] for t in '01-']
        self.assertEqual(combine(a,b),c)
        self.assertEqual(cells(a)|cells(b),cells(c))
        self.assertFalse(cells(a)&cells(b))

    @settings(max_examples=90,derandomize=True,deadline=None)
    @given(st.lists(st.sampled_from([0,1,'X']),min_size=8,max_size=8),st.integers(2,4))
    def test_joint(self,row,fan):
        self.check_joint(row,fan)

    def check_joint(self,row,fan):
        spec=dict(variables=['A','B'],outputs=[dict(name='Y',values=row[:4]),dict(name='Z',values=row[4:])])
        for form in ['SOP','POS']:
            best=oracle(spec,form)
            for method in ['petrick','bnb','auto']:
                r=minimize(spec,form,method)
                self.assertEqual((r['literal_count'],r['term_count']),best,(row,form,method))
                self.assertEqual(r['lower_bound'],r['upper_bound'])
                self.assertEqual(r['status'],'proven_optimal')
                for lib in ['standard','nand','nor']:
                    c=map_circuit(spec,r,lib,fan)
                    for i in range(4):
                        actual=simulate(c,{'A':i//2,'B':i%2})['outputs']
                        for out in spec['outputs']:
                            if out['values'][i]!='X':
                                self.assertEqual(actual[out['name']],out['values'][i])

    @unittest.skipUnless(shutil.which('iverilog') and shutil.which('vvp'),'Icarus unavailable')
    def test_hdl(self):
        for row in ['00001111','1X01XX01','XXXXXXXX','01101001','11110000']:
            spec=dict(variables=['A','B'],outputs=[dict(name='Y',values=list(map(lambda x:x if x=='X' else int(x),bits))) for bits in [row[:4]]])
            spec['outputs'].append(dict(name='Z',values=['X' if x=='X' else int(x) for x in row[4:]]))
            for form,lib in it.product(['SOP','POS'],['standard','nand','nor']):
                report=generate_verilog(spec,map_circuit(spec,minimize(spec,form),lib,2))['compiler']
                self.assertEqual(report['status'],'pass',report)

class CertificateRegression(unittest.TestCase):
    def test_partition_is_not_prime(self):
        from backend.engine.boolean import normalize
        spec=normalize(dict(variables=list('ABCDEFGHIJKLM'),expression='Y=A+B'))
        r=minimize(spec)
        o=r['outputs'][0]
        self.assertEqual(r['status'],'resource_limit_reached')
        self.assertFalse(o['chart_certified'])
        self.assertIn('01'+'-'*11,o['patterns'])  # can expand to -1...
        self.assertEqual((o['essential'],o['primes']),([],[]))
        self.assertFalse(any(x['essential'] for x in o['chart']['rows']))
        self.assertEqual(r['cover_trace'][-1]['type'],'pool_optimal')
        self.assertEqual(verify(spec,r,{})['status'],'pass')

class SolverInvariants(unittest.TestCase):
    @settings(max_examples=60,deadline=None,derandomize=True)
    @given(st.lists(st.sampled_from([0,1,'X']),min_size=8,max_size=8),st.booleans())
    def test_search_bounds_and_absorption(self,row,pos):
        spec=dict(variables=list('ABC'),outputs=[dict(name='Y',values=row)])
        form='POS' if pos else 'SOP'
        opt=oracle(spec,form)
        for solver in ('petrick','bnb'):
            r=minimize(spec,form,solver)
            self.assertEqual((r['literal_count'],r['term_count']),opt)
            for event in r['cover_trace']:
                if event['type']=='prune':
                    self.assertGreaterEqual(tuple(event['lower_bound']),tuple(event['best_cost']))
                if event['type']=='petrick':
                    products=list(map(set,event['products']))
                    for a,b in it.permutations(products,2):
                        self.assertFalse(a<=b)
            for p in r['outputs'][0]['patterns']:
                for i,v in enumerate(p):
                    if v=='-':continue
                    expanded=cells(p[:i]+'-'+p[i+1:])
                    self.assertTrue(any(row[k]==int(pos) for k in expanded))

    @settings(max_examples=36,deadline=None,derandomize=True)
    @given(st.integers(1,6),st.integers(0,63))
    def test_gray_layers_and_wrap(self,n,mask):
        row=[int(i&mask==0) for i in range(1<<n)]
        spec=dict(variables=list('ABCDEF')[:n],outputs=[dict(name='Y',values=row)])
        layers=kmap(spec,minimize(spec))['layers']
        labels=[x['label'] for x in layers]
        for axis in [labels,layers[0]['rows'],layers[0]['cols']]:
            if len(axis)>1:
                for u,v in zip(axis,axis[1:]+axis[:1]):
                    self.assertEqual(sum(x!=y for x,y in zip(u,v)),1)
        self.assertEqual(sorted(c['index'] for layer in layers for r in layer['cells'] for c in r),list(range(1<<n)))
