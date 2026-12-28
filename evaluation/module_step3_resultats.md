# Module complet de l'étape 3 sur le laptop

25 décembre 2026, machine « einstein ». 30 phrases de FR-BJ-voyage (**jeu de réglage**, voix de Dara). Chiffres par fichier : `check_step3_einstein.csv`.

| | WER | Villes | Inventées | Temps médian | 95e centile |
|---|---|---|---|---|---|
| A. Audio entier | 20,2 % | 44 / 47 | 0 | 1 160 ms | 1 431 ms |
| **B. Module livré, silences enlevés** | **18,8 %** | **45 / 47** | 0 | **846 ms** | 1 151 ms |

**Règle fixée avant la mesure : respectée** (WER +1 point au plus, aucune ville perdue ni inventée en plus). On garde le découpage aux silences.

- Environ 27 % de temps en moins, parce que 28 % des enregistrements sont du silence. RTF 0,13.
- Le WER baisse de 1,4 point (56 erreurs → 52) et une ville est gagnée (Savè). Sur 30 phrases, c'est une indication, pas une preuve que le découpage améliore la qualité.
- Quelques phrases sont moins bonnes (« lundi » → « l'un dit »), d'autres meilleures (« savait » → Savè, « rejoindra » → « rejoindre »).

## Prudence

Ces phrases ont servi à régler la recherche des villes : 45 / 47 est un score optimiste. La vraie mesure reste `data/voyage_villes/` (60 phrases, 4 autres voix).
