"""Génère le jeu de données d'extraction (version 2 : générateur compositionnel).

    python -m pipeline.extraction.generate [--train 3600] [--seed 42]

Une phrase est assemblée à partir de briques (phrasing.py) : formules de départ et d'arrivée, débuts de phrase,
propositions autonomes, formes télégraphiques, cas spéciaux et phrases sans lieu, en anglais (langue pivot du
pipeline) et en français (évaluation de l'école). Les formules sont réparties entre entraînement, validation et
test : les jeux de validation et de test contiennent des formulations jamais vues à l'entraînement.

Produit dans data/extraction/ :
    train.jsonl, dev.jsonl   anglais 65 % + français 35 % ; validation sur des formulations inédites
    test_generated.jsonl     anglais, formulations inédites, lieux « vus »
    test_unseen.jsonl        anglais, formulations inédites ET lieux jamais vus (15 communes, villes étrangères…)
    test_noisy.jsonl         anglais, fautes de frappe, style transcription vocale, noms fongbe, erreurs d'ASR réelles
    test_fr.jsonl            français, formulations inédites
    test_manual.jsonl        manual_test_en.txt (écrit à la main)
    test_hard.jsonl          manual_hard_test.txt (écrit à la main, un cas de cas_particuliers.md par phrase)
    test_real_fr.jsonl       real_fr_dara.txt : 30 phrases écrites par Dara pour son test ASR (jeu indépendant)
"""
from __future__ import annotations

import argparse
import random
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from .dataset import make_record, read_annotated_file, write_jsonl
from .phrasing import EN, FR, compose, split_lists
from .rules import PLACES_FILE

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "data" / "extraction"
EXTRA_FILE = PLACES_FILE.parent / "extra_places_benin.txt"

PEOPLE = ["Albert", "Nikki", "Grace", "Paul", "Aïcha", "Koffi", "Sena", "Marie", "Lourdes", "Florent",
          # noms de famille béninois : ni départ ni destination (« chez Agossou à Bohicon »)
          "Agossou", "Dossou", "Houngbo", "Zinsou", "Adjovi", "Sossou", "Gbaguidi", "Ahouansou", "Kpadonou", "Akpovi"]
TIMES = {
    "en": ["tomorrow", "tomorrow morning", "tonight", "on Monday", "next week", "at 8 am", "this weekend",
           "as soon as possible", "on Sunday evening", "on December 24", "in two days"],
    "fr": ["demain", "demain matin", "ce soir", "lundi", "la semaine prochaine", "à 8 h", "ce week-end",
           "dès que possible", "dimanche soir", "le 24 décembre", "dans deux jours"],
}
PREFIXES = {"en": ["", "", "", "", "Hello, ", "Hi, ", "Good morning, ", "Please, ", "Excuse me, ", "Hey, "],
            "fr": ["", "", "", "", "Bonjour, ", "Salut, ", "S'il vous plaît, ", "Excusez-moi, ", "Bonsoir, "]}
FILLERS = {"en": ["uh", "um", "so", "like"], "fr": ["euh", "bah", "alors", "hein"]}

# Communes dont le nom est aussi un mot anglais ou un prénom : toujours présentes dans les deux jeux.
AMBIGUOUS_PLACES = ["Comè", "Savè", "Covè", "Nikki", "Zè"]
FOREIGN_TRAIN = ["Lyon", "Paris", "Lagos", "Lomé", "Accra", "Abuja", "Niamey", "Ouagadougou", "Dakar",
                 "Abidjan", "Ibadan", "Kara", "Marseille", "Bordeaux", "Nantes", "Lille", "Rennes",
                 "Saint-Étienne", "Clermont-Ferrand", "Aix-en-Provence", "Orléans", "Poitiers"]
FOREIGN_TEST = ["Toulouse", "Tours", "Port-Boulet", "Kano", "Bamako", "Kumasi", "Tamale", "Sokodé",
                "Conakry", "Strasbourg", "Montpellier", "Nice"]
# Graphies réelles d'un lieu, que l'étape 6 doit rendre telles quelles (la normalisation les résout ou les refuse).
VARIANTS = {
    # noms fongbe (fongbe.bj, « Noms en Fon des villes du Bénin »)
    "Cotonou": ["Kutɔnu", "Kútɔnú", "Kotonou", "Coto", "Cotou"], "Porto-Novo": ["Xɔgbonu", "Hogbonou", "Porto Novo", "Porto"],
    "Abomey": ["Agbomɛ", "Agbomè"], "Ouidah": ["Glexwe", "Gléxwé"],
    # erreurs de reconnaissance vocale relevées par Dara (whisper-small, notebook asr_fra)
    "Parakou": ["Paracou", "Para kou"], "Bohicon": ["Boykon", "Bohikon"], "Natitingou": ["Natitingo", "Nati"],
    "Djougou": ["Jougou"], "Savalou": ["Savalu"], "Kétou": ["Ketu"], "Abomey-Calavi": ["Calavi", "Abomey Kalavi"],
}
N_HELD_OUT = 15
MIX = (("commune", 0.50), ("ambiguous", 0.12), ("local", 0.15), ("foreign", 0.17), ("department", 0.06))


# ----------------------------------------------------------------------------- lieux
def _read_list(path: Path) -> dict[str, list[str]]:
    """Lit un fichier de noms découpé en sections « # @nom » (la première section s'appelle main)."""
    sections, current = {"main": []}, "main"
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("# @"):
            current = line[3:].strip()
            sections[current] = []
        elif line and not line.startswith("#"):
            sections[current].append(line)
    return sections


def load_place_names() -> list[str]:
    return _read_list(PLACES_FILE)["main"]


def split_places(communes: list[str]) -> tuple[list[str], list[str]]:
    pool = sorted(c for c in communes if c not in AMBIGUOUS_PLACES and c not in VARIANTS)
    held_out = sorted(random.Random(2026).sample(pool, N_HELD_OUT))
    return [c for c in communes if c not in held_out], held_out


def split_local(extra: dict[str, list[str]]) -> tuple[list[str], list[str]]:
    local = sorted(set(extra.get("arrondissement", []) + extra.get("quartier", []) + extra.get("repere", [])))
    held = set(random.Random(2027).sample(local, len(local) // 5))
    return [p for p in local if p not in held], sorted(held)


# ----------------------------------------------------------------------------- variations
TAG_SPLIT = re.compile(r"(</?(?:Dep|Arr|Via|EndDep|EndArr|EndVia)>)")


def map_text(annotated: str, fn) -> str:
    """Applique fn au texte, sans toucher aux balises d'annotation."""
    return "".join(p if TAG_SPLIT.fullmatch(p) else fn(p) for p in TAG_SPLIT.split(annotated))


def strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    return unicodedata.normalize("NFC", "".join(c for c in text if not unicodedata.combining(c)))


def typo(word: str, rng: random.Random) -> str:
    """Une faute : lettres inversées, oubliée, doublée, ou graphie phonétique (ou→u, c→k, é→e), ou nom coupé."""
    letters = [i for i, c in enumerate(word) if c.isalpha()]
    if len(letters) < 4:
        return word
    kind = rng.choice(("swap", "drop", "double", "phonetic", "split"))
    if kind == "phonetic":
        for a, b in (("ou", "u"), ("c", "k"), ("é", "e"), ("è", "e"), ("x", "h"), ("dj", "j"), ("gu", "g")):
            if a in word.lower():
                return re.sub(a, b, word, count=1, flags=re.IGNORECASE)
    if kind == "split" and " " not in word and len(word) >= 6:
        cut = rng.randint(2, len(word) - 3)
        return word[:cut] + " " + word[cut:].lower()
    i = rng.choice(letters[1:-1])
    if kind == "swap" and word[i + 1].isalpha():
        return word[:i] + word[i + 1] + word[i] + word[i + 2:]
    if kind == "drop":
        return word[:i] + word[i + 1:]
    return word[:i] + word[i] + word[i:]


def word_typo(annotated: str, rng: random.Random) -> str:
    """Une faute de frappe sur un mot ordinaire (hors des lieux) : « wnat », « aller » → « alelr ».
    Ajoutée après les tests CheckList v1 : une faute hors des lieux faisait changer d'avis le Transformer dans 26 % des cas."""
    parts = TAG_SPLIT.split(annotated)
    depth, candidates = 0, []
    for k, part in enumerate(parts):
        if TAG_SPLIT.fullmatch(part):
            depth += -1 if part.startswith("<End") else 1
        elif depth == 0:
            candidates += [(k, m) for m in re.finditer(r"[^\W\d_]{4,}", part)]
    if not candidates:
        return annotated
    k, m = rng.choice(candidates)
    parts[k] = parts[k][:m.start()] + typo(m.group(0), rng) + parts[k][m.end():]
    return "".join(parts)


def vary_case(annotated: str, rng: random.Random) -> str:
    r = rng.random()
    if r < 0.42:
        return annotated
    if r < 0.60:
        return map_text(annotated, str.lower)
    if r < 0.84:
        return map_text(annotated, strip_accents)
    if r < 0.95:
        return map_text(annotated, lambda t: strip_accents(t).lower())
    return map_text(annotated, str.upper)


def asr_style(annotated: str, lang: str, rng: random.Random) -> str:
    """Style transcription vocale : minuscules, sans ponctuation, hésitations et mots répétés hors des lieux."""
    text = map_text(annotated, lambda t: re.sub(r"[.,!?;:]", "", t.lower()))
    depth, out = 0, []
    for part in re.split(r"( )", text):
        depth += part.count("<Dep>") + part.count("<Arr>") + part.count("<Via>")
        depth -= part.count("<EndDep>") + part.count("<EndArr>") + part.count("<EndVia>")
        out.append(part)
        if part == " " and depth == 0:
            r = rng.random()
            if r < 0.10:
                out.append(rng.choice(FILLERS[lang]) + " ")
            elif r < 0.14 and len(out) >= 2 and out[-2].isalpha():
                out.append(out[-2] + " ")  # mot répété
    return " ".join("".join(out).split())


SMS = [(r"\bje veux\b", "jveux"), (r"\bje suis\b", "jsuis"), (r"\bs'il vous pla[iî]t\b", "svp"),
       (r"\bs'il te pla[iî]t\b", "stp"), (r"\bbonjour\b", "bjr"), (r"\bsalut\b", "slt"), (r"\bpour\b", "pr"),
       (r"\baller\b", "alé"), (r"\bdepuis\b", "dpuis"), (r"\bdemain\b", "dmain"), (r"\bcomment\b", "cmt"),
       (r"\bà\b", "a"), (r"\bquel\b", "kel"), (r"\bplease\b", "pls"), (r"\byou\b", "u"), (r"\bthanks\b", "thx")]


def sms_style(annotated: str) -> str:
    """Style SMS, très courant dans les messages écrits : abréviations, minuscules, sans accents (hors des lieux)."""
    def fn(t: str) -> str:
        t = t.lower()
        for pat, rep in SMS:
            t = re.sub(pat, rep, t)
        return t
    return map_text(annotated, fn)


def french_elision(sentence: str) -> str:
    """« de Abomey » → « d'Abomey » ; « de le » n'arrive pas (pas de lieu à article)."""
    return re.sub(r"\b([Dd])e (<(?:Dep|Arr|Via)>)(?=[AEIOUÉÈaeiouéè])", r"\1'\2", sentence)


# ----------------------------------------------------------------------------- génération
class Filler:
    def __init__(self, pools: dict[str, list[str]], p_typo=0.0, p_asr=0.0, p_variant=0.0, p_sms=0.0, p_la=0.0,
                 p_word_typo=0.0):
        self.pools, self.p_typo, self.p_asr, self.p_variant = pools, p_typo, p_asr, p_variant
        self.p_sms, self.p_la, self.p_word_typo = p_sms, p_la, p_word_typo

    def pick(self, rng: random.Random, exclude: set[str]) -> str:
        r, acc, kind = rng.random(), 0.0, "commune"
        for kind, share in MIX:
            acc += share
            if r < acc and self.pools.get(kind):
                break
        pool = self.pools.get(kind) or self.pools["commune"]
        return rng.choice([p for p in pool if p not in exclude] or pool)

    def surface(self, place: str, rng: random.Random) -> str:
        if place in VARIANTS and rng.random() < self.p_variant:
            return rng.choice(VARIANTS[place])
        if rng.random() < 0.1 and "-" in place:
            place = place.replace("-", " ")
        if rng.random() < self.p_typo:
            place = typo(place, rng)
        return place

    def fill(self, template: str, lang: str, rng: random.Random) -> str:
        used: set[str] = set()
        values = {}
        for slot, tag in (("D", "Dep"), ("A", "Arr"), ("V", "Via"), ("V2", "Via"), ("V3", "Via"), ("X", None), ("N", None)):
            if "{" + slot + "}" not in template:
                continue
            place = self.pick(rng, used)
            used.add(place)
            place = self.surface(place, rng)
            values[slot] = f"<{tag}>{place}<End{tag}>" if tag else place
            if tag and lang == "fr" and rng.random() < self.p_la:
                values[slot] += "-là"  # « je vais à Parakou-là » (français du Bénin)
        values["P"] = rng.choice(PEOPLE)
        values["T"] = rng.choice(TIMES[lang])
        sentence = template.format(**values)
        prefix = rng.choice(PREFIXES[lang])
        if prefix and prefix.strip(", ").lower() in sentence.lower():
            prefix = ""  # pas de « Please, please find me a seat »
        if prefix and not sentence.startswith(("<", "I ", "I'")):
            sentence = sentence[0].lower() + sentence[1:]  # « Hello, how can I get… »
        sentence = prefix + sentence
        if lang == "fr":
            sentence = french_elision(sentence)
        if sentence[0] != "<":
            sentence = sentence[0].upper() + sentence[1:]
        sentence = " ".join(sentence.split())
        if rng.random() < self.p_word_typo:
            sentence = word_typo(sentence, rng)
        if rng.random() < self.p_asr:
            return asr_style(sentence, lang, rng)
        if rng.random() < self.p_sms:
            return sms_style(sentence)
        return vary_case(sentence, rng)


def generate(n: int, langs: dict[str, float], bricks: dict[str, dict], filler: Filler, rng: random.Random,
             prefix: str, seen: set[str]) -> list[dict]:
    records, tries = [], 0
    names, weights = list(langs), list(langs.values())
    while len(records) < n and tries < n * 30:
        tries += 1
        lang = rng.choices(names, weights)[0]
        annotated = filler.fill(compose(bricks[lang], lang, rng), lang, rng)
        if annotated in seen:
            continue
        seen.add(annotated)
        records.append(make_record(f"{prefix}-{len(records) + 1:05d}", annotated, "generated", f"{prefix}-{lang}"))
    return records


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--train", type=int, default=3600)
    parser.add_argument("--test", type=int, default=300)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--final", action="store_true",
                        help="modèle livré : aucune réserve, ni de lieux ni de formulations (les jeux de test ne mesurent plus la généralisation)")
    parser.add_argument("--no-holdout", action="store_true",
                        help="modèle livré : aucune commune réservée au test (les jeux de test ne mesurent plus les lieux inédits)")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    extra = _read_list(EXTRA_FILE)
    seen_communes, held_out = split_places(load_place_names())
    seen_local, held_local = split_local(extra)
    if args.no_holdout or args.final:
        seen_communes, seen_local = load_place_names(), seen_local + held_local
    seen_pools = {"commune": seen_communes, "ambiguous": AMBIGUOUS_PLACES, "local": seen_local,
                  "foreign": FOREIGN_TRAIN, "department": extra.get("departement", [])}
    unseen_pools = {"commune": held_out, "ambiguous": AMBIGUOUS_PLACES, "local": held_local,
                    "foreign": FOREIGN_TEST, "department": extra.get("departement", [])}
    en, fr = split_lists(EN, 11), split_lists(FR, 12)
    if args.final:  # toutes les formulations dans l'entraînement et la validation
        for table, split in ((EN, en), (FR, fr)):
            full = {b: parts["core"] + parts["other"] for b, parts in table.items()}
            split["train"], split["dev"] = full, full
    bricks = {s: {"en": en[s], "fr": fr[s]} for s in ("train", "dev", "test")}
    seen: set[str] = set()
    mixed = {"en": 0.65, "fr": 0.35}

    sets = {
        "train": generate(args.train, mixed, bricks["train"], Filler(seen_pools, 0.10, 0.12, 0.05, 0.08, 0.05, 0.20), rng, "train", seen),
        "dev": generate(args.test, mixed, bricks["dev"], Filler(seen_pools, 0.10, 0.12, 0.05, 0.08, 0.05, 0.20), rng, "dev", seen),
        "test_generated": generate(args.test, {"en": 1}, bricks["test"], Filler(seen_pools), rng, "testgen", seen),
        "test_unseen": generate(args.test, {"en": 1}, bricks["test"], Filler(unseen_pools), rng, "unseen", seen),
        "test_noisy": generate(args.test, {"en": 1}, bricks["test"], Filler(seen_pools, 0.9, 0.5, 0.3, p_word_typo=0.5), rng, "noisy", seen),
        "test_fr": generate(args.test, {"fr": 1}, bricks["test"], Filler(seen_pools, p_sms=0.15, p_la=0.08), rng, "testfr", seen),
        "test_manual": read_annotated_file(OUT_DIR / "manual_test_en.txt", "manual", "manual"),
        "test_hard": read_annotated_file(OUT_DIR / "manual_hard_test.txt", "hard", "manual"),
        "test_real_fr": read_annotated_file(OUT_DIR / "real_fr_dara.txt", "dara", "teammate"),
    }

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name, recs in sets.items():
        write_jsonl(args.out_dir / f"{name}.jsonl", recs)
        labels = Counter(e["label"] for r in recs for e in r["entities"])
        empty = sum(1 for r in recs if not r["entities"])
        print(f"{name:15s} {len(recs):5d} phrases  " + "  ".join(f"{k}={v}" for k, v in sorted(labels.items()))
              + f"  sans lieu={empty}")
    print("Communes réservées à test_unseen :", ", ".join(held_out))
    for split in ("dev", "test"):
        print(f"Formules propres à {split} (exemples) :",
              "; ".join(f for b in ("lead", "dep_adj", "arr_adj", "dep_clause") for f in en[split][b] if f not in EN[b]["core"])[:300])


if __name__ == "__main__":
    main()
