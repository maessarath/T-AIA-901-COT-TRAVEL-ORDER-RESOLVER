# Étape 5 · Est-ce un trajet ?

**Responsable :** Ruth

| | |
|---|---|
| Lit | translation_en.text |
| Écrit | intent = {"is_trip", "score", "meta"} |
| Erreurs possibles | NOT_TRIP, INTERNAL_ERROR |

`score` est la confiance dans la décision prise (et non la probabilité « trajet ») :
`{"is_trip": false, "score": 0.95}` signifie « sûr à 95 % que ce n'est pas un trajet ».

## Organisation

| Fichier | Rôle |
|---|---|
| `__init__.py` | `run(req)` : lit le texte, appelle le classifieur, écrit le bloc `intent`, signale les erreurs |
| `classifier.py` | Les classifieurs, tous derrière la même interface `predict(text) -> (is_trip, score)` |
| `config.py` | Classifieur actif (`BACKEND`), modèle et version, longueur maximale, seuil de décision |
| `build_dataset.py` | Génère le dataset d'entraînement (`data/intent/`) |
| `regen_tests.py` | Régénère les sorties attendues des tests après un changement de modèle |
| `__main__.py` | Lancement isolé en ligne de commande |

## Modèle

Classifieur actif : `transformer`, un DistilBERT (`distilbert-base-uncased`) fine-tuné sur le dataset v2.

- Source : [R8th/travel-intent-distilbert](https://huggingface.co/R8th/travel-intent-distilbert), dépôt public,
  version figée `v2` (`MODEL_REPO`, `MODEL_REVISION` dans `config.py`).
- Chargement : une seule fois, au premier appel de `run()`. Le premier lancement sur une machine
  télécharge le modèle (environ 255 Mo), mis ensuite en cache (`~/.cache/huggingface`).
- Sans réseau : copier le modèle dans `models/intent/` (dossier exclu de Git) ; s'il contient un
  `config.json`, il est utilisé à la place du Hub.
- Décision : `is_trip` vaut vrai si la probabilité « trip » atteint `THRESHOLD` (0,5) ; `score` est la
  probabilité de la classe retenue.
- Dépendances : `torch` et `transformers` (voir `requirements.txt`). Sans elles, le module renvoie
  `INTERNAL_ERROR` ; `BACKEND = "keywords"` permet de travailler sans modèle.

## Lancer le module seul

```bash
python -m pipeline.intent < tests/intent/in_01.json
```

## Tests

```bash
python -m pytest tests/intent           # sautés avec la raison si le modèle n'est pas disponible
python -m pipeline.intent.regen_tests   # après un changement de modèle, puis relire git diff
```

| Paire | Texte (translation_en) | Attendu |
|---|---|---|
| 01 | I want to go to Parakou from Cotonou. | trajet |
| 02 | How can I get to Natitingou from Parakou? | trajet (entrée anglaise, traduction sautée) |
| 03 | I would like to go from Porto-Novo to Abomey tomorrow morning. | trajet |
| 04 | What will the weather be like tomorrow? | NOT_TRIP |
| 05 | I live in Cotonou. | NOT_TRIP (ville sans trajet) |
| 06 | I want to go to Parakou. | trajet (destination seule : l'étape 6 signalera MISSING_PLACE) |
| 07 | *(texte vide)* | INTERNAL_ERROR (garde défensive) |
