"""Write the teacher's guide – docs/guide/ – from the teacher itself.

    python tools/make_guide.py                  # the Markdown and the boards
    python tools/make_guide.py --pdf            # and the PDF (needs Chrome, Chromium or Edge, and pip install markdown)
    python tools/make_guide.py --target fr-FR   # the examples and worksheets for another target language

The course with every word in every language and its picture, the example
sentences, every kind of question as the teacher asks it, what to say to
start each thing, the boards as Emkay shows them and the worksheets are taken
from the course, the locale, the data packages and the teacher's own code, so
the guide says what the teacher really does. The chapters told in words – what
it is, how a lesson goes, word lists, privacy – are the hand-written files in
docs/guide/ (00-…, 01-…); this script leaves those alone and writes the rest.
The guide is written for an English-speaking teacher; the examples teach
German unless ``--target`` says otherwise. CHROME=<path> picks the browser
for the PDF.
"""
import argparse
import gzip
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from os.path import dirname, join

ROOT = dirname(dirname(os.path.abspath(__file__)))
GUIDE = join(ROOT, "docs", "guide")
LANG = "en-US"
LOCALE = join(ROOT, "locale")

from ovos_bus_client.session import SessionManager              # noqa: E402
from ovos_teacher_core.speech import Renderer                   # noqa: E402
from ovos_utils.fakebus import FakeBus                          # noqa: E402

from ovos_skill_language_teacher import LanguageTeacherSkill    # noqa: E402
from ovos_skill_language_teacher.engines.vocabulary import Said, alternatives  # noqa: E402

#: the course languages, in the order of the tables: the Germanic ones, then the rest
LANGS = ["en-US", "da-DK", "nb-NO", "sv-SE", "de-DE", "nl-NL",
         "fr-FR", "es-ES", "it-IT", "pt-PT", "ca-ES", "gl-ES", "eu-ES"]
NAMES = {"en": "English", "da": "Danish", "nb": "Norwegian", "sv": "Swedish", "de": "German", "nl": "Dutch",
         "fr": "French", "es": "Spanish", "it": "Italian", "pt": "Portuguese", "ca": "Catalan", "gl": "Galician",
         "eu": "Basque"}
DIRECTIONS = ["to_native", "picture", "dictation", "gap", "to_target", "order", "to_target_choice"]
WHAT = {
    "to_native": "**What does it mean?** The word is said in the language being learnt; the child answers in "
                 "their own. Asked about every word first.",
    "picture": "**What is this?** The word's picture is on the screen; the child says or types the word in the "
               "language being learnt. Emkay can't be tapped yet, so the child names the picture instead of "
               "picking one.",
    "dictation": "**Write what you hear.** The word is said, and the child types it – spelling, accents and "
                 "all. Only with a keyboard.",
    "gap": "**Fill the gap.** A short example sentence with the word left out; the child says or types it.",
    "to_target": "**The other way round.** The child gets the word in their own language and types it – or "
                 "says it – in the language being learnt.",
    "order": "**Put the words in order.** The words of an example sentence, mixed up; the child types the "
             "sentence. Only with a keyboard.",
    "to_target_choice": "**Pick one of two.** The other way round on a device with no keyboard: two words in "
                        "the language being learnt, and the child says which one is right.",
}
SAY = [  # (intent, what the teacher does) – what a child or a parent can say
    ("drill", "Tests the word list in use, both ways, until every word sits."),
    ("course", "The basic course: the next theme not known yet – or the one named (\"teach me animals in German\")."),
    ("new_list", "Makes a new word list; asks for the language and the name if they aren't said."),
    ("add_word", "Puts a word on the list: \"der Hund, dog\", \"der Hund = dog\" or \"der Hund means dog\"."),
    ("read_list", "Reads the list aloud, each word in its own language."),
    ("use_list", "Switches to another list."),
    ("translate", "Looks the word up in the offline dictionary, and offers to put it on the list."),
    ("pronounce", "Says the word in its own language's voice – then slowly, if asked."),
    ("spell", "Spells the word letter by letter, with the letter names of its own language."),
]


def make_skill():
    """The teacher on a fake bus, speaking English – as the tests make it."""
    LanguageTeacherSkill.__del__ = lambda self: None
    SessionManager.wait_while_speaking = staticmethod(lambda *a, **k: None)
    LanguageTeacherSkill.lang = property(lambda self: LANG)
    tmp = tempfile.mkdtemp()
    s = LanguageTeacherSkill(bus=FakeBus(), skill_id="ovos-skill-language-teacher.guide")
    s.settings["learners_file"] = join(tmp, "learners.json")
    s.settings["lists_file"] = join(tmp, "lists.json")
    s.initialize()
    return s


SKILL = make_skill()
WORDS = Renderer(LANG, [LOCALE], say_value=lambda v, f, lang: str(v) if isinstance(v, Said) else None,
                 rng=random.Random(1))
EMOJI = {}
if SKILL.pictures.available:
    with gzip.open(join(SKILL.pictures.path, "pictures.tsv.gz"), "rt", encoding="utf-8") as f:
        for row in f:
            parts = row.split("\t")
            EMOJI[parts[0]] = parts[1]


def line(key, data=None):
    """A dialog line as the teacher says it – always its first wording, so the guide doesn't change by chance."""
    variants = WORDS.variants(key)
    if not variants:
        return ""
    text = variants[0]
    for k, v in (data or {}).items():
        v = str(v)
        text = text.replace("{" + k + "}", v).replace("{" + k[:1].upper() + k[1:] + "}", v[:1].upper() + v[1:])
    return text


def name(lang):
    return NAMES[lang.split("-")[0]]


def phrase(intent):
    """What a child says: the first line of an .intent file, with an example for each slot."""
    with open(join(LOCALE, LANG, f"{intent}.intent"), encoding="utf-8") as f:
        text = next(l.strip() for l in f if l.strip() and not l.startswith("#"))
    text = re.sub(r"\(([^|)]*)\|[^)]*\)", r"\1", text)
    slots = {"language": "German", "word": "squirrel", "list": "week 12", "name": "week 12"}
    return re.sub(r"\{(\w+)\}", lambda m: slots.get(m.group(1), "…"), text).strip()


def module_name(m):
    return line(f"module_{m['id']}")


def course_words(module, target):
    """A module's words for a target language, for an English-speaking child, with their example
    sentence and picture – as the teacher gives them."""
    wl = SKILL.course_module(module, target)
    for w in wl["words"]:
        example = SKILL.sentences.example(w["word"], target, LANG)
        if example:
            w["example"] = example
        picture = SKILL.pictures.svg(SKILL.course.get("pictures", {}).get(w["concept"], ""))
        if picture:
            w["picture"] = picture
    return wl


def emoji(concept):
    return EMOJI.get(SKILL.course.get("pictures", {}).get(concept, ""), "")


def table(headers, rows):
    md = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    md += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return md


# ---- the course -------------------------------------------------------------
def module_page(m, number, target):
    words = {lang: {w["concept"]: w["target"] for w in SKILL.course_module(m, lang)["words"]} for lang in LANGS}
    md = [f"# {number}. {module_name(m)[:1].upper() + module_name(m)[1:]}", "",
          f"*Say \"teach me {module_name(m)} in German\" – or \"teach me German\", and the teacher takes the themes "
          f"in order.*", "",
          "Every word of the theme, in every language of the course, with the article the teacher expects. "
          "The picture is what Emkay shows; a word without one has none on purpose.", ""]
    for part in (LANGS[:6], LANGS[6:]):
        rows = [[emoji(c)] + [words[lang].get(c, "–") for lang in part] for c in m["words"]]
        md += table([""] + [name(lang) for lang in part], rows) + [""]
    wl = course_words(m, target)
    examples = [(w["target"], *w["example"]) for w in wl["words"] if w.get("example")]
    md += [f"## Example sentences in {name(target)}", ""]
    if examples:
        md += [f"With a new word the teacher says one of these, in {name(target)} and then in English; they are "
               "also the sentences of *fill the gap* and *put the words in order*. From Tatoeba.", ""]
        md += table(["Word", name(target), "English"], examples)
    else:
        md += [f"None for these words in {name(target)} – the sentence rounds are skipped."]
    return "\n".join(md)


def course_index(pages, target):
    md = ["# The basic course", "",
          "Everyday words for the youngest, theme by theme, the same in every language. A word is a concept – "
          "*dog* – and what it is in each language, with its gender for the article, is the teacher's own data. "
          "So the same course teaches English to a Danish child, German to an English child and Danish to "
          "anyone learning Danish.", "",
          f"How many words of each theme have a picture, and an example sentence in {name(target)}:", ""]
    rows = []
    for m, fname, n in pages:
        wl = course_words(m, target)
        rows.append([n, f"[{module_name(m)}](topics/{fname})", len(m["words"]),
                     sum(1 for w in wl["words"] if w.get("picture")),
                     sum(1 for w in wl["words"] if w.get("example"))])
    md += table(["", "Theme", "Words", "Pictures", "Sentences"], rows) + [""]
    md += ["Example sentences per target language, out of the course's words:", ""]
    counts = []
    for lang in LANGS:
        n = sum(1 for m in SKILL.course["modules"] for w in SKILL.course_module(m, lang)["words"]
                if SKILL.sentences.example(w["word"], lang, LANG if lang != LANG else "da-DK"))
        counts.append([name(lang), n])
    md += table(["Language", "Words with a sentence"], counts)
    return "\n".join(md)


# ---- the kinds of question ------------------------------------------------------------
def question_page(target):
    module = next(m for m in SKILL.course["modules"] if m["id"] == "animals")
    wl = course_words(module, target)
    engine = SKILL.engine_for_list(wl)
    lang_name = name(target)
    md = ["# The kinds of question", "",
          f"Every kind of question the teacher asks, as it asks it – here an English-speaking child learning "
          f"{lang_name}. A lesson takes them in rounds, in this order; a round with no words for it (no "
          f"picture, no sentence) is skipped. The teacher says what comes before each round.", "",
          "When the answer is to be typed, Emkay opens its keyboard by itself. When it may be said in the "
          "language being learnt, Emkay listens for that one answer in that language, if it can.", ""]
    rng = random.Random(3)
    for d in DIRECTIONS:
        word = next((w for w in wl["words"] if (d != "picture" or w.get("picture")) and
                     (d not in ("gap", "order") or w.get("example"))), None)
        if word is None:
            continue
        other = next(w for w in wl["words"] if w is not word)
        p = engine.problem_for({"word": word, "direction": d, "other": other, "flip": False, "rng": rng})
        if p is None:
            continue
        data = {**p.data, "language": lang_name, "answer": p.answer}
        md += [f"## {WHAT[d].split('**')[1].rstrip('.')}", "", WHAT[d], ""]
        intro = line(f"drill_{d}", data)
        if intro:
            md += [f"> **Before the round:** {intro}  "]
        md += [f"> **Teacher:** {line('q_' + p.question, data)}  ", f"> **Right answer:** {p.answer}  "]
        if p.hints:
            md += ["> **Hints, when asked:** " + " ".join(line(s.key, s.data) for s in p.hints) + "  "]
        if line(f"answer_{p.question}", data):
            md += [f"> **After a wrong answer:** {line('answer_' + p.question, data)}"]
        md.append("")
    md += ["## Nearly", "",
           "An answer that is nearly right is not just wrong: the teacher says what was off, and the child "
           "tries again. With *der Hund* as the right answer:", ""]
    p = engine.problem_for({"word": wl["words"][0], "direction": "to_target"})
    rows = []
    right = str(p.answer)
    bare = engine.bare(right)
    tries = [(f"die {bare}" if not right.startswith("die") else f"der {bare}", "the wrong article"),
             (bare, "no article"), (right[:-1] + ("t" if right[-1] != "t" else "d"), "a small spelling slip")]
    for answer, what in tries:
        c = engine.check(p, Said(answer, target))
        said = line(f"mistake_{c.mistake}", {**p.data, "answer": right, "language": lang_name}) if c.mistake else ""
        rows.append([answer, what, c.verdict.name.lower(), said])
    md += table(["Answer", "What is off", "Counts as", "The teacher says"], rows)
    return "\n".join(md)


# ---- what to say -------------------------------------------------------------
def say_page():
    md = ["# What to say", "",
          "What a child – or a parent – says to the teacher, in English. Each has more ways of saying it, and "
          "every one is in all 14 languages.", ""]
    md += table(["Say", "The teacher"], [[f"\"{phrase(i)}\"", what] for i, what in SAY])
    md += ["", "Questions in the middle of the day – \"what is squirrel in German?\", \"what does ubiquitous mean?\", "
           "\"how do you say …\" – are answered from the offline dictionary even when no lesson runs, and the "
           "teacher then offers to put the word on the child's list."]
    return "\n".join(md)


# ---- the boards ---------------------------------------------------------------
def boards(target):
    os.makedirs(join(GUIDE, "boards"), exist_ok=True)
    module = next(m for m in SKILL.course["modules"] if m["id"] == "animals")
    wl = course_words(module, target)
    engine = SKILL.engine_for_list(wl)
    lang_name = name(target)
    dog = wl["words"][0]
    shown = {}

    def draw(fname, board):
        with open(join(GUIDE, "boards", fname), "w", encoding="utf-8") as f:
            f.write(SKILL.draw_board(board))
        shown[fname] = board

    new = line("course_show_word", {"target": dog["target"], "native": dog["native"]})
    draw("new-word.svg", {"title": dog["target"], "current": new, "lines": [new],
                          "drawing": {"picture": dog["picture"]} if dog.get("picture") else None})
    for d, fname in (("picture", "picture.svg"), ("to_target", "other-way.svg"), ("gap", "gap.svg"),
                     ("order", "order.svg")):
        w = next((w for w in wl["words"] if (d != "picture" or w.get("picture")) and
                  (d not in ("gap", "order") or w.get("example"))), None)
        p = w and engine.problem_for({"word": w, "direction": d, "rng": random.Random(3)})
        if not p:
            continue
        q = line("q_" + p.question, {**p.data, "language": lang_name})
        draw(fname, {"title": SKILL.write_value(p.display, "display", LANG) or p.display, "lines": [q],
                     "current": q, "asking": True, "drawing": p.drawing})
    return shown


def boards_page(shown, target):
    captions = {
        "new-word.svg": "A new word: the picture, the word with its article, and what it means.",
        "picture.svg": "The picture, and \"what is this?\" – said or typed.",
        "other-way.svg": f"The other way round: the English word, the {name(target)} one to be typed or said.",
        "gap.svg": "Fill the gap.",
        "order.svg": "Put the words in order.",
    }
    md = ["# The board", "",
          "While the teacher talks, the screen shows what it says – big, like a teacher writing on the "
          "board. Hearing and reading go well together, and in a new language they go even better: the child "
          "hears how the word sounds and sees how it is written. A word with a picture has it above, big. "
          "These are drawn by the teacher itself:", ""]
    for fname, cap in captions.items():
        if fname in shown:
            md += [f"![{cap}](boards/{fname})", "", f"*{cap}*", ""]
    return "\n".join(md)


# ---- worksheets ---------------------------------------------------------------
def worksheets_page(target):
    lang_name = name(target)
    md = ["# Worksheets", "",
          f"One sheet per theme of the course, English to {lang_name}: what is this, what does it mean, and "
          f"write it in {lang_name}. Good after a lesson with Emkay. The answers are at the end of the chapter. "
          f"`tools/make_guide.py --target <language>` makes them for another language.", ""]
    keys = []
    for m in SKILL.course["modules"]:
        wl = course_words(m, target)
        words = wl["words"]
        if not words:
            continue
        rng = random.Random(m["id"])
        title = module_name(m)[:1].upper() + module_name(m)[1:]
        md += [f"## {title}", "", "*Name: ______________________*", ""]
        n, key = 0, []
        pics = [w for w in words if emoji(w["concept"])][:4]
        if pics:
            md += [f"**What is this in {lang_name}?**", ""]
            for w in pics:
                n += 1
                md.append(f"{n}. {emoji(w['concept'])} ______________________")
                key.append((n, w["target"]))
            md.append("")
        rest = [w for w in words if w not in pics]
        rng.shuffle(rest)
        half = len(rest) // 2
        md += ["**What does it mean?**", ""]
        for w in rest[:half]:
            n += 1
            md.append(f"{n}. {w['target']} = ______________________")
            key.append((n, w["native"]))
        md += ["", f"**Write it in {lang_name}:**", ""]
        for w in rest[half:]:
            n += 1
            md.append(f"{n}. {w['native']} = ______________________")
            key.append((n, w["target"]))
        md.append("")
        keys.append((title, key))
    md += ["## The answers", ""]
    for title, key in keys:
        md += [f"### {title}", "", "  \n".join(f"{n}. {a}" for n, a in key), ""]
    return "\n".join(md)


# ---- writing it --------------------------------------------------------------------
def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text.rstrip() + "\n")


def build_markdown(target):
    shutil.rmtree(join(GUIDE, "topics"), ignore_errors=True)
    os.makedirs(join(GUIDE, "topics"), exist_ok=True)
    pages = []
    for n, m in enumerate(SKILL.course["modules"], 1):
        fname = f"{n:02d}-{m['id']}.md"
        write(join(GUIDE, "topics", fname), module_page(m, n, target))
        pages.append((m, fname, n))
    shown = boards(target)
    write(join(GUIDE, "03-the-board.md"), boards_page(shown, target))
    write(join(GUIDE, "10-the-course.md"), course_index(pages, target))
    write(join(GUIDE, "11-the-kinds-of-question.md"), question_page(target))
    write(join(GUIDE, "12-what-to-say.md"), say_page())
    write(join(GUIDE, "13-worksheets.md"), worksheets_page(target))
    return pages


CSS = """
@page { size: A4; margin: 18mm 16mm 20mm 16mm; }
body { font-family: "DejaVu Sans", "Helvetica Neue", Arial, "Noto Color Emoji", sans-serif; font-size: 10.5pt; line-height: 1.5; color: #1b2430; }
h1 { font-size: 22pt; color: #0b5c8f; page-break-before: always; margin-top: 0; }
h1.title, h1:first-of-type { page-break-before: avoid; }
h1.title { font-size: 30pt; margin-top: 50mm; }
h2 { font-size: 14pt; color: #0b5c8f; margin-top: 18pt; }
table { border-collapse: collapse; width: 100%; font-size: 9pt; margin: 6pt 0 12pt; }
th, td { border: 1px solid #d5dbe3; padding: 4pt 6pt; vertical-align: top; text-align: left; }
th { background: #eef3f8; }
blockquote { margin: 6pt 0; padding: 2pt 10pt; border-left: 3px solid #22a7f0; background: #f5f9fc; }
blockquote p { margin: 2pt 0; }
img { width: 70%; display: block; margin: 6pt auto; border-radius: 8pt; }
h2, h3 { page-break-after: avoid; }
blockquote, tr, li, img { page-break-inside: avoid; }
code { background: #eef3f8; padding: 0 3pt; border-radius: 3px; }
"""


def build_pdf(pages):
    import markdown
    chrome = os.environ.get("CHROME") or next(
        (shutil.which(c) for c in ("google-chrome", "chromium", "chromium-browser", "chrome", "microsoft-edge")
         if shutil.which(c)), None)
    if not chrome:
        sys.exit("The PDF needs Chrome, Chromium or Edge (or CHROME=<path>).")
    order = sorted(f for f in os.listdir(GUIDE) if re.match(r"\d\d-.*\.md$", f))
    parts = []
    for f in order:
        parts.append(join(GUIDE, f))
        if f == "10-the-course.md":
            parts += [join(GUIDE, "topics", fname) for _, fname, _ in pages]
    body = []
    for path in parts:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        text = re.sub(r"\]\((topics/)?[^)]+\.md\)", "]()", text)
        text = text.replace("](boards/", "](file://" + join(GUIDE, "boards") + "/")
        text = text.replace(" {.title}", "")
        body.append(markdown.markdown(text, extensions=["tables", "fenced_code"]))
    html = ("<!DOCTYPE html><html><head><meta charset='utf-8'><title>Emkay's Language Teacher – a guide for "
            f"teachers and parents</title><style>{CSS}</style></head><body>" + "\n".join(body) + "</body></html>")
    html = html.replace("<h1>Emkay's Language Teacher</h1>", "<h1 class='title'>Emkay's Language Teacher</h1>", 1)
    tmp = tempfile.mkdtemp()
    page = join(tmp, "guide.html")
    with open(page, "w", encoding="utf-8") as fh:
        fh.write(html)
    out = join(GUIDE, "emkay-language-teacher-guide.pdf")
    subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    "--allow-file-access-from-files", f"--user-data-dir={tmp}/profile", f"--print-to-pdf={out}",
                    "file://" + page], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.rmtree(tmp, ignore_errors=True)
    print("wrote", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pdf", action="store_true", help="also write the PDF (needs Chrome, Chromium or Edge, and markdown)")
    ap.add_argument("--target", default="de-DE", help="the language the examples and worksheets teach (de-DE)")
    args = ap.parse_args()
    pages = build_markdown(args.target)
    print("wrote", GUIDE)
    if args.pdf:
        build_pdf(pages)
