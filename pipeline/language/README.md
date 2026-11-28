# Étape 2 · Détection de la langue

**Responsable :** Franck

| | |
|---|---|
| Lit | input |
| Écrit | language |
| Erreurs possibles | UNSUPPORTED_LANG, LANG_UNCERTAIN |

## Lancer le module seul

```bash
python -m pipeline.language < tests/language/in_01.json
```

## À faire

- Respecter le contrat : n'écrire que dans son propre bloc, signaler les erreurs avec `contract.fail(...)`.
- Fournir au moins 5 paires `tests/language/in_XX.json` / `out_XX.json`, dont un cas d'erreur.
