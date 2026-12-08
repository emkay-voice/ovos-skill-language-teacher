"""Example sentences, offline: "The dog is black." – "Hunden er sort."

They come from a data package with its own licence – by default
``ovos-teacher-data-tatoeba`` (sentences from Tatoeba, CC BY 2.0 FR) – found
through teacher-core's ``ovos.teacher.data`` entry point, never from this
code. Without it the course works as before, without examples.

A *set* is a sentence and its translations, so every sentence of a set says
the same thing in its language::

    sets.tsv.gz    set id, language, Tatoeba sentence id, sentence
    words.tsv.gz   language, word (lower case), set ids
"""
import gzip
import os
import re
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

DATA_NAME = "tatoeba"


def short(lang: str) -> str:
    return (lang or "").split("-")[0].lower()


def word_re(word: str):
    """The word, or it with a short ending ("dog" in "dogs") – as the data was built."""
    w = re.escape(word.lower())
    return re.compile(rf"(?<!\w){w}(?!\w)" if len(word) <= 3 else rf"(?<!\w){w}\w{{0,3}}(?!\w)", re.I)


class Sentences:
    def __init__(self, path: Optional[str] = None):
        if path is None:
            try:
                from ovos_teacher_core.data import get
                found = get(DATA_NAME)
            except Exception:  # noqa: BLE001
                found = None
            path = found["path"] if found else None
        self.path = path
        self._sets: Optional[Dict[int, Dict[str, str]]] = None
        self._words: Optional[Dict[Tuple[str, str], List[int]]] = None

    @property
    def available(self) -> bool:
        return bool(self.path) and os.path.isfile(os.path.join(self.path, "sets.tsv.gz"))

    def _load(self):
        if self._sets is not None:
            return
        self._sets, self._words = defaultdict(dict), {}
        with gzip.open(os.path.join(self.path, "sets.tsv.gz"), "rt", encoding="utf-8") as f:
            for line in f:
                sid, lang, _tid, text = (line.rstrip("\n").split("\t") + ["", "", ""])[:4]
                self._sets[int(sid)][lang] = text
        with gzip.open(os.path.join(self.path, "words.tsv.gz"), "rt", encoding="utf-8") as f:
            for line in f:
                lang, word, ids = (line.rstrip("\n").split("\t") + ["", ""])[:3]
                self._words[(lang, word)] = [int(i) for i in ids.split(",") if i]

    def example(self, word: str, target: str, native: str) -> Optional[Tuple[str, str]]:
        """(a sentence with the word in the target language, the same in the
        native one) – the first set that has both, or None."""
        if not self.available:
            return None
        self._load()
        for sid in self._words.get((short(target), (word or "").lower()), []):
            s = self._sets.get(sid, {})
            if short(target) in s and short(native) in s:
                return s[short(target)], s[short(native)]
        return None


def gap(sentence: str, word: str) -> Optional[Tuple[str, str]]:
    """("The … is black.", "dog"): the sentence with the word taken out, and the
    word as it stands there ("dogs" in "Dogs bark.")."""
    m = word_re(word).search(sentence)
    if not m:
        return None
    return sentence[:m.start()] + "…" + sentence[m.end():], m.group(0)


def scrambled(sentence: str, rng) -> List[str]:
    """The sentence's words in another order, without the full stop."""
    words = re.sub(r"[.!?¡¿]+", "", sentence).split()
    for _ in range(10):
        shuffled = words[:]
        rng.shuffle(shuffled)
        if shuffled != words or len(words) < 2:
            return shuffled
    return list(reversed(words))
