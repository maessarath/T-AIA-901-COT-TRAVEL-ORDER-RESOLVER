# T-AIA-901 · Travel Order Resolver

Une personne demande un trajet au Bénin, **à la voix ou par écrit**, en fongbe, en français ou en anglais.
Le programme identifie la langue, comprend la demande, calcule l'itinéraire le plus court
et répond **en texte et à voix haute**, dans la langue de la personne.

Le cadre complet (protocole, ordre des étapes, diagrammes, format des données, cas d'usage) est décrit dans
[docs/Cadrage_pipeline_Travel_Order_Resolver.pdf](docs/Cadrage_pipeline_Travel_Order_Resolver.pdf).

## Démarrage

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m pipeline --text "Je voudrais aller de Porto-Novo à Abomey"
python -m pipeline --audio message.mp3
python -m pipeline --mic
python -m pipeline --text "How can I get to Natitingou from Parakou?" --json   # objet de requête final

python -m pytest
```

`ffmpeg` est nécessaire pour lire les fichiers audio.

## Architecture

Un **orchestrateur** fait circuler un **objet de requête JSON unique** entre les modules.
Chaque module lit ce dont il a besoin, ajoute son bloc et rend l'objet. Les modules ne s'appellent jamais entre eux.

| Phase | N° | Étape | Module | Responsable | Bloc écrit |
|---|---|---|---|---|---|
| A · Réception | 1 | Entrée | `pipeline/input` | Franck | `input` |
| | 2 | Détection de la langue | `pipeline/language` | Franck | `language` |
| | 3 | Transcription | `pipeline/transcription` | Dara | `transcription` |
| B · Compréhension | 4 | Traduction vers l'anglais | `pipeline/translation` | David | `translation_en` |
| | 5 | Est-ce un trajet ? | `pipeline/intent` | Ruth | `intent` |
| | 6 | Départ et destination | `pipeline/extraction` | Mériadeck | `places` |
| | 7 | Normalisation des noms | `pipeline/normalization` | Haryis | `normalized` |
| | 8 | Positions | `pipeline/positions` | Aristofane | `positions` |
| C · Calcul | 9 | Graphe (au lancement) | `pipeline/routing` | Maéssarath | graphe en mémoire |
| | 10 | Plus court chemin | `pipeline/routing` | Maéssarath | `route` |
| D · Réponse | — | Rédaction de la réponse | `pipeline/orchestrator.py` | Franck | `answer.text_en` |
| | 11 | Traduction vers la langue de l'utilisateur | `pipeline/translation` | David | `answer.text` |
| | 12 | Synthèse vocale | `pipeline/speech` | Bienvenue | `speech` |
| | 13 | Sortie | `pipeline/output` | Franck | `output` |

Dès qu'une étape renvoie une erreur, l'orchestrateur passe directement à la phase D :
l'utilisateur reçoit toujours une réponse.

## Langues

Détectées (10) : fongbe, yoruba, haoussa, swahili, wolof, amharique, français, anglais, espagnol, portugais.
Traitées jusqu'à la réponse (3) : **fongbe (`fon`), français (`fra`), anglais (`eng`)**.
Pour les autres, la langue détectée est affichée avec une invitation à reformuler.

## Arborescence

```
pipeline/
├── __main__.py        # python -m pipeline
├── orchestrator.py    # enchaîne les étapes, gère les erreurs
├── contract.py        # objet de requête, codes d'erreur, langues, constantes audio
├── messages.py        # phrases types de réponse et messages fixes trilingues
├── referential.py     # lecture du référentiel des villes du Bénin
├── cli.py             # lancement isolé d'un module (stdin -> stdout)
└── <module>/          # un dossier par étape, avec son README
data/
├── places_benin.csv    # référentiel administratif      ┐
├── landmarks_benin.csv # lieux-repères                  │ détail : « Fichiers de données »
├── cities_benin.csv    # 17 villes d'exemple            │
├── edges_benin.csv     # liaisons du graphe             ┘
└── messages/          # audio des messages fixes
tests/
docs/
```

## Fichiers de données

Un fichier, un rôle, une façon de le modifier :

| Fichier | Répond à la question | Contenu | Construction | Pour le modifier | Lu par |
|---|---|---|---|---|---|
| `places_benin.csv` | Quels lieux administratifs existent, et sous quel nom officiel ? | 12 départements, 77 communes, 546 arrondissements, 5 303 quartiers | **généré** par un script, à partir de deux sources publiques | changer `pipeline/normalization/build_places.py` et le relancer, **jamais le CSV** | étape 7, rédaction |
| `landmarks_benin.csv` | Dans quelle commune se trouve ce repère (« Étoile rouge ») ? | 36 lieux-repères | **écrit à la main**, un repère à la fois, avec sa source | ajouter une ligne, selon la [grille d'ajout](pipeline/normalization/README.md#avant-dajouter-un-repère) | étape 7, rédaction |
| `cities_benin.csv` | Où se trouvent les villes du graphe ? | 17 villes, alias, coordonnées approximatives | écrit à la main, données d'exemple | à la main | `referential.cities()` : étapes 6 et 8 |
| `edges_benin.csv` | Quelles villes sont reliées, et à quelle distance ? | 21 liaisons en km | écrit à la main, données d'exemple | à la main | `referential.edges()` : étapes 9 et 10 |

**Le lien entre les fichiers est l'`id`**, pas le nom : 270 noms de quartier existent dans plusieurs communes. L'`id` suit
la hiérarchie : `BEN.008` (Littoral) → `BEN.008.001` (Cotonou) → arrondissement → quartier. Un repère a son propre `id`
(`BEN.900.001`) et indique le lieu qui le contient dans `parent_id`. `cities` et `edges` n'ont pas encore d'`id` : leurs
noms doivent être écrits comme les communes de `places_benin.csv`.

`places` et `landmarks` restent séparés : relancer le script effacerait les repères écrits à la main, et leurs licences
diffèrent. Sources, licences et commande de construction : [README de la normalisation](pipeline/normalization/README.md).

## État actuel

Le pipeline tourne de bout en bout. Les modules de l'équipe sont **factices** (`"meta": {"stub": true}`) :
ils respectent le contrat et renvoient des valeurs simples, pour que chacun puisse brancher son vrai module
sans bloquer les autres. Les `TODO(<prénom>)` indiquent où intervenir.

Les coordonnées et les distances de `data/` sont **approximatives** et servent d'exemple :
elles sont à vérifier et compléter (Aristofane, Maéssarath).

Règles de contribution : [CONTRIBUTING.md](CONTRIBUTING.md).
