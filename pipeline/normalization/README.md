# Étape 7 · Normalisation des noms

**Responsable :** Haryis

| | |
|---|---|
| Lit | `places` |
| Écrit | `normalized` = `{"departure", "destination", "via", "meta"}` |
| Erreurs possibles | `UNKNOWN_PLACE` ; `AMBIGUOUS_PLACE` si la désambiguïsation est activée |

Ramène chaque lieu extrait à l'étape 6 au **nom officiel** du référentiel des lieux du Bénin
(`data/places_benin.csv`) : « kotonou », « COTONOU » ou « Kotonu » deviennent `Cotonou`.

## Référentiel et niveau

| Niveau | Nombre | Source |
|---|---|---|
| `departement` | 12 | [HDX COD-AB Bénin](https://data.humdata.org/dataset/cod-ab-ben) (UN SALB / FAO, 2023, CC BY-IGO) |
| `commune` | 77 | idem : noms officiels accentués et codes (`BEN.008.001` pour Cotonou) |
| `arrondissement` | 546 | [leplutonien/decoupage_territorial_benin](https://github.com/leplutonien/decoupage_territorial_benin) (2017, GPL-3.0, **non officiel**) |
| `quartier` | 5 303 | idem (quartiers de ville et villages) |

| Réglage | Valeurs | Défaut | Effet |
|---|---|---|---|
| `TOR_PLACE_LEVEL` | `departement`, `commune`, `arrondissement`, `quartier` | **`commune`** | niveau le plus fin reconnu ; les niveaux plus larges restent reconnus. Une valeur inconnue arrête le programme au démarrage |
| `TOR_ACCEPT_DEPARTMENTS` | `1`, `true`, `yes`, `on` | **désactivé** | un département est accepté comme lieu. Par défaut, il est reconnu mais **refusé** (`UNKNOWN_PLACE`) |
| `TOR_DISAMBIGUATION` | idem | désactivé | un doute donne une question (`AMBIGUOUS_PLACE`) au lieu d'un rejet |

**Réglage par défaut : les communes seules.** « Cotonou » donne `Cotonou` ; « Zou » donne `UNKNOWN_PLACE`
(*Place 'Zou' is a departement (Zou), not accepted as a place*) ; « Akpakpa » (quartier) est inconnu.

Un département refusé reste dans l'index : il est reconnu, puis refusé (`meta.refused`). Sans cela, une faute sur
un nom de département serait corrigée en une commune sans rapport : « Coufo » donnerait Toffo (0,67) au lieu
d'être reconnu comme le département Couffo (0,83). Un lieu refusé n'est jamais proposé dans une question.

- **Même nom à plusieurs niveaux** : le niveau le plus large l'emporte. « Lokossa » est la commune, pas l'un des
  7 quartiers de ce nom. La règle vaut pour les trois étapes de la chaîne.
- **Même nom au même niveau** : homonymes (D1). « Zongo » désigne 11 quartiers.
- **Nom renvoyé** : le nom seul pour un département ou une commune. En dessous, un nom n'est pas unique : on
  renvoie `NOM (Commune)` pour un arrondissement et `NOM (ARRONDISSEMENT, Commune)` pour un quartier.
  Format à valider avec l'équipe (graphe, réponse).
- **Aucune variante écrite à la main** : la similarité décide. Une variante (colonne `aliases`) ne s'ajoute que
  pour un cas précis que les algorithmes ne résolvent pas, mesuré et justifié.

Le fichier est produit par `build_places.py` à partir des deux sources (non versionnées) :

```bash
python -m pipeline.normalization.build_places --hdx ben_admin2.geojson --admin decoupage_territorial_benin.json
```

Les communes de la seconde source sont rattachées aux communes HDX du même département par l'algorithme
lui-même (clé exacte, puis mots inclus, puis similarité ≥ 0,8), sans table écrite à la main : COBLY → Cobli,
OUASSA-PEHUNCO → Péhunco, ZAGNANADO → Zangnanado, ZOGBODOMEY → Zogbodomè. Deux fautes avérées de HDX sont
corrigées (`CORRECTIONS`) : « Tovikliin » → Toviklin, « Oueme » → Ouémé. Un quartier listé deux fois dans le
même arrondissement (OUEDO CENTRE) n'est gardé qu'une fois.

## Lancer le module seul

```bash
python -m pipeline.normalization < tests/normalization/in_01.json
python -m pipeline.normalization < tests/normalization/in_05.json | diff - tests/normalization/out_05.json
```

## Chaîne de correspondance

Chaque lieu passe par la chaîne suivante, de la moins coûteuse à la plus coûteuse. La comparaison se fait sur la
clé `referential.key()` : minuscules, sans accents, tirets et apostrophes remplacés par des espaces.

| # | Correspondance | Exemple | Résultat |
|---|---|---|---|
| 1 | exacte, sur la clé d'un nom du référentiel | « PORTO NOVO », « savé » | accepté |
| 2 | partielle : tous les mots du terme sont dans un seul nom | « Porto » | accepté |
| 3 | approchée : similarité ≥ `high` et écart ≥ `margin` avec le 2ᵉ candidat | « Parakuo », « Kotonou » | corrigé |
| 4 | sinon | « Lyon » | `UNKNOWN_PLACE` |

**Jamais de devinette silencieuse.** Quand un doute subsiste, aucun nom n'est retenu. Par défaut, l'étape
renvoie `UNKNOWN_PLACE`, comme le prévoit le cadrage v1.0, et les candidats restent dans `normalized.meta`.
Avec la désambiguïsation activée, elle demande à l'utilisateur de choisir (voir plus bas).

| Cas | Situation | Exemple |
|---|---|---|
| D1 · `homonym` | la clé exacte désigne plusieurs lieux du même niveau | « Zongo » au niveau quartier |
| D2 · `partial` | le terme est inclus dans plusieurs noms | « Avotrou » : 3 quartiers de Cotonou |
| D3 · `close_typos` | 1ᵉʳ candidat ≥ `high`, mais à moins de `margin` du 2ᵉ (ex æquo si `margin` = 0) | « Kéou » : Kérou ou Kétou |
| D4 · `uncertain` | candidat(s) entre `low` et `high` | rare au niveau commune (zone 0,60–0,65) |

Une correspondance exacte unique gagne toujours : « Abomey » donne `Abomey`, sans question sur Abomey-Calavi.
Si un lieu est inconnu et un autre douteux, l'erreur porte sur le lieu inconnu.

Les cas D1 et D2 n'existent qu'aux niveaux arrondissement et quartier. Ils sont testés sur le référentiel réel
et sur un petit référentiel fictif (`tests/test_normalization.py`). D4 est testé avec des seuils plus stricts.

### Désambiguïsation (paramètre, désactivée par défaut)

| | |
|---|---|
| Paramètre | `DISAMBIGUATION_ENABLED`, lu une fois à l'import |
| Activation | variable d'environnement `TOR_DISAMBIGUATION=1` (ou `true`, `yes`, `on`) |
| Défaut | désactivé : comportement du cadrage v1.0 |

```bash
TOR_DISAMBIGUATION=1 python -m pipeline.normalization < tests/normalization/in_09.json
```

Paramètre activé, un cas D1 à D4 donne `AMBIGUOUS_PLACE` au lieu de `UNKNOWN_PLACE`. Le bloc `normalized`
contient ce qui a pu être résolu ; les lieux douteux valent `null`.

```json
"error": {"code": "AMBIGUOUS_PLACE", "step": 7, "message": "Place 'Kéou' is ambiguous (close_typos): Kérou, Kétou.",
          "details": {"place": "Kéou",
                      "ambiguities": [{"field": "destination", "raw": "Kéou", "candidates": ["Kérou", "Kétou"]}]}}
```

`field` vaut `departure`, `destination` ou `via[i]` ; trois candidats au plus. Le message affiché vient de
`messages.py` : *I am not sure about "Kéou". Did you mean Kérou or Kétou?*

**Reprise** : `resolve(req, choices)` applique le choix de l'utilisateur, par exemple
`{"destination": "Kétou"}`. Chaque lieu douteux doit recevoir un choix pris parmi ses candidats ; sinon l'erreur
reste en place. Si tout est valide, `normalized` est complété, `meta.method` vaut `user`, `status` revient à
`running` et `error` à `null`, comme après un choix de langue (`LANG_UNCERTAIN`). Sans réponse de l'utilisateur
(tests, entrée fichier), l'erreur reste et la phase D affiche la question.

### Similarité

`similarité = 1 - distance / longueur de la plus longue chaîne`, avec la distance de **Damerau-Levenshtein
restreinte** (OSA) de `distance.py` : insertion, suppression, remplacement, et échange de deux lettres voisines
compté comme une seule faute. Diviser par la longueur rend les scores comparables entre noms courts et longs.

**La correction ne dépend que de `high` et `margin`.** L'écart se mesure avec le 2ᵉ candidat, même s'il est
sous `low` : les scores sont donc calculés jusqu'à `high - margin`. `low` ne règle que les candidats proposés
quand on doute. (Avant correction, l'écart ne comptait que les candidats au-dessus de `low` : le calibrage
choisissait `high` et `margin` avec un `low` différent de celui de la production, et sous-estimait les
fausses corrections.)

Avant de calculer une distance, un filtre écarte les noms dont l'écart de longueur suffit déjà à passer sous
le seuil. Ce filtre ne perd aucun bon candidat, car la distance vaut toujours au moins l'écart de longueur.
Un filtre sur la première lettre aurait été plus rapide, mais il aurait écarté « Barakou » pour Parakou.

### `meta`

```json
"meta": {
  "departure":   {"raw": "Parakuo", "method": "fuzzy", "score": 0.8571, "form": "Parakou",
                  "level": "commune", "id": "BEN.004.005"},
  "destination": {"raw": "Kéou", "method": "fuzzy", "score": 0.8, "ambiguity": "close_typos",
                  "candidates": ["Kérou", "Kétou"]},
  "via": []
}
```

`method` : `exact`, `alias`, `partial`, `fuzzy` ou `none`. `score` : 1 pour une correspondance exacte, part des
mots du nom couverts pour une correspondance partielle, similarité pour une correspondance approchée.
`level` et `id` : niveau et code du lieu retenu. `refused` : présent (`true`) si le lieu est reconnu mais refusé.
Aucun autre module ne doit dépendre de `meta`.

## Seuils

Un jeu de seuils par niveau (`matcher.THRESHOLDS`) : plus la liste de noms est longue, plus une faute tombe par
hasard sur un autre lieu.

| Niveau | `high` | `low` | `margin` | Noms dans l'index |
|---|---|---|---|---|
| `departement` | 0,60 | 0,60 | 0,20 | 12 |
| **`commune` (défaut)** | **0,65** | **0,60** | **0,00** | 89 |
| `arrondissement` | 0,70 | 0,65 | 0,15 | 582 |
| `quartier` | 0,80 | 0,50 | 0,10 | 5 529 |

`high` : au-dessus, correction automatique possible. `margin` : écart minimal avec le 2ᵉ candidat.
`low` : en dessous, le candidat n'est pas proposé.

Choisis par recherche sur grille, sur la **partie calibrage** seulement
(`python -m pipeline.normalization.evaluate --level <niveau> --calibrate`) :

1. `high` et `margin` : au plus **1 % de fausses corrections**, puis exactitude maximale, puis le réglage le plus
   prudent à égalité. Une fausse correction envoie l'usager au mauvais endroit sans le prévenir ; un rejet lui
   demande seulement de reformuler. Grille : `high` de 0,55 à 0,95.
2. `low` : plus de questions utiles (le bon lieu est proposé) que de questions inutiles.

Les seuils du niveau commune sont calibrés avec le réglage par défaut (départements refusés) ; ceux des autres
niveaux, avec les départements acceptés. Les villes hors Bénin sont **exclues du calibrage** (la v1 ne traite que le Bénin) mais restent mesurées comme
contrôle.

## Évaluation

```bash
python -m pipeline.normalization.evaluate                      # niveau de TOR_PLACE_LEVEL (commune)
python -m pipeline.normalization.evaluate --level quartier --errors
python -m pipeline.normalization.evaluate --dump jeu.csv
```

**Jeu**, généré avec une graine fixe à partir des lieux du niveau choisi : variantes de casse, d'accents et de
tirets ; nom collé (« PortoNovo ») ; 1 et 2 fautes au hasard (suppression, insertion, remplacement, échange) ;
variantes d'orthographe (c/k, ou/w, dj/j…) ; mot propre à un seul lieu (« Calavi »). Lieux à rejeter : 100 noms
d'un niveau plus fin (`hors_niveau`, « Akpakpa » au niveau commune), toutes les variantes des lieux d'un niveau
refusé (`refusé` : les départements, par défaut) et 28 villes hors Bénin (contrôle), tels quels et avec une faute. Aux niveaux arrondissement et quartier, 60 lieux sont tirés par niveau.

Exclus du jeu, et couverts par les tests unitaires : les noms homonymes (la bonne réponse est une question) et
les variantes qui tombent exactement sur le nom d'un autre lieu (indiscernables par construction).

**Séparation** par lieu : toutes les variantes d'un lieu sont du même côté, un tiers des lieux en test.

**Métriques** : exactitude (bon lieu, ou rejet d'un lieu à rejeter), taux de fausses corrections (un lieu
renvoyé, mais le mauvais), taux de rejets, taux de questions et part de questions utiles (désambiguïsation
activée), latence moyenne et p95 d'un appel.

Résultats, désambiguïsation désactivée, périmètre Bénin (contrôle exclu) :

| Niveau | Exemples (calibrage / test) | Exactitude calibrage | Exactitude test | Fausses corrections test | Latence moyenne / p95 | Contrôle hors Bénin : fausses corrections |
|---|---|---|---|---|---|---|
| `departement` | 284 / 142 | 97,8 % | 94,8 % | 3,5 % | 0,5 / 0,7 ms | 0 % |
| **`commune`, départements refusés (défaut)** | 984 / 506 | 94,9 % | **95,6 %** | 0,6 % | 7 / 16 ms\* | 3,7 % |
| `commune`, départements acceptés | 1 024 / 466 | 95,0 % | 92,3 % | 1,6 % | 2,5 / 4,9 ms | 11,1 % |
| `arrondissement` | 1 279 / 648 | 76,0 % | 71,2 % | 0,8 % | 14 / 24 ms | 7,4 % |
| `quartier` | 1 626 / 795 | 68,1 % | 66,8 % | 1,0 % | 178 / 338 ms | 22,2 % |

\* mesure faite sur une machine ralentie (environ 4 fois) : à code égal, les autres lignes ont été mesurées
dans de meilleures conditions. Les latences ne se comparent qu'à l'intérieur d'une même ligne.

Réglage par défaut (niveau commune, départements refusés), partie test :

| Variante | Exactitude | Fausses corrections | Rejets | Questions\*\* | Questions utiles\*\* |
|---|---|---|---|---|---|
| Sans correction approchée (avant) | 49,3 % | 0,0 % | 74,7 % | 0,0 % | — |
| Levenshtein | 93,1 % | 0,4 % | 30,1 % | 4,8 % | 91 % |
| **Damerau (OSA), retenue** | **95,6 %** | 0,6 % | 27,1 % | 3,5 % | 88 % |

\*\* désambiguïsation activée. Les fausses corrections ne changent pas avec ce paramètre : une question
remplace un rejet, jamais une correction automatique.

Les fausses corrections du test viennent toutes de noms d'arrondissement ou de quartier proches d'une commune
(« Pehunco I » → Péhunco, « Lokogba » → Lokossa). Les départements refusés le sont à 100 %, sans jamais
devenir une commune proche. Formes propres et fautes simples : 99–100 % ; deux fautes : 86 %.

**Complexité** par lieu : correspondance exacte en O(L) (table de hachage), partielle en O(F), approchée en
O(F × L²) au pire, avec F le nombre de noms de l'index et L la longueur d'un nom. Le coût suit F : de 0,5 ms
(12 noms) à 178 ms (5 529 noms) en moyenne.

**Limites**

- Les seuils sont calibrés pour la distance OSA. Levenshtein est évalué avec les mêmes seuils.
- Sur la partie test, les fausses corrections dépassent parfois 1 % (départements : 4 erreurs sur 115) : le
  plafond est tenu sur le calibrage, et les parties test des petits niveaux sont petites.
- Un nom réel proche d'un lieu du référentiel reste indiscernable d'une faute de frappe : quartier proche d'une
  commune, ou ville étrangère (« Lomé » → Comè au niveau commune ; au niveau quartier, « Lomé » et « Kandé » sont
  des quartiers béninois).
- Aux niveaux arrondissement et quartier, l'exactitude chute (beaucoup de noms courts et proches) et la
  latence devient sensible. Le niveau commune est le seul évalué en entier.
- La source des arrondissements et quartiers n'est pas officielle et date de 2017 ; « Akpakpa » seul n'y figure
  pas (seulement « AKPAKPA DODOME »).

## Exemples de test

| Paire | Cas |
|---|---|
| 01 | correspondance exacte (minuscules) |
| 02 | faute corrigée (« Kotonou ») et département refusé (« Ouémé ») → `UNKNOWN_PLACE` |
| 03 | casse, tiret absent, étape `via` |
| 04 | partielle (« Porto ») et exacte unique (« Abomey ») |
| 05 | fautes corrigées (« Parakuo », « Natitingu ») |
| 06 | `UNKNOWN_PLACE` : « Lyon » |
| 07 | D3 « Kéou » (Kérou ou Kétou) → `UNKNOWN_PLACE`, candidats dans `meta` |
| 08 | D3 « Copè » (Comè ou Covè) → `UNKNOWN_PLACE` |
| 09 | D3 « Kéou », désambiguïsation activée → `AMBIGUOUS_PLACE` |
| 10 | D3 « Copè », désambiguïsation activée → `AMBIGUOUS_PLACE` |

Les paires sont produites avec le réglage par défaut (niveau `commune`, départements refusés). Les paires 09 et 10 se rejouent avec `TOR_DISAMBIGUATION=1`.
`python -m pytest tests/test_normalization.py` rejoue toutes les paires avec le bon réglage.
