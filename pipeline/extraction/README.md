# Étape 6 · Départ et destination

**Responsable :** Mériadeck

| | |
|---|---|
| Lit | translation_en.text |
| Écrit | places |
| Erreurs possibles | MISSING_PLACE |

## Lancer le module seul

```bash
python -m pipeline.extraction < tests/extraction/in_01.json
```

## À faire

- Respecter le contrat : n'écrire que dans son propre bloc, signaler les erreurs avec `contract.fail(...)`.
- Fournir au moins 5 paires `tests/extraction/in_XX.json` / `out_XX.json`, dont un cas d'erreur.
