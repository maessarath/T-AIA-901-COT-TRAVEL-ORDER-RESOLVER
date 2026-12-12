# Benchmark · version 1 des données (12 décembre 2026)

Données v1 : 70 modèles de phrases figés (anglais + français). Gardé pour montrer la progression ; voir benchmark.md pour la version 2.

F1 départ + destination (exactitude par phrase entre parenthèses).

| Modèle | test_generated | test_unseen | test_noisy | test_fr | test_manual | test_hard | ms/phrase |
|---|---|---|---|---|---|---|---|
| rules | 0.844 (68 %) | 0.844 (62 %) | 0.390 (20 %) | 0.737 (44 %) | 0.994 (98 %) | 0.887 (71 %) | 0.2 |
| spacy_pretrained | 0.457 (18 %) | 0.287 (8 %) | 0.236 (5 %) | 0.159 (10 %) | 0.638 (25 %) | 0.308 (20 %) | 11.4 |
| spacy | 0.853 (73 %) | 0.843 (70 %) | 0.868 (73 %) | 0.791 (52 %) | 0.819 (68 %) | 0.897 (80 %) | 6.2 |
| transformer | 0.987 (96 %) | 0.972 (92 %) | 0.982 (97 %) | 0.975 (94 %) | 0.948 (90 %) | 0.961 (91 %) | 80.9 |
| transformer_int8 | 0.927 (86 %) | 0.905 (82 %) | 0.949 (90 %) | 0.900 (80 %) | 0.934 (85 %) | 0.981 (96 %) | 33.9 |
| hybrid | 0.996 (99 %) | 0.975 (93 %) | 0.982 (97 %) | 0.977 (95 %) | 0.955 (92 %) | 0.961 (91 %) | 100.0 |
