# Generador de catálogo

No necesita IA, claves ni cuentas. Todo se puede repetir con GitHub Actions.

1. `extract_seed.py` (una vez, en local): del CSV de Kaggle "Spotify and YouTube" saca `seed.csv`
   (artista, título, álbum, id de YouTube, canal, tipo de canal, nivel de fama). No se guardan métricas.
2. `enrich.py` (Actions): añade el año (MusicBrainz), el género (Wikidata → 7 familias) y comprueba
   que el vídeo se pueda incrustar (YouTube oEmbed). Escribe `out/catalog.csv` y `out/report.md`.
3. Para lanzarlo: pestaña Actions › "Catálogo de canciones" › Run workflow.

## Referencia de años
`reference/anios_curados_borrador.csv` es la lista de 677 canciones con año elegido a mano por Claude
(no revisado por una persona). Sirve para medir el acierto del año automático:
`python3 evaluate.py out/catalog.csv reference/anios_curados_borrador.csv`
