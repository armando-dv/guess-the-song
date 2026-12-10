import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch()
    # navegador en inglés, sin guardado: arranca en inglés; el botón ES cambia y se recuerda
    ctx=b.new_context(locale='en-US', viewport={'width':393,'height':851}); page=ctx.new_page(); errs=[]
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto('file://' + ROOT + '/index.html?sim')
    assert page.evaluate('document.documentElement.lang')=='en'
    assert 'New game' in page.inner_text('#app') and 'Guess the Song' in page.title()
    page.click('[data-a=new]')
    assert page.input_value('[data-name="0"]')=='Alex', page.input_value('[data-name="0"]')
    page.click('[data-a=home]')
    page.click('[data-a=lang][data-v=es]')
    assert 'Nueva partida' in page.inner_text('#app') and page.evaluate('document.documentElement.lang')=='es'
    page.click('[data-a=new]'); assert page.input_value('[data-name="0"]')=='Ana'
    # nombre escrito por el usuario se respeta al cambiar de idioma
    page.fill('[data-name="0"]','Armando'); page.click('[data-a=home]'); page.click('[data-a=lang][data-v=en]')
    page.click('[data-a=new]'); assert page.input_value('[data-name="0"]')=='Armando'
    page.click('[data-a=start]'); page.click('[data-a=go]'); t=page.inner_text('#roundApp'); assert 'Round 1 of 10' in t and 'Host' in t, t
    assert 'Who got it right?' in page.inner_text('#roundApp')
    page.click('[data-a=confirm]'); assert 'Scoreboard' in page.inner_text('#app') and 'finished' in page.inner_text('#app')
    # se recuerda tras recargar
    page.reload(); assert 'New game' in page.inner_text('#app')
    page.screenshot(path='/tmp/shot_en.png')
    # ?lang=es manda sobre lo guardado
    page.goto('file://' + ROOT + '/index.html?sim&lang=es'); assert 'Nueva partida' in page.inner_text('#app')
    print('errors', errs); assert not errs; print('LANG OK')
