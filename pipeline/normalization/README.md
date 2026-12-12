# Étape 7 · Normalisation des noms

**Responsable :** Haryis

| | |
|---|---|
| Lit | places |
| Écrit | normalized |
| Erreurs possibles | UNKNOWN_PLACE |

## Lancer le module seul

```bash
python -m pipeline.normalization < tests/normalization/in_01.json
```

## À faire

- Respecter le contrat : n'écrire que dans son propre bloc, signaler les erreurs avec `contract.fail(...)`.
- Fournir au moins 5 paires `tests/normalization/in_XX.json` / `out_XX.json`, dont un cas d'erreur.
