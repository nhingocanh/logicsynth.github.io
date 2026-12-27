"""FastAPI API and static, same-origin offline application server."""
from __future__ import annotations
from pathlib import Path
from io import BytesIO
import json
import threading
from time import perf_counter
from zipfile import ZipFile, ZIP_DEFLATED
from typing import Any
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from .engine.boolean import normalize
from .engine.minimize import minimize,kmap
from .circuit import map_circuit,simulate,LIBRARIES
from .verification import verify
from .verilog import generate_verilog

ROOT=Path(__file__).resolve().parent.parent
DIST=ROOT/"frontend"/"dist"
app=FastAPI(title="LogicSynth API",version="2.0.0",description="Tổng hợp logic tổ hợp – Đề tài 35, Đại học Việt Nhật")
app.add_middleware(CORSMiddleware,allow_origins=["http://localhost:5173","http://127.0.0.1:5173","http://localhost:3000","http://127.0.0.1:3000"],allow_methods=["GET","POST"],allow_headers=["Content-Type"])
slots=threading.BoundedSemaphore(2)

class AnalyzeRequest(BaseModel):
    model_config=ConfigDict(extra="allow")
    expression: str | None=None
    variables: list[str] | None=None
    outputs: list[dict[str,Any]] | None=None
    minterms:list[int]|None=None
    maxterms:list[int]|None=None
    dont_care:list[int]|None=None
    form: str="SOP"
    method:str="petrick"
    objective:str="literals"
    library:str="standard"
    fan_in:int=4
    costs: dict[str,float]|None=None
    delays: dict[str,float]|None=None
    compile_verilog:bool=True

class SimulateRequest(BaseModel):
    circuit:dict[str,Any]
    inputs:dict[str,int]

@app.get("/api/health")
def health():
    return {"status":"ok","version":"2.0.0","name":"LogicSynth","max_verification_variables":16}

def analyze_data(payload):
    start=perf_counter()
    spec=normalize(payload)
    form=str(payload.get("form","SOP")).upper()
    method=payload.get("method","petrick")
    objective=payload.get("objective","literals")
    library=str(payload.get("library","standard")).lower()
    if library not in LIBRARIES:
        raise ValueError("Chọn standard, nand hoặc nor.")
    minimization=minimize(spec,form=form,method=method,objective=objective)
    maps={lib:map_circuit(spec,minimization,lib,payload.get("fan_in",4),payload.get("costs"),payload.get("delays")) for lib in LIBRARIES}
    verification=verify(spec,minimization,maps)
    chosen=maps[library]
    from .engine.alternate import consensus
    alternative=consensus(spec,minimization)
    if alternative:
        alt=map_circuit(spec,alternative,library,payload.get('fan_in',4),payload.get('costs'),payload.get('delays'))
        checked=verify(spec,alternative,{library:alt})
        if checked['status']!='pass':
            raise ValueError('Mạch bù không tương đương.')
        alternative.update(circuit=alt,verification=checked)
    verilog=generate_verilog(spec,chosen,payload.get("compile_verilog",True))
    compiler=verilog["compiler"]
    verification["verilog_status"]=compiler["status"]
    verification["verilog_checked_combinations"]=verification["checked_combinations"] if compiler["status"]=="pass" else 0
    verification["checks"].append({"name":"verilog","status":compiler["status"],"mismatches":0 if compiler["status"]=="pass" else None})
    if compiler["status"]=="fail":
        verification["status"]="fail"
    comparison=[{"library":lib,**maps[lib]["metrics"],"verification_status":next(c["status"] for c in verification["checks"] if c["name"]==lib)} for lib in LIBRARIES]
    return {"hazard":alternative,"spec":spec,"minimization":minimization,"kmap":kmap(spec,minimization) if len(spec["variables"])<=6 else {"outputs":[],"layers":[],"message":"Karnaugh hỗ trợ tối đa 6 biến."},"circuit":chosen,"verification":verification,
            "verilog":verilog,"metrics":chosen["metrics"],"comparison":comparison,"elapsed_ms":round((perf_counter()-start)*1000,3)}

def compatibility(action,req):
    from logicsynth_api import handlers
    try:
        return getattr(handlers,action)(req)
    except (ValueError,KeyError,ArithmeticError,TypeError,AttributeError,IndexError) as exc:
        raise HTTPException(400,detail=str(exc) or 'Dữ liệu không hợp lệ') from exc

@app.post('/api/synthesize')
def reference(req:dict):
    return compatibility('synthesize',req)

@app.post('/api/pla')
def pla(req:dict):
    from benchmarks.pla import parse_pla
    try:
        return parse_pla(str(req.get('text','')))[0]
    except (IndexError, ValueError) as exc:
        raise HTTPException(422,detail=str(exc)) from exc

@app.post("/api/analyze")
def analyze(request:AnalyzeRequest):
    if not slots.acquire(blocking=False):
        raise HTTPException(429,detail="Đang có hai công việc tổng hợp. Vui lòng thử lại sau.")
    try:
        return analyze_data(request.model_dump(exclude_none=True))
    except (ValueError,TypeError,KeyError,IndexError) as exc:
        raise HTTPException(422,detail=str(exc)) from exc
    finally:
        slots.release()

@app.post("/api/simulate")
def simulate_route(request:SimulateRequest|dict):
    if isinstance(request,dict):
        if 'mode' in request:
            return compatibility('simulate',request)
        raise HTTPException(422,detail='Thiếu mạch hoặc dữ liệu đầu vào.')
    try: return simulate(request.circuit,request.inputs)
    except (ValueError,TypeError,KeyError) as exc:
        raise HTTPException(422,detail=str(exc)) from exc

@app.post("/api/export")
@app.post("/api/export.zip")
def export(request:AnalyzeRequest):
    data=analyze(request)
    stream=BytesIO()
    with ZipFile(stream,"w",ZIP_DEFLATED) as zipf:
        for filename,content in data["verilog"]["files"].items():
            zipf.writestr(filename,content)
        zipf.writestr("analysis.json",json.dumps(data,ensure_ascii=False,indent=2))
    stream.seek(0)
    return StreamingResponse(stream,media_type="application/zip",headers={"Content-Disposition":"attachment; filename=logicsynth-export.zip"})

@app.get("/api/benchmark")
def benchmark():
    path=ROOT/"benchmarks"/"results.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"status":"not_run","rows":[],"tool":None,"message":"Chưa có kết quả đo. Chạy python -m benchmarks.runner."}

@app.get("/api/benchmark.csv")
def benchmark_csv():
    path=ROOT/"benchmarks"/"results.csv"
    if not path.is_file(): raise HTTPException(404,detail="Chưa có kết quả benchmark.")
    return FileResponse(path,filename="logicsynth-benchmark.csv",media_type="text/csv")

@app.get("/")
def index():
    if (DIST/"index.html").is_file(): return FileResponse(DIST/"index.html")
    return {"name":"LogicSynth","status":"backend_only","instructions":"Build frontend với npm run build; OpenAPI tại /docs."}

@app.get("/{path:path}",include_in_schema=False)
def static(path:str):
    if path.startswith("api/"): raise HTTPException(404,detail="API không tồn tại.")
    p=(DIST/path).resolve()
    if DIST.resolve() in p.parents and p.is_file(): return FileResponse(p)
    if (DIST/"index.html").is_file(): return FileResponse(DIST/"index.html")
    raise HTTPException(404,detail="Frontend chưa build.")
