# Étape 3 · Transcription — Architecture v2 et décisions

**Projet :** T-AIA-901 · Travel Order Resolver (note vocale → itinéraire)
**Module :** Étape 3, reconnaissance vocale (STT) français + fon · `pipeline/transcription`
**Auteur :** Dara
**Version :** 2.15 — alignée sur le cadrage d'équipe (v1.0) ; mesures du 21 au 25 décembre (section 9.1)
**Statut :** proposition, à valider par le test de décision (section 9) et par l'équipe (section 11)
**Date :** 24 décembre 2026

---

## 0. D'où viennent les contraintes de ce document

Ce document distingue trois sources. Une contrainte n'a pas le même poids selon d'où elle vient.

| Source | Auteur | Statut | Exemples |
|---|---|---|---|
| **Cadrage** (`docs/Cadrage_pipeline_Travel_Order_Resolver.pdf`) | Franck (coordination) | v1.0, proposition soumise à validation, partagée avec toute l'équipe | ordre des étapes, objet de requête, `run(req)`, règle sur `meta`, codes d'erreur, 5 paires de tests |
| **Squelette de code de la branche `dara`** | Dara, sans concertation | proposition personnelle, **pas encore présentée à l'équipe** | `contract.py`, `orchestrator.py`, modules factices, `data/cities_benin.csv`, `data/edges_benin.csv`, `pipeline/referential.py`, tests |
| **Mesures** | Dara | faits mesurés | notebooks `asr_fra` et `asr_fon`, évaluation du 16 décembre sur les audios de l'intervenant |

Conséquence : ce qui vient du cadrage s'impose à l'étape 3 tant que l'équipe ne l'a pas changé. Ce qui vient du squelette (par exemple l'enregistrement micro de 6 s, ou les modèles cités dans les modules factices) n'est **pas** une décision d'équipe : ce sont des valeurs provisoires que Dara peut proposer de changer.

---

## 1. Contexte

### Le système

Une personne demande un trajet au Bénin, à la voix ou par écrit, en fon, en français ou en anglais. Le système identifie la langue, comprend la demande, calcule l'itinéraire le plus court et répond en texte et à voix haute.

### La place de l'étape 3 dans le pipeline (cadrage, chapitre 3)

```
1 Entrée → 2 Langue → 3 Transcription → 4 Traduction vers l'anglais → 5 Trajet ? → 6 Départ/destination
→ 7 Normalisation → 8 Positions → 10 Plus court chemin → rédaction → 11 Traduction → 12 Synthèse vocale → 13 Sortie
```

- Un **orchestrateur** fait circuler un **objet de requête JSON unique**. Chaque étape lit ce dont elle a besoin, écrit **son seul bloc** et rend l'objet.
- L'étape 3 lit `input.audio_path` (WAV 16 kHz mono 16 bits) et `language.code` ; elle écrit le bloc `transcription` ; sa seule erreur est `ASR_EMPTY`.
- Le cadrage place la langue **avant** la transcription, avec cette justification : *« Le modèle de transcription doit savoir quelle langue il écoute. »*
- La sortie de l'étape 3 est lue par l'**étape 4 (David)**, qui la traduit vers l'anglais. Les étapes 5 à 7 travaillent ensuite sur le texte anglais.
- Pour une entrée texte, l'étape 3 recopie `input.text` avec `skipped: true`.

### Règles du cadrage qui s'appliquent à l'étape 3

| Règle | Conséquence pour l'étape 3 |
|---|---|
| Interface `run(req: dict) -> dict`, lançable seule (`python -m pipeline.transcription`) | Le module reste utilisable sans le reste du pipeline |
| Un module n'écrit que dans son bloc | Rien d'autre que `transcription` |
| Pas d'exception qui remonte | `contract.fail(req, ErrorCode.ASR_EMPTY, Step.TRANSCRIPTION, …)` |
| `meta` est libre, et **aucun autre module ne doit en dépendre** | Voir D8 |
| Villes sous leur forme officielle du référentiel | Voir D6 |
| L'orchestrateur mesure la durée de chaque étape dans `trace` | La latence de l'étape 3 est mesurée par le pipeline |
| Au moins 5 paires `tests/transcription/in_XX.json` / `out_XX.json`, dont un cas d'erreur | À fournir (section 12) |
| Une branche par module `feat/<module>`, commits `type(module): description`, fusion par pull request relue | Branche `feat/transcription` |
| Toute modification du format d'échange passe par le cadrage et `contract.py`, annoncée à toute l'équipe | Voir les propositions de la section 11 |

### Exigences propres à l'étape 3

| Exigence | Détail | Source |
|---|---|---|
| Langues | Français, fon, et **mélange des deux à l'intérieur d'une même phrase** | Intervenant ; mesures du 16 décembre |
| Lieux | Écrire les villes du Bénin de façon à ce que l'étape 7 les retrouve, sans en inventer | Cadrage ; Dara |
| Fon | Tons et lettres ɖ, ɛ, ɔ écrits selon une convention écrite (D5) | Dara |
| Forme | Ponctuation et majuscules | Intervenant |
| Bruit | Les notes vocales réelles sont bruitées | Intervenant |
| Robustesse | Rien de compris → `ASR_EMPTY`, jamais de texte inventé | Cadrage ; Dara |
| Exécution | Démo en local sur le CPU du laptop (i7-8550U, 4 cœurs) ; entraînement sur Kaggle (T4) | Dara |
| Latence | 600 ms entre la fin de parole et le début de la réponse, **pour tout le système** (voir D10) | Intervenant |
| Évaluation | Audios de l'intervenant : vidéo de 7 min mélangeant fon et français, note vocale de 2 min en fon | Intervenant |

---

## 2. Historique

### v1 (12 décembre)

- Français : whisper-small d'origine + prompt citant les 17 villes de `data/cities_benin.csv` → 46/47 villes retrouvées, WER orthographique 10,3 %, 2,8 s par phrase sur CPU.
- Fon : whisper-small fine-tuné sur 49 h de JML (parole lue) → WER avec tons 29,6 %, CER avec tons 13,6 % (référence publique kanbior : 23,7 % / 11,0 %).
- Aiguillage vers l'un des deux modèles selon `language.code`.

### Évaluation de la v1 sur les audios de l'intervenant (16 décembre)

| Constat | Chiffre |
|---|---|
| Le mélange de langues est la norme | 77 % de la parole de la vidéo est mixte à l'intérieur d'un même morceau ; la note vocale contient surtout des mots français isolés dans du fon |
| whisper-small d'origine invente du français | « Merci d'avoir regardé la vidéo » sur une note en fon |
| Sa détection de langue est inutilisable | Probabilité « français » ≤ 0,23 (note) et ≤ 0,41 (vidéo), même sur du français |
| Le modèle fon n'est pas fiable en conversation | Mots justes, mots fon qui n'ont pas été dits, passages qui ne sont pas du fon correct |
| Aucun modèle ne change de langue dans une phrase | Mots français retrouvés : 0 à 27 % selon le cas |
| L'aiguillage par la confiance est impossible | Le modèle fon est le plus confiant sur 76 morceaux sur 85, dont 6 des 7 en français pur ; −0,07 sur « HUHUHU… » |
| Boucles et hallucinations | 7 (fon) et 9 (français) morceaux qui bouclent ; « Maman » inventé en début de morceau ; « SlowlyOneH attacker.com » |
| Latence | 2,5 à 3,6 s par morceau (médiane), quelle que soit sa durée |

### Ce qu'on garde de la v1

Mesurer la latence avant la qualité, séparer les voix entre entraînement et test (avec `assert`), n'utiliser le test qu'une fois, ne jamais passer les textes fon dans le normaliseur de Whisper, donner les scores avec et sans tons, tester sur les vrais audios avant de changer quoi que ce soit, ne jamais versionner les voix (`.gitignore`).

---

## 3. Les leçons retenues

| # | Erreur de raisonnement | Leçon |
|---|---|---|
| L1 | Modèle choisi sur les jeux disponibles, pas sur ce que le produit recevra | Construire le jeu de test du produit **avant** de choisir le modèle |
| L2 | CTC écarté car « sans ponctuation ni majuscules » | Distinguer ce qui vient de l'architecture et ce qui vient des données d'entraînement |
| L3 | Connaissance des villes mise dans un prompt | La connaissance du domaine va dans un référentiel branché sur le décodeur. Le prompt est limité (~224 tokens), tire vers ses propres mots (Abomey → Abomey-Calavi, Dantokpa → Dassa-Zoumè) et peut ressortir sur un audio vide |
| L4 | `ASR_EMPTY` déclenché seulement si le texte est vide | Détecter « rien à transcrire » **avant** le modèle |
| L5 | Aiguillage dur par `language.code` | Ne pas dépendre d'une décision amont quand le modèle peut la prendre lui-même |
| L6 | Fine-tuning fon reparti de zéro | Partir du meilleur modèle public disponible (kanbior) |
| L7 | Latence traitée comme un « chantier séparé » | La contrainte la plus dure décide de l'architecture en premier |
| L8 | Données mixtes fabriquées en collant un extrait fon et un extrait français | Les données synthétiques doivent imiter le phénomène observé : des **mots** français dans du fon |
| L9 | Confiance du modèle utilisée comme signal d'erreur | Vérifier qu'une confiance est calibrée avant de s'en servir |
| L10 | La latence pensée comme une propriété de l'étape 3 | La latence est une propriété **du système entier** : elle dépend aussi de l'enregistrement, de la détection de langue, de la traduction et du TTS |
| L11 | Squelette, référentiel et données créés seul, sans en informer l'équipe | Une décision prise seul dans un fichier partagé doit être **rendue visible tôt**, pour être validée ou contestée. Sinon, chaque membre risque de créer sa propre version (par exemple trois listes de villes aux graphies différentes) |

---

## 4. Décisions

Format : décision → raison → leçon concernée.

### D1 — VAD : deux rôles, dont un provisoire chez nous
**Décision :** une VAD (Silero) dans un fichier séparé, `pipeline/transcription/vad.py`, avec deux fonctions :

| Rôle | Fonction | Erreur | Destination finale |
|---|---|---|---|
| A. Détecter qu'il n'y a **aucune parole** dans l'enregistrement | `has_speech(audio)` | `ASR_EMPTY` tant qu'il est chez nous | **Étape 1** (`EMPTY_INPUT`, « aucune voix détectée » dans le cadrage). Rôle **provisoire** à l'étape 3 : on le supprime quand l'étape 1 l'assure |
| B. **Découper** l'audio en morceaux de parole (≤ 15 s) et ne jamais envoyer de silence au modèle | `speech_segments(audio)` | `ASR_EMPTY` si aucun morceau | **Étape 3, définitivement** |

**Raison :** supprime une source majeure d'hallucination, réduit l'audio traité, et sépare clairement ce qui partira à l'étape 1 de ce qui reste. Proposer à l'étape 1 le même modèle et les mêmes seuils, pour un comportement identique. (L4)
**Fait le 25 décembre** (`pipeline/transcription/vad.py`) : Silero 6.3 en ONNX, sans PyTorch. Mesuré sur le laptop (30 phrases de réglage) : WER 20,2 → 18,8 %, villes 44 → 45 sur 47, temps médian 1 160 → 846 ms. **Gardé** (`evaluation/module_step3_resultats.md`).

### D2 — Un seul modèle acoustique pour le français et le fon
**Décision :** un modèle unique entraîné sur fon + français + données mixtes, avec une tête de détection de langue par mot (apprentissage multitâche). C'est la **décision centrale** de la v2.
**Raison :** 77 % de la parole est mixte à l'intérieur des morceaux ; aucun aiguillage ne fonctionne (code de langue amont, détection de Whisper, confiance des modèles). (L5, L9)
**Conséquence pour le pipeline :** la justification du cadrage pour placer la langue avant la transcription (« le modèle doit savoir quelle langue il écoute ») ne s'applique plus à l'étape 3. `language.code` reste lu comme indice et pour l'anglais. Le modèle peut aussi **fournir la langue** de l'audio : proposition P4 (section 11).
**Garde-fou contre l'oubli du français :** ~25 % de données françaises dans chaque lot, et vérification sur FR-BJ-voyage à chaque version.

### D3 — Ce modèle unique est un CTC (sous réserve du test, section 9)
**Décision :** encodeur CTC (Omnilingual ASR CTC ou w2v-BERT 2.0), exporté en ONNX int8 pour le CPU. Taille visée : ~300M ; plus petit si nécessaire pour la latence.
**Mise à jour du 23 décembre :** taille fixée à **300M** (le 1B est trop lent sur le laptop). Point de départ retenu : **l'encodeur SSL d'Omnilingual 300M avec notre propre vocabulaire de 44 symboles** (candidat B), plutôt que le CTC complet avec ses 10 288 morceaux (candidat A). Mesures et raisons en section 9.1.
**Raison :**
- pas d'hallucination de phrases ni de boucles : chaque lettre doit être posée sur une trame d'audio, et il n'y a pas de génération qui se nourrit de sa propre sortie ;
- coût proportionnel à la durée réelle (pas de complétion à 30 s comme Whisper) ;
- compatible avec un fonctionnement par morceaux (D10) ;
- confiance par mot issue des probabilités par trame, à vérifier en calibration.
(L2, L4, L7)
**Remarque :** le module factice de l'étape 3 prévoyait déjà un CTC (MMS-1b-all).
**Ce qu'on perd :** la qualité du français offerte par le décodeur de Whisper ; le modèle de langue (D6) et les données françaises doivent compenser.

### D4 — Ponctuation apprise par le modèle
**Décision :** `.`, `,`, `?` dans le vocabulaire CTC, entraînement sur des transcriptions ponctuées. Majuscules en post-traitement : début de phrase par règle, noms de villes par le référentiel (D6).
**Repli :** petit modèle de restauration de ponctuation sur le texte. (L2)

### D5 — Tons du fon : vocabulaire NFD et convention écrite
**Décision :**
- vocabulaire : lettres de base (dont ɖ, ɛ, ɔ) et chaque marque de ton comme symbole combinant séparé (ɛ́ = ɛ + U+0301) ; NFC à la sortie ;
- une **convention d'écriture** écrite, alignée sur JML, avant toute transcription de référence : quels tons on écrit, ton du mot isolé ou ton prononcé, voyelles nasales, apostrophes, mots français et noms propres sans tons sous leur forme officielle.

**Rappel :** un ton est la hauteur de la voix sur une syllabe quand elle fait partie du mot. Aigu = haut (á), grave = bas (à), caron = montant (ǎ), circonflexe = descendant (â).
**Raison :** le modèle apprend les tons comme des unités ; la convention évite de compter comme erreurs de simples différences d'habitude (environ 22 % des mots JML ont plusieurs graphies tonales). Les tons comptent aussi pour la traduction de l'étape 4 (D12).

### D6 — Les villes : un seul fichier, lu par le décodeur
**Décision :**
- l'étape 3 lit les villes et leurs alias dans **`data/cities_benin.csv`**, via `pipeline/referential.py`, au lieu d'avoir sa propre liste dans le code (aujourd'hui la liste `CITIES` du notebook en est une copie) ;
- **ce fichier est une proposition de Dara** (17 villes, alias dont des formes fon : Glexwe, Hogbonou, Agbomè ; coordonnées et distances approximatives). Il répond au point « référentiel des villes du Bénin » du cadrage (chapitre 7 : *« un fichier unique dans `data/`, partagé par la normalisation, les positions et le graphe »*), mais **n'est pas encore validé par l'équipe** (proposition P1) ;
- au décodage, un **modèle de langue KenLM par classes** : phrases modèles de voyage (« de `<LIEU>` à `<LIEU>` en passant par `<LIEU>` », ordre inversé, etc.), où `<LIEU>` est remplacé par les noms et alias du fichier ; recherche en faisceau : `score = log P(audio | texte) + α · log P(texte) + β · nombre de mots + oov · lettres des mots inconnus`, dans notre propre décodeur (`pipeline/transcription/ctc_decoder.py`). `pyctcdecode` est écarté : il exige numpy < 2 et traite `mɛ.` et `mɛ` comme deux mots ;
- en plan B (Whisper), le prompt est construit à partir du **même fichier**.

**Raison :** une seule source de vérité. Si l'équipe ajoute une ville ou choisit un autre fichier, l'étape 3 suit en changeant un chemin, pas son code. Le modèle de langue n'a pas la limite de 224 tokens du prompt. (L3, L11)
**État au 23 décembre :** le modèle de langue fon général (sans classe `<LIEU>`) est mesuré, section 9.1. La classe `<LIEU>` reste à faire et à mesurer.
**Noms fon des villes (24 décembre) :** six villes ont un nom fon courant, présent dans JML à côté du nom français : `Kútɔ́nu` (Cotonou), `Xɔgbónu` (Porto-Novo), `Káláví` (Abomey-Calavi), `Glexwé` (Ouidah), `Agbǒmɛ` (Abomey), `Gbɔ̌xíkɔn` (Bohicon). Ils sont ajoutés aux alias de `data/cities_benin.csv`. L'étape 3 écrit la forme **prononcée** ; l'étape 7 la ramène au nom officiel grâce aux alias (`pipeline/referential.py` ignore les accents, donc `Kutɔnu` est reconnu aussi). **À annoncer à l'équipe**, car le fichier est partagé.
**Phrases de voyage en fon :** 17 phrases types (`FON_MOVE`, `FON_ASK`, `FON_NO_CITY` dans le notebook 08), construites sur les tournures de JML. Dara en a relu 15 ; les deux « mɔ̌to ɔ́ nɔ gosín … » sont reprises de JML. Google Traduction a été écarté : ses tons changent d'une phrase à l'autre. Ces phrases servent à apprendre, donc jamais à tester.
**Recherche des villes par le son (24 décembre, réglée, test décisif à faire) :** après le décodage, `pipeline/transcription/city_finder.py` reprend l'audio de chaque groupe de 1 à 4 mots et demande au modèle acoustique s'il peut se lire comme une ville du fichier, écrite de toutes les façons plausibles (`lo cosa`, `l'eau cosa` pour Lokossa). Une ville n'est écrite que si le son colle assez bien **et** qu'un mot de trajet la précède (« aller à », `xwe`, `gosín`). Aucun réentraînement ; temps à mesurer sur le laptop. Limite connue : « savait » et « Savè » ont le même son, seul le contexte les sépare.
**Lieux hors référentiel** (Dantokpa, Godomey, Savalou) : transcrits fidèlement ; l'étape 7 renvoie `UNKNOWN_PLACE`, comme prévu par le cadrage (cas d'usage 6).

### D7 — Règle anti-invention sur les lieux
**Décision :**
- ville reconnue avec une confiance élevée → forme officielle du fichier ;
- ville à faible confiance → on garde ce que le modèle a entendu ;
- le module ne force jamais un mot vers une ville connue ; la décision revient à l'étape 7.

**Raison :** forcer un mot inconnu vers la ville la plus proche, c'est inventer.

### D8 — `meta` pour nous, un champ officiel pour les autres
**Ce qu'est `meta` :** un sous-objet libre à l'intérieur d'un bloc, prévu par le cadrage (chapitre 5.1) pour les détails internes : nom du modèle, paramètres, durées, scores. Le cadrage interdit qu'un autre module en dépende, parce qu'il peut changer à tout moment sans prévenir. C'est la différence entre l'interface publique d'un module (stable) et ses détails internes.

**Décision :**
- `meta` sert au rapport et au débogage seulement :
  ```json
  "transcription": {
    "text": "Je veux aller de Cotonou à Parakou.",
    "skipped": false,
    "meta": {"model": "ctc-fr-fon-v2", "vad_segments": 2, "ms_model": 840}
  }
  ```
  (valeurs données à titre d'exemple) ;
- les informations utiles aux étapes suivantes (mots, langue par mot, confiance, alternatives pour les villes) deviennent une **proposition de champ officiel** `transcription.words`, à valider par l'équipe et à ajouter au cadrage et à `contract.py` (proposition P3). Tant qu'il n'est pas validé, les autres étapes ne lisent que `text` et `skipped`.

**Usage visé de `words` :** permettre à l'orchestrateur de demander une précision par le TTS sur une ville incertaine (« Vous avez dit Abomey ou Abomey-Calavi ? »), et aider l'étape 4 sur les phrases mixtes.

### D9 — Anglais inchangé
`language.code = eng` → Whisper d'origine, sans évaluation dédiée.

### D10 — Latence : ce que l'étape 3 contrôle, ce qui dépend de l'équipe
**Définition :** 600 ms entre la fin de la parole et le début de la réponse du système, comme dans une conversation. C'est un objectif **du système entier**. (L10)

**Les deux modes :**

| Mode | Cas | Mesure | Objectif |
|---|---|---|---|
| Direct | Commande de voyage au micro, quelques secondes | Délai après la fin de parole | 600 ms pour toute la chaîne ; part de l'étape 3 à fixer (proposition : 250–300 ms) |
| Fichier | Note de 2 min, vidéo de 7 min | RTF = temps de calcul ÷ durée de l'audio | RTF < 0,5 |

**Ce que l'étape 3 contrôle :** son temps de calcul une fois l'audio reçu, et le RTF en mode fichier. C'est ce que le test de la section 9 mesure.

**Ce qui dépend de l'équipe :**
- la **détection de fin de parole** au micro (étape 1). Dans le squelette de la branche `dara`, l'étape 1 enregistre une durée fixe de 6 s : c'est un module factice, à remplacer. Avec un seuil de silence de 0,5 s, la détection seule consommerait presque tout le budget : il faut viser 200 à 300 ms ;
- le temps de la **détection de langue** (étape 2), qui passe avant l'étape 3 ;
- un **fonctionnement par morceaux** (streaming) : traiter l'audio pendant que l'utilisateur parle, pour ne laisser que le dernier morceau à calculer après la fin de parole. Le contrat actuel ne le permet pas : l'étape 3 reçoit un fichier complet, après l'enregistrement et après la détection de langue. C'est la proposition P5.

**Budget indicatif de l'étape 3 en mode direct avec streaming :**

| Étape | Ordre de grandeur |
|---|---|
| Silence pour détecter la fin de parole (étape 1) | 200 à 300 ms |
| Calcul du dernier morceau | 50 à 200 ms (à mesurer) |
| Beam search + modèle de langue | 30 à 80 ms |

Whisper ne peut pas suivre ce schéma sur ce CPU (2,5 à 3,6 s par passage). (L7)

**Mesuré le 25 décembre : ce schéma est refusé avec notre modèle.** Quatre tailles de fenêtre essayées sur le laptop : le WER passe de 18,8 à 20,9–32,1 %, et même la plus courte donne 727 ms pour l'étape 3 seule. Le modèle a appris sur des phrases entières. **Décision :** un seul calcul complet, lancé dès 100 ms de silence, soit environ 950 ms attendus sans perte de qualité. **Les 600 ms pour toute la chaîne ne sont pas atteignables avec ce modèle sur ce laptop** ; options (GPU, modèle plus petit, phrase d'attente) dans `evaluation/mode_direct_resultats.md`.

### D11 — La sortie est une entrée non fiable
**Décision :** filtrer la sortie avant de l'écrire dans le bloc : caractères hors alphabet attendu (latin, ɖ ɛ ɔ, tons, ponctuation), URL, adresses, répétitions anormales. Les étapes qui utilisent un LLM ou un outil ne doivent jamais interpréter la transcription comme une instruction.
**Raison :** « SlowlyOneH attacker.com » montre qu'un ASR peut produire du texte arbitraire ; une instruction peut aussi être prononcée volontairement (injection par la voix).
**Ajout du 23 décembre :** fusionner une marque diacritique répétée (`bɛ́́` → `bɛ́`). Le CTC sur des marques séparées en produit parfois : 11 phrases de test sur 510 pour B, 7 pour A (notebook 04). Le nettoyage ne corrige rien d'autre ; il ne doit jamais deviner un mot.

### D12 — Tenir compte de l'étape 4 (traduction vers l'anglais)
**Décision :**
- tester avec David ce que devient la sortie de l'étape 3 après traduction : tons, mots français dans une phrase fon, noms de villes ;
- mesurer la qualité **de bout en bout** : à partir de l'audio, est-ce que les bonnes villes arrivent dans le bloc `normalized` ?

**Raison :** l'étape 3 n'est pas jugée seule. Un mauvais ton peut changer un mot fon, donc sa traduction. Une phrase fon contenant des mots français sera traduite comme du fon. Un WER de 10 % qui casse les noms de villes est pire qu'un WER de 15 % qui les garde intacts.

---

## 5. Architecture v2

### Mode fichier (contrat actuel)

```
input.audio_path (WAV 16 kHz mono)
   ▼
vad.has_speech ──(non)──► contract.fail(ASR_EMPTY)     [rôle A : provisoire, partira à l'étape 1]
   ▼
vad.speech_segments ──(aucun)──► contract.fail(ASR_EMPTY)
   ▼ morceaux ≤ 15 s
language.code == eng ? ──oui──► Whisper d'origine ───────────────┐
   ▼ non                                                         │
Encodeur CTC unique FR + fon (ONNX int8, CPU)                    │
   │ probabilités par caractère + langue par trame               │
   ▼                                                             │
Beam search + KenLM par classes (<LIEU> = data/cities_benin.csv) │
   ▼                                                             │
Post-traitement : NFC, majuscules, forme officielle si confiance │
haute (D7), filtrage de sécurité (D11)                           │
   ▼                                                             ▼
transcription = {"text", "skipped": false, "meta": {...}}
```

### Mode direct avec streaming (si la proposition P5 est acceptée)

```
Micro → morceaux de ~0,5 s pendant que l'utilisateur parle → même encodeur CTC, incrémental
→ fin de parole (200–300 ms de silence) → beam search + KenLM → post-traitement → transcription
```

Les modèles et le fichier des villes sont chargés une fois au démarrage, comme le graphe de l'étape 9.

---

## 6. Données

### Entraînement

| Source | Rôle | Part indicative |
|---|---|---|
| JML (fon, tons partout) | Base fon ; surpondérer les ~16 % de phrases qui contiennent déjà des mots français | ~50 % |
| Français (Labari fr-bj, Common Voice FR) | Préserver le français | ~25 % |
| Code-switching synthétique **au niveau du mot** : mots français isolés par alignement forcé, insérés dans des phrases fon à une frontière de mot | Imiter le mélange observé | ~10 % |
| Lecture des villes du fichier (noms et alias, en fon et en français, plusieurs voix) | Toponymes | ~10 % |
| TTS de l'étape 12 (villes rares) | Couverture | ≤ 5 % |

À ajouter dès que possible : de la conversation réelle en fon et mélangée (enregistrements de l'équipe et de proches, avec consentement).
**Augmentations :** bruit de rue (circulation, zémidjans, marché, vent), compression de messagerie (Opus bas débit), audio 8 kHz rééchantillonné.

**Choix du 23 décembre pour le notebook 07 (fon + français).** Common Voice FR n'est plus sur Hugging Face et demande une clé Mozilla Data Collective ; Labari est réservé à l'évaluation par ses auteurs. On prend donc :

| Source | Part | Licence | Remarque |
|---|---|---|---|
| JML, phrases en fon | 40 % | — | Contre l'oubli du fon |
| JML, phrases avec des mots entre guillemets | 15 % | — | Le mélange réel : les guillemets marquent le français et des noms |
| African Accented French (OpenSLR 57) | 15 % | Apache 2.0 | Cameroun, Gabon, Niger ; pas béninois |
| FLEURS français | 10 % | CC-BY-4.0 | Ponctué |
| MLS français ponctué (Ugiat) | 10 % | CC-BY-4.0 | Livres audio ; ponctuation ajoutée par une machine |
| Un extrait fon + un extrait français collés | 10 % | — | Première étape ; le collage au niveau du mot viendra si besoin |

Trois règles fixées avant les résultats : CER du fon au plus 1 point au-dessus de 11,4 ; WER sur Labari au plus 5 points au-dessus de whisper-small sans prompt ; plus de mots entre guillemets retrouvés dans le test JML qu'avec le modèle du notebook 05.

### Texte pour le modèle de langue

Corpus parallèles fon–français (FFR Dataset, Daily Dialogues), phrases modèles de voyage en français et en fon (avec `<LIEU>`), transcriptions d'entraînement.

### Règles

- Aucune voix du test dans l'entraînement (`assert` sur les locuteurs).
- Le test final ne sert qu'une fois par version.
- Textes fon nettoyés, jamais passés au normaliseur de Whisper.
- Les audios de l'intervenant ne servent qu'au test, jamais à l'entraînement ni au réglage ; ils restent hors du dépôt.
- Les voix enregistrées restent hors du dépôt (`.gitignore`).

---

## 7. Évaluation

### Jeux

| Jeu | Rôle | Contenu | Mesure principale |
|---|---|---|---|
| **Audios de l'intervenant + transcription de référence** | Test final (priorité n° 1) | Vidéo 7 min (mixte), note 2 min (fon) ; au moins 10 min transcrites par quelqu'un qui écrit le fon, selon D5 | WER/CER avec et sans tons, mots français retrouvés, boucles, RTF |
| Conversation-réglage (nouveau) | Réglage (α, β, seuils VAD) | Quelques minutes de conversation mixte enregistrées par l'équipe | Mêmes mesures |
| FR-BJ-voyage (existant) | Test | 30 commandes, 47 villes, pièges hors référentiel | Rappel des villes, WER ortho |
| FR-BJ-voyage+ (nouveau) | Test | Autres voix, autres lieux hors référentiel | Villes inventées |
| FON-voyage (nouveau) | Test | 20 à 30 commandes de voyage en fon | Rappel des villes, forme écrite des villes |
| VIDE (nouveau) | Test | 20 à 30 audios de silence, bruit, parole hors sujet | Texte inventé, taux d'`ASR_EMPTY` |
| Direct (nouveau) | Test latence | 20 commandes dites au micro sur le laptop | Délai après la fin de parole, p50 / p95 |
| JML 011 (existant) | Test | 510 clips fon, 105 voix jamais vues | WER/CER avec et sans tons |

### Métriques

- WER et CER, avec et sans tons, et taux d'erreur de ton. `WER = (substitutions + suppressions + insertions) / mots de la référence` : il dépasse 100 % quand le modèle invente.
- Mots français retrouvés dans les passages mixtes.
- Rappel et précision des villes.
- Taux d'hallucination sur VIDE ; nombre de morceaux qui bouclent.
- Calibration de la confiance : les mots faux ont-ils une confiance nettement plus basse que les mots justes ?
- Latence : délai après la fin de parole (p50, p95) ; RTF en mode fichier.
- **De bout en bout :** villes correctes dans `normalized` à partir de l'audio (avec les étapes 4 à 7).
- Résultats donnés en effectifs (ex. 46/47) tant que les jeux sont petits.

---

## 8. Ce qui n'est pas encore mesuré

- Les audios de l'intervenant : aucune référence transcrite pour l'instant. Tout ce qui est mesuré est de la parole surtout lue.
- La latence du modèle entraîné en ONNX int8 (la mesure du 22 décembre porte sur l'architecture, en PyTorch, avec des poids aléatoires : la vitesse est la même, la précision n'est pas mesurée).
- La traduction de l'étape 4 sur la sortie de l'étape 3.

---

## 9. Test de décision avant de basculer

On ne fine-tune pas avant de savoir quelle architecture peut tenir les contraintes. (L7)

### Étapes, dans l'ordre

1. **Lancer la section 10 du notebook fon** (Omnilingual CTC 1B sur JML 011) : CER du CTC sans entraînement. C'est l'action la moins chère qui peut confirmer ou invalider la direction CTC.
2. Mesurer sur le laptop un CTC ~300M en ONNX int8 : RTF, temps pour un morceau de 0,5 s, temps après la fin de parole.
3. Écrire la convention de tons (D5) et faire transcrire au moins 10 min des audios de l'intervenant ; mesurer le CTC sans entraînement dessus.
4. Fine-tuning court (quelques heures sur T4) sur fon + français + données mixtes au niveau du mot.
5. Comparer à la v1 sur tous les jeux de la section 7.

### 9.1 Résultats au 24 décembre

| Étape | État | Résultat |
|---|---|---|
| 1. CTC sans entraînement | Fait (notebook 03) | Omnilingual CTC 1B sur JML 011 : WER 85,0 %, CER 40,2 % (29,6 % sans tons), 28 % des tons écrits. Mots collés, `o` au lieu de `ɔ`, tons absents. |
| 2. Latence sur le laptop | Fait en PyTorch (`evaluation/latency_cpu_einstein.csv`) | 300M int8 : 1 s d'audio en 0,29 s, 5 s en 1,53 s (RTF ≈ 0,3). 1B : RTF 0,65 à 1,6, éliminé. Mode fichier : OK. Mode direct : limite, il faudra le streaming et l'ONNX. |
| 3. Référence de l'intervenant | À faire | — |
| 4. Fine-tuning | Fait en fon + français (notebooks 04, 05 et 07) | Voir ci-dessous |
| 5. Comparaison à la v1 | Fon : fait. Français : fait sur FR-BJ-voyage, à compléter sur les audios de l'intervenant | Voir ci-dessous |

**Notebook 04 : deux points de départ pour un CTC 300M, même recette** (49 h de JML, 2 000 pas, lot de 16, test sur 510 clips et 105 locuteurs jamais vus) :

| Modèle | WER | CER | CER sans tons | Tons écrits |
|---|---|---|---|---|
| v1 : notre whisper-small fon (49 h) | 29,6 | 13,6 | — | — |
| A · CTC 300M complet (10 288 morceaux) | 36,5 | **13,9** | **11,2** | 98 % |
| B · encodeur SSL 300M + notre vocabulaire (44 symboles) | **35,8** | 14,3 | 11,6 | 98 % |

- **La conversion communautaire est fidèle** : le 1B converti au format `transformers` retrouve le 1B officiel à 1,4 % d'écart en caractères (CER 40,0 % contre 40,2 %).
- **Bootstrap par locuteur** (10 000 tirages, `evaluation/bootstrap_ctc.py`) : A a un léger avantage en CER (écart de 0,4 point, IC 95 % de −0,1 à +0,7), venu des lettres de base et non des tons. L'écart de WER n'est pas significatif.
- **B ponctue mieux** : 75 % de `?` justes contre 54 %, et plus de virgules retrouvées. Aucun des deux ne sort de symbole hors alphabet.
- **B rattrapait A à chaque validation** (écart de CER : 5,7 → 3,1 → 2,0 → 0,4 point), et les deux étaient encore en progrès au pas 2 000.
- **WER plus haut que Whisper à CER égal** : les lettres sont bonnes, mais les frontières de mots sont fausses (`dotóxwéénɛ` pour `dotóxwé énɛ́`). C'est le rôle du modèle de langue (D6).

**Décision :** B, entraîné plus longtemps (notebook 05, 8 000 pas). À CER proche, notre règle donnait B : il respecte D4 et D5 par construction et ponctue mieux. **Condition de révision :** si B reste derrière A avec un écart significatif après 8 000 pas, on entraîne A aussi longtemps et on compare à durée égale. Détail : `evaluation/ctc04_A_vs_B_resultats.md`.

**Notebook 05 : B entraîné 8 000 pas** (mêmes 49 h, 4 h 44 de GPU) et **notebook 06 : modèle de langue** KenLM 4-grammes (82 712 phrases JML, sans les phrases ni les locuteurs d'évaluation). Même test, 510 clips :

| Système | WER | CER | WER sans tons | CER sans tons |
|---|---|---|---|---|
| v1 : notre whisper-small fon (49 h) | 29,6 | 13,6 | 23,7 | — |
| kanbior (whisper-small, 105 h) | 23,7 | 11,0 | 18,4 | — |
| B, 2 000 pas | 35,8 | 14,3 | 29,1 | 11,6 |
| B, 2 000 pas + modèle de langue | 26,1 | 11,6 | 20,8 | 9,7 |
| **B, 8 000 pas** | **28,3** | **11,4** | **22,1** | **9,2** |
| **B, 8 000 pas + modèle de langue** | **22,0** | **10,0** | **16,8** | **8,2** |

- **Meilleur système à ce jour : B long + modèle de langue.** Le modèle de langue lui apporte −6,2 points de WER (IC 95 % par locuteur : −7,0 à −5,4) ; 679 mots réparés pour 147 abîmés. Le gain est plus petit que sur B 2 000 pas : un meilleur modèle acoustique laisse moins à réparer. Réglage : α = 0,5, β = 0,5, oov = −2,0, unk = 1.
- **B long passe devant notre whisper-small** avec les mêmes 49 h de données, sans modèle de langue. Tons écrits : 99 %. Questions : 79 % de précision, 81 % de rappel.
- **La validation plafonne** (CER 11,9 au pas 7 000, 12,1 au pas 8 000). Le pas 7 000 est gardé. Plus de pas n'aideront guère ; plus de données, peut-être : seules les archives 000 à 002 (et une partie de 011) servent à l'entraînement audio.
- **Effet du modèle de langue sur B 2 000 pas :** −9,6 points de WER (IC 95 % par locuteur : −10,5 à −8,8) ; 1 078 mots réparés pour 132 abîmés. Décodage : 0,7 % de la durée de l'audio.
- **Leçon : un WER qui baisse ne prouve pas que le texte s'améliore.** La version 1 du décodeur collait des phrases entières et son WER baissait quand même. Garde-fous : CER de validation non dégradé, et nombre de mots à 5 % près de la référence.
- **Limite :** le modèle de langue et le test viennent du même corpus (JML ; 0,7 % de mots inconnus). Le gain sera sans doute plus faible sur les audios de l'intervenant.

**Décision :** B est confirmé ; la condition de révision du notebook 04 ne se déclenche pas (11,4 contre 13,9 pour A, à durée d'entraînement différente). Détail : `evaluation/ctc05_06_resultats.md`.

**Notebook 07 : un seul modèle fon + français** (8 000 pas de plus, à partir de B long ; sans modèle de langue) :

| Test | Avant (fon seul) WER / CER | Après WER / CER | whisper-small WER / CER |
|---|---|---|---|
| Fon, JML 011 (510) | 28,3 / 11,4 | **27,6 / 11,1** | — |
| Français, accents africains, AAF (373) | 105,9 / 58,1 | 24,9 / **7,7** | **15,7** / 8,9 |
| Français, accent béninois, Labari (209) | 97,3 / 41,6 | 32,5 / 9,5 | **13,9 / 7,0** |
| Fon + français collés (150) | 50,4 / 28,1 | **24,6 / 8,5** | — |
| FR-BJ-voyage (30, une voix) | 98,1 / 46,6 | 48,7 / 18,4 | **22,7 / 9,6** |

- **Règle 1, fon non oublié : OUI.** Le CER baisse même de 0,4 point.
- **Règle 2, français utilisable : NON.** 18,6 points de WER de plus que whisper-small sur Labari, pour 5 autorisés. Le CER est pourtant proche (9,5 contre 7,0) : ce sont surtout des fautes d'orthographe (`anoncé`, `partie`, `midit`).
- **Règle 3, mélange en progrès : OUI.** 92 mots entre guillemets retrouvés sur 201, contre 82. Cela reste moins de la moitié.
- Aucune transcription française ne contient de lettre fon (0 sur 582).
- **Les villes sont le point faible :** `Lokossa` → `l'eau cosa`, `Abomey` → `abomé`.

**Suite :** modèle de langue bilingue avec les villes (notebook 08), prévu avant de relancer un entraînement. Trois KenLM (fon, français, voyage) mélangés mot par mot (`MixedLM` dans `ctc_decoder.py`), ce qui remplace la classe `<LIEU>` prévue en D6 : les villes sont apprises dans des phrases de voyage générées depuis `data/cities_benin.csv`, moitié en français, moitié en fon.

**Notebook 08 : modèle de langue bilingue** (24 décembre, mesure complète). Aucun réentraînement : c'est le modèle du notebook 07, décodé avec les trois KenLM.

| Test | Sans modèle de langue WER / CER | Fon + français + voyage WER / CER | whisper-small sans prompt WER / CER |
|---|---|---|---|
| Fon, JML 011 (510) | 27,6 / 11,1 | **21,7 / 9,6** | — |
| Français, accents africains, AAF (373) | 24,9 / 7,7 | **13,5 / 5,2** | 15,7 / 8,9 |
| Français, accent béninois, Labari (209) | 32,5 / 9,5 | 17,7 / **6,4** | **13,9** / 7,0 |
| Fon + français collés (150) | 24,6 / 8,5 | **18,7 / 7,0** | — |
| FR-BJ-voyage (30, une voix) | 48,7 / 18,4 | 31,2 / 13,2 | **22,7 / 9,6** |

- **Gain net sur les cinq tests** (aucun intervalle de confiance à 95 % ne contient zéro).
- **Règle 2 du notebook 07 (Labari, au plus 5 points d'écart) : atteinte, 3,8 points, mais AVEC modèle de langue.** La règle avait été écrite pour le modèle seul, et whisper-small est mesuré sans modèle de langue externe : à dire à l'oral.
- **Mots français dans le fon :** 120 mots entre guillemets retrouvés sur 201, contre 92.
- **Villes :** Labari 20 sur 39 (whisper-small sans prompt : 5) ; FR-BJ-voyage 27 sur 47 (5). **Aucune ville inventée**, sur aucun test. Mais la v1, avec le prompt des villes, en retrouvait 46 sur 47 : **le critère « rappel des villes ≥ v1 » n'est pas atteint.**
- Le modèle voyage apporte peu (3 villes de plus sur FR-BJ-voyage). Les villes ratées le sont dans le modèle acoustique (`l'eau cosa`, `savait`, `à la dat`).
- Détail et réserves : `evaluation/ctc07_08_resultats.md`.

**Décision :** le modèle acoustique et les trois KenLM sont figés. Une seule amélioration avant l'intégration, car les villes sont le cœur du projet : la recherche des villes par le son (notebook 09, D6). **Objectif fixé avant la mesure : au moins 85 % des villes trouvées et au plus 1 inventée**, sur `data/voyage_villes/` (60 phrases nouvelles, 4 autres voix). FR-BJ-voyage devient un jeu de réglage. S'il n'est pas atteint : enregistrer des villes et réentraîner (Lokossa, Kandi, Malanville, Allada, Savè et Pobè n'apparaissent pas dans nos recherches dans JML).

**Notebook 09, version 1 : villes par le son** (seuil −0,6, choisi sur le réglage et la validation)

- **Réglage** (FR-BJ-voyage, optimiste) : 27 → 44 villes sur 47, aucune inventée.
- **Contrôle** : Labari 20 → 28 villes sur 39 et WER de 17,7 à 17,3 ; WER du fon inchangé. **Deux villes signalées comme inventées** sur 1 242 clips : `agbɔ̌n` → Agbomè en fon, et « Abomey-Calavi » réduite à « Abomey ». Le critère « aucune inventée » n'est donc pas tenu sur ce contrôle ; les seuils ne sont pas retouchés.
- **Test décisif à faire** sur `data/voyage_villes/`. Détail : `evaluation/villes09_resultats.md`.

### Critères pour adopter le CTC

- Mode fichier : RTF < 0,5 ; mode direct : 1 s d'audio traitée en nettement moins de 1 s ;
- sur la référence de l'intervenant : WER/CER meilleurs que la v1, et plus de mots français retrouvés ;
- aucune boucle, taux d'hallucination proche de zéro sur VIDE ;
- CER fon avec tons sur JML 011 ≤ 13,6 % (niveau v1), ou courbe clairement en dessous ;
- rappel des villes ≥ v1, sans ville inventée sur les pièges.

### Plan B si le CTC ne passe pas : un Whisper unique corrigé

- Un seul whisper-small fine-tuné **à partir de kanbior** (si sa licence le permet) sur fon + français + données mixtes au niveau du mot.
- VAD (D1), morceaux courts, réglages anti-boucle : `no_repeat_ngram_size`, `compression_ratio_threshold`, `condition_on_previous_text=False`, repli en température.
- Prompt des villes construit à partir de `data/cities_benin.csv`, prompts variés pendant l'entraînement.
- Réduction du contexte audio de l'encodeur, compensée par le fine-tuning.

Limites connues : boucles et hallucinations réduites, pas supprimées ; mode direct à 600 ms très difficile sur ce CPU.

---

## 10. Risques

| Risque | Effet | Parade |
|---|---|---|
| CTC trop lent sur le CPU | Mode direct hors budget | Test section 9 ; modèle plus petit ; plan B |
| Français moins bon qu'avec Whisper | Mots ou villes ratés | KenLM, 25 % de français, comparaison FR-BJ-voyage |
| Ponctuation apprise trop faible | Exigence non tenue | Restauration de ponctuation (D4) |
| Peu de conversation réelle en fon | Écart lu / conversation | Enregistrements, augmentation, insertion de mots |
| Convention de tons mal suivie | Score avec tons faussé | Convention écrite, double annotation, score sans tons |
| **Plusieurs listes de villes dans l'équipe** | Ville bien transcrite mais `UNKNOWN_PLACE` plus loin | Présenter `data/cities_benin.csv` à l'équipe (P1) |
| **Squelette non adopté par l'équipe** | Interfaces différentes au moment de l'intégration | Le présenter tôt (P2) ; l'étape 3 ne dépend que du cadrage |
| Endpointing trop court | Phrase coupée pendant une hésitation | Régler le seuil sur le jeu Direct |
| Texte arbitraire en sortie | Erreur ou injection dans les étapes suivantes | Filtrage D11 |

---

## 11. Propositions à présenter à l'équipe

| # | Proposition | Concerne | Pourquoi |
|---|---|---|---|
| P1 | Adopter `data/cities_benin.csv` (+ `edges_benin.csv`, `pipeline/referential.py`) comme référentiel unique, avec un responsable pour vérifier coordonnées et distances | Haryis, Aristofane, Maéssarath | Point ouvert du cadrage ; éviter plusieurs listes de villes |
| P2 | Présenter le squelette de la branche `dara` (orchestrateur, contrat, modules factices, tests) comme base d'intégration, par une pull request relue | Toute l'équipe, Franck | Le cadrage demande des modules testables seuls avec des exemples JSON : le squelette le permet déjà |
| P3 | Ajouter un champ officiel `transcription.words` (mot, langue, confiance, alternatives) au cadrage et à `contract.py` | Franck, David, Mériadeck, Haryis | Les autres étapes ne peuvent pas dépendre de `meta` |
| P4 | Pour une entrée audio, la langue fournie par le modèle de l'étape 3 ; l'étape 2 reste pour le texte et pour écarter les langues non traitées | Franck | Le modèle unique n'a plus besoin de connaître la langue à l'avance ; on gagne le temps de l'étape 2 |
| P5 | Détection de fin de parole à l'étape 1 (même VAD que l'étape 3), puis un mode streaming où l'étape 1 transmet l'audio par morceaux à l'étape 3 | Franck | Seul moyen de viser 600 ms pour tout le système |
| P6 | Fixer la part de chaque étape dans les 600 ms | Toute l'équipe | La latence est une propriété du système (L10) |
| P7 | Tester la traduction de l'étape 4 sur la sortie de l'étape 3 (tons, mots français, villes) | David | Mesure de bout en bout (D12) |

---

## 12. Prochaines étapes, dans l'ordre

*(Faits : notebooks 03 à 08. Le modèle est figé.)*

0. **Notebook 09** : réglage fait ; faire enregistrer `data/voyage_villes/`, puis relancer pour le test décisif.
1. **Notebook 10** (fait) : ONNX int8, 1 262 → 356 Mo. Règle fixée avant la mesure : le WER de validation du système complet ne monte pas de plus de 0,5 point dans chaque langue. Résultat : fon +0,00, français +0,54, donc **refusé** (`evaluation/int8_10_resultats.md`). **Notebook 11** (fait) : l'entrée et la sortie du réseau restent en 32 bits. **Accepté** : fon −0,07, français +0,26 en validation, aucune perte au test, 358 Mo (`evaluation/int8_11_resultats.md`). C'est la version à livrer. Poids limités à 7 bits utiles (`reduce_range`), car le i7-8550U n'a pas VNNI et des poids sur 8 bits pleins peuvent y faire déborder les calculs. **Latence réelle mesurée :** RTF 0,17, 1 152 ms de médiane pour 5 à 8 s d'audio (`evaluation/latence_laptop_resultats.md`).
2. **Fait** : le vrai module remplace le module factice (`pipeline/transcription/__init__.py`), avec `ASR_EMPTY` et la mise en forme D11 (`postprocess.py`). Confirmé sur le laptop : 846 ms de médiane, WER 18,8 % et 45 villes sur 47 sur le jeu de réglage.
3. **Fait** : `vad.py` (D1). **Mode direct mesuré :** les fenêtres sont refusées, un seul calcul lancé dès 100 ms de silence est gardé (`pipeline/transcription/streaming.py`). Il faut que l'étape 1 détecte la fin de parole au micro (P5).
4. Paires `tests/transcription/in_XX.json` / `out_XX.json` : **fait**, 5 paires. Quatre utilisent la voix de Dara, qui n'est pas dans le dépôt : ces tests sont ignorés sur les autres machines.
5. Écrire la convention de tons (D5) et transcrire des audios de l'intervenant (test uniquement) ; y comparer le système à la v1.
6. Villes : voir avec l'étape 7 comment rapprocher une ville mal écrite du référentiel, sans rien inventer (D7).
7. Envoyer à l'équipe le message sur le référentiel (P1) et présenter le squelette (P2).
8. Travailler sur la branche `feat/transcription`, fusion par pull request relue.
