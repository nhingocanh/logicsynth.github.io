"""Input consistency and genuine QM traces for the v1.1 regression cases."""
import unittest
from fastapi.testclient import TestClient
from backend.main import app
from backend.engine.minimize import qmc


class InputRegression(unittest.TestCase):
    def post(self, **data):
        return TestClient(app).post('/api/analyze', json={**data, 'compile_verilog':False})

    def test_expression_mask_matches_per_output(self):
        item = dict(expression='Y=A', dont_care=[0])
        top = self.post(**item).json()
        nested = self.post(outputs=[item]).json()
        self.assertEqual(top['spec'], nested['spec'])
        self.assertEqual(top['spec']['outputs'][0]['values'], ['X',1])
        self.assertEqual(top['minimization']['literal_count'], 0)
        self.assertIn('0,X', top['verilog']['files']['expected.csv'])

    def test_combined_masks(self):
        for expr,expected in [('Σm(1)', ['X',1,'X',0]), ('ΠM(1)', ['X',0,'X',1])]:
            result = self.post(expression=f'Y(A,B)={expr}+d(0)',dont_care=[2,0])
            self.assertEqual(result.json()['spec']['outputs'][0]['values'],expected)

    def test_invalid_or_ambiguous_mask(self):
        for data in [dict(expression='Y=A',dont_care=[2]),
                     dict(expression='Y(A)=Σm(1)',dont_care=[1]),
                     dict(expression='Y=A;Z=A',dont_care=[0]),
                     dict(outputs=[dict(expression='Y=A'),dict(expression='Z=A')],dont_care=[1])]:
            self.assertEqual(self.post(**data).status_code,422,data)

    def test_multi_output_independent_masks(self):
        r=self.post(outputs=[dict(expression='Y=A',dont_care=[0]),
                             dict(expression='Z=A',dont_care=[1])],dont_care=[])
        self.assertEqual([o['values'] for o in r.json()['spec']['outputs']], [['X',1],[0,'X']])


class TraceRegression(unittest.TestCase):
    def test_singleton_weight(self):
        self.assertEqual(qmc({3},set(),2)['rounds'][0]['groups'],{'2':['11']})

    def test_real_merge(self):
        rounds=qmc({1,3},set(),2)['rounds']
        self.assertEqual(rounds[0]['comparisons'],[dict(left='01',right='11',combined='-1')])
        self.assertEqual(rounds[1]['groups'],{'1':['-1']})
        self.assertEqual(rounds[1]['primes'],['-1'])

    def test_six_bit_cube_and_dc(self):
        result=qmc({63},set(range(32,63)),6)
        self.assertEqual(len(result['rounds']),6)
        for r in result['rounds']:
            for k,group in r['groups'].items():
                self.assertTrue(all(p.count('1')==int(k) for p in group))
        self.assertEqual(result['primes'],['1-----'])

    def test_large_cube_stays_compact(self):
        r=qmc(set(range(32768,65536)),set(),16)
        self.assertTrue(r['complete'])
        self.assertEqual(r['rounds'][0]['groups'],{'1':['1'+'-'*15]})
