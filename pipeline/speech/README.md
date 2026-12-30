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
python -m pipeline.speech.download                           # fetch and load every configured model once
python -m pipeline.speech.voice recording.wav --name "Ma voix"   # a new Spark-TTS voice from a recording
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
│   └── finetune_vits_s082.toml   data, model and training hyperparameters of the VITS experiment
├── text/                    text front-end
│   ├── normalize.py         fon characters, tones, punctuation
│   ├── number_words.py      numbers as words (fra, eng)
│   └── french.py            numbers and French words inside a fon sentence
├── engines/                 inference: one class per engine
│   ├── base.py              what every engine shares: prepare(text, lang), voices()
│   ├── registry.py          language to engine class, loaded once and cached
│   ├── hub.py               weights from a local folder or from Hugging Face
│   ├── vits.py              VITS: one network, text to waveform
│   ├── speecht5.py          SpeechT5 + HiFi-GAN: text to mel, mel to waveform
│   ├── spark.py             Spark-TTS: language model writing audio tokens + BiCodec (llama.cpp optional)
│   ├── f5.py                F5-TTS: flow matching + Vocos
│   └── omnivoice.py         OmniVoice: masked audio tokens
├── download.py              fetches every configured model once
├── voice.py                 the 32 voice tokens of a recording, for Spark-TTS
├── audio/
│   └── wav.py               WAV writer in the pipeline format
├── notebooks/               experiments (run on Colab, T4 GPU)
│   ├── 01_speecht5_hifigan_finetune.ipynb
│   ├── 02_vits_finetune_full.ipynb
│   └── 03_vits_finetune_frozen_text_encoder.ipynb
├── reports/
│   └── results.md           measured results
├── artifacts/               model weights and checkpoints (not versioned)
├── requirements.txt         dependencies of this module (vits and speecht5 engines)
└── requirements-engines.txt extra dependencies of the spark, f5 and omnivoice engines
```

Contract tests live in `tests/speech/` (team convention).

## Choosing the fon model

Five engines are available for fon. The active one is a single line of `configs/inference.toml`:

```toml
[models.fon]
engine = "vits"        # vits | speecht5 | spark | f5 | omnivoice
```

Each engine has its own table (`[models.fon.spark]`, ...) with its weights and settings, and its own class in
`engines/`. Every class has the same two members, `load(settings)` and `synthesize(text)`, so the rest of the
pipeline does not change.

| engine | class | weights folder holds | extra needs |
|---|---|---|---|
| `vits` | `VitsSynthesizer` | Hugging Face VITS model, `voix.json` | none |
| `speecht5` | `SpeechT5Synthesizer` | model, `vocab.json`, `xvector_locuteur.pt` | public HiFi-GAN vocoder (downloaded) |
| `spark` | `SparkSynthesizer` | model, tokenizer, `voix_cible.json`, optional `.gguf` | `requirements-engines.txt`, git, public BiCodec (downloaded); llama.cpp optional |
| `f5` | `F5Synthesizer` | `model.safetensors`, `vocab.txt`, `reference.wav`, `reglages.json` | `requirements-engines.txt`, public Vocos (downloaded) |
| `omnivoice` | `OmniVoiceSynthesizer` | merged model, `reference.wav`, `reference.txt` | `requirements-engines.txt`, a GPU |

All five were run through `service.run` on a laptop CPU (`spark` both in PyTorch and with llama.cpp).

### Numbers and French words in a fon answer

Each class says how it reads them (`french` attribute, see `text/french.py`):

- `vits`, `speecht5` (trained on fon letters only): respelled with fon letters. "415 km" is read
  "katr san kɛnz kilɔmɛtr", "Vincent" becomes "vɛnsan".
- `spark`, `f5`, `omnivoice` (trained with the French spelling of loanwords): numbers become French words
  ("quatre cent quinze kilomètres"), French words are left as written.

Numbers are said in French, not in fon numerals. `speech.meta.rewritten_words` lists what was rewritten.

### Voices

| engine | setting | values |
|---|---|---|
| `vits` | `speaker_id` | a number or a name of `voix.json` (8 JML voices) |
| `spark` | `voice` | a number or part of a name of `voix_spark.json` (9 voices, women and men) |
| `spark` | `voice_audio` | a WAV recording of any voice, used directly |
| `f5`, `omnivoice` | `reference_audio` + `reference_text` | a recording and its exact text: the model continues that voice |
| `speecht5` | `speaker_file` | one speaker embedding (a single voice was trained) |

`python -m pipeline.speech.voice recording.wav` prints the 32 global tokens of a recording (the Spark-TTS voice);
with `--name` it is added to `voix_spark.json`.

## Where the weights are

Weights are never in git. A model is given by exactly one of:

- `path = "artifacts/<folder>"`: a folder copied by hand into `artifacts/` (not versioned);
- `hub_id = "<account>/<repository>"`: a Hugging Face repository, downloaded on first use and then read from the
  local cache. Add `revision = "<commit>"` to pin the version.

To publish a model folder (once, by its owner):

```bash
hf auth login
python -m pipeline.speech.publish --send --public      # creates the repositories, writes the model cards, uploads
```

Then replace `path = ...` by `hub_id = "<account>/tts-fon-vits"` in `configs/inference.toml`. Before a
demonstration, run `python -m pipeline.speech.download` so that nothing is downloaded in front of the audience.

The base models are released under non-commercial licences (MMS-TTS, F5-TTS and OmniVoice: CC-BY-NC 4.0;
Spark-TTS: CC-BY-NC-SA 4.0; SpeechT5: MIT) and the JML corpus under CC-BY-SA 4.0. `python -m pipeline.speech.publish`
creates the repositories with a model card that states them.

## Experiments

| # | Architecture | What changes |
|---|---|---|
| 01 | SpeechT5 + HiFi-GAN | autoregressive acoustic model fine-tuned, vocoder frozen |
| 02 | VITS (from MMS-TTS fon) | end-to-end model, all weights fine-tuned |
| 03 | VITS (from MMS-TTS fon) | text encoder frozen, ASR-based data filter, best checkpoint chosen on validation CER |

The Spark-TTS, F5-TTS and OmniVoice models were trained on Kaggle (T4 GPUs) on the whole JML corpus.

Results: [reports/results.md](reports/results.md).
