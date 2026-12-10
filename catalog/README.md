# Generador de catálogo

No necesita IA, claves ni cuentas. Todo se puede repetir con GitHub Actions.

1. `extract_seed.py` (en local, el CSV original no está en el repositorio): del CSV de Kaggle
   "Spotify and YouTube" (licencia CC0) saca `seed.csv` (artista, título, álbum, id de YouTube, canal,
   tipo de canal y nivel de fama `tier`). No se guardan visualizaciones, descripciones ni otras métricas.
   `python3 extract_seed.py Spotify_Youtube.csv seed.csv`
   - tier 3/2/1: 1.000 M / 500 M / 100 M visualizaciones o más.
   - tier 0: canciones con 10 M o más que parecen anteriores a 2000 (año anterior a 2000 en la
     descripción o el álbum del vídeo, artista con canciones antiguas en la lista de referencia, o
     recopilatorio), más las de la lista de referencia. Sirve para que no falten los 60, 70, 80 y 90.
2. `enrich.py` (Actions): añade el año (MusicBrainz, primera publicación de la grabación), el género
   (Wikidata → 7 familias), el país del artista y el idioma (Wikidata + palabras del título), y comprueba
   que el vídeo se pueda incrustar (YouTube oEmbed). Escribe `out/catalog.csv` y `out/report.md`.
   Trabaja por fases (grabaciones, artistas, Wikidata, primer single, oEmbed) con un presupuesto de
   230 minutos; lo que no le dé tiempo lo hace la siguiente ejecución, porque todo queda en `cache/`.
   El año sale de la grabación más antigua y, para canciones anteriores a 2005 o dudosas, del primer
   single si es anterior (la búsqueda de grabaciones solo trae 15 y en las antiguas suelen ser recopilatorios).
3. `build_songs.py` (Actions, sin red): aplica los filtros automáticos y escribe `songs.json` en la raíz
   (lo que carga el juego) y `out/dudas.csv` (lo único que hay que revisar a mano).
   Las correcciones a mano van en `overrides.csv` (yt_id, accion = incluir/excluir, year, genres, lang, nota).
4. `check_links.py` (Actions, flujo "Comprobar enlaces de vídeo", cada lunes a las 6:00 UTC o a mano):
   pregunta a oEmbed por cada vídeo de `songs.json`, apunta los caídos en `out/caidos.csv`, regenera
   `songs.json` sin ellos y deja el informe en `out/enlaces.md`. Para quitar la comprobación semanal,
   borrar el bloque `schedule` de `.github/workflows/links.yml`.
5. Para lanzar el catálogo: pestaña Actions › "Catálogo de canciones" › Run workflow, o cambiar `trigger.txt`.

## Reglas decididas
- Año: primera publicación comercial de la grabación que suena en el vídeo. Reediciones y remasters no
  cambian el año; una versión de otro artista lleva el suyo.
- Siete familias de género: pop, rock, hiphop, dance, latino, soul, indie. Country y folk van con rock;
  reggae, ska y dancehall con pop (tablas en `common.py`).
- Idiomas: es, en, pt, otro.
- Fuentes: Kaggle "Spotify and YouTube" (CC0, solo ids y nombres), MusicBrainz (solo datos principales, CC0;
  nunca sus etiquetas de género, que son no comerciales), Wikidata (CC0) y YouTube oEmbed.

## Pruebas
`python3 tests/test_catalog.py` (sin red ni dependencias).

## Referencia de años
`reference/anios_curados_borrador.csv` es la lista de 677 canciones con año elegido a mano por Claude
(no revisado por una persona). Sirve para medir el acierto del año automático:
`python3 evaluate.py out/catalog.csv reference/anios_curados_borrador.csv`
