"""Construit data/places_benin.csv à partir des deux sources du référentiel (à lancer une fois).

    python -m pipeline.normalization.build_places --hdx ben_admin2.geojson --admin decoupage_territorial_benin.json

Sources (non versionnées, à télécharger) :
    --hdx    HDX « Benin - Subnational Administrative Boundaries » (COD-AB, UN SALB / FAO, 2023, CC BY-IGO),
             fichier ben_admin2.geojson de l'archive GeoJSON : https://data.humdata.org/dataset/cod-ab-ben
    --admin  decoupage_territorial_benin.json (2017, GPL-3.0, non officiel) :
             https://github.com/leplutonien/decoupage_territorial_benin

Départements et communes : noms et codes HDX. Arrondissements et quartiers : noms de la seconde source,
rattachés à la commune HDX du même département. Le rattachement passe par la clé de comparaison, puis par
les mots inclus, puis par la similarité d'édition : aucune table écrite à la main. Les rattachements non
exacts sont affichés pour relecture. Les autres noms d'une commune viennent de ALIASES, ci-dessous.

Ne pas modifier le CSV à la main : la prochaine construction effacerait la modification.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from pipeline.normalization.distance import similarity
from pipeline.normalization.places import PLACES_FILE
from pipeline.referential import key

# Corrections de la source HDX : uniquement les fautes avérées, chacune justifiée.
CORRECTIONS = {
    "Tovikliin": "Toviklin",  # double « i » : la commune s'écrit Toviklin (loi n° 2013-05, INStaD)
    "Oueme": "Ouémé",         # accents absents du seul nom de département qui en porte
}
# Autres noms d'une commune, par identifiant. Seulement des noms réellement employés que la chaîne de correspondance ne
# retrouve pas seule (mesuré) : « Calavi » ou « Kotonou » n'ont pas à y figurer. Repris de data/cities_benin.csv.
ALIASES = {
    "BEN.002.006": ("Nati",),                  # Natitingou, abréviation courante
    "BEN.003.004": ("Whydah", "Glexwe"),       # Ouidah, nom anglais et nom fon
    "BEN.010.008": ("Hogbonou", "Adjatché"),   # Porto-Novo, noms goun et yoruba
}
JOIN_MIN_SIMILARITY = 0.8
FIELDS = ["id", "level", "name", "department", "commune", "arrondissement", "aliases"]


def read_hdx(path: Path) -> list[dict]:
    """Une entrée par commune : code et nom du département, code et nom de la commune."""
    features = json.loads(path.read_text(encoding="utf-8"))["features"]
    return [{"dep_code": f["properties"]["adm1_pcode"],
             "dep": CORRECTIONS.get(f["properties"]["adm1_name"], f["properties"]["adm1_name"]),
             "com_code": f["properties"]["adm2_pcode"],
             "com": CORRECTIONS.get(f["properties"]["adm2_name"], f["properties"]["adm2_name"])}
            for f in features]


def join_commune(name: str, candidates: list[str]) -> tuple[str, str]:
    """Commune HDX correspondant au nom de la seconde source, et la méthode qui l'a trouvée."""
    k = key(name)
    exact = [c for c in candidates if key(c) == k]
    if len(exact) == 1:
        return exact[0], "exacte"
    words = set(k.split())
    inclusion = [c for c in candidates if set(key(c).split()) <= words or words <= set(key(c).split())]
    if len(inclusion) == 1:
        return inclusion[0], "mots inclus"
    scored = sorted(((similarity(k, key(c)), c) for c in candidates), reverse=True)
    if scored[0][0] >= JOIN_MIN_SIMILARITY and (len(scored) == 1 or scored[1][0] < scored[0][0]):
        return scored[0][1], f"similarité {scored[0][0]:.2f}"
    raise ValueError(f"commune « {name} » : aucun rattachement sûr ({scored[:3]})")


def build(hdx: list[dict], admin: list[dict]) -> tuple[list[dict], list[str]]:
    rows, notes = [], []
    departments = {key(c["dep"]): (c["dep_code"], c["dep"]) for c in hdx}
    for dep_code, dep in sorted(set(departments.values())):
        rows.append({"id": dep_code, "level": "departement", "name": dep, "department": dep})
    for c in sorted(hdx, key=lambda c: c["com_code"]):
        rows.append({"id": c["com_code"], "level": "commune", "name": c["com"], "department": c["dep"],
                     "commune": c["com"], "aliases": "|".join(ALIASES.get(c["com_code"], ()))})

    for d in admin:
        dep_code, dep = departments[key(d["lib_dep"])]
        in_dep = {c["com"]: c["com_code"] for c in hdx if c["dep_code"] == dep_code}
        for c in d["communes"]:
            commune, method = join_commune(c["lib_com"], list(in_dep))
            if method != "exacte":
                notes.append(f"{c['lib_com']} -> {commune} ({method})")
            for i, a in enumerate(c["arrondissements"], 1):
                arr_id = f"{in_dep[commune]}.{i:03d}"
                rows.append({"id": arr_id, "level": "arrondissement", "name": a["lib_arrond"], "department": dep,
                             "commune": commune})
                seen = set()
                for j, q in enumerate(a["quartiers"], 1):
                    if key(q["lib_quart"]) in seen:  # même quartier listé deux fois dans un arrondissement
                        notes.append(f"doublon ignoré : {q['lib_quart']} ({a['lib_arrond']}, {commune})")
                        continue
                    seen.add(key(q["lib_quart"]))
                    rows.append({"id": f"{arr_id}.{j:03d}", "level": "quartier", "name": q["lib_quart"],
                                 "department": dep, "commune": commune, "arrondissement": a["lib_arrond"]})
    return rows, notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline.normalization.build_places")
    parser.add_argument("--hdx", type=Path, required=True, help="ben_admin2.geojson (HDX COD-AB)")
    parser.add_argument("--admin", type=Path, required=True, help="decoupage_territorial_benin.json")
    parser.add_argument("--out", type=Path, default=PLACES_FILE)
    args = parser.parse_args(argv)

    rows, notes = build(read_hdx(args.hdx), json.loads(args.admin.read_text(encoding="utf-8")))
    with args.out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, restval="")
        writer.writeheader()
        writer.writerows(rows)
    counts = {level: sum(r["level"] == level for r in rows)
              for level in ("departement", "commune", "arrondissement", "quartier")}
    print(f"{args.out} : {counts}")
    for note in notes:
        print("  " + note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
