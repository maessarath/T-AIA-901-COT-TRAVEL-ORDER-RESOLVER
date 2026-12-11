# Étape 3 · Transcription

**Responsable :** Dara

| | |
|---|---|
| Lit | input.audio_path, language.code |
| Écrit | transcription |
| Erreurs possibles | ASR_EMPTY |

## Lancer le module seul

```bash
python -m pipeline.transcription < tests/transcription/in_01.json
```

## Notebooks

- `asr_fra.ipynb` : choix et évaluation de l'ASR français (whisper-small + prompt des villes), avec ses limites.

## À faire

- Respecter le contrat : n'écrire que dans son propre bloc, signaler les erreurs avec `contract.fail(...)`.
- Fournir au moins 5 paires `tests/transcription/in_XX.json` / `out_XX.json`, dont un cas d'erreur.
