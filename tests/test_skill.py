"""The skill on a fake bus: lists made by voice and keyboard, the drill both
ways, every part said in its own language, pronunciation and spelling."""
import pytest
from ovos_bus_client.message import Message
from ovos_bus_client.session import SessionManager
from ovos_utils.fakebus import FakeBus

from ovos_skill_language_teacher import LanguageTeacherSkill
from ovos_skill_language_teacher.engines.vocabulary import alternatives


@pytest.fixture
def skill(tmp_path, monkeypatch):
    LanguageTeacherSkill.__del__ = lambda self: None
    monkeypatch.setattr(SessionManager, "wait_while_speaking", staticmethod(lambda *a, **k: None))
    s = LanguageTeacherSkill(bus=FakeBus(), skill_id="ovos-skill-language-teacher.test")
    s.settings["learners_file"] = str(tmp_path / "learners.json")
    s.settings["lists_file"] = str(tmp_path / "lists.json")
    s.initialize()
    s.spoken, s.answers, s.expected = [], [], []
    s.bus.on("speak", lambda m: s.spoken.append(m.data))
    s.bus.on("ovos.teacher.expect_answer", lambda m: s.expected.append(m.data))

    def get_response(dialog=None, *a, **k):
        if dialog:
            s.say(dialog, expect_response=True)
        return s.answers.pop(0) if s.answers else None
    s.get_response = get_response
    s.ask_yesno = lambda *a, **k: "no"
    s.gui = None
    yield s
    s.shutdown()


def lang(monkeypatch, value):
    monkeypatch.setattr(LanguageTeacherSkill, "lang", property(lambda self: value))


def said(skill):
    return " ".join(d["utterance"] for d in skill.spoken)


def right_answer(problem):
    if problem.question == "to_native":
        return problem.answer
    return str(problem.answer)


def test_a_list_made_by_typing_and_saying(skill, monkeypatch):
    lang(monkeypatch, "da-DK")
    skill.answers = ["Sofie", "3. klasse"]
    skill._learner()
    skill.spoken.clear()
    skill.answers = ["dog", "hund", "cat, kat", "a house = et hus", "færdig"]
    skill.handle_new_list(Message("x", {"utterance": "lav en ny gloseliste på engelsk"}))
    wl = skill.lists.current("Sofie")
    assert wl["target"] == "en-US" and wl["native"] == "da-DK"
    assert [w["target"] for w in wl["words"]] == ["dog", "cat", "a house"]
    assert wl["words"][1]["native"] == "kat"
    assert wl["name"].startswith("Engelsk uge")
    # the target word is asked for typed in English (Emkay opens its keyboard), its meaning said
    assert skill.expected[0]["answer_mode"] == "text" and skill.expected[0]["request_lang"] == "en-US"
    assert len(skill.expected) == 4                         # dog, "cat, kat", "a house = et hus", done
    # "Og hvad betyder dog på dansk?" – dog in the English voice
    assert {"utterance": "dog", "lang": "en-US"}.items() <= next(
        d for d in skill.spoken if d["utterance"] == "dog").items()


def test_a_new_word_in_one_go(skill, monkeypatch):
    lang(monkeypatch, "da-DK")
    skill.answers = ["tysk"]
    skill.handle_add_word(Message("x", {"utterance": "ny glose der Hund betyder hund",
                                        "word": "der Hund betyder hund"}))
    wl = skill.lists.current()
    assert wl["target"] == "de-DE" and wl["words"] == [{"target": "der Hund", "native": "hund"}]


def drill(skill, words, target="en-US", answer=right_answer):
    wl = skill.lists.new("Engelsk uge 50", target, skill.lang)
    for t, n in words:
        skill.lists.add(wl, t, n)
    skill.progress.add("Sofie", "g4")
    skill.wait_for_answer = lambda: answer(skill._session.last_problem)
    skill.handle_drill(Message("x", {"utterance": "hør mig i mine gloser"}))
    return wl


def test_the_drill_both_ways_in_two_voices(skill, monkeypatch):
    lang(monkeypatch, "da-DK")
    drill(skill, [("dog", "hund"), ("cat", "kat"), ("house", "hus")])
    text = said(skill)
    assert "Engelsk uge 50" in text and "3 ud af" not in text
    assert "6 ud af 6" in text
    english = [d["utterance"] for d in skill.spoken if d["lang"] == "en-US"]
    assert {"dog", "cat", "house"} <= {e.strip("?.!") for e in english}   # "Hvad betyder dog?" – dog in English
    assert all(any(c.isalnum() for c in d["utterance"]) for d in skill.spoken)   # never just "?"
    typed = [d for d in skill.spoken if d.get("answer_mode") == "either"]
    assert len(typed) == 3 and all(d["request_lang"] == "en-US" and d["expect_response"] for d in typed)
    spoken = [d for d in skill.spoken if d["expect_response"] and "answer_mode" not in d]
    assert len(spoken) == 3 and not any("request_lang" in d for d in spoken)


def test_words_that_tease_come_back_and_words_that_sit_are_known(skill, monkeypatch):
    lang(monkeypatch, "da-DK")
    first = {"n": 0}

    def answer(p):
        if p.data["target"] == "cat" and p.question == "to_native" and first["n"] < 2:
            first["n"] += 1
            return "hund"
        return right_answer(p)
    wl = drill(skill, [("dog", "hund"), ("cat", "kat")], answer=answer)
    text = said(skill)
    assert "drillede" in text and ("cat betyder kat" in text or "cat er kat på dansk" in text)
    learner = skill.progress.learner("Sofie")
    st = skill.progress.state(learner, "language", f"list:{wl['id']}")["levels"]
    assert st["to_native:cat"]["right"] == 0 and st["to_native:dog"]["streak"] == 1
    # a second drill: dog sits both ways now
    skill.handle_drill(Message("x", {"utterance": "gloseforhør"}))
    assert "mastered_at" in skill.progress.state(learner, "language", f"list:{wl['id']}")["levels"]["to_target:dog"]


def test_german_nearly_with_the_wrong_article(skill, monkeypatch):
    lang(monkeypatch, "da-DK")
    tries = {"n": 0}

    def answer(p):
        if p.question == "to_target" and tries["n"] == 0:
            tries["n"] += 1
            return "die Hund"
        return right_answer(p)
    drill(skill, [("der Hund", "hund")], target="de-DE", answer=answer)
    text = said(skill)
    assert "kendeord" in text
    assert any(d["lang"] == "de-DE" and "der Hund" in d["utterance"] for d in skill.spoken)


def test_an_english_teacher_with_german_words(skill, monkeypatch):
    lang(monkeypatch, "en-US")
    drill(skill, [("die Katze", "cat")], target="de-DE")
    text = said(skill)
    assert "What does" in text or "what does" in text or "in English" in text
    assert any(d["lang"] == "de-DE" for d in skill.spoken)


def test_a_command_word_can_be_the_answer(skill, monkeypatch):
    lang(monkeypatch, "da-DK")
    drill(skill, [("stop", "stop"), ("no", "nej")], answer=lambda p: str(p.answer))
    assert "4 ud af 4" in said(skill)


def test_pronounce_and_spell(skill, monkeypatch):
    lang(monkeypatch, "da-DK")
    skill.handle_pronounce(Message("x", {"utterance": "hvordan udtales squirrel på engelsk",
                                         "word": "squirrel på engelsk"}))
    assert any(d["utterance"].startswith("squirrel") and d["lang"] == "en-US" for d in skill.spoken)
    skill.spoken.clear()
    skill.handle_spell(Message("x", {"utterance": "hvordan staves rytme", "word": "rytme"}))
    assert "æf" not in said(skill) and "ær, y, te, æm, e" in said(skill)
    skill.spoken.clear()
    skill.handle_spell(Message("x", {"utterance": "hvordan staver man squirrel på engelsk",
                                     "word": "squirrel på engelsk"}))
    english = " ".join(d["utterance"] for d in skill.spoken if d["lang"] == "en-US")
    assert "ess, cue, you, eye, ar, ar, ee, el" in english


def test_read_the_list(skill, monkeypatch):
    lang(monkeypatch, "da-DK")
    wl = skill.lists.new("Tysk uge 12", "de-DE", "da-DK")
    skill.lists.add(wl, "die Katze", "kat")
    skill.handle_read_list(Message("x", {}))
    assert "Tysk uge 12" in said(skill) and "1 ord" in said(skill)
    assert any(d["lang"] == "de-DE" and d["utterance"].startswith("die Katze") for d in skill.spoken)


def test_every_text_in_every_language():
    """Every language has every intent, dialog and word of English, with the
    the same {fields}; only a target language's own facts (articles, letters) may be missing."""
    import os
    import re
    from os.path import dirname, join
    import ovos_skill_language_teacher as pkg
    root = join(dirname(pkg.__file__), "locale")
    own = {"articles.voc", "letters.value", "genders.value"}
    en = set(os.listdir(join(root, "en-US"))) - own

    def fields(lang, name):
        return set(re.findall(r"{(\w+)}", open(join(root, lang, name), encoding="utf-8").read().lower()))
    for lang in os.listdir(root):
        have = set(os.listdir(join(root, lang)))
        assert en <= have, (lang, en - have)
        for name in en:
            if name.endswith(".intent"):
                assert fields(lang, name) == fields("en-US", name), (lang, name)
            if name.endswith(".dialog"):                  # no field the teacher doesn't fill
                assert fields(lang, name) <= fields("en-US", name), (lang, name)
    assert alternatives("hund / vovse") == ["hund", "vovse"]


def test_the_course_shows_new_words_then_tests_them(skill, monkeypatch):
    lang(monkeypatch, "da-DK")
    skill.progress.add("Sofie", "g2")
    skill.wait_for_answer = lambda: right_answer(skill._session.last_problem)
    skill.handle_course(Message("x", {"utterance": "lær mig engelsk", "language": "engelsk"}))
    text = said(skill)
    assert "farver" in text and "nye ord" in text
    assert any(d["lang"] == "en-US" and d["utterance"].startswith("red") for d in skill.spoken)
    assert "Skriv det, du hører" in text or "Hvordan staves" in text           # dictation
    # the next times: the rest of the colours, then on to the animals
    later = []
    for _ in range(4):
        skill.spoken.clear()
        skill.handle_course(Message("x", {"utterance": "lær mig engelsk", "language": "engelsk"}))
        later.append(said(skill))
    assert any("om dyr" in t for t in later)
    # a module named, German as the target: with the article
    skill.spoken.clear()
    skill.handle_course(Message("x", {"utterance": "lær mig dyr på tysk", "language": "tysk"}))
    assert any(d["lang"] == "de-DE" and d["utterance"].startswith("der Hund") for d in skill.spoken)
    learner = skill.progress.learner("Sofie")
    colours = skill.course_module(skill.course["modules"][0], "en-US")
    assert skill.module_known(learner, colours)


def test_every_course_word_in_every_language():
    import os
    from os.path import dirname, join
    import ovos_skill_language_teacher as pkg
    from ovos_skill_language_teacher.course import load_course, read_words
    root = dirname(pkg.__file__)
    course = load_course(join(root, "course.yaml"))
    concepts = {c for m in course["modules"] for c in m["words"]}
    for lang in os.listdir(join(root, "locale")):
        words = read_words(join(root, "locale", lang, "course_basics.csv"))
        assert set(words) == concepts, (lang, concepts ^ set(words))
