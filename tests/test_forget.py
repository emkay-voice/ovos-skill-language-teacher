"""Somebody is forgotten: which list they were on goes, the lists stay."""
import json

from ovos_skill_language_teacher.wordlists import WordLists


def test_only_what_is_hers(tmp_path):
    path = tmp_path / "wordlists.json"
    path.write_text(json.dumps({"lists": {"l1": {"id": "l1", "name": "Week 50", "words": []}},
                                "current": {"emma": "l1", "emil": "l1", "": "l1"}}))
    WordLists(str(path)).forget(" Emma ")
    got = json.loads(path.read_text())
    assert got["current"] == {"emil": "l1", "": "l1"} and "l1" in got["lists"]
