# Tests

- `test_contract.py`, `test_routing.py`, `test_pipeline.py` : tests automatiques (`python -m pytest`).
- Un dossier par module (`tests/<module>/`) pour les exemples JSON.

## Convention des exemples

Chaque module fournit au moins **5 paires**, dont **au moins un cas d'erreur** :

```
tests/<module>/in_01.json    objet de requête tel que le module le reçoit
tests/<module>/out_01.json   objet de requête tel que le module le rend
```

Vérification manuelle :

```bash
python -m pipeline.<module> < tests/<module>/in_01.json | diff - tests/<module>/out_01.json
```

## Temps de réponse

Chaque paire est un scénario. L'outil donne le temps moyen de `run()` par paire, à reporter dans le README du module
et à refaire quand le module change :

```bash
python tests/latency.py <module>
```
