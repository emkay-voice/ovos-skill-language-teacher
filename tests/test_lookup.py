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
    assert "egern" in qa["answer"] and qa["conf"] >= 0.8 and qa["offer"] == "add_to_list_offer"
    words.after_answer(qa)
    assert words.lists.current()["words"] == [{"target": "squirrel", "native": "egern"}]
    qa = words.answer_question("andre ord for glad")
    assert "lykkelig" in qa["answer"]
    assert words.answer_question("hvad betyder flyvemaskine") is None     # left to Wikipedia
    assert words.answer_question("hvad er klokken") is None
    lang(monkeypatch, "en-US")
    assert "joy" in words.answer_question("what does happy mean")["answer"]
