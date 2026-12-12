"""Pruebas del generador de catálogo (solo Python, sin red ni dependencias). Uso: python3 tests/test_catalog.py"""
import contextlib
import csv
import io
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "catalog"))
from common import families_from_labels, is_excluded, song_lang, GROUP_OF  # noqa: E402
from build_songs import build  # noqa: E402
import check_links  # noqa: E402
import select_songs  # noqa: E402
import wikidata_fetch  # noqa: E402
import wikidata_measure  # noqa: E402

tmp = tempfile.mkdtemp()

# ---------- familias y exclusiones ----------
assert families_from_labels(["reggae"]) == ["pop"]
assert families_from_labels(["country music"]) == ["rock"]
assert families_from_labels(["hip hop music", "contemporary R&B"]) == ["hiphop"]
assert is_excluded(["K-pop"]) and is_excluded(["reggaeton"]) and not is_excluded(["pop music"])
assert GROUP_OF["indie"] == "rock" and GROUP_OF["soul"] == "hiphop" and GROUP_OF["latino"] is None
print("FAMILIES OK")

# ---------- idioma ----------
assert song_lang("Despacito", ["Puerto Rico"]) == "es"
assert song_lang("Hips Don't Lie", ["Colombia"]) == "en"
assert song_lang("Viva la Vida", ["United Kingdom"]) == "en"
assert song_lang("Ai Se Eu Te Pego", ["Brazil"]) == "pt"
assert song_lang("Mamma Mia", ["Sweden"]) == "otro"
assert song_lang("Thinking Out Loud", []) == "en"
print("LANG RULES OK")


# ---------- build_songs: filtros y correcciones a mano ----------
def row(i, **kw):
    r = dict(artist=f"A{i}", title=f"T{i}", year="1985", status="ok", genres="pop|rock",
             yt_id=f"id{i:09d}", channel="c", embed="ok", excluir="", lang="en")
    r.update(kw)
    return r


rows = [row(1), row(2, embed="no_incrustable"), row(3, excluir="si"), row(4, status="media"),
        row(5, status="sin_coincidencia", year=""), row(6, status="media", year="1990"), row(7),
        row(8, status="sin_coincidencia", year=""), row(1), row(9, genres="pop|latino|soul", year="1970")]
ov = {"id000000006": {"accion": "incluir"}, "id000000007": {"accion": "excluir"},
      "id000000008": {"year": "1977", "lang": "es"}}
songs, out = build(rows, ov, {"id000000099"})
assert build([row(99)], {}, {"id000000099"})[1][0]["motivo"].startswith("vídeo caído")
assert [s["id"] for s in songs] == ["id000000009", "id000000008", "id000000001", "id000000006"]
assert songs[1]["y"] == 1977 and songs[1]["l"] == "es"
assert songs[0]["g"] == ["pop"], songs[0]["g"]   # solo familias del juego
motivos = {r["yt_id"]: r["motivo"] for r in out}
assert motivos["id000000002"].startswith("vídeo no incrustable")
assert motivos["id000000003"] == "contenido excluido por género"
assert motivos["id000000004"].startswith("duda")
assert motivos["id000000007"] == "excluida a mano"
print("BUILD OK")

# ---------- wikidata_fetch con la consulta simulada ----------
lit = lambda v: {"value": str(v)}


def song_b(qid, title, perf, pq, year, links, yt="", genres="", langs="", ev=""):
    return {"song": lit("http://www.wikidata.org/entity/" + qid), "title": lit(title), "performers": lit(perf),
            "performer_qids": lit(pq), "year": lit(year), "sitelinks": lit(links), "yt_ids": lit(yt),
            "genres": lit(genres), "langs": lit(langs), "countries": lit(""), "mb_rg": lit(""), "eurovision": lit(ev)}


SONGS = [
    song_b("Q1", "Yesterday", "The Beatles", "Q10", 1965, 60, "vid0000001a", "pop rock", "English"),
    song_b("Q2", "Billie Jean", "Michael Jackson", "Q11", 1983, 55, "", "", "English"),       # vídeo de Kaggle
    song_b("Q3", "Billie Jean", "Michael Jackson", "Q11", 1982, 10, "", "", ""),               # duplicado: año más antiguo
    song_b("Q4", "Gangnam X", "Psy", "Q12", 1985, 70, "vid0000004a", "K-pop", "Korean"),        # excluida
    song_b("Q5", "Euro Song", "Someone", "Q13", 1986, 40, "vid0000005a", "pop music", "", "Eurovision Song Contest 1986"),
    song_b("Q6", "Sin Video", "Nadie", "Q14", 1987, 30, "vid0000006a", "pop music", "English"),  # vídeo caído
    song_b("Q7", "Rock Song", "Band", "Q15", 1988, 20, "vid0000007a", "", "English"),          # género del artista
    song_b("Q8", "Macarena", "Los del Rio", "Q16", 1993, 12, "vid0000008a", "latin pop", "Spanish"),
]
calls = []


def fake_run(q, retries=4):
    calls.append(q)
    if "VALUES ?a" in q:
        return [{"a": lit("http://www.wikidata.org/entity/Q15"), "name": lit("Band"), "genres": lit("hard rock"),
                 "countries": lit("United Kingdom")}]
    a, b = (int(x) for x in re.findall(r'"(\d{4})-01-01"', q))
    if (a, b) == (1980, 1985):
        return None   # demasiado pesada: se parte en dos
    return [x for x in SONGS if a <= int(x["year"]["value"]) < b]


wikidata_fetch.run = fake_run
wikidata_fetch.time.sleep = lambda s: None
wd_dir = os.path.join(tmp, "wd")
sys.argv = ["wikidata_fetch.py", wd_dir]
with contextlib.redirect_stdout(io.StringIO()):
    wikidata_fetch.main()
assert any('"1980-01-01"' in q and '"1982-01-01"' in q for q in calls), "debe partir el periodo"
wdrows = list(csv.DictReader(open(os.path.join(wd_dir, "songs_wd.csv"), encoding="utf-8")))
assert len(wdrows) == 8, len(wdrows)
arts = list(csv.DictReader(open(os.path.join(wd_dir, "artists_wd.csv"), encoding="utf-8")))
assert arts[0]["genres"] == "hard rock"
print("WIKIDATA FETCH OK")

# ---------- select_songs con oEmbed simulado ----------
select_songs.CACHE = os.path.join(tmp, "cache", "yt_oembed.json")
select_songs.HERE = tmp
select_songs.PER_DECADE = 3
select_songs.LATIN = 1
select_songs.time.sleep = lambda s: None
with open(os.path.join(tmp, "kaggle_ids.csv"), "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["artist", "title", "album", "yt_id", "channel", "kind", "tier"])
    w.writerow(["Michael Jackson", "Billie Jean", "", "Zi_XLOBDo_Y", "michaeljacksonVEVO", "VEVO", "3"])
checked = []


def fake_oembed(vid):
    checked.append(vid)
    return (404, "") if vid == "vid0000006a" else (200, "Canal")


out_dir = os.path.join(tmp, "out")
sys.argv = ["select_songs.py", wd_dir, out_dir]
with contextlib.redirect_stdout(io.StringIO()):
    select_songs.main(check=fake_oembed)
cat_rows = list(csv.DictReader(open(os.path.join(out_dir, "catalog.csv"), encoding="utf-8")))
cat = {r["title"]: r for r in cat_rows}
assert "Gangnam X" not in cat and "Sin Video" not in cat, list(cat)
assert cat["Billie Jean"]["yt_id"] == "Zi_XLOBDo_Y" and cat["Billie Jean"]["year"] == "1982"
assert cat["Rock Song"]["genres"] == "rock"                       # del artista
assert cat["Macarena"]["genres"] == "pop" and cat["Macarena"]["tier"] == "latina" and cat["Macarena"]["lang"] == "es"
assert cat["Yesterday"]["lang"] == "en"
# Eurovisión cuenta un tercio de sus Wikipedias: 40/3 < 20, así que va detrás de Rock Song
order80 = [r["title"] for r in sorted((r for r in cat_rows if r["year"].startswith("198")),
                                      key=lambda r: -select_songs.fame(dict(r, eurovision="x" if r["title"] == "Euro Song" else "")))]
assert order80 == ["Billie Jean", "Rock Song", "Euro Song"], order80
n = len(checked)
with contextlib.redirect_stdout(io.StringIO()):
    select_songs.main(check=fake_oembed)       # segunda vez: los vídeos buenos salen de la caché
assert checked[n:] == ["vid0000006a"], checked[n:]
print("SELECT OK")

# ---------- check_links ----------
codes = {"aaaaaaaaaaa": 200, "bbbbbbbbbbb": 404, "ccccccccccc": 500}
check_links.oembed = lambda vid: (codes[vid], "")
check_links.time.sleep = lambda s: None
sj = os.path.join(tmp, "songs.json")
json.dump({"songs": [{"id": k, "a": "A", "t": k, "y": 1990, "g": [], "l": "en"} for k in codes]}, open(sj, "w"))
sys.argv = ["check_links.py", sj, os.path.join(tmp, "links")]
with contextlib.redirect_stdout(io.StringIO()):
    check_links.main()
caidos = list(csv.DictReader(open(os.path.join(tmp, "links", "caidos.csv"), encoding="utf-8")))
assert [c["yt_id"] for c in caidos] == ["bbbbbbbbbbb"] and caidos[0]["motivo"] == "no_existe"
print("LINKS OK")

# ---------- medición ----------
sys.argv = ["wikidata_measure.py", os.path.join(wd_dir, "songs_wd.csv")]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    wikidata_measure.main()
assert "| 1980s |" in buf.getvalue()
print("MEASURE OK")
