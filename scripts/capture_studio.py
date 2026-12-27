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

            folder=ROOT/'docs'/'review'
            folder.mkdir(exist_ok=True)
            def snap(name):
                page.wait_for_timeout(340)
                page.screenshot(path=str(folder/(name+'.png')))
            page.locator('.toast button').first.click(timeout=3000) if page.locator('.toast button').count() else None
            page.locator('.nav-home').click();snap('home')
            for i,name in enumerate('overview input table map qmc min circuit verilog verify bench lab'.split()):
                page.locator('.nav-item').nth(i).click();snap(name)
            page.locator('.nav-item').nth(4).click()
            page.locator('[title="Trình chiếu"]').first.click();snap('present')
            browser.close()
            assert not report["errors"], report
    finally: process.terminate()
main()
