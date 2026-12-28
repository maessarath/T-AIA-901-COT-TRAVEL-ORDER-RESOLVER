# Vitesse réelle sur le laptop de la démo

25 décembre 2026, machine « einstein » (i7-8550U, 4 cœurs), version légère du notebook 11, 4 fils de calcul, 30 phrases de FR-BJ-voyage (5 à 8,6 s chacune, silences compris). Temps par fichier : `latency_onnx_einstein.csv`.

| | Médiane | 95e centile |
|---|---|---|
| Modèle acoustique | 1 062 ms | 1 391 ms |
| Décodeur + modèles de langue | 36 ms | 59 ms |
| Villes par le son | 34 ms | 115 ms |
| **Total** | **1 152 ms** | **1 485 ms** |

- **Mode fichier : objectif tenu.** RTF 0,17 pour une limite de 0,50. Une vidéo de 7 min demanderait environ 1 min 10 (estimation).
- **Mode direct : objectif non tenu si on attend la fin de l'enregistrement.** 1 s d'audio en 221 ms, 2 s en 315 ms, 5 s en 839 ms. Pour 600 ms sur toute la chaîne, il faut calculer pendant que la personne parle (D10).
- Chargement 1,6 s, mémoire 1,1 Go.
- Avant (PyTorch int8, poids aléatoires, 23 décembre) : 5 s en 1 530 ms. L'ONNX est donc environ 1,8 fois plus rapide.
- Le modèle acoustique prend 92 % du temps : c'est là qu'il faut gagner, pas dans le décodeur.
