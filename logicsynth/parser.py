"""Bo phan tich cu phap bieu thuc Boole (de quy xuong) va tinh bang chan ly.

Van pham (do uu tien theo Bang 1.3 cua giao trinh, tu thap den cao):
    E -> I { '<->' I }                     tuong duong, ket hop trai
    I -> D [ '->' I ]                      keo theo, ket hop phai
    D -> C { ('+' | '^' | 'NOR') C }       tuyen, XOR, NOR - ket hop trai
    C -> U { ['*' | 'NAND'] U }            hoi (co the viet lien: x y'), NAND
    U -> '!' U | P { "'" }                 phu dinh tien to / hau to
    P -> ten_bien | '0' | '1' | '(' E ')'
Moi luat co dang LL(1) nen van pham khong nhap nhang (xem bao cao, muc 4.1).

Ky hieu chap nhan:
    phu dinh  : !  ~  ¬   (tien to)    '  ’  (hau to)
    hoi       : *  &  .  ·  ∧  and     hoac viet lien
    tuyen     : +  |  ∨  or
    XOR       : ^  ⊕  xor
    NAND, NOR : ↑  nand   /   ↓  nor
    keo theo  : ->  =>  →       tuong duong : <->  <=>  ↔  ==
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from .boolfunc import BoolFunction, MultiFunction, full_mask, var_mask


class ParseError(ValueError):
    """Loi cu phap, kem vi tri (cot, tinh tu 0)."""

    def __init__(self, msg: str, pos: int) -> None:
        super().__init__(f"{msg} (vi tri {pos})")
        self.msg = msg
        self.pos = pos


@dataclass(frozen=True)
class Node:
    """Nut cay cu phap: op in {'var','const','not','and','or','xor',
    'nand','nor','imp','iff'}."""

    op: str
    args: tuple["Node", ...] = ()
    name: str = ""
    value: int = 0


@dataclass(frozen=True)
class Token:
    kind: str      # 'id','const','not','post','and','or','xor','nand','nor','imp','iff','(',')','end'
    text: str
    pos: int


_SYMBOLS = [
    ("<->", "iff"), ("<=>", "iff"), ("==", "iff"), ("↔", "iff"),
    ("->", "imp"), ("=>", "imp"), ("→", "imp"),
    ("!", "not"), ("~", "not"), ("¬", "not"),
    ("'", "post"), ("’", "post"),
    ("*", "and"), ("&", "and"), ("·", "and"), (".", "and"), ("∧", "and"),
    ("+", "or"), ("|", "or"), ("∨", "or"),
    ("^", "xor"), ("⊕", "xor"),
    ("↑", "nand"), ("↓", "nor"),
    ("(", "("), (")", ")"),
]
_WORDS = {"and": "and", "or": "or", "xor": "xor", "not": "not",
          "nand": "nand", "nor": "nor"}


def tokenize(text: str, single_letter: bool = False) -> list[Token]:
    """Tach tu to. single_letter=True: moi chu cai (kem chu so theo sau)
    la mot bien, nen "xy'z" = x . y' . z nhu ky hieu trong giao trinh."""
    toks: list[Token] = []
    i = 0
    ident = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
    short = re.compile(r"[A-Za-z][0-9_]*")
    while i < len(text):
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        for sym, kind in _SYMBOLS:
            if text.startswith(sym, i):
                toks.append(Token(kind, sym, i))
                i += len(sym)
                break
        else:
            if ch in "01" and not (i + 1 < len(text) and text[i + 1].isalnum()):
                toks.append(Token("const", ch, i))
                i += 1
                continue
            m = ident.match(text, i)
            if not m:
                raise ParseError(f"ky tu khong hop le {ch!r}", i)
            word = m.group(0)
            if word.lower() in _WORDS:
                toks.append(Token(_WORDS[word.lower()], word, i))
                i = m.end()
            elif single_letter:
                m2 = short.match(text, i)
                assert m2 is not None
                toks.append(Token("id", m2.group(0), i))
                i = m2.end()
            else:
                toks.append(Token("id", word, i))
                i = m.end()
    toks.append(Token("end", "", len(text)))
    return toks


class _Parser:
    def __init__(self, toks: list[Token]) -> None:
        self.toks = toks
        self.k = 0

    def peek(self) -> Token:
        return self.toks[self.k]

    def take(self, kind: str) -> Token:
        t = self.peek()
        if t.kind != kind:
            want = "')'" if kind == ")" else kind
            got = "het bieu thuc" if t.kind == "end" else repr(t.text)
            raise ParseError(f"can {want} nhung gap {got}", t.pos)
        self.k += 1
        return t

    def parse(self) -> Node:
        if self.peek().kind == "end":
            raise ParseError("bieu thuc rong", 0)
        e = self.expr()
        t = self.peek()
        if t.kind != "end":
            raise ParseError(f"thua ky hieu {t.text!r}", t.pos)
        return e

    def expr(self) -> Node:                       # E
        left = self.imp()
        while self.peek().kind == "iff":
            self.k += 1
            left = Node("iff", (left, self.imp()))
        return left

    def imp(self) -> Node:                        # I (ket hop phai)
        left = self.disj()
        if self.peek().kind == "imp":
            self.k += 1
            return Node("imp", (left, self.imp()))
        return left

    def disj(self) -> Node:                       # D
        left = self.conj()
        while self.peek().kind in ("or", "xor", "nor"):
            op = self.peek().kind
            self.k += 1
            left = Node(op, (left, self.conj()))
        return left

    def conj(self) -> Node:                       # C
        left = self.unary()
        while True:
            kind = self.peek().kind
            if kind in ("and", "nand"):
                self.k += 1
                left = Node(kind, (left, self.unary()))
            elif kind in ("id", "const", "not", "("):   # viet lien = hoi
                left = Node("and", (left, self.unary()))
            else:
                return left

    def unary(self) -> Node:                      # U
        if self.peek().kind == "not":
            self.k += 1
            return Node("not", (self.unary(),))
        node = self.primary()
        while self.peek().kind == "post":
            self.k += 1
            node = Node("not", (node,))
        return node

    def primary(self) -> Node:                    # P
        t = self.peek()
        if t.kind == "id":
            self.k += 1
            return Node("var", name=t.text)
        if t.kind == "const":
            self.k += 1
            return Node("const", value=int(t.text))
        if t.kind == "(":
            self.k += 1
            e = self.expr()
            self.take(")")
            return e
        got = "het bieu thuc" if t.kind == "end" else repr(t.text)
        raise ParseError(f"can bien, hang hoac '(' nhung gap {got}", t.pos)


def parse(text: str, single_letter: bool = False) -> Node:
    """Phan tich xau thanh cay cu phap."""
    return _Parser(tokenize(text, single_letter)).parse()


def variables(node: Node) -> list[str]:
    """Cac bien theo thu tu xuat hien dau tien."""
    out: list[str] = []

    def walk(v: Node) -> None:
        if v.op == "var" and v.name not in out:
            out.append(v.name)
        for a in v.args:
            walk(a)
    walk(node)
    return out


def to_string(node: Node) -> str:
    """In lai cay day du ngoac (dung de kiem thu tinh khong nhap nhang)."""
    if node.op == "var":
        return node.name
    if node.op == "const":
        return str(node.value)
    if node.op == "not":
        return "!" + to_string(node.args[0])
    sym = {"and": "*", "or": "+", "xor": "^", "nand": " nand ",
           "nor": " nor ", "imp": "->", "iff": "<->"}[node.op]
    return "(" + to_string(node.args[0]) + sym + to_string(node.args[1]) + ")"


def evaluate_mask(node: Node, names: list[str]) -> int:
    """Bang chan ly cua bieu thuc (song song bit, 2^n diem cung luc)."""
    n = len(names)
    full = full_mask(n)
    index = {nm: i for i, nm in enumerate(names)}
    cache: dict[int, int] = {}

    def var(i: int) -> int:
        if i not in cache:
            cache[i] = var_mask(n, i)
        return cache[i]

    ops: dict[str, Callable[[int, int], int]] = {
        "and": lambda a, b: a & b,
        "or": lambda a, b: a | b,
        "xor": lambda a, b: a ^ b,
        "nand": lambda a, b: full & ~(a & b),
        "nor": lambda a, b: full & ~(a | b),
        "imp": lambda a, b: (full & ~a) | b,
        "iff": lambda a, b: full & ~(a ^ b),
    }

    def ev(v: Node) -> int:
        if v.op == "var":
            if v.name not in index:
                raise ValueError(f"bien {v.name!r} khong co trong danh sach bien")
            return var(index[v.name])
        if v.op == "const":
            return full if v.value else 0
        if v.op == "not":
            return full & ~ev(v.args[0])
        return ops[v.op](ev(v.args[0]), ev(v.args[1]))
    return ev(node)


def function_from_expr(text: str, names: list[str] | None = None,
                       single_letter: bool = False,
                       name: str = "f") -> BoolFunction:
    """Bieu thuc -> BoolFunction. Neu khong cho names: bien sap theo ABC."""
    tree = parse(text, single_letter)
    vs = names if names else sorted(variables(tree))
    if len(vs) > 20:
        raise ValueError("toi da 20 bien")
    if not vs:                        # bieu thuc hang: coi la ham 1 bien
        vs = ["x"]
    return BoolFunction(len(vs), evaluate_mask(tree, list(vs)), 0,
                        list(vs), name)


def multi_from_exprs(text: str, single_letter: bool = False,
                     dc_text: str = "") -> MultiFunction:
    """Nhieu dong 'ten = bieu thuc' (phan cach bang xuong dong hoac ';').
    dc_text (tuy chon): bieu thuc tap khong xac dinh, dung chung."""
    lines = [s.strip() for s in re.split(r"[;\n]", text) if s.strip()]
    if not lines:
        raise ParseError("chua nhap bieu thuc", 0)
    pairs = []
    for k, line in enumerate(lines):
        am = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(?![=>])", line)
        if am:                                   # dang 'ten = bieu thuc'
            lhs, rhs = am.group(1), line[am.end():]
        else:
            lhs, rhs = f"f{k + 1}" if len(lines) > 1 else "f", line
        pairs.append((lhs, parse(rhs, single_letter)))
    allv: list[str] = []
    for _, t in pairs:
        for v in variables(t):
            if v not in allv:
                allv.append(v)
    dc_tree = parse(dc_text, single_letter) if dc_text.strip() else None
    if dc_tree is not None:
        for v in variables(dc_tree):
            if v not in allv:
                allv.append(v)
    names = sorted(allv) or ["x"]
    if len(names) > 20:
        raise ValueError("toi da 20 bien")
    dc = evaluate_mask(dc_tree, names) if dc_tree is not None else 0
    outs = [BoolFunction(len(names), evaluate_mask(t, names) & ~dc, dc,
                         list(names), nm) for nm, t in pairs]
    return MultiFunction(len(names), outs, names)


if __name__ == "__main__":
    t = parse("x'y'z' + x'y'z + x'yz' + xy'z + xyz' + xyz", single_letter=True)
    f = function_from_expr("x'y' + yz' + xz", single_letter=True)
    print(to_string(t)[:40], "...")
    print(f.ones())        # >>> [0, 1, 2, 5, 6, 7]
