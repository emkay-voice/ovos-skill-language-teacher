"""Answers in everyday use from the offline dictionary: "hvad hedder egern på
engelsk?", "hvad betyder ubiquitous?", "andre ord for glad" – each followed by
"skal jeg sætte det på din gloseliste?", which is what makes it a teacher and
not just a dictionary.

"Hvad hedder … på …" is a fixed intent. "Hvad betyder …" and "andre ord for …"
go through OVOS' common query (teacher-core's answer_question hook): the
teacher only answers there when the word is in its data, so a dictionary or
Wikipedia skill answers the rest.
"""
import re
from os.path import join
from typing import List, Optional, Tuple

from ovos_teacher_core.answer import Answer

from .dictionary import Dictionary, short
from .engines.vocabulary import Said, VocabularyEngine

CONF_MEANING = 0.85      # the word is in the data, and its meaning found in the teacher's language
CONF_GLOSS = 0.6         # only an English gloss: a dictionary skill may well say it better
CONF_SYNONYMS = 0.8


class LookupMixin:
    """For LanguageTeacherSkill: uses its lang_in, lang_name, lang_data, lists and TARGETS_ALL."""

    @property
    def dictionary(self) -> Dictionary:
        if getattr(self, "_dictionary", None) is None:
            self._dictionary = Dictionary(self.settings.get("dictionary_path") or None)
        return self._dictionary

    # ---- words with their article ---------------------------------------------
    def with_article(self, word: str, gender: str, lang: str) -> str:
        """ "Eichhörnchen", n -> "das Eichhörnchen": a language's own articles by
        gender, from locale/<lang>/genders.value ("m,der"; "elide,l'" before a vowel)."""
        table = {}
        for line in self.lang_data("genders.value", lang):
            if "," in line:
                k, v = line.split(",", 1)
                table[k.strip()] = v.strip()
        art = table.get(gender) or (table.get("m") if gender == "c" and "c" not in table else None)
        if not art:
            return word
        if table.get("elide") and re.match(r"[aeiouhàâéèêëîïôûùœ]", word, re.I):
            return table["elide"] + word
        return f"{art} {word}"

    # ---- which language is a word in? -----------------------------------------
    def word_langs(self, word: str, exclude: Optional[str] = None) -> List[str]:
        """The languages to look for a word in, the likeliest first: the
        learner's list, English, then the rest."""
        wl = self.lists.current(self._learner_key())
        order = ([wl["target"]] if wl else []) + ["en-US"] + list(self.TARGETS_ALL)
        out = []
        for lang in order:
            if short(lang) not in {short(x) for x in out} and short(lang) != short(exclude or ""):
                out.append(lang)
        return out

    def find(self, word: str, to_lang: str, from_langs: List[str], new_only: bool = False) -> Optional[Tuple[str, list]]:
        """(the word's language, [(word, gender)] in to_lang) – the first language
        it is found in. ``new_only``: a language that only gives the same word
        back is passed by ("allestedsnærværende" is Norwegian too)."""
        for lang in from_langs:
            # "l'école", "der Hund": the dictionary has the word without its article
            bare = VocabularyEngine(articles=[a.strip() for a in self.lang_data("articles.voc", lang)]).bare(word)
            for w in dict.fromkeys([word, bare]):
                found = [(t, g) for t, g in self.dictionary.translate(w, lang, to_lang)
                         if not new_only or t.casefold() != w.casefold()]
                if found:
                    return lang, found
        return None

    # ---- "hvad hedder egern på engelsk?" ---------------------------------------
    def word_answer(self, title: str, lines: list, conf: float, words: tuple = (), target=None) -> Answer:
        """A dictionary answer (teacher-core's Answer): the word big on the
        board with its picture beside it when there is one, and "shall I put it
        on your word list?" afterwards (then_add_word) – the same from an intent
        and from common query. ``target`` is (target, native, target_lang)."""
        picture = None
        if getattr(self, "pictures", None) is not None and self.pictures.available:
            # the pictures are named in English ("dog", "red apple")
            picture = next((self.pictures.svg(w) for w, lang in words
                            if short(lang) == "en" and self.pictures.svg(w)), None)
        a = Answer(title, conf=conf, drawing={"picture": picture} if picture else None)
        for line in lines:
            a.add(line)
        if target and short(target[2]) != short(self.lang):
            a.offer, a.then = "add_to_list_offer", "add_word"
            a.offer_data = {"target": target[0], "native": target[1], "target_lang": target[2]}
        return a

    def handle_translate(self, message):
        word = self.without_lang(message.data.get("word") or "")
        to_lang = self.lang_in(message.data.get("language") or message.data.get("utterance", ""))
        if not word or not to_lang:
            return
        if not self.dictionary.available:
            self._say("no_dictionary")
            return
        # "hvad hedder hund på engelsk": hund is the teacher's word; "hvad hedder
        # dog på dansk": dog is another language's
        langs = [self.lang] + self.word_langs(word, self.lang) if short(to_lang) != short(self.lang) \
            else self.word_langs(word, self.lang)
        found = self.find(word, to_lang, langs)
        if not found:
            self._say("translation_unknown", {"word": word, "language": self.lang_name(to_lang)})
            return
        from_lang, words = found
        r = self._teacher().renderer
        # the word in the language being learnt with its article ("das Eichhörnchen"),
        # as it goes on a list; the learner's own language as it is said
        first = words[0][0] if short(to_lang) == short(self.lang) else self.with_article(*words[0], to_lang)
        lines = [r.pair("translation", {"word": Said(word, from_lang), "answer": Said(first, to_lang),
                                        "language": self.lang_name(to_lang)})]
        if len(words) > 1:
            lines.append(r.pair("translation_also", {"words": Said(", ".join(w for w, _g in words[1:]), to_lang)}))
        target, native = (first, word) if short(from_lang) == short(self.lang) else (word, words[0][0])
        target_lang = to_lang if short(from_lang) == short(self.lang) else from_lang
        self.say_answer(self.word_answer(f"{word} → {first}", lines, CONF_MEANING,
                                         ((word, from_lang), (words[0][0], to_lang)),
                                         (target, native, target_lang)))
        if self.gui is not None:
            self.gui.release()

    def then_add_word(self, data: dict):
        """Yes to "shall I put it on your word list?"."""
        d = data.get("offer_data") or {}
        if d.get("target") and d.get("target_lang"):
            self.add_to_list(d["target"], d.get("native") or "", d["target_lang"])

    def add_to_list(self, target: str, native: str, target_lang: str):
        """On the learner's list in that language – the one in use if it is, else
        their newest in it, else a new one."""
        learner = self._learner_key()
        wl = self.lists.current(learner)
        if not wl or short(wl["target"]) != short(target_lang) or short(wl["native"]) != short(self.lang):
            same = [x for x in self.lists.all()
                    if short(x["target"]) == short(target_lang) and short(x["native"]) == short(self.lang)]
            wl = same[-1] if same else None
        if wl is None:
            r = self._teacher().renderer
            from datetime import date
            name = r.line("list_default_name", {"language": self.lang_name(target_lang),
                                                "week": date.today().isocalendar()[1]})
            wl = self.lists.new(name[:1].upper() + name[1:], target_lang, self.lang, learner)
        self.lists.use(wl, learner)
        self.lists.add(wl, target, native)
        self.lists.save()
        self._say("added_to_list", {"target": Said(target, target_lang), "list": wl["name"],
                                    "count": len(wl["words"])})

    # ---- common query: "hvad betyder …", "andre ord for …" -----------------------
    def _template_word(self, utterance: str, name: str) -> Optional[str]:
        """The {word} in an utterance that fits one of locale/<lang>/<name>.template."""
        from ovos_teacher_core.speech import find_file, lang_dir
        d = lang_dir(join(self.res_dir, "locale"), self.lang)
        path = find_file(d, f"{name}.template") if d else None
        if not path:
            return None
        text = " ".join((utterance or "").lower().strip(" ?.!").split())
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip().lower()
                if not line or line.startswith("#") or "{word}" not in line:
                    continue
                pre, post = line.split("{word}", 1)
                m = re.fullmatch(re.escape(pre.strip()) + r"\s*(.+?)\s*" + re.escape(post.strip()), text)
                if m and len(m.group(1).split()) <= 3:
                    return m.group(1)
        return None

    def answer_question(self, utterance: str) -> Optional[Answer]:
        if not self.dictionary.available:
            return None
        r = self._teacher().renderer
        word = self._template_word(utterance, "meaning")
        if word:
            word = self.without_lang(word)
            found = self.find(word, self.lang, self.word_langs(word, self.lang), new_only=True)
            if found:
                from_lang, words = found
                native = words[0][0]
                return self.word_answer(word, [r.pair("meaning", {"word": Said(word, from_lang), "answer": native})],
                                        CONF_MEANING, ((word, from_lang), (native, self.lang)),
                                        (word, native, from_lang))
            if short(self.lang) == "en":
                for lang in self.word_langs(word):
                    gloss = self.dictionary.meaning(word, lang)
                    if gloss:
                        return self.word_answer(word, [r.pair("meaning_gloss", {"word": Said(word, lang),
                                                                                "gloss": gloss})], CONF_GLOSS)
            return None
        word = self._template_word(utterance, "synonyms")
        if word:
            others = self.dictionary.synonyms(word, self.lang)
            if others:
                return self.word_answer(word, [r.pair("synonyms", {"word": word, "words": r.join(others)})],
                                        CONF_SYNONYMS)
        return None
