# Notebook 11 · Version légère retenue

25 décembre 2026. Même règle que le notebook 10 : au plus +0,5 point de WER en validation, dans chaque langue.

**Version acceptée dès le premier essai :** tout en int8, sauf l'entrée (projection) et la sortie (dernière couche), gardées en 32 bits. Aucune des 24 couches n'a eu besoin d'être protégée. **358 Mo** au lieu de 1 262.

| Jeu | WER / CER, 32 bits | WER / CER, version légère | Écart de WER |
|---|---|---|---|
| Validation, fon (305) | 21,27 / 10,21 | 21,19 / 10,05 | −0,07 |
| Validation, français (262) | 26,98 / 11,38 | 27,24 / 11,47 | +0,26 |
| Test, fon JML 011 (510) | 21,66 / 9,56 | 21,52 / 9,50 | −0,14 |
| Test, français AAF (373) | 13,54 / 5,21 | 13,50 / 5,15 | −0,04 |

- **Pas de ville perdue ni inventée en plus.** En fon, la fausse ville signalée au notebook 09 disparaît, par chance plus que par progrès.
- **Sensibilité :** les couches du milieu sont les plus fragiles (8, puis 9, 7 et 15), mais la pire n'explique que 7 % de l'écart. L'erreur est répartie, il n'y a pas de couche coupable.

## Prudence

- Entre les notebooks 10 et 11, l'écart en français passe de +0,54 à +0,26, alors que l'écart moyen de probabilité ne baisse que de 0,0235 à 0,0224. **Une partie du gain est sans doute du hasard**, avec 262 clips. Ce qui rassure : le test, regardé une seule fois sur cette version, ne montre aucune perte.
- Les petites améliorations du test (−0,14 ; −0,04) sont du bruit, pas un progrès.

## Vitesse sur Kaggle (tout compris)

1 s d'audio en 205 ms, 2 s en 351 ms, 5 s en 867 ms, 10 s en 1 794 ms. Plus rapide qu'au notebook 10 surtout parce que la machine était différente : le calcul est presque le même. **Seule la mesure sur le laptop compte.**
