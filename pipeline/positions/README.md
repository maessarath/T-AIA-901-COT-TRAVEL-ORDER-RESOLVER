# Étape 8 · Positions

**Responsable :** Aristofane

| | |
|---|---|
| Lit | normalized |
| Écrit | positions |
| Erreurs possibles | UNKNOWN_PLACE |

## Lancer le module seul

```bash
python -m pipeline.positions < tests/positions/in_01.json
```

## À faire

- Respecter le contrat : n'écrire que dans son propre bloc, signaler les erreurs avec `contract.fail(...)`.
- Fournir au moins 5 paires `tests/positions/in_XX.json` / `out_XX.json`, dont un cas d'erreur.
