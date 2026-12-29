"""The language teacher: a word list heard ("ugens gloser"), pronunciation and spelling.

Built on ovos-teacher-core, which does the teaching – asking, hints, "nearly",
learners, reviews after 1, 3, 7 and 21 days, the board on the screen. This
skill brings the languages: two of them at once. The *teacher's* language is
the one the assistant already speaks; the *target* language is the one being
learnt. Nothing is tied to Danish and English – a list knows its two
languages, and the little facts about a language (its articles, the names of
its letters) live in ``locale/``.
"""
import re
from datetime import date
from os.path import dirname, join
from typing import Optional

from ovos_teacher_core.engine import CHOICE, TEXT, _norm
from ovos_teacher_core.skill import TeacherSkill
from ovos_teacher_core.speech import AnswerReader, find_file, in_lang, lang_dir
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements

from .course import CourseLesson, course_list, load_course, module_named, next_module, read_words
from .drill import Drill, ReadList, engine_key, same_answer
from .pictures import Pictures, board_svg
from .sentences import Sentences
from .engines import all_engines
from .lookup import LookupMixin
from .panel import PanelMixin
from .engines.vocabulary import SPEECH, TYPED, Said, VocabularyEngine, alternatives, fold
from .wordlists import WordLists

#: the languages that can be learnt – every Emkay language – by their short
#: code: the teacher's locale has lang_<code>.voc (how the language is named)
#: and lang_<code>.dialog (its name). A list can be in any language there is a
#: voice for, since the words come from the user
TARGETS = {"ca": "ca-ES", "da": "da-DK", "de": "de-DE", "en": "en-US", "es": "es-ES", "eu": "eu-ES",
           "fr": "fr-FR", "gl": "gl-ES", "it": "it-IT", "nb": "nb-NO", "nl": "nl-NL", "pt": "pt-PT",
           "sv": "sv-SE"}

LANGUAGE_INTENTS = ("drill", "new_list", "add_word", "read_list", "use_list", "pronounce", "spell", "translate",
                    "course")


def same_lang(a: str, b: str) -> bool:
    return (a or "").split("-")[0].lower() == (b or "").split("-")[0].lower()


class WordReader(AnswerReader):
    """An answer that is exactly one of the right words is an answer, even
    when it is also a command word ("stop", "no" and "next" are English words)."""

    def read(self, utterance, problem=None):
        if same_answer(problem, utterance):
            if problem.kind == CHOICE:
                h = _norm(utterance, TEXT)
                return "answer", next(c for c in problem.choices if _norm(c, TEXT) == h)
            return "answer", utterance
        return super().read(utterance, problem)


class LanguageTeacherSkill(LookupMixin, PanelMixin, TeacherSkill):
    teacher_id = "language"
    TARGETS = TARGETS
    TARGETS_ALL = list(TARGETS.values())

    @classproperty
    def runtime_requirements(self):
        # everything happens on the device: no network needed at any time
        return RuntimeRequirements(
            internet_before_load=False, network_before_load=False,
            requires_internet=False, requires_network=False,
            no_internet_fallback=True, no_network_fallback=True)

    @property
    def curriculum_dir(self):
        return join(dirname(__file__), "curriculum")

    def make_engines(self):
        return all_engines()

    def initialize(self):
        super().initialize()
        self.lists = WordLists(self.settings.get("lists_file") or None)
        for name in LANGUAGE_INTENTS:
            self.register_intent_file(f"{name}.intent", getattr(self, f"handle_{name}"))
        self.register_panel()

    # ---- two languages in one sentence ---------------------------------------
    def say_value(self, value, field, lang):
        # a word in the target language is said with that language's voice
        if isinstance(value, Said) and not same_lang(value.lang, lang):
            return in_lang(str(value), value.lang)
        return None

    def write_value(self, value, field, lang):
        return str(value) if isinstance(value, Said) else None

    # ---- answers -----------------------------------------------------------
    def _teacher(self, lang=None):
        t = super()._teacher(lang)
        t.reader = WordReader(t.reader.lang, self.parse_answer, [join(self.res_dir, "locale")])
        return t

    def parse_answer(self, utterance, problem, lang):
        text = (utterance or "").strip()
        if not text:
            return None
        if problem is not None and problem.kind == CHOICE:
            said = f" {fold(_norm(text, TEXT))} "
            for c in problem.choices:
                if f" {fold(_norm(c, TEXT))} " in said:
                    return c
            for i, name in enumerate(("first", "second")):
                if self._match(text, f"choice_{name}") and i < len(problem.choices):
                    return problem.choices[i]
            return None
        return text

    def _match(self, text: str, voc: str, lang: Optional[str] = None) -> bool:
        said = f" {_norm(text, TEXT)} "
        return any(f" {_norm(p, TEXT)} " in said for p in (self.voc_list(voc, lang=lang or self.lang) or []))

    # ---- languages -----------------------------------------------------------
    def lang_in(self, utterance: str) -> Optional[str]:
        """The target language named: "på engelsk", "German"."""
        for short, code in TARGETS.items():
            if self._match(utterance or "", f"lang_{short}"):
                return code
        return None

    def without_lang(self, text: str) -> str:
        """ "squirrel på engelsk" -> "squirrel"."""
        out = f" {text} "
        for short in TARGETS:
            for phrase in sorted(self.voc_list(f"lang_{short}", lang=self.lang) or [], key=len, reverse=True):
                out = re.sub(rf"\s{re.escape(phrase)}\s", " ", out, flags=re.I)
        return out.strip(" ?.!")

    def lang_name(self, code: str) -> str:
        key = f"lang_{code.split('-')[0].lower()}"
        r = self._teacher().renderer
        return r.line(key) if r.has(key) else code

    def lang_data(self, name: str, lang: str) -> list:
        """A target language's own little facts – ``articles.voc``, ``letters.value`` –
        from ``locale/<lang>/``, whatever language the teacher speaks."""
        d = lang_dir(join(self.res_dir, "locale"), lang)
        path = find_file(d, name) if d else None
        if not path:
            return []
        with open(path, encoding="utf-8") as f:
            return [ln.rstrip("\n") for ln in f if ln.strip() and not ln.lstrip().startswith("#")]

    def engine_for_list(self, wl: dict) -> VocabularyEngine:
        return VocabularyEngine(wl["words"], wl["target"], wl["native"],
                                [a.strip() for a in self.lang_data("articles.voc", wl["target"])])

    # ---- the drill -------------------------------------------------------------
    def _learner_key(self):
        learner = self.progress.learner()
        return learner["name"] if learner else None

    def forget_learner(self, name: str):
        """Taken off the house's list (ovos-teacher-core, docs/who.md)."""
        self.lists.forget(name)

    def _list_named(self, message) -> Optional[dict]:
        name = message.data.get("list") or ""
        return (self.lists.find(name) if name else None) or self.lists.current(self._learner_key())

    def handle_drill(self, message):
        wl = self._list_named(message)
        if not wl:
            self._say("no_list")
            return
        if not wl["words"]:
            self._say("list_empty", {"list": wl["name"]})
            return
        self._drill_list(wl)

    def _drill_list(self, wl: dict):
        learner = self._learner()
        if not learner:
            return
        self.lists.use(wl, learner["name"])
        self.lists.save()
        self.run(Drill(self._teacher(), learner, wl, self.engine_for_list(wl), self.lang_name(wl["target"]),
                       typed=self.settings.get("typed_answers", True),
                       max_words=int(self.settings.get("max_words", 20)),
                       spoken=self.settings.get("spoken_answers", True)))

    def handle_read_list(self, message):
        wl = self._list_named(message)
        if not wl:
            self._say("no_list")
            return
        if not wl["words"]:
            self._say("list_empty", {"list": wl["name"]})
            return
        self.run(ReadList(self._teacher(), wl, self.lang_name(wl["target"])))

    def handle_use_list(self, message):
        wl = self.lists.find(message.data.get("list") or "")
        if not wl:
            self._say("list_unknown", {"lists": self._teacher().renderer.join([w["name"] for w in self.lists.all()])})
            return
        self.lists.use(wl, self._learner_key())
        self.lists.save()
        self._say("list_using", {"list": wl["name"], "count": len(wl["words"])})

    # ---- the course ----------------------------------------------------------------
    @property
    def course(self) -> dict:
        if getattr(self, "_course", None) is None:
            self._course = load_course(join(dirname(__file__), "course.yaml"))
        return self._course

    @property
    def sentences(self) -> Sentences:
        if getattr(self, "_sentences", None) is None:
            self._sentences = Sentences(self.settings.get("sentences_path") or None)
        return self._sentences

    @property
    def pictures(self) -> Pictures:
        if getattr(self, "_pictures", None) is None:
            self._pictures = Pictures(self.settings.get("pictures_path") or None)
        return self._pictures

    def draw_board(self, board: dict) -> str:
        """A word's picture, when there is one, big above the word."""
        picture = (board.get("drawing") or {}).get("picture")
        return board_svg(board, picture) if picture else super().draw_board(board)

    def course_words(self, lang: str) -> dict:
        d = lang_dir(join(self.res_dir, "locale"), lang)
        path = find_file(d, f"course_{self.course['id']}.csv") if d else None
        return read_words(path) if path else {}

    def course_module(self, module: dict, target: str) -> dict:
        """A module of the course as a word list, for a target language."""
        r = self._teacher().renderer
        key = f"module_{module['id']}"
        return course_list(self.course, module, target, self.lang, self.course_words(target),
                           self.course_words(self.lang), self.with_article, r.line(key) if r.has(key) else module["id"])

    def module_known(self, learner: dict, wl: dict) -> bool:
        """Every word sits: understood, and written (or picked) in the target language."""
        st = learner.get("teachers", {}).get(self.teacher_id, {}).get(engine_key(wl)) or {}
        levels = st.get("levels", {})

        def sits(w, d):
            return "mastered_at" in levels.get(f"{d}:{alternatives(w['target'])[0]}", {})
        return bool(wl["words"]) and all(
            sits(w, "to_native") and (sits(w, "to_target") or sits(w, "to_target_choice")) for w in wl["words"])

    def handle_course(self, message):
        """ "Lær mig engelsk", "lær mig dyr på tysk": the next module the learner
        doesn't know yet, or the one named."""
        utterance = message.data.get("utterance", "")
        target = self.lang_in(message.data.get("language") or utterance) or self._default_target()
        if same_lang(target, self.lang):
            target = self._ask_lang()
            if not target:
                return
        learner = self._learner()
        if not learner:
            return
        named = module_named(self.course, utterance, lambda name: self.voc_list(name, lang=self.lang))
        module = named or next_module(self.course, lambda m: self.module_known(learner, self.course_module(m, target)))
        if module is None:
            self._say("course_done", {"language": self.lang_name(target), "name": learner["name"]})
            return
        wl = self.course_module(module, target)
        for w in wl["words"]:                        # an example sentence each, when the data is there
            example = self.sentences.example(w["word"], target, self.lang)
            if example:
                w["example"] = example
            picture = self.pictures.svg(self.course.get("pictures", {}).get(w["concept"], ""))
            if picture:                              # and its picture, to say what it is
                w["picture"] = picture
        if not wl["words"]:
            self._say("language_unknown", {"languages": self.lang_name(target)})
            return
        typed = self.settings.get("typed_answers", True)
        directions = ["to_native", "picture", "dictation", "gap", "to_target", "order"] if typed \
            else ["to_native", "picture", "gap", "to_target_choice"]
        self.run(CourseLesson(self._teacher(), learner, wl, self.engine_for_list(wl), self.lang_name(target),
                              typed=typed, directions=directions, module_name=wl["name"],
                              max_words=int(self.settings.get("max_words", 20)),
                              spoken=self.settings.get("spoken_answers", True)))

    # ---- making a list -----------------------------------------------------------
    def handle_new_list(self, message):
        utterance = message.data.get("utterance", "")
        target = self.lang_in(message.data.get("language") or utterance) or self._ask_lang()
        if not target:
            return
        r = self._teacher().renderer
        week = date.today().isocalendar()[1]
        name = (message.data.get("name") or "").strip() or \
            r.line("list_default_name", {"language": self.lang_name(target), "week": week})
        name = name[:1].upper() + name[1:]
        wl = self.lists.new(name, target, self.lang, self._learner_key())
        self.lists.save()
        self._say("list_created", {"list": wl["name"], "language": self.lang_name(target)})
        self._add_words(wl, first=True)

    def _ask_lang(self) -> Optional[str]:
        said = self.get_response(self._teacher().renderer.line("ask_language"))
        lang = self.lang_in(said or "")
        if said and not lang:
            self._say("language_unknown", {"languages": self._teacher().renderer.join(
                [self.lang_name(c) for c in TARGETS.values() if not same_lang(c, self.lang)])})
        return lang

    def handle_add_word(self, message):
        wl = self.lists.current(self._learner_key())
        if not wl or not same_lang(wl["native"], self.lang):
            target = self.lang_in(message.data.get("utterance", "")) or self._ask_lang()
            if not target:
                return
            r = self._teacher().renderer
            name = r.line("list_default_name", {"language": self.lang_name(target),
                                                "week": date.today().isocalendar()[1]})
            wl = self.lists.new(name[:1].upper() + name[1:], target, self.lang, self._learner_key())
            self._say("list_created", {"list": wl["name"], "language": self.lang_name(target)})
        pair = self.split_pair(message.data.get("word") or "")
        if pair and pair[1]:
            self._added(wl, *pair)
            return
        self._add_words(wl, first=True, given=pair[0] if pair else None)

    def split_pair(self, said: str):
        """ "dog, hund", "dog = hund", "dog betyder hund" -> ("dog", "hund");
        "dog" -> ("dog", None)."""
        said = (said or "").strip(" .?!")
        if not said:
            return None
        m = re.match(r"(.+?)\s*(?:,|=|:|\s-\s|–|→)\s*(.+)", said)
        if m:
            return m.group(1).strip(), m.group(2).strip()
        for phrase in sorted(self.voc_list("means", lang=self.lang) or [], key=len, reverse=True):
            m = re.match(rf"(.+?)\s+{re.escape(phrase)}\s+(.+)", said, flags=re.I)
            if m:
                return m.group(1).strip(), m.group(2).strip()
        return said, None

    def _added(self, wl, target, native):
        self.lists.add(wl, target, native)
        self.lists.save()
        self._show_list(wl)
        self._say("word_added", {"target": Said(target, wl["target"]), "native": native,
                                 "count": len(wl["words"])})

    def _add_words(self, wl: dict, first: bool = False, given: Optional[str] = None):
        """Word after word: the target word typed (or said), then its meaning
        said, until "færdig" or quiet."""
        r = self._teacher().renderer
        language = self.lang_name(wl["target"])
        added = 0
        self._show_list(wl)
        for n in range(100):
            if given:
                target, given = given, None
            else:
                key = "word_ask_first" if first and n == 0 else "word_ask_next"
                target = self.ask(r.line(key, {"language": language}), answer_lang=wl["target"],
                                  answer_mode=TYPED)
            if not target or self._match(target, "done") or self._match(target, "stop"):
                break
            pair = self.split_pair(target)
            target, native = pair if pair else (target, None)
            if not native:
                native = self.ask(r.line("word_ask_native", {"word": Said(target, wl["target"])}),
                                  answer_lang=wl["native"], answer_mode=SPEECH)
                if not native or self._match(native, "stop"):
                    break
            self.lists.add(wl, target, native)
            self.lists.save()
            added += 1
            self._show_list(wl)
        self._say("list_done", {"list": wl["name"], "count": len(wl["words"]), "added": added})

    def _show_list(self, wl):
        lines = [f'{alternatives(w["target"])[0]} = {alternatives(w["native"])[0]}' for w in wl["words"]]
        self._board_shown = False
        self.show_board({"title": wl["name"], "lines": lines[-6:], "asking": False,
                         "current": lines[-1] if lines else ""})

    # ---- answers in everyday use: how a word is said, and spelt --------------------
    def handle_pronounce(self, message):
        """ "Hvordan udtales squirrel?" – said with the target language's voice,
        then slowly if the learner wants."""
        word = self.without_lang(message.data.get("word") or "")
        if not word:
            return
        lang = self.lang_in(message.data.get("utterance", "")) or self._default_target()
        said = Said(word, lang)
        self._show_word(word, lang)
        self._say("pronounce", {"word": said, "language": self.lang_name(lang)})
        if self.ask_yesno(self._teacher().renderer.line("pronounce_slow_offer")) == "yes":
            self.say(f'<speak><prosody rate="x-slow">{word}</prosody></speak>', lang=lang)
            self.say(word, lang=lang)
        if self.gui is not None:
            self.gui.release()

    def handle_spell(self, message):
        """ "Hvordan staves rytme?" – letter by letter, with the letters' names
        in the word's own language."""
        word = self.without_lang(message.data.get("word") or "")
        if not word:
            return
        lang = self.lang_in(message.data.get("utterance", "")) or self.lang
        names = {}
        for line in self.lang_data("letters.value", lang):
            if "," in line:
                k, v = line.split(",", 1)
                names[k.strip().lower()] = v.strip()
        letters = [names.get(c.lower(), c.lower()) for c in word if not c.isspace()]
        self._show_word(word, lang, spelled=True)
        spelled = Said(", ".join(letters), lang)
        self._say("spell", {"word": Said(word, lang), "letters": spelled})
        if self.gui is not None:
            self.gui.release()

    def _default_target(self) -> str:
        wl = self.lists.current(self._learner_key())
        return wl["target"] if wl else TARGETS["en"]

    def _show_word(self, word, lang, spelled=False):
        lines = [" ".join(c.upper() for c in word if not c.isspace())] if spelled else []
        self._board_shown = False
        self.show_board({"title": word, "lines": lines, "asking": False, "current": lines[-1] if lines else ""})
