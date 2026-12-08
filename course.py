"""Courses: everyday words for the little ones, theme by theme, in any language.

A course (``course.yaml``) is the same for every language: modules of words,
each word a concept id ("dog"). What a concept is in each language, and its
gender for the article, is in ``locale/<lang>/course_basics.csv`` – our own
words, so they translate like everything else. So one course is an English
course for a Danish child, a German course for an English child, and a Danish
course for anyone learning Danish – one course per target language without
writing it fourteen times.

A lesson takes the next module the learner doesn't know yet (or the one asked
for): first the new words are shown – said in the target language, with what
they mean, and an example sentence when the sentences data is there – then
they are tested like a word list: both ways, as dictation ("write what you
hear"), the word missing from a sentence, and a sentence's words mixed up. A word sits when it is right first time twice in a
row each way; the module is done when every word sits, and words come back
for review after 1, 3, 7 and 21 days, as everywhere in teacher-core.
"""
import os
from typing import Dict, Optional, Tuple

import yaml

from .drill import Drill
from .engines.vocabulary import Said, alternatives

DIRECTIONS = ["to_native", "picture", "dictation", "gap", "to_target", "order"]
NEW_AT_ONCE = 6          # words shown in one lesson; the rest of a module comes next time


def load_course(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def read_words(path: str) -> Dict[str, Tuple[str, str]]:
    """{concept: (word, gender)} from a language's course_<id>.csv."""
    out = {}
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                cid, word, gender = (line.split(",") + ["", ""])[:3]
                out[cid.strip()] = (word.strip(), gender.strip())
    return out


def course_list(course: dict, module: dict, target: str, native: str, target_words: dict, native_words: dict,
                with_article, name: str) -> dict:
    """A module as a word list: the drill's own format, with its own progress."""
    words = []
    for cid in module["words"]:
        if cid in target_words and cid in native_words:
            tw, tg = target_words[cid]
            words.append({"target": with_article(tw, tg, target), "native": native_words[cid][0], "concept": cid,
                          "word": tw})
    return {"id": f"course-{course['id']}-{module['id']}-{target.split('-')[0].lower()}",
            "name": name, "target": target, "native": native, "words": words, "course": True}


class CourseLesson(Drill):
    """A module of a course: the new words shown, then tested."""
    intro = "course_drill_intro"
    known_key = "course_module_done"

    def __init__(self, *args, module_name: str = "", **kwargs):
        kwargs.setdefault("directions", list(DIRECTIONS))
        super().__init__(*args, **kwargs)
        self.module_name = module_name
        new = [w for w in self.list["words"] if not self._state("to_native", w).get("tried")]
        # a lesson teaches a few new words at a time: those, and the known ones
        # that are due or not yet sitting
        self.new = new[:NEW_AT_ONCE]
        held_back = {id(w) for w in new[NEW_AT_ONCE:]}
        self.module_words = self.list["words"]
        self.list = {**self.list, "words": [w for w in self.list["words"] if id(w) not in held_back]}

    def all_known(self) -> bool:
        """The whole module, not only today's words."""
        return all(self.known(d, w) for d in self.directions for w in self.module_words)

    def begin(self):
        self.board.clear(self.module_name)
        if self.new:
            self.say("course_new", {"module": self.module_name, "language": self.language,
                                    "count": len(self.new), "name": self.learner.get("name", "")})
            for w in self.new:
                target = Said(alternatives(w["target"])[0], self.list["target"])
                self.board.clear(str(target), {"picture": w["picture"]} if w.get("picture") else None)
                self.say("course_show_word", {"target": target, "native": alternatives(w["native"])[0]})
                if w.get("example"):
                    sentence, meaning = w["example"]
                    self.say("course_example", {"sentence": Said(sentence, self.list["target"]), "meaning": meaning})
            self.board.clear(self.module_name)
        yield from ()


def next_module(course: dict, known) -> Optional[dict]:
    """The first module with a word that doesn't sit yet; ``known(module)`` says
    whether every word of a module sits."""
    for m in course["modules"]:
        if not known(m):
            return m
    return None


def module_named(course: dict, utterance: str, voc) -> Optional[dict]:
    """The module a learner names ("dyr", "colours"), by its module_<id>.voc."""
    said = f" {(utterance or '').lower()} "
    for m in course["modules"]:
        if any(f" {p.lower()} " in said for p in voc(f"module_{m['id']}") or []):
            return m
    return None

