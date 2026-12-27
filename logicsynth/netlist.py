"""Mang cong (netlist) to hop: xay dung tu SOP/POS, mo phong song song bit,
do chi phi, va anh xa cong nghe sang thu vien chi NAND hoac chi NOR.

Mot netlist la mot DAG: dinh = tin hieu (dau vao hoac dau ra cua cong),
cung = day noi. Mo phong song song bit: moi tin hieu la mot so nguyen 2^n
bit chua gia tri cua no tai moi to hop dau vao, nen kiem chung vet can
toan bo bang chan ly chi ton O(|cong|) phep toan tren so nguyen lon.
"""
from __future__ import annotations

import heapq
import re
from dataclasses import dataclass, field
from typing import Iterable, Mapping, Sequence

from .boolfunc import full_mask, var_mask
from .cube import Cube

GATE_TYPES = ("NOT", "BUF", "AND", "OR", "NAND", "NOR", "XOR", "CONST0", "CONST1")

# Mo hinh chi phi mac dinh: so transistor CMOS (muc 6.1.3 cua giao trinh):
# NOT = 2, NAND_k = NOR_k = 2k, AND_k = OR_k = 2k + 2 (them mot tang dao).
CMOS_COST: dict[str, tuple[float, float]] = {
    "NOT": (2, 0), "BUF": (4, 0), "NAND": (0, 2), "NOR": (0, 2),
    "AND": (2, 2), "OR": (2, 2), "XOR": (0, 6), "CONST0": (0, 0), "CONST1": (0, 0),
}


@dataclass
class Gate:
    name: str
    type: str
    inputs: list[str]


@dataclass
class Netlist:
    inputs: list[str]
    gates: list[Gate] = field(default_factory=list)
    outputs: dict[str, str] = field(default_factory=dict)   # ten dau ra -> tin hieu
    _counter: int = 0

    # ---------- xay dung ----------
    def new_signal(self, prefix: str = "n") -> str:
        self._counter += 1
        return f"_{prefix}{self._counter}"

    def add(self, typ: str, inputs: Sequence[str], name: str | None = None) -> str:
        if typ not in GATE_TYPES:
            raise ValueError(f"loai cong khong ho tro: {typ}")
        out = name or self.new_signal()
        self.gates.append(Gate(out, typ, list(inputs)))
        return out

    def driver(self) -> dict[str, Gate]:
        return {g.name: g for g in self.gates}

    def topo_order(self) -> list[Gate]:
        """Sap xep to po (Kahn); bao loi neu co chu trinh."""
        drv = self.driver()
        indeg = {g.name: sum(1 for i in g.inputs if i in drv) for g in self.gates}
        users: dict[str, list[str]] = {}
        for g in self.gates:
            for i in g.inputs:
                if i in drv:
                    users.setdefault(i, []).append(g.name)
        ready = [g.name for g in self.gates if indeg[g.name] == 0]
        order = []
        while ready:
            s = ready.pop()
            order.append(drv[s])
            for u in users.get(s, []):
                indeg[u] -= 1
                if indeg[u] == 0:
                    ready.append(u)
        if len(order) != len(self.gates):
            raise ValueError("mach co chu trinh - khong phai mach to hop")
        return order

    # ---------- mo phong ----------
    def simulate(self) -> dict[str, int]:
        """Gia tri moi tin hieu tren toan bo 2^n to hop (song song bit)."""
        n = len(self.inputs)
        full = full_mask(n)
        val = {nm: var_mask(n, i) for i, nm in enumerate(self.inputs)}
        for g in self.topo_order():
            xs = [val[i] for i in g.inputs]
            val[g.name] = _eval(g.type, xs, full)
        return val

    def output_masks(self) -> dict[str, int]:
        v = self.simulate()
        return {o: v[s] for o, s in self.outputs.items()}

    def evaluate(self, assignment: Mapping[str, int]) -> dict[str, int]:
        """Gia tri moi tin hieu tai mot phep gan cu the (0/1)."""
        val = {k: int(assignment[k]) & 1 for k in self.inputs}
        for g in self.topo_order():
            val[g.name] = _eval(g.type, [val[i] for i in g.inputs], 1)
        return val

    # ---------- do dac ----------
    def stats(self, cost: Mapping[str, tuple[float, float]] | None = None) -> dict:
        cm = dict(CMOS_COST)
        if cost:
            cm.update(cost)
        by_type: dict[str, int] = {}
        total = 0.0
        fanin = 0
        for g in self.gates:
            if g.type.startswith("CONST"):
                continue
            by_type[g.type] = by_type.get(g.type, 0) + 1
            base, per = cm.get(g.type, (0, 0))
            total += base + per * len(g.inputs)
            fanin += len(g.inputs)
        return {"gates": sum(by_type.values()), "by_type": by_type,
                "gate_inputs": fanin, "depth": self.depth(), "cost": total}

    def depth(self) -> int:
        """Do sau = so cong tren duong dai nhat (quy hoach dong tren DAG)."""
        lv: dict[str, int] = {i: 0 for i in self.inputs}
        for g in self.topo_order():
            lv[g.name] = (0 if g.type.startswith("CONST") else 1) + max(
                (lv[i] for i in g.inputs), default=0)
        return max((lv[s] for s in self.outputs.values()), default=0)

    def levels(self) -> dict[str, int]:
        lv: dict[str, int] = {i: 0 for i in self.inputs}
        for g in self.topo_order():
            lv[g.name] = 1 + max((lv[i] for i in g.inputs), default=0)
        return lv

    # ---------- don dep ----------
    def cleanup(self) -> "Netlist":
        """Bo cong chet, khu cap dao lien tiep, bam cau truc (gop cong trung)."""
        changed = True
        while changed:
            changed = False
            drv = self.driver()
            # (a) khu dao kep: NOT(NOT(y)) hoac NAND(t,t) voi t = NAND(y,y) -> y
            alias: dict[str, str] = {}
            for g in self.gates:
                inv = _inverter_input(g)
                if inv is not None and inv in drv:
                    inner = _inverter_input(drv[inv])
                    if inner is not None and g.type == drv[inv].type:
                        alias[g.name] = inner
            # (b) bam cau truc: cung loai + cung tap dau vao (cong giao hoan)
            seen: dict[tuple, str] = {}
            for g in self.topo_order():
                key = (g.type, tuple(sorted(_resolve(alias, i) for i in g.inputs)))
                if g.name in alias:
                    continue
                if key in seen:
                    alias[g.name] = seen[key]
                else:
                    seen[key] = g.name
            if alias:
                for g in self.gates:
                    g.inputs = [_resolve(alias, i) for i in g.inputs]
                self.outputs = {o: _resolve(alias, s) for o, s in self.outputs.items()}
                changed = True
            # (c) bo cong khong toi duoc dau ra
            live: set[str] = set()
            stack = list(self.outputs.values())
            drv = self.driver()
            while stack:
                s = stack.pop()
                if s in live:
                    continue
                live.add(s)
                if s in drv:
                    stack.extend(drv[s].inputs)
            before = len(self.gates)
            self.gates = [g for g in self.gates if g.name in live]
            changed = changed or len(self.gates) != before
        return self


def _resolve(alias: Mapping[str, str], s: str) -> str:
    seen = set()
    while s in alias and s not in seen:
        seen.add(s)
        s = alias[s]
    return s


def _inverter_input(g: Gate) -> str | None:
    """Neu g la bo dao (NOT x, NAND(x,..,x), NOR(x,..,x)) tra ve x."""
    if g.type == "NOT":
        return g.inputs[0]
    if g.type in ("NAND", "NOR") and g.inputs and len(set(g.inputs)) == 1:
        return g.inputs[0]
    return None


def _eval(typ: str, xs: list[int], full: int) -> int:
    if typ == "NOT":
        return full & ~xs[0]
    if typ == "BUF":
        return xs[0]
    if typ == "CONST0":
        return 0
    if typ == "CONST1":
        return full
    if typ in ("AND", "NAND"):
        acc = full
        for x in xs:
            acc &= x
        return acc if typ == "AND" else full & ~acc
    if typ in ("OR", "NOR"):
        acc = 0
        for x in xs:
            acc |= x
        return acc if typ == "OR" else full & ~acc
    if typ == "XOR":
        acc = 0
        for x in xs:
            acc ^= x
        return acc
    raise ValueError(typ)


# ----------------------------------------------------------------------
# Xay dung mach hai muc tu SOP / POS
# ----------------------------------------------------------------------
def _literal_signal(nl: Netlist, i: int, pos: bool, negs: dict[int, str]) -> str:
    x = nl.inputs[i]
    if pos:
        return x
    if i not in negs:
        negs[i] = nl.add("NOT", [x], nl.new_signal("not_" + _safe(x) + "_"))
    return negs[i]


def sop_netlist(names: Sequence[str], outputs: Sequence[tuple[str, Sequence[Cube]]]) -> Netlist:
    """Mach AND-OR-NOT: mot cong NOT cho moi bien bi phu dinh, mot cong AND
    cho moi hang tu (dung chung giua cac dau ra), mot cong OR moi dau ra."""
    nl = Netlist(list(names))
    negs: dict[int, str] = {}
    term_sig: dict[Cube, str] = {}
    for out, cubes in outputs:
        sigs = []
        for c in cubes:
            if c not in term_sig:
                lits = [_literal_signal(nl, i, p, negs) for i, p in c.literal_list()]
                if not lits:
                    term_sig[c] = nl.add("CONST1", [])
                elif len(lits) == 1:
                    term_sig[c] = lits[0]
                else:
                    term_sig[c] = nl.add("AND", lits, nl.new_signal("t"))
            sigs.append(term_sig[c])
        if not sigs:
            nl.outputs[out] = nl.add("CONST0", [])
        elif len(sigs) == 1:
            nl.outputs[out] = sigs[0]
        else:
            nl.outputs[out] = nl.add("OR", sigs, nl.new_signal("o"))
    return nl


def pos_netlist(names: Sequence[str], outputs: Sequence[tuple[str, Sequence[Cube]]]) -> Netlist:
    """Mach OR-AND tu dang tich cac tong; moi 'cube' c la implicant cua f',
    tong tuong ung gom cac tu to bu cua c (De Morgan)."""
    nl = Netlist(list(names))
    negs: dict[int, str] = {}
    clause_sig: dict[Cube, str] = {}
    for out, clauses in outputs:
        sigs = []
        for c in clauses:
            if c not in clause_sig:
                lits = [_literal_signal(nl, i, not p, negs) for i, p in c.literal_list()]
                if not lits:
                    clause_sig[c] = nl.add("CONST0", [])
                elif len(lits) == 1:
                    clause_sig[c] = lits[0]
                else:
                    clause_sig[c] = nl.add("OR", lits, nl.new_signal("s"))
            sigs.append(clause_sig[c])
        if not sigs:
            nl.outputs[out] = nl.add("CONST1", [])
        elif len(sigs) == 1:
            nl.outputs[out] = sigs[0]
        else:
            nl.outputs[out] = nl.add("AND", sigs, nl.new_signal("o"))
    return nl


# ----------------------------------------------------------------------
# Anh xa cong nghe
# ----------------------------------------------------------------------
def limit_fanin(nl: Netlist, k: int) -> Netlist:
    """Tach cong co qua k dau vao thanh cay can bang (AND/OR/XOR ket hop;
    NAND/NOR: cay cua phep khong dao roi dao o goc)."""
    if k < 2:
        raise ValueError("fan-in toi da phai >= 2")
    out = Netlist(list(nl.inputs), [], dict(nl.outputs), nl._counter)
    base = {"AND": "AND", "OR": "OR", "XOR": "XOR", "NAND": "AND", "NOR": "OR"}
    for g in nl.topo_order():
        if len(g.inputs) <= k or g.type not in base:
            out.gates.append(Gate(g.name, g.type, list(g.inputs)))
            continue
        level = list(g.inputs)
        b = base[g.type]
        while len(level) > k:
            nxt = []
            for j in range(0, len(level), k):
                chunk = level[j:j + k]
                nxt.append(chunk[0] if len(chunk) == 1 else out.add(b, chunk))
            level = nxt
        out.gates.append(Gate(g.name, g.type, level))
    return out


def to_nand(nl: Netlist) -> Netlist:
    """Anh xa sang thu vien chi NAND (Dinh ly 6.2e):
         NOT a = NAND(a,a);  AND(a..) = NAND(NAND(a..), NAND(a..));
         OR(a..) = NAND(NOT a1, ..., NOT ak).
    Sau do khu cap dao lien tiep (day bong dao), nen AND-OR thanh NAND-NAND."""
    out = Netlist(list(nl.inputs), [], {}, nl._counter)
    rename: dict[str, str] = {i: i for i in nl.inputs}

    def inv(s: str) -> str:
        return out.add("NAND", [s, s])
    for g in nl.topo_order():
        xs = [rename[i] for i in g.inputs]
        if g.type == "NOT":
            rename[g.name] = inv(xs[0])
        elif g.type == "BUF":
            rename[g.name] = inv(inv(xs[0]))
        elif g.type == "NAND":
            rename[g.name] = out.add("NAND", xs)
        elif g.type == "AND":
            rename[g.name] = inv(out.add("NAND", xs))
        elif g.type == "OR":
            rename[g.name] = out.add("NAND", [inv(x) for x in xs])
        elif g.type == "NOR":
            rename[g.name] = inv(out.add("NAND", [inv(x) for x in xs]))
        elif g.type == "XOR" and len(xs) == 2:
            a, b = xs                      # XOR bang 4 cong NAND (Bai 6.6)
            t = out.add("NAND", [a, b])
            rename[g.name] = out.add("NAND", [out.add("NAND", [a, t]), out.add("NAND", [b, t])])
        elif g.type in ("CONST0", "CONST1"):
            rename[g.name] = out.add(g.type, [])
        else:
            raise ValueError(f"khong anh xa duoc cong {g.type} ({len(xs)} dau vao)")
    out.outputs = {o: rename[s] for o, s in nl.outputs.items()}
    return out.cleanup()


def to_nor(nl: Netlist) -> Netlist:
    """Doi ngau cua to_nand: NOT a = NOR(a,a); OR = NOR roi dao;
    AND(a..) = NOR(NOT a1, ..., NOT ak). OR-AND thanh NOR-NOR."""
    out = Netlist(list(nl.inputs), [], {}, nl._counter)
    rename: dict[str, str] = {i: i for i in nl.inputs}

    def inv(s: str) -> str:
        return out.add("NOR", [s, s])
    for g in nl.topo_order():
        xs = [rename[i] for i in g.inputs]
        if g.type == "NOT":
            rename[g.name] = inv(xs[0])
        elif g.type == "BUF":
            rename[g.name] = inv(inv(xs[0]))
        elif g.type == "NOR":
            rename[g.name] = out.add("NOR", xs)
        elif g.type == "OR":
            rename[g.name] = inv(out.add("NOR", xs))
        elif g.type == "AND":
            rename[g.name] = out.add("NOR", [inv(x) for x in xs])
        elif g.type == "NAND":
            rename[g.name] = inv(out.add("NOR", [inv(x) for x in xs]))
        elif g.type == "XOR" and len(xs) == 2:
            a, b = xs                      # XNOR = NOR(NOR(a,t), NOR(b,t)), t = NOR(a,b)
            t = out.add("NOR", [a, b])
            rename[g.name] = inv(out.add("NOR", [out.add("NOR", [a, t]), out.add("NOR", [b, t])]))
        elif g.type in ("CONST0", "CONST1"):
            rename[g.name] = out.add(g.type, [])
        else:
            raise ValueError(f"khong anh xa duoc cong {g.type}")
    out.outputs = {o: rename[s] for o, s in nl.outputs.items()}
    return out.cleanup()


def map_library(nl: Netlist, library: str, max_fanin: int | None = None) -> Netlist:
    """library in {'aon' (AND/OR/NOT), 'nand', 'nor'}."""
    base = limit_fanin(nl, max_fanin) if max_fanin else nl
    if library == "aon":
        return base
    if library == "nand":
        return to_nand(base)
    if library == "nor":
        return to_nor(base)
    raise ValueError("thu vien phai la aon, nand hoac nor")


# ----------------------------------------------------------------------
# Mo phong thoi gian (tre don vi) - minh hoa hien tuong chay dua (hazard)
# ----------------------------------------------------------------------
def simulate_transition(nl: Netlist, before: Mapping[str, int], after: Mapping[str, int],
                        delays: Mapping[str, int] | None = None,
                        horizon: int = 200) -> dict[str, list[tuple[int, int]]]:
    """Mo phong huong su kien voi tre truyen (transport delay).
    Tra ve dang song: tin hieu -> [(thoi diem, gia tri)] (diem doi gia tri)."""
    d = {t: 1 for t in GATE_TYPES}
    d.update({"CONST0": 0, "CONST1": 0})
    if delays:
        d.update(delays)
    cur = nl.evaluate(before)
    wave = {s: [(0, v)] for s, v in cur.items()}
    users: dict[str, list[Gate]] = {}
    for g in nl.gates:
        for i in g.inputs:
            users.setdefault(i, []).append(g)
    pending_last = dict(cur)
    events: list[tuple[int, int, str, int]] = []
    seq = 0
    for x in nl.inputs:
        if int(after[x]) & 1 != cur[x]:
            heapq.heappush(events, (0, seq, x, int(after[x]) & 1))
            seq += 1
            pending_last[x] = int(after[x]) & 1
    while events:
        t = events[0][0]
        if t > horizon:
            break
        changed: set[str] = set()
        while events and events[0][0] == t:
            _, _, s, v = heapq.heappop(events)
            if cur[s] != v:
                cur[s] = v
                wave[s].append((t, v))
                changed.add(s)
        affected = {g.name: g for s in changed for g in users.get(s, [])}
        for g in affected.values():
            v = _eval(g.type, [cur[i] for i in g.inputs], 1)
            if v != pending_last[g.name]:
                heapq.heappush(events, (t + d[g.type], seq, g.name, v))
                seq += 1
                pending_last[g.name] = v
    return wave


def _safe(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", s)


def equivalent_masks(a: Mapping[str, int], b: Mapping[str, int],
                     care: Mapping[str, int] | None = None) -> dict[str, int]:
    """Mat na cac to hop ma hai bang chan ly khac nhau (tren tap care)."""
    out = {}
    for k in a:
        diff = a[k] ^ b[k]
        if care is not None:
            diff &= care[k]
        out[k] = diff
    return out


def nets_iter(nl: Netlist) -> Iterable[str]:
    yield from nl.inputs
    for g in nl.gates:
        yield g.name
