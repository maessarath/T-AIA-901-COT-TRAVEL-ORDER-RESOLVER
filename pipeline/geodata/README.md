# Carte OSM du Bénin (partagée)

**Responsable :** Aristofane

Transforme la carte OpenStreetMap du Bénin en tables simples, utilisables par toute l'équipe
sans relire la carte brute.

## Utiliser la table des localités

```python
from pipeline.geodata import places, places_meta

places()["Cotonou"]   # [{"name": "Cotonou", "place": "city", "lat": ..., "lon": ..., "osm_id": ..., ...}]
places_meta()         # {"source": ..., "map_date": ..., "md5": ..., "count": ...}
```

`places()` renvoie, pour chaque nom, la liste des localités qui le portent (homonymes possibles).
La lecture n'a besoin ni de la carte brute ni de `osmium`.

## Régénérer la table

```bash
python tools/osm_download.py          # télécharge la carte dans data/osm/ (hors git)
python -m pipeline.geodata build      # écrit data/places_benin.csv et data/places_benin.meta.json
```

Seul le responsable régénère la table, pour que tout le monde travaille sur la même version.

## Fichiers

| Fichier | Rôle |
|---|---|
| `__init__.py` | chemins, `places()`, `places_meta()` |
| `table.py` | format de la table : localités retenues, colonnes, lecture et écriture |
| `extract.py` | lecture de la carte `.osm.pbf` avec `osmium`, construction de la table |

Plus tard, les routes pourront être extraites ici aussi (graphe, étape 9).
