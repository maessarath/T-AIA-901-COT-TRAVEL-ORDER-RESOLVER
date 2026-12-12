# Étape 4 et 11 · Traduction

**Responsable :** David

| | |
|---|---|
| Lit | 4 : transcription.text, language.code · 11 : answer.text_en, language.code |
| Écrit | 4 : translation_en · 11 : answer.text, answer.lang |
| Erreurs possibles | INTERNAL_ERROR |

## Lancer le module seul

```bash
python -m pipeline.translation --step 4 < tests/translation/in_01.json
```

## À faire

- Respecter le contrat : n'écrire que dans son propre bloc, signaler les erreurs avec `contract.fail(...)`.
- Fournir au moins 5 paires `tests/translation/in_XX.json` / `out_XX.json`, dont un cas d'erreur.
