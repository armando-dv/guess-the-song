"""La partida en curso se guarda en localStorage: al volver a abrir el juego se puede continuar o reiniciar."""
import os
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'file://' + ROOT + '/index.html?sim&lang=es'
main = 'main:not([hidden])'
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 393, 'height': 851}); errs = []
    page = ctx.new_page(); page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(URL)
    assert page.locator('[data-a=resume]').count() == 0                 # sin partida guardada
    page.click('[data-a=new]'); page.click('[data-a=addp]'); page.click('[data-a=addp]'); page.click('[data-a=laps][data-v="1"]'); page.click('[data-a=start]'); page.click('[data-a=go]')
    page.click('[data-a=pick][data-i="1"][data-k="a"]'); page.click('[data-a=pick][data-i="1"][data-k="t"]')
    page.click('[data-a=confirm]')                                       # Luis +2 -> marcador
    page.click('[data-a=next]'); page.click('[data-a=go]')               # ronda 2 a medias
    song2 = page.evaluate("(d => d.order[d.ptr].id)(JSON.parse(localStorage.getItem('adivina-partida-v1')))")
    page.close()                                                         # se cierra el juego sin avisar
    page = ctx.new_page(); page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(URL)
    home = page.inner_text(main); print(home.replace('\n', ' | '))
    assert 'Partida guardada: ronda 2 de 5' in home
    page.click('[data-a=resume]')
    assert 'Ronda 2 de 5' in page.inner_text(main) and page.locator('[data-a=go]').count() == 1
    page.click('[data-a=go]')
    assert page.evaluate("(d => d.order[d.ptr].id)(JSON.parse(localStorage.getItem('adivina-partida-v1')))") == song2 and page.evaluate("JSON.parse(localStorage.getItem('adivina-partida-v1')).scores")[1] == 2
    # Reiniciar: hace falta tocar dos veces; empieza de cero con los mismos jugadores.
    page.click('[data-a=quit]'); page.click('[data-a=quit]')
    page.click('[data-a=restart]'); assert 'Otra vez' in page.inner_text('[data-a=restart]')
    page.click('[data-a=restart]')
    assert 'Ronda 1 de 5' in page.inner_text(main) and page.evaluate("JSON.parse(localStorage.getItem('adivina-partida-v1')).scores") == [0, 0, 0, 0, 0]
    # Al terminar la partida, ya no se ofrece continuarla.
    page.click('[data-a=go]')
    for r in range(5):
        page.click('[data-a=confirm]')
        if r < 4: page.click('[data-a=next]'); page.click('[data-a=go]')
    assert 'fin de la partida' in page.inner_text(main).lower()
    page.reload(); assert page.locator('[data-a=resume]').count() == 0
    print('errors', errs); assert not errs
print('RESUME OK')
