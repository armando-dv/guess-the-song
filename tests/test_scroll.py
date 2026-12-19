"""En la pantalla de configurar la partida, tocar un botón no hace saltar la página arriba; cambiar de pantalla sí."""
import os
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with sync_playwright() as p:
    b = p.chromium.launch(); page = b.new_context(viewport={'width': 393, 'height': 500}, is_mobile=True, has_touch=True).new_page(); errs = []
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto('file://' + ROOT + '/index.html?sim&lang=es')
    page.click('[data-a=new]')
    for _ in range(4): page.click('[data-a=addp]')                   # más jugadores: la página se alarga
    btn = page.locator('[data-a=rounds]').last
    btn.scroll_into_view_if_needed(); y0 = page.evaluate('scrollY'); assert y0 > 0, y0
    btn.click(); y1 = page.evaluate('scrollY')
    print('scroll', y0, y1); assert abs(y1 - y0) < 5, (y0, y1)
    page.click('[data-a=start]'); assert page.evaluate('scrollY') == 0   # pantalla nueva: arriba
    print('errors', errs); assert not errs
print('SCROLL OK')
