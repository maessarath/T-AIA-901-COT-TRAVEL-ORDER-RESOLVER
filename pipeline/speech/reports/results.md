# Results

Voice JML_S082, 30 held-out test sentences (never seen in training), ASR `facebook/mms-1b-all` (fon adapter).

| System | CER with tones | CER without tones | Notebook |
|---|---|---|---|
| Real voice | 0.114 | 0.084 | |
| SpeechT5 fine-tuned + HiFi-GAN | 0.192 | 0.141 | 01 |
| VITS fine-tuned, full model | 0.262 | 0.233 | 02 |
| VITS fine-tuned, frozen text encoder | pending | pending | 03 |
| Base model MMS-TTS fon (reference, not ours) | 0.129 | 0.101 | 02 |
