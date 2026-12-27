"""Independent integration and regression tests for gate libraries and API."""
from unittest import TestCase
import random
import shutil
from fastapi.testclient import TestClient
from backend.main import app,analyze_data
from backend.engine.boolean import normalize
from backend.engine.minimize import minimize
from backend.circuit import map_circuit,simulate,GATE_TYPES
from backend.verification import verify
from backend.verilog import generate_verilog
from benchmarks.pla import parse_pla,literal_count

class BackendTests(TestCase):
    def test_mapping_random_truth_tables(self):
        rng=random.Random(42)
        for n in range(1,5):
            for iteration in range(8):
                spec={"variables":[f"A{i}" for i in range(n)],"outputs":[{"name":"Y","values":[rng.choice((0,1,"X")) for _ in range(1<<n)]},{"name":"Z","values":[rng.choice((0,1,"X")) for _ in range(1<<n)]}]}
                for form in ["SOP","POS"]:
                    result=minimize(spec,form,"bnb")
                    circuits={}
                    for library in ["standard","nand","nor"]:
                        c=map_circuit(spec,result,library,2,{"NAND":2,"NOR":3},{"NOT":0.5})
                        circuits[library]=c
                        self.assertTrue(all(len(t["inputs"])<=2 for t in c["nodes"]))
                        if library!="standard":
                            self.assertTrue(all(t["type"]==library.upper() for t in c["nodes"] if t["type"] in GATE_TYPES))
                        for r in range(1<<n):
                            assignment={v:(r>>(n-1-i))&1 for i,v in enumerate(spec["variables"])}
                            actual=simulate(c,assignment)["outputs"]
                            for out in spec["outputs"]:
                                if out["values"][r] in (0,1):
                                    self.assertEqual(actual[out["name"]],out["values"][r])
                    self.assertEqual(verify(spec,result,circuits)["status"],"pass")
    def test_exhaustive_16(self):
        variables=list("ABCDEFGHIJKLMNOP")
        spec={"variables":variables,"outputs":[{"name":"Y","values":[(i>>15)&1 for i in range(65536)]},{"name":"Z","values":[("X" if i%7==0 else 1-(i>>15)) for i in range(65536)]}]}
        result={"form":"SOP","outputs":[{"name":"Y","patterns":["1"+"-"*15]},{"name":"Z","patterns":["0"+"-"*15]}]}
        circuits={lib:map_circuit(spec,result,lib) for lib in ["standard","nand","nor"]}
        report=verify(spec,result,circuits)
        self.assertEqual(report["checked_combinations"],65536)
        self.assertEqual(report["status"],"pass")
        self.assertEqual(report["mismatches"],0)
    def test_16_input_verilog_regression(self):
        result=analyze_data({"expression":"A","variables":list("ABCDEFGHIJKLMNOP"),"library":"nand"})
        self.assertEqual(result["verification"]["checked_combinations"],65536)
        self.assertEqual(result["verification"]["status"],"pass")
        if shutil.which("iverilog") and shutil.which("vvp"):
            self.assertEqual(result["verilog"]["compiler"]["status"],"pass")
            self.assertIn("PASS: 65536 combinations",result["verilog"]["compiler"]["log"])
            self.assertEqual(result["verification"]["verilog_checked_combinations"],65536)
        else:
            self.assertEqual(result["verilog"]["compiler"]["status"],"unavailable")
    def test_counterexample(self):
        spec={"variables":["A"],"outputs":[{"name":"Y","values":[0,1]}]}
        wrong={"form":"SOP","outputs":[{"name":"Y","patterns":["0"]}]}
        circuit=map_circuit(spec,wrong)
        report=verify(spec,wrong,{"standard":circuit})
        self.assertEqual(report["status"],"fail")
        self.assertEqual(report["counterexamples"][0]["index"],0)
        self.assertEqual(report["counterexamples"][0]["assignment"],{"A":0})
    def test_fanin_validation(self):
        spec=normalize({"expression":"Y=A+B+C"})
        result=minimize(spec)
        for fan_in in (1,0,17,True):
            with self.assertRaises(ValueError): map_circuit(spec,result,"nand",fan_in)
        with self.assertRaises(ValueError): map_circuit(spec,result,"nand",2,{"NAND":-1})
    def test_verilog_and_expected(self):
        spec=normalize({"variables":["A","B"],"outputs":[{"name":"Y","values":[0,"X",1,0]}]})
        result=minimize(spec)
        for library in ["standard","nand","nor"]:
            v=generate_verilog(spec,map_circuit(spec,result,library))
            self.assertIn("logic_behavioral",v["behavioral"])
            self.assertIn("module logic_structural",v["structural"])
            self.assertIn("care0(i)",v["testbench"])
            self.assertIn("0,1,X",v["files"]["expected.csv"])
            self.assertIn(v["compiler"]["status"],("pass","unavailable"))
    def test_api(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/health").status_code,200)
            r=client.post("/api/analyze",json={"expression":"Y=A XOR B","library":"nor","compile_verilog":False})
            self.assertEqual(r.status_code,200,r.text[:500])
            d=r.json()
            self.assertEqual(d["verification"]["status"],"pass")
            self.assertEqual(len(d["comparison"]),3)
            r=client.post("/api/simulate",json={"circuit":d["circuit"],"inputs":{"A":1,"B":0}})
            self.assertEqual(r.json()["outputs"],{"Y":1})
            r=client.post("/api/analyze",json={"expression":"Y=A+","compile_verilog":False})
            self.assertEqual(r.status_code,422)
            r=client.post("/api/export.zip",json={"expression":"F=A","compile_verilog":False})
            self.assertEqual(r.status_code,200)
            self.assertTrue(r.content.startswith(b"PK"))
    def test_pla_types(self):
        s,rows=parse_pla(".i 2\n.o 1\n.type fd\n.p 2\n01 1\n11 -\n.e\n")
        self.assertEqual(s["outputs"][0]["values"],[0,1,0,"X"])
        self.assertEqual(literal_count(rows),2)
        s,rows=parse_pla(".i 2\n.o 2\n.p 2\n-1 10\n-1 01\n.e\n")
        self.assertEqual(literal_count(rows),1)
        self.assertEqual(s["outputs"][1]["values"],[0,1,0,1])
        with self.assertRaises(ValueError): parse_pla(".i 2\n.e")

try:
    from hypothesis import given, settings, strategies as st
except ImportError:
    given=None
if given:
    class MappingProperties(TestCase):
        @given(st.lists(st.sampled_from([0,1,"X"]), min_size=8,max_size=8),st.sampled_from(["SOP","POS"]),st.sampled_from(["standard","nand","nor"]))
        @settings(max_examples=50,deadline=None,derandomize=True)
        def test_preserve_care_set(self,values,form,library):
            spec={"variables":["A","B","C"],"outputs":[{"name":"Y","values":values}]}
            result=minimize(spec,form,"bnb")
            circuit=map_circuit(spec,result,library,2)
            self.assertEqual(verify(spec,result,{library:circuit})["status"],"pass")
