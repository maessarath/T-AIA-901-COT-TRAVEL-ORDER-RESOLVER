# Notebooks 05 et 06 · Entraînement long de B et modèle de langue

23 décembre 2026. Test : 510 clips de JML (archive 011), 105 locuteurs absents de l'entraînement.

## Notebook 05 · B, 8 000 pas (Kaggle, version 3, 17 044 s sur T4)

Validation (305 clips) :

| Pas | Perte | WER | CER | CER sans tons |
|---|---|---|---|---|
| 1 000 | 0,70 | 48,0 | 20,7 | 17,3 |
| 2 000 | 0,62 | 39,8 | 17,2 | 14,3 |
| 3 000 | 0,55 | 36,6 | 15,7 | 13,2 |
| 4 000 | 0,54 | 33,7 | 14,7 | 12,3 |
| 5 000 | 0,53 | 32,3 | 14,1 | 11,8 |
| 6 000 | 0,52 | 29,8 | 12,7 | 10,6 |
| **7 000 (gardé)** | 0,48 | 27,6 | **11,9** | 9,7 |
| 8 000 | 0,48 | 27,6 | 12,1 | 10,0 |

Test : **WER 28,3, CER 11,4** (sans tons : 22,1 et 9,2). Le nettoyage des marques répétées touche 10 phrases et fait passer le CER de 11,5 à 11,4. Tons écrits : 99 %. Questions : précision 79 %, rappel 81 %. Virgules : 160 prédites, au plus 130 retrouvées sur 309.

## Notebook 06 · Modèle de langue (version 2, sur le modèle B 2 000 pas du notebook 04)

KenLM 4-grammes : 82 712 phrases, 1 467 321 mots, 15 073 mots différents, 12,3 Mo. 12 phrases retirées car identiques à une phrase d'évaluation. Mots du test inconnus : 0,7 %.

| Décodage | WER | CER | WER sans tons | CER sans tons |
|---|---|---|---|---|
| Glouton | 35,7 | 14,3 | 29,1 | 11,6 |
| Faisceau seul | 35,4 | 14,2 | 28,7 | 11,5 |
| **Faisceau + modèle de langue** | **26,1** | **11,6** | **20,8** | **9,7** |

- Réglage choisi sur la validation parmi 180 : α = 0,5, β = 1,5, oov = −1,5. Les dix meilleurs réglages tiennent en 0,2 point de WER : le choix est stable.
- Écart de WER : −9,6 points, IC 95 % par locuteur [−10,5 ; −8,8].
- 1 078 mots réparés, 132 abîmés. Mots écrits : 9 060 pour 9 015 dans la référence.
- Temps de décodage : 28,5 s pour 4 093 s d'audio, un cœur.

**Défaut restant :** quand plusieurs mots inconnus se suivent, souvent du français, ils sont parfois collés (`miipénúmitɔnɖovitumatenɛ́bǐ`). Cause : KenLM fait payer cher chaque mot inconnu. La version 3 teste une variante où un mot inconnu ne paie que ses lettres (`unk = 0`).

## Notebook 06 · Version 3, sur le modèle B 8 000 pas du notebook 05

| Décodage | WER | CER | WER sans tons | CER sans tons |
|---|---|---|---|---|
| Glouton | 28,3 | 11,4 | 22,0 | 9,1 |
| Faisceau seul | 28,2 | 11,4 | 21,9 | 9,1 |
| **Faisceau + modèle de langue** | **22,0** | **10,0** | **16,8** | **8,2** |

- Réglage choisi sur la validation parmi 300 : α = 0,5, β = 0,5, oov = −2,0, unk = 1.
- **La variante `unk = 0` n'est pas retenue** : 21,7 contre 21,4 de WER en validation. L'écart est petit, et son CER est un peu meilleur (10,3 contre 10,4), mais la règle fixée portait sur le WER.
- Écart de WER : −6,2 points, IC 95 % par locuteur [−7,0 ; −5,4]. 679 mots réparés, 147 abîmés (4,6 pour 1 ; 8,2 pour 1 sur B 2 000 pas).
- Mots écrits : 8 903 pour 9 015 dans la référence. Décodage : 21,6 s pour 4 093 s d'audio, un cœur.
- Repères : whisper-small fon 29,6 / 13,6 ; kanbior 23,7 / 11,0 (WER / CER), sans modèle de langue externe.

## Prudence

- Les scores de whisper-small et de kanbior sont mesurés sans modèle de langue externe, et l'écart avec eux n'a pas été testé par bootstrap.
- Le modèle de langue vient du même corpus que le test : le gain sera sans doute plus faible sur les audios de l'intervenant.
- Rien n'est encore mesuré en français ni sur les villes.
