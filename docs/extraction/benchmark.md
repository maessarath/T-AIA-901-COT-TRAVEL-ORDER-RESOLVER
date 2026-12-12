# Benchmark · version 2 (12 décembre 2026)

Données v2 : générateur compositionnel (formulations de validation et de test jamais vues à l'entraînement), contexte béninois, étapes multiples, fautes hors des lieux. Règles et spaCy mesurés sur le laptop, Transformers sur Colab (GPU T4) avec les mêmes données (chiffres des règles identiques des deux côtés). Version 1 : [benchmark_v1.md](benchmark_v1.md).

**F1 départ + destination (exactitude par phrase : départ, destination et étapes dans l'ordre)**

| Modèle | test_generated | test_unseen | test_noisy | test_fr | test_manual | test_hard | test_real_fr | test_translated |
|---|---|---|---|---|---|---|---|---|
| Règles | 0.857 (67 %) | 0.866 (69 %) | 0.491 (24 %) | 0.677 (46 %) | 0.994 (98 %) | 0.888 (76 %) | 0.971 (94 %) | 0.778 (61 %) |
| spaCy générique (avant) | 0.366 (14 %) | 0.374 (13 %) | 0.187 (5 %) | 0.041 (5 %) | 0.638 (25 %) | 0.348 (16 %) | 0.308 (16 %) | 0.427 (18 %) |
| spaCy fine-tuné | 0.881 (77 %) | 0.825 (67 %) | 0.781 (59 %) | 0.827 (69 %) | 0.880 (78 %) | 0.918 (84 %) | 0.887 (77 %) | 0.805 (66 %) |
| mDeBERTa-v3 fine-tuné | 0.998 (100 %) | 0.984 (97 %) | 0.976 (95 %) | 0.989 (93 %) | 0.994 (98 %) | 1.000 (100 %) | 0.981 (97 %) | 0.848 (72 %) |
| Hybride (mDeBERTa + règles) | 0.998 (100 %) | 0.984 (97 %) | 0.976 (95 %) | 0.988 (93 %) | 1.000 (100 %) | 1.000 (100 %) | 0.981 (97 %) | 0.854 (73 %) |
| Double lecture | 0.998 (100 %) | 0.984 (97 %) | 0.976 (95 %) | 0.988 (93 %) | 1.000 (100 %) | 1.000 (100 %) | 0.981 (97 %) | 0.989 (93 %) |

**mDeBERTa sur 3 graines (F1 moyen ± écart-type)** : test_fr 0.991 ± 0.005 · test_generated 0.999 ± 0.001 · test_hard 0.996 ± 0.004 · test_manual 0.985 ± 0.010 · test_noisy 0.975 ± 0.009 · test_real_fr 0.987 ± 0.011 · test_translated 0.849 ± 0.006 · test_unseen 0.987 ± 0.003

- `test_translated` : phrases françaises traduites par NLLB-200, le vrai chemin du pipeline. La double lecture passe de 0,848 à 0,989 (McNemar : 39 phrases gagnées, 3 perdues, p = 5,6 × 10⁻⁹).
- mDeBERTa bat les règles de façon significative sur 6 jeux sur 8 ; aucun départ/destination inversé, aucun lieu inventé.
- Réglage : [colab_sweep.csv](colab_sweep.csv) ; significativité : compare_*.md ; comportement : results/checklist.md.
