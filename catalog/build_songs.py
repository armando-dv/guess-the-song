"""Paso 3 (local o Actions, sin red): del catálogo elegido (select_songs.py) saca songs.json para el juego.
Uso: python3 build_songs.py out/catalog.csv ../songs.json [overrides.csv]

Reglas automáticas (sin revisión manual):
- Fuera lo que YouTube oEmbed no deja incrustar o no existe.
- Fuera lo marcado "excluir" por género (K-pop, Bollywood, etc.; ver common.EXCLUDE_KEYWORDS).
- Fuera lo que no tiene año fiable (estado distinto de "ok").
- Las canciones con año de confianza media van a out/dudas.csv para revisarlas a mano.
- Fuera los vídeos de out/caidos.csv (los escribe check_links.py cada semana).
Correcciones a mano: overrides.csv (columnas yt_id,accion,year,genres,lang,inicio,nuevo_id,nota).
  nuevo_id = otro vídeo de YouTube para esa canción (sustituye al del catálogo).
  accion = incluir | excluir | cambiar (hay que buscar otro vídeo: sale del juego y va a out/cambiar.csv)
           | ok o vacío (solo corrige los campos que tengan valor).
  inicio = segundo en el que empieza a sonar la canción en el juego (campo "s" de songs.json).
Las marcas de la pantalla revisar.html se pasan a overrides.csv con import_marks.py.
El resultado no lleva fechas ni métricas, para que dos ejecuciones iguales den el mismo archivo."""
import csv
import json
import os
import re
import sys
from collections import Counter

from common import GROUPS

OUT_COLS = ["motivo", "artist", "title", "year", "years", "genres", "yt_id", "channel"]


def load_overrides(path):
    if not path or not os.path.exists(path):
        return {}
    return {r["yt_id"].strip(): r for r in csv.DictReader(open(path, encoding="utf-8")) if r.get("yt_id", "").strip()}


def load_caidos(path):
    if not os.path.exists(path):
        return set()
    return {r["yt_id"] for r in csv.DictReader(open(path, encoding="utf-8"))}


def decide(r, ov, caidos=frozenset()):
    """Devuelve (entra, motivo). motivo explica por qué no entra o por qué es dudosa."""
    o = ov.get(r["yt_id"], {})
    acc = (o.get("accion") or "").strip().lower()
    if acc == "excluir":
        return False, "excluida a mano"
    if acc == "cambiar":
        return False, "cambiar vídeo (marcado a mano)"
    if new_id(o):
        if new_id(o) in caidos:
            return False, "vídeo caído (comprobación semanal)"
    elif r["yt_id"] in caidos:
        return False, "vídeo caído (comprobación semanal)"
    elif r.get("embed") != "ok":
        return False, "vídeo no incrustable (" + (r.get("embed") or "sin comprobar") + ")"
    if acc == "incluir":
        return (True, "") if year_of(r, o) else (False, "incluida a mano pero sin año")
    if (r.get("excluir") or "") == "si":
        return False, "contenido excluido por género"
    if o.get("year"):
        return True, ""
    if r.get("status") == "ok" and r.get("year"):
        return True, ""
    if r.get("status") == "media" and r.get("year"):
        return False, "duda: año de confianza media"
    return False, "sin año (" + (r.get("status") or "?") + ")"


def year_of(r, o):
    y = (o.get("year") or r.get("year") or "").strip()
    return int(y) if y.isdigit() else None


def new_id(o):
    v = (o.get("nuevo_id") or "").strip()
    return v if re.fullmatch(r"[\w-]{11}", v) else ""


def start_of(o):
    v = (o.get("inicio") or "").strip()
    return int(float(v)) if v.replace(".", "", 1).isdigit() and float(v) >= 1 else 0


def song(r, o):
    g = (o.get("genres") or r.get("genres") or "").replace(",", "|")
    s = {"id": new_id(o) or r["yt_id"], "a": r["artist"], "t": r["title"], "y": year_of(r, o),
         "g": [x for x in g.split("|") if x in GROUPS],
         "l": (o.get("lang") or r.get("lang") or "").strip()}
    if start_of(o):
        s["s"] = start_of(o)
    return s


def build(rows, ov, caidos=frozenset()):
    songs, out, seen = [], [], set()
    for r in rows:
        if r["yt_id"] in seen:
            continue
        seen.add(r["yt_id"])
        ok, motivo = decide(r, ov, caidos)
        if ok:
            songs.append(song(r, ov.get(r["yt_id"], {})))
        else:
            out.append(dict(r, motivo=motivo))
    songs.sort(key=lambda s: (s["y"], s["a"].lower(), s["t"].lower()))
    return songs, out


def main():
    src, dst = sys.argv[1], sys.argv[2]
    ov = load_overrides(sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "overrides.csv"))
    rows = list(csv.DictReader(open(src, encoding="utf-8")))
    songs, out = build(rows, ov, load_caidos(os.path.join(os.path.dirname(os.path.abspath(src)), "caidos.csv")))
    with open(dst, "w", encoding="utf-8") as f:
        json.dump({"songs": songs}, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    dudas = os.path.join(os.path.dirname(os.path.abspath(src)), "dudas.csv")
    with open(dudas, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLS, extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted((r for r in out if r["motivo"].startswith("duda")), key=lambda r: (r["artist"], r["title"])))
    cambiar = os.path.join(os.path.dirname(os.path.abspath(src)), "cambiar.csv")
    with open(cambiar, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLS + ["nota"], extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted((dict(r, nota=ov.get(r["yt_id"], {}).get("nota", "")) for r in out if r["motivo"].startswith("cambiar")),
                           key=lambda r: (r["artist"], r["title"])))
    motivos = Counter(r["motivo"].split(" (")[0] for r in out)
    dec = Counter(s["y"] // 10 * 10 for s in songs)
    print(f"{len(songs)} canciones en {dst}; fuera {len(out)}: {dict(motivos)}")
    print("Por década:", dict(sorted(dec.items())))
    print("Por familia:", dict(Counter(g for s in songs for g in s["g"])))
    print("Por idioma:", dict(Counter(s["l"] or "?" for s in songs)))


if __name__ == "__main__":
    main()
