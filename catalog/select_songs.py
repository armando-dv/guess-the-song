"""Paso 2 (GitHub Actions): elige las canciones del juego a partir de Wikidata y comprueba sus vídeos.
Uso: python3 select_songs.py wikidata/ out/        (escribe out/catalog.csv y out/report.md)

Reglas (decididas el 12-12-2026):
- Fama = número de Wikipedias con artículo sobre la canción (sitelinks). Se eligen las PER_DECADE más
  famosas de cada década (60s a 2020s) que tengan un vídeo incrustable.
- Año = el más antiguo de "fecha de publicación" (P577) en Wikidata.
- Vídeo: el id de YouTube de Wikidata (P1651); si no tiene o no se puede incrustar, el de Kaggle
  (kaggle_ids.csv, cruzando intérprete y título). Se comprueba con YouTube oEmbed (caché en cache/).
- Género: familias amplias (common.GROUP_OF); géneros de la canción y, si no encajan, los del intérprete.
- Además, las LATIN canciones latinas más famosas (en español o portugués), en sus
  familias (sin familia "latino" propia).
- Fuera: reggaeton, K-pop, Bollywood, etc. (common.is_excluded) y canciones en japonés, coreano o hindi.
- Idioma: el de Wikidata (P407) o, si falta, el que sugieren el país del intérprete y el título.
- Correcciones a mano en overrides.csv (las aplica build_songs.py)."""
import csv
import json
import os
import sys
import time
from collections import Counter, defaultdict

from common import norm, clean_title, families_from_labels, is_excluded, song_lang, GROUP_OF

HERE = os.path.dirname(os.path.abspath(__file__))
PER_DECADE = int(os.environ.get("PER_DECADE", "215"))
LATIN = int(os.environ.get("LATIN", "50"))   # cupo de canciones latinas (en español o portugués), aparte
DECADES = range(1960, 2030, 10)
MAX_PERFORMERS = 4          # más intérpretes suele ser una canción con muchas versiones
LANG_CODE = {"English": "en", "American English": "en", "British English": "en", "Spanish": "es", "Portuguese": "pt",
             "Brazilian Portuguese": "pt"}
SKIP_LANGS = {"Japanese", "Korean", "Hindi", "Tamil", "Telugu", "Punjabi", "Mandarin Chinese", "Chinese",
              "Cantonese", "Thai", "Indonesian", "Turkish", "Arabic", "Persian"}
COLS = ["artist", "title", "year", "status", "genres", "wd_genres", "yt_id", "channel", "kind", "embed",
        "excluir", "lang", "country", "tier", "sitelinks", "qid"]
CACHE = os.path.join(HERE, "cache", "yt_oembed.json")


def read(path):
    return list(csv.DictReader(open(path, encoding="utf-8"))) if os.path.exists(path) else []


def split(s):
    return [x for x in (s or "").split("|") if x]


def kaggle_index(rows):
    rank = {"VEVO": 0, "Oficial": 1, "Topic": 2, "Otro": 3}
    idx = {}
    for r in rows:
        k = (norm(r["artist"]), norm(clean_title(r["title"])))
        if k not in idx or rank.get(r["kind"], 9) < rank.get(idx[k]["kind"], 9):
            idx[k] = r
    return idx


def candidates(song, artists, kaggle):
    """Lista ordenada de (yt_id, canal, tipo) a probar para una canción."""
    out = [(v, "", "Wikidata") for v in split(song["yt_ids"])]
    t = norm(clean_title(song["title"])) or norm(song["title"])
    for name in split(song["performers"]) + [artists.get(q, {}).get("name", "") for q in split(song.get("performer_qids"))]:
        k = kaggle.get((norm(name), t))
        if k and k["yt_id"] not in [c[0] for c in out]:
            out.append((k["yt_id"], k["channel"], k["kind"]))
    return out


def main_artist(song, channel):
    """Wikidata mezcla a veces el intérprete original con los de versiones posteriores. Si hay varios,
    se queda con el que aparece en el nombre del canal del vídeo; si no, con los dos primeros."""
    perf = split(song["performers"])
    if len(perf) > 1:
        ch = norm(channel or "")
        hit = [p for p in perf if norm(p) and norm(p) in ch]
        if hit:
            return " & ".join(hit[:2])
    return " & ".join(perf[:2])


def fame(s):
    """Wikipedias con artículo; las canciones de Eurovisión tienen artículo en muchas aunque nadie las
    recuerde, así que cuentan un tercio (Waterloo o Volare siguen entrando)."""
    return int(s["sitelinks"]) / (3 if s.get("eurovision") else 1)


def describe(song, artists):
    arts = [artists.get(q, {}) for q in split(song.get("performer_qids"))]
    labels = split(song["genres"])
    fams = families_from_labels(labels)
    art_labels = [g for a in arts for g in split(a.get("genres"))]
    if not fams:
        fams = families_from_labels(art_labels)
    groups = sorted({GROUP_OF[f] for f in fams if GROUP_OF.get(f)}) or (["pop"] if "latino" in fams else [])
    countries = split(song["countries"]) or [c for a in arts for c in split(a.get("countries"))]
    langs = split(song["langs"])
    codes = [LANG_CODE[l] for l in langs if l in LANG_CODE]
    code = "en" if "en" in codes else codes[0] if codes else ("otro" if langs else "")   # versiones traducidas
    lang = code or song_lang(song["title"], countries, fams)
    excl = is_excluded(labels + art_labels) or any(l in SKIP_LANGS for l in langs)
    latin = lang in ("es", "pt")
    return dict(groups=groups, latin=latin, wd_genres=";".join(labels or art_labels), lang=lang, country=";".join(countries[:3]),
                excluir="si" if excl else "")


def main(check=None):
    wd_dir, out_dir = sys.argv[1], sys.argv[2]
    from net import oembed, embed_status
    check = check or oembed
    songs = read(os.path.join(wd_dir, "songs_wd.csv"))
    artists = {a["qid"]: a for a in read(os.path.join(wd_dir, "artists_wd.csv"))}
    kaggle = kaggle_index(read(os.path.join(HERE, "kaggle_ids.csv")))
    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    stats = Counter()

    # Una entrada por canción (Wikidata a veces tiene la canción y el single por separado)
    best = {}
    for s in songs:
        if int(s["year"]) < 1960 or len(split(s.get("performer_qids")) or split(s["performers"])) > MAX_PERFORMERS:
            continue
        k = (norm(split(s["performers"])[0]), norm(clean_title(s["title"])) or norm(s["title"]))
        if k not in best or fame(s) > fame(best[k]):
            y = min(int(s["year"]), int(best[k]["year"])) if k in best else int(s["year"])
            best[k] = dict(s, year=str(y))
        else:
            best[k]["year"] = str(min(int(s["year"]), int(best[k]["year"])))
    by = defaultdict(list)
    for s in best.values():
        by[min(int(s["year"]) // 10 * 10, 2020)].append(s)

    chosen, seen = [], set()

    def take(s):
        """Añade la canción si no está excluida y tiene vídeo incrustable. Devuelve True si entra."""
        info = describe(s, artists)
        if info["excluir"]:
            stats["excluida"] += 1
            return False
        video = None
        for vid, ch, kind in candidates(s, artists, kaggle):
            if vid not in cache or cache[vid][0] != "ok":
                code, author = check(vid)
                if code:   # 0 = fallo de red: no se guarda, se reintenta en la siguiente ejecución
                    cache[vid] = [embed_status(code), author]
                time.sleep(0.1)
            if cache.get(vid, [""])[0] == "ok":
                video = (vid, cache[vid][1] or ch, kind)
                break
        if not video:
            stats["sin_video"] += 1
            return False
        seen.add(s["qid"])
        chosen.append(dict(artist=main_artist(s, video[1]), title=s["title"], year=s["year"],
                           status="ok", genres="|".join(info["groups"]), wd_genres=info["wd_genres"],
                           yt_id=video[0], channel=video[1], kind=video[2], embed="ok", excluir="",
                           lang=info["lang"], country=info["country"], tier="latina" if info["latin"] else "",
                           sitelinks=s["sitelinks"], qid=s["qid"]))
        return True

    for d in DECADES:
        n = 0
        for s in sorted(by[d], key=lambda x: (-fame(x), x["qid"])):
            if n >= PER_DECADE:
                break
            n += take(s)
    latin = sum(r["tier"] == "latina" for r in chosen)
    for s in sorted(best.values(), key=lambda x: (-fame(x), x["qid"])):
        if latin >= LATIN:
            break
        if s["qid"] not in seen and describe(s, artists)["latin"]:
            latin += take(s)
    chosen.sort(key=lambda r: (int(r["year"]), -int(r["sitelinks"])))
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, sort_keys=True)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "catalog.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(chosen)
    report(chosen, stats, out_dir)


def report(rows, stats, out_dir):
    dec = Counter(int(r["year"]) // 10 * 10 for r in rows)
    grp = defaultdict(Counter)
    for r in rows:
        for g in split(r["genres"]) or ["(sin género)"]:
            grp[g][int(r["year"]) // 10 * 10] += 1
    L = [f"# Catálogo ({len(rows)} canciones)", "",
         f"- Por década: {dict(sorted(dec.items()))}",
         f"- Latinas: {sum(r['tier'] == 'latina' for r in rows)}",
         f"- Por idioma: {dict(Counter(r['lang'] or '?' for r in rows).most_common())}",
         f"- Vídeo de Wikidata / de Kaggle: {sum(r['kind'] == 'Wikidata' for r in rows)} / {sum(r['kind'] != 'Wikidata' for r in rows)}",
         f"- Descartadas por el camino: {dict(stats)}", "",
         "| Familia | Total | " + " | ".join(f"{d}s" for d in DECADES) + " |",
         "| --- | --- | " + " | ".join("---" for _ in DECADES) + " |"]
    for g, c in sorted(grp.items(), key=lambda x: -sum(x[1].values())):
        L.append(f"| {g} | {sum(c.values())} | " + " | ".join(str(c[d]) for d in DECADES) + " |")
    L += ["", "## Latinas", "", "; ".join(f"{r['artist']} – {r['title']} ({r['year']})" for r in rows if r["tier"] == "latina")]
    L += ["", "## Las 10 menos famosas de cada década (para revisar)", ""]
    for d in DECADES:
        rs = sorted((r for r in rows if min(int(r["year"]) // 10 * 10, 2020) == d and r["tier"] != "latina"),
                    key=lambda r: -int(r["sitelinks"]))[-10:]
        L.append(f"- {d}s: " + "; ".join(f"{r['artist']} – {r['title']} ({r['sitelinks']})" for r in rs))
    open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
