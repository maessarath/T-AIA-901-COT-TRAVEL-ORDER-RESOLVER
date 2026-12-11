# Données

| Fichier | Contenu | Origine |
|---|---|---|
| `places_benin.csv` | localités du Bénin : `name, name_fr, alt_names, place, lat, lon, osm_id` | générée depuis OpenStreetMap |
| `places_benin.meta.json` | source, date de la carte, MD5 du `.pbf`, nombre de localités | générée avec la table |
| `osm/benin-latest.osm.pbf` | carte OSM complète du Bénin (hors git) | [Geofabrik](https://download.geofabrik.de/africa/benin.html) |
| `cities_benin.csv`, `edges_benin.csv` | ancien référentiel de démarrage | saisi à la main |
| `messages/` | audio des messages fixes | — |

## Localités OSM

- Types retenus (`place`) : `city`, `town`, `village`, `suburb`, `quarter`, `hamlet`, `neighbourhood`.
- `alt_names` regroupe `alt_name`, `old_name` et `official_name`, séparés par `|`.
- Coordonnées en degrés décimaux WGS 84.
- La date de la carte utilisée est dans `places_benin.meta.json`.

`places_benin.csv` est la **référence commune** de l'équipe : la carte `latest` change chaque jour,
donc la table n'est régénérée que par Aristofane (étape 8) :

```bash
python tools/osm_download.py          # data/osm/benin-latest.osm.pbf, vérifié par MD5
python -m pipeline.geodata build      # data/places_benin.csv + data/places_benin.meta.json
```

## Licence

Données © contributeurs OpenStreetMap, disponibles sous licence
[Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/).
