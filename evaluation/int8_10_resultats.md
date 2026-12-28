# Notebook 10 · Version légère (ONNX int8) : refusée de justesse

Lancé le 24 décembre 2026. Règle écrite avant la mesure : sur la validation, système complet, le WER ne monte pas de plus de 0,5 point dans chaque langue.

- **Contrôle 1, ONNX fidèle à PyTorch : oui** (écart maximal 0,00007).
- **Taille :** 1 262 Mo → 356 Mo.

| Jeu | WER / CER, 32 bits | WER / CER, int8 | Écart de WER |
|---|---|---|---|
| Validation, fon (305) | 21,27 / 10,21 | 21,27 / 10,16 | +0,00 |
| **Validation, français (262)** | 26,98 / 11,38 | 27,52 / 11,74 | **+0,54 (limite 0,5)** |
| Test, fon JML 011 (510) | 21,66 / 9,56 | 21,60 / 9,53 | −0,06 |
| Test, français AAF (373) | 13,54 / 5,21 | 13,59 / 5,27 | +0,05 |

**Décision : refusée.** Le dépassement est minuscule (0,04 point) et le test ne montre presque aucune perte, mais on ne change pas une limite après avoir vu le résultat, et on ne choisit pas une version sur le test. On applique la solution prévue : garder les couches sensibles en 32 bits (notebook 11).

**Vitesse sur Kaggle (4 processeurs virtuels) :** 1 s d'audio en 289 ms, 2 s en 533 ms, 5 s en 1 321 ms, 10 s en 2 670 ms, tout compris. RTF ≈ 0,27. Le modèle acoustique prend près de 90 % du temps. À mesurer sur le laptop.
