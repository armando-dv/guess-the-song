# Pruebas del juego
Necesitan Python y Playwright (`pip install playwright && playwright install chromium`).
Ejecutar desde la raíz del repositorio, una a una: `python3 tests/test_timer.py`, etc.
`test_catalog.py` no necesita Playwright: prueba el generador del catálogo sin red.
Las capturas de pantalla se guardan en /tmp. `test_repo.py` comprueba también la versión (VERSION) del juego.
`test_filters.py` sirve la página con un servidor local para probar los filtros con un songs.json de prueba.
`test_review.py` prueba la pantalla revisar.html (marcas, inicio, exportar/importar) y el segundo de inicio en el juego.
`test_marks.py` (sin Playwright) prueba import_marks.py y build_songs.py con marcas.
`test_yt_api.py` (sin red) prueba las reglas y la búsqueda de alternativas de yt_api.py con la API simulada.
`test_leave.py` prueba el aviso nativo al recargar en mitad de una partida.
`test_scroll.py` prueba que los botones de ajustes no hacen saltar la página arriba.
`test_resume.py` prueba que la partida en curso se guarda y se puede continuar o reiniciar.
`test_turns.py` prueba el modo «Por turnos» (adivina una sola persona por ronda), también al continuar o reiniciar la partida.
`test_results.py` prueba la pantalla de resultados, ajustar puntos, el resumen final y los jugadores desactivados.
