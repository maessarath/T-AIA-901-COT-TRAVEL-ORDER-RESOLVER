"""Mode direct (décision D10) : donner le texte le plus vite possible après la fin de la parole.

    live = LiveTranscriber(moteur)
    live.push(morceau)      # autant de fois que nécessaire, audio 16 kHz float32
    result = live.finish()  # dès 100 ms de silence, sans attendre d'être sûr que la personne a fini

`finish` n'efface rien : si la personne reprend, on oublie `result`, on continue `push`, puis on rappelle `finish`.

RÉGLAGE LIVRÉ (`hop=None`) : aucun calcul pendant la parole, un seul calcul complet à la fin, comme en mode fichier. Même qualité.
Le calcul par fenêtres ci-dessous est plus rapide, mais il a été REFUSÉ après mesure (evaluation/mode_direct_resultats.md) :
le modèle a appris sur des phrases entières et perd 2 à 13 points de WER quand il n'en voit qu'un bout. Gardé pour refaire la mesure.

Fenêtres : le modèle a besoin de voir un peu de son avant et après chaque trame. On calcule donc par fenêtres qui se recouvrent :

    |<- left ->|<------ trames gardées ------>|<- right ->|
     déjà connu   nouvelles, avec assez de son   pas encore sûres : recalculées à la fenêtre suivante
                  des deux côtés

À la fin, une seule petite fenêtre reste à calculer, quelle que soit la longueur de la phrase. Le décodeur et la recherche des
villes travaillent ensuite sur toutes les probabilités recollées, comme en mode fichier.

Cette classe ne crée pas de fil d'exécution : c'est à l'appelant de choisir (micro, simulation, test).
"""
import time

import numpy as np

SAMPLE_RATE = 16_000
STEP = 320    # le modèle rend une trame toutes les 20 ms
SPAN = 400    # et regarde 25 ms de son pour la calculer


def frame_count(samples):
    """Nombre de trames que rend le modèle pour ce nombre d'échantillons."""
    return max(0, (samples - SPAN) // STEP + 1)


class LiveTranscriber:
    def __init__(self, engine, left=1.5, right=0.4, hop=None):
        """left : son déjà connu redonné au modèle. right : fin de fenêtre jugée pas sûre. hop : son neuf avant un nouveau calcul.
        hop=None : pas de fenêtres, tout est calculé à la fin."""
        self.engine = engine
        self.left, self.right = round(left * SAMPLE_RATE) // STEP, round(right * SAMPLE_RATE) // STEP  # en trames
        self.hop = None if hop is None else round(hop * SAMPLE_RATE)
        self.audio = np.zeros(0, np.float32)
        self.kept = []          # probabilités définitives, dans l'ordre
        self.done = 0           # nombre de trames définitives
        self.seen = 0           # échantillons reçus au dernier calcul
        self.passes = []        # (échantillons reçus, secondes de calcul) : pour mesurer

    def _compute(self, last):
        start = time.perf_counter()
        first = max(0, self.done - self.left)
        window = self.audio[first * STEP:]
        # moyenne et volume de tout ce qu'on a entendu, pas seulement de la fenêtre : sinon une fenêtre calme serait amplifiée
        window = (window - self.audio.mean()) / np.sqrt(self.audio.var() + 1e-7)
        logits = self.engine.acoustic.session.run(None, {"audio": window[None].astype(np.float32)})[0][0]
        total = first + len(logits)
        end = total if last else max(self.done, total - self.right)
        new = logits[self.done - first:end - first]
        if len(new):
            top = new.max(-1, keepdims=True)
            self.kept.append(new - top - np.log(np.exp(new - top).sum(-1, keepdims=True)))
        self.done, self.seen = end, len(self.audio)
        self.passes.append((len(self.audio), time.perf_counter() - start))

    def push(self, samples):
        """Ajoute du son. Rend True si un calcul a été fait."""
        self.audio = np.concatenate([self.audio, np.asarray(samples, np.float32)])
        if self.hop is None or len(self.audio) - self.seen < self.hop or frame_count(len(self.audio)) <= self.right:
            return False
        self._compute(last=False)
        return True

    def finish(self):
        """Calcule ce qui manque, puis décode. Rend le même objet que le moteur. On peut continuer `push` ensuite."""
        if frame_count(len(self.audio)) < 5:  # moins de 0,1 s
            return self.engine(self.audio)
        start, before = time.perf_counter(), (list(self.kept), self.done, self.seen)
        if frame_count(len(self.audio)) > self.done:
            self._compute(last=True)
        acoustic = time.perf_counter() - start
        everything = np.concatenate(self.kept)
        self.kept, self.done, self.seen = before  # la fin n'est pas définitive : la personne peut reprendre
        result = self.engine.decode(everything)
        result.seconds = {"acoustique": acoustic, **result.seconds}
        return result
