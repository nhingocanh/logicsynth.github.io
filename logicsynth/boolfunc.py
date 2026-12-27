"""Ham Boole khong day du f : {0,1}^n -> {0, 1, -} va ham nhieu dau ra.

Bang chan ly duoc luu bang so nguyen 2^n bit:
  on  : bit m = 1  <=>  f(m) = 1
  dc  : bit m = 1  <=>  f(m) khong xac dinh (don't care)
Hai tap on va dc roi nhau; tap off la phan con lai.
Bieu dien nay cho phep tinh toan "song song bit" (bit-parallel):
mot phep AND/OR tren so nguyen danh gia ham tai moi 2^n diem cung luc.
"""
from __future__ import annotations

import string
from dataclasses import dataclass, field
from typing import Iterable, Sequence

MAX_VARS = 20


def default_names(n: int) -> list[str]:
    """Ten bien mac dinh: x,y,z,w,... (n <= 4 theo giao trinh), nguoc lai x1..xn."""
    if n <= 3:
        return ["x", "y", "z"][:n]
    if n == 4:
        return ["w", "x", "y", "z"]
    if n <= 6:
        return list(string.ascii_lowercase[:n])
    return [f"x{i + 1}" for i in range(n)]


def var_mask(n: int, i: int) -> int:
    """Bang chan ly cua bien thu i (song song bit tren 2^n diem)."""
    p = n - 1 - i                      # vi tri bit cua bien i
    half = 1 << p                      # khoi 2^p so 0 roi 2^p so 1
    out = ((1 << half) - 1) << half
    length = 2 * half
    total = 1 << n
    while length < total:              # nhan doi mau cho du 2^n bit
        out |= out << length
        length *= 2
    return out


def full_mask(n: int) -> int:
    return (1 << (1 << n)) - 1


def bits_of(mask: int) -> list[int]:
    """Danh sach chi so bit 1 cua mask (tang dan)."""
    out = []
    while mask:
        low = mask & -mask
        out.append(low.bit_length() - 1)
        mask ^= low
    return out


def mask_of(indices: Iterable[int]) -> int:
    out = 0
    for i in indices:
        out |= 1 << i
    return out


@dataclass
class BoolFunction:
    """Ham Boole mot dau ra, co the co diem khong xac dinh."""

    n: int
    on: int
    dc: int = 0
    names: list[str] = field(default_factory=list)
    name: str = "f"

    def __post_init__(self) -> None:
        if not 0 <= self.n <= MAX_VARS:
            raise ValueError(f"so bien phai trong [0, {MAX_VARS}]")
        full = full_mask(self.n)
        if self.on & ~full or self.dc & ~full:
            raise ValueError("chi so minterm vuot qua 2^n - 1")
        if self.on & self.dc:
            raise ValueError("minterm vua thuoc on vua thuoc dc: "
                             + str(bits_of(self.on & self.dc)[:5]))
        if not self.names:
            self.names = default_names(self.n)
        if len(self.names) != self.n:
            raise ValueError("so ten bien khac so bien")

    # ---------- tao ham ----------
    @staticmethod
    def from_minterms(n: int, ones: Iterable[int], dcs: Iterable[int] = (),
                      names: Sequence[str] | None = None,
                      name: str = "f") -> "BoolFunction":
        top = (1 << n) - 1
        ones, dcs = list(ones), list(dcs)
        for m in ones + dcs:
            if not 0 <= m <= top:
                raise ValueError(f"minterm {m} nam ngoai [0, {top}]")
        return BoolFunction(n, mask_of(ones), mask_of(dcs) & ~mask_of(ones),
                            list(names or []), name)

    @staticmethod
    def from_maxterms(n: int, zeros: Iterable[int], dcs: Iterable[int] = (),
                      names: Sequence[str] | None = None,
                      name: str = "f") -> "BoolFunction":
        z, d = mask_of(zeros), mask_of(dcs)
        if z & d:
            raise ValueError("maxterm vua thuoc off vua thuoc dc")
        return BoolFunction(n, full_mask(n) & ~z & ~d, d,
                            list(names or []), name)

    @staticmethod
    def from_truth_table(col: str, names: Sequence[str] | None = None,
                         name: str = "f") -> "BoolFunction":
        """Cot bang chan ly gom 2^n ky tu trong {0,1,-,x} theo thu tu minterm."""
        col = "".join(ch for ch in col if not ch.isspace())
        size = len(col)
        n = size.bit_length() - 1
        if size == 0 or (1 << n) != size:
            raise ValueError("do dai cot bang chan ly phai la 2^n")
        on = dc = 0
        for m, ch in enumerate(col):
            if ch == "1":
                on |= 1 << m
            elif ch in "-xX*":
                dc |= 1 << m
            elif ch != "0":
                raise ValueError(f"ky tu {ch!r} tai vi tri {m} khong hop le")
        return BoolFunction(n, on, dc, list(names or []), name)

    # ---------- truy van ----------
    @property
    def off(self) -> int:
        return full_mask(self.n) & ~self.on & ~self.dc

    def ones(self) -> list[int]:
        return bits_of(self.on)

    def dont_cares(self) -> list[int]:
        return bits_of(self.dc)

    def value(self, m: int) -> str:
        if self.on >> m & 1:
            return "1"
        if self.dc >> m & 1:
            return "-"
        return "0"

    def truth_table(self) -> str:
        return "".join(self.value(m) for m in range(1 << self.n))

    def complement(self) -> "BoolFunction":
        """Ham bu (giu nguyen tap dc) - dung de tim dang hoi chuan tac."""
        return BoolFunction(self.n, self.off, self.dc, list(self.names),
                            self.name + "'")


@dataclass
class MultiFunction:
    """Ham nhieu dau ra f = (f_1, ..., f_m) tren cung tap bien vao."""

    n: int
    outputs: list[BoolFunction]
    names: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.names:
            self.names = default_names(self.n)
        for f in self.outputs:
            if f.n != self.n:
                raise ValueError("cac dau ra phai cung so bien")
            f.names = list(self.names)
        if not self.outputs:
            raise ValueError("can it nhat mot dau ra")

    @property
    def m(self) -> int:
        return len(self.outputs)


if __name__ == "__main__":
    f = BoolFunction.from_minterms(3, [0, 1, 2, 5, 6, 7])
    print(f.truth_table(), f.names)   # >>> 11100111 ['x', 'y', 'z']
