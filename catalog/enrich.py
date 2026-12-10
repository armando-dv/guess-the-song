"""Paso 2 (se ejecuta en GitHub Actions): año (MusicBrainz), género (Wikidata) y comprobación oEmbed.
Uso: python3 enrich.py seed.csv out_dir [limite]
- Año: fecha de primera publicación de la grabación en MusicBrainz (datos principales CC0).
- Género: géneros (P136) del artista en Wikidata (CC0), traducidos a las 7 familias del juego.
- Caché en cache/*.json para no repetir peticiones; la caché se guarda en el repositorio.
Sin claves ni cuentas. Respeta 1 petición por segundo a MusicBrainz."""
import csv
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

from common import UA, norm, clean_title, families_from_labels

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(HERE, "cache")
MB = "https://musicbrainz.org/ws/2"
last_mb = [0.0]
stats = Counter()
consec_err = [0]


def http_json(url, retries=4, mb=False):
    for i in range(retries):
        if mb:
            wait = 1.1 - (time.time() - last_mb[0])
            if wait > 0:
                time.sleep(wait)
            last_mb[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (503, 429, 502, 504) and i < retries - 1:
                time.sleep(3 * (i + 1))
                continue
            print(f"  HTTP {e.code} en {url[:90]}", flush=True)
            return e.code, None
        except Exception as ex:
            print(f"  fallo de red ({ex.__class__.__name__}) en {url[:90]}", flush=True)
            if i < retries - 1:
                time.sleep(3 * (i + 1))
                continue
            return 0, None
    return 0, None


def load(name):
    p = os.path.join(CACHE_DIR, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def save(name, data):
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(os.path.join(CACHE_DIR, name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, sort_keys=True)


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


def pick_recording(artist, title, recs):
    """Elige la grabación canónica entre los resultados de MusicBrainz. Devuelve dict con año y estado."""
    na, nt = norm(artist), norm(title)
    cands = []
    for r in recs:
        if r.get("score", 0) < 90 or norm(r.get("title", "")) != nt:
            continue
        credits = [c.get("artist", {}) for c in r.get("artist-credit", []) if isinstance(c, dict)]
        names = {norm(c.get("name", "")) for c in credits} | {norm("".join(c.get("name", "") + c.get("joinphrase", "") for c in r.get("artist-credit", [])))}
        if na not in names and not any(na in n or n in na for n in names if n):
            continue
        fr = r.get("first-release-date", "")
        if not fr[:4].isdigit() or int(fr[:4]) < 1900:
            continue
        mbid = next((c.get("id") for c in credits if norm(c.get("name", "")) == na), credits[0].get("id") if credits else None)
        cands.append(dict(year=int(fr[:4]), n=len(r.get("releases", [])), dis=r.get("disambiguation", ""), artist_mbid=mbid))
    if not cands:
        return dict(status="sin_coincidencia")
    clean = [c for c in cands if not c["dis"]] or cands
    canon = max(clean, key=lambda c: (c["n"], -c["year"]))
    years = sorted({c["year"] for c in clean})
    status = "ok" if years[-1] - years[0] <= 1 else "conflicto"
    out = dict(status=status, year=canon["year"], artist_mbid=canon["artist_mbid"])
    if status == "conflicto":
        out["years"] = years
    return out


def lookup_recording(cache, artist, title):
    key = f"{norm(artist)}|{norm(title)}"
    if key in cache:
        return cache[key]
    q = f'recording:"{esc(title)}" AND artist:"{esc(artist)}"'
    code, data = http_json(f"{MB}/recording?query={urllib.parse.quote(q)}&fmt=json&limit=10", mb=True)
    if code != 200 or data is None:
        consec_err[0] += 1
        stats["mb_errores"] += 1
        if consec_err[0] >= 15:
            raise SystemExit("MusicBrainz falla 15 veces seguidas: se aborta (se guarda lo hecho)")
        return dict(status="error_red")  # no se guarda en caché
    consec_err[0] = 0
    res = pick_recording(artist, title, data.get("recordings", []))
    cache[key] = res
    return res


def lookup_wikidata_qid(cache, mbid):
    if mbid in cache:
        return cache[mbid]
    code, data = http_json(f"{MB}/artist/{mbid}?inc=url-rels&fmt=json", mb=True)
    if code != 200 or data is None:
        return "error"
    qid = None
    for rel in data.get("relations", []):
        if rel.get("type") == "wikidata":
            qid = rel["url"]["resource"].rsplit("/", 1)[-1]
    cache[mbid] = qid
    return qid


def wd_entities(ids, props):
    url = ("https://www.wikidata.org/w/api.php?action=wbgetentities&format=json&languages=en&props="
           + props + "&ids=" + "|".join(ids))
    code, data = http_json(url)
    return (data or {}).get("entities", {}) if code == 200 else {}


def genres_for_qids(qids, cache, labels_cache):
    todo = [q for q in qids if q and q not in cache]
    for i in range(0, len(todo), 50):
        batch = todo[i:i + 50]
        ents = wd_entities(batch, "claims")
        for q in batch:
            claims = ents.get(q, {}).get("claims", {}).get("P136", [])
            cache[q] = [c["mainsnak"]["datavalue"]["value"]["id"] for c in claims
                        if c.get("mainsnak", {}).get("datavalue")]
    need = sorted({g for q in qids if q for g in cache.get(q, []) if g not in labels_cache})
    for i in range(0, len(need), 50):
        batch = need[i:i + 50]
        ents = wd_entities(batch, "labels")
        for g in batch:
            labels_cache[g] = ents.get(g, {}).get("labels", {}).get("en", {}).get("value", "")


def oembed(yt_id):
    code, data = http_json("https://www.youtube.com/oembed?format=json&url="
                           + urllib.parse.quote(f"https://www.youtube.com/watch?v={yt_id}"), retries=2)
    return code, (data or {}).get("author_name", "")


def main():
    seed_path, out_dir = sys.argv[1], sys.argv[2]
    limit = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    rows = list(csv.DictReader(open(seed_path, encoding="utf-8")))
    if limit:
        random.Random(42).shuffle(rows)
        rows = rows[:limit]
    os.makedirs(out_dir, exist_ok=True)
    rec_cache, art_cache = load("mb_recordings.json"), load("mb_artists.json")
    gen_cache, lab_cache = load("wd_genres.json"), load("wd_labels.json")

    t0 = time.time()
    for n, r in enumerate(rows, 1):
        try:
            r.update(lookup_recording(rec_cache, r["artist"], r["title"]))
        except SystemExit:
            save("mb_recordings.json", rec_cache)
            raise
        if n % 50 == 0:
            print(f"año {n}/{len(rows)} ({int(time.time()-t0)} s, errores MB: {stats['mb_errores']})", flush=True)
            save("mb_recordings.json", rec_cache)
    save("mb_recordings.json", rec_cache)

    mbids = sorted({r.get("artist_mbid") for r in rows if r.get("artist_mbid")})
    for n, m in enumerate(mbids, 1):
        lookup_wikidata_qid(art_cache, m)
        if n % 50 == 0:
            print(f"artistas {n}/{len(mbids)}", flush=True)
            save("mb_artists.json", art_cache)
    save("mb_artists.json", art_cache)
    genres_for_qids([art_cache.get(m) for m in mbids], gen_cache, lab_cache)
    save("wd_genres.json", gen_cache)
    save("wd_labels.json", lab_cache)

    for n, r in enumerate(rows, 1):
        q = art_cache.get(r.get("artist_mbid") or "")
        labels = [lab_cache.get(g, "") for g in gen_cache.get(q, [])] if q else []
        r["wd_genres"] = ";".join(l for l in labels if l)
        r["genres"] = "|".join(families_from_labels(labels))
        code, author = oembed(r["yt_id"])
        r["embed"] = {200: "ok", 401: "no_incrustable", 404: "no_existe"}.get(code, f"http_{code}")
        r["oembed_author"] = author
        time.sleep(0.15)

    cols = ["artist", "title", "year", "status", "years", "genres", "wd_genres", "yt_id", "channel", "kind",
            "embed", "oembed_author", "tier", "album"]
    with open(os.path.join(out_dir, "catalog.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            r["years"] = ",".join(map(str, r.get("years", [])))
            w.writerow(r)
    report(rows, out_dir)


def report(rows, out_dir):
    n = len(rows)
    st = Counter(r["status"] for r in rows)
    ok = [r for r in rows if r["status"] in ("ok", "conflicto")]
    withg = [r for r in ok if r["genres"]]
    dec = Counter((r["year"] // 10) * 10 for r in ok)
    fam = Counter(g for r in ok for g in r["genres"].split("|") if g)
    emb = Counter(r["embed"] for r in rows)
    L = [f"# Informe del catálogo ({n} canciones)", "",
         f"- Estado del año: {dict(st)}",
         f"- Con año: {len(ok)} ({100*len(ok)//max(n,1)} %); sin conflicto: {st['ok']} ({100*st['ok']//max(n,1)} %)",
         f"- Con género (de las que tienen año): {len(withg)} ({100*len(withg)//max(len(ok),1)} %)",
         f"- oEmbed: {dict(emb)}", "",
         f"- Por década: {dict(sorted(dec.items()))}",
         f"- Por familia de género: {dict(fam)}", "", "## Sin coincidencia (hasta 40)"]
    L += [f"- {r['artist']} – {r['title']}" for r in rows if r["status"] == "sin_coincidencia"][:40]
    L += ["", "## Conflictos de año (hasta 40)"]
    L += [f"- {r['artist']} – {r['title']}: elegido {r['year']}, candidatos {r['years']}" for r in rows if r["status"] == "conflicto"][:40]
    L += ["", "## Géneros de Wikidata sin traducir a ninguna familia (hasta 40)"]
    L += [f"- {r['artist']}: {r['wd_genres']}" for r in ok if r["wd_genres"] and not r["genres"]][:40]
    open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
