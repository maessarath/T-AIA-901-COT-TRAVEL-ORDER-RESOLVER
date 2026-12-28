"""Mise en forme du texte de l'étape 3 (décisions D7 et D11). Ne corrige aucun mot : ne touche qu'à la forme.

- caractères attendus seulement (lettres, tons, chiffres, ponctuation simple) : la sortie d'un modèle n'est pas fiable ;
- villes déjà bien reconnues écrites comme dans `data/cities_benin.csv` : « dassa zoume » -> « Dassa-Zoumè » ;
- majuscule en début de phrase.
"""
import re
import unicodedata

KEEP = set(" .,?'-")
TOKEN = re.compile(r"[^\s'\-]+")


def plain(text):
    """Minuscules, sans accents ni tons."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def clean(text):
    text = unicodedata.normalize("NFC", text.replace("’", "'"))
    text = "".join(c if c in KEEP or unicodedata.category(c)[0] in "LMN" else " " for c in text)
    return re.sub(r"\s+([.,?])", r"\1", " ".join(text.split()))


def city_forms(cities):
    """cities : [[nom officiel, alias…], …] -> {mots sans accents : forme du fichier}. À mots égaux, la forme la plus accentuée."""
    forms = {}
    for names in cities:
        for name in names:
            key = tuple(plain(m.group()) for m in TOKEN.finditer(name))
            accents = lambda n: len(unicodedata.normalize("NFD", n))
            if key not in forms or accents(name) > accents(forms[key]):
                forms[key] = name
    return forms


def write_cities(text, forms):
    tokens = list(TOKEN.finditer(text))
    words = [plain(t.group()).strip(".,?") for t in tokens]
    longest, i, found = max(map(len, forms), default=0), 0, []
    while i < len(words):
        for size in range(min(longest, len(words) - i), 0, -1):  # « abomey calavi » avant « abomey »
            inside = [t.group() for t in tokens[i:i + size - 1]]
            if tuple(words[i:i + size]) in forms and not any(t[-1] in ".,?" for t in inside):
                found.append((i, i + size - 1))
                i += size
                break
        else:
            i += 1
    for a, b in reversed(found):
        start, end = tokens[a].start(), tokens[b].end()
        tail = re.search(r"[.,?]*$", text[start:end]).group()
        text = text[:start] + forms[tuple(words[a:b + 1])] + tail + text[end:]
    return text


def sentence_case(text):
    return re.sub(r"(^|[.?]\s+)(\w)", lambda m: m.group(1) + m.group(2).upper(), text)


def finish(text, forms):
    return sentence_case(write_cities(clean(text), forms))
