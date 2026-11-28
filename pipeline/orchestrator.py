"""Orchestrateur (Franck) : enchaîne les étapes dans l'ordre du chapitre 3 et gère les erreurs.

Règle de court-circuit : dès qu'une étape renvoie une erreur, on passe directement à la phase D
(rédaction du message, traduction, synthèse vocale, sortie). L'utilisateur reçoit donc toujours
une réponse. Exception : si la langue n'est pas connue ou pas traitée (étapes 1 et 2), le message
est un texte fixe en trois langues, sans traduction ni synthèse dynamique.
"""
from __future__ import annotations

import time
from typing import Callable

import pipeline.extraction as extraction
import pipeline.input as input_step
import pipeline.intent as intent
import pipeline.language as language
import pipeline.normalization as normalization
import pipeline.output as output
import pipeline.positions as positions
import pipeline.routing as routing
import pipeline.speech as speech
import pipeline.transcription as transcription
import pipeline.translation as translation
from pipeline import messages
from pipeline.contract import (MESSAGES_DIR, SUPPORTED_LANGS, ErrorCode, Status, Step, fail, failed,
                               lang_code)

# Demande à l'utilisateur de choisir sa langue (LANG_UNCERTAIN). Renvoie fon, fra, eng ou None.
LanguageChooser = Callable[[dict], "str | None"]


class Orchestrator:
    def __init__(self, play_audio: bool = True):
        self.play_audio = play_audio
        self.graph = routing.load_graph()  # étape 9 : une seule fois, au lancement

    # ------------------------------------------------------------------ point d'entrée
    def handle(self, req: dict, choose_language: LanguageChooser | None = None) -> dict:
        self._phase_a(req, choose_language)
        if not failed(req):
            self._phase_b(req)
        if not failed(req):
            self._phase_c(req)
        self._phase_d(req)
        if not failed(req):
            req["status"] = Status.DONE.value
        return req

    # ------------------------------------------------------------------ phases
    def _phase_a(self, req: dict, choose_language: LanguageChooser | None) -> None:
        if not self._step(req, "input", input_step.run):
            return
        self._step(req, "language", language.run)
        if (req.get("error") or {}).get("code") == ErrorCode.LANG_UNCERTAIN.value and choose_language:
            chosen = choose_language(req)
            if chosen in SUPPORTED_LANGS:
                req["language"] = language.make_block(chosen, 1.0, "user")
                req["status"], req["error"] = Status.RUNNING.value, None
        if failed(req):
            return
        if req["input"]["type"] == "audio":
            self._step(req, "transcription", transcription.run)
        else:
            self._step(req, "transcription", transcription.copy_text_input)

    def _phase_b(self, req: dict) -> None:
        for name, fn in [("translation_en", translation.to_english), ("intent", intent.run),
                         ("extraction", extraction.run), ("normalization", normalization.run),
                         ("positions", positions.run)]:
            if not self._step(req, name, fn):
                return

    def _phase_c(self, req: dict) -> None:
        self._step(req, "route", lambda r: routing.run(r, self.graph))

    def _phase_d(self, req: dict) -> None:
        if self._language_unknown(req):
            self._fixed_answer(req)
        else:
            self._compose_answer(req)
            self._step(req, "translation_user", translation.to_user_language, keep_going=True)
            self._step(req, "speech", speech.run, keep_going=True)
        self._step(req, "output", lambda r: output.run(r, play=self.play_audio), keep_going=True)

    # ------------------------------------------------------------------ réponse
    def _compose_answer(self, req: dict) -> None:
        err = req.get("error")
        if err:
            text_en = messages.error_message(err["code"], err.get("details"))
        else:
            route = req["route"]
            text_en = messages.route_message(route["path"], route["distance_km"])
        req["answer"] = {"text_en": text_en}

    def _fixed_answer(self, req: dict) -> None:
        code = req["error"]["code"]
        req["answer"] = {"lang": "multi", "text": messages.fixed_message(code, lang_code(req))}
        audio = MESSAGES_DIR / f"{code.lower()}.wav"
        req["speech"] = {"audio_path": str(audio) if audio.is_file() else None, "lang": "multi",
                         "skipped": True}

    @staticmethod
    def _language_unknown(req: dict) -> bool:
        err = req.get("error") or {}
        return bool(err) and err.get("step") in (Step.INPUT.value, Step.LANGUAGE.value) \
            or lang_code(req) not in SUPPORTED_LANGS

    # ------------------------------------------------------------------ exécution d'une étape
    def _step(self, req: dict, name: str, fn: Callable[[dict], dict], keep_going: bool = False) -> bool:
        """Exécute une étape, mesure sa durée, transforme une exception en INTERNAL_ERROR.

        Renvoie True si la suite du parcours peut continuer.
        """
        start = time.perf_counter()
        try:
            fn(req)
        except Exception as exc:  # un module ne doit jamais faire tomber le pipeline
            if not failed(req):
                fail(req, ErrorCode.INTERNAL_ERROR, name, f"{type(exc).__name__}: {exc}")
        req["trace"].append({"step": name, "ms": round((time.perf_counter() - start) * 1000)})
        return keep_going or not failed(req)
