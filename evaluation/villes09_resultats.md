# Notebook 09 · Villes par le son

24 décembre 2026, version 1 (sans les nouveaux enregistrements). Aucun entraînement : `city_finder.py` s'applique après le décodeur du notebook 08.

## Réglage

- Seuils retenus : `with_context = -0,6`, `without_context` désactivé. On ne cherche donc une ville qu'après un mot de trajet.
- Validation (567 clips) : 0 ville inventée. Entre −0,6 et −0,8 le nombre de villes trouvées ne bouge pas (44) ; à −1,6 on n'en gagne qu'une, pour 17 villes inventées en validation (`azɔ̌mɛ`, l'école, devient Abomey). Il n'y a rien à gagner à relâcher le seuil.

| Jeu | Rôle | Villes avant | Villes après | Inventées | WER avant | WER après |
|---|---|---|---|---|---|---|
| FR-BJ-voyage (30) | **réglage, optimiste** | 27 / 47 | 44 / 47 | 0 | 31,2 | 21,6 |
| Labari (209) | contrôle | 20 / 39 | **28 / 39** | 1 | 17,7 | 17,3 |
| Fon, JML 011 (510) | contrôle | 6 / 7 | 7 / 7 | 1 | 21,7 | 21,7 |
| Accents africains, AAF (373) | contrôle | — | — | 0 | 13,5 | 13,5 |
| Fon + français collés (150) | contrôle | 1 / 1 | 1 / 1 | 0 | 18,7 | 18,7 |

## Test 1 : critère sur le WER tenu, critère « aucune ville inventée » NON tenu

Deux cas sur 1 242 clips :

1. **Une vraie invention, en fon :** « ɖo agbɔ̌n kíko » → « ɖo Agbomè kíko » (score −0,53). Le mot vient d'une erreur du décodeur, et `ɖo` est un mot de trajet très courant.
2. **Une ville incomplète :** « l'université d'Abomey-Calavi », entendue « d'abomé qu'à la vie », devient « d'Abomey qu'à la vie ». La ville était dite, mais il manque Calavi.

Les seuils **ne sont pas retouchés** après ce constat : les ajuster sur un test le transformerait en réglage.

## Vitesse

- Version 1 sur Kaggle : 249 ms par phrase (médiane), trop lent pour l'objectif de 600 ms.
- Corrigé ensuite : la recherche sans mot de trajet, désactivée par le réglage, n'est plus calculée. Résultats identiques sur 180 phrases simulées, environ 6 fois plus rapide. À mesurer sur le laptop.

## Prudence

- FR-BJ-voyage a servi au réglage et ses erreurs étaient connues : 44 / 47 n'est pas un résultat.
- Labari contient peu de villes différentes (surtout Abomey) et deux voix.
- **Le test décisif reste à faire :** `data/voyage_villes/`, 60 phrases, 4 autres voix. Objectif : au moins 85 % de villes trouvées, au plus 1 inventée.
