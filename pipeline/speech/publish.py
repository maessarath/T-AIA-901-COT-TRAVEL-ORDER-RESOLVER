"""Publishes our fine-tuned fon models to Hugging Face, one repository per engine.

    hf auth login                          # once, with a token of type "Write"
    python -m pipeline.speech.publish              # shows what would be sent, sends nothing
    python -m pipeline.speech.publish --send       # creates private repositories and uploads
    python -m pipeline.speech.publish --send --public          # public repositories: anyone can download
    python -m pipeline.speech.publish --send vits speecht5     # only these engines

Each repository receives the files of ``artifacts/<engine>-fon`` and a model card. Private repositories need each
teammate to be given access and to log in; public ones are downloaded by the pipeline with no account.
Every model follows the licence of its base model (non-commercial for four of them) and the JML corpus is
CC-BY-SA 4.0: both are stated in the model card.
After a successful upload, replace ``path = ...`` by the printed ``hub_id = ...`` in ``configs/inference.toml``.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from pipeline.speech.config import SPEECH_DIR

RESULTS = "Voice JML_S082, 30 held-out sentences, judged by the ASR model facebook/mms-1b-all (fon adapter)."

MODELS = {
    "vits": {
        "repo": "tts-fon-vits", "folder": "artifacts/vits-fon", "base": "facebook/mms-tts-fon",
        "license": "cc-by-nc-4.0", "library": "transformers",
        "summary": "VITS (one network from text to waveform), fine-tuned from MMS-TTS fon on 8 voices of the JML "
                   "corpus. `voix.json` lists the voices; `speaker_id` selects one.",
        "results": "Validation CER: 0.325, against 0.105 for the base model: on that measure the fine-tuning did "
                   "not improve on MMS-TTS fon.",
    },
    "speecht5": {
        "repo": "tts-fon-speecht5", "folder": "artifacts/speecht5-fon", "base": "microsoft/speecht5_tts",
        "license": "cc-by-sa-4.0", "library": "transformers",
        "summary": "SpeechT5 (text to mel-spectrogram) fine-tuned on fon for 90 535 steps; the public HiFi-GAN "
                   "vocoder `microsoft/speecht5_hifigan` turns the mel into sound. The fon letters and the tone "
                   "marks were added to the vocabulary. `xvector_locuteur.pt` is the speaker embedding.",
        "results": "CER with tones 0.116 (real voice: 0.113, references with punctuation).",
    },
    "spark": {
        "repo": "tts-fon-spark", "folder": "artifacts/spark-fon", "base": "SparkAudio/Spark-TTS-0.5B",
        "license": "cc-by-nc-sa-4.0", "library": "transformers",
        "summary": "The language model of Spark-TTS (Qwen2.5-0.5B) fine-tuned on fon for 30 000 steps. It writes "
                   "BiCodec audio tokens; the BiCodec codec itself is the public one, not included here. "
                   "`voix_cible.json` and `voix_spark.json` hold voices as 32 global tokens. `spark-q8.gguf` and "
                   "`spark-f16.gguf` are the same weights for llama.cpp.",
        "results": "CER 0.118 with tones, 0.084 without (real voice: 0.095 / 0.057). Melody correlation 0.73.",
    },
    "f5": {
        "repo": "tts-fon-f5", "folder": "artifacts/f5-fon", "base": "SWivid/F5-TTS",
        "license": "cc-by-nc-4.0", "library": "f5-tts",
        "summary": "F5-TTS (flow matching, DiT) fine-tuned on fon for 180 000 steps. `reglages.json` holds the "
                   "architecture and the text of `reference.wav`, the recording whose voice the model continues. "
                   "Vocoder: the public `charactr/vocos-mel-24khz`.",
        "results": "CER 0.118 with tones, 0.074 without (real voice: 0.094 / 0.056). Melody correlation 0.56.",
    },
    "omnivoice": {
        "repo": "tts-fon-omnivoice", "folder": "artifacts/omnivoice-fon", "base": "k2-fsa/OmniVoice",
        "license": "cc-by-nc-4.0", "library": "omnivoice",
        "summary": "OmniVoice (masked audio tokens) with our LoRA adapter merged, trained on fon for 9 000 steps. "
                   "Fon is not among the languages of the base model. `reference.wav` and `reference.txt` give "
                   "the voice.",
        "results": "CER 0.078 with tones, 0.048 without (real voice: 0.097 / 0.059). Melody correlation 0.69.",
    },
}


def model_card(engine: str) -> str:
    m = MODELS[engine]
    licence = ("cc-by-sa-4.0: the base model is MIT, the training corpus is CC-BY-SA 4.0." if engine == "speecht5"
               else f"{m['license']}, inherited from the base model: no commercial use.")
    return f"""---
language: fon
license: {m['license']}
library_name: {m['library']}
pipeline_tag: text-to-speech
base_model: {m['base']}
datasets:
- JaimeMaLangue/JML-fon-speech-v1
---

# Fon text-to-speech: {engine}

{m['summary']}

Used by step 12 (speech) of the Travel Order Resolver pipeline, engine `{engine}` in
`pipeline/speech/configs/inference.toml`.

## Data

Fine-tuned on the fon corpus "J'aime Ma Langue" (`JaimeMaLangue/JML-fon-speech-v1`, CC-BY-SA 4.0): read
sentences recorded on phones by volunteer speakers, with tonal transcriptions.

## Results

{RESULTS}

{m['results']}

The real recordings score about 0.095 with this judge, and 30 sentences leave an uncertainty of about 0.02.

## Licence

{licence} Research and teaching use. Base model: `{m['base']}`.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish the fon models to Hugging Face repositories.")
    parser.add_argument("engines", nargs="*", default=list(MODELS), help="engines to publish (default: all)")
    parser.add_argument("--send", action="store_true", help="really create the repositories and upload")
    parser.add_argument("--public", action="store_true", help="public repositories (default: private)")
    args = parser.parse_args()

    from huggingface_hub import HfApi

    api = HfApi()
    account = api.whoami()["name"]
    for engine in args.engines:
        m = MODELS[engine]
        folder = (SPEECH_DIR / m["folder"]).resolve()
        files = [f for f in folder.rglob("*") if f.is_file()]
        size = sum(f.stat().st_size for f in files) / 1e9
        repo_id = f"{account}/{m['repo']}"
        print(f"{engine}: {len(files)} files, {size:.2f} GB, to {'public' if args.public else 'private'} repository {repo_id}")
        if not args.send:
            continue
        api.create_repo(repo_id, private=not args.public, repo_type="model", exist_ok=True)
        api.upload_file(path_or_fileobj=model_card(engine).encode("utf-8"), path_in_repo="README.md",
                        repo_id=repo_id, commit_message="Add model card")
        api.upload_folder(folder_path=str(folder), repo_id=repo_id, commit_message=f"Add {engine} fon weights")
        print(f"  done: hub_id = \"{repo_id}\"")
    if not args.send:
        print("nothing was sent: add --send to create the repositories and upload")


if __name__ == "__main__":
    main()
