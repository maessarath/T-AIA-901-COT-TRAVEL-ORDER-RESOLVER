# Mode direct : calculer pendant que la personne parle

25 décembre 2026, laptop « einstein », 30 phrases de réglage rejouées par morceaux de 100 ms (`check_live.py`, chiffres dans `check_live_einstein.csv`). Délai = de la fin de la parole au texte, 300 ms de silence de détection compris.

| Réglage (passé / marge / son neuf, en s) | WER | Villes | Délai médian | 95e centile | Décision |
|---|---|---|---|---|---|
| **Mode fichier** (référence) | **18,8 %** | **45 / 47** | 1 514 ms | 2 081 ms | |
| 1,0 / 0,3 / 0,5 | 32,1 % | 36 / 47 | **727 ms** | 895 ms | refusé |
| 1,5 / 0,4 / 0,75 | 23,1 % | 44 / 47 | 924 ms | 1 273 ms | refusé |
| 2,0 / 0,5 / 1,0 | 22,0 % | 41 / 47 | 1 141 ms | 1 528 ms | refusé |
| 3,0 / 0,5 / 1,0 | 20,9 % | 42 / 47 | 1 329 ms | 1 841 ms | refusé |

**Règle fixée avant la mesure** (WER +1 point au plus, une ville perdue au plus) : **aucun réglage ne la respecte.**

## Ce que ça apprend

- **Plus la fenêtre est courte, plus c'est rapide et plus c'est mauvais.** Le modèle a appris sur des phrases entières ; il a besoin de les voir.
- **Même le plus rapide dépasse 600 ms** pour l'étape 3 seule. Avec ce modèle sur ce laptop, l'objectif de 600 ms pour toute la chaîne n'est pas atteignable.
- **La machine compte autant que l'algorithme :** le même calcul prenait 846 ms (médiane) dans `check_step3.py` et 1 214 ms ici, environ 30 % de plus sur la même phrase. Cause probable : le processeur ralentit quand il chauffe après plusieurs minutes de calcul. À vérifier avant la démo.

## Ce qu'on garde

Un seul calcul, complet, donc **sans perte de qualité**, mais lancé dès **100 ms** de silence au lieu d'attendre 300 ms d'être sûr. Si la personne reprend, on jette le résultat. Délai attendu : environ **950 ms** laptop frais, 1 300 ms laptop chaud (calculé à partir des mesures, pas encore mesuré au micro).

## Pour descendre plus bas, si le projet le demande

1. **Une carte graphique**, sur le laptop ou sur un serveur : aucun changement de modèle.
2. **Un modèle plus petit**, entraîné à imiter celui-ci. Demande du GPU et coûte sans doute de la qualité.
3. **Réentraîner avec un contexte limité**, pour que les fenêtres courtes marchent. Demande du GPU.
4. **Répondre tout de suite par une phrase courte** (« D'accord, je cherche votre trajet »), pendant le calcul. Ne réduit pas le calcul, mais l'attente ressentie. À décider avec l'équipe, et à présenter comme tel.
