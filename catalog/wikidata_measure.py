"""Mide si Wikidata sirve como base del catálogo (sin red). Uso:
python3 wikidata_measure.py wikidata/songs_wd.csv > wikidata/medicion.md
Compara con la lista de referencia (677 años elegidos a mano), con el catálogo actual (años de MusicBrainz)
y con la lista semilla de Kaggle (ids de YouTube)."""
import csv
import os
import sys
from collections import Counter, defaultdict

from common import norm, clean_title, families_from_labels

HERE = os.path.dirname(os.path.abspath(__file__))


def key_variants(performers, title):
    t = norm(clean_title(title)) or norm(title)
    return {(norm(p), t) for p in performers.split("|") if p}


def pct(a, b):
    return f"{100 * a // b} %" if b else "-"


def dec(y):
    return f"{int(y) // 10 * 10}s"


def main():
    wd = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
    idx = defaultdict(list)
    for r in wd:
        for k in key_variants(r["performers"], r["title"]):
            idx[k].append(r)
    seed = list(csv.DictReader(open(os.path.join(HERE, "kaggle_ids.csv"), encoding="utf-8")))
    seed_yt = {(norm(r["artist"]), norm(clean_title(r["title"]))): r["yt_id"] for r in seed}
    for r in wd:
        r["yt_any"] = r["yt_ids"].split("|")[0] if r["yt_ids"] else next(
            (seed_yt[k] for k in key_variants(r["performers"], r["title"]) if k in seed_yt), "")
        r["fams"] = families_from_labels([g for g in r["genres"].split("|") if g])

    L = ["# Medición de Wikidata como base del catálogo", "",
         f"Canciones y singles con fecha, intérprete y 4 o más artículos de Wikipedia: **{len(wd)}**.", "",
         "## Por década", "",
         "| Década | Canciones | Con 8+ artículos | Con vídeo en Wikidata | Con vídeo (Wikidata o Kaggle) | Con grupo de MusicBrainz | Con género (7 familias) | Con idioma |",
         "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    by = defaultdict(list)
    for r in wd:
        by[dec(r["year"])].append(r)
    for d in sorted(by):
        rs = by[d]
        n = len(rs)
        L.append(f"| {d} | {n} | {sum(int(r['sitelinks']) >= 8 for r in rs)} | {pct(sum(bool(r['yt_ids']) for r in rs), n)} | "
                 f"{pct(sum(bool(r['yt_any']) for r in rs), n)} | {pct(sum(bool(r['mb_rg']) for r in rs), n)} | "
                 f"{pct(sum(bool(r['fams']) for r in rs), n)} | {pct(sum(bool(r['langs']) for r in rs), n)} |")
    langs = Counter(l for r in wd for l in (r["langs"].split("|") if r["langs"] else ["(sin idioma)"]))
    L += ["", "## Idioma (P407)", "", ", ".join(f"{l}: {n}" for l, n in langs.most_common(12))]
    usable = [r for r in wd if r["yt_any"]]
    L += ["", "## Canciones utilizables (con año y vídeo)", "",
          f"Total: **{len(usable)}**; por década: " + ", ".join(f"{d}: {n}" for d, n in sorted(Counter(dec(r['year']) for r in usable).items())),
          "Por idioma: " + ", ".join(f"{l}: {n}" for l, n in Counter(
              (r["langs"].split("|")[0] if r["langs"] else "?") for r in usable).most_common(6))]

    # Lista de referencia
    ref = list(csv.DictReader(open(os.path.join(HERE, "reference", "anios_curados_borrador.csv"), encoding="utf-8")))
    res, fails, per = Counter(), [], defaultdict(Counter)
    for r in ref:
        k = (norm(r["Artista"]), norm(clean_title(r["Título"])))
        cands = idx.get(k)
        d = r["Década"]
        per[d]["total"] += 1
        if not cands:
            res["no_esta"] += 1
            continue
        w = min(cands, key=lambda x: int(x["year"]))
        per[d]["esta"] += 1
        per[d]["video"] += bool(w["yt_any"])
        diff = int(w["year"]) - int(r["Año"])
        cat = "exacto" if diff == 0 else "±1" if abs(diff) == 1 else "falla"
        res[cat] += 1
        if cat == "falla":
            fails.append(f"- {r['Artista']} – {r['Título']}: referencia {r['Año']}, Wikidata {w['year']}")
    found = len(ref) - res["no_esta"]
    L += ["", "## Contra la lista de referencia (677 canciones, años elegidos a mano, sin revisar)", "",
          f"- Están en Wikidata: {found} ({pct(found, len(ref))})",
          f"- Año: exacto {res['exacto']} ({pct(res['exacto'], found)}), ±1 {res['±1']} ({pct(res['±1'], found)}), "
          f"falla {res['falla']} ({pct(res['falla'], found)})", "",
          "| Década | Referencia | En Wikidata | Con vídeo |", "| --- | --- | --- | --- |"]
    L += [f"| {d} | {c['total']} | {c['esta']} | {c['video']} |" for d, c in sorted(per.items())]

    # Catálogo actual (MusicBrainz)
    cat_path = os.path.join(HERE, "out", "catalog.csv")
    if os.path.exists(cat_path):
        cmp = Counter()
        for r in csv.DictReader(open(cat_path, encoding="utf-8")):
            cands = idx.get((norm(r["artist"]), norm(clean_title(r["title"]))))
            if not cands or not r["year"]:
                continue
            diff = int(min(int(x["year"]) for x in cands)) - int(r["year"])
            cmp["igual" if diff == 0 else "±1" if abs(diff) == 1 else "Wikidata anterior" if diff < 0 else "Wikidata posterior"] += 1
        L += ["", "## Contra el catálogo actual (años de MusicBrainz)", "", ", ".join(f"{k}: {v}" for k, v in cmp.most_common())]
    L += ["", "## Fallos de año contra la referencia (hasta 40)", ""] + fails[:40]
    print("\n".join(L))


if __name__ == "__main__":
    main()
