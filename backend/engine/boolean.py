"""Pure Boolean grammar and input normalization.

MSB-first variable order; truth table row i corresponds to integer i.
Never calls eval or interprets arbitrary Python syntax.
"""
from __future__ import annotations
import re
import csv
import io
from typing import Any

IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
MAX_VARS = 16
OPS = {
    '+': 'OR', '|': 'OR', '∨': 'OR', 'OR': 'OR',
    '*': 'AND', '&': 'AND', '·': 'AND', '∧': 'AND', 'AND': 'AND',
    '^': 'XOR', '⊕': 'XOR', 'XOR': 'XOR', 'XNOR': 'XNOR', '⊙': 'XNOR',
    'NAND': 'NAND', '↑': 'NAND', 'NOR': 'NOR', '↓': 'NOR',
    '~': 'NOT', '!': 'NOT', '¬': 'NOT', 'NOT': 'NOT',
    "'": 'POSTNOT', '’': 'POSTNOT', '′': 'POSTNOT',
    '(':'LP', ')':'RP', '0':'CONST', '1':'CONST'
}
PRECEDENCE={'OR':1,'NOR':1,'XOR':2,'XNOR':2,'AND':3,'NAND':3}
Token = tuple[str,str,int]
AST = tuple

def tokenize(source: str, variables: list[str] | None = None) -> list[Token]:
    """Explicit operator words; adjacency means AND. AB is A·B."""
    if not isinstance(source,str) or not source.strip():
        raise ValueError("Biểu thức rỗng.")
    if len(source)>8192:
        raise ValueError("Biểu thức quá dài (tối đa 8192 ký tự).")
    tokens: list[Token]=[]
    i=0
    while i<len(source):
        if source[i].isspace():
            i+=1; continue
        start=i; ch=source[i]
        if ch in OPS:
            tokens.append((OPS[ch],ch,i)); i+=1; continue
        match=re.match(r'[A-Za-z_][A-Za-z0-9_]*',source[i:])
        if not match:
            raise ValueError(f"Ký tự không hợp lệ '{ch}' tại vị trí {i+1}.")
        word=match.group(); i+=len(word)
        if word.upper() in OPS:
            tokens.append((OPS[word.upper()],word,start))
        elif variables is not None and word not in variables and all(v.isalpha() and len(v)==1 for v in variables) and all(c in variables for c in word):
            tokens.extend(('VAR',c,start+j) for j,c in enumerate(word))
        elif variables is None and re.fullmatch(r'[A-Z]{2,}',word):
            tokens.extend(('VAR',c,start+j) for j,c in enumerate(word))
        else:
            tokens.append(('VAR',word,start))
    expanded=[]
    for t in tokens:
        if expanded and expanded[-1][0] in {'VAR','CONST','RP','POSTNOT'} and t[0] in {'VAR','CONST','LP','NOT'}:
            expanded.append(('AND','·',t[2]))
        expanded.append(t)
    if len(expanded)>512:
        raise ValueError("Biểu thức vượt quá 512 token.")
    return expanded+[('EOF','',len(source))]

class Parser:
    def __init__(self,tokens:list[Token]):
        self.tokens=tokens; self.i=0
    @property
    def token(self)->Token: return self.tokens[self.i]
    def advance(self)->Token:
        t=self.token; self.i+=1; return t
    def error(self,message:str)->ValueError:
        return ValueError(f"{message} tại vị trí {self.token[2]+1}.")
    def atom(self)->AST:
        t=self.advance()
        if t[0]=='CONST': node=('const',int(t[1]))
        elif t[0]=='VAR': node=('var',t[1])
        elif t[0]=='NOT':
            return ('NOT',self.atom())
        elif t[0]=='LP':
            node=self.expr(1)
            if self.token[0]!='RP': raise self.error("Thiếu dấu ')'")
            self.advance()
        else:
            raise ValueError(f"Thiếu toán hạng tại vị trí {t[2]+1}.")
        while self.token[0]=='POSTNOT':
            self.advance(); node=('NOT',node)
        return node
    def expr(self, min_prec:int)->AST:
        left=self.atom()
        while self.token[0] in PRECEDENCE and PRECEDENCE[self.token[0]]>=min_prec:
            op=self.advance()[0]; right=self.expr(PRECEDENCE[op]+1); left=(op,left,right)
        return left
    def parse(self)->AST:
        try:
            result=self.expr(1)
            if self.token[0]!='EOF': raise self.error("Cú pháp không hợp lệ")
            return result
        except RecursionError as exc:
            raise ValueError("Biểu thức lồng quá sâu.") from exc

def parse(source:str,variables:list[str]|None=None)->AST:
    return Parser(tokenize(source,variables)).parse()

def ast_variables(node:AST)->set[str]:
    op=node[0]
    if op=='var': return {node[1]}
    if op=='const': return set()
    if op=='NOT': return ast_variables(node[1])
    return ast_variables(node[1]) | ast_variables(node[2])

def evaluate(node:AST,env:dict[str,int])->int:
    op=node[0]
    if op=='var': return env[node[1]]
    if op=='const': return node[1]
    a=evaluate(node[1],env)
    if op=='NOT':return 1-a
    b=evaluate(node[2],env)
    if op=='AND': return a & b
    if op=='OR': return a | b
    if op=='XOR': return a ^ b
    if op=='NAND':return 1-(a & b)
    if op=='NOR':return 1-(a | b)
    if op=='XNOR':return 1-(a ^ b)
    raise ValueError(f"Toán tử không hỗ trợ: {op}")

def _variables(raw:Any)->list[str]|None:
    if raw is None: return None
    if isinstance(raw,str): raw=[v for v in re.split(r'[,\s]+',raw.strip()) if v]
    if not isinstance(raw,list) or not raw or len(raw)>MAX_VARS or not all(isinstance(v,str) and IDENT.fullmatch(v) and v.upper() not in OPS for v in raw) or len(set(raw))!=len(raw):
        raise ValueError("Biến phải là danh sách 1–16 tên hợp lệ, khác nhau.")
    return raw

def _indices(raw:Any,label:str)->list[int]:
    if raw is None:return []
    if isinstance(raw,str):
        raw=[x for x in re.split(r'[,\s]+',raw.strip()) if x]
        if not all(re.fullmatch(r'\d+',v) for v in raw):raise ValueError(f"{label} phải là chỉ số nguyên không âm.")
        raw=[int(x) for x in raw]
    if not isinstance(raw,list) or any(type(v) is not int or v<0 for v in raw):
        raise ValueError(f"{label} phải là danh sách chỉ số nguyên không âm.")
    return sorted(set(raw))

def _value(v:Any)->int|str:
    if v in (0,'0',False): return 0
    if v in (1,'1',True): return 1
    if isinstance(v,str) and v.upper() in ('X','-','?','D'): return 'X'
    raise ValueError(f"Giá trị bảng chân lý không hợp lệ: {v!r}. Chỉ dùng 0, 1, X.")

def _expression_parts(text:str):
    if not isinstance(text,str):raise ValueError("Biểu thức phải là chuỗi.")
    name=None; variables=None; text=text.strip()
    if '=' in text:
        lhs,text=text.split('=',1)
        m=re.fullmatch(r'\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(([^)]*)\))?\s*',lhs)
        if not m: raise ValueError("Vế trái phải có dạng F hoặc F(A,B,C).")
        name=m.group(1)
        if m.group(2) is not None: variables=_variables(m.group(2))
    text=text.strip()
    # Standard Σm, ΠM, sum(), minterms(), maxterms()
    match=re.fullmatch(r'(?:(Σ|∑)\s*[mM]?|(Π|∏)\s*[mM]?|(sum|minterms|maxterms))\s*\(([^)]*)\)\s*(?:\+\s*(?:d|D|dc)\s*\(([^)]*)\))?',text,re.I)
    if match:
        kind='maxterms' if match.group(2) or (match.group(3) or '').lower()=='maxterms' else 'minterms'
        return name,variables,{kind:_indices(match.group(4),kind),'dont_care':_indices(match.group(5),'dont care')}
    return name,variables,{'expression':text}

def _csv_spec(raw:str)->dict:
    if not isinstance(raw,str):raise ValueError("CSV phải là chuỗi.")
    table=list(csv.reader(io.StringIO(raw)))
    if len(table)<2: raise ValueError("CSV cần tiêu đề và ít nhất một hàng.")
    header=[x.strip() for x in table[0]]
    if not all(header):raise ValueError("Tiêu đề CSV rỗng.")
    rows=table[1:]
    if any(len(row)!=len(header) for row in rows):raise ValueError("CSV có số cột không đồng nhất.")
    # Default n from number of rows; explicit first column is not necessary.
    n=(len(rows)).bit_length()-1
    if 2**n!=len(rows) or not 1<=n<=16 or len(header)<=n:raise ValueError("CSV cần đủ 2^n hàng và ít nhất một cột đầu ra.")
    out=[{'name':h,'values':[None]*len(rows)} for h in header[n:]]
    for row in rows:
        bits=[v.strip() for v in row[:n]]
        if any(v not in ('0','1') for v in bits):raise ValueError("Cột biến CSV chỉ chứa 0 hoặc 1.")
        index=int(''.join(bits),2)
        if out[0]['values'][index] is not None:raise ValueError("CSV chứa hàng biến trùng.")
        for item,v in zip(out,row[n:]):item['values'][index]=_value(v.strip())
    return {'variables':header[:n],'outputs':out}

def normalize(payload:dict)->dict:
    if not isinstance(payload,dict):raise ValueError("Yêu cầu phải là đối tượng JSON.")
    global_dc=_indices(payload.get('dont_care'), 'dont_care')
    if 'csv' in payload:payload=_csv_spec(payload['csv'])
    variables=_variables(payload.get('variables'))
    source_outputs=payload.get('outputs')
    if source_outputs is None:
        if 'expression' in payload:
            if not isinstance(payload['expression'],str):raise ValueError("Biểu thức phải là chuỗi.")
            source_outputs=[{'expression':s} for s in re.split(r'[;\n]+',payload['expression']) if s.strip()]
        else:source_outputs=[dict(payload)]
    elif isinstance(source_outputs,dict):
        source_outputs=[{'name':k,**(v if isinstance(v,dict) else {'values':v})} for k,v in source_outputs.items()]
    if not isinstance(source_outputs,list) or not 1<=len(source_outputs)<=16 or not all(isinstance(o,dict) for o in source_outputs):
        raise ValueError("Cần từ 1 đến 16 đầu ra.")
    if global_dc and len(source_outputs)>1:
        raise ValueError("Với nhiều đầu ra, hãy khai báo dont_care riêng trong từng output.")
    prepared=[]; names=set(); derived_vars=set(); declared_vars=None; inferred_width=1; max_index=0
    for i,output in enumerate(source_outputs):
        item=dict(output)
        name=item.get('name')
        # Keep explicit masks even when parsing Σm/ΠM adds an inline mask.
        explicit_dc=_indices(item.pop('dont_care',None),'dont_care')
        if 'expression' in item:
            lhs,local_vars,parts=_expression_parts(item.pop('expression'))
            if local_vars:
                if variables is not None and variables!=local_vars:raise ValueError("Thứ tự biến trong biểu thức không khớp dữ liệu.")
                if declared_vars is not None and declared_vars!=local_vars:raise ValueError("Thứ tự biến khác nhau giữa các đầu ra.")
                declared_vars=local_vars
            name=lhs or name; item.update(parts)
        item['dont_care']=sorted(set(global_dc) | set(explicit_dc) |
                                 set(item.get('dont_care',[])))
        item['_auto_name']=name is None
        item['name']=name or ('F' if len(source_outputs)==1 else f'F{i+1}')
        if not isinstance(item['name'],str) or not IDENT.fullmatch(item['name']) or item['name'] in names:
            raise ValueError("Tên đầu ra phải hợp lệ và không trùng.")
        names.add(item['name'])
        prepared.append(item)
    variables=variables or declared_vars
    for item in prepared:
        if 'expression' in item:
            item['ast']=parse(item['expression'],variables)
            derived_vars.update(ast_variables(item['ast']))
        elif 'values' in item:
            vals=item['values']
            if isinstance(vals,str):vals=[s for s in re.split(r'[,\s]+',vals.strip()) if s] if re.search(r'[,\s]',vals.strip()) else list(vals)
            if not isinstance(vals,list) or len(vals)<2 or len(vals)&(len(vals)-1):
                raise ValueError("Bảng chân lý cần đúng 2^n giá trị, n ≥ 1.")
            item['values']=[_value(x) for x in vals]
            inferred_width=max(inferred_width,len(vals).bit_length()-1)
        elif 'minterms' not in item and 'maxterms' not in item:
            raise ValueError("Mỗi đầu ra cần expression, values, minterms hoặc maxterms.")
        for k in ('minterms','maxterms','dont_care'):
            if k in item:
                item[k]=_indices(item[k],k)
                if item[k]:max_index=max(max_index,max(item[k]))
    if variables is None:
        inferred_width=max(inferred_width,max_index.bit_length(),len(derived_vars))
        if derived_vars:
            variables=sorted(derived_vars)
            if inferred_width>len(variables):raise ValueError("Khi kết hợp biểu thức và bảng, phải khai báo đủ danh sách biến.")
        else:
            variables=[chr(65+i) for i in range(inferred_width)] if inferred_width<=16 else []
    variables=_variables(variables)
    assert variables
    if not derived_vars.issubset(variables):
        raise ValueError("Biến không khai báo: "+", ".join(sorted(derived_vars-set(variables))))
    for item in prepared:
        if item['name'] in variables:
            if not item['_auto_name']:raise ValueError("Tên đầu ra không được trùng tên biến đầu vào.")
            k=0; candidate='Y'
            while candidate in variables or candidate in names:
                k+=1; candidate=f'Y{k}'
            names.remove(item['name']); names.add(candidate); item['name']=candidate
    n=len(variables); size=1<<n
    result=[]
    for item in prepared:
        if 'minterms' in item and 'maxterms' in item:raise ValueError("Không thể nhập đồng thời minterm và maxterm cho cùng một đầu ra.")
        dc=set(item.get('dont_care',[]))
        if any(i>=size for i in dc):raise ValueError("Chỉ số don't care vượt giới hạn số biến.")
        if 'ast' in item:
            values=[evaluate(item['ast'],{v:(idx>>(n-1-j))&1 for j,v in enumerate(variables)}) for idx in range(size)]
        elif 'values' in item:
            values=item['values'][:]
            if len(values)!=size:raise ValueError(f"Bảng chân lý cần đúng {size} giá trị.")
        else:
            kind='minterms' if 'minterms' in item else 'maxterms'
            indices=set(item[kind])
            if dc.intersection(indices):raise ValueError("Don't care không được trùng minterm/maxterm được liệt kê.")
            if any(i>=size for i in indices):raise ValueError("Chỉ số minterm/maxterm vượt giới hạn số biến.")
            base=0 if kind=='minterms' else 1
            values=[base^int(i in indices) for i in range(size)]
        for idx in dc:values[idx]='X'
        result.append({'name':item['name'],'values':values})
    return {'variables':variables,'outputs':result}
