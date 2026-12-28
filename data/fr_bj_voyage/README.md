# FR-BJ-voyage : jeu de test de l'ASR français (étape 3)

30 commandes de voyage en français, lues avec l'accent béninois. Ce jeu est le **test final** du notebook
`notebooks/transcription/02-asr-french.ipynb`. Il ne sert **jamais** à l'entraînement ni au réglage : le réglage
(prompt, seuils) a été fait sur Labari.

> **Depuis le 24 décembre 2026 (notebook 09), ce jeu sert au réglage de la recherche des villes par le son.** Il ne peut donc plus
> servir de preuve pour les systèmes qui utilisent `city_finder.py`. Le nouveau test est `data/voyage_villes/`.

- `fr_bj_voyage.csv` : le manifeste (`audio,sentence,speaker,departure,destination`), utilisé par la section 2.2 du notebook.
- `to_wav16k.py` : convertit les enregistrements du téléphone au format du contrat (WAV 16 kHz mono 16 bits).
- `audio/` : les WAV. Ce dossier **n'est pas versionné** : ce sont des voix de personnes, donc des données personnelles.

## Couverture

- 30 enregistrements (`spk01`) : 24 phrases avec au moins une ville du référentiel, 6 sans ;
- les 17 villes de `data/cities_benin.csv` apparaissent 2 à 4 fois chacune, en départ et en arrivée (47 mentions) ;
- les formes variées : « de X à Y », « X pour Y », « à Y depuis X », questions, une seule ville (phrase 25) ;
- les noms avec tiret ou accent (Porto-Novo, Abomey-Calavi, Dassa-Zoumè, Pobè, Kétou, Savè) ;
- Abomey et Abomey-Calavi dans des phrases différentes, pour vérifier qu'ils ne sont pas confondus ;
- **le piège des lieux hors référentiel** (phrases 28, 29 et 31) : Dantokpa, Godomey, Ganhi et Savalou ne sont pas des villes du
  référentiel. Sur Labari, le prompt a transformé « Dantokpa » en « Dassa-Zoumè ». Ces phrases mesurent les villes inventées.

## Phrases à lire

01. Je veux aller de Cotonou à Parakou demain matin.
02. Je voudrais un billet de Porto-Novo pour Cotonou ce soir.
03. Comment aller d'Abomey-Calavi à Ouidah ?
04. Je pars d'Abomey pour Bohicon samedi.
05. Je dois être à Natitingou lundi, je pars de Djougou.
06. Y a-t-il un bus de Lokossa vers Allada ce matin ?
07. Réserve-moi une place de Kandi à Malanville, s'il te plaît.
08. Je voudrais rejoindre Savè en partant de Dassa-Zoumè.
09. Un aller simple de Pobè à Kétou, s'il vous plaît.
10. Je veux quitter Parakou pour Cotonou le 24 décembre.
11. Quel est le trajet le plus rapide de Bohicon à Porto-Novo ?
12. Mon frère part de Ouidah et va à Lokossa vendredi.
13. Je cherche un car de Malanville à Kandi pour demain.
14. Je vais d'Allada à Abomey-Calavi cet après-midi. *(pas enregistrée par spk01, absente du manifeste)*
15. Il me faut un billet de Kétou à Pobè pour la semaine prochaine.
16. Je pars de Dassa-Zoumè et je descends à Abomey.
17. Peux-tu me trouver un trajet de Savè à Djougou ?
18. Je veux aller à Natitingou depuis Parakou.
19. Mon père arrive de Porto-Novo, il va à Ouidah.
20. De Cotonou à Abomey-Calavi, combien de temps faut-il ?
21. Je rentre de Djougou à Natitingou ce soir.
22. Un aller-retour d'Abomey à Bohicon, s'il vous plaît.
23. Je voudrais partir de Lokossa pour aller à Dassa-Zoumè.
24. Je suis à Kandi et je veux aller à Savè.
25. Je veux aller à Allada.
26. Je veux réserver un billet pour demain matin.
27. Quel est le prochain départ, s'il vous plaît ?
28. Je veux aller au marché de Dantokpa.
29. Je pars de Godomey pour aller à Ganhi.
30. Merci, ce sera tout pour aujourd'hui.
31. Je veux aller à Savalou. *(ajoutée par spk01 ; Savalou n'est pas dans le référentiel)*

## Enregistrer

1. Avec l'application dictaphone du téléphone, **un fichier par phrase**, nommé avec son numéro : `001.m4a`, `002.m4a`, …
   Les `.mp4` de l'iPhone conviennent aussi : seule la piste audio est lue.
2. **Pièce calme**, téléphone à 20 ou 30 cm de la bouche, comme pour un message vocal.
3. **Parler naturellement**, comme si tu dictais la commande à l'application. Pas besoin de ralentir ni d'articuler à l'excès.
4. **Une demi-seconde de silence** avant et après la phrase. Si tu te trompes, recommence le fichier.
5. **Lire la phrase exactement comme elle est écrite** : la transcription de référence, c'est le texte ci-dessus.

Chaque coéquipier qui enregistre la liste prend un identifiant : `spk01` (Dara), `spk02`, `spk03`… Le manifeste
liste `spk01`. Pour un autre locuteur, il faut dupliquer les 30 lignes en changeant `audio` et `speaker`.

## Convertir

```bash
pip install av numpy
python data/fr_bj_voyage/to_wav16k.py <dossier_des_enregistrements> data/fr_bj_voyage/audio --speaker spk01
```

## Utiliser sur Kaggle

Crée un dataset Kaggle **privé** contenant `fr_bj_voyage.csv` et le dossier `audio/`, ajoute-le au notebook,
puis renseigne `VOYAGE_DIR` en section 2.2.
