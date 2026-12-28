"""Tests du décodeur CTC. Sautés si numpy ou kenlm ne sont pas installés."""
import itertools
import math

import pytest

np = pytest.importorskip("numpy")

from pipeline.transcription.ctc_decoder import BeamDecoder, greedy, lm_line, tidy

V = {"[PAD]": 0, "[UNK]": 1, "|": 2, "a": 3, "b": 4, "\u0301": 5}


def collapse(path):
    out, prev = [], None
    for i in path:
        if i != prev and i != 0:
            out.append({2: " ", 3: "a", 4: "b", 5: "\u0301"}[i])
        prev = i
    return "".join(out)


def test_exact_ctc():
    """Sans modèle de langue et sans élagage, le faisceau trouve le texte le plus probable (force brute)."""
    rng = np.random.default_rng(0)
    for _ in range(40):
        x = rng.normal(size=(5, 6)) * 1.5
        x[:, 1] = -50  # [UNK] jamais produit
        lp = x - np.log(np.exp(x).sum(-1, keepdims=True))
        tot = {}
        for path in itertools.product([0, 2, 3, 4, 5], repeat=5):
            t = collapse(path)
            tot[t] = tot.get(t, 0) + math.exp(sum(lp[k, c] for k, c in enumerate(path)))
        best = max(tot, key=tot.get)
        got = BeamDecoder(V, beam=10**6, token_min=-1e9, beam_gap=1e9).decode(lp)
        assert got == tidy(" ".join(best.split()))


def test_normalisation():
    assert tidy("b\u0301\u0301") == "b\u0301"
    assert lm_line("Mɛ, wɛ a ?  Ɖ'ayǐ.") == "mɛ wɛ a ɖ'ayi\u030c"
    assert lm_line("Porto-Novo: xwé!") == "porto novo xwe\u0301"


def test_lm_splits_merged_words(tmp_path):
    """Audio ambigu sur l'espace : le modèle de langue doit séparer deux mots connus, l'audio seul non."""
    kenlm = pytest.importorskip("kenlm")
    arpa = tmp_path / "t.arpa"
    arpa.write_text("\\data\\\nngram 1=5\nngram 2=1\n\n\\1-grams:\n-3\t<unk>\t0\n0\t<s>\t0\n-1\t</s>\t0\n"
                    "-0.5\tab\t0\n-0.5\tba\t0\n\n\\2-grams:\n-0.3\tab ba\n\n\\end\\\n")
    words = {"ab", "ba"}
    rows = [[3], [4], [(0, .55), (2, .45)], [4], [3]]  # a b (blank ou espace) b a
    lp = np.full((5, 6), math.log(1e-4))
    for k, r in enumerate(rows):
        for item in r:
            c, p = item if isinstance(item, tuple) else (item, .99)
            lp[k, c] = math.log(p)
    assert greedy(lp, V) == "abba"
    assert BeamDecoder(V, lm=kenlm.Model(str(arpa)), words=words).decode(lp) == "ab ba"


def test_unknown_word_does_not_glue_the_rest(tmp_path):
    """Régression (notebook 06, version 1) : après un mot inconnu, coller toute la suite de la phrase ne doit
    jamais coûter moins cher que d'écrire des mots connus. L'audio donne ici 80 % à chaque espace."""
    kenlm = pytest.importorskip("kenlm")
    arpa = tmp_path / "g.arpa"
    arpa.write_text("\\data\\\nngram 1=5\nngram 2=1\n\n\\1-grams:\n-5\t<unk>\t0\n0\t<s>\t0\n-1\t</s>\t0\n"
                    "-2.5\tab\t0\n-2.5\tba\t0\n\n\\2-grams:\n-2\tab ba\n\n\\end\\\n")
    rows = []
    for k, word in enumerate(["aabb", "ab", "ba", "ab", "ba", "ab"]):  # « aabb » n'est pas un mot connu
        if k:
            rows.append({2: .8, 0: .2})
        for ch in word:
            rows += [{V[ch]: .99}, {0: .99}]
    lp = np.full((len(rows), 6), math.log(1e-4))
    for k, r in enumerate(rows):
        for c, p in r.items():
            lp[k, c] = math.log(p)
    for alpha in (0.2, 0.5, 0.7):
        d = BeamDecoder(V, lm=kenlm.Model(str(arpa)), words={"ab", "ba"}, alpha=alpha)
        assert d.decode(lp) == "aabb ab ba ab ba ab", alpha


def test_two_unknown_words_stay_apart(tmp_path):
    """Régression (notebook 06, version 2) : deux mots inconnus de suite, souvent du français, restent séparés."""
    kenlm = pytest.importorskip("kenlm")
    arpa = tmp_path / "u.arpa"
    arpa.write_text("\\data\\\nngram 1=5\nngram 2=1\n\n\\1-grams:\n-5\t<unk>\t0\n0\t<s>\t0\n-1\t</s>\t0\n"
                    "-2.5\tab\t0\n-2.5\tba\t0\n\n\\2-grams:\n-2\tab ba\n\n\\end\\\n")
    lp = np.full((17, 6), math.log(1e-4))
    seq = [3, 0, 3, 0, 4, 0, 4, 0, (2, .8), 0, 4, 0, 4, 0, 3, 0, 3]  # « aabb bbaa »
    for k, item in enumerate(seq):
        c, p = item if isinstance(item, tuple) else (item, .99)
        lp[k, c] = math.log(p)
    lp[8, 0] = math.log(.2)
    make = lambda unk: BeamDecoder(V, lm=kenlm.Model(str(arpa)), words={"ab", "ba"}, alpha=0.5, oov=-1.5, unk=unk)
    assert make(1.0).decode(lp) == "aabbbbaa"  # le défaut
    assert make(0.0).decode(lp) == "aabb bbaa"  # la correction


def _arpa(path, words):
    grams = "".join(f"-1.2\t{w}\t0\n" for w in words)
    path.write_text(f"\\data\\\nngram 1={len(words) + 3}\nngram 2=1\n\n\\1-grams:\n-5\t<unk>\t0\n0\t<s>\t0\n-1\t</s>\t0\n"
                    f"{grams}\n\\2-grams:\n-0.5\t{words[0]} {words[1]}\n\n\\end\\\n")
    kenlm = pytest.importorskip("kenlm")
    return kenlm.Model(str(path))


def test_mixed_lm_probabilities(tmp_path):
    from pipeline.transcription.ctc_decoder import MixedLM
    m1, m2 = _arpa(tmp_path / "1.arpa", ["ab", "ba"]), _arpa(tmp_path / "2.arpa", ["aa", "bb"])
    mix = MixedLM([m1, m2], [0.25, 0.75])
    states, lp = mix.score(mix.start(), "ab")
    assert abs(lp - (math.log10(0.25) - 1.2)) < 1e-4  # seul le premier connaît « ab »
    _, lp2 = mix.score(states, "ba")
    assert abs(lp2 - (math.log10(0.25) - 0.5)) < 1e-4  # le contexte « ab ba » est gardé
    assert abs(mix.score(mix.start(), "zz")[1] + 5) < 1e-4  # inconnu partout


def test_mixed_lm_switches_language_inside_a_sentence(tmp_path):
    from pipeline.transcription.ctc_decoder import MixedLM
    m1, m2 = _arpa(tmp_path / "1.arpa", ["ab", "ba"]), _arpa(tmp_path / "2.arpa", ["aa", "bb"])
    lp = np.full((15, 6), math.log(1e-4))
    seq = [3, 4, {2: .45, 0: .55}, 4, 0, 4, {2: .45, 0: .55}, 4, 3, 0, 0, 0, 0, 0, 0]  # « ab » + « bb » + « ba »
    for k, item in enumerate(seq):
        for c, p in (item if isinstance(item, dict) else {item: .99}).items():
            lp[k, c] = math.log(p)
    d = BeamDecoder(V, lm=MixedLM([m1, m2], [0.5, 0.5]), words={"ab", "ba", "aa", "bb"}, alpha=0.5, beta=1.0, oov=-1.5)
    assert d.decode(lp) == "ab bb ba"
