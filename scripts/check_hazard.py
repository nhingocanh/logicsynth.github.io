def check_hazard(browser,url):
    p=browser.new_page(viewport={'width':1440,'height':900})
    errors=[]
    p.on("pageerror",lambda e:errors.append(str(e)))
    p.set_default_timeout(8000)
    p.goto(url,wait_until='networkidle')
    p.locator('.nav-item').nth(1).click()
    p.locator('#expression').fill("F=AB+A'C")
    with p.expect_response(lambda r:r.url.endswith('/api/analyze')) as response:
        p.locator('.top-run').click()
    assert response.value.json()['verification']['status']=='pass'
    p.locator('.nav-item').nth(6).click()
    zoom=p.get_by_role('slider',name='Thu phóng sơ đồ')
    old=int(zoom.get_attribute('aria-valuenow'))
    zoom.press('ArrowRight')
    assert int(zoom.get_attribute('aria-valuenow'))==old+5
    zoom.dblclick()
    for i in [1,2,0,0]:
        with p.expect_response(lambda r:r.url.endswith('/api/simulate')) as event:
            p.locator('.sim-switches button').nth(i).click()
    assert event.value.json()['outputs']['F']==1
    panel=p.get_by_test_id('timing')
    panel.get_by_text('Hazard tĩnh 1',exact=False).wait_for()
    assert 'từ 3 đến 4' in panel.inner_text()
    slider=panel.get_by_role('slider')
    slider.fill("3.5")
    assert p.locator('.sim-outputs b').inner_text()=='0'
    assert panel.get_by_text('Bù · F',exact=True).locator('..').locator('text').last.text_content()=='1'
    panel.get_by_text('Về cuối').click()
    assert p.locator('.sim-outputs b').inner_text()=='1'
    assert not errors,errors
    p.close()


def check_handles(browser,url):
    page=browser.new_page(viewport={'width':1440,'height':900})
    page.set_default_timeout(8000)
    page.goto(url,wait_until='networkidle')
    page.locator('.nav-item').nth(1).click()
    for i,selector,default in [(0,'.sidebar',213),(1,'.inspector',256)]:
        handle=page.get_by_role('separator').nth(i)
        panel=page.locator(selector)
        box=handle.bounding_box()
        assert panel.bounding_box()['width']==default
        x,y=box['x']+5,box['y']+125
        page.mouse.move(x,y)
        page.mouse.down()
        page.mouse.move(x+(32 if i==0 else -32),y,steps=6)
        page.mouse.up()
        assert panel.bounding_box()['width']==default+32
        handle.press('ArrowRight' if i==0 else 'ArrowLeft')
        assert panel.bounding_box()['width']==default+40
        page.reload(wait_until='networkidle')
        page.locator('.nav-item').nth(1).click()
        assert panel.bounding_box()['width']==default+40
        handle.dblclick()
        assert panel.bounding_box()['width']==default
    page.get_by_text('Chi phí & độ trễ cổng',exact=True).click()
    field=page.get_by_label('NOT delay',exact=True)
    field.scroll_into_view_if_needed()
    box=field.bounding_box()
    x,y=box['x']+8,box['y']+box['height']/2
    page.mouse.move(x,y)
    page.mouse.down()
    page.mouse.move(x+30,y,steps=5)
    page.mouse.up()
    assert float(field.input_value())==1.5
    page.locator('input[type=file]').first.set_input_files(
        dict(name='test.pla',mimeType='text/plain',buffer=b'.i 2\n.o 1\n01|1\n10|1\n.e'))
    page.wait_for_function("JSON.parse(localStorage.getItem('logicsynth.project.v1')).source === 'table'")
    page.set_viewport_size({'width':390,'height':850})
    assert page.get_by_role('separator').count()==0
    page.close()
