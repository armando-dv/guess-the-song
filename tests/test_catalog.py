"""Pruebas del generador de catálogo (solo Python, sin red). Uso: python3 tests/test_catalog.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "catalog"))
from common import families_from_labels, is_excluded  # noqa: E402
from build_songs import build  # noqa: E402

# Familias: siete, sin octavo género (decisión del 10-12-2026)
assert families_from_labels(["reggaeton"]) == ["latino"]
assert families_from_labels(["reggae"]) == ["pop"]
assert families_from_labels(["country music"]) == ["rock"]
assert families_from_labels(["folk rock"]) == ["rock"]
assert families_from_labels(["hip hop music", "contemporary R&B"]) == ["hiphop"]
assert is_excluded(["K-pop"]) and not is_excluded(["pop music"])


def row(i, **kw):
    r = dict(artist=f"A{i}", title=f"T{i}", year="1985", status="ok", years="1985", genres="pop|rock",
             yt_id=f"id{i:09d}", channel="c", embed="ok", excluir="", lang="")
    r.update(kw)
    return r


rows = [
    row(1),
    row(2, embed="no_incrustable"),
    row(3, excluir="si"),
    row(4, status="media"),
    row(5, status="sin_coincidencia", year=""),
    row(6, status="media", year="1990"),             # aprobada a mano
    row(7),                                          # excluida a mano
    row(8, status="sin_coincidencia", year=""),      # año puesto a mano
    row(1),                                          # duplicada: se ignora
    row(9, genres="pop|reggae|indie", year="1970"),  # familia desconocida fuera
    row(10, tier="0", year="2005"),                  # clásica añadida que no es clásica
    row(11, tier="0", year="1999"),
]
ov = {"id000000006": {"accion": "incluir"}, "id000000007": {"accion": "excluir"},
      "id000000008": {"year": "1977", "lang": "es"}}
songs, out = build(rows, ov, {"id000000099"})
assert build([row(99)], {}, {"id000000099"})[1][0]["motivo"].startswith("vídeo caído")
ids = [s["id"] for s in songs]
assert ids == ["id000000009", "id000000008", "id000000001", "id000000006", "id000000011"], ids
s8 = songs[1]
assert s8["y"] == 1977 and s8["l"] == "es"
assert songs[0]["g"] == ["pop", "indie"], songs[0]["g"]
motivos = {r["yt_id"]: r["motivo"] for r in out}
assert motivos["id000000002"].startswith("vídeo no incrustable")
assert motivos["id000000003"] == "contenido excluido por género"
assert motivos["id000000004"].startswith("duda")
assert motivos["id000000005"].startswith("sin año")
assert motivos["id000000007"] == "excluida a mano"
assert motivos["id000000010"].startswith("clásica añadida")
print("CATALOG OK")

# Idioma (sin red): país del artista en Wikidata + palabras del título + género
from common import song_lang  # noqa: E402
assert song_lang("Despacito", ["Puerto Rico"]) == "es"
assert song_lang("Hips Don't Lie", ["Colombia"]) == "en"
assert song_lang("Viva la Vida", ["United Kingdom"]) == "en"
assert song_lang("Propuesta Indecente", ["United States of America"], ["latino"]) == "es"
assert song_lang("Ai Se Eu Te Pego", ["Brazil"]) == "pt"
assert song_lang("Mamma Mia", ["Sweden"]) == "otro"
assert song_lang("Corazón Partío", []) == "es"
assert song_lang("Thinking Out Loud", []) == "en"
print("LANG RULES OK")

# enrich.py de principio a fin con la red simulada (no llama a MusicBrainz, Wikidata ni YouTube)
import csv, json, tempfile  # noqa: E401,E402
import enrich  # noqa: E402

REC = {"recordings": [{"score": 100, "title": "Cancion Uno", "first-release-date": "1984-05-01",
                       "artist-credit": [{"name": "Band", "artist": {"id": "mb-band", "name": "Band"}}],
                       "releases": [{"title": "Album"}, {"title": "Hits"}]}]}


def fake_http(url, retries=4, mb=False):
    if "/recording?" in url:
        return 200, REC
    if "/artist/mb-band" in url:
        return 200, {"relations": [{"type": "wikidata", "url": {"resource": "https://www.wikidata.org/wiki/Q1"}}]}
    if "props=claims" in url:
        cl = lambda q: [{"mainsnak": {"datavalue": {"value": {"id": q}}}}]
        return 200, {"entities": {"Q1": {"claims": {"P136": cl("Q11"), "P495": cl("Q29")}}}}
    if "props=labels" in url:
        return 200, {"entities": {"Q11": {"labels": {"en": {"value": "pop rock"}}},
                                  "Q29": {"labels": {"en": {"value": "Spain"}}}}}
    if "/release-group?" in url:
        rg = lambda y, st=(): {"score": 100, "title": "Cancion Uno", "primary-type": "Single", "secondary-types": list(st),
                               "first-release-date": f"{y}-01-01", "artist-credit": [{"name": "Band", "artist": {"name": "Band"}}]}
        return 200, {"release-groups": [rg(1983), rg(1979, ["Live"]), dict(rg(1970), title="Otra")]}
    if "oembed" in url:
        return 200, {"author_name": "BandVEVO"}
    raise AssertionError(url)


tmp = tempfile.mkdtemp()
enrich.http_json = fake_http
enrich.CACHE_DIR = os.path.join(tmp, "cache")
seed = os.path.join(tmp, "seed.csv")
with open(seed, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["artist", "title", "album", "yt_id", "channel", "kind", "tier"])
    w.writerow(["Band", "Cancion Uno", "Album", "abcdefghijk", "BandVEVO", "VEVO", "0"])
sys.argv = ["enrich.py", seed, os.path.join(tmp, "out")]
enrich.main()
out = list(csv.DictReader(open(os.path.join(tmp, "out", "catalog.csv"), encoding="utf-8")))
r = out[0]
assert (r["year"], r["genres"], r["country"], r["lang"], r["embed"], r["tier"]) == \
    ("1983", "pop|rock", "Spain", "es", "ok", "0"), r
assert r["status"] == "ok"
assert json.load(open(os.path.join(tmp, "cache", "wd_countries.json"))) == {"Q1": ["Q29"]}
# segunda ejecución: todo sale de la caché (ninguna petición de red)
enrich.http_json = lambda *a, **k: (_ for _ in ()).throw(AssertionError("sin red"))
enrich.main()
assert json.load(open(os.path.join(tmp, "cache", "yt_oembed.json"))) == {"abcdefghijk": ["ok", "BandVEVO"]}

# regla del año con el primer single
P = enrich.pick_year
recs = [dict(y=2000, n=2, d="", aid="x", rt=[]), dict(y=2002, n=1, d="", aid="x", rt=[])]
assert P(recs, [dict(y=1983, st=[])])["year"] == 1983 and P(recs, [dict(y=1983, st=[])])["status"] == "ok"
assert P(recs, [dict(y=1979, st=["Live"])])["year"] == 2000                   # directo: no cuenta
assert P(recs, [dict(y=2001, st=[])])["status"] == "ok"                       # confirma (±1)
assert P(recs, [dict(y=2010, st=[])])["year"] == 2000                         # single posterior: manda la grabación
assert P([], [dict(y=1990, st=[])]) ["status"] == "media"                     # solo single
assert P([], [])["status"] == "sin_coincidencia"
print("ENRICH OK")

# check_links.py con la red simulada: un vídeo bien, uno caído y uno con error temporal
import check_links  # noqa: E402
codes = {"aaaaaaaaaaa": 200, "bbbbbbbbbbb": 404, "ccccccccccc": 500}
check_links.oembed = lambda vid: (codes[vid], "")
check_links.time.sleep = lambda s: None
sj = os.path.join(tmp, "songs.json")
json.dump({"songs": [{"id": k, "a": "A", "t": k, "y": 1990, "g": [], "l": "en"} for k in codes]}, open(sj, "w"))
sys.argv = ["check_links.py", sj, os.path.join(tmp, "out")]
check_links.main()
caidos = list(csv.DictReader(open(os.path.join(tmp, "out", "caidos.csv"), encoding="utf-8")))
assert [c["yt_id"] for c in caidos] == ["bbbbbbbbbbb"] and caidos[0]["motivo"] == "no_existe"
assert "HTTP 500" in open(os.path.join(tmp, "out", "enlaces.md"), encoding="utf-8").read()
print("LINKS OK")

# medición de Wikidata (sin red): consulta simulada y medición sobre su resultado
import wikidata_fetch, wikidata_measure, io, contextlib  # noqa: E401,E402
lit = lambda v: {"value": str(v)}
calls = []


def fake_run(q, retries=4):
    calls.append(q)
    if '"1980-01-01"' in q and '"1985-01-01"' in q:
        return None   # demasiado pesada: se parte
    if '"1982-01-01"' in q and '"1985-01-01"' in q:
        return [{"song": lit("http://www.wikidata.org/entity/Q2"), "title": lit("Billie Jean"),
                 "performers": lit("Michael Jackson"), "year": lit(1983), "sitelinks": lit(40),
                 "yt_ids": lit("Zi_XLOBDo_Y"), "genres": lit("pop music|funk"), "langs": lit("English"),
                 "countries": lit(""), "mb_rg": lit("rg1")}]
    return []


wikidata_fetch.run = fake_run
wikidata_fetch.time.sleep = lambda s: None
sys.argv = ["wikidata_fetch.py", os.path.join(tmp, "wd")]
wikidata_fetch.main()
assert any('"1980-01-01"' in q and '"1982-01-01"' in q for q in calls), "debe partir el periodo"
wdrows = list(csv.DictReader(open(os.path.join(tmp, "wd", "songs_wd.csv"), encoding="utf-8")))
assert [(r["qid"], r["year"]) for r in wdrows] == [("Q2", "1983")]
sys.argv = ["wikidata_measure.py", os.path.join(tmp, "wd", "songs_wd.csv")]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    wikidata_measure.main()
assert "| 1980s | 1 |" in buf.getvalue() and "exacto 1" in buf.getvalue(), buf.getvalue()[:800]
print("WIKIDATA OK")
