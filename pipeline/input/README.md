# Étape 1 · Entrée

**Responsable :** Franck

| | |
|---|---|
| Lit | bloc input brut (type, source, text / file_path) |
| Écrit | input |
| Erreurs possibles | EMPTY_INPUT, AUDIO_UNREADABLE |

## Lancer le module seul

```bash
python -m pipeline.input < tests/input/in_01.json
```

## À faire

- Respecter le contrat : n'écrire que dans son propre bloc, signaler les erreurs avec `contract.fail(...)`.
- Fournir au moins 5 paires `tests/input/in_XX.json` / `out_XX.json`, dont un cas d'erreur.
