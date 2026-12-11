# Étape 8 · Positions

**Responsable :** Aristofane

| | |
|---|---|
| Lit | normalized |
| Écrit | positions |
| Erreurs possibles | UNKNOWN_PLACE, INTERNAL_ERROR |

## Fonctionnement

Pour chaque nom officiel reçu (départ, étapes `via`, destination), le module cherche la localité
dans `data/places_benin.csv`, la table extraite de la carte OSM du Bénin (voir `pipeline/geodata`).

```json
"normalized": {"departure": "Cotonou", "destination": "Parakou", "via": []}

"positions": {
  "Cotonou": {"lat": 6.367695, "lon": 2.425251},
  "Parakou": {"lat": 9.340016, "lon": 2.627826},
  "meta": {
    "source": "osm-geofabrik",
    "map_date": "2026-12-11",
    "picked": {
      "Cotonou": {"osm_id": 1776467369, "place": "city", "candidates": 1},
      "Parakou": {"osm_id": 308813067, "place": "city", "candidates": 1}
    }
  }
}
```

- **Recherche exacte** sur le nom : la normalisation (étape 7) fournit le nom officiel tel qu'il
  figure dans `data/places_benin.csv`. Pas de casse ignorée ni d'alias ici.
- **Homonymes** : on retient le type de lieu le plus important
  (`city` > `town` > `village` > `suburb` > `quarter` > `hamlet` > `neighbourhood`), puis le plus petit `osm_id`.
  `meta.picked.<nom>.candidates > 1` signale qu'un choix a été fait.
- **Erreurs** : nom absent de la table → `UNKNOWN_PLACE` ; table absente → `INTERNAL_ERROR`
  (lancer `python -m pipeline.geodata build`).
- Aucun accès réseau pendant une demande.

## Lancer le module seul

```bash
python -m pipeline.positions < tests/positions/in_01.json
```

## Tests

```bash
python -m pytest tests/test_positions.py
```

Paires d'exemples : `tests/positions/in_XX.json` / `out_XX.json`.
