"""Outils de texte communs à l'extraction : découpage en mots et forme repliée."""
import re
import unicodedata

# Une suite de lettres/chiffres, ou un signe isolé. « Porto-Novo » donne
# « Porto », « - », « Novo » ; « I'm » donne « I », « ' », « m ».
WORD_RE = re.compile(r"[^\W_]+|[^\w\s]", re.UNICODE)


def tokenize(text: str) -> list[tuple[str, int, int]]:
    """Renvoie la liste (mot, début, fin) des mots et signes du texte."""
    return [(m.group(), m.start(), m.end()) for m in WORD_RE.finditer(text)]


def fold(text: str) -> str:
    """Forme de comparaison : minuscules, sans accents, séparateurs réduits à un espace."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = re.sub(r"[\W_]+", " ", text)
    return " ".join(text.split())


def is_word(token: str) -> bool:
    return token[:1].isalnum()
