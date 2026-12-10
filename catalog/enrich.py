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

from common import UA, norm, clean_title, families_from_labels, is_excluded, song_lang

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


TAG = os.environ.get("CACHE_TAG", "")  # p. ej. "casa": cada ejecución escribe su propio fichero de caché


def _files(name):
    stem = name[:-5]
    if not os.path.isdir(CACHE_DIR):
        return []
    return sorted(f for f in os.listdir(CACHE_DIR) if f == name or (f.startswith(stem + ".") and f.endswith(".json")))


def load(name):
    """Junta el fichero de caché principal y los de otras ejecuciones (mb_recordings.casa.json…)."""
    out = {}
    for f in _files(name):
        out.update(json.load(open(os.path.join(CACHE_DIR, f), encoding="utf-8")))
    return out


def save(name, data):
    os.makedirs(CACHE_DIR, exist_ok=True)
    fname = name[:-5] + "." + TAG + ".json" if TAG else name
    with open(os.path.join(CACHE_DIR, fname), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, sort_keys=True)


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


BAD_DIS = ("live", "remix", "demo", "karaoke", "acoustic", "cover", "instrumental", "unplugged", "session",
           "rehearsal", "alternate", "alternative", "a cappella", "tribute", "medley", "radio")


def match_candidates(artist, title, recs):
    """Se queda con las grabaciones de MusicBrainz que coinciden en título y artista (datos compactos)."""
    na = norm(artist)
    titles = {norm(title), norm(clean_title(title))}
    out = []
    for r in recs:
        if r.get("score", 0) < 85:
            continue
        mt = r.get("title", "")
        if norm(mt) not in titles and norm(clean_title(mt)) not in titles:
            continue
        credits = [c for c in r.get("artist-credit", []) if isinstance(c, dict)]
        names = {norm(c.get("name", "")) for c in credits} | {norm(c.get("artist", {}).get("name", "")) for c in credits}
        names.discard("")
        if na not in names and not any(na in n or n in na for n in names):
            continue
        fr = r.get("first-release-date", "")
        if not fr[:4].isdigit() or int(fr[:4]) < 1900:
            continue
        rels = r.get("releases", [])
        aid = next((c.get("artist", {}).get("id") for c in credits if norm(c.get("name", "")) == na), None) \
            or (credits[0].get("artist", {}).get("id") if credits else None)
        out.append(dict(y=int(fr[:4]), n=len(rels), d=r.get("disambiguation", ""), aid=aid,
                        rt=[x.get("title", "") for x in rels[:6]]))
    return out


BAD_RG = {"Live", "Remix", "Compilation", "DJ-mix", "Mixtape/Street", "Interview", "Demo"}


def pick_year(cands, singles=None):
    """Año de la primera publicación comercial de la grabación (decisión del 10-12-2026).
    1) Grabaciones (MusicBrainz): se ignoran directos, remezclas, etc. y las de una sola publicación
       si hay otras mejor respaldadas; se toma el año más antiguo del resto.
    2) Primer single (grupos de publicación de tipo single, sin directos, remezclas ni recopilatorios):
       la búsqueda de grabaciones solo trae 15 y en las canciones antiguas la original suele quedar fuera
       (solo salen recopilatorios); si el single es anterior, manda el single."""
    base = _pick_recordings(cands)
    good = [x["y"] for x in (singles or []) if not set(x.get("st", [])) & BAD_RG]
    if not good:
        return base
    sy = min(good)
    if "year" not in base:
        return dict(status="media", year=sy, years=[sy], artist_mbid=None, single=sy)
    base["single"] = sy
    if sy < base["year"]:
        base.update(year=sy, status="ok", years=sorted(set(base["years"]) | {sy}))
    elif sy - base["year"] <= 1:
        base["status"] = "ok"
    return base


def _pick_recordings(cands):
    if not cands:
        return dict(status="sin_coincidencia")
    good = [c for c in cands if not any(b in c["d"].lower() for b in BAD_DIS)] or cands
    solid = [c for c in good if c["n"] >= 2] or good
    first = min(solid, key=lambda c: (c["y"], -c["n"]))
    near = [c for c in solid if abs(c["y"] - first["y"]) <= 1]
    status = "ok" if (len(near) >= 2 or first["n"] >= 5) else "media"
    years = sorted({c["y"] for c in solid})
    return dict(status=status, year=first["y"], years=years, artist_mbid=first["aid"])


def pick_recording(artist, title, recs):  # compatibilidad con las pruebas
    return pick_year(match_candidates(artist, title, recs))


def lookup_recording(cache, artist, title):
    key = f"{norm(artist)}|{norm(title)}"
    if key in cache:
        return cache[key]
    q = f'recording:"{esc(title)}" AND artist:"{esc(artist)}"'
    code, data = http_json(f"{MB}/recording?query={urllib.parse.quote(q)}&fmt=json&limit=15", mb=True)
    if code != 200 or data is None:
        consec_err[0] += 1
        stats["mb_errores"] += 1
        if consec_err[0] >= 15:
            raise SystemExit("MusicBrainz falla 15 veces seguidas: se aborta (se guarda lo hecho)")
        return None  # no se guarda en caché: la próxima ejecución lo reintenta
    consec_err[0] = 0
    cache[key] = match_candidates(artist, title, data.get("recordings", []))
    return cache[key]


def match_singles(artist, title, rgs):
    """Grupos de publicación de tipo single que coinciden en título y artista (datos compactos)."""
    na = norm(artist)
    titles = {norm(title), norm(clean_title(title))}
    out = []
    for g in rgs:
        if g.get("score", 0) < 85 or g.get("primary-type") != "Single":
            continue
        if norm(g.get("title", "")) not in titles and norm(clean_title(g.get("title", ""))) not in titles:
            continue
        credits = [c for c in g.get("artist-credit", []) if isinstance(c, dict)]
        names = {norm(c.get("name", "")) for c in credits} | {norm(c.get("artist", {}).get("name", "")) for c in credits}
        names.discard("")
        if na not in names and not any(na in n or n in na for n in names):
            continue
        fr = g.get("first-release-date", "")
        if fr[:4].isdigit() and int(fr[:4]) >= 1900:
            out.append(dict(y=int(fr[:4]), st=g.get("secondary-types", [])))
    return out


def lookup_single(cache, artist, title):
    key = f"{norm(artist)}|{norm(title)}"
    if key in cache:
        return cache[key]
    q = f'releasegroup:"{esc(clean_title(title) or title)}" AND artist:"{esc(artist)}" AND primarytype:single'
    code, data = http_json(f"{MB}/release-group?query={urllib.parse.quote(q)}&fmt=json&limit=25", mb=True)
    if code != 200 or data is None:
        stats["mb_errores"] += 1
        return None
    cache[key] = match_singles(artist, title, data.get("release-groups", []))
    return cache[key]


def needs_single(r):
    """El primer single solo se busca donde la búsqueda de grabaciones falla más: años anteriores a 2005,
    confianza media o sin coincidencia."""
    return r.get("status") in ("media", "sin_coincidencia") or (r.get("year") or 9999) < 2005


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


def _ids(claims, prop):
    return [c["mainsnak"]["datavalue"]["value"]["id"] for c in claims.get(prop, [])
            if c.get("mainsnak", {}).get("datavalue")]


def genres_for_qids(qids, cache, labels_cache, countries):
    """Géneros (P136) y países (P495 país de origen, P27 nacionalidad) de cada artista en Wikidata."""
    todo = [q for q in qids if q and (q not in cache or q not in countries)]
    for i in range(0, len(todo), 50):
        batch = todo[i:i + 50]
        ents = wd_entities(batch, "claims")
        for q in batch:
            if q not in ents:
                continue  # fallo de red: se reintenta en la siguiente ejecución
            claims = ents[q].get("claims", {})
            cache[q] = _ids(claims, "P136")
            countries[q] = _ids(claims, "P495") + _ids(claims, "P27")
    need = sorted({g for q in qids if q for g in cache.get(q, []) + countries.get(q, []) if g not in labels_cache})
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
    if os.environ.get("REVERSE"):
        rows.reverse()  # para trabajar desde el otro extremo que otra ejecución en paralelo
    os.makedirs(out_dir, exist_ok=True)
    rec_cache, art_cache = load("mb_recordings.json"), load("mb_artists.json")
    gen_cache, lab_cache = load("wd_genres.json"), load("wd_labels.json")
    cty_cache = load("wd_countries.json")
    sgl_cache, emb_cache = load("mb_singles.json"), load("yt_oembed.json")

    # El trabajo se reparte en fases por prioridad y todas paran al agotar el presupuesto; lo que falte
    # lo hace la siguiente ejecución (la caché continúa). Se deja margen para oEmbed y guardar.
    t0 = time.time()
    budget = float(os.environ.get("BUDGET_MIN", "230")) * 60
    for n, r in enumerate(rows, 1):
        key = f"{norm(r['artist'])}|{norm(r['title'])}"
        if key not in rec_cache and time.time() - t0 < budget:
            try:
                lookup_recording(rec_cache, r["artist"], r["title"])
            except SystemExit:
                save("mb_recordings.json", rec_cache)
                raise
        r["_key"] = key
        r.update(_pick_recordings(rec_cache[key]) if key in rec_cache else dict(status="pendiente"))
        if n % 50 == 0:
            print(f"año {n}/{len(rows)} ({int(time.time()-t0)} s, errores MB: {stats['mb_errores']})", flush=True)
            save("mb_recordings.json", rec_cache)
    save("mb_recordings.json", rec_cache)

    mbids = sorted({r.get("artist_mbid") for r in rows if r.get("artist_mbid")})
    for n, m in enumerate(mbids, 1):
        if m not in art_cache and time.time() - t0 >= budget:
            continue
        lookup_wikidata_qid(art_cache, m)
        if n % 50 == 0:
            print(f"artistas {n}/{len(mbids)}", flush=True)
            save("mb_artists.json", art_cache)
    save("mb_artists.json", art_cache)
    genres_for_qids([art_cache.get(m) for m in mbids], gen_cache, lab_cache, cty_cache)
    save("wd_genres.json", gen_cache)
    save("wd_countries.json", cty_cache)
    save("wd_labels.json", lab_cache)

    todo = [r for r in rows if r["status"] != "pendiente" and needs_single(r)]
    for n, r in enumerate(todo, 1):
        if r["_key"] not in sgl_cache and time.time() - t0 < budget:
            lookup_single(sgl_cache, r["artist"], r["title"])
        if n % 50 == 0:
            print(f"singles {n}/{len(todo)} ({int(time.time()-t0)} s)", flush=True)
            save("mb_singles.json", sgl_cache)
    save("mb_singles.json", sgl_cache)
    for r in rows:
        if r["status"] != "pendiente":
            mbid = r.get("artist_mbid")
            r.update(pick_year(rec_cache[r["_key"]], sgl_cache.get(r["_key"])))
            r["artist_mbid"] = r.get("artist_mbid") or mbid

    for n, r in enumerate(rows, 1):
        q = art_cache.get(r.get("artist_mbid") or "")
        q = q if q != "error" else None
        labels = [lab_cache.get(g, "") for g in gen_cache.get(q, [])] if q else []
        r["wd_genres"] = ";".join(l for l in labels if l)
        r["genres"] = "|".join(families_from_labels(labels))
        r["excluir"] = "si" if is_excluded(labels) else ""
        r["country"] = ";".join(lab_cache.get(c, "") for c in cty_cache.get(q, [])) if q else ""
        r["lang"] = song_lang(r["title"], [c for c in r["country"].split(";") if c], r["genres"].split("|"))
        # oEmbed se consulta una vez por vídeo; después lo vigila el comprobador semanal (check_links.py)
        if r["yt_id"] not in emb_cache or not emb_cache[r["yt_id"]][0] == "ok":
            code, author = oembed(r["yt_id"])
            if code:  # 0 = fallo de red: se reintenta en la siguiente ejecución
                emb_cache[r["yt_id"]] = [{200: "ok", 401: "no_incrustable", 403: "no_incrustable",
                                          404: "no_existe"}.get(code, f"http_{code}"), author]
            time.sleep(0.15)
        r["embed"], r["oembed_author"] = emb_cache.get(r["yt_id"], ["sin_comprobar", ""])
    save("yt_oembed.json", emb_cache)

    cols = ["artist", "title", "year", "status", "years", "genres", "wd_genres", "yt_id", "channel", "kind",
            "embed", "oembed_author", "excluir", "lang", "country", "tier", "album"]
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
    ok = [r for r in rows if r["status"] in ("ok", "media")]
    withg = [r for r in ok if r["genres"]]
    dec = Counter((r["year"] // 10) * 10 for r in ok)
    fam = Counter(g for r in ok for g in r["genres"].split("|") if g)
    emb = Counter(r["embed"] for r in rows)
    L = [f"# Informe del catálogo ({n} canciones)", "",
         f"- Estado del año: {dict(st)}",
         f"- Con año: {len(ok)} ({100*len(ok)//max(n,1)} %); confianza alta: {st['ok']} ({100*st['ok']//max(n,1)} %)",
         f"- Con género (de las que tienen año): {len(withg)} ({100*len(withg)//max(len(ok),1)} %)",
         f"- oEmbed: {dict(emb)}",
         f"- Año tomado del primer single: {sum(1 for r in ok if r.get('single') == r['year'])}", "",
         f"- Por década: {dict(sorted(dec.items()))}",
         f"- Por familia de género: {dict(fam)}",
         f"- Por idioma: {dict(Counter(r.get('lang') or '?' for r in ok))}",
         f"- Clásicas añadidas (tier 0) por década: {dict(sorted(Counter((r['year'] // 10) * 10 for r in ok if str(r.get('tier')) == '0').items()))}", "", "## Sin coincidencia (hasta 40)"]
    L += [f"- {r['artist']} – {r['title']}" for r in rows if r["status"] == "sin_coincidencia"][:40]
    L += ["", "## Año con confianza media (hasta 40)"]
    L += [f"- {r['artist']} – {r['title']}: elegido {r['year']}, candidatos {r['years']}" for r in rows if r["status"] == "media"][:40]
    L += ["", "## Géneros de Wikidata sin traducir a ninguna familia (hasta 40)"]
    L += [f"- {r['artist']}: {r['wd_genres']}" for r in ok if r["wd_genres"] and not r["genres"]][:40]
    open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
