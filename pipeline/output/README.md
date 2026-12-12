# Étape 13 · Sortie

**Responsable :** Franck

| | |
|---|---|
| Lit | language, route, answer, speech |
| Écrit | output |
| Erreurs possibles | aucune |

## Lancer le module seul

```bash
python -m pipeline.output < tests/output/in_01.json
```

## À faire

- Respecter le contrat : n'écrire que dans son propre bloc, signaler les erreurs avec `contract.fail(...)`.
- Fournir au moins 5 paires `tests/output/in_XX.json` / `out_XX.json`, dont un cas d'erreur.
