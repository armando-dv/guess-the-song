"""Pantalla privada revisar.html: marcas que sobreviven a cerrar y abrir, que se sobrescriben al volver a marcar,
segundo de inicio, exportar e importar. Y el juego usa el segundo de inicio ("s" en songs.json).
Sirve la página por http con un catálogo de prueba y un YouTube falso."""
import functools
import http.server
import json
import os
import threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
songs = [{'id': f'vid{i:08d}', 'a': f'Artista {i}', 't': f'Tema {i}', 'y': 1960 + i, 'g': ['pop'], 'l': 'es'} for i in range(6)]
songs[0]['s'] = 42
CAT = json.dumps({'songs': songs})
DUDAS = 'yt_id,artist,title,year,motivo,video_title,channel,dur\nvid00000004,Artista 4,Tema 4,1964,directo,Tema 4 (Live),x,200\n'
CANDS = 'yt_id,cand_id,puntos,cand_title,cand_channel,cand_dur\nvid00000004,candAAAAAAA,13,Tema 4,Artista 4 - Topic,201\n'
CH = json.dumps({'vid00000000': ['ok', 'Artista 0 - Topic'], 'vid00000001': ['ok', 'Artista1VEVO'], 'vid00000002': ['ok', 'subidas_random']})
MOCK = """
window.__yt = {cues:[], loads:[], seeks:[], t: 0};
window.YT = {Player: function(id, opts){
  var el=document.getElementById(id); var f=document.createElement('iframe'); f.id='fakeframe'; el.replaceWith(f);
  this.cueVideoById=function(v){__yt.cues.push(v)}; this.loadVideoById=function(v){__yt.loads.push(v)};
  this.seekTo=function(s){__yt.seeks.push(s)}; this.playVideo=function(){}; this.pauseVideo=function(){};
  this.mute=function(){}; this.unMute=function(){}; this.getPlayerState=function(){return -1};
  this.getCurrentTime=function(){return __yt.t}; this.destroy=function(){f.remove()};
  __yt.vars=opts.playerVars; setTimeout(function(){opts.events.onReady({})},30);
}};
setTimeout(function(){window.onYouTubeIframeAPIReady && window.onYouTubeIframeAPIReady()},10);
"""
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_address[1]}/'

def prep(page, errs):
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.route('**/songs.json', lambda r: r.fulfill(content_type='application/json', body=CAT))
    page.route('**/yt_oembed.json', lambda r: r.fulfill(content_type='application/json', body=CH))
    page.route('**/yt_dudas.csv', lambda r: r.fulfill(content_type='text/csv', body=DUDAS))
    page.route('**/yt_candidatos.csv', lambda r: r.fulfill(content_type='text/csv', body=CANDS))
    page.route('**/iframe_api', lambda r: r.fulfill(content_type='application/javascript', body=MOCK))

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 393, 'height': 851}, accept_downloads=True)
    page = ctx.new_page(); errs = []
    prep(page, errs)
    page.goto(BASE + 'revisar.html')
    page.wait_for_function("document.querySelector('#count').textContent.includes('/ 6')")
    page.wait_for_timeout(150)
    # "Dudosas primero": la que marcó la API va la primera, con su alternativa; luego el canal desconocido.
    first = page.inner_text('#info'); assert 'Tema 4' in first and 'Dudosa: directo' in first, first
    assert 'Artista 4 - Topic' in page.inner_text('#cands')
    page.click('[data-a=useCand][data-i="0"]')
    assert 'Usando otro vídeo' in page.inner_text('#info') and 'En uso' in page.inner_text('#cands')
    page.wait_for_timeout(100)
    assert page.evaluate('__yt.cues')[-1]['videoId'] == 'candAAAAAAA', page.evaluate('__yt.cues')
    page.click('[data-a=next]')
    first = page.inner_text('#info'); assert 'subidas_random' in first, first
    page.fill('#anio', '1971'); page.press('#anio', 'Tab')
    page.click('[data-a=mark][data-v=cambiar]')                     # marca y pasa a la siguiente
    assert '3 / 6' in page.inner_text('#count')
    page.evaluate('__yt.t = 17.6'); page.click('[data-a=start]')   # Empieza aquí
    assert 'Inicio 0:17' in page.inner_text('#info'), page.inner_text('#info')
    page.fill('#nota', 'intro larga'); page.click('[data-a=mark][data-v=ok]')
    page.click('[data-a=prev]'); page.click('[data-a=prev]')
    assert 'Buscar otro vídeo' in page.inner_text('#info')
    page.click('[data-a=mark][data-v=excluir]')                     # cambio de opinión: sobrescribe
    marks = page.evaluate("JSON.parse(localStorage.getItem('revisar.marcas.v1'))")
    assert marks['vid00000002']['accion'] == 'excluir' and marks['vid00000002']['anio'] == '1971' and len(marks) == 3, marks
    # Cerrar y volver a abrir: las marcas y la posición siguen.
    page.close(); page = ctx.new_page(); prep(page, errs)
    page.goto(BASE + 'revisar.html')
    page.wait_for_function("document.querySelector('#count').textContent.includes('/ 6')")
    assert '3 / 6' in page.inner_text('#count'), page.inner_text('#count')
    assert 'Marcadas: 3 de 6' in page.inner_text('#summary')
    page.wait_for_timeout(150)
    assert {'videoId': 'vid00000003', 'startSeconds': 17} in page.evaluate('__yt.cues'), page.evaluate('__yt.cues')
    # Exportar.
    with page.expect_download() as d:
        page.click('[data-a=export]')
    csv_text = open(d.value.path(), encoding='utf-8').read()
    print(csv_text)
    lines = csv_text.strip().split('\n')
    assert lines[0] == 'yt_id,accion,inicio,nuevo_id,anio,nota,artist,title,year,marcado' and len(lines) == 4
    assert lines[1].startswith('vid00000002,excluir,,,1971,') and lines[2].startswith('vid00000003,ok,17,,,intro larga,')
    assert lines[3].startswith('vid00000004,ok,0,candAAAAAAA,,'), lines[3]
    # Filtro "Sin revisar" y borrar todo + importar.
    page.select_option('#show', 'pendientes'); assert '/ 3' in page.inner_text('#count')
    page.evaluate("localStorage.removeItem('revisar.marcas.v1')"); page.reload()
    page.wait_for_function("document.querySelector('#count').textContent.includes('/ 6')")
    page.set_input_files('#file', d.value.path()); page.wait_for_timeout(200)
    assert 'Marcadas: 3 de 6' in page.inner_text('#summary'), page.inner_text('#summary')
    page.screenshot(path='/tmp/shot_revisar.png', full_page=True)

    # El juego empieza la canción en su segundo de inicio.
    g = ctx.new_page(); prep(g, errs)
    one = json.dumps({'songs': [dict(songs[0], id=f'vid{i:08d}', t=f'T{i}') for i in range(40)]})
    g.route('**/songs.json', lambda r: r.fulfill(content_type='application/json', body=one))
    g.goto(BASE + 'index.html?lang=es'); g.wait_for_timeout(300)
    g.click('[data-a=new]'); g.click('[data-a=start]'); g.click('[data-a=go]'); g.wait_for_timeout(300)
    yt = g.evaluate('__yt'); print('game', yt)
    assert yt['vars'].get('start') == 42 and yt['loads'][0]['startSeconds'] == 42, yt
    print('errors', errs); assert not errs
print('REVIEW OK')

# Aviso al recargar: el navegador muestra su diálogo nativo (beforeunload) y la nota escrita se guarda.
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(); page = ctx.new_page(); errs = []
    prep(page, errs)
    page.goto(BASE + 'revisar.html')
    page.wait_for_function("document.querySelector('#count').textContent.includes('/ 6')")
    page.click('#nota'); page.keyboard.type('sin guardar')        # sin salir del campo
    seen = []
    page.on('dialog', lambda d: (seen.append(d.type), d.dismiss()))
    try:
        page.reload(timeout=2000)
    except Exception:
        pass
    assert seen == ['beforeunload'], seen
    marks = page.evaluate("JSON.parse(localStorage.getItem('revisar.marcas.v1'))")
    assert any(m.get('nota') == 'sin guardar' for m in marks.values()), marks
    assert not errs, errs
print('BEFOREUNLOAD OK')
