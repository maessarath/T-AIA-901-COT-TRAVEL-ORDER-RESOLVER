# Voyage-villes : test de la reconnaissance des villes (étape 3)

60 phrases, 4 personnes, 15 phrases chacune : 12 lues en français, 3 dites librement en fon.

**Ce jeu est un test.** Il ne sert jamais à l'entraînement ni au réglage. Il remplace FR-BJ-voyage, dont les 30 phrases servent
maintenant au réglage de la recherche des villes (notebook 09).

**Objectif fixé avant les enregistrements (24 décembre 2026) : au moins 85 % des villes trouvées, et au plus 1 ville inventée.**

- `voyage_villes.csv` : `audio,sentence,speaker,langue,consigne`. Pour le fon, `sentence` est vide : **à remplir après l'enregistrement**
  avec ce que la personne a vraiment dit.
- `audio/` : les WAV. Ce dossier **n'est pas versionné** : ce sont des voix, donc des données personnelles.

## Qui enregistre

- 4 personnes différentes, **autres que Dara** (`spk01`, dont la voix a servi au réglage) : `spk02` à `spk05`.
- Si possible 2 femmes et 2 hommes, qui parlent fon et français.
- Demander l'accord de chacun : *« Ta voix servira seulement à tester notre projet d'école. Elle ne sera ni publiée ni partagée.
  Tu peux demander à la supprimer quand tu veux. »*

## Consignes à donner

1. Un fichier par phrase, nommé avec son numéro : `001.m4a`, `002.m4a`, …
2. Parler normalement, comme dans un message vocal. Un peu de bruit autour ne gêne pas.
3. **Français (1 à 12) :** lire la phrase telle qu'elle est écrite. En cas d'erreur, refaire le fichier.
4. **Fon (13 à 15) :** ne pas traduire mot à mot. Lire la situation, puis le dire en fon comme dans la vraie vie. Les mots français
   et le nom fon des villes sont bienvenus.

## Phrases de spk02

01. Bonsoir, il y a encore des places pour Lokossa ?
02. On quitte Kandi à l'aube et on arrive à Parakou vers midi.
03. Ma cousine m'attend à Savè, je suis encore à Bohicon.
04. Est-ce que le car de Natitingou passe par Djougou ?
05. Dépose-moi à Allada, après tu continues sur Cotonou.
06. J'ai raté le bus de Porto-Novo, y a-t-il autre chose pour Pobè ?
07. Abomey-Calavi Ouidah, ça coûte combien ?
08. Demain je descends de Malanville jusqu'à Dassa-Zoumè.
09. Mon oncle habite Kétou, mais il travaille à Abomey.
10. Il savait que le car partirait en retard.
11. Je vais au marché de Godomey acheter du coton.
12. Quand dit-on que le chauffeur arrive ?
13. *(en fon, avec tes mots)* Tu es à Kandi et tu veux aller à Cotonou.
14. *(en fon, avec tes mots)* Demande le prix pour aller à Savè.
15. *(en fon, avec tes mots)* Dis que ta mère quitte Porto-Novo et va à Lokossa.

## Phrases de spk03

01. Je suis bloqué à Djougou, trouve-moi une voiture pour Savè.
02. Le taxi pour Kandi est déjà parti ?
03. On dort à Abomey et on reprend la route de Natitingou.
04. Passe par Lokossa avant de rentrer à Ouidah.
05. Je cherche quelqu'un qui va à Pobè ce week-end.
06. De Porto-Novo, combien d'heures pour Malanville ?
07. Ma grand-mère est tombée malade à Allada, je dois y aller.
08. Bohicon Dassa-Zoumè, aller et retour, pour trois personnes.
09. Je laisse la moto à Cotonou et je prends le car pour Kétou.
10. Elle ne savait pas où descendre.
11. Je dois aller à Tchaourou voir un client.
12. Qu'est-ce que tu dis ? Je n'entends rien.
13. *(en fon, avec tes mots)* Demande à quelle heure part la voiture de Parakou.
14. *(en fon, avec tes mots)* Tu ne vas plus à Allada, tu vas à Abomey.
15. *(en fon, avec tes mots)* Tu es à Ouidah et tu veux rentrer à Bohicon.

## Phrases de spk04

01. Réserve deux places, Savè Abomey-Calavi, vendredi matin.
02. Le chauffeur a dit qu'il ne va pas jusqu'à Kandi.
03. Nous sommes sortis de Lokossa il y a une heure.
04. Je préfère dormir à Dassa-Zoumè et partir pour Djougou au matin.
05. Y a-t-il de la pluie sur la route de Kétou ?
06. Ouidah, c'est loin d'Allada ?
07. Mon patron m'envoie à Malanville, je suis à Parakou.
08. Envoie le colis à Pobè, pas à Porto-Novo.
09. On se retrouve à Bohicon, j'arrive de Natitingou.
10. Tu savais que le prix a augmenté ?
11. Le marché de Dantokpa ferme à quelle heure ?
12. Attends un peu, je cherche mon argent.
13. *(en fon, avec tes mots)* Tu pars demain matin de Cotonou pour Malanville.
14. *(en fon, avec tes mots)* Demande comment aller à Pobè.
15. *(en fon, avec tes mots)* Dis que tu es à Calavi et que ton frère est à Djougou.

## Phrases de spk05

01. Je rentre au village, à Kandi, pour les fêtes.
02. Quel car prendre si je suis à Pobè et que je veux voir Abomey ?
03. Le frère de Paul quitte Savè pour s'installer à Lokossa.
04. Trois billets pour Kétou, départ de Porto-Novo.
05. Je ne connais pas la route entre Djougou et Malanville.
06. Allada Calavi, tu prends combien ?
07. Il est tard, je reste à Natitingou, je verrai Parakou demain.
08. Le pneu a crevé à la sortie de Dassa-Zoumè.
09. Arrête-toi à Ouidah, puis on file à Cotonou.
10. On m'a dit que la route de Bohicon est bloquée.
11. Je passe à Savalou dire bonjour à ma tante.
12. Le savon et le coton sont dans le sac.
13. *(en fon, avec tes mots)* Demande s'il y a une place pour Natitingou.
14. *(en fon, avec tes mots)* Tu quittes Kétou et tu vas à Porto-Novo.
15. *(en fon, avec tes mots)* Tu veux aller à Dassa, mais tu es encore à Abomey.

## Ce que couvrent les phrases

- Les 17 villes du référentiel, 3 ou 4 fois chacune en français, avec ou sans mot de trajet juste avant (« habite Kétou », « Bohicon Dassa-Zoumè »).
- **Pièges de son :** « savait », « savais », « quand dit », « coton », « savon » ne doivent pas devenir Savè, Kandi ou Cotonou.
- **Lieux hors référentiel :** Godomey, Tchaourou, Dantokpa, Savalou doivent rester tels quels.

## Convertir et envoyer sur Kaggle

```bash
pip install av numpy
python data/fr_bj_voyage/to_wav16k.py <dossier_de_la_personne> data/voyage_villes/audio --speaker spk02
```

Puis créer un dataset Kaggle **privé** nommé `voyage-villes`, avec `voyage_villes.csv` et le dossier `audio/`.
