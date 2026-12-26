import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import re
from playwright.sync_api import sync_playwright

errors = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 393, 'height': 851}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on('console', lambda m: errors.append(('console', m.type, m.text)) if m.type in ('error', 'warning') else None)
    page.on('pageerror', lambda e: errors.append(('pageerror', str(e))))
    page.goto('file://' + ROOT + '/index.html?sim&lang=es')
    page.screenshot(path='/tmp/shot_home.png')
    page.click('[data-a=new]')
    assert 'v0.24' in page.inner_text('#ver')
    assert 'Experto' not in page.inner_text('main:not([hidden])') and 'Reproductor' not in page.inner_text('main:not([hidden])')
    page.click('[data-a=addp]'); page.click('[data-a=addp]'); page.click('[data-a=laps][data-v="1"]')
    page.screenshot(path='/tmp/shot_setup.png', full_page=True)
    page.click('[data-a=start]'); page.click('[data-a=go]')
    assert 'Ronda 1 de 5' in page.inner_text('main:not([hidden])'), page.inner_text('main:not([hidden])')
    host = page.inner_text('#hostcard')
    print('host r1:', host)
    page.click('[data-a=toggle]')
    assert 'Pausar' in page.inner_text('#controls')
    page.screenshot(path='/tmp/shot_round.png', full_page=True)
    page.click('[data-a=toggle]')
    pass
    # picks: Luis (idx1): a, t, y x2 (exacto) = 4; Marta (idx2): a, y x1 (+-1) = 2
    def pick(i, k, n=1):
        for _ in range(n):
            page.click(f'[data-a=pick][data-i="{i}"][data-k="{k}"]')
    pick(1, 'a'); pick(1, 't'); pick(1, 'y', 2)
    pick(2, 'a'); pick(2, 'y', 1)
    assert page.locator('[data-a=pick][data-i="0"]').count() == 0, 'host must not be scored'
    page.screenshot(path='/tmp/shot_reveal.png', full_page=True)
    page.click('[data-a=confirm]')
    board = page.inner_text('main:not([hidden])')
    print(board.replace('\n', ' | '))
    assert '+4' in board and '+2' in board and 'anfitrión' in board
    page.screenshot(path='/tmp/shot_board.png', full_page=True)
    page.click('[data-a=next]'); page.click('[data-a=go]')
    assert 'Ronda 2 de 5' in page.inner_text('main:not([hidden])')
    assert page.inner_text('#hostcard') != host, 'host must rotate'
    # cambiar canción y descartar
    t1 = page.inner_text('.sim-title')
    page.click('[data-a=skip]')
    t2 = page.inner_text('.sim-title')
    assert t1 != t2, 'skip must change the song'
    page.click('[data-a=broken]')
    # terminar las rondas restantes
    for r in range(2, 6):
        pass
        page.click('[data-a=confirm]')
        if r < 5:
            page.click('[data-a=next]'); page.click('[data-a=go]')
    end = page.inner_text('main:not([hidden])')
    print(end.replace('\n', ' | ')[:200])
    assert 'fin de la partida' in end.lower()
    page.screenshot(path='/tmp/shot_end.png', full_page=True)
    # año: 0 -> ±1 -> exacto -> 0
    page.click('[data-a=home]'); page.click('[data-a=new]'); page.click('[data-a=start]'); page.click('[data-a=go]')
    pass
    for t in ['Año ±1', 'Año exacto', 'Año']:
        page.click('[data-a=pick][data-i="1"][data-k="y"]')
        assert t in page.inner_text('#below'), t
    # sin ?sim: YouTube sin red debe avisar y ofrecer reintentar
    page2 = ctx.new_page()
    page2.goto('file://' + ROOT + '/index.html?lang=es')
    page2.click('[data-a=new]'); page2.click('[data-a=start]'); page2.click('[data-a=go]')
    page2.wait_for_timeout(11500)
    assert 'No se ha podido cargar YouTube' in page2.inner_text('#err')
    assert page2.locator('[data-a=retry]').count() == 1
    b.close()
print('ERRORS:', errors)
print('TEST OK')
