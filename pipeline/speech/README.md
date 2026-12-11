# Step 12 · Speech synthesis

**Owner:** Bienvenu

Turns the final answer of the pipeline into speech, in the user's language (fon, French, English).
Our contribution is the **fon** voice: a TTS model fine-tuned.

## Contract

| | |
|---|---|
| Reads | `answer.text`, `answer.lang` |
| Writes | `speech` = `{"audio_path", "lang", "duration_s", "sample_rate", "meta"}` |
| Audio | WAV, 16 kHz, mono, 16-bit PCM, in `data/out/<request id>.wav` |
| Errors | `INTERNAL_ERROR` at step 12 (through `contract.fail`, never an exception); `speech.error` says why. An earlier error of the request is kept, not overwritten. |
| No torch | `speech` = `{"audio_path": null, "skipped": true, "reason"}`: the text answer is still shown |

`meta` records what was actually spoken: `model`, `spoken_text` (after the text front-end), `unverbalized_numbers`,
`dropped_chars`, `synthesis_s`, `real_time_factor`. Synthesis is reproducible: VITS noise uses the `seed` of
`configs/inference.toml`.

## Usage

```bash
python -m pipeline.speech < tests/speech/in_01.json          # run the module alone
python -m pipeline.speech.evaluation.evaluate                # benchmark on the held-out test set
```

## Layout

```
pipeline/speech/
├── __init__.py              public entry point: run(req)
├── __main__.py              CLI: python -m pipeline.speech < req.json
├── service.py               pipeline contract: read answer, synthesize, write the speech block, handle errors
├── config.py                typed settings loaded from configs/
├── configs/
│   ├── inference.toml       language to model mapping, sampling settings
│   └── finetune_vits_s082.toml   data, model and training hyperparameters of the experiment
├── text/                    text front-end
│   ├── normalize.py         fon characters, tones, punctuation
│   └── number_words.py      numbers as words (fon, fra, eng)
├── models/                  inference
│   ├── registry.py          language to model, loaded once and cached
│   └── vits.py              VITS synthesizer
├── audio/
│   └── wav.py               WAV writer in the pipeline format
├── data/                    training data
│   ├── prepare.py           JML_S082 download, cleaning, deterministic splits
│   └── asr_filter.py        drops utterances whose audio and text do not match
├── training/
│   ├── finetune_vits.py     VITS fine-tuning launcher
│   └── checkpoints.py       checkpoint to standalone model, best checkpoint selection
├── evaluation/
│   ├── metrics.py           CER (ASR), F0 statistics, real-time factor
│   └── evaluate.py          benchmark entry point
├── notebooks/               experiments (run on Colab, T4 GPU)
│   ├── 01_speecht5_hifigan_finetune.ipynb
│   ├── 02_vits_finetune_full.ipynb
│   └── 03_vits_finetune_frozen_text_encoder.ipynb
├── reports/
│   └── results.md           measured results
├── artifacts/               model weights and checkpoints (not versioned)
└── requirements.txt         dependencies of this module
```

Contract tests live in `tests/speech/` (team convention).

## Experiments

| # | Architecture | What changes |
|---|---|---|
| 01 | SpeechT5 + HiFi-GAN | autoregressive acoustic model fine-tuned, vocoder frozen |
| 02 | VITS (from MMS-TTS fon) | end-to-end model, all weights fine-tuned |
| 03 | VITS (from MMS-TTS fon) | text encoder frozen, ASR-based data filter, best checkpoint chosen on validation CER |

Results: [reports/results.md](reports/results.md).
