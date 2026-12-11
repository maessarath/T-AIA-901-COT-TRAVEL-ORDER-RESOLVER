"""Data quality filter: transcribes each real training utterance with the fon ASR and drops those whose CER is above
the threshold (audio and transcription that do not match)."""
