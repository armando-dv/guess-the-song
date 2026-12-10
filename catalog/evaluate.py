"""Compara el año automático con un fichero de años ya comprobados a mano.
Uso: python3 evaluate.py out/catalog.csv verificado.csv   (columnas: Artista,Título,Año)"""
import csv
import sys
from collections import Counter
from common import norm, clean_title

auto = {}
for r in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
    if r["year"]:
        auto[(norm(r["artist"]), norm(clean_title(r["title"])))] = r
tot = Counter()
bad = []
for r in csv.DictReader(open(sys.argv[2], encoding="utf-8")):
    k = (norm(r["Artista"]), norm(clean_title(r["Título"])))
    if k not in auto:
        tot["no_esta"] += 1
        continue
    a = auto[k]
    d = int(a["year"]) - int(r["Año"])
    cat = "exacto" if d == 0 else "±1" if abs(d) == 1 else "falla"
    tot[cat] += 1
    tot[cat + "_" + a["status"]] += 1
    if cat == "falla":
        bad.append(f'{r["Artista"]} – {r["Título"]}: verificado {r["Año"]}, auto {a["year"]} ({a["status"]}, candidatos {a["years"]})')
print(dict(tot))
print("\n".join(bad[:60]))
