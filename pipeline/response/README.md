# Rédaction de la réponse

**Responsable :** Haryis (en attente de confirmation par Franck)

| | |
|---|---|
| Place | entre l'étape 10 (chemin) et l'étape 11 (traduction vers la langue de l'utilisateur) |
| Lit | `route` ou `error` ; `created_at` (heure de la demande) |
| Écrit | `answer` = `{"text_en"}`, plus `meta` pour un trajet (valeurs canoniques) |
| Erreurs possibles | aucune : un texte est toujours produit |

Le contrat est celui de la rédaction dans le cadrage v1.0 (§5.2). Aujourd'hui, l'orchestrateur rédige lui-même
`answer.text_en` (`_compose_answer`). Ce module en fait une étape à part, testable seule.

## Lancer le module seul

```bash
python -m pipeline.response < tests/response/in_01.json
python -m pipeline.response < tests/response/in_02.json | diff - tests/response/out_02.json
```

## Phrases

- **Trajet** : tous les nœuds du chemin, la distance totale estimée, l'heure de départ (maintenant), l'heure et
  la date d'arrivée estimées avec une vitesse moyenne :

  > Your route: Cotonou, Bohicon, Dassa-Zoumè, Parakou. The estimated total distance is about 415 km. If you
  > leave now (10:00), you will arrive around 16:55 on 11/12/2026, at an average speed of 60 km/h.

  Sous 20 m, la phrase de distance devient *The destination is very close.*
- **Erreurs** : modèles de `pipeline/messages.py`, sans changement. Un code inconnu donne le message générique.

## Heures et vitesse

| | |
|---|---|
| Départ | `created_at` de la demande (UTC), à l'heure du Bénin (UTC+1, sans heure d'été), à la minute ; l'heure courante si `created_at` manque |
| Arrivée | départ + distance / vitesse, à la minute la plus proche (la demi-minute vers le haut) ; la date suit si on change de jour |
| Vitesse moyenne | `TOR_AVERAGE_SPEED_KMH`, **60 km/h par défaut** (hypothèse : routes nationales, traversées de villes comprises) ; une valeur nulle, négative ou illisible arrête le programme au démarrage |
| Formats | heures `HH:MM` (24 h), date `JJ/MM/AAAA` |

`answer.meta` garde les valeurs canoniques, pour que la traduction puisse remettre en forme les heures et la date
dans la langue cible :

```json
"meta": {"departure_time": "2026-12-11T10:00:00+01:00", "arrival_time": "2026-12-11T16:55:00+01:00",
         "average_speed_kmh": 60.0}
```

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
| 01 | trajet long (cas 1 du cadrage) : 4 nœuds, « about 415 km », arrivée 16:55 |
| 02 | trajet court : « about 18 km », arrivée 10:18 |
| 03 | `UNKNOWN_PLACE` : « Lyon » |
| 04 | `NOT_TRIP` |
| 05 | `NO_PATH` |
| 06 | `MISSING_PLACE` |

## Branchement dans l'orchestrateur

Proposé à Franck sous forme de diff (`_phase_d` appelle `response.run` au lieu de `_compose_answer`), pas encore
appliqué.
