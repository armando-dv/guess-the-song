"""Medición (GitHub Actions, unos minutos): lista de canciones sacada de Wikidata (CC0) con una consulta por década.
Uso: python3 wikidata_fetch.py wikidata/        (escribe wikidata/songs_wd.csv y wikidata/artists_wd.csv)
Por cada canción o single con fecha de publicación (P577), intérprete (P175) y al menos MIN_LINKS artículos
de Wikipedia (sitelinks, medida de fama) guarda: id de Wikidata, título, intérpretes, año más antiguo,
ids de YouTube (P1651), géneros (P136), idioma (P407), país de origen (P495) y grupo de publicación de
MusicBrainz (P436). Sin claves ni cuentas."""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request

from common import UA

ENDPOINT = "https://query.wikidata.org/sparql"
# Géneros (P136) y países (P495 país de origen, P27 nacionalidad) de los intérpretes, en lotes, como respaldo
ART_QUERY = """
SELECT ?a (SAMPLE(?n) AS ?name) (GROUP_CONCAT(DISTINCT ?gl; separator="|") AS ?genres)
  (GROUP_CONCAT(DISTINCT ?cl; separator="|") AS ?countries)
WHERE {
  VALUES ?a { %s }
  OPTIONAL { ?a rdfs:label ?n . FILTER(LANG(?n) = "en") }
  OPTIONAL { ?a wdt:P136 ?g . ?g rdfs:label ?gl . FILTER(LANG(?gl) = "en") }
  OPTIONAL { ?a wdt:P495|wdt:P27 ?c . ?c rdfs:label ?cl . FILTER(LANG(?cl) = "en") }
}
GROUP BY ?a
"""
MIN_LINKS = int(os.environ.get("MIN_LINKS", "4"))
COLS = ["qid", "title", "performers", "performer_qids", "year", "sitelinks", "yt_ids", "genres", "langs", "countries", "mb_rg", "eurovision"]
ART_COLS = ["qid", "name", "genres", "countries"]
# Periodos pequeños en las décadas con muchas canciones, para no pasar del límite de 60 s de la consulta
# (si una consulta falla, se parte en dos hasta llegar a un año)
PERIODS = [(1950, 1960), (1960, 1970), (1970, 1980), (1980, 1985), (1985, 1990), (1990, 1995), (1995, 2000),
           (2000, 2003), (2003, 2006), (2006, 2009), (2009, 2011), (2011, 2013), (2013, 2015), (2015, 2017),
           (2017, 2019), (2019, 2021), (2021, 2023), (2023, 2027)]

QUERY = """
SELECT ?song (SAMPLE(?t) AS ?title) (GROUP_CONCAT(DISTINCT ?pl; separator="|") AS ?performers)
  (GROUP_CONCAT(DISTINCT STRAFTER(STR(?p), "entity/"); separator="|") AS ?performer_qids)
  (MIN(YEAR(?date)) AS ?year) (SAMPLE(?links) AS ?sitelinks)
  (GROUP_CONCAT(DISTINCT ?yt; separator="|") AS ?yt_ids) (GROUP_CONCAT(DISTINCT ?gl; separator="|") AS ?genres)
  (GROUP_CONCAT(DISTINCT ?ll; separator="|") AS ?langs) (GROUP_CONCAT(DISTINCT ?cl; separator="|") AS ?countries)
  (SAMPLE(?rg) AS ?mb_rg) (SAMPLE(?evl) AS ?eurovision)
WHERE {
  VALUES ?type { wd:Q134556 wd:Q7366 wd:Q105543609 }   # single, canción, obra musical (los grandes clásicos)
  ?song wdt:P31 ?type ; wdt:P577 ?date ; wikibase:sitelinks ?links .
  FILTER(?links >= %(links)d)
  FILTER(?date >= "%(a)d-01-01"^^xsd:dateTime && ?date < "%(b)d-01-01"^^xsd:dateTime)
  ?song wdt:P175 ?p .
  OPTIONAL { ?p rdfs:label ?ple . FILTER(LANG(?ple) = "en") }
  OPTIONAL { ?p rdfs:label ?pls . FILTER(LANG(?pls) = "es") }
  BIND(COALESCE(?ple, ?pls) AS ?pl)
  OPTIONAL { ?song rdfs:label ?te . FILTER(LANG(?te) = "en") }
  OPTIONAL { ?song rdfs:label ?ts . FILTER(LANG(?ts) = "es") }
  BIND(COALESCE(?te, ?ts) AS ?t)
  OPTIONAL { ?song wdt:P1651 ?yt }
  OPTIONAL { ?song wdt:P136 ?g . ?g rdfs:label ?gl . FILTER(LANG(?gl) = "en") }
  OPTIONAL { ?song wdt:P407 ?l . ?l rdfs:label ?ll . FILTER(LANG(?ll) = "en") }
  OPTIONAL { ?song wdt:P495 ?c . ?c rdfs:label ?cl . FILTER(LANG(?cl) = "en") }
  OPTIONAL { ?song wdt:P436 ?rg }
  OPTIONAL { ?song wdt:P1344 ?ev . ?ev rdfs:label ?evl . FILTER(LANG(?evl) = "en" && CONTAINS(?evl, "Eurovision")) }
}
GROUP BY ?song
"""


def run(query, retries=4):
    url = ENDPOINT + "?format=json&query=" + urllib.parse.quote(query)
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)["results"]["bindings"]
        except Exception as e:  # 429/500/timeout: se espera y se reintenta
            print(f"  fallo ({e.__class__.__name__}: {e}); reintento {i + 1}", flush=True)
            time.sleep(10 * (i + 1))
    return None


def main():
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    rows, failed = {}, []
    todo = list(PERIODS)
    while todo:
        a, b = todo.pop(0)
        res = run(QUERY % dict(links=MIN_LINKS, a=a, b=b), retries=2 if b - a > 1 else 4)
        if res is None:
            if b - a > 1:  # consulta demasiado pesada: se parte el periodo en dos
                m = (a + b) // 2
                todo[:0] = [(a, m), (m, b)]
                print(f"{a}-{b - 1}: se parte en {a}-{m - 1} y {m}-{b - 1}", flush=True)
            else:
                failed.append(str(a))
            continue
        n = 0
        for x in res:
            v = {k: x[k]["value"] for k in x}
            if not v.get("title") or not v.get("performers"):
                continue
            qid = v["song"].rsplit("/", 1)[-1]
            prev = rows.get(qid)
            if prev and int(prev["year"]) <= int(v["year"]):
                continue
            rows[qid] = dict(qid=qid, title=v["title"], performers=v["performers"],
                             performer_qids=v.get("performer_qids", ""), year=v["year"],
                             sitelinks=v["sitelinks"], yt_ids=v.get("yt_ids", ""), genres=v.get("genres", ""),
                             langs=v.get("langs", ""), countries=v.get("countries", ""), mb_rg=v.get("mb_rg", ""),
                             eurovision=v.get("eurovision", ""))
            n += 1
        print(f"{a}-{b - 1}: {n} canciones", flush=True)
        time.sleep(2)
    with open(os.path.join(out_dir, "songs_wd.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: (int(r["year"]), -int(r["sitelinks"]), r["qid"])))
    arts, todo_a = {}, sorted({q for r in rows.values() for q in r["performer_qids"].split("|") if q})
    for i in range(0, len(todo_a), 300):
        res = run(ART_QUERY % " ".join("wd:" + q for q in todo_a[i:i + 300]))
        if res is None:
            failed.append(f"artistas {i}")
            continue
        for x in res:
            v = {k: x[k]["value"] for k in x}
            q = v["a"].rsplit("/", 1)[-1]
            arts[q] = dict(qid=q, name=v.get("name", ""), genres=v.get("genres", ""), countries=v.get("countries", ""))
        time.sleep(1)
    with open(os.path.join(out_dir, "artists_wd.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ART_COLS)
        w.writeheader()
        w.writerows(sorted(arts.values(), key=lambda r: r["qid"]))
    print(len(rows), "canciones,", len(arts), "artistas; periodos fallidos:", failed or "ninguno")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
