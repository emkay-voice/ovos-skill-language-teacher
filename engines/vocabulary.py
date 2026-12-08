"""Words from a word list ("ugens gloser"), asked one way or the other.

The engine knows no language. A list is pairs of a word in the *target*
language (the one being learnt) and in the *native* one (the teacher's), and
the engine is given the target language's articles ("the", "der/die/das") as
data, so it can tell "nearly" – the right word with the wrong article, or
without its umlaut – from wrong.

Three ways of asking (the levels):

* ``to_native`` – the word is said in the target language, the answer is
  said in the native one. Works with the listening every device has.
* ``to_target`` – the native word is said, the target word is typed (or
  said). Typing goes round speech recognition, so it works for every target
  language, and spelling can be checked exactly.
* ``to_target_choice`` – the same, picking one of two (devices with no
  keyboard).
* ``dictation`` – the word is said in the target language and typed in it:
  "write what you hear". Always typed, and nothing on the screen gives it away.
* ``gap`` – a sentence with the word left out ("The … is black."), and the word
  is the answer; ``order`` – the sentence's words mixed up, and the sentence is
  the answer. Both need the word's example: ``word["example"]`` =
  (sentence in the target language, the same in the native one) – data the
  teacher gives, from wherever it has it.
"""
import random
import re
import unicodedata

from ..sentences import gap as make_gap, scrambled
from typing import Dict, List, Optional

from ovos_teacher_core.engine import (BOTH, CHOICE, TEXT, Check, Engine, Level, Param,
                                      Problem, Step, Verdict, _norm)

DIRECTIONS = ["to_native", "to_target", "to_target_choice", "picture", "dictation", "gap", "order"]

# how an answer is wanted (teacher-core's answer_mode)
SPEECH, TYPED, EITHER = "speech", "text", "either"


class Said(str):
    """A word in a language of its own – the target language – so the teacher
    says it with that language's voice (teacher-core's ``in_lang``)."""

    def __new__(cls, text: str, lang: str):
        obj = str.__new__(cls, text)
        obj.lang = lang
        return obj

    def __reduce__(self):                      # keeps its language through copy and pickle
        return (Said, (str(self), self.lang))


def alternatives(text: str) -> List[str]:
    """ "hund / vovse" -> ["hund", "vovse"]: the first is the one taught."""
    return [a.strip() for a in re.split(r"\s*[/|;]\s*", text or "") if a.strip()]


def fold(text: str) -> str:
    """Without accents and umlauts: "für" -> "fur"; ß -> ss."""
    text = unicodedata.normalize("NFKD", text.replace("ß", "ss").replace("ẞ", "ss"))
    return "".join(c for c in text if not unicodedata.combining(c))


class VocabularyEngine(Engine):
    id = "vocabulary"
    grade_from, grade_to = "g1", "g10"
    voice_fit = BOTH
    params = [Param("direction", "choice", default="to_native", choices=DIRECTIONS)]
    levels = [Level("to_native", "g1", {"direction": "to_native"}),
              Level("to_target_choice", "g1", {"direction": "to_target_choice"}),
              Level("to_target", "g2", {"direction": "to_target"}),
              Level("picture", "g2", {"direction": "picture"}),
              Level("dictation", "g2", {"direction": "dictation"}),
              Level("gap", "g3", {"direction": "gap"}),
              Level("order", "g3", {"direction": "order"})]

    def __init__(self, words: Optional[List[Dict]] = None, target_lang: str = "", native_lang: str = "",
                 articles: Optional[List[str]] = None):
        self.words = list(words or [])
        self.target_lang, self.native_lang = target_lang, native_lang
        self.articles = sorted({a.casefold() for a in (articles or [])}, key=len, reverse=True)

    # ---- problems --------------------------------------------------------
    def make(self, params, rng: random.Random) -> Problem:
        if not self.words:
            raise ValueError("vocabulary: the list has no words")
        word = rng.choice(self.words)
        other = rng.choice([w for w in self.words if w is not word] or [word])
        return self.problem_for({"word": word, "direction": params["direction"], "other": other,
                                 "flip": rng.random() < 0.5})

    def problem_for(self, data) -> Optional[Problem]:
        """The problem for one word of the list: {"word": {"target", "native"},
        "direction", and for a choice "other" (the wrong option) and "flip"}."""
        word, direction = data["word"], data.get("direction", "to_native")
        targets = alternatives(word["target"])
        natives = alternatives(word["native"])
        if not targets or not natives:
            return None
        tl = self.target_lang
        target = Said(targets[0], tl)
        if direction == "to_native":
            p = Problem(question="to_native", data={"word": target, "mode": SPEECH},
                        answer=natives[0], kind=TEXT, accepted=natives[1:], display=targets[0])
            p.hints = [Step("hint_first_letter", {"letter": natives[0][:1].upper()}),
                       Step("hint_letters", {"letters": len(natives[0].replace(" ", ""))})]
        elif direction == "to_target":
            p = Problem(question="to_target", data={"word": natives[0], "mode": TYPED},
                        answer=target, kind=TEXT, accepted=[Said(t, tl) for t in targets[1:]],
                        display=f"{natives[0]} → ?")
            p.hints = [Step("hint_first_letter", {"letter": Said(self.bare(targets[0])[:1].upper(), tl)}),
                       Step("hint_letters", {"letters": len(targets[0].replace(" ", ""))})]
        elif direction == "to_target_choice":
            other = alternatives((data.get("other") or word)["target"])[0]
            if _norm(other, TEXT) == _norm(targets[0], TEXT):
                return self.problem_for({**data, "direction": "to_target"})
            choices = [target, Said(other, tl)]
            if data.get("flip"):
                choices.reverse()
            p = Problem(question="to_target_choice",
                        data={"word": natives[0], "a": choices[0], "b": choices[1], "mode": EITHER},
                        answer=target, kind=CHOICE, choices=choices,
                        display=f"{natives[0]} → {choices[0]} / {choices[1]}")
        elif direction == "picture":
            picture = word.get("picture")
            if not picture:
                return None
            p = Problem(question="picture", data={"mode": TYPED, "typed_only": False},
                        answer=target, kind=TEXT, accepted=[Said(t, tl) for t in targets[1:]], display="?")
            p.drawing = {"picture": picture}
            p.hints = [Step("hint_first_letter", {"letter": Said(self.bare(targets[0])[:1].upper(), tl)}),
                       Step("hint_letters", {"letters": len(targets[0].replace(" ", ""))})]
        elif direction == "dictation":
            p = Problem(question="dictation", data={"word": target, "mode": TYPED, "typed_only": True},
                        answer=target, kind=TEXT, accepted=[Said(t, tl) for t in targets[1:]], display="?")
            p.hints = [Step("hint_first_letter", {"letter": Said(self.bare(targets[0])[:1].upper(), tl)}),
                       Step("hint_letters", {"letters": len(targets[0].replace(" ", ""))})]
        elif direction in ("gap", "order"):
            example = word.get("example")
            if not example:
                return None
            sentence, meaning = example
            if direction == "gap":
                found = make_gap(sentence, self.bare(targets[0]))
                if not found:
                    return None
                gapped, form = found
                p = Problem(question="gap", data={"gap": Said(gapped, tl), "meaning": meaning, "mode": TYPED,
                                                  "typed_only": False},
                            answer=Said(form, tl), kind=TEXT, accepted=[Said(self.bare(targets[0]), tl)],
                            display=gapped)
                p.hints = [Step("hint_meaning", {"meaning": meaning}),
                           Step("hint_first_letter", {"letter": Said(form[:1].upper(), tl)})]
            else:
                mixed = scrambled(sentence, data.get("rng") or random.Random(0))
                right = re.sub(r"[.!?¡¿]+", "", sentence).strip()
                p = Problem(question="order", data={"words": Said(", ".join(mixed), tl), "meaning": meaning,
                                                    "mode": TYPED, "typed_only": True},
                            answer=Said(right, tl), kind=TEXT, display=" · ".join(mixed))
                p.hints = [Step("hint_meaning", {"meaning": meaning}),
                           Step("hint_first_word", {"word": Said(right.split()[0], tl)})]
        else:
            return None
        p.data.update({"target": target, "native": natives[0]})
        return p

    # ---- answers -----------------------------------------------------------
    def bare(self, text: str) -> str:
        """The word without its article: "der Hund" -> "Hund", "l'arbre" -> "arbre"."""
        t = (text or "").strip()
        low = t.casefold().replace("’", "'")
        for a in self.articles:
            if a.endswith("'") and low.startswith(a) and len(low) > len(a):
                return t[len(a):].strip()
            if low.startswith(a + " "):
                return t[len(a):].strip()
        return t

    def article(self, text: str) -> str:
        t = (text or "").strip()
        return t[:len(t) - len(self.bare(t))].strip().casefold().replace("’", "'")

    def check(self, problem: Problem, answer) -> Check:
        base = super().check(problem, answer)
        if base.right or answer is None or problem.kind == CHOICE:
            return base
        given = str(answer).strip()
        said = _norm(given, TEXT)
        for right in [problem.answer, *problem.accepted]:
            right = str(right)
            # said, not typed: "det betyder hund" holds the answer
            if problem.data.get("mode") == SPEECH and \
                    re.search(rf"(^|\s){re.escape(_norm(right, TEXT))}($|\s)", said):
                return Check(Verdict.RIGHT)
            g_word, r_word = _norm(self.bare(given), TEXT), _norm(self.bare(right), TEXT)
            if fold(g_word) != fold(r_word):
                continue
            g_art, r_art = self.article(given), self.article(right)
            if g_art != r_art:
                if not r_art and g_word == r_word:
                    return Check(Verdict.RIGHT)               # "the dog" for "dog"
                return Check(Verdict.NEARLY, "missing_article" if not g_art else "wrong_article")
            if g_word != r_word:
                return Check(Verdict.NEARLY, "accent")        # "fur" for "für", "ecole" for "école"
        if base.verdict == Verdict.NEARLY:
            return Check(Verdict.NEARLY, base.mistake or "spelling")
        return base
