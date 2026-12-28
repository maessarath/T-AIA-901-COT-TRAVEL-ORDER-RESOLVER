# Notebook 04 · CTC fon A contre B : résultats

Kaggle `daraell/04-ctc-fon-a-vs-b`, version 5 (22 décembre 2026), 2 h 54 sur T4. Test : 510 clips de JML (archive 011), 105 locuteurs absents de l'entraînement. Entraînement : mêmes 49 h pour les deux, 2 000 pas, lot effectif 16.

## Scores

| Modèle | WER | CER | WER sans tons | CER sans tons | Tons écrits |
|---|---|---|---|---|---|
| kanbior (whisper-small, 105 h) | 23,7 | 11,0 | 18,4 | — | — |
| Notre whisper-small fon (49 h) | 29,6 | 13,6 | 23,7 | — | — |
| Omnilingual CTC 1B officiel, sans entraînement | 85,0 | 40,2 | 73,7 | 29,6 | 28 % |
| Omnilingual CTC 1B converti, sans entraînement | 85,0 | 40,0 | 73,4 | 29,4 | — |
| A · CTC 300M converti, sans entraînement | 91,4 | 45,7 | 82,2 | 34,3 | — |
| **A · CTC 300M converti, 2 000 pas** | 36,5 | **13,9** | 29,7 | **11,2** | 98 % |
| **B · SSL 300M + notre vocabulaire, 2 000 pas** | **35,8** | 14,3 | **29,1** | 11,6 | 98 % |

Conversion validée sur les 510 clips : 1,4 % d'écart en caractères entre le 1B converti et l'officiel.

## Courbes de validation (CER, 305 clips)

| Pas | A | B | Avance de A |
|---|---|---|---|
| 500 | 18,5 | 24,2 | 5,7 |
| 1 000 | 16,2 | 19,2 | 3,1 |
| 1 500 | 14,9 | 16,9 | 2,0 |
| 2 000 | 14,3 | 14,7 | 0,4 |

Les deux courbes descendent encore au pas 2 000 : les deux modèles sont sous-entraînés.

## L'écart est-il réel ? Bootstrap apparié (10 000 tirages)

Écart = B − A, en points. Calcul refait depuis `ctc_A_vs_B_jml011.csv` ; les totaux retombent sur ceux du notebook (A 13,92, B 14,31).

| Métrique | Écart | IC 95 % (tirage par clip) | IC 95 % (tirage par locuteur) | P(B meilleur), par locuteur |
|---|---|---|---|---|
| CER | +0,39 | [+0,10 ; +0,86] | [−0,06 ; +0,74] | 0,05 |
| WER | −0,77 | [−1,56 ; +0,94] | [−1,96 ; +0,39] | 0,92 |
| CER sans tons | +0,42 | [+0,07 ; +0,92] | [+0,02 ; +0,78] | 0,02 |
| WER sans tons | −0,62 | [−1,37 ; +0,88] | [−1,93 ; +0,72] | 0,85 |

Le tirage par locuteur est la bonne référence : les clips d'un même locuteur se ressemblent, donc les tirer un par un donne un intervalle trop étroit. Par locuteur, A est meilleur pour 54 locuteurs, B pour 46 (5 à égalité).

**Lecture :** A a un **léger avantage en CER**, de l'ordre de 0,4 point (3 % relatifs), à la limite du significatif. Il vient des lettres de base, pas des tons (l'écart est le même sans tons). En WER, B fait un peu mieux, mais ce n'est pas significatif.

## Ce que sortent les modèles

| | A | B |
|---|---|---|
| Symboles hors de notre alphabet | 0 | 0 |
| Phrases avec une marque répétée (`bɛ́́`) | 7 | 11 |
| `?` prédits (27 vraies questions) | 39, dont 21 justes : précision 54 %, rappel 78 % | 28, dont 21 justes : précision 75 %, rappel 78 % |
| Virgules prédites (309 dans les références) | 106, au plus 82 retrouvées | 157, au plus 120 retrouvées |

- Après fine-tuning, A n'a jamais sorti de caractère hors alphabet sur ce test. L'argument « B ne peut pas inventer de symbole » reste une **garantie par construction**, pas un défaut observé chez A.
- Les marques répétées touchent les deux modèles : c'est un effet du CTC sur des marques séparées, à corriger en sortie (D11).
- B ponctue mieux : moins de fausses questions, plus de virgules.

## Décision

**B est retenu et entraîné plus longtemps** (notebook 05, 8 000 pas). Raisons :
1. L'écart de CER est petit (0,4 point) et à la limite du significatif. Notre règle disait : à CER proche, B l'emporte.
2. B rattrapait A à chaque validation et descendait plus vite.
3. B ponctue mieux (D4), écrit les tons selon notre convention (D5), et ne peut sortir que nos 44 symboles.

**Condition de révision :** si, après 8 000 pas, B reste derrière A avec un écart significatif au bootstrap par locuteur, on entraîne A aussi longtemps et on compare à durée égale.

Recalcul : `python evaluation/bootstrap_ctc.py evaluation/ctc04/ctc_A_vs_B_jml011.csv A B --split evaluation/omnilingual/splits/test.csv`
