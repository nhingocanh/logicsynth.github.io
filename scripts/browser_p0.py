"""Run on the real FastAPI app and production bundle. Called by browser_qa.py."""
import json


def check_lists(browser,url):
    p=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
    p.set_default_timeout(10000)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.goto(url,wait_until='networkidle')
    key='logicsynth.project.v1'
    def submit(action):
        with p.expect_response(lambda r:r.url.endswith('/api/analyze')) as event:
            action()
        r=event.value
        assert r.ok,r.text()
        assert r.json()['verification']['status']=='pass'
        return r.request.post_data_json,r.json()['spec']
    def nav():
        p.locator('.nav-item').nth(1).click()
    for mode,name,expected in [(2,'minterms',[0,1,'X',0]),(3,'maxterms',[1,0,'X',1])]:
        nav()
        p.locator('.source-switch button').nth(mode).click()
        fields=p.locator('.list-inputs input')
        for i,value in enumerate(['B,A','1','2']):
            fields.nth(i).fill(value)
        hot=submit(lambda:p.keyboard.press('Control+Enter'))
        assert hot[0]['variables']==['B','A'] and hot[0]['outputs'][0][name]==[1],hot
        assert hot[1]['outputs'][0]['values']==expected,hot
        assert submit(p.locator('.top-run').click)==hot
        assert submit(p.reload)==hot
        nav()
        assert [fields.nth(i).input_value() for i in range(3)]==['B,A','1','2']
        fields.nth(1).fill('')
        fields.nth(2).fill('0')
        for save in [lambda:p.keyboard.press('Control+s'),p.locator('[title="Lưu dự án"]').click]:
            p.evaluate('k=>localStorage.removeItem(k)',key)
            save()
            assert p.evaluate('k=>JSON.parse(localStorage.getItem(k)).inputList',key)==''
        empty=submit(p.reload)
        assert empty[0]['outputs'][0][name]==[] and empty[0]['outputs'][0]['dont_care']==[0]
        with p.expect_download() as dl:
            p.locator('[title="Xuất dự án"]').click()
        exported=json.loads(dl.value.path().read_text())
        assert exported['source']==name and exported['inputList']==''
        exported['inputList']='1'
        exported['dc']='2'
        imported=submit(lambda:p.locator('input[type=file]').first.set_input_files(
            {'name':'test.json','mimeType':'application/json','buffer':json.dumps(exported).encode()}))
        assert imported==hot
        legacy={'source':name,'specEdit':hot[1],'expr':'Y=C'}
        p.evaluate('([k,v])=>localStorage.setItem(k,JSON.stringify(v))',[key,legacy])
        assert submit(p.reload)==hot
    assert not errors,errors
    p.close()
