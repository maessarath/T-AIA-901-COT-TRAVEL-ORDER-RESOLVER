# Guide d'annotation · étape 6 (départ et destination)

Pour toute l'équipe : chacun écrit **10 à 15 demandes de trajet**, comme il les dirait vraiment, puis les annote.
Ces phrases forment le jeu de test indépendant de l'étape 6. Elles ne servent **jamais** à l'entraînement.

## Où écrire

Un fichier texte UTF-8 par personne, `data/extraction/team/<prénom>.txt`, une phrase par ligne :

```
# langue : en | fr     (une ligne de commentaire par bloc, facultatif)
I want to go from <Dep>Cotonou<EndDep> to <Arr>Parakou<EndArr> via <Via>Bohicon<EndVia>.
Je pars de <Dep>Kandi<EndDep> pour <Arr>Malanville<EndArr> demain.
Je veux aller de l'ordinateur au frigo.
```

## Les trois balises

| Balise | Sens |
|---|---|
| `<Dep>…<EndDep>` | le lieu d'où la personne **part** pour ce trajet |
| `<Arr>…<EndArr>` | le lieu où elle **veut arriver** |
| `<Via>…<EndVia>` | une étape **demandée** en chemin (« via », « en passant par », « avec un arrêt à ») |

## Règles

1. **Le lieu tel qu'il est écrit**, fautes comprises : `<Arr>Parakuo<EndArr>`, `<Dep>porto novo<EndDep>`. On n'annote ni l'article ni la préposition : `de <Dep>Cotonou<EndDep>`, pas `<Dep>de Cotonou<EndDep>`.
2. **Tout lieu nommé compte**, même hors du Bénin ou hors du référentiel : Lyon, Godomey, Dantokpa. C'est la normalisation qui décide s'il existe.
3. **Un lieu cité sans rôle n'est pas annoté** : « je suis né à Ouidah », « ma mère habite à Lokossa », « en évitant Bohicon ».
4. **Un lieu corrigé ou nié n'est pas annoté** : « pas à Ouidah mais à `<Arr>Grand-Popo<EndArr>` ».
5. **Départ implicite** : « je suis à `<Dep>Kandi<EndDep>` et je veux aller à `<Arr>Savè<EndArr>` ».
6. **Aller-retour** : départ et destination de l'aller (« aller-retour `<Dep>Cotonou<EndDep>` `<Arr>Ouidah<EndArr>` »).
7. **Un prénom n'est pas un lieu**, même s'il en porte le nom : « mon amie Nikki habite à `<Arr>Nikki<EndArr>` ».
8. **Une phrase sans lieu** reste sans balise (« je veux aller au lit »). Elle est utile : elle teste qu'on n'invente rien.
9. **Un lieu-repère sans nom** n'est pas annoté (« la gare », « le marché ») ; un lieu-repère **nommé** l'est (« le marché de `<Arr>Dantokpa<EndArr>` »).

## Ce qu'on attend comme variété

Écrivez comme vous parlez : questions, ordres, phrases longues, sans majuscules, avec des fautes, des abréviations
(Nati, Calavi), des hésitations, des villes rares, des villes étrangères, quelques phrases sans lieu, en anglais
**et** en français. Ne recopiez pas les exemples de ce guide.

Vérification avant d'envoyer : `python -c "from pipeline.extraction.dataset import read_annotated_file; from pathlib import Path; print(len(read_annotated_file(Path('data/extraction/team/<prénom>.txt'), 'x', 'team')))"`
(une balise mal fermée arrête le script avec la ligne fautive).
