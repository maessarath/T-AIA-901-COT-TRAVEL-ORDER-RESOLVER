# Étape 6 · Cas particuliers et objections

Inventaire des situations que l'extraction du départ et de la destination doit gérer, avec la décision prise
pour chacune. Sources : sujet T-AIA-901, grille de compétences, cadre d'intégration v1.0 (Franck).

Colonne **État** au 12 décembre 2026 : ✅ couvert et mesuré · 🟡 en partie · ❌ non couvert.
Colonne **Mesuré par** : le jeu de test qui contient ce cas.

## A. Forme du texte reçu

| # | Cas | Exemple | Attendu | Décision | État |
|---|---|---|---|---|---|
| A1 | Minuscules, accents ou tirets absents | « porto novo », « dassa zoume » | rendu tel quel | variations dans les données ; comparaison sans accents ni majuscules | ✅ |
| A2 | Faute de frappe dans un nom de lieu | « Parakuo » | « Parakuo » (la normalisation corrige) | 10 % de fautes à l'entraînement ; jeu `test_noisy` | ✅ |
| A3 | Sortie de transcription vocale : pas de ponctuation, hésitations | « uh i want to go to parakou from uh cotonou » | Cotonou → Parakou | augmentation : ponctuation retirée, « uh », « um », mots répétés | ❌ → ajouté |
| A4 | Texte long, type e-mail | « Hello, … I'm in Cotonou. Tomorrow I go to Parakou. Best, Paul » | Cotonou → Parakou | modèles de phrases sur plusieurs phrases, signature avec un prénom | 🟡 → ajouté |
| A5 | Mots français restés après la traduction | « from Cotonou à Parakou » | Cotonou → Parakou | indices français dans les règles ; données bilingues pour les modèles | 🟡 → ajouté |
| A6 | Phrase entièrement en français | « Je veux aller de Cotonou à Parakou » | Cotonou → Parakou | **entraînement français + anglais** (XLM-RoBERTa est multilingue) | 🟡 → ajouté |
| A7 | Texte vide ou absent | `translation_en` manquant | `INTERNAL_ERROR` | testé (paire in_08) | ✅ |
| A8 | Texte très long | plus de 256 sous-mots | analyse des 256 premiers | troncature documentée ; une demande dépasse rarement 40 mots | ✅ |
| A9 | Flèches et symboles | « Cotonou -> Parakou », « Cotonou - Parakou », « Cotonou/Parakou » | Cotonou → Parakou | modèles de phrases ajoutés | ❌ → ajouté |
| A10 | Tout en majuscules | « FROM COTONOU TO PARAKOU » | Cotonou → Parakou | augmentation : majuscules | ❌ → ajouté |

## B. Les lieux

| # | Cas | Exemple | Attendu | Décision | État |
|---|---|---|---|---|---|
| B1 | Noms composés ou avec apostrophe | Porto-Novo, Sô-Ava, N'Dali | nom complet | découpage en mots + étiquettes B-/I- | ✅ |
| B2 | Nom de lieu qui est aussi un mot anglais | Comè / *come*, Savè / *save*, Covè / *cove*, Zè | le lieu seulement quand c'en est un | phrases pièges dans l'entraînement et le test | ✅ |
| B3 | Prénom qui est aussi un lieu, ou prénom près d'un lieu | « my friend Nikki in Kandi », « Albert » | le prénom n'est pas un lieu | prénoms pièges dans les données | ✅ |
| B4 | Lieu jamais vu à l'entraînement | 15 communes réservées au test | reconnu par le contexte | jeu `test_unseen` | ✅ |
| B5 | Ville hors du Bénin | « Lyon » | rendu tel quel, la normalisation renvoie `UNKNOWN_PLACE` | villes étrangères dans les données | ✅ |
| B6 | Villes françaises (évaluation de l'école) | « Port-Boulet », « Tours » | rendu tel quel | villes françaises dans les données FR et EN | ❌ → ajouté |
| B7 | Département | « Borgou », « Zou » | rendu tel quel ; la normalisation décide (refusé par défaut) | départements dans les données | ❌ → ajouté |
| B8 | Arrondissement, quartier, village | « Akpakpa », « Godomey » | rendu tel quel ; la normalisation décide selon `TOR_PLACE_LEVEL` | noms tirés du référentiel de Haryis (546 arrondissements, 5 303 quartiers) | ❌ → ajouté |
| B9 | Lieu-repère sans ville | « the airport », « the market » | rien (pas un lieu du référentiel) → `MISSING_PLACE` si rien d'autre | négatifs durs | ❌ → ajouté |
| B10 | Surnom, abréviation | « Nati » (Natitingou), « Calavi » | rendu tel quel, la normalisation résout l'alias | variantes de `data/cities_benin.csv` | 🟡 |
| B11 | Même lieu au départ et à l'arrivée | « from Cotonou to Cotonou » | les deux ; le calcul d'itinéraire décide | aucun traitement spécial | ✅ |
| B12 | Mots courants après « from » / « to » (exemple de l'école) | « from the computer to the fridge », « from work to home » | rien → `MISSING_PLACE`, aucun couple rendu | négatifs durs dans l'entraînement et le test | ❌ → ajouté |

## C. Rôles et syntaxe

| # | Cas | Exemple | Attendu | Décision | État |
|---|---|---|---|---|---|
| C1 | Ordre inversé | « to Parakou from Cotonou » | Cotonou → Parakou | le rôle vient du contexte, pas de la position | ✅ |
| C2 | Aucune préposition | « ticket Cotonou Parakou » | Cotonou → Parakou | ordre naturel : départ puis destination | ✅ |
| C3 | Départ implicite | « I'm in Cotonou, I want to go to Parakou » | Cotonou → Parakou | modèles de phrases dédiés | ✅ |
| C4 | Départ ou destination absent | « I want to go to Parakou » | `MISSING_PLACE` | l'orchestrateur demande l'information manquante | ✅ |
| C5 | Étapes intermédiaires | « via Bohicon », « first to Bohicon then to Parakou » | `via = [Bohicon]` | étiquette VIA ; formulations « first … then » ajoutées | 🟡 → ajouté |
| C6 | Aller-retour | « to Parakou and back », « round trip Cotonou Parakou » | Cotonou → Parakou | modèles de phrases ajoutés | ❌ → ajouté |
| C7 | Négation ou correction | « not to Parakou but to Djougou », « to Parakou, sorry, to Kandi » | destination = Djougou / Kandi | le lieu nié ou corrigé est étiqueté O | ❌ → ajouté |
| C8 | Lieu cité hors du trajet | « I'm originally from Ouidah », « my mother lives in Lokossa », « avoiding Bohicon » | ces lieux ne sont ni départ ni destination | phrases distractrices étiquetées O | ❌ → ajouté |
| C9 | Deux trajets dans la phrase | « I go to Parakou and my wife to Kandi » | hors périmètre : un seul trajet | limite documentée | 🟡 |
| C10 | Question de distance ou de durée | « How far is Parakou from Cotonou? » | Cotonou → Parakou | modèles de phrases ajoutés | ❌ → ajouté |
| C11 | Trois lieux sans indice | « Cotonou Bohicon Parakou » | départ, étape, destination | modèle de phrase ajouté | ❌ → ajouté |
| C12 | Moments et prénoms proches d'un lieu | « on Monday », « Grace » | ignorés | données | ✅ |

## D. Objections sur la conception

| # | Objection | Réponse |
|---|---|---|
| D1 | « Extraire après la traduction, c'est risquer des noms abîmés (Savè → *Save*). » | C'est le contrat de l'équipe. Deux parades : le modèle est entraîné en français **et** en anglais, et peut donc lire le texte source ; demander à David de protéger les noms propres pendant la traduction. |
| D2 | « L'école évalue sur des phrases françaises au format `sentenceID,sentence`. » | Commande `python -m pipeline.extraction.batch` qui lit ce format et écrit `sentenceID,Departure,Destination` (ou un code). |
| D3 | « Un Transformer, c'est lourd (PyTorch ≈ 1 Go, modèle ≈ 1 Go). » | Chargé une seule fois. Si le modèle ou la bibliothèque manque, repli automatique sur les règles, signalé dans `places.meta.fallback`. Le temps par phrase est mesuré dans le benchmark. |
| D4 | « Pourquoi pas un grand modèle de langage (ChatGPT, Claude) ? » | Étudié et écarté : connexion Internet et clé payante, plusieurs secondes par phrase, résultat non reproductible, et l'école attend un modèle entraîné et mesuré. |
| D5 | « Vos scores sont trop beaux : vous testez sur vos propres phrases. » | Limite reconnue. Les jeux de test utilisent des modèles de phrases et des lieux **jamais vus** à l'entraînement, plus des phrases écrites à la main. Prochaine étape : 100 phrases écrites par l'équipe et de vraies sorties de la traduction. |
| D6 | « Quelle métrique, et pourquoi ? » | F1 par case (départ, destination, étape), parce qu'une case juste est ce dont l'étape suivante a besoin. Exactitude par phrase, parce qu'un trajet n'est juste que si tout est juste. Temps par phrase, pour choisir un modèle utilisable sur CPU. |
| D7 | « Le fine-tuning sert-il vraiment ? » | Mesure avant/après sur le même modèle de base : spaCy générique + règles, puis spaCy ré-entraîné ; XLM-RoBERTa avant entraînement, puis après chaque époque. |
| D8 | « Le modèle n'est pas dans Git : comment l'équipe l'obtient ? » | Entraînement reproductible (graine fixe, versions épinglées). Hébergement du modèle entraîné à décider en équipe (Hugging Face privé ou release GitHub). |
| D9 | « Et si le modèle se trompe sans le savoir ? » | Un score de confiance par lieu est écrit dans `places.meta`. L'orchestrateur peut s'en servir pour demander une confirmation. |
| D10 | « spaCy ne se lance pas sur certains PC Windows. » | Le Contrôle intelligent des applications de Windows bloque spaCy 3.8. La version 3.7.5 est autorisée : elle est épinglée. |
