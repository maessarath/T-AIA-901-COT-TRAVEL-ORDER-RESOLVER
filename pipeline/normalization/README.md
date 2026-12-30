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
(*Place 'Zou' is a departement (Zou), not accepted as a place*) ; « Kouhounou » (quartier) donne sa commune,
`Cotonou` (voir « Quartiers et arrondissements »).

Un département refusé reste dans l'index : il est reconnu, puis refusé (`meta.refused`). Sans cela, une faute sur
un nom de département serait corrigée en une commune sans rapport : « Coufo » donnerait Toffo (0,67) au lieu
d'être reconnu comme le département Couffo (0,83). Un lieu refusé n'est jamais proposé dans une question.

- **Même nom à plusieurs niveaux** : le niveau le plus large l'emporte. « Lokossa » est la commune, pas l'un des
  7 quartiers de ce nom. La règle vaut pour les trois étapes de la chaîne.
- **Même nom au même niveau** : homonymes (D1). « Zongo » désigne 11 quartiers.
- **Nom renvoyé** : le nom seul pour un département ou une commune. En dessous, un nom n'est pas unique : on
  renvoie `NOM (Commune)` pour un arrondissement et `NOM (ARRONDISSEMENT, Commune)` pour un quartier.
  Format à valider avec l'équipe (graphe, réponse).
- **Alias : seulement quand les algorithmes échouent.** « Kotonou » ou « Calavi » sont retrouvés sans aide. Cinq noms
  réellement employés ne l'étaient pas et figurent dans la colonne `aliases` : « Nati » (Natitingou), « Whydah » et
  « Glexwe » (Ouidah), « Hogbonou » et « Adjatché » (Porto-Novo). Ils s'ajoutent dans `ALIASES` (`build_places.py`).

Le fichier est **généré** par `build_places.py` à partir des deux sources (non versionnées). Ne pas le modifier à la main :
la construction suivante effacerait la modification. Vérifié le 2026-12-29 : la commande redonne le fichier à l'identique.

```bash
python -m pipeline.normalization.build_places --hdx ben_admin2.geojson --admin decoupage_territorial_benin.json
```

Les communes de la seconde source sont rattachées aux communes HDX du même département par l'algorithme
lui-même (clé exacte, puis mots inclus, puis similarité ≥ 0,8), sans table écrite à la main : COBLY → Cobli,
OUASSA-PEHUNCO → Péhunco, ZAGNANADO → Zangnanado, ZOGBODOMEY → Zogbodomè. Deux fautes avérées de HDX sont
corrigées (`CORRECTIONS`) : « Tovikliin » → Toviklin, « Oueme » → Ouémé. Un quartier listé deux fois dans le
même arrondissement (OUEDO CENTRE) n'est gardé qu'une fois.

## Quartiers et arrondissements

Au niveau `commune`, un nom plus fin sert à retrouver la commune, avant toute correction par similarité :

| Nom saisi | Résultat | Exemple |
|---|---|---|
| nom exact, dans une seule commune | la commune | « Kouhounou » → `Cotonou` |
| mot (4 lettres au moins) commun à plusieurs quartiers d'une seule commune | la commune | « Djassin » → `Porto-Novo` |
| nom exact, possible dans plusieurs communes | doute D1 | « Houéyiho » : Ouidah, Cotonou ou Covè |
| mot courant présent dans plusieurs communes | refusé | « gare », « centre » |
| mot présent dans un seul nom | ignoré | « marché » (MACHAYAN-MARCHE) |

Le lieu cité est dans `meta.<champ>.precise_place`, comme un repère. Son `id` vaut `null` quand le nom couvre plusieurs
quartiers. Une commune qui porte le même nom l'emporte toujours. Un nom qui existe est respecté, même proche d'une
autre commune : « Kéou » donne « Keou (Za-Kpota) », sans supposer une faute sur Kérou ou Kétou.

## Lieux-repères

À Cotonou, on se repère par les carrefours, les marchés et les quartiers d'usage plus que par le découpage
administratif. `data/landmarks_benin.csv` contient 36 repères relus à la main ; chacun est rapporté au lieu du
référentiel qui le contient.

| Demande | `normalized` | `meta.<champ>.precise_place.label` |
|---|---|---|
| « Étoile rouge » | `Cotonou` | `Étoile rouge (Cotonou)` |
| « Cadjehoun » | `Cotonou` (avant : corrigé en Adjohoun, 0,78) | `Cadjèhoun (Cotonou)` |
| « Saint-Michel » | doute D1 : Cotonou ou Adjarra | — |

- **Contrat inchangé** : le graphe ne connaît que les communes, `normalized` garde donc le nom officiel. Le repère
  cité est dans `meta`, que la rédaction lit pour l'afficher.
- **Colonnes** : `id`, `name`, `aliases`, `parent_id`, `lat`, `lon`, `source`. L'identifiant (`BEN.900.nnn`) ne dépend pas du
  rattachement : corriger un `parent_id` ne change pas les balises de traduction.
- **Niveau** : le repère est rapporté au lieu le plus fin **établi**, sans dépasser `TOR_PLACE_LEVEL`. Au niveau
  quartier, « Étoile rouge » reste rapportée à Cotonou : les sources se contredisent (11ᵉ arrondissement pour
  OpenStreetMap, 8ᵉ pour la presse). Au niveau département, les repères sont ignorés.
- **Mot générique** : « carrefour », « place », « marché », « market »… est retiré autour d'un repère (« marché
  Dantokpa »). Seul (« le marché »), il ne désigne aucun lieu.
- **Pas de correspondance partielle** : « rouge » ou « étoile » ne suffisent pas.

### Avant d'ajouter un repère

Une ligne ne s'ajoute que si **tous** ces points sont validés :

1. **Usage** : le nom est cité par des usagers (transcription, enquête), pas ajouté de mémoire ni pour corriger un
   exemple du jeu de test.
2. **Nom propre** : « Étoile rouge », jamais « le marché » ou « la gare ».
3. **Existence et commune** : deux sources indépendantes concordent (référentiel, OpenStreetMap, site officiel,
   presse).
4. **Rattachement** : `parent_id` est le lieu le plus fin sur lequel les sources **concordent**. En cas de
   désaccord sur le quartier, on remonte à l'arrondissement, puis à la commune.
5. **Pas de confusion** : ni le nom ni une variante n'est le nom exact d'une commune, ou d'un quartier d'une
   **autre** commune (écartés pour cela : Gbégamey, Houéyiho, Missèbo, Togbin, Togoudo, Tokpota, Houinmè). Deux
   repères de même nom : une ligne chacun, l'usager sera interrogé.
6. **Variantes** : seulement des noms réellement employés, pas des fautes de frappe (l'algorithme s'en charge).
7. **Trace** : `source` remplie, licence compatible avec une copie dans le dépôt ; `id` = numéro suivant, jamais
   réutilisé.
8. **Coordonnées** : un point OSM du **même lieu**, situé dans la commune de `parent_id` ; sinon, laisser vide. Ne
   rien copier de Google Maps (conservation limitée par ses conditions).
9. **Contrôle** : relecture par un second membre, `pytest` vert, et `evaluate` sans hausse des fausses corrections.

Biais à surveiller : 19 des 36 repères sont à Cotonou. Un ajout hors de Cotonou est prioritaire à usage égal.

**Coordonnées** : `lat` et `lon` en degrés décimaux (WGS 84), relevées dans OpenStreetMap le 2026-12-28 (©
contributeurs OpenStreetMap, [ODbL](https://www.openstreetmap.org/copyright)). Pour un quartier, c'est un point
central, pas une adresse. Elles sont vides sans point fiable : Akpakpa, Jéricho, Jonquet, Haie Vive. Aucune étape ne
les lit aujourd'hui.

**Sources** : `source` indique ce qui établit le rattachement et l'objet OSM du point (`OSM node/…`). Le fichier reste séparé de `places_benin.csv` (GPL-3.0 pour les quartiers) ; la compatibilité des deux
licences est à vérifier avant diffusion.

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
| 2 | repère : la clé est celle d'un lieu-repère | « Étoile rouge », « marché Dantokpa » | rapporté à sa commune |
| 3 | partielle : tous les mots du terme sont dans un seul nom | « Porto » | accepté |
| 4 | quartier ou arrondissement d'une seule commune (niveau `commune`) | « Kouhounou » | rapporté à sa commune |
| 5 | approchée : similarité ≥ `high` et écart ≥ `margin` avec le 2ᵉ candidat ; un repère l'emporte à partir de 0,80 s'il est plus proche que toute commune | « Parakuo », « Kotonou », « Etoil rouge » | corrigé |
| 6 | sinon | « Lyon » | `UNKNOWN_PLACE` |

**Jamais de devinette silencieuse.** Quand un doute subsiste, aucun nom n'est retenu. Par défaut, l'étape
renvoie `UNKNOWN_PLACE`, comme le prévoit le cadrage v1.0, et les candidats restent dans `normalized.meta`.
Avec la désambiguïsation activée, elle demande à l'utilisateur de choisir (voir plus bas).

| Cas | Situation | Exemple |
|---|---|---|
| D1 · `homonym` | la clé exacte désigne plusieurs lieux du même niveau | « Zongo » au niveau quartier |
| D2 · `partial` | le terme est inclus dans plusieurs noms | « Avotrou » : 3 quartiers de Cotonou |
| D3 · `close_typos` | 1ᵉʳ candidat ≥ `high`, mais à moins de `margin` du 2ᵉ (ex æquo si `margin` = 0) | « Kémou » : Kérou ou Kétou |
| D4 · `uncertain` | candidat(s) entre `low` et `high` | rare au niveau commune (zone 0,60–0,65) |

Une correspondance exacte unique gagne toujours : « Abomey » donne `Abomey`, sans question sur Abomey-Calavi.
Si un lieu est inconnu et un autre douteux, l'erreur porte sur le lieu inconnu.

Au niveau commune, D1 vient d'un repère (« Saint-Michel ») ou d'un quartier (« Houéyiho ») ; D2 n'existe qu'aux
niveaux plus fins. Ils sont testés sur le référentiel réel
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
"error": {"code": "AMBIGUOUS_PLACE", "step": 7, "message": "Place 'Kémou' is ambiguous (close_typos): Kérou, Kétou.",
          "details": {"place": "Kémou",
                      "ambiguities": [{"field": "destination", "raw": "Kémou", "candidates": ["Kérou", "Kétou"]}]}}
```

`field` vaut `departure`, `destination` ou `via[i]` ; trois candidats au plus. Le message affiché vient de
`messages.py` : *I am not sure about "Kémou". Did you mean Kérou or Kétou?*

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
  "destination": {"raw": "Kémou", "method": "fuzzy", "score": 0.8, "ambiguity": "close_typos",
                  "candidates": ["Kérou", "Kétou"]},
  "via": []
}
```

`method` : `exact`, `alias`, `landmark`, `partial`, `quartier` (ou arrondissement), `fuzzy` ou `none`. `score` : 1 pour une correspondance exacte, part des
mots du nom couverts pour une correspondance partielle, similarité pour une correspondance approchée.
`level` et `id` : niveau et code du lieu retenu. `refused` : présent (`true`) si le lieu est reconnu mais refusé.
`precise_place` : lieu précis nommé par l'usager, présent si un repère, un quartier ou un arrondissement est cité (`id`, `name`, `label`, `level`) ; `level` et `id` décrivent alors le lieu qui le
contient. Seule la rédaction lit `meta`, et elle s'en passe s'il manque ; aucun autre module ne doit en dépendre.

## Seuils

Un jeu de seuils par niveau (`matcher.THRESHOLDS`) : plus la liste de noms est longue, plus une faute tombe par
hasard sur un autre lieu.

| Niveau | `high` | `low` | `margin` | Noms dans l'index |
|---|---|---|---|---|
| `departement` | 0,60 | 0,60 | 0,20 | 12 |
| **`commune` (défaut)** | **0,65** | **0,60** | **0,00** | 94 |
| `arrondissement` | 0,70 | 0,65 | 0,15 | 587 |
| `quartier` | 0,80 | 0,50 | 0,10 | 5 534 |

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

### Similarité sur les repères et les quartiers (niveau commune)

| Nom mal écrit | Règle |
|---|---|
| Repère | accepté à partir de 0,80 (`LANDMARK_MIN`), s'il ressemble plus au terme que toute commune : « Cadjehuon » → Cadjèhoun (0,89), pas Adjohoun (0,67) |
| Quartier, arrondissement | jamais corrigé : nom exact ou mot partagé seulement |

Un seuil plus strict n'évite presque aucune erreur. Mesure sur 576 repères avec une ou deux fautes (elle a servi au
choix) ; aucun des 5 566 noms de quartier n'est pris pour un repère, quel que soit le seuil :

| `LANDMARK_MIN` | Repères reconnus | Mauvais lieu |
|---|---|---|
| **0,80** | **352** | 7 |
| 0,90 | 95 | 6 |
| 0,95 | 10 | 6 |

### Seuil haut des communes

`high` reste à 0,65. Mesure du 2026-12-28, niveau commune :

| `high` | Communes reconnues (1 061 variantes) | Quartiers mal écrits envoyés au mauvais endroit (1 500) | Repères mal écrits envoyés au mauvais endroit (544) |
|---|---|---|---|
| 0,60 | 1 027 | 86 | 15 |
| **0,65** | **997** | 33 | 9 |
| 0,70 | 951 | 14 | 4 |
| 0,75 | 902 | 10 | 4 |

0,75 est écarté : 49 communes perdues de plus que 0,70, presque sans gain. Le choix entre 0,65 et 0,70 dépend de la part
de quartiers mal écrits dans les vraies demandes : à trancher sur des transcriptions réelles.

## Évaluation

```bash
python -m pipeline.normalization.evaluate                      # niveau de TOR_PLACE_LEVEL (commune)
python -m pipeline.normalization.evaluate --level quartier --errors
python -m pipeline.normalization.evaluate --dump jeu.csv
```

**Jeu**, généré avec une graine fixe à partir des lieux du niveau choisi : variantes de casse, d'accents et de
tirets ; nom collé (« PortoNovo ») ; 1 et 2 fautes au hasard (suppression, insertion, remplacement, échange) ;
variantes d'orthographe (c/k, ou/w, dj/j…) ; mot propre à un seul lieu (« Calavi »). 100 noms d'un niveau plus fin :
tels quels, ils doivent donner leur commune (`quartier`, niveau commune) ; avec une faute, être rejetés
(`hors_niveau`). Lieux à rejeter : toutes les variantes des lieux d'un niveau
refusé (`refusé` : les départements, par défaut) ; repères (`repère`), tels quels et avec 1 ou 2 fautes ; 28 villes hors Bénin (contrôle), tels quels et avec une faute. Aux niveaux arrondissement et quartier, 60 lieux sont tirés par niveau.

Exclus du jeu, et couverts par les tests unitaires : les noms homonymes (la bonne réponse est une question) et
les variantes qui tombent exactement sur le nom d'un autre lieu (indiscernables par construction).

**Séparation** par lieu : toutes les variantes d'un lieu sont du même côté, un tiers des lieux en test.

**Métriques** : exactitude (bon lieu, ou rejet d'un lieu à rejeter), taux de fausses corrections (un lieu
renvoyé, mais le mauvais), taux de rejets, taux de questions et part de questions utiles (désambiguïsation
activée), latence moyenne et p95 d'un appel.

Résultats, désambiguïsation désactivée, périmètre Bénin (contrôle exclu) :

| Niveau | Exemples (calibrage / test) | Exactitude calibrage | Exactitude test | Fausses corrections test | Latence moyenne / p95 | Contrôle hors Bénin : fausses corrections |
|---|---|---|---|---|---|---|
| `departement` | 284 / 145 | 97,8 % | 94,9 % | 3,4 % | 0,7 / 1,5 ms | 0 % |
| **`commune`, départements refusés (défaut)** | 1 243 / 703 | 91,4 % | **93,0 %** | 0,9 % | 3,3 / 8,0 ms | 22,2 % |
| `commune`, départements acceptés | 1 325 / 621 | 91,4 % | 90,9 % | 0,8 % | 3,0 / 7,7 ms | 22,2 % |
| `arrondissement` | 1 584 / 803 | 75,0 % | 76,9 % | 1,3 % | 25 / 49 ms\* | 7,4 % |
| `quartier` | — / 915 | — | 63,3 % | 1,4 % | 339 / 707 ms\* | 7,4 % |

Latences mesurées le 2026-12-28, dans les conditions de « Temps de réponse ». \* sur un échantillon de la partie test
(259 et 89 noms). Calibrage du niveau quartier non refait.

**Effet des 5 alias (2026-12-29).** Tableaux mesurés avant leur ajout. Sur ce même jeu (1 946 exemples), les alias ne
changent aucune réponse. Relancer la commande tire désormais un autre jeu (94,2 % au niveau commune) : cet écart vient
du tirage, ce n'est pas un gain.

Le jeu change à chaque ajout (repères, puis quartiers) : ces chiffres ne se comparent pas à ceux d'une version
précédente. Par type de nom, niveau commune (calibrage et test réunis ; ce n'est
pas un test indépendant) :

| Nom saisi | Nombre | Bonne commune | Doute ou rejet | Mauvaise commune |
|---|---|---|---|---|
| Commune, bien ou mal écrite | 1 061 | 997 | 57 | 7 |
| Quartier ou arrondissement bien écrit | 5 566 | 4 677 | 859 | 30 |
| Repère mal écrit (1 ou 2 fautes) | 544 | 355 | 180 | 9 |

Les 30 quartiers en erreur portent le nom d'une autre commune, qui l'emporte (« Dogbo », quartier de Dassa-Zoumè).
Sans la recherche dans les quartiers, il y en aurait 321.

Réglage par défaut (niveau commune, départements refusés), partie test :

| Variante | Exactitude | Fausses corrections | Rejets | Questions\*\* | Questions utiles\*\* |
|---|---|---|---|---|---|
| Sans correction approchée (avant) | 45,0 % | 0,3 % | 69,4 % | 0,3 % | 100 % |
| Levenshtein | 89,5 % | 0,7 % | 24,0 % | 2,4 % | 75 % |
| **Damerau (OSA), retenue** | **93,0 %** | 0,9 % | 20,1 % | 1,6 % | 64 % |

\*\* désambiguïsation activée. Les fausses corrections ne changent pas avec ce paramètre : une question
remplace un rejet, jamais une correction automatique.

Les fausses corrections du test viennent surtout de noms de quartier mal écrits, proches d'une commune
(« yarakou » → Parakou). Les départements refusés le sont à 98 %. Formes propres et fautes simples : 97–100 % ; deux fautes : 92 %.

**Complexité** par lieu : correspondance exacte en O(L) (table de hachage), partielle en O(F), approchée en
O(F × L²) au pire, avec F le nombre de noms de l'index et L la longueur d'un nom. Le coût suit F : de 0,7 ms
(12 noms) à 339 ms (5 529 noms) en moyenne.

**Limites**

- Les seuils sont calibrés pour la distance OSA. Levenshtein est évalué avec les mêmes seuils.
- Sur la partie test, les fausses corrections dépassent parfois 1 % (départements : 4 erreurs sur 115) : le
  plafond est tenu sur le calibrage, et les parties test des petits niveaux sont petites.
- Un nom étranger peut être aussi un quartier béninois (« Lomé » → Lalo), ou ressembler à une commune (« Tamale » →
  Kalalé).
- Une faute sur une commune peut donner un vrai nom de quartier, qui est alors retenu : 5 variantes sur 1 061
  (« kéou » → Za-Kpota). Le lieu compris est affiché, l'usager peut donc le voir.
- Aux niveaux arrondissement et quartier, l'exactitude chute (beaucoup de noms courts et proches) et la
  latence devient sensible. Le niveau commune est le seul évalué en entier.
- La source des arrondissements et quartiers n'est pas officielle et date de 2017 ; « Akpakpa » seul n'y figure
  pas (seulement « AKPAKPA DODOME ») : il est dans la liste des repères.
- Un nom de quartier **mal écrit** n'est pas corrigé : il est rejeté, ou pris pour une commune proche.
- Le graphe ne contient que 17 communes. Une commune absente du graphe (Sô-Ava pour « Ganvié ») est
  reconnue ici, puis rejetée à l'étape 8 (`UNKNOWN_PLACE`) ; de même pour tout arrondissement ou quartier renvoyé
  quand `TOR_PLACE_LEVEL` est à l'un de ces niveaux.
- Les repères se limitent à 36 noms, surtout autour de Cotonou. Un nom traduit (« Red Star ») n'est pas reconnu :
  l'étape 6 doit lire la phrase d'origine.

## Temps de réponse

Moyenne en ms pour **une demande** (départ + arrivée), par `TOR_PLACE_LEVEL`. Mesuré le 2026-12-28, processeur
i7-8650U. **À refaire à chaque changement du module** : `python tests/latency.py normalization`.
Conditions : sur secteur, navigateur ouvert (un cœur sur huit occupé). Ne comparer que des mesures prises dans les
mêmes conditions : le temps varie du simple au double selon la charge et l'alimentation.

| Scénario | Paire | `commune` (défaut) | `arrondissement` | `quartier` |
|---|---|---|---|---|
| 2 noms exacts, repère compris | 01, 11 | < 0,1 | < 0,1 | < 0,1 |
| 2 noms de quartier | 15 | 0,1 | 79 | < 0,1 |
| 1 nom partiel | 04 | < 0,1 | 0,1 | 0,7 |
| 1 nom mal écrit | 02 | 4 | 33 | 394 |
| 2 noms mal écrits | 05 | 10 | 70 | 871 |
| 1 lieu inconnu | 06 | 1,5 | 12 | 122 |
| Premier appel (chargement) | — | 340 | 180 | 270 |

## Exemples de test

| Paire | Cas |
|---|---|
| 01 | correspondance exacte (minuscules) |
| 02 | faute corrigée (« Kotonou ») et département refusé (« Ouémé ») → `UNKNOWN_PLACE` |
| 03 | casse, tiret absent, étape `via` |
| 04 | partielle (« Porto ») et exacte unique (« Abomey ») |
| 05 | fautes corrigées (« Parakuo », « Natitingu ») |
| 06 | `UNKNOWN_PLACE` : « Lyon » |
| 07 | D3 « Kémou » (Kérou ou Kétou) → `UNKNOWN_PLACE`, candidats dans `meta` |
| 08 | D3 « Copè » (Comè ou Covè) → `UNKNOWN_PLACE` |
| 09 | D3 « Kémou », désambiguïsation activée → `AMBIGUOUS_PLACE` |
| 10 | D3 « Copè », désambiguïsation activée → `AMBIGUOUS_PLACE` |
| 11 | repère : « Étoile Rouge » → `Cotonou`, repère dans `meta` |
| 12 | repères « Cadjehoun » (plus corrigé en Adjohoun) et « Ouando market » |
| 13 | repère homonyme « Saint Michel » (Cotonou ou Adjarra) → `UNKNOWN_PLACE` |
| 14 | le même, désambiguïsation activée → `AMBIGUOUS_PLACE` |
| 15 | quartiers : « Kouhounou » → `Cotonou` ; « Houéyiho » (3 communes) → `UNKNOWN_PLACE` |
| 16 | « Kéou », quartier de Za-Kpota proche de Kérou et de Kétou → `Za-Kpota` |

Les paires sont produites avec le réglage par défaut (niveau `commune`, départements refusés). Les paires 09, 10 et 14 se rejouent avec `TOR_DISAMBIGUATION=1`.
`python -m pytest tests/test_normalization.py` rejoue toutes les paires avec le bon réglage.
