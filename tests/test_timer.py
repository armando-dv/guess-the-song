import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={'width':393,'height':851}); page=ctx.new_page(); errs=[]
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.clock.install()
    page.goto('file://' + ROOT + '/index.html?sim&lang=es')
    page.click('[data-a=new]'); page.click('[data-a=start]')
    # pantalla de traspaso: nombre del anfitrión, sin vídeo ni reproductor todavía
    t=page.inner_text('#app'); assert 'Ana' in t and 'no miréis' in t and 'Soy Ana' in t, t
    assert page.locator('#stage').count()==0, 'el vídeo no debe existir antes del traspaso'
    page.click('[data-a=go]')
    assert 'Anfitrión: Ana' in page.inner_text('#hostcard')
    assert page.locator('#timer .timer.t-idle').count()==1
    page.click('[data-a=toggle]')                         # empieza a sonar -> empieza el tiempo
    page.clock.run_for(1000); assert '29' in page.inner_text('#timer') or '30' in page.inner_text('#timer')
    page.clock.run_for(20000); assert page.locator('#timer .timer.t-warn').count()==1, page.inner_html('#timer')
    page.clock.run_for(5000); assert page.locator('#timer .timer.t-danger').count()==1
    page.clock.run_for(6000)
    assert page.locator('#timer .timer.t-over').count()==1 and 'Se acabó' in page.inner_text('#timer')
    assert 'Pausar' in page.inner_text('#controls'), 'la canción debe seguir sonando'
    pass
    page.click('[data-a=confirm]')
    assert 'pantalla para todo el grupo' in page.inner_text('#app').lower()
    page.click('[data-a=next]'); assert 'Luis' in page.inner_text('#app') and 'Soy Luis' in page.inner_text('#app')
    page.click('[data-a=go]'); assert 'Anfitrión: Luis' in page.inner_text('#hostcard') and page.locator('#timer .timer.t-idle').count()==1
    print('errors',errs); assert not errs; print('TIMER OK')
