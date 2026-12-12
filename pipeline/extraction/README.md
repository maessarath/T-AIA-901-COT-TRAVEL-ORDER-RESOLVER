# Étape 6 · Départ et destination

**Responsable :** Mériadeck

| | |
|---|---|
| Lit | `translation_en.text` |
| Écrit | `places` = `{"departure", "destination", "via", "meta"}` |
| Erreurs possibles | `MISSING_PLACE` (départ ou destination absent) ; `INTERNAL_ERROR` (texte absent) |

Les lieux sont rendus **tels qu'ils sont écrits** (« cotonou », « Porto Novo », « Parakuo ») : la normalisation
(étape 7) les ramène au nom officiel ou les refuse (`UNKNOWN_PLACE`). Une ville hors du Bénin (« Lyon ») est donc
rendue telle quelle. `via` contient les étapes demandées (« via Bohicon »), sinon une liste vide.

`meta` (libre, aucun autre module ne doit en dépendre) : modèle utilisé, position et score de confiance de chaque
lieu, et `fallback` quand le modèle demandé n'était pas disponible.

## Lancer

Depuis la racine du dépôt :

```bash
python -m pipeline.extraction < tests/extraction/in_01.json          # module seul (contrat du pipeline)
python -m pipeline.extraction.batch phrases.txt --backend transformer # format du sujet : sentenceID,sentence
python -m pytest tests/test_extraction.py                             # tests
```

Format du sujet : une ligne `sentenceID,sentence` en entrée ; `sentenceID,Departure,Destination` en sortie, ou
`sentenceID,UNKNOWN` si un lieu manque. `NOT_FRENCH` et `NOT_TRIP` viennent des étapes 2 et 5.

## Modèles

Choisis par la variable `EXTRACTION_BACKEND` :

| Valeur | Modèle | Dépendances |
|---|---|---|
| `rules` (défaut) | règles + liste des communes | aucune |
| `spacy_pretrained` | spaCy générique (`en_core_web_sm`) + indices des règles : **avant** fine-tuning | spaCy 3.7.5 |
| `spacy` | `en_core_web_sm` ré-entraîné sur DEP / ARR / VIA : **après** fine-tuning | spaCy 3.7.5 |
| `transformer` | `xlm-roberta-base` fine-tuné en classification de mots | torch, transformers |
| `hybrid` | `transformer`, complété par les règles quand il laisse une case vide | torch, transformers |

Si le modèle demandé ne se charge pas (paquet absent, modèle non entraîné), l'étape prend `rules` et l'écrit dans
`places.meta.fallback` : le pipeline ne s'arrête jamais à cause de l'étape 6.

spaCy est épinglé en **3.7.5** : le Contrôle intelligent des applications de Windows bloque spaCy 3.8.

## Données et entraînement

```bash
python -m pipeline.extraction.generate          # régénère data/extraction/*.jsonl (graine fixe)
python -m pipeline.extraction.spacy_ner         # ≈ 10 min sur CPU → models/extraction/spacy/
python -m pipeline.extraction.transformer_ner   # ≈ 30 min sur CPU → models/extraction/transformer/
python -m pipeline.extraction.evaluate --backends rules spacy_pretrained spacy transformer hybrid \
       --table docs/extraction/benchmark.md
```

Les modèles entraînés ne sont pas versionnés (`models/` dans `.gitignore`) : ils se reconstruisent à l'identique
avec les commandes ci-dessus.

| Fichier | Contenu |
|---|---|
| `train.jsonl`, `dev.jsonl` | phrases générées, anglais et français, 90 % / 10 % |
| `test_generated.jsonl` | tournures **jamais vues** à l'entraînement, plus des phrases sans lieu |
| `test_unseen.jsonl` | tournures et **lieux jamais vus** (15 communes, arrondissements, villes étrangères) |
| `test_noisy.jsonl` | fautes de frappe dans tous les lieux, style transcription vocale |
| `test_fr.jsonl` | phrases françaises (format de l'évaluation de l'école), dont « de l'ordinateur au frigo » |
| `test_manual.jsonl` | 40 phrases écrites à la main (`manual_test_en.txt`) |
| `test_hard.jsonl` | 45 cas difficiles écrits à la main (`manual_hard_test.txt`), un par cas de [cas_particuliers.md](../../docs/extraction/cas_particuliers.md) |

Annotation au format du bootstrap : `I want to go from <Dep>Cotonou<EndDep> to <Arr>Parakou<EndArr>.`, convertie
en étiquettes IOB par mot : `O`, `B-DEP`, `I-DEP`, `B-ARR`, `I-ARR`, `B-VIA`, `I-VIA`.

## Mesure

`evaluate.py` compte, pour chaque case (départ, destination, étape) : précision, rappel et F1. Il mesure aussi
l'exactitude par phrase (tout est juste) et le temps par phrase. La comparaison ignore majuscules, accents et tirets.
Résultats : [docs/extraction/benchmark.md](../../docs/extraction/benchmark.md) et `docs/extraction/results/`.

## Fichiers

| Fichier | Rôle |
|---|---|
| `module.py` | `run(req)`, choix du modèle, repli sur les règles |
| `rules.py` | modèle 1 : règles + liste des lieux (indices anglais et français) |
| `spacy_ner.py` | modèle 2 : spaCy avant / après fine-tuning, entraînement |
| `transformer_ner.py` | modèle 3 : XLM-RoBERTa, entraînement et décodage IOB |
| `hybrid.py` | modèle 3 complété par les règles |
| `dataset.py`, `text_utils.py` | annotation → IOB, découpage en mots |
| `generate.py` | génération des données d'entraînement et de test |
| `evaluate.py`, `batch.py` | benchmark ; format du sujet |
| `resources/communes_benin.txt` | 77 communes officielles (HDX) + variantes |
| `resources/extra_places_benin.txt` | départements, arrondissements, quartiers : génération des données seulement |
