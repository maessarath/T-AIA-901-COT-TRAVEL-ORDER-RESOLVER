# Dataset · Étape 5 · Est-ce un trajet ?

Phrases en **anglais** (langue de `translation_en.text`), étiquetées `1` (demande d'itinéraire) ou `0`.
Toutes les villes viennent du référentiel `data/cities_benin.csv` (noms officiels et alias).

Généré par `pipeline/intent/build_dataset.py` (seed 42) :

```bash
python -m pipeline.intent.build_dataset              # régénère train.csv, val.csv, test.csv
python -m pipeline.intent.build_dataset --size 6000  # dataset plus grand
```

## Définition (version 2)

Une phrase est un **trajet** (`1`) si l'utilisateur demande **comment aller quelque part** :
un chemin, le chemin le plus rapide ou le plus court, ou la durée d'un déplacement.
C'est la **demande** qui compte, pas la présence d'une ville, d'un horaire ou d'une ligne de bus.

| Trajet (`1`) | Pas un trajet (`0`) |
|---|---|
| « I want to go from Cotonou to Ouidah » et ses variantes | Programme ou horaires d'une gare, d'une ligne, d'un aéroport |
| Chemin le plus rapide ou le plus court, avec ou sans heure | Achat, paiement ou réservation de billet |
| Durée : « How long does it take to go from X to Y? » | Existence d'une ligne : « Is there a bus from X to Y? » |
| Destination seule : « How do I get to Parakou? » | Information sur une ligne, sans demande : « The train to Savè leaves Cotonou at 8 am » |
| Lieu précis : « the shortest way to the Cotonou bus station » | Phrase adressée à un tiers : « Jean, here's your ticket… » |
| Information sur une ligne **suivie** d'une demande de chemin | Météo, trajet passé, négation, lieu de vie, hors sujet, bruit |

Changements par rapport à la version 1 : les demandes de **billets** et d'**horaires**, ainsi que
l'existence d'une ligne, passent de `1` à `0` ; les demandes de chemin le plus rapide ou le plus court,
de durée et de lieu précis sont ajoutées en `1`.

## Répartition (seed 42)

| Split | Total | Trajet (1) | Pas trajet (0) | trip / hard_negative / off_topic / noise |
|---|---|---|---|---|
| train | 2 746 | 1 391 | 1 355 | 1 391 / 865 / 272 / 218 |
| val | 456 | 234 | 222 | 234 / 151 / 35 / 36 |
| test | 755 | 400 | 355 | 400 / 253 / 76 / 26 |

## Colonnes

| Colonne | Contenu |
|---|---|
| `id` | identifiant unique (`train-00001`…) |
| `text` | la phrase |
| `label` | `1` trajet, `0` pas un trajet |
| `category` | `trip`, `hard_negative`, `off_topic`, `noise` |
| `subcategory` | type précis de phrase (voir ci-dessous), utile pour l'analyse des erreurs |
| `template_id` | gabarit d'origine |
| `departure`, `destination`, `via` | villes telles qu'écrites dans la phrase (vide si absente) : réutilisable pour l'étape 6 |
| `augmented` | bruit ajouté : `typo`, `lowercase`, `no_punct` |

## Catégories

**Trajets (`trip`)** : `full`, `reversed`, `context`, `cities_only`, `fastest` (chemin le plus rapide
ou le plus court), `duration`, `place` (gare, marché d'une ville), `line_then_route` (information sur
une ligne suivie d'une demande de chemin), `via`, `destination_only`, `departure_only`, `casual`,
`translationese` (tournures de traduction automatique).

**Négatifs difficiles (`hard_negative`)** : `residence`, `weather`, `city_info`, `past_trip`,
`negation`, `local_service`, `event`, `travel_words`, `word_collision`, `ticket`, `timetable`,
`line_info`, `third_party`, `question_lookalike` (questions construites comme des questions de
trajet, sans demande de chemin).

**Hors sujet (`off_topic`)** et **bruit (`noise`)** : phrases sans rapport, caractères aléatoires,
touches de clavier, salades de mots, symboles.

## Fautes de frappe

Les fautes visent en priorité les **mots-indices** (« last year », « reach », « match », « ticket »…),
pour que le modèle apprenne à décider même quand ils sont déformés. Elles touchent les deux classes,
un peu plus les négatifs (environ 20 % des négatifs contre 15 % des trajets, hors bruit), pour que
le modèle n'associe pas « faute » à « trajet ». Les noms de villes ne reçoivent jamais de faute :
les colonnes `departure` / `destination` restent exactes.

## Découpage sans fuite

- **test** : gabarits **jamais vus** à l'entraînement, tirés **dans chaque type de phrase**
  (sous-catégorie) : environ 20 % des gabarits de chaque type, en gardant toujours au moins
  3 gabarits de ce type à l'entraînement. Le test mesure donc une nouvelle façon d'exprimer un
  phénomène connu (une autre négation), jamais un phénomène absent de l'entraînement.
  Les types trop petits pour en réserver un (`departure_only`, `line_then_route`) restent hors du test.
- **val** : tirage aléatoire (15 %) parmi les gabarits d'entraînement.
- Une même phrase n'apparaît jamais dans deux splits.

Pourquoi : dans une version précédente, le tirage se faisait par catégorie. Il avait envoyé 3 des
5 gabarits de négation dans le test ; le modèle n'avait vu que 2 négations à l'entraînement et en
avait raté 31 en test. Les types pauvres ont aussi été enrichis : 13 négations, 11 trajets passés,
13 demandes d'horaires.

Les résultats de la version 1 ne sont pas directement comparables : la définition et le test ont changé.

## Limites

Données **synthétiques** : les gabarits ne couvrent pas toute la variété réelle.
À compléter par des phrases écrites par l'équipe et par de vraies sorties du traducteur
(étape 4), à placer dans un fichier `manual.csv` (colonnes `text,label,category`) dans le dossier
de sortie : le script les ajoute automatiquement.
