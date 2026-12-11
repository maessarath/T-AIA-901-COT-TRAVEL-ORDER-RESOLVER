# Rédaction de la réponse

**Responsable :** Haryis (en attente de confirmation par Franck)

| | |
|---|---|
| Place | entre l'étape 10 (chemin) et l'étape 11 (traduction vers la langue de l'utilisateur) |
| Lit | `route` ou `error` |
| Écrit | `answer` = `{"text_en"}` |
| Erreurs possibles | aucune : un texte est toujours produit |

Le contrat est celui de la rédaction dans le cadrage v1.0 (§5.2). Aujourd'hui, l'orchestrateur rédige lui-même
`answer.text_en` (`_compose_answer`). Ce module en fait une étape à part, testable seule.

## Lancer le module seul

```bash
python -m pipeline.response < tests/response/in_01.json
python -m pipeline.response < tests/response/in_02.json | diff - tests/response/out_02.json
```

## Phrases

- Trajet : `Your route: {path} ({distance}).` La phrase est identique à celle de l'orchestrateur pour les
  distances entières au-delà de 10 km (« about 415 km »).
- Erreurs : modèles de `pipeline/messages.py`, sans changement. Un code inconnu donne le message générique.

## Distances

On **arrondit d'abord**, puis on choisit l'expression sur la valeur arrondie.

1. Le pas dépend de la valeur brute : 10 m sous 100 m, 50 m sous 1 km, 0,5 km sous 10 km, 1 km au-delà.
   La moitié est arrondie vers le haut.
2. L'expression dépend de la valeur arrondie :

| Valeur arrondie | Expression | Exemple |
|---|---|---|
| moins de 20 m | `very close` | 14 m → 10 m → « very close » |
| de 20 m à 1 km | `about N metres` | 18 m → 20 m → « about 20 metres » |
| 1 km et plus | `about N km` | 980 m → 1000 m → « about 1 km » ; 1,25 km → « about 1.5 km » |

Les bornes sont testées dans `tests/test_response.py`.

## Noms de lieux protégés pendant la traduction

`mask_places(text, places)` remplace chaque nom de lieu par `<LOC_1>`, `<LOC_2>`… dans l'ordre d'apparition et
renvoie la table de correspondance. `unmask_places(text, loc_map)` réinsère les noms après la traduction, même si
le traducteur a modifié l'écriture du marqueur (« < LOC_1 > », « <loc_1> »).

```python
mask_places("Your route: Cotonou, Abomey-Calavi (about 18 km).", ["Cotonou", "Abomey-Calavi"])
# ("Your route: <LOC_1>, <LOC_2> (about 18 km).", {"<LOC_1>": "Cotonou", "<LOC_2>": "Abomey-Calavi"})
```

Ces fonctions ne sont pas encore appelées par `run()` : les champs du bloc `answer` qui porteraient le texte
masqué et la table (par exemple `text_en_masked` et `loc_map`) restent à valider avec David (étape 11). Le contrat
ne change donc pas.

## Exemples de test

| Paire | Cas |
|---|---|
| 01 | trajet long (cas 1 du cadrage) : « about 415 km » |
| 02 | trajet court : « about 18 km » |
| 03 | `UNKNOWN_PLACE` : « Lyon » |
| 04 | `NOT_TRIP` |
| 05 | `NO_PATH` |
| 06 | `MISSING_PLACE` |

## Branchement dans l'orchestrateur

Proposé à Franck sous forme de diff (`_phase_d` appelle `response.run` au lieu de `_compose_answer`), pas encore
appliqué.
