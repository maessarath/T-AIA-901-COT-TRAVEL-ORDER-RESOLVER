# Étape 12 · Synthèse vocale

**Responsable :** Bienvenue

| | |
|---|---|
| Lit | answer.text, answer.lang |
| Écrit | speech |
| Erreurs possibles | INTERNAL_ERROR |

## Lancer le module seul

```bash
python -m pipeline.speech < tests/speech/in_01.json
```

## À faire

- Respecter le contrat : n'écrire que dans son propre bloc, signaler les erreurs avec `contract.fail(...)`.
- Fournir au moins 5 paires `tests/speech/in_XX.json` / `out_XX.json`, dont un cas d'erreur.
