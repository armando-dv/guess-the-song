"""Resultados: marcador sobrio entre rondas, pantalla final con espera de 3 s, ajustar puntos de rondas anteriores, resumen final, jugadores desactivados y más vueltas."""
import os
import time
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'file://' + ROOT + '/index.html?sim&lang=es'
main = 'main:not([hidden])'
GAME = "JSON.parse(localStorage.getItem('adivina-partida-v1'))"
SET = "JSON.parse(localStorage.getItem('adivina-proto-v1'))"
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 393, 'height': 851}); errs = []
    page = ctx.new_page(); page.on('pageerror', lambda e: errs.append(str(e)))
    pick = lambda i, k, n=1: [page.click(f'{main} [data-a=pick][data-i="{i}"][data-k="{k}"]') for _ in range(n)]
    shot = lambda n, full=True: page.screenshot(path=f'/tmp/res_{n}.png', full_page=full)
    page.goto(URL); page.click('[data-a=new]')
    # Desactivar jugadores: se conserva el nombre, se recuerda y nunca quedan menos de 2 activos.
    page.click('[data-a=addp]'); page.fill('[data-name="3"]', 'Eva')
    page.click('[data-a=onoff][data-i="1"]')
    assert '6 rondas' in page.inner_text('#lapsNote'); shot('setup')
    page.click('[data-a=onoff][data-i="0"]')
    assert page.locator('[data-a=onoff]:disabled').count() == 2 and page.locator('[data-a=delp]:disabled').count() == 2
    page.click('[data-a=onoff][data-i="0"]')
    page.click('[data-a=laps][data-v="10"]'); assert '30 rondas' in page.inner_text('#lapsNote')
    page.click('[data-a=laps][data-v="1"]')
    page.click('[data-a=start]')
    assert page.evaluate(GAME)['names'] == ['Ana', 'Marta', 'Eva'] and page.evaluate(GAME)['rounds'] == 3
    assert page.locator('[data-a=edit]').count() == 0                      # aún no hay nada que ajustar
    # Ronda 1: Marta acierta el artista. El marcador entre rondas es sobrio y su botón sale al momento.
    page.click('[data-a=go]'); pick(1, 'a'); page.click('[data-a=confirm]')
    assert page.is_visible('[data-a=next]') and page.locator('.conf, .result, .fresh').count() == 0 and '+1' in page.inner_text(main); shot('board', False)
    # Ajustar desde el marcador: Marta también tenía el título, y Eva el año exacto.
    page.click('[data-a=edit]'); assert page.locator(main + ' [data-k=a]').count() == 2
    pick(1, 't'); pick(2, 'y', 2); shot('edit'); assert page.evaluate(GAME)['scores'] == [0, 2, 2]
    page.click('[data-a=editdone]')
    assert page.locator('.gain:not(.host)').all_inner_texts() == ['+2', '+2'] and page.is_visible('[data-a=next]')
    # Ajustar desde el relevo, y cerrar el juego con los ajustes abiertos: no se pierde nada.
    page.click('[data-a=next]'); page.click('[data-a=edit]'); pick(2, 'a'); page.close()
    page = ctx.new_page(); page.on('pageerror', lambda e: errs.append(str(e))); page.goto(URL)
    page.click('[data-a=resume]'); assert 'Ronda 2 de 3' in page.inner_text(main) and page.evaluate(GAME)['scores'] == [0, 2, 3]
    # Ronda 2 sin aciertos; en la 3 se vuelve dos rondas atrás desde el final.
    page.click('[data-a=go]'); page.click('[data-a=confirm]')
    page.click('[data-a=next]'); page.click('[data-a=go]'); pick(0, 'a'); pick(0, 'y'); page.click('[data-a=confirm]'); t0 = time.time()
    assert '¡Gana Eva!' in page.inner_text(main) and not page.is_visible('[data-a=rematch]')
    assert page.locator('.conf i').count() == 80; page.wait_for_timeout(1500); shot('end', False)
    page.wait_for_selector('[data-a=rematch]'); assert 2.5 < time.time() - t0 < 4.5, time.time() - t0
    rows = page.locator('.sum').all_inner_texts(); print(rows)
    assert len(rows) == 3 and 'Marta: artista, título +2' in rows[0] and 'Eva: artista, año exacto +3' in rows[0]
    assert 'No acertó nadie' in rows[1] and 'Ana: artista, año ±1 +2' in rows[2]
    page.click('.sum [data-a=edit][data-i="2"]'); page.click('[data-a=edit][data-i="1"]'); page.click('[data-a=edit][data-i="0"]')
    pick(1, 'y', 2); page.click('[data-a=editdone]')
    assert page.is_visible('[data-a=rematch]') and page.locator('.conf').count() == 0     # sin repetir la celebración
    assert '¡Gana Marta!' in page.inner_text(main) and 'año exacto +4' in page.locator('.sum').first.inner_text()
    # La revancha es con los mismos jugadores, y el desactivado sigue en la lista.
    page.click('[data-a=rematch]'); assert page.evaluate(GAME)['names'] == ['Ana', 'Marta', 'Eva'] and page.evaluate(GAME)['hist'] == []
    page.click('[data-a=go]'); page.click('[data-a=quit]'); page.click('[data-a=quit]')
    page.click('[data-a=restart]'); page.click('[data-a=restart]')
    st = page.evaluate(SET); assert st['names'] == ['Ana', 'Luis', 'Marta', 'Eva'] and st['off'] == [1], st
    page.reload(); page.click('[data-a=new]')
    assert page.get_attribute('[data-a=onoff][data-i="1"]', 'aria-checked') == 'false'
    page.click('[data-a=delp][data-i="0"]')                                # al borrar, el desactivado sigue siendo Luis
    assert page.get_attribute('[data-a=onoff][data-i="0"]', 'aria-checked') == 'false' and page.input_value('[data-name="0"]') == 'Luis'
    print('errors', errs); assert not errs
print('RESULTS OK')
