# Chaîne réelle : extraction (étape 6) puis normalisation de Haryis (étape 7)

Mesurée le 12 décembre 2026 sur Colab, branche `feat/normalization` + `feat/extraction`, mDeBERTa graine 1 (lieux et
formulations réservés au test). « Juste » : le nom officiel obtenu est celui qu'aurait donné une extraction parfaite.
« Mauvais lieu » : un autre lieu officiel, donc un mauvais trajet. Commande : `python -m pipeline.extraction.chain`.

| Jeu | Phrases évaluables | Règles : juste / mauvais lieu | mDeBERTa : juste / mauvais lieu | Double lecture : juste / mauvais lieu |
|---|---|---|---|---|
| test_generated | 112 | 87,5 % / 0 | 100 % / 0 | 100 % / 0 |
| test_unseen | 110 | 94,5 % / 1 | 99,1 % / 0 | 99,1 % / 0 |
| test_noisy | 98 | 22,4 % / 1 | 94,9 % / 1 | 94,9 % / 1 |
| test_fr | 103 | 75,7 % / 4 | 100 % / 0 | 100 % / 0 |
| test_manual | 37 | 97,3 % / 0 | 97,3 % / 0 | 100 % / 0 |
| test_hard | 48 | 79,2 % / 7 | 100 % / 0 | 100 % / 0 |
| test_real_fr | 24 | 95,8 % / 0 | 100 % / 0 | 100 % / 0 |
| **test_translated** (traduit par NLLB) | 83 | 78,3 % / 5 | 80,7 % / 1 | **100 % / 0** |
| **Total** | 615 | 18 mauvais lieux | 2 mauvais lieux | **1 mauvais lieu** |
