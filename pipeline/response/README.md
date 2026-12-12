# Rédaction de la réponse

**Responsable :** Haryis (en attente de confirmation par Franck)

| | |
|---|---|
| Place | entre l'étape 10 (chemin) et l'étape 11 (traduction vers la langue de l'utilisateur) |
| Lit | `route` ou `error` ; `created_at` (heure de la demande) |
| Écrit | `answer` = `{"text_en", "text_en_masked"}`, plus `meta` pour un trajet (valeurs canoniques) |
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

Chaque lieu du chemin est remplacé par une balise qui porte son identifiant du référentiel partagé
(`data/places_benin.csv`, livré avec la normalisation). Le nom se déduit de la balise seule : aucune table de
correspondance ne circule avec le texte.

| Champ de `answer` | Contenu |
|---|---|
| `text_en` | phrase lisible, noms en clair |
| `text_en_masked` | même phrase, lieux balisés : le texte à traduire |

```text
text_en         Your route: Cotonou, Bohicon, Dassa-Zoumè, Parakou. The estimated total distance is about 415 km. …
text_en_masked  Your route: <LOC_BEN.008.001>, <LOC_BEN.012.003>, <LOC_BEN.005.002>, <LOC_BEN.004.005>. The …
```

Pour la traduction (étape 11) :

1. traduire `text_en_masked` sans toucher aux balises ;
2. appeler `unmask_places(texte_traduit)` : chaque balise redevient le nom officiel lu dans le référentiel.

`unmask_places` tolère les retouches courantes du traducteur (« < LOC_BEN.008.001 > », « <loc_ben.008.001> »,
« <LOC_BEN_008_001> », « <LOC_BEN. 008. 001> »). Une balise d'identifiant inconnu reste telle quelle, pour que
l'erreur se voie.

Règles :

- seuls les départements et les communes reçoivent une balise (niveaux des nœuds du graphe en v1) ;
- un nom présent à deux niveaux garde le plus large, comme à la normalisation ; deux lieux du même niveau et du même
  nom ne reçoivent pas de balise ;
- un lieu absent du référentiel reste en clair : tant que le graphe n'utilise pas le référentiel, un nœud mal
  orthographié n'est pas protégé ;
- référentiel absent (cette branche seule, avant la fusion avec la normalisation) : aucune balise,
  `text_en_masked` = `text_en`. Les tests utilisent un extrait du référentiel (`tests/response/places_test.csv`).

Les phrases d'erreur ne sont pas balisées : `text_en_masked` = `text_en`. Le nom du champ reste à valider avec
David (étape 11), et la tenue des balises par le modèle de traduction à mesurer sur des phrases de test.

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
