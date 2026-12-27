"""Launch actual production frontend + API, browser smoke and screenshots."""
from __future__ import annotations
import json, os, subprocess, sys, time, urllib.request, shutil, zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
SHOT=ROOT/"docs"/"screenshots"
SHOT.mkdir(parents=True,exist_ok=True)
url="http://127.0.0.1:8124"
report={"viewports":[],"flows":[],"errors":[]}
def main():
    process=subprocess.Popen([sys.executable,"-m","uvicorn","backend.main:app","--host","127.0.0.1","--port","8124"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                with urllib.request.urlopen(url+"/api/health",timeout=1) as r:
                    if r.status==200:break
            except Exception:time.sleep(.1)
        else:raise RuntimeError("API not ready")
        with sync_playwright() as p:
            executable=os.environ.get("CHROMIUM_EXECUTABLE")
            launch={"headless":True,"args":["--no-sandbox","--disable-dev-shm-usage","--no-proxy-server"]}
            if executable: launch["executable_path"]=executable
            browser=p.chromium.launch(**launch)
            page=browser.new_page(viewport={"width":1440,"height":900},device_scale_factor=1,accept_downloads=True)
            page.on("pageerror",lambda error:report["errors"].append(str(error)))
            page.on("console",lambda msg:report["errors"].append("console: "+msg.text) if msg.type=="error" and "422" not in msg.text else None)
            page.goto(url,wait_until="networkidle",timeout=60000)
            page.get_by_text("Kiểm chứng thành công",exact=True).first.wait_for(timeout=30000)
            def dismiss(v):
                toast=v.locator(".toast button")
                if toast.count() and toast.first.is_visible(): toast.first.click()
            def nav(name):
                page.locator(".nav-item").filter(has_text=name).click()
                page.wait_for_timeout(450);dismiss(page)
            def run():
                with page.expect_response(lambda r:'/api/analyze' in r.url and r.request.method=='POST',timeout=45000) as event:
                    page.locator(".top-run").click()
                r=event.value
                assert r.status==200,r.text()
                data=r.json()
                assert data["verification"]["status"]=="pass"
                page.wait_for_timeout(250);dismiss(page)
                return data
            # Main workflows, not mocked.
            nav("Nhập hàm Bool")
            page.locator("#expression").fill("F = A'B + AB")
            r=run(); assert r["minimization"]["outputs"][0]["expression"]=="B"
            report["flows"].append("F1 expression + exact expected B")
            nav("Bảng chân lý")
            page.locator(".bit").first.click(); changed=run()
            assert changed["spec"]["outputs"][0]["values"][0]==1
            report["flows"].append("Interactive truth-table value updated and reverified")
            nav("Nhập hàm Bool")
            # Select expression input after table editing and restore a rich example.
            page.locator(".source-switch button").first.click()
            page.locator("#expression").fill("F(A,B,C,D) = Σm(0,1,2,5,6,7,8,9,10,14)")
            run();nav("Bảng chân lý")
            page.screenshot(path=str(SHOT/"truth-table.png"))
            nav("Bìa Karnaugh"); page.screenshot(path=str(SHOT/"karnaugh.png"))
            nav("Quine–McCluskey"); page.screenshot(path=str(SHOT/"qmc.png"))
            report["flows"].append("Truth table, Karnaugh, QMC visible")
            nav("Tối giản logic"); page.screenshot(path=str(SHOT/"minimization.png"))
            page.get_by_role("button",name="POS",exact=True).click(); r=run(); assert r["minimization"]["form"]=="POS"
            page.get_by_role("button",name="NAND Only",exact=True).click(); r=run(); assert r["circuit"]["library"]=="nand"
            report["flows"].append("POS + NAND mapping, verified")
            nav("Mạch logic"); page.wait_for_timeout(250)
            with page.expect_response(lambda r:'/api/simulate' in r.url,timeout=10000) as event:
                page.locator(".sim-switches button").first.click()
            sim=event.value.json()
            assert sim["outputs"]["F"]==r["spec"]["outputs"][0]["values"][8]
            page.wait_for_timeout(150);page.screenshot(path=str(SHOT/"circuit.png"))
            report["flows"].append("Circuit input toggled and actual API output checked")
            nav("Mã Verilog"); page.screenshot(path=str(SHOT/"verilog.png"))
            with page.expect_download(timeout=10000) as dl:
                page.get_by_role("button",name="Xuất tất cả (.ZIP)",exact=True).click()
            with zipfile.ZipFile(dl.value.path()) as z:
                assert {"behavioral.v","structural.v","testbench.v"}.issubset(z.namelist())
            report["flows"].append("Verilog ZIP download validated")
            nav("Kiểm chứng"); page.screenshot(path=str(SHOT/"verification.png"))
            nav("Thực nghiệm"); page.wait_for_timeout(500); page.screenshot(path=str(SHOT/"benchmark.png"))
            nav("Phòng thuật toán"); page.screenshot(path=str(SHOT/"algorithm-lab.png"))
            report["flows"].append("Circuit, Verilog, verification, benchmark and lab")
            nav("Bảng chân lý")
            page.locator(".truth-filter button").nth(1).click()
            assert page.locator(".truth-table tbody tr").count()==10
            nav("Bìa Karnaugh")
            page.locator(".group-list button").first.click()
            page.mouse.move(5,5)
            assert page.locator(".group-hover").count()>0
            nav("Quine–McCluskey")
            page.locator('[title="Bước tiếp"]').click()
            assert page.locator('[aria-label="Chọn bước"]').input_value()=="1"
            page.locator('[title="Trình chiếu"]').click()
            page.locator(".projector").wait_for()
            page.keyboard.press("ArrowRight")
            page.locator('[data-view="min"]').wait_for()
            page.keyboard.press("Escape")
            page.locator(".nav-item").first.wait_for()
            report["flows"].append("Filter, pin group, step forward and navigate presentation")
            # Multi-viewport light and dark captures from fresh state with default example
            for width,height in [(1920,1080),(1440,900),(1366,768),(1280,720),(768,1024),(390,844)]:
                v=browser.new_page(viewport={"width":width,"height":height},device_scale_factor=1)
                v.on("pageerror",lambda error:report["errors"].append(str(error)))
                v.goto(url,wait_until="networkidle",timeout=60000)
                v.wait_for_timeout(500);dismiss(v)
                for theme in ["light","dark"]:
                    if theme=="dark":
                        btn=v.get_by_role("button",name="Đổi giao diện",exact=True)
                        if btn.is_visible():btn.click()
                        else:v.evaluate("document.documentElement.dataset.theme='dark'")
                    v.wait_for_timeout(150)
                    over=v.evaluate("({client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,inner:window.innerWidth,body:document.body.scrollWidth,theme:document.documentElement.dataset.theme})")
                    name=f"overview-{width}x{height}-{theme}.png"
                    v.screenshot(path=str(SHOT/name))
                    report["viewports"].append({"size":f"{width}x{height}","theme":theme,"file":name,"metrics":over,"horizontal_overflow":over["scroll"]>over["client"]+2})
                v.close()
            from browser_p0 import check_lists
            check_lists(browser,url)
            report["flows"].append("Minterm/maxterm shortcut, autosave, manual save, JSON and legacy reload")
            from check_hazard import check_hazard, check_handles
            check_hazard(browser,url)
            check_handles(browser,url)
            report["flows"].append("v2 panel drag, keyboard, persistence and reset")
            report["flows"].append("Hazard 1 to 0 to 1, transport delay, scrub and settle")
            browser.close()
        report["status"]="pass" if not report["errors"] and not any(x["horizontal_overflow"] for x in report["viewports"]) else "review"
    except Exception as e:
        report["status"]="fail";report["errors"].append(repr(e))
        raise
    finally:
        process.terminate()
        try:process.wait(timeout=5)
        except subprocess.TimeoutExpired:process.kill()
        (ROOT/"docs"/"browser_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":
    main()
    if report["status"]!="pass":
        raise SystemExit(1)
