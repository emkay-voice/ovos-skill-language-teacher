"""Words looked up offline: what a word is in another language, what it means,
and other words for it.

The words come from a data package with its own licence – by default
``ovos-teacher-data-wiktionary`` (CC BY-SA, from Wiktionary) – found through
teacher-core's ``ovos.teacher.data`` entry point, never from this code. The
teacher works without it and says so.

The data is English Wiktionary's translation tables: every sense of an English
word with its translations. Words that share a sense mean the same, so a
sense ties every language together at once ("egern", "squirrel" and
"Eichhörnchen"), and two words of one language in the same sense are other
words for the same thing ("hund", "vovse")::

    senses.tsv.gz   id, part of speech, how many languages have it, English gloss
    <lang>.tsv.gz   word, sense id, gender (m, f, n, c or empty), the usual word first

Nothing is sent anywhere: Emkay leaves OVOS' translation plugins out because
they send what is said out of the house.
"""
import gzip
import os
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Tuple

DATA_NAME = "wiktionary"


def short(lang: str) -> str:
    return (lang or "").split("-")[0].lower()


def _key(word: str) -> str:
    return " ".join((word or "").casefold().split())


class Dictionary:
    """Lazily loads one language at a time; a language is ~1–3 MB in memory."""

    def __init__(self, path: Optional[str] = None):
        if path is None:
            try:
                from ovos_teacher_core.data import get
                found = get(DATA_NAME)
            except Exception:  # noqa: BLE001
                found = None
            path = found["path"] if found else None
        self.path = path
        self._words: Dict[str, Dict[str, List[Tuple[str, int, str]]]] = {}
        self._by_sense: Dict[str, Dict[int, List[Tuple[str, str]]]] = {}
        self._glosses: Optional[Dict[int, Tuple[str, int, str]]] = None

    @property
    def available(self) -> bool:
        return bool(self.path) and os.path.isfile(os.path.join(self.path, "senses.tsv.gz"))

    def has(self, lang: str) -> bool:
        return self.available and os.path.isfile(os.path.join(self.path, f"{short(lang)}.tsv.gz"))

    # ---- loading -------------------------------------------------------------
    def _load(self, lang: str):
        lang = short(lang)
        if lang in self._words:
            return
        words, senses = defaultdict(list), defaultdict(list)
        path = os.path.join(self.path or "", f"{lang}.tsv.gz")
        if os.path.isfile(path):
            with gzip.open(path, "rt", encoding="utf-8") as f:
                for line in f:
                    word, sid, gender = (line.rstrip("\n").split("\t") + ["", "", ""])[:3]
                    words[_key(word)].append((word, int(sid), gender))
                    senses[int(sid)].append((word, gender))
        self._words[lang], self._by_sense[lang] = words, senses

    def _sense(self, sid: int) -> Tuple[str, int, str]:
        """(part of speech, how many languages have it, English gloss)."""
        if self._glosses is None:
            self._glosses = {}
            with gzip.open(os.path.join(self.path, "senses.tsv.gz"), "rt", encoding="utf-8") as f:
                for line in f:
                    parts = line.rstrip("\n").split("\t")
                    if len(parts) == 4 and parts[0].isdigit() and parts[2].isdigit():
                        self._glosses[int(parts[0])] = (parts[1], int(parts[2]), parts[3])
        return self._glosses.get(sid, ("", 0, ""))

    def gloss(self, sid: int) -> str:
        return self._sense(sid)[2]

    # ---- looking up --------------------------------------------------------------
    def senses(self, word: str, lang: str) -> List[Tuple[int, str]]:
        """[(sense id, gender)] of a word in a language."""
        if not self.has(lang):
            return []
        self._load(lang)
        return [(sid, g) for _w, sid, g in self._words[short(lang)].get(_key(word), [])]

    def knows(self, word: str, lang: str) -> bool:
        return bool(self.senses(word, lang))

    def translate(self, word: str, from_lang: str, to_lang: str, limit: int = 3) -> List[Tuple[str, str]]:
        """[(word, gender)] in ``to_lang``, the usual word first: a word in an
        everyday sense (one most languages have) ranks above one in a rare
        sense ("hund" is a dog before it is a hound), then a word in more of the
        senses, then the word Wiktionary lists first."""
        found = self.senses(word, from_lang)
        if not found or not self.has(to_lang):
            return []
        self._load(to_lang)
        theirs = self._by_sense[short(to_lang)]
        best, count, place, gender = {}, Counter(), {}, {}
        for sid, _g in found:
            common = self._sense(sid)[1]
            for pos, (w, g) in enumerate(theirs.get(sid, [])):
                if _key(w) == _key(word) and short(from_lang) == short(to_lang):
                    continue                    # other words for it: not the word itself
                count[w] += 1
                if common > best.get(w, -1) or (common == best[w] and pos < place[w]):
                    best[w], place[w] = common, pos
                gender.setdefault(w, g)
        ranked = sorted(count, key=lambda w: (-best[w], -count[w], place[w], len(w)))
        # the others only from senses nearly as everyday as the first's: "kat" is
        # "cat", and "khat" (a plant) is no other way of saying it
        top = best[ranked[0]] if ranked else 0
        ranked = [w for w in ranked if best[w] >= top * 0.8]
        return [(w, gender[w]) for w in ranked[:limit]]

    def synonyms(self, word: str, lang: str, limit: int = 5) -> List[str]:
        """Other words for the same thing in the same language."""
        return [w for w, _g in self.translate(word, lang, lang, limit)]

    def meaning(self, word: str, lang: str) -> Optional[str]:
        """The English gloss of the word's first sense ("being everywhere")."""
        found = sorted(self.senses(word, lang), key=lambda f: -self._sense(f[0])[1])
        return (self.gloss(found[0][0]) or None) if found else None
