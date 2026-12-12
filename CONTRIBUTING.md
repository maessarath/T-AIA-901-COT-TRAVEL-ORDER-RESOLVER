# Règles de contribution

Référence complète : [docs/Cadrage_pipeline_Travel_Order_Resolver.pdf](docs/Cadrage_pipeline_Travel_Order_Resolver.pdf), chapitre 2.

## Code

1. Chaque module expose `run(req: dict) -> dict` et se lance seul avec `python -m pipeline.<module>`.
2. Un module n'écrit **que dans son propre bloc** de l'objet de requête.
3. Pas d'exception qui remonte : en cas d'échec, utiliser `contract.fail(req, ErrorCode.X, Step.Y, "message")`.
4. Une étape sautée écrit tout de même son bloc avec `"skipped": true`.
5. Textes en UTF-8, audio en WAV 16 kHz mono 16 bits, langues en ISO 639-3, villes sous leur nom officiel du référentiel.
6. Les détails propres à un module (nom du modèle, paramètres) vont dans un sous-objet `meta` de son bloc.

Toute modification de `pipeline/contract.py` est annoncée à toute l'équipe avant la fusion.

## Git

- Une branche par module : `feat/<module>` (ex. `feat/intent`).
- Messages de commit en anglais : `type(module): description`
  - types : `feat`, `fix`, `test`, `docs`, `refactor`, `chore`
  - exemple : `feat(language): add MMS-LID audio detection`
- Fusion dans `main` uniquement par pull request relue.
- Avant chaque pull request : `python -m pytest` doit passer.

## Tests

Au moins 5 paires d'exemples `tests/<module>/in_XX.json` / `out_XX.json`, dont un cas d'erreur.
