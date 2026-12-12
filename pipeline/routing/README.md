# Étape 9 et 10 · Graphe et plus court chemin

**Responsable :** Maéssarath

| | |
|---|---|
| Lit | normalized, positions |
| Écrit | route |
| Erreurs possibles | NO_PATH |

## Lancer le module seul

```bash
python -m pipeline.routing < tests/routing/in_01.json
```

## À faire

- Respecter le contrat : n'écrire que dans son propre bloc, signaler les erreurs avec `contract.fail(...)`.
- Fournir au moins 5 paires `tests/routing/in_XX.json` / `out_XX.json`, dont un cas d'erreur.
