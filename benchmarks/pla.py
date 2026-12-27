"""Binary two-level PLA parser for single/multi-output F, FD, FR and FDR."""
from __future__ import annotations
import itertools

def expand_cube(pattern):
    choices=[(0,1) if c=="-" else (int(c),) for c in pattern]
    for bits in itertools.product(*choices):
        idx=0
        for b in bits: idx=(idx<<1)|b
        yield idx

def parse_pla(text):
    header={}; products=[]
    for raw in text.splitlines():
        line=raw.split("#",1)[0].strip()
        if not line: continue
        fields=line.replace("|"," ").split()
        if fields[0].startswith("."):
            h=fields[0][1:].lower()
            if h in ("e","end"): break
            if h in ("i","o","ilb","ob","type","p","phase"):
                if h in header: raise ValueError(f"Trùng chỉ thị .{h}")
                header[h]=fields[1:]
            else:
                raise ValueError(f"Chỉ thị PLA chưa hỗ trợ: .{h}")
        else:
            if len(fields)>2: fields=[fields[0],"".join(fields[1:])]
            if len(fields)!=2: raise ValueError("Mỗi dòng PLA phải chứa mẫu input và output.")
            products.append(tuple(fields))
    try: n=int(header["i"][0]); m=int(header["o"][0])
    except (ValueError,IndexError,KeyError) as e: raise ValueError("PLA thiếu .i/.o hợp lệ.") from e
    if not 1<=n<=16 or not 1<=m<=64: raise ValueError("PLA hỗ trợ 1–16 đầu vào và 1–64 đầu ra.")
    variables=header.get("ilb",[f"A{i}" for i in range(n)])
    names=header.get("ob",[f"Y{i}" for i in range(m)])
    if len(variables)!=n or len(names)!=m: raise ValueError("Số nhãn cổng không khớp khai báo.")
    if "phase" in header and any(c!="1" for c in header["phase"][0]):
        raise ValueError("PLA .phase có phép đảo chưa được hỗ trợ.")
    typ=header.get("type",["fd"])[0].lower()
    if typ not in ("f","fd","fr","fdr"): raise ValueError("PLA .type chưa hỗ trợ.")
    if "p" in header and int(header["p"][0])!=len(products): raise ValueError("Số dòng .p không khớp.")
    allrows=1<<n
    on=[set() for _ in names]; off=[set() for _ in names]; dc=[set() for _ in names]
    for pat,res in products:
        if len(pat)!=n or len(res)!=m or any(c not in "01-" for c in pat) or any(c not in "01-~2" for c in res):
            raise ValueError("Dòng PLA không hợp lệ.")
        expanded=set(expand_cube(pat))
        for j,c in enumerate(res):
            # In f-type the '-'/'~'/'0' columns do not assert a product.
            if c=="1": on[j].update(expanded)
            elif c=="0" and "r" in typ: off[j].update(expanded)
            elif c in "-2" and "d" in typ: dc[j].update(expanded)
    outputs=[]
    for j,name in enumerate(names):
        if (on[j]&off[j]) or (dc[j]&off[j]):
            raise ValueError(f"ON/OFF/DC xung đột ở {name}.")
        if typ=="f": vals=[1 if i in on[j] else 0 for i in range(allrows)]
        elif typ=="fd": vals=[1 if i in on[j] and i not in dc[j] else "X" if i in dc[j] else 0 for i in range(allrows)]
        elif typ=="fr": vals=[1 if i in on[j] else 0 if i in off[j] else "X" for i in range(allrows)]
        else: vals=[1 if i in on[j] and i not in dc[j] else 0 if i in off[j] else "X" for i in range(allrows)]
        outputs.append({"name":name,"values":vals})
    return {"variables":variables,"outputs":outputs},products

def literal_count(products):
    # Two-level PLA metric: count each distinct input cube once, excluding
    # don't-care positions and output-plane connection literals.
    return sum(sum(c!="-" for c in p) for p in {p for p,o in products if "1" in o})
