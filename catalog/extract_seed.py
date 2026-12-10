"""Paso 1 (se ejecuta una vez en local): del CSV de Kaggle saca la lista semilla.
Guarda SOLO artista, título, álbum, id de YouTube, canal, tipo de canal y un nivel de fama.
No se guardan visualizaciones ni otras métricas.
Uso: python3 extract_seed.py Spotify_Youtube.csv seed.csv [min_views]"""
import csv
import sys
from common import norm, clean_title, kind_of_channel, BAD_TITLE

src, dst = sys.argv[1], sys.argv[2]
min_views = float(sys.argv[3]) if len(sys.argv) > 3 else 1e8
RANK = {"VEVO": 0, "Oficial": 1, "Topic": 2, "Otro": 3}
best = {}
with open(src, encoding="utf-8", newline="") as f:
    for r in csv.DictReader(f):
        url, title, artist = r["Url_youtube"], r["Track"], r["Artist"]
        if not url or "v=" not in url or not title or not artist:
            continue
        try:
            views = float(r["Views"])
        except ValueError:
            continue
        if views < min_views or BAD_TITLE.search(title):
            continue
        vid = url.split("v=")[1][:11]
        kind = kind_of_channel(r["Channel"], artist)
        key = (norm(artist), norm(clean_title(title)))
        score = (RANK[kind], 0 if r["official_video"] == "True" else 1, -views)
        row = dict(artist=artist, title=clean_title(title) or title, album=r["Album"], yt_id=vid,
                   channel=r["Channel"], kind=kind,
                   tier=3 if views >= 1e9 else 2 if views >= 5e8 else 1)
        if key not in best or score < best[key][0]:
            best[key] = (score, row)
rows = sorted((v[1] for v in best.values()), key=lambda x: (-x["tier"], x["artist"], x["title"]))
with open(dst, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["artist", "title", "album", "yt_id", "channel", "kind", "tier"])
    w.writeheader()
    w.writerows(rows)
print(len(rows), "canciones en", dst)
