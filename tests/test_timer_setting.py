import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={'width':393,'height':851}); page=ctx.new_page(); errs=[]
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.clock.install()
    page.goto('file://' + ROOT + '/index.html?sim&lang=es')
    page.click('[data-a=new]')
    s=page.inner_text('#app'); assert 'Tiempo para responder' in s and '15 s' in s and 'Sin límite' in s, s
    assert page.locator('[data-a=timer][data-v="30"][aria-pressed=true]').count()==1, 'por defecto 30 s'
    # 15 s
    page.click('[data-a=timer][data-v="15"]')
    assert page.locator('[data-a=timer][data-v="15"][aria-pressed=true]').count()==1
    page.click('[data-a=start]'); page.click('[data-a=go]'); page.click('[data-a=toggle]')
    page.clock.run_for(1000); assert '14' in page.inner_text('#timer') or '15' in page.inner_text('#timer')
    page.clock.run_for(15000)
    assert page.locator('#timer .timer.t-over').count()==1, page.inner_html('#timer')
    assert 'Pausar' in page.inner_text('#controls')
    # se recuerda tras recargar
    page.reload(); page.click('[data-a=new]')
    assert page.locator('[data-a=timer][data-v="15"][aria-pressed=true]').count()==1, 'no se guardó'
    # sin límite
    page.click('[data-a=timer][data-v="0"]')
    page.click('[data-a=start]'); page.click('[data-a=go]'); page.click('[data-a=toggle]')
    page.clock.run_for(120000)
    assert page.inner_html('#timer').strip()=='' , page.inner_html('#timer')
    assert 'Pausar' in page.inner_text('#controls')
    page.click('[data-a=confirm]'); assert 'pantalla para todo el grupo' in page.inner_text('#app').lower()
    print('errors',errs); assert not errs; print('TIMER SETTING OK')
