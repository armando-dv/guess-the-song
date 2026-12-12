"""Paso 1 (se ejecuta en local, el CSV original no está en el repositorio): saca la lista semilla.
Guarda SOLO artista, título, álbum, id de YouTube, canal, tipo de canal y un nivel de fama (tier).
No se guardan visualizaciones, descripciones ni otras métricas.
Uso: python3 extract_seed.py Spotify_Youtube.csv seed.csv [min_views] [min_views_clasicos]
Con min_views_clasicos = 0 guarda todas las canciones del CSV (así se genera kaggle_ids.csv, la lista
de vídeos de respaldo del catálogo de Wikidata):
    python3 extract_seed.py Spotify_Youtube.csv kaggle_ids.csv 1e8 0

Para no dejar fuera los 60, 70, 80 y 90 (tienen menos visualizaciones en YouTube):
- tier 3/2/1: 1.000 M / 500 M / 100 M visualizaciones o más (como antes).
- tier 0: canciones con 10 M o más que parecen anteriores a 2000: la descripción del vídeo o el álbum
  citan un año anterior a 2000 ("℗ 1975"), el artista tiene una canción anterior a 2000 en
  reference/anios_curados_borrador.csv, o el álbum es un recopilatorio o remasterizado.
  Además, las canciones de esa lista de referencia que estén en el CSV con 1 M o más, y las que no estén
  pero tengan id de YouTube en Wikidata.
  build_songs.py deja fuera las de tier 0 cuyo año resulte ser 2000 o posterior."""
import csv
import os
import re
import sys
from common import norm, clean_title, kind_of_channel, BAD_TITLE

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "reference", "anios_curados_borrador.csv")
YEAR_HINT = re.compile(r"(?:℗|\(P\)|\(C\)|©|Copyright)\s*(\d{4})|\b(19[5-9]\d)\b", re.I)
COMPILATION = re.compile(r"remaster|greatest hits|anniversary|best of|essential|collection|gold|hits", re.I)
RANK = {"VEVO": 0, "Oficial": 1, "Topic": 2, "Otro": 3}
COLS = ["artist", "title", "album", "yt_id", "channel", "kind", "tier"]


def old_hint(r):
    ys = [int(a or b) for a, b in YEAR_HINT.findall(" ".join((r["Description"], r["Album"], r["Title"])))]
    return any(1950 <= y < 2000 for y in ys)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    min_views = float(sys.argv[3]) if len(sys.argv) > 3 else 1e8
    min_old = float(sys.argv[4]) if len(sys.argv) > 4 else 1e7
    ref = list(csv.DictReader(open(REF, encoding="utf-8"))) if os.path.exists(REF) else []
    ref_keys = {(norm(r["Artista"]), norm(clean_title(r["Título"]))) for r in ref}
    old_artists = {norm(r["Artista"]) for r in ref if r["Año"].isdigit() and int(r["Año"]) < 2000}
    best = {}
    with open(src, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            url, title, artist = r["Url_youtube"], r["Track"], r["Artist"]
            if not url or "v=" not in url or not title or not artist or BAD_TITLE.search(title):
                continue
            try:
                views = float(r["Views"])
            except ValueError:
                continue
            key = (norm(artist), norm(clean_title(title)))
            if views >= min_views:
                tier = 3 if views >= 1e9 else 2 if views >= 5e8 else 1
            elif min_old == 0 or (key in ref_keys and views >= 1e6) or (views >= min_old and (
                    old_hint(r) or key[0] in old_artists or COMPILATION.search(r["Album"]))):
                tier = 0
            else:
                continue
            kind = kind_of_channel(r["Channel"], artist)
            score = (-min(tier, 1), RANK[kind], 0 if r["official_video"] == "True" else 1, -views)
            row = dict(artist=artist, title=clean_title(title) or title, album=r["Album"],
                       yt_id=url.split("v=")[1][:11], channel=r["Channel"], kind=kind, tier=tier)
            if key not in best or score < best[key][0]:
                best[key] = (score, row)
    # Canciones de la lista de referencia que no están en el CSV pero tienen vídeo en Wikidata
    for r in ref:
        key = (norm(r["Artista"]), norm(clean_title(r["Título"])))
        vid = r.get("Id YouTube (Wikidata)", "").strip()
        if key not in best and len(vid) == 11:
            best[key] = (None, dict(artist=r["Artista"], title=r["Título"], album="", yt_id=vid,
                                    channel="", kind="Wikidata", tier=0))
    rows = sorted((v[1] for v in best.values()), key=lambda x: (-x["tier"], x["artist"], x["title"]))
    with open(dst, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "canciones en", dst, "| clásicas añadidas (tier 0):", sum(r["tier"] == 0 for r in rows))


if __name__ == "__main__":
    main()
