"""The engine: a word asked both ways, and what counts as right or nearly."""
from ovos_teacher_core.engine import Verdict

from ovos_skill_language_teacher.engines.vocabulary import Said, VocabularyEngine

EN = [{"target": "dog", "native": "hund"}, {"target": "cat", "native": "kat / mis"},
      {"target": "a house", "native": "et hus"}]
DE = [{"target": "der Hund", "native": "hund"}, {"target": "die Katze", "native": "kat"},
      {"target": "der Fuß", "native": "fod"}, {"target": "für", "native": "for"}]


def engine(words, lang, articles):
    return VocabularyEngine(words, lang, "da-DK", articles)


def ask(e, word, direction="to_native"):
    return e.problem_for({"word": word, "direction": direction, "other": e.words[-1], "flip": False})


def test_to_native_is_said_in_the_target_language_and_answered_in_the_native():
    e = engine(EN, "en-US", ["the", "a", "an"])
    p = ask(e, EN[0])
    assert isinstance(p.data["word"], Said) and p.data["word"].lang == "en-US"
    assert p.display == "dog" and p.data["mode"] == "speech"
    assert e.check(p, "hund").right
    assert e.check(p, "det betyder hund").right           # said in a sentence
    assert e.check(p, "hus").verdict == Verdict.WRONG
    assert e.check(ask(e, EN[1]), "mis").right               # either meaning


def test_to_target_is_typed_and_spelling_is_checked():
    e = engine(EN, "en-US", ["the", "a", "an"])
    p = ask(e, EN[0], "to_target")
    assert p.data["mode"] == "text" and p.answer.lang == "en-US"
    assert e.check(p, "dog").right and e.check(p, "Dog!").right
    assert e.check(p, "the dog").right                       # an article it doesn't need
    p = ask(e, EN[2], "to_target")
    assert e.check(p, "house") == e.check(p, "house")
    assert e.check(p, "house").verdict == Verdict.NEARLY
    assert e.check(p, "house").mistake == "missing_article"
    assert e.check(p, "hous") .verdict == Verdict.WRONG      # short words: no "nearly" for one letter
    p = ask(e, {"target": "squirrel", "native": "egern"}, "to_target")
    assert e.check(p, "squirel").verdict == Verdict.NEARLY


def test_german_articles_and_umlauts_are_nearly():
    e = engine(DE, "de-DE", ["der", "die", "das", "den", "ein", "eine"])
    p = ask(e, DE[0], "to_target")
    assert e.check(p, "der Hund").right
    c = e.check(p, "die Hund")
    assert c.verdict == Verdict.NEARLY and c.mistake == "wrong_article"
    assert e.check(p, "Hund").mistake == "missing_article"
    p = ask(e, DE[3], "to_target")
    c = e.check(p, "fur")
    assert c.verdict == Verdict.NEARLY and c.mistake == "accent"


def test_a_choice_of_two():
    e = engine(EN, "en-US", ["the"])
    p = ask(e, EN[0], "to_target_choice")
    assert p.kind == "choice" and set(p.choices) == {"dog", "a house"}
    assert e.check(p, p.choices[p.choices.index("dog")]).right


def test_the_same_word_from_a_seed():
    e = engine(EN, "en-US", [])
    a, b = e.generate("to_native", 7), e.generate("to_native", 7)
    assert a.display == b.display


def test_french_elision_and_accents():
    e = engine([{"target": "l'arbre", "native": "træ"}, {"target": "l'école", "native": "skole"}],
               "fr-FR", ["le", "la", "les", "l'", "un", "une"])
    p = ask(e, e.words[0], "to_target")
    assert e.check(p, "l'arbre").right and e.check(p, "l’arbre").right
    assert e.check(p, "arbre").mistake == "missing_article"
    assert e.check(p, "le arbre").mistake == "wrong_article"
    p = ask(e, e.words[1], "to_target")
    assert e.check(p, "l'ecole").mistake == "accent"
