# Results

Fon voice JML_S082, 30 held-out test sentences (never seen in training, the same for every model). The judge is
the ASR model `facebook/mms-1b-all` with its fon adapter: the synthesized audio is transcribed and compared with
the text. CER = character error rate (lower is better), with tone marks and after removing them.

| Model (engine) | Training | CER with tones | CER without tones | Real voice, same run |
|---|---|---|---|---|
| OmniVoice + LoRA (`omnivoice`) | 9 000 steps | 0.078 | 0.048 | 0.097 / 0.059 |
| Spark-TTS (`spark`) | 30 000 steps | 0.118 | 0.084 | 0.095 / 0.057 |
| F5-TTS (`f5`) | 180 000 steps | 0.118 | 0.074 | 0.094 / 0.056 |
| SpeechT5 + HiFi-GAN (`speecht5`) | 90 535 steps | 0.116 | not measured | 0.113 (references keep punctuation) |
| VITS, 8 voices (`vits`) | see below | not measured on this test set | | |

How to read it:

- The real recordings themselves score about 0.095 with this judge: that is the floor. A model below the real
  voice is not "better than a human"; it speaks more evenly, which the judge finds easier.
- With 30 sentences the uncertainty is about 0.02 on each side (bootstrap interval of Spark-TTS: 0.100 to 0.140).
  Spark-TTS, F5-TTS and SpeechT5 cannot be ranked against each other.
- SpeechT5 was measured with punctuation kept in the references, the others without: compare it with its own
  real-voice figure.
- VITS was evaluated on its validation set, not on these 30 sentences: CER 0.325 for the fine-tuned model against
  0.105 for the base MMS-TTS fon model. On that measure the fine-tuning did not improve on the base model.

The judge itself, on 300 real recordings of 91 voices: CER 0.204 with tones and 0.172 without (per voice: 0.066 to
0.338, median 0.196). On the test voice alone: 0.095 and 0.057.

Melody (correlation of the pitch contour with the real recording of the same sentence, 1 = identical, about 0.16
for an unrelated sentence): Spark-TTS 0.73, OmniVoice 0.69, F5-TTS 0.56.

Speed on a laptop CPU (4 threads), seconds of computing per second of speech: VITS 0.9, SpeechT5 1.3, Spark-TTS
3.6 with llama.cpp (q8), F5-TTS and OmniVoice above 25 (they are meant for a GPU).

Earlier experiments on a single voice (notebooks 01 to 03):

| System | CER with tones | CER without tones | Notebook |
|---|---|---|---|
| Real voice | 0.114 | 0.084 | |
| SpeechT5 fine-tuned + HiFi-GAN | 0.192 | 0.141 | 01 |
| VITS fine-tuned, full model | 0.262 | 0.233 | 02 |
| Base model MMS-TTS fon (reference, not ours) | 0.129 | 0.101 | 02 |
