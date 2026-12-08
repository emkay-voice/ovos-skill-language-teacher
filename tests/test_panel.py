"""The control-panel page: lists written on the page, used, renamed, tested,
downloaded and deleted, and the learners with how far they have come."""
import base64
import json
from os.path import dirname, join

import pytest
from ovos_bus_client.message import Message

from test_skill import drill, lang, skill  # noqa: F401 – the fixture

BUS = "ovos.teacher.language."


def ask(skill, name, data=None):
    got = []
    skill.bus.once(BUS + name + ".response", lambda m: got.append(m.data))
    skill.bus.emit(Message(BUS + name, data or {}))
    assert got, f"no answer to {name}"
    return got[0]


def test_a_list_written_on_the_page(skill, monkeypatch):
    lang(monkeypatch, "da-DK")
    assert ask(skill, "list.new", {"name": "", "target": "de-DE",
                                   "words": ["der Hund = hund", "die Katze, kat", "", "l'arbre = træ / et træ"]}) == {}
    wl = skill.lists.current()
    assert wl["name"].startswith("Tysk uge") and wl["target"] == "de-DE" and wl["native"] == "da-DK"
    assert [w["target"] for w in wl["words"]] == ["der Hund", "die Katze", "l'arbre"]
    form = ask(skill, "list.read")
    assert form["target"] == "de-DE" and form["words"][1] == "die Katze = kat"
    # changed: a word out, a word in, a new name
    assert ask(skill, "list.save", {"name": "Tysk uge 12", "target": "de-DE",
                                    "words": ["der Hund = hund", "das Haus = hus"]}) == {}
    wl = skill.lists.current()
    assert wl["name"] == "Tysk uge 12" and [w["native"] for w in wl["words"]] == ["hund", "hus"]
    assert ask(skill, "list.save", {"words": ["das Haus"]}) == {"error": "language.err.pair"}


def test_lists_used_renamed_downloaded_and_deleted(skill, monkeypatch):
    lang(monkeypatch, "da-DK")
    ask(skill, "list.new", {"name": "Engelsk uge 50", "target": "en-US", "words": ["dog = hund", "cat = kat"]})
    ask(skill, "list.new", {"name": "Tysk uge 12", "target": "de-DE", "words": ["der Hund = hund"]})
    rows = ask(skill, "lists")["items"]
    assert [r["name"] for r in rows] == ["Tysk uge 12", "Engelsk uge 50"]
    assert rows[0]["current"] and not rows[1]["current"]
    assert rows[1]["languages"] == "engelsk → dansk" and rows[1]["words"] == "dog, cat"
    english = rows[1]["id"]
    assert ask(skill, "lists.use", {"id": english}) == {}
    assert skill.lists.current()["name"] == "Engelsk uge 50"
    ask(skill, "lists.rename", {"id": english, "name": "Engelsk – dyr"})
    csv = ask(skill, "lists.export", {"id": english})
    assert csv["file"] == "Engelsk – dyr"
    assert base64.b64decode(csv["csv"]).decode().splitlines() == ["en-US,da-DK", "dog,hund", "cat,kat"]
    assert ask(skill, "lists.delete", {"id": english}) == {}
    assert [r["name"] for r in ask(skill, "lists")["items"]] == ["Tysk uge 12"]
    assert ask(skill, "lists.use", {"id": english}) == {"error": "language.err.gone"}


def test_learners_and_how_far_they_have_come(skill, monkeypatch):
    lang(monkeypatch, "da-DK")
    drill(skill, [("dog", "hund"), ("cat", "kat")])
    skill.handle_drill(Message("x", {}))           # twice right first time: the words sit
    rows = ask(skill, "learners")["items"]
    assert rows[0]["name"] == "Sofie" and rows[0]["lists"] == "Engelsk uge 50: 2 af 2 sidder"


def test_the_page_and_its_texts():
    import ovos_skill_language_teacher as pkg
    root = dirname(pkg.__file__)
    page = json.load(open(join(root, "controlpanel.json"), encoding="utf-8"))
    labels = set()

    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k in ("title", "text", "meta", "empty", "heading", "label", "hint", "confirm", "done", "true",
                         "false") and isinstance(v, str) and v.startswith("language."):
                    labels.add(v)
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(page)
    assert all(m.startswith(page["bus"]) for m in json.dumps(page).split('"') if m.startswith("ovos."))
    for lang in ("da-DK", "en-US"):
        texts = json.load(open(join(root, "locale", lang, "controlpanel.json"), encoding="utf-8"))
        assert labels <= set(texts), labels - set(texts)
