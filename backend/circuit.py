"""Pure structural technology mapper, with explicit gate-level semantics."""
from __future__ import annotations
import math
from typing import Any

LIBRARIES = ("standard", "nand", "nor")
GATE_TYPES = {"NOT", "AND", "OR", "NAND", "NOR"}

class CircuitBuilder:
    def __init__(self, variables, library="standard", fan_in=4, costs=None, delays=None):
        if library not in LIBRARIES:
            raise ValueError("Thư viện cổng không hợp lệ.")
        if not isinstance(fan_in, int) or isinstance(fan_in, bool) or not 2 <= fan_in <= 16:
            raise ValueError("Fan-in tối đa phải nằm trong khoảng 2–16.")
        self.variables = variables
        self.library = library
        self.fan_in = fan_in
        self.costs = self._weights(costs)
        self.delays = self._weights(delays)
        self.nodes: dict[str, dict] = {}
        self.memo: dict[tuple, str] = {}
        self.outputs = []
        self.inputs = {}
        for i, name in enumerate(variables):
            self.inputs[name] = self._node(f"i{i}", "INPUT", name, [])
    @staticmethod
    def _weights(weights):
        result = {key: 1.0 for key in GATE_TYPES}
        if weights:
            for key, value in weights.items():
                key = key.upper()
                if key not in GATE_TYPES:
                    raise ValueError(f"Loại cổng không hợp lệ: {key}")
                if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or value < 0:
                    raise ValueError("Chi phí và độ trễ phải là số hữu hạn không âm.")
                result[key] = float(value)
        return result
    def _node(self, ident, kind, label, inputs, **extra):
        gate = kind in GATE_TYPES
        delay = self.delays[kind] if gate else 0
        level = max((self.nodes[i]["level"] for i in inputs), default=0) + (1 if gate else 0)
        arrival = max((self.nodes[i]["arrival"] for i in inputs), default=0) + delay
        self.nodes[ident] = dict(id=ident, type=kind, label=label, inputs=list(inputs), level=level,
                                 cost=self.costs[kind] if gate else 0, delay=delay, arrival=arrival, **extra)
        return ident
    def gate(self, kind, inputs):
        if kind == "NOT":
            if len(inputs) != 1:
                raise ValueError("NOT cần một đầu vào.")
        elif not 2 <= len(inputs) <= self.fan_in:
            raise ValueError("Fan-in vượt giới hạn.")
        key = (kind, tuple(sorted(inputs)))
        if key not in self.memo:
            self.memo[key] = self._node(f"g{len(self.nodes)}", kind, kind, key[1])
        return self.memo[key]
    def const(self, value):
        # Where an input exists, realize constants using only allowed gate primitives
        # in NAND/NOR libraries; with zero variables use primary constant instead.
        if self.library != "standard" and self.inputs:
            a = next(iter(self.inputs.values()))
            inv = self.neg(a)
            if self.library == "nand":
                one = self.gate("NAND", [a,inv])
                return one if value else self.neg(one)
            zero = self.gate("NOR", [a,inv])
            return self.neg(zero) if value else zero
        ident = f"c{int(value)}"
        if ident not in self.nodes:
            self._node(ident, "CONST", str(int(value)), [], value=int(value))
        return ident
    def neg(self, a):
        node=self.nodes[a]
        if node["type"]=="NOT" or (node["type"] in ("NAND","NOR") and len(set(node["inputs"]))==1):
            return node["inputs"][0]
        if node["type"]=="CONST":
            return self.const(1-node["value"])
        if self.library == "standard":
            return self.gate("NOT", [a])
        return self.gate(self.library.upper(), [a,a])
    def combine(self, kind, inputs, invert=False):
        """Balanced reduction into fan-in bounded gates; preserve identity for empty input."""
        inputs = list(dict.fromkeys(inputs))
        if not inputs:
            result = self.const(kind == "AND")
            return self.neg(result) if invert else result
        if len(inputs) == 1:
            return self.neg(inputs[0]) if invert else inputs[0]
        while len(inputs) > self.fan_in:
            inputs = [self.combine(kind, inputs[i:i+self.fan_in]) for i in range(0,len(inputs),self.fan_in)]
        if self.library == "standard":
            a = self.gate(kind, inputs)
            return self.neg(a) if invert else a
        prim = self.library.upper()
        direct = (kind == "AND" and prim == "NAND") or (kind == "OR" and prim == "NOR")
        if direct:
            a = self.gate(prim, inputs)
            return a if invert else self.neg(a)
        a = self.gate(prim, [self.neg(i) for i in inputs])
        return self.neg(a) if invert else a
    def map_pattern(self, pattern, form, invert=False):
        if len(pattern) != len(self.variables) or any(c not in "01-" for c in pattern):
            raise ValueError("Cube không hợp lệ.")
        terms=[]
        for var, p in zip(self.variables, pattern):
            if p == "-": continue
            negate = (p == "0") if form == "SOP" else (p == "1")
            terms.append(self.neg(self.inputs[var]) if negate else self.inputs[var])
        return self.combine("AND" if form=="SOP" else "OR", terms, invert=invert)
    def output(self,name,patterns,form):
        # Two-level mappings exploiting De Morgan and sharing of inverted cubes.
        if self.library == "nand" and form=="SOP":
            terms=[self.map_pattern(p,form,True) for p in patterns]
            source=self.combine("AND", terms, invert=True)
        elif self.library == "nor" and form=="POS":
            terms=[self.map_pattern(p,form,True) for p in patterns]
            source=self.combine("OR",terms,invert=True)
        else:
            terms=[self.map_pattern(p,form) for p in patterns]
            source=self.combine("OR" if form=="SOP" else "AND",terms)
        node=self._node(f"o{len(self.outputs)}","OUTPUT",name,[source])
        self.outputs.append({"name":name,"node":node})
    def build(self,literal_count=0,term_count=0):
        # Remove unused intermediate gates: count only output-reachable network.
        used=set(self.inputs.values())
        def visit(i):
            if i in used: return
            used.add(i)
            for p in self.nodes[i]["inputs"]: visit(p)
        for o in self.outputs: visit(o["node"])
        nodes=[n for n in self.nodes.values() if n["id"] in used]
        gates=[n for n in nodes if n["type"] in GATE_TYPES]
        edges=[{"source":p,"target":n["id"],"input_index":idx} for n in nodes for idx,p in enumerate(n["inputs"])]
        metrics={"gate_count":len(gates),"logic_depth":max((n["level"] for n in gates),default=0),
                 "total_cost":sum(n["cost"] for n in gates),"estimated_delay":max((self.nodes[o["node"]]["arrival"] for o in self.outputs),default=0),
                 "literal_count":literal_count,"term_count":term_count}
        return {"library":self.library,"variables":list(self.variables),"outputs":self.outputs,"nodes":nodes,"edges":edges,
                "fan_in":self.fan_in,"metrics":metrics}

def map_circuit(spec, minimization, library="standard", fan_in=4, costs=None, delays=None):
    b = CircuitBuilder(spec["variables"],library,fan_in,costs,delays)
    for o in minimization["outputs"]:
        b.output(o["name"],o["patterns"],minimization["form"])
    return b.build(minimization.get("literal_count",0),minimization.get("term_count",0))

def eval_gate(kind, args, mask=1):
    if kind == "NOT":
        if len(args)!=1: raise ValueError("NOT cần 1 đầu vào.")
        return args[0]^mask
    if kind in ("AND","NAND","OR","NOR"):
        if len(args)<2: raise ValueError(f"{kind} cần từ 2 đầu vào.")
        accum=mask if kind in ("AND","NAND") else 0
        for v in args:
            accum = accum & v if kind in ("AND","NAND") else accum | v
        return accum^mask if kind in ("NAND","NOR") else accum
    if kind == "OUTPUT":
        if len(args)!=1: raise ValueError("Output cần một kết nối.")
        return args[0]
    raise ValueError(f"Cổng không hợp lệ: {kind}")

def simulate(circuit, inputs):
    if not isinstance(inputs,dict): raise ValueError("inputs phải là một object.")
    values={}
    for n in circuit["nodes"]:
        kind=n["type"]
        if n["id"] in values: raise ValueError("Mã node bị trùng.")
        if kind=="INPUT":
            x=inputs.get(n["label"],0)
            if x not in (0,1): raise ValueError("Tín hiệu đầu vào phải là 0 hoặc 1.")
            value=int(x)
        elif kind=="CONST":
            value=int(n["value"])
        else:
            try: args=[values[p] for p in n["inputs"]]
            except KeyError as e: raise ValueError("Netlist chưa được sắp xếp topo hoặc kết nối bị thiếu.") from e
            value=eval_gate(kind,args)
        values[n["id"]]=value
    return {"values":values,"outputs":{o["name"]:values[o["node"]] for o in circuit["outputs"]}}
