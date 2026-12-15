# Generador de catálogo

No necesita IA, claves ni cuentas. Todo se repite con GitHub Actions (flujo "Catálogo de canciones",
unos 15-30 minutos; se lanza a mano o cambiando `trigger.txt`).

1. `wikidata_fetch.py`: consulta Wikidata (CC0) por periodos y guarda `wikidata/songs_wd.csv` (canciones,
   singles y obras musicales con fecha, intérprete y 4 o más Wikipedias) y `wikidata/artists_wd.csv`
   (género y país de cada intérprete).
2. `select_songs.py`: elige las 215 canciones más famosas de cada década (60s a 2020s) más 50 latinas,
   comprueba los vídeos con YouTube oEmbed (caché en `cache/yt_oembed.json`) y escribe `out/catalog.csv`
   y `out/report.md` (con las menos famosas de cada década, para revisarlas).
3. `build_songs.py`: aplica las correcciones a mano de `overrides.csv` (yt_id, accion = incluir/excluir/cambiar/ok,
   year, genres, lang, inicio, nota) y escribe `songs.json` en la raíz, que es lo que carga el juego. Lo marcado
   «cambiar» sale del juego y se apunta en `out/cambiar.csv` (hay que buscarle otro vídeo). `inicio` es el
   segundo en el que empieza a sonar la canción (campo `s` de songs.json).
4. `check_links.py` (flujo "Comprobar enlaces de vídeo", cada lunes a las 6:00 UTC o a mano): pregunta
   a oEmbed por cada vídeo de `songs.json`, apunta los caídos en `out/caidos.csv`, regenera `songs.json`
   sin ellos y deja el informe en `out/enlaces.md`. Para quitar la comprobación semanal, borrar el bloque
   `schedule` de `.github/workflows/links.yml`.

## Revisión a mano de los vídeos
1. Abrir `revisar.html` (https://armando-dv.github.io/guess-the-song/revisar.html; no se enlaza desde el juego).
   Por cada vídeo: «Bien», «Buscar otro vídeo» o «Quitar canción», y «Empieza aquí» para guardar el segundo
   de inicio. Las marcas se guardan en el navegador (localStorage) y la última marca de cada vídeo sustituye
   a la anterior. «Dudosas primero» pone delante los canales que no son «- Topic», Vevo ni del artista.
2. «Exportar marcas» descarga un CSV (yt_id, accion, inicio, nota, artist, title, year, marcado).
3. `python3 catalog/import_marks.py marcas.csv` lo pasa a `catalog/overrides.csv` (sobrescribe accion, inicio
   y nota de esos vídeos) y `cd catalog && python3 build_songs.py out/catalog.csv ../songs.json` regenera el juego.

## Reglas decididas
- Fama: número de Wikipedias con artículo sobre la canción. Las de Eurovisión cuentan un tercio.
- Año: primera publicación de la canción (la fecha más antigua en Wikidata). En la medición del
  10-12-2026 acertó el año exacto en el 90 % de la lista de referencia.
- Vídeo: el de Wikidata y, si falta o no se puede incrustar, el de Kaggle "Spotify and YouTube"
  (`kaggle_ids.csv`, licencia CC0, solo nombres e ids; se genera con `extract_seed.py`).
- Cuatro familias de género: pop, rock (con indie), hiphop (hip hop, R&B y soul) y dance. Latino no es
  familia: cada canción latina va a su género (o a pop). Tablas en `common.py`.
- Fuera: reggaeton, K-pop, Bollywood, etc., y canciones en japonés, coreano o hindi.
- Idiomas: es, en, pt, otro (el de Wikidata o, si falta, por el país del intérprete y el título).
- No se usan las etiquetas de género de MusicBrainz (licencia no comercial) ni Spotify.

## Otros
- `wikidata_measure.py`: mide la cobertura de Wikidata (flujo "Medir Wikidata"); resultado en `wikidata/medicion.md`.
- `reference/anios_curados_borrador.csv`: 677 canciones con año elegido a mano por Claude, sin revisar.
- Pruebas: `python3 tests/test_catalog.py` (sin red ni dependencias).
