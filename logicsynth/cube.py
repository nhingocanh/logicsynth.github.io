"""Hoi so cap (cube) bieu dien bang hai mat na bit.

Quy uoc (khop giao trinh, muc 6.2): bien thu i (i = 0..n-1) ung voi bit
(n-1-i) cua chi so minterm, tuc bien dau tien la bit cao nhat.
Vi du n = 3, bien (x, y, z): minterm 5 = 101 <=> x = 1, y = 0, z = 1.

Mot cube K duoc mo ta boi:
  care  : tap vi tri co tu to (bit 1 = bien do xuat hien trong K)
  value : gia tri cua cac tu to tai vi tri care (value la tap con cua care)
Diem sigma thuoc K  <=>  (sigma & care) == value.
Xau bieu dien: '1' (x), '0' (x'), '-' (vang mat) theo thu tu bien.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator, Sequence


@dataclass(frozen=True, order=True)
class Cube:
    """Hoi so cap tren n bien (bat bien, bam duoc)."""

    n: int
    care: int
    value: int

    def __post_init__(self) -> None:
        full = (1 << self.n) - 1
        if self.n < 0 or self.care & ~full or self.value & ~self.care:
            raise ValueError("cube khong hop le")

    # ---------- tao cube ----------
    @staticmethod
    def minterm(n: int, m: int) -> "Cube":
        """Cube ung voi mot minterm (du n tu to)."""
        full = (1 << n) - 1
        if not 0 <= m <= full:
            raise ValueError(f"minterm {m} nam ngoai [0, {full}]")
        return Cube(n, full, m)

    @staticmethod
    def universe(n: int) -> "Cube":
        """Cube rong (hang 1) - khong co tu to nao."""
        return Cube(n, 0, 0)

    @staticmethod
    def from_str(s: str) -> "Cube":
        """Doc xau '1-0' (thu tu bien x1..xn)."""
        n = len(s)
        care = value = 0
        for i, ch in enumerate(s):
            bit = 1 << (n - 1 - i)
            if ch == "1":
                care |= bit
                value |= bit
            elif ch == "0":
                care |= bit
            elif ch not in "-x2":
                raise ValueError(f"ky tu cube khong hop le: {ch!r}")
        return Cube(n, care, value)

    # ---------- truy van ----------
    def __str__(self) -> str:
        out = []
        for i in range(self.n):
            bit = 1 << (self.n - 1 - i)
            if not self.care & bit:
                out.append("-")
            else:
                out.append("1" if self.value & bit else "0")
        return "".join(out)

    @property
    def literals(self) -> int:
        """So tu to cua hoi so cap."""
        return bin(self.care).count("1")

    @property
    def size(self) -> int:
        """So minterm ma cube phu: 2^(so bien vang mat)."""
        return 1 << (self.n - self.literals)

    def contains_minterm(self, m: int) -> bool:
        return (m & self.care) == self.value

    def contains(self, other: "Cube") -> bool:
        """self chua other (other <= self theo thu tu ham)."""
        return (other.care & self.care) == self.care and \
            (other.value & self.care) == self.value

    def minterms(self) -> Iterator[int]:
        """Liet ke moi minterm cua cube (duyet tap con cua cac bit tu do)."""
        free = ((1 << self.n) - 1) & ~self.care
        sub = free
        while True:
            yield self.value | sub
            if sub == 0:
                break
            sub = (sub - 1) & free

    def merge(self, other: "Cube") -> "Cube | None":
        """Gop hai cube cung mat na, khac dung mot bit (x K v x' K = K)."""
        if self.n != other.n or self.care != other.care:
            return None
        diff = self.value ^ other.value
        if diff == 0 or diff & (diff - 1):
            return None
        return Cube(self.n, self.care & ~diff, self.value & ~diff)

    def literal_list(self) -> list[tuple[int, bool]]:
        """Danh sach (chi so bien, cuc tinh) theo thu tu bien."""
        out = []
        for i in range(self.n):
            bit = 1 << (self.n - 1 - i)
            if self.care & bit:
                out.append((i, bool(self.value & bit)))
        return out

    def to_expr(self, names: Sequence[str], neg: str = "'",
                and_op: str = "") -> str:
        """Chuyen thanh xau tich, vi du  x y' z  -> "xy'z"."""
        parts = [names[i] + ("" if pos else neg)
                 for i, pos in self.literal_list()]
        return and_op.join(parts) if parts else "1"

    def mask(self) -> int:
        """Bang chan ly cua cube duoi dang so nguyen 2^n bit (bit m <=> m thuoc K)."""
        out = 0
        for m in self.minterms():
            out |= 1 << m
        return out


def literal_count(cubes: Sequence[Cube]) -> int:
    """Tong so tu to cua mot dang tuyen chuan tac."""
    return sum(c.literals for c in cubes)


if __name__ == "__main__":
    a = Cube.from_str("1-1")
    print(a, a.literals, sorted(a.minterms()))   # >>> 1-1 2 [5, 7]
    print(a.to_expr(["x", "y", "z"]))            # >>> xz
    print(Cube.from_str("000").merge(Cube.from_str("001")))  # >>> 00-
