"""Filtros del catálogo (década, género, idioma) y contador de canciones en la pantalla de partida.
Sirve la página por http (para que cargue songs.json) con un catálogo de prueba."""
import functools
import http.server
import json
import os
import threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = ['pop', 'rock', 'hiphop', 'dance', 'latino', 'soul', 'indie']
songs = []
for i in range(140):   # 20 por década (60s..2020s); 2000s y 2010s en inglés, 80s en español
    y = 1960 + (i // 20) * 10 + i % 10
    lang = 'es' if 1980 <= y < 1990 else 'en' if y >= 2000 else ['en', 'es'][i % 2]
    songs.append({'id': f'vid{i:08d}', 'a': f'Artista {i}', 't': f'Tema {i}', 'y': y, 'g': [GEN[i % 7]], 'l': lang})
CAT = json.dumps({'songs': songs})

srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/index.html?sim&lang=es'

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_context(viewport={'width': 393, 'height': 851}).new_page()
    errs = []
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.route('**/songs.json', lambda r: r.fulfill(content_type='application/json', body=CAT))
    page.goto(URL)
    page.wait_for_function("document.body.innerText.includes('generado automáticamente')")
    page.click('[data-a=new]')
    count = lambda: page.inner_text('#songcount')
    assert '140 canciones' in count(), count()
    # la cifra de cada chip es lo que quedaría al elegirlo
    assert page.inner_text('[data-a=filt][data-k=dec][data-v="1980"] small') == '20'
    page.click('[data-a=filt][data-k=dec][data-v="1980"]')
    assert '20 canciones' not in count() and 'Muy pocas' in count(), count()
    assert page.is_disabled('[data-a=start]')
    page.click('[data-a=filt][data-k=dec][data-v="1990"]')
    assert '40 canciones' in count(), count()
    assert not page.is_disabled('[data-a=start]')
    # con los 80 y los 90 no hay ninguna canción en portugués: chip desactivado
    assert page.is_disabled('[data-a=filt][data-k=lang][data-v=pt]')
    page.click('[data-a=filt][data-k=lang][data-v=es]')
    assert '30 canciones' in count(), count()   # 20 de los 80 + 10 de los 90
    page.screenshot(path='/tmp/shot_filters.png', full_page=True)
    # se guardan al recargar
    page.reload(); page.wait_for_function("document.body.innerText.includes('generado automáticamente')")
    page.click('[data-a=new]')
    assert '30 canciones' in count(), count()
    # la partida solo usa canciones de los filtros
    page.click('[data-a=start]'); page.click('[data-a=go]')
    for _ in range(8):
        title = page.inner_text('.sim-title')
        n = int(title.split('Artista ')[1].split(' ')[0])
        s = songs[n]
        assert 1980 <= s['y'] < 2000 and s['l'] == 'es', s
        page.click('[data-a=skip]')
    # "Todas" quita el filtro de la década
    page.click('[data-a=quit]'); page.click('[data-a=quit]'); page.click('[data-a=new]')
    page.click('[data-a=fall][data-k=dec]')
    assert '50 canciones' in count(), count()   # todas las décadas, solo español
    assert page.get_attribute('[data-a=fall][data-k=dec]', 'aria-pressed') == 'true'
    print('errors', errs)
    assert not errs
srv.shutdown()
print('FILTERS OK')
