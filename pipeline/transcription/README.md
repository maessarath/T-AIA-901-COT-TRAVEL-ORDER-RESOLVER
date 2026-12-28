# Étape 3 · Transcription

**Responsable :** Dara

| | |
|---|---|
| Lit | input.audio_path (WAV 16 kHz mono 16 bits), language.code |
| Écrit | transcription = {"text", "skipped", "meta"} |
| Erreurs possibles | ASR_EMPTY (aucune parole, ou rien de compris) |

Fon et français, même mélangés dans une phrase, avec un seul modèle. **Aucun autre module ne doit lire `meta`** (cadrage).

## Installer (une fois)

```bash
pip install numpy onnxruntime
python pipeline/transcription/install_kenlm.py
kaggle kernels output daraell/11-version-legere-mixte -p models    # 433 Mo, dans models/stt_fonfr (jamais versionné)
```

Le notebook Kaggle est privé : demander l'accès, ou le dossier `models/stt_fonfr`, à Dara. Sans le modèle, les demandes
écrites marchent normalement ; une demande vocale donne une erreur `INTERNAL_ERROR` qui dit ce qui manque.

## Lancer le module seul

```bash
python -m pipeline.transcription < tests/transcription/in_01.json
```

## Comment ça marche

| Fichier | Rôle |
|---|---|
| `vad.py` | Enlève les silences, coupe en morceaux de 15 s au plus (Silero VAD, licence MIT, `silero_vad.onnx`) |
| `engine.py` | Modèle acoustique (ONNX int8), décodeur, villes par le son |
| `ctc_decoder.py` | Choisit le meilleur texte avec trois modèles de langue (fon, français, voyage) |
| `city_finder.py` | Vérifie dans l'audio si un mot mal écrit est une ville |
| `streaming.py` | Mode direct : un calcul complet dès 100 ms de silence, annulable si la personne reprend |
| `postprocess.py` | Majuscules, villes écrites comme dans `data/cities_benin.csv`, caractères inattendus retirés |

Réglages : `STT_THREADS` (4 par défaut), `STT_MODEL_DIR`. `preload()` charge le modèle au lancement (environ 2 s).

## Mesurer

- `python evaluation/check_step3.py` : le module complet sur 30 phrases (WER, villes, temps).
- `python evaluation/latency_onnx.py` : temps de chaque étape du moteur.
- Résultats : `evaluation/*_resultats.md`. Décisions : `docs/transcription_architecture_v2.md`.

## Limites connues

- Certaines villes sont encore mal entendues (Savè, Lokossa, Dassa-Zoumè).
- L'anglais utilise Whisper d'origine, seulement si `faster-whisper` est installé. Non évalué.
- Mode direct : environ 1 s après la fin de la parole sur le laptop, pas 600 ms (`evaluation/mode_direct_resultats.md`).
  `streaming.py` est prêt ; il attend que l'étape 1 détecte la fin de parole au micro.

## Notebooks

`notebooks/transcription/03` à `11`. Première version (whisper-small) : `asr_fra.ipynb`, `asr_fon.ipynb`.
