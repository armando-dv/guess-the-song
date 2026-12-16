"""Pasa las marcas exportadas desde revisar.html a overrides.csv (sin red).
Uso: python3 catalog/import_marks.py marcas.csv [catalog/overrides.csv]

Cada fila del archivo de marcas (yt_id,accion,inicio,nota,...) sustituye a la de ese vídeo en overrides.csv:
accion, inicio, nuevo_id (otro vídeo) y nota se reescriben; year solo si la marca trae «anio» (año correcto);
genres y lang se conservan. Si un vídeo aparece varias veces,
gana la marca más reciente (columna marcado). Después hay que ejecutar build_songs.py (o el flujo
"Catálogo de canciones") para regenerar songs.json."""
import csv
import os
import re
import sys

COLS = ["yt_id", "accion", "year", "genres", "lang", "inicio", "nuevo_id", "nota"]
ACCIONES = {"ok", "cambiar", "excluir", "incluir", ""}


def read_marks(path):
    marks = {}
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        vid = (r.get("yt_id") or "").strip()
        acc = (r.get("accion") or "").strip().lower()
        if not re.fullmatch(r"[\w-]{11}", vid) or acc not in ACCIONES:
            continue
        old = marks.get(vid)
        if old and (old.get("marcado") or "") > (r.get("marcado") or ""):
            continue
        marks[vid] = r
    return marks


def merge(overrides, marks):
    """overrides: dict yt_id -> fila. Devuelve el dict actualizado (las marcas sobrescriben)."""
    out = {k: dict(v) for k, v in overrides.items()}
    for vid, m in marks.items():
        row = out.get(vid, {c: "" for c in COLS})
        row["yt_id"] = vid
        row["accion"] = (m.get("accion") or "").strip().lower()
        ini = (m.get("inicio") or "").strip()
        row["inicio"] = str(int(float(ini))) if re.fullmatch(r"\d+(\.\d+)?", ini) and float(ini) >= 1 else ""
        row["nota"] = (m.get("nota") or "").strip()
        nid = (m.get("nuevo_id") or "").strip()
        row["nuevo_id"] = nid if re.fullmatch(r"[\w-]{11}", nid) else ""
        anio = (m.get("anio") or "").strip()
        if re.fullmatch(r"(19|20)\d\d", anio):
            row["year"] = anio
        out[vid] = row
    return out


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "overrides.csv")
    ov = {}
    if os.path.exists(dst):
        ov = {r["yt_id"].strip(): r for r in csv.DictReader(open(dst, encoding="utf-8")) if (r.get("yt_id") or "").strip()}
    marks = read_marks(src)
    ov = merge(ov, marks)
    with open(dst, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(ov.values(), key=lambda r: r["yt_id"]))
    print(f"{len(marks)} marcas aplicadas; {len(ov)} filas en {dst}")


if __name__ == "__main__":
    main()
