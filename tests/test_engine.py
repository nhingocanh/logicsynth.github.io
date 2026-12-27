"""Algorithm correctness: independently enumerate cubes and use subset DP as oracle."""
import itertools
import random
import unittest
from unittest.mock import patch
from backend.engine.boolean import normalize, parse, evaluate, tokenize
from backend.engine.minimize import (
    combine,expand,matches,qmc,minimize,kmap,gray
)

def cube_indices(pattern):
    # Deliberately independent of engine.expand: enumerate every assignment.
    return {idx for idx in range(2**len(pattern)) if all(a==b or a=='-' for a,b in zip(pattern,format(idx,'0'+str(len(pattern))+'b')))}

def independent_optimum(spec,form,objective='literals'):
    n=len(spec['variables']); size=1<<n
    target=1 if form=='SOP' else 0
    need={(j,i) for j,o in enumerate(spec['outputs']) for i,v in enumerate(o['values']) if v==target}
    # Bitmask DP over all subsets of demanded output-minterm pairs. All 3^n cubes
    # are checked directly for forbidden assignments; no algorithm prime chart used.
    column_ids={col:k for k,col in enumerate(sorted(need))}
    dp={0:(0,0)}
    for bits in itertools.product('01-',repeat=n):
        p=''.join(bits)
        indices=cube_indices(p)
        covered=set()
        for j,o in enumerate(spec['outputs']):
            if all(o['values'][i] in (target,'X') for i in indices):
                covered|={(j,i) for i in indices if o['values'][i]==target}
        if not covered:continue
        mask=sum(1<<column_ids[c] for c in covered)
        cost=(sum(ch!='-' for ch in p),1) if objective=='literals' else (1,sum(ch!='-' for ch in p))
        for old,value in list(dp.items()):
            new=old|mask; score=value[0]+cost[0],value[1]+cost[1]
            if new not in dp or score<dp[new]:dp[new]=score
    return dp[(1<<len(need))-1]

def check_cover(spec,result):
    n=len(spec['variables'])
    for inp,out in zip(spec['outputs'],result['outputs']):
        for i,v in enumerate(inp['values']):
            if v=='X':continue
            in_cover=any(i in cube_indices(p) for p in out['patterns'])
            expected=int(in_cover) if result['form']=='SOP' else int(not in_cover)
            if expected!=v:return False
    return True

class TestParser(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(normalize({'expression':"F=A'B + BC + AC'"})['outputs'][0]['values'],[0,0,1,1,1,0,1,1])
        for expression,values in [('A AND B',[0,0,0,1]),('A OR B',[0,1,1,1]),('A NAND B',[1,1,1,0]),('A NOR B',[1,0,0,0]),('A XOR B',[0,1,1,0]),('A XNOR B',[1,0,0,1]),('NOT A',[1,0])]:
            with self.subTest(expression=expression):
                self.assertEqual(normalize({'expression':expression})['outputs'][0]['values'],values)
        self.assertEqual(evaluate(parse("(A+B)'"),{'A':0,'B':0}),1)
        self.assertEqual(normalize({'expression':'F(A,B)=Σm(0,1) + d(3)'})['outputs'][0]['values'],[1,1,0,'X'])
        self.assertEqual(normalize({'expression':'F(A,B)=ΠM(0,1) + d(3)'})['outputs'][0]['values'],[0,0,1,'X'])
        self.assertEqual(normalize({'expression':'F=A+B\nG=A^B'})['outputs'][1]['values'],[0,1,1,0])
    def test_modes(self):
        self.assertEqual(normalize({'variables':['B','A'],'expression':'A'})['outputs'][0]['values'],[0,1,0,1])
        self.assertEqual(normalize({'variables':['A','B'],'minterms':[]})['outputs'][0]['values'],[0]*4)
        self.assertEqual(normalize({'variables':['A','B'],'maxterms':[]})['outputs'][0]['values'],[1]*4)
        self.assertEqual(normalize({'variables':'A,B','outputs':{'S':'01X0','Y':[1,0,0,1]}})['outputs'][0]['values'],[0,1,'X',0])
        spec=normalize({'csv':'A,B,F,G\n1,1,1,1\n0,0,0,0\n0,1,X,1\n1,0,1,0'})
        self.assertEqual(spec['outputs'][0]['values'],[0,'X',1,1])
    def test_invalid(self):
        invalid=[{'expression':'A+'},{'expression':'A or'},{'expression':'(A+B'},{'expression':'A$B'},{'variables':['A'],'expression':'B'}, {'variables':['A','A'],'values':[0,1]}, {'variables':['A'],'minterms':[2]}, {'variables':['A'],'minterms':[1], 'dont_care':[1]}, {'variables':['A'],'values':[0,2]}, {'variables':['A'],'values':[0,0,1,1]}, {'csv':'A,F\n0,1\n0,0'}, {'variables':[{}],'expression':'A'}, {'outputs':[{'expression':[]}]}, {'outputs':[]}, {'expression':'F(A,B)=A\nG(B,A)=B'}, {'expression':'F=F'}]
        for payload in invalid:
            with self.subTest(payload=payload),self.assertRaises(ValueError):normalize(payload)

class TestMath(unittest.TestCase):
    def test_identical_cube_never_merges(self):
        for p in ('0','11','0-1','---'):
            try:
                actual=combine(p,p)
            except IndexError as exc:
                self.fail(f"Identical cubes have no differing position: {exc}")
            self.assertIsNone(actual)

    def test_merge_invariant(self):
        # Exhaustively check every pair of cubes through four variables.
        for n in range(1,5):
            all_cubes=[''.join(p) for p in itertools.product('01-',repeat=n)]
            for a,b in itertools.product(all_cubes,repeat=2):
                merged=combine(a,b)
                differs=sum(x!=y for x,y in zip(a,b))
                valid=differs==1 and all((x=='-')==(y=='-') for x,y in zip(a,b))
                self.assertEqual(merged is not None,valid)
                if merged is not None:
                    self.assertEqual(cube_indices(merged),cube_indices(a)|cube_indices(b))
    def test_all_binary_n3(self):
        n=3;variables=list('ABC')
        for table in itertools.product([0,1],repeat=8):
            spec={'variables':variables,'outputs':[{'name':'F','values':list(table)}]}
            for form in ('SOP','POS'):
                expected=independent_optimum(spec,form)
                target={i for i,v in enumerate(table) if v==(1 if form=='SOP' else 0)}
                allowed=target
                all_primes={''.join(p) for p in itertools.product('01-',repeat=n) if cube_indices(''.join(p))<=allowed and all(not cube_indices(''.join(p[:j])+ '-' + ''.join(p[j+1:]))<=allowed for j,b in enumerate(p) if b!='-')}
                self.assertEqual(set(qmc(target,set(),n)['primes']),all_primes)
                for method in ('petrick','branch_and_bound'):
                    r=minimize(spec,form,method)
                    self.assertEqual(r['status'],'proven_optimal')
                    self.assertEqual((r['literal_count'],r['term_count']),expected)
                    self.assertTrue(check_cover(spec,r))
    def test_seeded_dont_care_property(self):
        rng=random.Random(20261227)
        for _ in range(35):
            n=3;spec={'variables':list('ABC'),'outputs':[{'name':'F','values':[rng.choice([0,1,'X']) for _ in range(2**n)]}]}
            for form,method,objective in itertools.product(('SOP','POS'),('petrick','branch_and_bound'),('literals','terms')):
                result=minimize(spec,form,method,objective)
                self.assertEqual(result['status'],'proven_optimal')
                observed=(result['literal_count'],result['term_count'])
                if objective=='terms':observed=observed[::-1]
                self.assertEqual(observed,independent_optimum(spec,form,objective))
                self.assertTrue(check_cover(spec,result))
    def test_shared_multi_output(self):
        # Exact against independent cover of all possible cubes for every pair of 2-var truth tables.
        for a,b in itertools.product(itertools.product([0,1],repeat=4),repeat=2):
            spec={'variables':['A','B'],'outputs':[{'name':'F','values':list(a)},{'name':'G','values':list(b)}]}
            for form in ('SOP','POS'):
                result=minimize(spec,form)
                self.assertEqual(result['status'],'proven_optimal')
                self.assertEqual((result['literal_count'],result['term_count']),independent_optimum(spec,form))
                self.assertTrue(check_cover(spec,result))
        r=minimize(normalize({'variables':['A','B'],'outputs':[{'name':'X1','minterms':[3]},{'name':'X2','minterms':[3]}]}))
        self.assertEqual(len(r['shared']),1)
        self.assertEqual(r['shared'][0]['outputs'],['X1','X2'])
    def test_gray_map_invariants(self):
        for n in range(1,7):
            v=[f'A{i}' for i in range(n)]
            s=normalize({'variables':v,'minterms':[0,2**n-1]})
            r=minimize(s); m=kmap(s,r)
            actual=[c['index'] for layer in m['layers'] for row in layer['cells'] for c in row]
            self.assertEqual(sorted(actual),list(range(2**n)))
            for layer in m['layers']:
                for axis in [layer['rows'],layer['cols']]:
                    for a,b in zip(axis,axis[1:]+axis[:1]):
                        if len(axis)>1:self.assertEqual(sum(x!=y for x,y in zip(a,b)),1)
            for g in m['outputs'][0]['groups']:
                self.assertEqual(set(g['indices']),cube_indices(g['pattern']))
        self.assertEqual(kmap(normalize({'variables':list('ABCDEFG'),'minterms':[0]}),{'outputs':[]})['layers'],[])
        wrap=normalize({'variables':list('ABCD'),'minterms':[0,2,8,10]})
        mapped=kmap(wrap,minimize(wrap))
        layer=mapped['layers'][0]; corners=[layer['cells'][r][c] for r,c in [(0,0),(0,3),(3,0),(3,3)]]
        self.assertTrue(set.intersection(*(set(c['groups']) for c in corners)))
        overlap=normalize({'variables':['A','B'],'expression':'A+B'})
        mapped=kmap(overlap,minimize(overlap))
        self.assertEqual(len(next(c for row in mapped['layers'][0]['cells'] for c in row if c['index']==3)['groups']),2)

    def test_dense_resource_fallback_16(self):
        spec=normalize({'variables':list('ABCDEFGHIJKLMNOP'),'expression':'A+B'})
        r=minimize(spec)
        self.assertEqual(r['status'],'resource_limit_reached')
        for i,v in enumerate(spec['outputs'][0]['values']):
            self.assertEqual(int(any(matches(p,i) for p in r['outputs'][0]['patterns'])),v)
        self.assertEqual(len(spec['outputs'][0]['values']),65536)
        s=normalize({'variables':list('ABCDEFGHIJKLMNOP'),'expression':'A'})
        r=minimize(s)
        self.assertEqual(r['status'],'proven_optimal')
        self.assertEqual(r['outputs'][0]['patterns'],['1'+'-'*15])
        low=normalize({'variables':list('ABCDEFGHIJKLMNOP'),'expression':'O+P'})
        r=minimize(low)
        self.assertEqual(len(r['outputs'][0]['patterns']),2)
        for i,v in enumerate(low['outputs'][0]['values']):
            self.assertEqual(int(any(matches(p,i) for p in r['outputs'][0]['patterns'])),v)
    def test_resource_guards_and_expression(self):
        spec=normalize({'variables':list('ABC'),'minterms':[0,1,2,5,6,7]})
        for key,val,method in [
            ('MAX_PETRICK_WORK',1,'petrick'),
            ('MAX_BNB_NODES',1,'branch_and_bound'),
            ('MAX_QMC_CUBES',1,'petrick')
        ]:
            with patch('backend.engine.minimize.'+key,val):
                r=minimize(spec,method=method)
                self.assertEqual(r['status'],'resource_limit_reached')
                self.assertTrue(check_cover(spec,r))
        for form in ('SOP','POS'):
            result=minimize(spec,form)
            ast=parse(result['outputs'][0]['expression'],spec['variables'])
            for i,v in enumerate(spec['outputs'][0]['values']):
                env={var:int(bit) for var,bit in zip(spec['variables'],format(i,'03b'))}
                self.assertEqual(evaluate(ast,env),v)
        single=normalize({'variables':['A','B'],'expression':'A'})
        r=minimize(single,'POS')
        ast=parse(r['outputs'][0]['expression'],single['variables'])
        self.assertEqual(evaluate(ast,{'A':1,'B':0}),1)
        self.assertEqual(evaluate(ast,{'A':0,'B':0}),0)
        with self.assertRaises(ValueError):minimize(spec,'other')
        with self.assertRaises(ValueError):minimize(spec,method='other')
        with self.assertRaises(ValueError):minimize(spec,objective='other')
        self.assertIsNone(combine('0','01'))
        multi=normalize({'variables':[f'x{i}' for i in range(8)],'outputs':[{'name':'F','minterms':[0,1]},{'name':'G','minterms':[1,2]}]})
        r=minimize(multi)
        self.assertEqual(r['status'],'heuristic_result')
        self.assertTrue(check_cover(multi,r))
    def test_empty_dontcare_constants(self):
        for vals in ([0]*4,[1]*4,['X']*4):
            spec=normalize({'variables':['A','B'],'values':vals})
            for form in ('SOP','POS'):
                r=minimize(spec,form)
                self.assertEqual(r['status'],'proven_optimal')
                self.assertEqual(r['literal_count'],0)
                self.assertTrue(check_cover(spec,r))

try:
    from hypothesis import given,settings,strategies as st
except ImportError:
    st=None

if st is not None:
    class TestHypothesis(unittest.TestCase):
        @settings(max_examples=80,derandomize=True,deadline=None)
        @given(st.lists(st.sampled_from([0,1,'X']),min_size=8,max_size=8))
        def test_qmc_and_cover_property(self,vals):
            spec={'variables':list('ABC'),'outputs':[{'name':'F','values':vals}]}
            for form in ('SOP','POS'):
                result=minimize(spec,form,'branch_and_bound')
                self.assertTrue(check_cover(spec,result))
                self.assertEqual((result['literal_count'],result['term_count']),independent_optimum(spec,form))
else:
    @unittest.skip('Hypothesis is optional; install dev dependencies to enable.')
    class TestHypothesis(unittest.TestCase):
        def test_qmc_and_cover_property(self):pass

if __name__=='__main__':unittest.main()
