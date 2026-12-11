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
- Un nom présent plusieurs fois (départ repris en étape `via`) n'apparaît qu'une fois.
- `via` donné comme texte seul (`"Bohicon"`) compte comme une étape.
- Aucun accès réseau pendant une demande.

## Réponses possibles

Le module renvoie toujours l'objet de requête, sans lever d'exception. Il y a 6 réponses possibles.
La colonne « Ce que lit l'utilisateur » est le texte rédigé en phase D (`pipeline/messages.py`),
traduit ensuite dans sa langue.

| # | Situation | `status` | `error.code` | `error.message` | `positions` | Ce que lit l'utilisateur |
|---|---|---|---|---|---|---|
| 1 | Tous les noms sont trouvés | `running` | — | — | complet + `meta` | l'itinéraire (étape 10) |
| 2 | Un nom est absent de la table | `error` | `UNKNOWN_PLACE` | `No position for '<nom>'.` | positions trouvées avant ce nom | I do not know the city "&lt;nom&gt;" in Benin. Please check the name. |
| 3 | Un nom est vide, `null` ou n'est pas un texte | `error` | `UNKNOWN_PLACE` | `No position for '<valeur>'.` | absent | I do not know the city "None" in Benin. Please check the name. |
| 4 | `normalized` absent ou n'est pas un objet | `error` | `UNKNOWN_PLACE` | `No places to locate.` | absent | I do not know the city "?" in Benin. Please check the name. |
| 5 | `data/places_benin.csv` absent | `error` | `INTERNAL_ERROR` | `Places table missing: run 'python -m pipeline.geodata build'.` | absent | An error occurred. Please try again. |
| 6 | Table ou `meta.json` illisible | `error` | `INTERNAL_ERROR` | `Places table unreadable: <détail>.` | absent | An error occurred. Please try again. |

Dans tous les cas d'erreur, `error.step` vaut `8` et l'orchestrateur passe directement à la phase D.
Les cas 3 à 6 ne se produisent que si une étape précédente ou les données sont défectueuses.

### 1 · Succès

```json
"status": "running",
"error": null,
"positions": {
  "Cotonou": {"lat": 6.367695, "lon": 2.425251},
  "Abomey-Calavi": {"lat": 6.453864, "lon": 2.354245},
  "meta": {
    "source": "osm-geofabrik",
    "map_date": "2026-12-11",
    "picked": {
      "Cotonou": {"osm_id": 1776467369, "place": "city", "candidates": 1},
      "Abomey-Calavi": {"osm_id": 1660451359, "place": "city", "candidates": 2}
    }
  }
}
```

`meta` n'est pas un lieu : pour parcourir les positions, ignorer cette clé.

| Champ de `meta` | Sens |
|---|---|
| `source` | origine des coordonnées (`osm-geofabrik`) |
| `map_date` | date de la carte OSM utilisée (`data/places_benin.meta.json`) |
| `picked.<nom>.osm_id` | identifiant OSM du nœud retenu |
| `picked.<nom>.place` | type de lieu retenu |
| `picked.<nom>.candidates` | nombre de localités portant ce nom ; `> 1` = homonyme départagé |

### 2 · Nom absent de la table

```json
"status": "error",
"error": {"code": "UNKNOWN_PLACE", "step": 8, "message": "No position for 'Lyon'.", "details": {"place": "Lyon"}},
"positions": {"Cotonou": {"lat": 6.367695, "lon": 2.425251}}
```

### 3 · Nom vide ou invalide

```json
"status": "error",
"error": {"code": "UNKNOWN_PLACE", "step": 8, "message": "No position for 'None'.", "details": {"place": null}}
```

### 4 · `normalized` absent ou invalide

```json
"status": "error",
"error": {"code": "UNKNOWN_PLACE", "step": 8, "message": "No places to locate."}
```

### 5 · Table absente

```json
"status": "error",
"error": {"code": "INTERNAL_ERROR", "step": 8, "message": "Places table missing: run 'python -m pipeline.geodata build'."}
```

### 6 · Table illisible

```json
"status": "error",
"error": {"code": "INTERNAL_ERROR", "step": 8, "message": "Places table unreadable: could not convert string to float: 'abc'."}
```

## Lancer le module seul

```bash
python -m pipeline.positions < tests/positions/in_01.json
```

## Tests

```bash
python -m pytest tests/test_positions.py
```

Paires d'exemples : `tests/positions/in_XX.json` / `out_XX.json`.
