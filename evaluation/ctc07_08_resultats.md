# Notebooks 07 et 08 · Fon + français, puis modèle de langue bilingue

24 décembre 2026. Le notebook 08 ne réentraîne rien : il décode les probabilités du modèle du notebook 07 (sorties sans modèle de langue identiques à 100 %).

## Réglage (validation : 305 clips en fon, 262 en français)

- 120 réglages testés, 77 respectent les garde-fous (CER non dégradé dans chaque langue, nombre de mots entre 95 et 105 %).
- Retenu : α = 0,6, β = 1,5, oov = −1,5, part du français = 0,5, part du voyage = 0,1 (fixée, pas réglée).
- `oov` est au bord de la grille. Les dix meilleurs réglages tiennent en 0,2 point de WER moyen : un réglage hors grille changerait sans doute peu de chose.
- 262 clips en français au lieu des 300 annoncés dans le protocole : il n'y en avait pas plus de disponibles avec nos critères.
- Textes : 82 712 phrases en fon, 1 736 989 en français, 79 566 de voyage. Mots inconnus en validation : 0,5 % en fon, 1,1 % en français.

## Test

| Test | Système | WER | CER | Villes trouvées / dites | Villes inventées |
|---|---|---|---|---|---|
| Fon, JML 011 (510) | sans modèle de langue | 27,6 | 11,1 | 6 / 7 | 0 |
| | fon + français | 21,7 | 9,6 | 6 / 7 | 0 |
| | **fon + français + voyage** | **21,7** | **9,6** | 6 / 7 | 0 |
| Français, accents africains, AAF (373) | sans modèle de langue | 24,9 | 7,7 | — | 0 |
| | fon + français | 13,3 | 5,1 | — | 0 |
| | **fon + français + voyage** | **13,5** | **5,2** | — | 0 |
| | whisper-small, sans prompt | 15,7 | 8,9 | — | 0 |
| Français, accent béninois, Labari (209) | sans modèle de langue | 32,5 | 9,5 | 2 / 39 | 0 |
| | fon + français | 18,0 | 6,5 | 18 / 39 | 0 |
| | **fon + français + voyage** | **17,7** | **6,4** | 20 / 39 | 0 |
| | whisper-small, sans prompt | 13,9 | 7,0 | 5 / 39 | 0 |
| Fon + français collés (150) | sans modèle de langue | 24,6 | 8,5 | 1 / 1 | 0 |
| | fon + français | 18,5 | 7,0 | 1 / 1 | 0 |
| | **fon + français + voyage** | **18,7** | **7,0** | 1 / 1 | 0 |
| FR-BJ-voyage (30, une voix) | sans modèle de langue | 48,7 | 18,4 | 8 / 47 | 0 |
| | fon + français | 32,3 | 14,0 | 24 / 47 | 0 |
| | **fon + français + voyage** | **31,2** | **13,2** | 27 / 47 | 0 |
| | whisper-small, sans prompt | 22,7 | 9,6 | 5 / 47 | 0 |

Écart de WER, système complet moins modèle seul, IC 95 % (par locuteur pour le fon, par clip ailleurs) : fon −5,9 [−6,7 ; −5,1] ; AAF −11,3 [−12,8 ; −9,8] ; Labari −14,8 [−16,3 ; −13,2] ; collés −5,9 [−7,2 ; −4,7] ; FR-BJ-voyage −17,5 [−23,3 ; −12,2].

Mots entre guillemets (surtout français) retrouvés dans le fon : 92 / 201 sans modèle de langue, 118 avec fon + français, 120 avec le système complet.

## Prudence

- Whisper-small, notre ancien modèle fon et kanbior sont mesurés sans modèle de langue externe. Les écarts avec eux n'ont pas été testés par bootstrap.
- En fon, le modèle de langue vient du même corpus que le test (JML).
- FR-BJ-voyage : une seule voix, et ses phrases étaient connues quand les phrases types ont été écrites. Score indicatif.
- La v1 (whisper-small **avec** le prompt des 17 villes) faisait 10,3 % de WER orthographique et retrouvait 46 villes sur 47 sur FR-BJ-voyage : elle reste meilleure sur ce jeu.
- Rien n'est encore mesuré sur les audios de l'intervenant.
