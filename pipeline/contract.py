"""Contrat d'échange entre les étapes du pipeline.

Référence : docs/Cadrage_pipeline_Travel_Order_Resolver.pdf, chapitre 5.
Toute modification de ce fichier doit être annoncée à toute l'équipe.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
TMP_DIR = DATA_DIR / "tmp"
OUT_DIR = DATA_DIR / "out"
MESSAGES_DIR = DATA_DIR / "messages"

# Audio : format unique en sortie de l'étape 1.
SAMPLE_RATE = 16_000
CHANNELS = 1
SAMPLE_WIDTH_BYTES = 2  # 16 bits

# Langues reconnues par l'étape 2 (codes ISO 639-3).
DETECTED_LANGS: dict[str, str] = {
    "fon": "Fongbe",
    "yor": "Yoruba",
    "hau": "Haoussa",
    "swh": "Swahili",
    "wol": "Wolof",
    "amh": "Amharique",
    "fra": "Français",
    "eng": "Anglais",
    "spa": "Espagnol",
    "por": "Portugais",
}
# Langues traitées jusqu'à la réponse.
SUPPORTED_LANGS: tuple[str, ...] = ("fon", "fra", "eng")

# Seuil de confiance de la détection de langue (valeur initiale, à ajuster).
LANG_CONFIDENCE_THRESHOLD = 0.70


class Status(str, Enum):
    RUNNING = "running"
    DONE = "done"
    ERROR = "error"


class ErrorCode(str, Enum):
    EMPTY_INPUT = "EMPTY_INPUT"            # étape 1
    AUDIO_UNREADABLE = "AUDIO_UNREADABLE"  # étape 1
    UNSUPPORTED_LANG = "UNSUPPORTED_LANG"  # étape 2
    LANG_UNCERTAIN = "LANG_UNCERTAIN"      # étape 2
    ASR_EMPTY = "ASR_EMPTY"                # étape 3
    NOT_TRIP = "NOT_TRIP"                  # étape 5
    MISSING_PLACE = "MISSING_PLACE"        # étape 6
    UNKNOWN_PLACE = "UNKNOWN_PLACE"        # étapes 7 et 8
    AMBIGUOUS_PLACE = "AMBIGUOUS_PLACE"    # étape 7 (désambiguïsation activée)
    NO_PATH = "NO_PATH"                    # étape 10
    INTERNAL_ERROR = "INTERNAL_ERROR"      # toutes


class Step(int, Enum):
    INPUT = 1
    LANGUAGE = 2
    TRANSCRIPTION = 3
    TRANSLATION_EN = 4
    INTENT = 5
    EXTRACTION = 6
    NORMALIZATION = 7
    POSITIONS = 8
    GRAPH = 9
    ROUTE = 10
    TRANSLATION_USER = 11
    SPEECH = 12
    OUTPUT = 13


# Bloc de l'objet de requête -> (étape, responsable).
BLOCK_OWNERS: dict[str, tuple[str, str]] = {
    "input": ("1", "Franck"),
    "language": ("2", "Franck"),
    "transcription": ("3", "Dara"),
    "translation_en": ("4", "David"),
    "intent": ("5", "Ruth"),
    "places": ("6", "Mériadeck"),
    "normalized": ("7", "Haryis"),
    "positions": ("8", "Aristofane"),
    "route": ("10", "Maéssarath"),
    "answer": ("rédaction + 11", "Orchestrateur, David"),
    "speech": ("12", "Bienvenue"),
    "output": ("13", "Franck"),
}


def new_request(input_block: dict, request_id: str | None = None) -> dict:
    """Crée un objet de requête vide, prêt pour l'étape 1."""
    return {
        "id": request_id or f"req-{uuid.uuid4().hex[:8]}",
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": Status.RUNNING.value,
        "error": None,
        "input": dict(input_block),
        "trace": [],
    }


def fail(req: dict, code: ErrorCode, step: Step | int | str, message: str, **details) -> dict:
    """Marque la requête en erreur. Les modules l'utilisent au lieu de lever une exception."""
    req["status"] = Status.ERROR.value
    req["error"] = {
        "code": ErrorCode(code).value,
        "step": int(step) if isinstance(step, (Step, int)) else step,
        "message": message,
    }
    if details:
        req["error"]["details"] = details
    return req


def failed(req: dict) -> bool:
    return req.get("status") == Status.ERROR.value


def source_text(req: dict) -> str:
    """Texte dans la langue de l'utilisateur (transcription ou texte saisi)."""
    return (req.get("transcription") or {}).get("text") or ""


def lang_code(req: dict) -> str | None:
    return (req.get("language") or {}).get("code")
