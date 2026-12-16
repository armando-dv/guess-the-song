"""Revisión de los vídeos con la API oficial de YouTube (YouTube Data API v3). Sin IA.
Uso (GitHub Actions, flujo "Revisar vídeos con la API de YouTube"):
    YOUTUBE_API_KEY=... python3 yt_api.py ../songs.json out [máximo de búsquedas]

La clave se lee de la variable YOUTUBE_API_KEY (secreto de GitHub), se manda en una cabecera y nunca se
escribe en ningún archivo ni en el registro.

1. Datos de cada vídeo de songs.json y de overrides.csv (videos.list, 1 unidad por cada 50 vídeos): título,
   canal, duración, si es una emisión en directo y si está bloqueado en España. Caché: cache/yt_videos.json.
   No se guardan visualizaciones ni otras métricas.
2. Reglas fijas que marcan los vídeos dudosos -> out/yt_dudas.csv (motivo, título del vídeo, canal, duración).
3. Para los dudosos (y los marcados «cambiar» en overrides.csv), busca alternativas (search.list, 100 unidades
   por búsqueda; el cupo gratuito diario es de 10.000) y las puntúa con reglas fijas -> out/yt_candidatos.csv
   (hasta 3 por canción). Las búsquedas se guardan en cache/yt_search.json: cada ejecución sigue donde lo dejó
   la anterior, así que basta con lanzarlo un día tras otro hasta que no queden pendientes.
"""
import csv
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

API = "https://www.googleapis.com/youtube/v3/"
HERE = os.path.dirname(os.path.abspath(__file__))
REGION = "ES"

# Palabras del título del vídeo que indican que no es la grabación de estudio.
BAD_WORDS = {
    "directo": r"\b(live|en vivo|en directo|ao vivo|dal vivo|concert|concierto|unplugged|tour|festival|session|sessions)\b",
    "versión": r"\b(cover|karaoke|instrumental|remix|re-?mix|\d{4} mix|acoustic|ac[uú]stic[oa]|8d|slowed|sped up|nightcore|tribute|reaction|demo|alternate|early|take \d|version (two|2|1|one))\b",
    "no oficial": r"\b(lyrics?|letra|subtitulad[oa]|traducid[oa]|sub espa[nñ]ol|fan ?made|audio only)\b",
}


# Canales oficiales que no llevan el nombre del artista.
OFFICIAL_CHANNELS = {"Eurovision Song Contest"}


# ---------- API ----------
def api(path, params, key, retries=3):
    """GET a la API. Devuelve (código, json). La clave va en la cabecera X-Goog-Api-Key."""
    url = API + path + "?" + urllib.parse.urlencode(params)
    for i in range(retries):
        req = urllib.request.Request(url, headers={"X-Goog-Api-Key": key, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            try:
                body = json.load(e)
            except Exception:
                body = {}
            if e.code in (500, 502, 503, 504) and i < retries - 1:
                time.sleep(3 * (i + 1))
                continue
            return e.code, body
        except Exception:
            if i < retries - 1:
                time.sleep(3 * (i + 1))
                continue
            return 0, {}
    return 0, {}


def api_error(code, body):
    errs = ((body or {}).get("error") or {}).get("errors") or [{}]
    return f"HTTP {code} {errs[0].get('reason', '')}".strip()


def quota_exceeded(code, body):
    return code == 403 and api_error(code, body).endswith(("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"))


def iso_seconds(d):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m:
        return 0
    dd, h, mi, s = (int(x or 0) for x in m.groups())
    return ((dd * 24 + h) * 60 + mi) * 60 + s


def video_info(item):
    sn, cd, st = item.get("snippet", {}), item.get("contentDetails", {}), item.get("status", {})
    rr = cd.get("regionRestriction") or {}
    blocked = REGION in (rr.get("blocked") or []) or ("allowed" in rr and REGION not in rr["allowed"])
    return {"title": sn.get("title", ""), "channel": sn.get("channelTitle", ""), "channel_id": sn.get("channelId", ""),
            "dur": iso_seconds(cd.get("duration")), "live": sn.get("liveBroadcastContent") in ("live", "upcoming"),   # los estrenos también traen liveStreamingDetails
            "embeddable": bool(st.get("embeddable", True)), "blocked_es": blocked, "category": sn.get("categoryId", "")}


def fetch_videos(ids, key, cache):
    """Rellena cache[id] para los ids que falten (50 por petición). Los que la API no devuelve no existen."""
    todo = [i for i in dict.fromkeys(ids) if i not in cache]
    for k in range(0, len(todo), 50):
        part = todo[k:k + 50]
        code, body = api("videos", {"part": "snippet,contentDetails,status,liveStreamingDetails", "id": ",".join(part), "maxResults": 50}, key)
        if code != 200:
            print("videos.list:", api_error(code, body))
            if quota_exceeded(code, body):
                return False
            continue
        got = {it["id"]: video_info(it) for it in body.get("items", [])}
        for vid in part:
            cache[vid] = got.get(vid, {"missing": True})
    return True


# ---------- reglas ----------
def norm(s):
    s = re.sub(r"[\'\u2019.]", "", str(s or ""))           # can't = can’t, Y.M.C.A. = YMCA
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def core_title(t):
    """Título sin lo que va entre paréntesis o tras un guion (versiones, remasters, «feat.»)."""
    t = re.sub(r"[\(\[].*?[\)\]]", " ", str(t or ""))
    t = re.split(r"\s[-–]\s|\bfeat\.?\b|\bft\.?\b", t)[0]
    return norm(t)


def channel_kind(channel, artist):
    c = norm(channel)
    if str(channel).endswith(" - Topic"):
        return "topic"
    if "vevo" in c.replace(" ", ""):
        return "vevo"
    a = norm(artist).replace(" ", "")
    a = a[3:] if a.startswith("the") else a
    cc = c.replace(" ", "")
    if a and cc and (a[:8] in cc or cc in a):
        return "artista"
    return "otro"


def artist_seen(info, artist):
    """¿Aparece alguno de los intérpretes en el título del vídeo o en el canal?"""
    where = (norm(info.get("title")) + " " + norm(info.get("channel"))).replace(" ", "")
    for a in re.split(r"\s*(?:&|,|\band\b|\by\b|\bfeat\.?|\bft\.?|\bwith\b|/)\s*", str(artist or "")):
        a = norm(a).replace(" ", "")
        a = a[3:] if a.startswith("the") and len(a) > 6 else a
        if len(a) >= 3 and a[:10] in where:
            return True
    return False


def flags(info, artist, title):
    """Motivos por los que un vídeo es dudoso (lista vacía = parece bueno)."""
    if not info or info.get("missing"):
        return ["no existe"]
    out = []
    vt = norm(info["title"])
    song = norm(title)
    for name, rx in BAD_WORDS.items():
        if re.search(rx, vt) and not re.search(rx, song):     # «Live Forever» no es un directo
            out.append(name)
    if info.get("live"):
        out.append("directo")
    if not info.get("embeddable", True):
        out.append("no incrustable")
    if info.get("blocked_es"):
        out.append("bloqueado en España")
    d = info.get("dur", 0)
    if d and d < 90:
        out.append("muy corto")
    elif d > 420:
        out.append("muy largo")
    if not artist_seen(info, artist):
        out.append("artista distinto")
    if channel_kind(info["channel"], artist) == "otro" and info["channel"] not in OFFICIAL_CHANNELS:
        out.append("canal no oficial")
    ct = core_title(title)
    if ct and ct.replace(" ", "") not in vt.replace(" ", ""):
        out.append("título distinto")
    return list(dict.fromkeys(out))


def score(info, artist, title):
    """Puntos de un candidato: más es mejor. Por debajo de 0 no se propone."""
    if not info or info.get("missing") or not info.get("embeddable", True) or info.get("blocked_es"):
        return -99
    vt, ct = norm(info["title"]), core_title(title)
    kind = channel_kind(info["channel"], artist)
    if kind == "topic":
        # En «- Topic» el título del vídeo es el de la canción y el canal es el del artista.
        p = 10 if norm(artist)[:8] in norm(info["channel"]) else 2
    else:
        p = {"vevo": 6, "artista": 5, "otro": 0}[kind]
        if norm(artist)[:8] not in vt and kind == "otro":
            p -= 3
    p += 3 if ct and ct.replace(" ", "") in vt.replace(" ", "") else -5
    if re.search(r"\b(official audio|audio oficial|audio)\b", vt):
        p += 2
    if re.search(r"\b(remaster(ed)?|remasterizad[oa])\b", vt):
        p += 0                                                 # mismo audio, mismo año
    for name in ("directo", "versión", "no oficial"):
        if re.search(BAD_WORDS[name], vt) and not re.search(BAD_WORDS[name], norm(title)):
            p -= 8
    if info.get("live"):
        p -= 8
    d = info.get("dur", 0)
    if d < 90 or d > 480:
        p -= 4
    return p


# ---------- programa ----------
def load_json(path):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return {}


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        f.write("\n")


def main():
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not key:
        sys.exit("Falta el secreto YOUTUBE_API_KEY (Settings > Secrets and variables > Actions).")
    songs_path, out = sys.argv[1], sys.argv[2]
    max_search = int(sys.argv[3]) if len(sys.argv) > 3 else 90
    os.makedirs(out, exist_ok=True)
    vcache_path, scache_path = os.path.join(HERE, "cache", "yt_videos.json"), os.path.join(HERE, "cache", "yt_search.json")
    vcache, scache = load_json(vcache_path), load_json(scache_path)

    songs = [dict(id=s["id"], a=s["a"], t=s["t"], y=s["y"]) for s in json.load(open(songs_path, encoding="utf-8"))["songs"]]
    # Los marcados «cambiar» ya no están en songs.json: se buscan con los datos de catalog.csv.
    ov_path = os.path.join(HERE, "overrides.csv")
    ov = {r["yt_id"]: r for r in csv.DictReader(open(ov_path, encoding="utf-8"))} if os.path.exists(ov_path) else {}
    cat_path = os.path.join(HERE, "out", "catalog.csv")
    cat = {r["yt_id"]: r for r in csv.DictReader(open(cat_path, encoding="utf-8"))} if os.path.exists(cat_path) else {}
    have = {s["id"] for s in songs}
    for vid, r in ov.items():
        if (r.get("accion") or "").strip() == "cambiar" and vid not in have and vid in cat:
            c = cat[vid]
            songs.append(dict(id=vid, a=c["artist"], t=c["title"], y=int(c["year"] or 0), cambiar=True))

    ok = fetch_videos([s["id"] for s in songs], key, vcache)
    save_json(vcache_path, vcache)
    if not ok:
        sys.exit("Cupo diario de la API agotado; vuelve a lanzarlo mañana.")

    dudas = []
    for s in songs:
        f = flags(vcache.get(s["id"]), s["a"], s["t"])
        if s.get("cambiar"):
            f = ["marcado a mano"] + f
        if f:
            info = vcache.get(s["id"]) or {}
            dudas.append(dict(yt_id=s["id"], artist=s["a"], title=s["t"], year=s["y"], motivo="; ".join(f),
                              video_title=info.get("title", ""), channel=info.get("channel", ""), dur=info.get("dur", "")))
    # Primero lo más grave: marcado a mano, no existe, directo, versión...
    order = ["marcado a mano", "no existe", "artista distinto", "no incrustable", "bloqueado en España", "directo", "versión", "no oficial",
             "título distinto", "canal no oficial", "muy largo", "muy corto"]
    rank = lambda d: min(order.index(m) for m in d["motivo"].split("; ") if m in order)
    dudas.sort(key=lambda d: (rank(d), d["year"], d["artist"]))
    with open(os.path.join(out, "yt_dudas.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["yt_id", "artist", "title", "year", "motivo", "video_title", "channel", "dur"])
        w.writeheader()
        w.writerows(dudas)

    # Búsquedas: solo para los dudosos que aún no se han buscado, en el orden de gravedad.
    done, stop = 0, False
    for d in dudas:
        if done >= max_search:
            break
        q = f'{d["artist"]} {core_title(d["title"]) or d["title"]}'
        if q in scache:
            continue
        code, body = api("search", {"part": "id", "q": q, "type": "video", "maxResults": 8, "videoEmbeddable": "true",
                                    "regionCode": REGION, "videoCategoryId": "10"}, key)
        if code != 200:
            print("search.list:", api_error(code, body))
            stop = quota_exceeded(code, body)
            break
        scache[q] = [it["id"]["videoId"] for it in body.get("items", []) if it.get("id", {}).get("videoId")]
        done += 1
    save_json(scache_path, scache)
    ok = fetch_videos([v for d in dudas for v in scache.get(f'{d["artist"]} {core_title(d["title"]) or d["title"]}', [])], key, vcache)
    save_json(vcache_path, vcache)

    rows, pend = [], 0
    for d in dudas:
        q = f'{d["artist"]} {core_title(d["title"]) or d["title"]}'
        if q not in scache:
            pend += 1
            continue
        cands = [(score(vcache.get(v), d["artist"], d["title"]), v) for v in scache[q] if v != d["yt_id"]]
        cands = sorted((c for c in cands if c[0] >= 0), reverse=True)[:3]
        for p, v in cands:
            info = vcache[v]
            rows.append(dict(yt_id=d["yt_id"], cand_id=v, puntos=p, cand_title=info["title"], cand_channel=info["channel"], cand_dur=info["dur"]))
    with open(os.path.join(out, "yt_candidatos.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["yt_id", "cand_id", "puntos", "cand_title", "cand_channel", "cand_dur"])
        w.writeheader()
        w.writerows(rows)

    from collections import Counter
    motivos = Counter(m for d in dudas for m in d["motivo"].split("; "))
    lines = ["# Revisión de vídeos con la API de YouTube", "",
             f"- Vídeos revisados: {len(songs)}",
             f"- Dudosos: {len(dudas)} (detalle en yt_dudas.csv)",
             f"- Búsquedas hechas en esta ejecución: {done}; dudosos sin buscar todavía: {pend}",
             f"- Canciones con alternativa propuesta: {len({r['yt_id'] for r in rows})} (yt_candidatos.csv)", "",
             "| Motivo | Vídeos |", "| --- | --- |"] + [f"| {m} | {n} |" for m, n in motivos.most_common()]
    if stop:
        lines += ["", "El cupo diario de la API se agotó: vuelve a lanzarlo mañana para seguir."]
    open(os.path.join(out, "yt_informe.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
