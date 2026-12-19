"""Aviso nativo al recargar en mitad de una partida (beforeunload); en el inicio y al final no hay aviso."""
import os
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def reload_dialogs(page):
    seen = []
    h = lambda d: (seen.append(d.type), d.dismiss())
    page.on('dialog', h)
    try:
        page.reload(timeout=2000)
    except Exception:
        pass
    page.remove_listener('dialog', h)
    return seen

with sync_playwright() as p:
    b = p.chromium.launch(); page = b.new_context(viewport={'width': 393, 'height': 851}).new_page(); errs = []
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto('file://' + ROOT + '/index.html?sim&lang=es')
    page.click('[data-a=new]')
    assert reload_dialogs(page) == [], 'sin partida no debe avisar'
    page.click('[data-a=new]'); page.click('[data-a=addp]'); page.click('[data-a=addp]'); page.click('[data-a=laps][data-v="1"]'); page.click('[data-a=start]')
    assert reload_dialogs(page) == ['beforeunload']                  # pantalla de relevo
    page.click('[data-a=go]')
    assert reload_dialogs(page) == ['beforeunload']                  # ronda
    assert 'Ronda 1 de 5' in page.inner_text('main:not([hidden])')   # sigue en la partida tras cancelar
    print('errors', errs); assert not errs
print('LEAVE OK')
