# Étape 5 · Est-ce un trajet ?

**Responsable :** Ruth

| | |
|---|---|
| Lit | translation_en.text |
| Écrit | intent |
| Erreurs possibles | NOT_TRIP |

## Lancer le module seul

```bash
python -m pipeline.intent < tests/intent/in_01.json
```

## À faire

- Respecter le contrat : n'écrire que dans son propre bloc, signaler les erreurs avec `contract.fail(...)`.
- Fournir au moins 5 paires `tests/intent/in_XX.json` / `out_XX.json`, dont un cas d'erreur.
