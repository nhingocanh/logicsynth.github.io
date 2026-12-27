"""Exact/guarded two-level minimization with reproducible algorithm traces."""
from __future__ import annotations
from itertools import product
from time import perf_counter
from typing import Any

MAX_QMC_CUBES=12000
MAX_QMC_START=4096
MAX_TRACE_PAIRS=3000
MAX_PETRICK_PRODUCTS=6000
MAX_PETRICK_WORK=150000
MAX_BNB_NODES=30000
MAX_SECONDS=6.0

def binary(i:int,n:int)->str:return format(i,f'0{n}b')
def matches(pattern:str,i:int)->bool:
    return all(ch=='-' or int(ch)==((i>>(len(pattern)-1-j))&1) for j,ch in enumerate(pattern))
def literal_count(pattern:str)->int:return len(pattern)-pattern.count('-')
def expand(pattern:str)->list[int]:
    return [int(''.join(p),2) for p in product(*[('0','1') if ch=='-' else (ch,) for ch in pattern])]
def combine(a:str,b:str)->str|None:
    """Merge cubes with identical don't-care positions differing in exactly one fixed bit."""
    if len(a)!=len(b):return None
    diff=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y]
    if len(diff)!=1:return None
    i=diff[0]
    if a[i]=='-' or b[i]=='-':return None
    return a[:i]+'-'+a[i+1:]

def _cube_of_set(allowed:set[int],n:int)->str|None:
    if not allowed:return None
    representative=next(iter(allowed)); differing=0
    for idx in allowed:differing|=idx^representative
    if len(allowed)!=1<<differing.bit_count():return None
    return ''.join('-' if differing>>(n-1-j)&1 else bit for j,bit in enumerate(binary(representative,n)))

def _fallback_cover(target:set[int],allowed:set[int],n:int)->list[str]:
    """Support reduction then prefix-cube partition: O(n·2^n), always valid.
    Removes irrelevant variables using both target and allowed-set membership.
    Keeps dense low-support functions compact without claiming all primes."""
    size=1<<n
    relevant=[]
    for j in range(n):
        bit=1<<(n-1-j)
        if any(((i in target)!=(i^bit in target)) or ((i in allowed)!=(i^bit in allowed)) for i in range(size) if not i&bit):
            relevant.append(j)
    reduced_n=len(relevant);reduced_size=1<<reduced_n
    needed=[0]*(reduced_size+1); permitted=[0]*(reduced_size+1)
    for i in range(reduced_size):
        idx=sum(1<<(n-1-j) for k,j in enumerate(relevant) if i>>(reduced_n-1-k)&1)
        needed[i+1]=needed[i]+(idx in target)
        permitted[i+1]=permitted[i]+(idx in allowed)
    cubes=[]
    def rec(prefix:str,lo:int,hi:int):
        if needed[hi]==needed[lo]:return
        if permitted[hi]-permitted[lo]==hi-lo:
            lifted=['-']*n
            for j,c in zip(relevant,prefix):lifted[j]=c
            cubes.append(''.join(lifted));return
        mid=(lo+hi)//2
        rec(prefix+'0',lo,mid);rec(prefix+'1',mid,hi)
    rec('',0,reduced_size)
    return cubes

def qmc(target:set[int],dc:set[int],n:int,deadline:float|None=None)->dict:
    """Collect every prime on the allowed set; exclude don't-care-only primes."""
    if deadline is None:deadline=perf_counter()+MAX_SECONDS
    if not target:return {'primes':[],'rounds':[],'complete':True,'warning':None}
    allowed=target|dc
    # Trace every merge for classroom-sized cubes (including all K-maps).
    # Keep the constant-size proof shortcut for larger cubes.
    if len(allowed)>64 and (cube:=_cube_of_set(allowed,n)) is not None:
        p=cube
        return {'primes':[p],'rounds':[{'index':0,'groups':{str(p.count('1')):[p]},'comparisons':[],'used':[],'primes':[p],'note':'Tập được phép tạo thành đúng một khối; khối đó là PI duy nhất.'}],'complete':True,'warning':None}
    if len(allowed)>MAX_QMC_START:
        return {'primes':_fallback_cover(target,allowed,n),'rounds':[],'complete':False,'warning':'Vượt giới hạn QMC; dùng phân hoạch khối tiền tố hợp lệ.'}
    current={binary(i,n) for i in allowed}
    primes=set(); rounds=[]; generated=0
    while current:
        if len(current)>MAX_QMC_CUBES or generated>MAX_QMC_CUBES or perf_counter()>deadline:
            return {'primes':_fallback_cover(target,allowed,n),'rounds':rounds,'complete':False,'warning':'QMC dừng tại giới hạn tài nguyên; dùng phủ khả thi chưa chứng minh tối ưu.'}
        used=set(); next_round=set(); comparisons=[]; attempted=0; merged_count=0
        groups={}
        for a in sorted(current):
            groups.setdefault(str(a.count('1')),[]).append(a)
            # Every valid neighbor appears exactly once, by flipping 0 to 1.
            for i,c in enumerate(a):
                if c!='0':continue
                attempted+=1
                b=a[:i]+'1'+a[i+1:]
                if b in current:
                    merged_count+=1
                    new=a[:i]+'-'+a[i+1:]
                    used.update((a,b)); next_round.add(new)
                    if len(comparisons)<MAX_TRACE_PAIRS:
                        comparisons.append({'left':a,'right':b,'combined':new})
        stopped=current-used
        primes.update(stopped)
        rounds.append({'index':len(rounds),'groups':groups,'comparisons':comparisons,'used':sorted(used),'primes':sorted(stopped),'next':sorted(next_round),'attempted':attempted,'merged_count':merged_count,'rejected_count':attempted-merged_count,'trace_truncated':merged_count>len(comparisons)})
        generated+=len(next_round)
        current=next_round
    primes={p for p in primes if any(i in target for i in expand(p))}
    return {'primes':sorted(primes),'rounds':rounds,'complete':True,'warning':None}

def chart_for(primes:list[str],target:set[int])->dict:
    columns=sorted(target)
    covers={p:sorted(i for i in expand(p) if i in target) for p in primes}
    options={i:[] for i in columns}
    for p,covered in covers.items():
        for i in covered: options[i].append(p)
    essential={v[0] for v in options.values() if len(v)==1}
    return {'columns':columns,'rows':[{'pattern':p,'covers':covers[p],'essential':p in essential} for p in primes]}, sorted(essential)

def score(selection:set[int]|frozenset[int],patterns:list[str],objective:str)->tuple[int,int]:
    literals=sum(literal_count(patterns[j]) for j in selection)
    terms=len(selection)
    if objective=='combined':return (literals+terms,terms)
    return (terms,literals) if objective=='terms' else (literals,terms)

def _index(columns:set[int],covers:list[set[int]])->dict[int,list[int]]:
    opts={c:[] for c in columns}
    for j,covered in enumerate(covers):
        for c in covered & columns:opts[c].append(j)
    if any(not o for o in opts.values()):raise ValueError("Không có phủ khả thi cho một số minterm.")
    return opts

def _greedy(columns:set[int],covers:list[set[int]],patterns:list[str],required:set[int],objective:str)->set[int]:
    taken=set(required); remain=columns-set().union(*(covers[j] for j in taken))
    while remain:
        def key(j):
            count=len(covers[j]&remain)
            cost=max(1,literal_count(patterns[j])) if objective!='terms' else 1
            return (count/cost,count,-cost,-j)
        j=max(range(len(covers)),key=key)
        if not (covers[j]&remain):raise ValueError("Phủ khả thi không tồn tại.")
        taken.add(j);remain-=covers[j]
    return taken

def petrick(columns:set[int],patterns:list[str],covers:list[set[int]],objective:str,deadline:float)->dict:
    options=_index(columns,covers)
    essential={js[0] for js in options.values() if len(js)==1}
    remain=columns-set().union(*(covers[j] for j in essential))
    trace=[{'type':'essential','selected':sorted(essential),'remaining':sorted(remain)}]
    # For large input, required singleton terms already prove optimal—skip costly search.
    if not remain:
        trace.append({'type':'optimal','selected':sorted(essential),'cost':list(score(essential,patterns,objective)),'candidate_count':1})
        return {'selected':essential,'trace':trace,'complete':True,'lower_bound':score(essential,patterns,objective)[0]}
    greedy=_greedy(columns,covers,patterns,essential,objective)
    terms={frozenset()}
    work=0
    for column in sorted(remain,key=lambda c:(len(options[c]),c)):
        expanded=set()
        for old in terms:
            for j in options[column]:
                expanded.add(old|{j}); work+=1
                if work>MAX_PETRICK_WORK or len(expanded)>MAX_PETRICK_PRODUCTS or perf_counter()>deadline:
                    trace.append({'type':'limit','message':'Giới hạn khai triển Petrick; giữ phủ tham lam khả thi.'})
                    return {'selected':greedy,'trace':trace,'complete':False,'lower_bound':score(essential,patterns,objective)[0]}
        # Absorb larger sets (monotone nonnegative additive cost).
        reduced=[]
        for term in sorted(expanded,key=lambda v:(len(v),tuple(sorted(v)))):
            if perf_counter()>deadline:
                trace.append({'type':'limit','message':'Giới hạn thời gian hấp thụ Petrick.'})
                return {'selected':greedy,'trace':trace,'complete':False,'lower_bound':score(essential,patterns,objective)[0]}
            if not any(r<=term for r in reduced):reduced.append(term)
        trace.append({'type':'petrick','column':column,'clause':options[column],'expanded_count':len(expanded),'absorbed':len(expanded)-len(reduced),'products':[sorted(v) for v in reduced[:100]],'truncated':len(reduced)>100})
        terms=set(reduced)
    choices=[set(t)|essential for t in terms]
    best=min(choices,key=lambda s:(score(s,patterns,objective),sorted(s)))
    trace.append({'type':'optimal','selected':sorted(best),'cost':list(score(best,patterns,objective)),'candidate_count':len(choices),'candidates':[{'selected':sorted(s),'cost':list(score(s,patterns,objective))} for s in sorted(choices,key=lambda s:(score(s,patterns,objective),sorted(s)))[:100]]})
    return {'selected':best,'trace':trace,'complete':True,'lower_bound':score(best,patterns,objective)[0]}

def branch_and_bound(columns:set[int],patterns:list[str],covers:list[set[int]],objective:str,deadline:float)->dict:
    options=_index(columns,covers)
    essential={js[0] for js in options.values() if len(js)==1}
    remain=columns-set().union(*(covers[j] for j in essential))
    trace=[{'type':'essential','selected':sorted(essential),'remaining':sorted(remain)}]
    best=_greedy(columns,covers,patterns,essential,objective) if remain else essential.copy()
    lb0=score(essential,patterns,objective)[0]
    nodes=0; limited=False; visited=set()
    def visit(selected:set[int],remaining:set[int],parent:int|None=None):
        nonlocal best,nodes,limited
        if nodes>=MAX_BNB_NODES or perf_counter()>deadline or len(selected)>len(essential)+850:
            limited=True;return
        nodes+=1; node=nodes
        if not remaining:
            if score(selected,patterns,objective)<score(best,patterns,objective):best=selected.copy()
            if len(trace)<1500:trace.append({'type':'solution','node':node,'parent':parent,'selected':sorted(selected),'cost':list(score(selected,patterns,objective)),'best':sorted(best)})
            return
        state=frozenset(selected)
        if state in visited:return
        visited.add(state)
        col=min(remaining,key=lambda c:(len(options[c]),c))
        partial=score(selected,patterns,objective)
        # Any completion must include at least one candidate covering the chosen column.
        lower=min(score(selected|{j},patterns,objective) for j in options[col])
        if lower>=score(best,patterns,objective):
            if len(trace)<1500:trace.append({'type':'prune','node':node,'parent':parent,'selected':sorted(selected),'lower_bound':list(lower),'best_cost':list(score(best,patterns,objective)),'reason':'LB ≥ UB'})
            return
        if len(trace)<1500:trace.append({'type':'branch','node':node,'parent':parent,'column':col,'choices':options[col],'selected':sorted(selected),'lower_bound':list(lower),'partial_cost':list(partial)})
        for j in sorted(options[col],key=lambda j:(score(selected|{j},patterns,objective),-len(covers[j]&remaining),j)):
            visit(selected|{j},remaining-covers[j],node)
            if limited:break
    visit(essential,remain)
    trace.append({'type':'limit' if limited else 'optimal','nodes':nodes,'selected':sorted(best),'cost':list(score(best,patterns,objective))})
    return {'selected':best,'trace':trace,'complete':not limited,'lower_bound':lb0 if limited else score(best,patterns,objective)[0]}

def pattern_expression(pattern:str,variables:list[str],form:str)->str:
    if form=='SOP':
        literals=[v if bit=='1' else f"{v}'" for v,bit in zip(variables,pattern) if bit!='-']
        return ' · '.join(literals) or '1'
    literals=[v if bit=='0' else f"{v}'" for v,bit in zip(variables,pattern) if bit!='-']
    return '('+' + '.join(literals)+')' if literals else '0'

def format_expression(patterns:list[str],variables:list[str],form:str)->str:
    if not patterns:return '0' if form=='SOP' else '1'
    expressions=[pattern_expression(p,variables,form) for p in patterns]
    return (' + ' if form=='SOP' else ' · ').join(expressions)

def _shared_candidates(targets:list[set[int]],allowed:list[set[int]],qmc_results:list[dict],n:int,deadline:float):
    """Any nonmaximal cube is dominated by expanding in one of its fixed coordinates,
    keeping all connected outputs. Enumerate all 3^n cubes up to a finite bound.
    """
    out_count=len(targets); size=1<<n; complete=n<=7
    if complete:
        on_masks=[sum(1<<i for i in t) for t in targets]
        off_masks=[((1<<size)-1)^sum(1<<i for i in a) for a in allowed]
        cube_data={}
        for chars in product('01-',repeat=n):
            p=''.join(chars)
            mask=sum(1<<i for i in expand(p))
            output_mask=sum(1<<j for j in range(out_count) if mask&on_masks[j] and not mask&off_masks[j])
            if output_mask:
                cube_data[p]=(mask,output_mask)
            if perf_counter()>deadline:
                complete=False;break
        if complete:
            candidates={}
            for p,(mask,output_mask) in cube_data.items():
                # Replacing p with a valid parent cannot raise cost or lose coverage.
                if any((parent:=p[:i]+'-'+p[i+1:]) in cube_data and cube_data[parent][1]&output_mask==output_mask for i,c in enumerate(p) if c!='-'):continue
                indexes=expand(p)
                cover={j*size+i for j in range(out_count) if output_mask>>j&1 for i in indexes if i in targets[j]}
                candidates[p]=cover
            return candidates,True
    # Candidate pool from individual QMC primes: valid but not complete for sharing.
    candidates={}
    for p in sorted({p for r in qmc_results for p in r['primes']}):
        indexes=set(expand(p))
        cover={j*size+i for j in range(out_count) if indexes<=allowed[j] for i in indexes&targets[j]}
        if cover:candidates[p]=cover
    return candidates,False

def minimize(spec:dict,form:str='SOP',method:str='petrick',objective:str='literals', *, budget:float|None=None)->dict:
    start=perf_counter(); deadline=start+(MAX_SECONDS if budget is None else budget)
    form=form.upper()
    if form not in ('SOP','POS'):raise ValueError("Chỉ hỗ trợ SOP hoặc POS.")
    method=method.lower().replace('-','_').replace(' ','_')
    if method in ('bnb','branch_bound','branch&bound'):method='branch_and_bound'
    if method not in ('petrick','branch_and_bound','auto'):raise ValueError("Phương pháp phải là petrick hoặc branch_and_bound.")
    objective=objective.lower()
    if objective in ('term','term_count'):objective='terms'
    if objective in ('literal','literal_count'):objective='literals'
    if objective not in ('literals','terms','combined'):raise ValueError("Hàm mục tiêu phải là literals hoặc terms.")
    variables=spec['variables']; n=len(variables); size=1<<n
    target_value=1 if form=='SOP' else 0
    targets=[{i for i,v in enumerate(o['values']) if v==target_value} for o in spec['outputs']]
    dcs=[{i for i,v in enumerate(o['values']) if v=='X'} for o in spec['outputs']]
    allowed=[t|d for t,d in zip(targets,dcs)]
    qmc_results=[qmc(t,d,n,deadline) for t,d in zip(targets,dcs)]
    warnings=[r['warning'] for r in qmc_results if r['warning']]
    cover_complete=all(r['complete'] for r in qmc_results)
    if len(targets)==1:
        candidates={p:set(expand(p))&targets[0] for p in qmc_results[0]['primes']}
        candidates_complete=cover_complete
    else:
        candidates,candidates_complete=_shared_candidates(targets,allowed,qmc_results,n,deadline)
        if not candidates_complete:warnings.append('Pool implicant chia sẻ chưa đầy đủ; không thể chứng minh tối ưu chung.')
    patterns=list(sorted(candidates)); covers=[candidates[p] for p in patterns]
    columns={j*size+i for j,t in enumerate(targets) for i in t}
    solver=petrick if method=='petrick' else branch_and_bound
    if method=='auto' and 0<len(columns)<=512 and len(patterns)<=256 and deadline>perf_counter():
        from .alternate import auto_cover
        solved=auto_cover(columns,patterns,covers,objective,deadline-perf_counter())
    else:
        solved=solver(columns,patterns,covers,objective,deadline)
    selected=sorted(solved['selected'])
    if not solved['complete']:warnings.append('Phương pháp phủ đạt giới hạn tài nguyên; trả về nghiệm khả thi.')
    status='proven_optimal' if cover_complete and candidates_complete and solved['complete'] else ('resource_limit_reached' if warnings and (not cover_complete or not solved['complete']) else 'heuristic_result')
    if not (cover_complete and candidates_complete):
        for event in solved['trace']:
            event['scope']='candidate_pool'
            if event['type']=='optimal':
                event['type']='pool_optimal'
    # A legal connection can be redundant, e.g. AB also feeding G=A.
    # Drop it only if every required cell still has a different driver.
    if len(targets)>1:
        from collections import Counter
        counts=Counter(c for s in selected for c in covers[s])
        for s in sorted(selected,key=lambda k:(-literal_count(patterns[k]),k)):
            by_output:dict[int,set[int]]={}
            for c in covers[s]:
                by_output.setdefault(c//size,set()).add(c)
            for cells in by_output.values():
                if all(counts[c]>1 for c in cells):
                    counts.subtract(cells)
                    covers[s]=covers[s]-cells
        selected=[s for s in selected if covers[s]]
    outputs=[]; shared=[]
    for s in selected:
        connected=sorted({col//size for col in covers[s]})
        shared.append({'pattern':patterns[s],'outputs':[spec['outputs'][j]['name'] for j in connected],'literal_count':literal_count(patterns[s])})
    for j,o in enumerate(spec['outputs']):
        chosen=[patterns[s] for s in selected if any(col//size==j for col in covers[s])]
        q=qmc_results[j]
        chart,essential=chart_for(q['primes'],targets[j])
        if not q['complete']:
            # Prefix partitions can be strict subcubes of a prime.
            essential=[]
            for row in chart['rows']:row['essential']=False
        outputs.append({'name':o['name'],'expression':format_expression(chosen,variables,form),'patterns':chosen,'primes':q['primes'] if q['complete'] else [],'essential':essential,'rounds':q['rounds'],'chart':chart,'chart_certified':q['complete'],'cover_trace':solved['trace'],'literal_count':sum(map(literal_count,chosen)),'term_count':len(chosen)})
    literals=sum(literal_count(patterns[s]) for s in selected)
    total_cost=score(set(selected),patterns,objective)[0]
    # A restricted candidate pool cannot give a rigorous global bound; zero is conservative.
    lower_bound=solved['lower_bound'] if cover_complete and candidates_complete else 0
    return {'form':form,'method':method,'objective':objective,'status':status,'outputs':outputs,'shared':shared,'literal_count':literals,'term_count':len(selected),'candidate_patterns':patterns,'cover_trace':solved['trace'],'warnings':warnings,'timing_ms':round((perf_counter()-start)*1000,3),'lower_bound':lower_bound,'upper_bound':total_cost,'gap':0.0 if total_cost==0 else (total_cost-lower_bound)/max(1e-9,total_cost)}

def gray(bits:int)->list[str]:
    if bits==0:return ['']
    return [binary(i^(i>>1),bits) for i in range(1<<bits)]

def kmap(spec:dict,result:dict)->dict:
    variables=spec['variables'];n=len(variables)
    if n>6:return {'variables':variables,'layers':[],'outputs':[],'warning':'Bìa Karnaugh hỗ trợ tối đa 6 biến.'}
    # Use at most two bits on each axis; remaining bits label layers.
    row_bits=min(2,n//2); col_bits=min(2,n-row_bits); layer_bits=n-row_bits-col_bits
    layers_codes=gray(layer_bits); rows=gray(row_bits);cols=gray(col_bits)
    outputs=[]
    for o,res in zip(spec['outputs'],result['outputs']):
        groups=[]
        desired=1 if result['form']=='SOP' else 0
        for g,p in enumerate(res['patterns']):
            indices=expand(p)
            group_values=[o['values'][i] for i in indices]
            groups.append({'id':g,'pattern':p,'expression':pattern_expression(p,variables,result['form']),'indices':indices,'size':len(indices),'literal_count':literal_count(p),'valid':all(v in (desired,'X') for v in group_values),'includes_dont_care':'X' in group_values,'reason':f"Khối {len(indices)} ô = 2^{p.count('-')}; mỗi dấu '-' loại bỏ một literal, không chứa ô cấm."})
        layers=[]
        for layer in layers_codes:
            cells=[]
            for r in rows:
                cellrow=[]
                for c in cols:
                    i=int(layer+r+c or '0',2)
                    cellrow.append({'index':i,'value':o['values'][i],'groups':[g['id'] for g in groups if i in g['indices']]})
                cells.append(cellrow)
            layers.append({'label':layer or '—','rows':rows,'cols':cols,'cells':cells})
        outputs.append({'name':o['name'],'layers':layers,'groups':groups})
    return {'variables':variables,'row_variables':variables[layer_bits:layer_bits+row_bits],'col_variables':variables[layer_bits+row_bits:],'layer_variables':variables[:layer_bits],'layers':outputs[0]['layers'] if outputs else [],'outputs':outputs}
