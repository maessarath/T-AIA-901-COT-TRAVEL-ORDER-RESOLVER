# Étape 6 · Auto-critique

Revue critique de ce qui a été fait le 12 décembre 2026 : chaque faiblesse trouvée, sa preuve, et la correction.
À lire avec [cas_particuliers.md](cas_particuliers.md) (cas à gérer) et [benchmark.md](benchmark.md) (chiffres).

## 1. Données

| # | Faiblesse | Preuve | Correction |
|---|---|---|---|
| D1 | **70 modèles de phrases figés** : le modèle apprend les phrases par cœur au lieu du contexte. | Version 1 : spaCy fine-tuné obtient F1 0,98 en validation mais 0,85 sur des tournures nouvelles. Ses erreurs sont toutes des formules absentes de l'entraînement (« we are in X », « out of X », « je me trouve à X », « X from Y »). | Version 2 : générateur **compositionnel** (`phrasing.py`) : formules de départ, d'arrivée, d'étape, débuts de phrase, propositions et formes télégraphiques combinées, en anglais et en français. |
| D2 | **La validation surestimait le niveau** : elle venait des mêmes modèles de phrases que l'entraînement. | Écart validation / test de 13 points pour spaCy en version 1. | Les formules sont réparties en trois lots (70 / 15 / 15) : validation et test n'ont que des formulations **jamais vues**. Le choix de la meilleure époque mesure donc la généralisation. |
| D3 | **Tous les tests venaient de moi**, l'auteur des règles et des modèles de phrases. | Les règles ont 0,99 sur mes 40 phrases écrites à la main, 0,39 sur le bruit. | Ajout de `test_real_fr` : 30 phrases écrites par Dara pour son propre test (jeu indépendant). Prochaine étape : 100 phrases par l'équipe, avec le [guide d'annotation](guide_annotation.md). |
| D4 | **Les vraies sorties de traduction n'étaient pas testées.** Le module lit de l'anglais traduit, pas de l'anglais écrit par un humain. | Aucun jeu ne passait par la traduction. | `translate_test.py` : phrases françaises traduites par **NLLB-200** (le modèle de David), puis extraction. Mesure aussi la part des noms de lieux qui survivent à la traduction. |
| D5 | **Les erreurs réelles de reconnaissance vocale n'étaient pas représentées.** | Le notebook de Dara montre « Paracou », « Wida », « Kodome », « portes nouveaux », « boycott » (Bohicon) sans prompt. | Ces graphies, les noms fongbe (Kutɔnu, Xɔgbonu, Agbomɛ, Glexwe) et des fautes phonétiques (ou→u, c→k, nom coupé en deux) sont injectés dans les données et dans `test_noisy`. |
| D6 | **Corpus réels de trajets non utilisés.** ATIS (anglais) et MultiATIS++ (dont le français) ont des étiquettes départ / arrivée / escale. | Licence : ATIS vient du LDC, licence requise ; MultiATIS++ non vérifiée. | Non intégrés au dépôt. Option à décider en équipe : téléchargement au moment de l'entraînement, jamais versionné, avec la licence vérifiée. |

## 2. Mesure

| # | Faiblesse | Correction |
|---|---|---|
| M1 | Un seul chiffre par jeu, sans marge d'erreur : un écart de 2 points sur 40 phrases ne veut rien dire. | Intervalle de confiance à 95 % par rééchantillonnage (1 000 tirages) pour le F1 et l'exactitude par phrase. |
| M2 | L'erreur la plus grave (départ et destination inversés) n'était pas comptée à part. | Compteur `role_swaps`. |
| M3 | Les phrases sans lieu ne mesuraient pas les lieux inventés. | Compteur `places_invented_without_place`. |
| M4 | Une seule graine d'entraînement : la variance du fine-tuning n'est pas connue. | Notebook Colab : 3 graines, moyenne et écart-type. |
| M5 | Aucun réglage d'hyperparamètres : la compétence 3.2.B08 parle d'« optimiser le réglage ». | Notebook Colab : balayage du taux d'apprentissage et du nombre d'époques, et comparaison XLM-RoBERTa / mDeBERTa-v3. |

## 2 bis. Vérifications supplémentaires (au-delà du score moyen)

| Outil | Question | Ce qu'il a déjà montré (version 1) |
|---|---|---|
| `checklist.py` | Le modèle change-t-il d'avis quand seule la forme change (minuscules, accents, ponctuation, politesse, prénom, faute hors des lieux) ? Inverse-t-il les rôles quand on échange les lieux ? Trouve-t-il des lieux **inventés** grâce au seul contexte ? | Les règles changent d'avis dans 9 % des cas sans accents (« Comè » / *come*) et ratent 32 % des lieux inventés : elles dépendent de leur liste. |
| `compare.py` | L'écart entre deux modèles est-il réel ? (test de McNemar exact, phrase par phrase) | spaCy v1 ne bat significativement les règles que sur le bruit (p < 10⁻²²) ; il est significativement **moins bon** sur les phrases écrites à la main (p = 0,002). |
| `chain.py` | Avec la vraie normalisation de Haryis, obtient-on le bon nom officiel ? Combien de **mauvais trajets** ? | Les erreurs d'extraction deviennent surtout des lieux **perdus** (message d'erreur), très rarement un mauvais lieu (0 à 4 cas par jeu). |
| `calibration.py` | Quand le Transformer dit 0,9, a-t-il raison 9 fois sur 10 ? Quel seuil pour demander confirmation ? | À mesurer sur le Transformer. |
| `profile_models.py` | Chargement, latence (médiane, p95) et mémoire, chaque modèle dans un processus neuf. | Règles : 0,4 ms, 1 Mo. spaCy : 5 ms, 251 Mo, 9 s de chargement. |
| `tests/test_extraction.py` | Les garanties tiennent-elles ? | Aucune formulation de test dans l'entraînement ; aucune phrase commune à deux jeux. |

## 2 ter. Ce que les vérifications ont fait changer

| Constat (mesuré) | Correction |
|---|---|
| CheckList v1 : une faute sur un mot ordinaire fait changer d'avis le Transformer dans 26 % des cas | fautes hors des lieux dans 20 % des phrases d'entraînement |
| Noms composés coupés (« Grand Popo » → « Popo », « so-ava » → « -ava ») | `postprocess.py` : extension au nom connu, mesurée contre `transformer_raw` |
| « en passant par Pobè et Sakété » : Sakété pris pour le départ par les règles | énumérations dans les règles et les données ; ordre des étapes exigé par la mesure |
| Français du Bénin, pidgin, SMS absents des données | 470 phrases de ce contexte dans les données, 22 cas écrits à la main |
| NLLB détruit 12 % des noms de lieux (« Red Star », « the coast », « savvy ») | double lecture (`dual.py`) de la phrase d'origine en français ou en anglais |
| Le notebook Colab plantait sur mDeBERTa (protobuf trop ancien) et sauvegardait le modèle à chaque époque | `pip install -U`, une configuration en échec n'arrête plus le réglage, une seule sauvegarde |

## 3. Conception

| # | Faiblesse | Décision |
|---|---|---|
| C1 | Le français est-il hors sujet, puisque la langue pivot est l'anglais ? | Non : l'anglais reste l'entrée du pipeline et la majorité des données (65 %). Le français couvre l'évaluation isolée de l'école (format `sentenceID,sentence`), la traduction factice actuelle et les mots non traduits. |
| C2 | Le modèle par défaut du pipeline reste la base de règles. | Volontaire tant que PyTorch n'est pas installé chez tous. Basculer sur le meilleur modèle du benchmark dès que l'équipe valide la dépendance ; le repli reste automatique. |
| C3 | Le modèle Transformer pèse environ 1 Go, hors de Git. | Entraînement reproductible ; hébergement à décider (Hugging Face privé ou release GitHub). |
| C4 | Le bug d'encodage de `pipeline/cli.py` (cp1252 sous Windows) touche tous les modules. | Corrigé dans le lanceur de l'étape 6 ; à corriger dans `cli.py` par Franck. |
| C5 | Les modèles sont entraînés sans les 15 communes réservées au test. | Normal pour mesurer la généralisation. Le modèle livré doit être ré-entraîné sur toutes les communes (`--no-holdout`, prochaine étape). |
| C6 | Un seul trajet par phrase. | Limite du contrat (`places` n'a qu'un départ et une destination). Documentée. |

## 4. Ce qui reste hors de portée de l'étape 6

- Une ville **détruite par la traduction ou la reconnaissance vocale** (« boycott » pour Bohicon) : l'extraction peut rendre le mot à la bonne place, mais seule une correction en amont (prompt de Dara, protection des noms propres chez David) ou en aval (normalisation de Haryis) peut retrouver la ville.
- Le **contexte de conversation** (« depuis chez moi », « là-bas ») : l'orchestrateur doit demander l'information manquante (`MISSING_PLACE`).

## 5. Après la version 2 : ce qui reste imparfait

- **Même auteur pour les formulations et les cas difficiles** : 8 des 67 phrases de `test_hard` ont une structure présente à
  l'entraînement. Mesure sévère (`results/novel_structure.json`) : sur les seules phrases de structure nouvelle, mDeBERTa
  réussit 93,5 à 100 % des phrases selon le jeu. Les jeux vraiment indépendants restent petits (31 phrases de Dara).
- **Erreurs connues** : « Je veux aller au marché de Dantokpa » (Dantokpa pris pour le départ) ; « My friend Nikki lives in
  Nikki, I am leaving Parakou to see her » (le modèle livré ne rend pas la destination). Les règles ignorent « je suis à X » :
  non corrigé, pour ne pas régler les règles sur le jeu indépendant de Dara.
- **Le modèle livré (`--final`) a vu toutes les formulations** : ses scores sur nos jeux de test ne mesurent plus la
  généralisation. Les chiffres à citer sont ceux des graines 1 à 3 (benchmark.md).
- **Intégration** : le module factice de l'étape 5 rejette « je monte sur Parakou » (`NOT_TRIP`) ; les étapes `via` sont
  rendues dans l'ordre mais l'itinéraire ne les utilise pas encore.
