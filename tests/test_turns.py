"""Modo «Por turnos»: en cada ronda adivina una sola persona, sin anfitrión; todos adivinan las mismas veces y se comparan los puntos."""
import json
import os
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'file://' + ROOT + '/index.html?sim'
main = 'main:not([hidden])'
GAME = "JSON.parse(localStorage.getItem('adivina-partida-v1'))"

def play(page, rounds, n, start=0):
    """Juega las rondas; quien adivina acierta el artista (+1) y, si es el jugador 1, también el año exacto (+2)."""
    guessed = []
    for r in range(start, rounds):
        page.click('[data-a=go]')
        ids = page.eval_on_selector_all('[data-k=a]', 'e => e.map(x => Number(x.dataset.i))')
        assert ids == [r % n], (r, ids)                          # una sola fila: la de quien adivina
        g = ids[0]; guessed.append(g)
        page.click(f'[data-i="{g}"][data-k=a]')
        if g == 1: page.click(f'[data-i="{g}"][data-k=y]'); page.click(f'[data-i="{g}"][data-k=y]')
        page.click('[data-a=confirm]')
        if r < rounds - 1:
            assert page.locator('.gain:not(.host)').count() == 1 and page.locator('.gain.host').count() == 0
            page.click('[data-a=next]')
    return guessed

with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    ctx = b.new_context(viewport={'width': 393, 'height': 851})
    page = ctx.new_page(); page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(URL + '&lang=es'); page.click('[data-a=new]')
    assert page.get_attribute('[data-a=mode][data-v=all]', 'aria-pressed') == 'true'     # el modo de siempre, por defecto
    page.click('[data-a=mode][data-v=turns]')
    assert 'cada jugador adivina 2 veces' in page.inner_text('#lapsNote')
    page.screenshot(path='/tmp/turns_setup.png')
    page.reload(); page.click('[data-a=new]')
    assert page.get_attribute('[data-a=mode][data-v=turns]', 'aria-pressed') == 'true'   # se recuerda el ajuste
    page.click('[data-a=start]')
    assert 'Ana no mira la pantalla' in page.inner_text(main) and 'nfitri' not in page.inner_text(main); page.screenshot(path='/tmp/turns_handoff.png')
    page.click('[data-a=go]')
    assert 'Adivina: Ana' in page.inner_text('#hostcard') and 'nfitri' not in page.inner_text('#hostcard') and '¿Qué ha acertado Ana?' in page.inner_text('#below')
    page.screenshot(path='/tmp/turns_round.png', full_page=True)
    # Se cierra a media ronda y se continúa en el mismo modo, aunque el ajuste haya cambiado después.
    page.click('[data-a=quit]'); page.click('[data-a=quit]')
    page.click('[data-a=new]'); page.click('[data-a=mode][data-v=all]'); page.close()
    page = ctx.new_page(); page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(URL + '&lang=es'); assert 'Por turnos' in page.inner_text(main)
    page.click('[data-a=resume]')
    guessed = play(page, 6, 3)
    assert sorted(guessed) == [0, 0, 1, 1, 2, 2], guessed
    end = page.inner_text(main); print(end.replace('\n', ' | ')); page.screenshot(path='/tmp/turns_end.png')
    assert '¡Gana Luis!' in end and page.eval_on_selector_all('.rank .sc', 'e => e.map(x => x.textContent)') == ['6', '2', '2']
    # Reiniciar una partida por turnos conserva el modo.
    page.click('[data-a=home]'); page.click('[data-a=new]'); page.click('[data-a=mode][data-v=turns]'); page.click('[data-a=start]')
    page.click('[data-a=go]'); page.click('[data-a=quit]'); page.click('[data-a=quit]')
    page.click('[data-a=new]'); page.click('[data-a=mode][data-v=all]'); page.click('[data-a=home]')
    page.click('[data-a=restart]'); page.click('[data-a=restart]')
    assert page.evaluate(GAME)['mode'] == 'turns'
    # Una partida guardada por una versión anterior (sin modo) sigue como siempre: adivinan todos menos el anfitrión.
    old = page.evaluate(GAME); old.pop('mode'); old.pop('hist'); old.pop('first')
    page.click('[data-a=go]'); page.click('[data-a=quit]'); page.click('[data-a=quit]')
    page.evaluate("d => localStorage.setItem('adivina-partida-v1', d)", json.dumps(old))
    page.reload(); page.click('[data-a=resume]'); page.click('[data-a=go]')
    assert page.locator('[data-k=a]').count() == 2 and page.locator('.guesser').count() == 0
    # Una partida por turnos de la 0.23 (empezaba adivinando el segundo jugador) continúa por quien tocaba.
    page.click('[data-a=quit]'); page.click('[data-a=quit]')
    page.evaluate("d => localStorage.setItem('adivina-partida-v1', d)", json.dumps(dict(old, mode='turns', round=1)))
    page.reload(); page.click('[data-a=resume]'); assert 'Marta no mira' in page.inner_text(main)
    # Inglés, con 2 y 8 jugadores.
    for n in (2, 8):
        c = b.new_context(viewport={'width': 360, 'height': 740}); page = c.new_page(); page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(URL + '&lang=en'); page.click('[data-a=new]')
        if n == 2: page.click('[data-a=delp][data-i="2"]')
        else:
            for _ in range(5): page.click('[data-a=addp]')
        page.click('[data-a=mode][data-v=turns]'); page.click('[data-a=laps][data-v="1"]'); page.click('[data-a=start]')
        assert "Alex doesn't look" in page.inner_text(main)
        assert sorted(play(page, n, n)) == list(range(n))
        assert 'Sam wins!' in page.inner_text(main)
    print('errors', errs); assert not errs
print('TURNS OK')
