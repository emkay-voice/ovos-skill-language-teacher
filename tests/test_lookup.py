"""The offline dictionary: what a word is in another language, what it
means, other words for it – and "shall I put it on your word list?"."""
import gzip
import os

import pytest
from ovos_bus_client.message import Message

from test_skill import lang, skill  # noqa: F401 – the fixture

SENSES = [("noun", 12, "small rodent with a bushy tail"), ("noun", 12, "domestic animal"), ("adj", 10, "feeling joy")]
WORDS = {"en": [("squirrel", 0, ""), ("dog", 1, ""), ("happy", 2, "")],
         "da": [("egern", 0, "n"), ("hund", 1, "c"), ("vovse", 1, "c"), ("glad", 2, ""), ("lykkelig", 2, "")],
         "de": [("Eichhörnchen", 0, "n"), ("Hund", 1, "m"), ("froh", 2, ""), ("glücklich", 2, "")]}


@pytest.fixture
def words(skill, tmp_path):
    with gzip.open(tmp_path / "senses.tsv.gz", "wt", encoding="utf-8") as f:
        f.writelines(f"{i}\t{p}\t{n}\t{g}\n" for i, (p, n, g) in enumerate(SENSES))
    for code, rows in WORDS.items():
        with gzip.open(tmp_path / f"{code}.tsv.gz", "wt", encoding="utf-8") as f:
            f.writelines(f"{w}\t{s}\t{g}\n" for w, s, g in rows)
    skill.settings["dictionary_path"] = str(tmp_path)
    skill._dictionary = None
    return skill


def said(skill):
    return " ".join(d["utterance"] for d in skill.spoken)


def test_what_is_a_word_in_another_language(words, monkeypatch):
    lang(monkeypatch, "da-DK")
    words.ask_yesno = lambda *a, **k: "yes"
    words.handle_translate(Message("x", {"utterance": "hvad hedder egern på tysk", "word": "egern", "language": "tysk"}))
    assert any(d["utterance"].startswith("das Eichhörnchen") and d["lang"] == "de-DE" for d in words.spoken)
    wl = words.lists.current()
    assert wl["target"] == "de-DE" and wl["words"] == [{"target": "das Eichhörnchen", "native": "egern"}]
    # the other way: dog is English, asked for in Danish
    words.spoken.clear()
    words.handle_translate(Message("x", {"utterance": "hvad hedder dog på dansk", "word": "dog", "language": "dansk"}))
    assert "hund" in said(words) and "vovse" in said(words)       # and you can also say …
    # a word with its article, as on a German list
    words.spoken.clear()
    words.handle_translate(Message("x", {"utterance": "hvad hedder der Hund på dansk", "word": "der Hund",
                                         "language": "dansk"}))
    assert "hund" in said(words)


def test_unknown_words_and_no_dictionary(words, monkeypatch):
    lang(monkeypatch, "da-DK")
    words.handle_translate(Message("x", {"utterance": "hvad hedder flyvemaskine på tysk", "word": "flyvemaskine",
                                         "language": "tysk"}))
    assert "kan jeg ikke finde" in said(words)
    words.settings["dictionary_path"] = "/nowhere"
    words._dictionary = None
    words.spoken.clear()
    words.handle_translate(Message("x", {"utterance": "hvad hedder hund på tysk", "word": "hund", "language": "tysk"}))
    assert "ikke ordbogen" in said(words)
    assert words.answer_question("hvad betyder squirrel") is None


def test_meaning_and_other_words_in_the_common_query(words, monkeypatch):
    lang(monkeypatch, "da-DK")
    qa = words.answer_question("Hvad betyder squirrel?")
    assert "egern" in qa.said and qa.conf >= 0.8 and qa.offer == "add_to_list_offer" and qa.then == "add_word"
    words.after_answer(qa.to_data())
    assert words.lists.current()["words"] == [{"target": "squirrel", "native": "egern"}]
    qa = words.answer_question("andre ord for glad")
    assert "lykkelig" in qa.said and qa.offer is None
    assert words.answer_question("hvad betyder flyvemaskine") is None     # left to Wikipedia
    assert words.answer_question("hvad er klokken") is None
    lang(monkeypatch, "en-US")
    assert "joy" in words.answer_question("what does happy mean").said


@pytest.fixture
def sentences(skill, tmp_path):
    d = tmp_path / "tatoeba"
    d.mkdir()
    sets = [(1, "en", "The dog is black."), (1, "da", "Hunden er sort."), (1, "de", "Der Hund ist schwarz."),
            (2, "en", "I have a red car."), (2, "da", "Jeg har en rød bil."), (2, "de", "Ich habe ein rotes Auto.")]
    with gzip.open(d / "sets.tsv.gz", "wt", encoding="utf-8") as f:
        f.writelines(f"{s}\t{lang}\t{s}{lang}\t{t}\n" for s, lang, t in sets)
    with gzip.open(d / "words.tsv.gz", "wt", encoding="utf-8") as f:
        f.write("en\tdog\t1\nen\tred\t2\nde\thund\t1\nde\trot\t2\nda\thund\t1\nda\trød\t2\n")
    skill.settings["sentences_path"] = str(d)
    skill._sentences = None
    return skill


def test_the_course_with_example_sentences(sentences, monkeypatch):
    from test_skill import right_answer
    lang(monkeypatch, "da-DK")
    sentences.progress.add("Sofie", "g3")
    asked = []

    def answer():
        p = sentences._session.last_problem
        asked.append(p.question)
        return right_answer(p)
    sentences.wait_for_answer = answer
    sentences.handle_course(Message("x", {"utterance": "lær mig engelsk", "language": "engelsk"}))
    text = said(sentences)
    assert "For eksempel" in text and "Jeg har en rød bil." in text
    assert any(d["lang"] == "en-US" and "I have a red car." in d["utterance"] for d in sentences.spoken)
    assert "gap" in asked and "order" in asked
    assert "1 ud af" not in text and "rigtige" in text


def test_the_course_with_pictures(skill, tmp_path, monkeypatch):
    from test_skill import right_answer
    d = tmp_path / "pictures"
    d.mkdir()
    dog = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36"><circle id="dog" r="9"/></svg>'
    with gzip.open(d / "pictures.tsv.gz", "wt", encoding="utf-8") as f:
        f.write(f"dog\t🐕\tAnimals & Nature\t{dog}\n")
    skill.settings["pictures_path"] = str(d)
    skill._pictures = None
    lang(monkeypatch, "da-DK")
    skill.progress.add("Sofie", "g3")
    asked, boards = [], []
    skill.show_board = lambda board: boards.append(skill.draw_board(board)) if board else None

    def answer():
        p = skill._session.last_problem
        asked.append(p.question)
        return right_answer(p)
    skill.wait_for_answer = answer
    skill.handle_course(Message("x", {"utterance": "lær mig dyr på engelsk", "language": "engelsk"}))
    assert asked.count("picture") == 1
    assert "Hvad hedder det her på engelsk?" in said(skill)
    assert any('<circle id="dog" r="9"/>' in b and "scale(" in b for b in boards)


def test_a_word_answer_has_its_picture(words, tmp_path, monkeypatch):
    """teacher-core's Answer: the word on the board with its picture beside it, from an intent."""
    d = tmp_path / "pictures"
    d.mkdir()
    dog = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36"><circle id="dog" r="9"/></svg>'
    with gzip.open(d / "pictures.tsv.gz", "wt", encoding="utf-8") as f:
        f.write(f"dog\t🐕\tAnimals & Nature\t{dog}\n")
    words.settings["pictures_path"] = str(d)
    words._pictures = None
    lang(monkeypatch, "da-DK")
    boards = []
    words.show_board = lambda board: boards.append(words.draw_board(board)) if board else None
    words.ask_yesno = lambda *a, **k: "no"
    words.handle_translate(Message("x", {"utterance": "hvad hedder hund på engelsk", "word": "hund",
                                         "language": "engelsk"}))
    assert boards and '<circle id="dog" r="9"/>' in boards[-1] and "hund → dog" in boards[-1]
    assert words.answer_question("Hvad betyder dog?").drawing["picture"] == dog
