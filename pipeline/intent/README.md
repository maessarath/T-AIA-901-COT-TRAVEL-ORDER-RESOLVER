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
| `config.py` | Classifieur actif (`BACKEND`), seuil de décision, dossier des modèles |
| `__main__.py` | Lancement isolé en ligne de commande |

Classifieur actuel : `keywords` (factice, repérage de mots-clés FR/EN).
Pour en ajouter un : créer une classe avec `name` et `predict()` dans `classifier.py`,
l'enregistrer dans `_BACKENDS`, puis changer `BACKEND` dans `config.py`.

## Lancer le module seul

```bash
python -m pipeline.intent < tests/intent/in_01.json
```

## Tests

```bash
python -m pytest tests/intent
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
