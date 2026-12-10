"""Comprobador de enlaces (GitHub Actions, cada semana): pregunta a YouTube oEmbed por cada vídeo de songs.json.
Uso: python3 check_links.py ../songs.json out
Escribe out/caidos.csv (los vídeos que ya no se pueden incrustar; build_songs.py los deja fuera) y
out/enlaces.md (informe). Sin claves ni cuentas. No guarda métricas de YouTube."""
import csv
import json
import os
import sys
import time
from collections import Counter

from enrich import oembed

MOTIVO = {401: "no_incrustable", 403: "no_incrustable", 404: "no_existe"}


def main():
    src, out_dir = sys.argv[1], sys.argv[2]
    if not os.path.exists(src):
        print("No hay", src, "- nada que comprobar")
        return
    songs = json.load(open(src, encoding="utf-8"))["songs"]
    path = os.path.join(out_dir, "caidos.csv")
    prev = {r["yt_id"]: r for r in csv.DictReader(open(path, encoding="utf-8"))} if os.path.exists(path) else {}
    caidos, dudosos, st = dict(prev), [], Counter()
    for n, s in enumerate(songs, 1):
        code, _ = oembed(s["id"])
        st[code] += 1
        if code in MOTIVO:
            caidos[s["id"]] = dict(yt_id=s["id"], artist=s["a"], title=s["t"], motivo=MOTIVO[code],
                                   desde=prev.get(s["id"], {}).get("desde") or time.strftime("%Y-%m-%d"))
        elif code != 200:
            dudosos.append(f"- {s['a']} – {s['t']} ({s['id']}): HTTP {code}, se vuelve a mirar la próxima semana")
        if n % 200 == 0:
            print(f"{n}/{len(songs)} {dict(st)}", flush=True)
        time.sleep(0.15)
    os.makedirs(out_dir, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["yt_id", "artist", "title", "motivo", "desde"])
        w.writeheader()
        w.writerows(sorted(caidos.values(), key=lambda r: (r["desde"], r["artist"])))
    nuevos = [r for k, r in caidos.items() if k not in prev]
    L = [f"# Comprobación de enlaces ({time.strftime('%Y-%m-%d')})", "",
         f"- Vídeos comprobados: {len(songs)}; respuestas: {dict(st)}",
         f"- Caídos nuevos esta semana: {len(nuevos)}; caídos en total: {len(caidos)}", "",
         "## Caídos nuevos (salen del juego al regenerar songs.json)"]
    L += [f"- {r['artist']} – {r['title']} ({r['yt_id']}): {r['motivo']}" for r in nuevos] or ["- Ninguno"]
    L += ["", "## Respuestas raras (no se quitan)"] + (dudosos or ["- Ninguna"])
    open(os.path.join(out_dir, "enlaces.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L[:5]))


if __name__ == "__main__":
    main()
