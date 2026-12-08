"""The glossary drill – "ugens gloser" heard, as parents hear them today.

First the words are said in the target language with the right voice, and the
answer is said in the learner's own language. Then the other way: the word in
the learner's language, and the answer typed (or picked from two, on a
device without a keyboard). A word that teases comes back at the end of the
round; a word that sits (right twice in a row, first time, both ways) comes
back less – after 1, 3, 7 and 21 days, as everything in teacher-core does.

Built on teacher-core's :class:`Session`, so "hint", "say it again", "I don't
know" and "stop" work as in every teacher, and every line is written on the
screen while it is said.
"""
import time
from typing import List, Optional

from ovos_teacher_core import adaptive
from ovos_teacher_core.engine import TEXT, _norm
from ovos_teacher_core.lesson import Session, Teacher

from .engines.vocabulary import EITHER, SPEECH, TYPED, Said, VocabularyEngine, alternatives

KNOWN_AFTER = 2          # right first time this many times in a row: the word sits
MAX_WORDS = 20           # words per direction in one drill


def engine_key(wl: dict) -> str:
    """Where a list's words are kept in the learner's progress."""
    return f"list:{wl['id']}"


class Drill(Session):
    intro = "drill_intro"           # what is said first
    known_key = "list_known"        # what is said when every word sits

    def __init__(self, teacher: Teacher, learner: dict, wordlist: dict, engine: VocabularyEngine,
                 language: str, typed: bool = True, directions: Optional[List[str]] = None,
                 max_words: int = MAX_WORDS, spoken: bool = True, seed: Optional[int] = None):
        super().__init__(teacher, seed)
        self.learner, self.list, self.engine = learner, wordlist, engine
        self.language = language                 # the target language's name, in the teacher's language
        self.directions = directions or ["to_native", "to_target" if typed else "to_target_choice"]
        self.max_words = max_words
        self.limits = {"gap": 3, "order": 2, "picture": 5}      # sentences take longer: a few of them a time
        self.spoken = spoken        # the other way round, the answer may also be said in the target language
        self.key = engine_key(wordlist)
        self.right = self.total = 0
        self.streak = 0
        # how the answer to the word asked now is wanted: said in the
        # learner's language, or typed in the target language
        self.answer_mode, self.answer_lang = SPEECH, wordlist["native"]

    # ---- which words -------------------------------------------------------
    def _state(self, direction, word) -> dict:
        st = self.t.progress.state(self.learner, self.t.id, self.key)
        return st["levels"].setdefault(f"{direction}:{alternatives(word['target'])[0]}", {"tried": 0, "right": 0})

    def known(self, direction, word) -> bool:
        return "mastered_at" in self._state(direction, word)

    def words_for(self, direction) -> List[dict]:
        """Words not known yet, and known words due for a review. If every word
        sits and none is due, all of them: the learner asked to be heard."""
        now = time.time()
        words = [w for w in self.list["words"]
                 if not self.known(direction, w) or adaptive.review_due(self._state(direction, w), now)]
        words = words or list(self.list["words"])
        if direction in ("gap", "order"):
            words = [w for w in words if w.get("example")]
        elif direction == "picture":
            words = [w for w in words if w.get("picture")]
        self.rng.shuffle(words)
        return words[:min(self.max_words, self.limits.get(direction, self.max_words))]

    def all_known(self) -> bool:
        return all(self.known(d, w) for d in self.directions for w in self.list["words"])

    def ask(self, line, problem=None, answer_lang=None, answer_mode=None):
        """Every question of the drill – the word, "try again", a hint's
        "what do you think?" – is answered the way the word asked wants it:
        typed in the target language (Emkay opens its keyboard), or said."""
        return (yield from super().ask(line, problem, answer_lang or self.answer_lang,
                                       answer_mode or self.answer_mode))

    # ---- the drill ---------------------------------------------------------
    def begin(self):
        """Before the drill: nothing here; a course shows its new words."""
        yield from ()

    def _run(self):
        name = self.learner.get("name", "")
        self.board.clear(self.list["name"])
        yield from self.begin()
        self.say(self.intro, {"list": self.list["name"], "count": len(self.list["words"]),
                              "name": name, "language": self.language})
        for n, direction in enumerate(self.directions):
            words = self.words_for(direction)
            if direction in ("gap", "order", "picture") and not words:
                continue                    # no sentences or pictures for these words: the round is skipped
            if n:
                self.board.clear(self.list["name"])
                self.say("drill_" + direction, {"language": self.language})
            again = []
            for word in words:
                result = yield from self.word(word, direction)
                if not adaptive.is_right(result):
                    again.append(word)
            if again:
                self.say("drill_again", {"count": len(again)})
                for word in again:
                    yield from self.word(word, direction, again=True)

    def word(self, word: dict, direction: str, again: bool = False):
        others = [w for w in self.list["words"] if w is not word]
        p = self.engine.problem_for({"word": word, "direction": direction,
                                     "other": self.rng.choice(others) if others else None,
                                     "flip": self.rng.random() < 0.5, "rng": self.rng})
        if p is None:                       # no sentence for it: nothing to ask
            return adaptive.RIGHT
        p.data["language"] = self.language
        self.display, self.last_problem = p.display, p
        self.board.clear(self.title(p), p.drawing)
        mode = p.data.get("mode", SPEECH)
        if mode == TYPED and self.spoken and not p.data.get("typed_only"):
            # typed, or said in the target language: the device hears that one
            # answer in it (request_lang) if it can, else the keyboard is there
            mode = EITHER
        self.answer_mode = mode
        self.answer_lang = self.list["native"] if mode == SPEECH else self.list["target"]
        result, mistake = yield from self.solve(self.engine, p, self.streak)
        if not again:
            self._record(direction, word, result, mistake)
        return result

    def _record(self, direction, word, result, mistake):
        t = self.t
        self.total += 1
        self.right += adaptive.is_right(result)
        self.streak = self.streak + 1 if result == adaptive.RIGHT else 0
        level = f"{direction}:{alternatives(word['target'])[0]}"
        t.progress.record(self.learner, t.id, self.key, level, result, mistake)
        lv = self._state(direction, word)
        lv["streak"] = lv.get("streak", 0) + 1 if result == adaptive.RIGHT else 0
        now = int(time.time())
        if "mastered_at" in lv:
            if result == adaptive.RIGHT:
                if adaptive.review_due(lv, now):
                    lv["reviews"] = lv.get("reviews", 0) + 1
                    lv["reviewed_at"] = now
            elif result == adaptive.WRONG:
                lv.pop("mastered_at", None)          # not known after all
                lv.pop("reviewed_at", None)
                lv["reviews"] = 0
        elif lv["streak"] >= KNOWN_AFTER:
            lv["mastered_at"], lv["reviews"] = now, 0

    def _finish(self, stopped=False):
        if self.done:
            return
        self.done = True
        st = self.t.progress.state(self.learner, self.t.id, self.key)
        st["level"] = st.get("level") or self.directions[0]
        self.t.progress.save()
        name = self.learner.get("name", "")
        self.answer_mode, self.answer_lang = SPEECH, self.list["native"]
        if stopped and not self.total:
            self.say("bye", {"name": name})
            return
        if self.total:
            self.say("summary", {"right": self.right, "total": self.total, "name": name})
        if self.total and self.all_known():
            self.say(self.known_key, {"list": self.list["name"], "name": name})
        self.say("bye", {"name": name})


class ReadList(Session):
    """The list read out, word by word, both languages, and written on the screen."""

    def __init__(self, teacher: Teacher, wordlist: dict, language: str, seed: Optional[int] = None):
        super().__init__(teacher, seed)
        self.list, self.language = wordlist, language
        self.listening = False

    def _run(self):
        self.board.clear(self.list["name"])
        self.say("list_read_intro", {"list": self.list["name"], "count": len(self.list["words"]),
                                     "language": self.language})
        for word in self.list["words"]:
            self.say("list_word", {"target": Said(alternatives(word["target"])[0], self.list["target"]),
                                   "native": alternatives(word["native"])[0]})
        yield from ()

    def _finish(self, stopped=False):
        self.done = True


def same_answer(problem, heard: str) -> bool:
    """Is what was heard exactly one of the problem's answers or options?
    Then it is the answer, even when it is a command word too – "stop" and
    "no" are English words, "ja" is German."""
    if problem is None or not heard:
        return False
    h = _norm(heard, TEXT)
    options = [problem.answer, *problem.accepted, *(problem.choices or [])]
    return any(h == _norm(o, TEXT) for o in options if isinstance(o, str))
