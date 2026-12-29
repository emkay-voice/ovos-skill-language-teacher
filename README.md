# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-language-teacher/main/icon.png' card_color='#1E2735' width='50' height='50' style='vertical-align:bottom'/> Language Teacher

> **Alpha** – built and being tried out, not yet used day to day. It may
> still change a lot.

> **Not reviewed by professionals** – none of the texts have been read through
> by teachers or other professionals yet. Corrections are very welcome as an issue.

A language teacher by voice. It hears this week's words – "ugens gloser", as
parents hear them today – both ways: the word said in the language being
learnt, with that language's own voice, and the answer said in your own; then
the other way round, with the answer typed. And it tells you how a word is
pronounced or spelt. Made for [Emkay](https://github.com/emkay-voice/emkay),
works on any [OpenVoiceOS](https://openvoiceos.org).

It is built on [ovos-teacher-core](https://github.com/emkay-voice/ovos-teacher-core),
the shared library behind Emkay's teachers.

[![Build](https://github.com/emkay-voice/ovos-skill-language-teacher/actions/workflows/publish.yml/badge.svg)](https://github.com/emkay-voice/ovos-skill-language-teacher/actions/workflows/publish.yml)

## Examples

- "Teach me English", "lær mig tysk", "lær mig dyr på engelsk" – the basic course, theme by theme
- "New word list in English", "ny gloseliste på tysk" – then type or say the words one by one, and say what each means; "done" when there are no more
- "New word dog means hund", "ny glose der Hund betyder hund" – one word straight onto the list (typed: "dog, hund" or "dog = hund")
- "Test me on my words", "hør mig i mine gloser", "gloseforhør"
- "Read my word list"
- "Use the list German week 12"
- "How do you pronounce squirrel?" – said with the English voice, slowly too if you want
- "How do you spell rhythm?", "hvordan staver man squirrel på engelsk?" – letter by letter, with the letters' names in the word's own language
- "What is squirrel in German?", "hvad hedder egern på engelsk?" – from the offline dictionary, with the article where the language has one (*das Eichhörnchen*), then "shall I put it on your word list?"
- "What does ubiquitous mean?", "hvad betyder squirrel?", "andre ord for glad" – answered when the word is in the dictionary, else left to Wikipedia and friends
- During the test: "hint", "say it again", "I don't know", "stop"

## Two languages at once

The teacher always works with two languages:

- the **teacher's language** – the one the assistant already speaks with you;
- the **target language** – the one being learnt.

Nothing is tied to Danish and English. A word list knows its two languages,
and a language's own little facts – its articles (der/die/das), the names of
its letters – live in `locale/<lang>/`. Each part of a sentence is said with
its own language's voice: "Hvad betyder" in Danish, "dog" in English.

## How the test goes

1. **The word in the target language** – "Hvad betyder *dog*?" – and you
   answer in your own language. That works with the listening every device
   already has.
2. **The other way** – "Hvad hedder hund på engelsk?" – and you **type** the
   answer. Typing goes round speech recognition, so it works for every
   language there is a voice for, and spelling is checked exactly. It may also
   be **said** in that language: the device hears that one answer in it, if it
   can (pronunciation is not graded). On Emkay
   the keyboard opens by itself (on a tablet, its on-screen keyboard, with
   æ, ø, å, ß and é). With typing turned off, you pick one of two.

A wrong article (*die* Hund), a missing article, a missing umlaut or one
letter off counts as **nearly**, with a word on what to look at. A word that
teases comes back at the end of the round; a word that sits – right first
time twice in a row – comes back less: after 1, 3, 7 and 21 days. When the
whole list sits, the teacher says so.

On a device with a screen, the word is written while it is said – hearing
and reading go well together:

<img src="https://raw.githubusercontent.com/emkay-voice/ovos-skill-language-teacher/main/docs/drill.png" alt="The screen during a test: the English word asked, a word remembered together, the Danish word to write in English, and the answer after two tries" width="700">

## The basic course

Everyday words for the little ones, theme by theme: colours, animals, the
family, food, numbers, school and the body – 70 words. "Teach me English"
takes the next theme you don't know yet; "lær mig dyr på tysk" the one
named. A lesson shows a few new words – said in the language being learnt,
with what they mean – then tests them like a word list: what does it mean,
**write what you hear** (dictation), and the other way round. A theme is done
when every word sits, and words come back for review as everywhere.

The course is the same in every language: a word is a concept ("dog"), and
what it is in each language – with its gender, for the article: *der Hund*,
*le chien* – is in `locale/<lang>/course_basics.csv`, our own words. So it is an
English course for a Dane, a German course for an English speaker, and a
Danish course for anyone learning Danish. `course.yaml` has the themes.

## Example sentences

With a word comes a short sentence that uses it, in the language being learnt
and in your own: *Der Hund ist schwarz.* – Hunden er sort. Then two
more kinds of question: **fill the gap** ("Der … ist schwarz.") and, with a
keyboard, **put the words in order** ("schwarz · Der · ist · Hund"). The
sentences come from [Tatoeba](https://tatoeba.org) through
[ovos-teacher-data-tatoeba](https://github.com/emkay-voice/ovos-teacher-data-tatoeba),
offline, under CC BY 2.0 FR – a package of its own, installed with the
teacher (about 100 KB). A word with no sentence just skips them.

## Pictures

A word with a clear picture – a dog, a red apple, the number three – shows it
big on the screen while the word is shown, and there is one more kind of
question: the picture, and **"what is this in German?"**, said or typed. Emkay
can't be tapped yet, so you name the picture rather than picking one. The
dictionary shows it too: "what is dog in German?" has the dog beside the word.
The pictures come from [ovos-teacher-data-pictures](https://github.com/emkay-voice/ovos-teacher-data-pictures)
(Twemoji, CC BY 4.0, 1 MB), installed with the teacher; `pictures:` in `course.yaml` says which picture goes
with a concept. A mother, a head or hair has none: a picture of a woman is not
"mother".

## The dictionary

Translations, meanings and other words come from
[ovos-teacher-data-wiktionary](https://github.com/emkay-voice/ovos-teacher-data-wiktionary):
words from Wiktionary in every Emkay language, **offline**, 6 MB. It is data
under CC BY-SA, so it is a package of its own, installed with the teacher. Emkay leaves OpenVoiceOS' translation plugins out on purpose: they
send what is said out of the house.

## The control panel

The teacher has a page in the [control panel](https://github.com/OpenVoiceOS/ovos-control-panel)
(Everyday → Language Teacher). Typing twenty words by voice gets old; on the
page a list is written or pasted, one word per line – `der Hund = hund`,
`l'arbre = træ`, `dog / doggy` for two meanings.

- **The lists**: the one in use and the others, with their languages and words.
  Use one, rename it, start a test on the device ("Test now"), download it as
  CSV, or delete it (with the learners' progress on it).
- **The list in use**, to change: its name, its language and its words.
- **A new list**.
- **The learners**, with how many words of each list have stuck.
- **Settings** (under Advanced): typed answers, words per round, time to
  think, writing on the screen.

## Word lists

Lists are kept on the device, in
`~/.local/share/ovos-skill-language-teacher/wordlists.json`. A list stands
on its own (an id, a name, its two languages and its words) and is not tied
to one learner, so it can be shared later. Several learners each have their
own progress ("it's Sofie's turn").

Write two meanings with a slash: `hund / vovse`.

## Languages

Teacher's language: every Emkay language – English and Danish written by hand,
the others machine translated and only loosely read through by a native Dane
(not by a Norwegian or a Swede). The shared words of every teacher – praise,
"nearly", the learner's name – come from ovos-teacher-core, in English and
Danish for now. Target languages: every Emkay language – Catalan,
Danish, Dutch, English, French, Galician, German, Italian, Basque, Norwegian,
Portuguese, Spanish and Swedish. The words come from the list, so any language
there is a voice for works; articles (for "nearly") and the names of the letters
(for spelling) are there for most of them.

## Safe and calm

Like every Emkay teacher, it is built on
[ovos-teacher-core](https://github.com/emkay-voice/ovos-teacher-core), and so
it has teacher-core's **safety layer**, which can't be turned off. If someone
tells something serious – someone hurts them, they are afraid at home, they
are being bullied, they want to hurt themselves – in the middle of a lesson
too, the teacher answers calmly and kindly, never asks about it and never
promises to keep it a secret, points to a grown-up they feel safe with,
gives the country's children's helpline and the emergency
number, and stops. Nothing about it is kept – not even where parents can see
the progress. The texts are not yet reviewed by people who work with
children. A grown-up who tells something gets the same answer for now; an
answer and a helpline for grown-ups is coming ([ovos-teacher-core#41](https://github.com/emkay-voice/ovos-teacher-core/issues/41)).
See [teacher-core's docs/safety.md](https://github.com/emkay-voice/ovos-teacher-core/blob/main/docs/safety.md).

A grown-up in the home can turn on **calm mode** per learner in the control panel – short
sentences, the same words each time, the plan said first, more time to answer
– and **"I need a break"** works for everyone. See
[teacher-core's docs/calm.md](https://github.com/emkay-voice/ovos-teacher-core/blob/main/docs/calm.md).

## Settings

On the teacher's page in the control panel, or in the file below.

## Without the control panel

The settings are in `~/.config/mycroft/skills/ovos-skill-language-teacher.emkay-voice/settings.json`:

| Setting | Default | What it does |
|---|---|---|
| `typed_answers` | `true` | The other way round is typed. `false`: pick one of two (a device with no keyboard) |
| `spoken_answers` | `true` | The other way round, the answer may also be said in the language being learnt, if the device can hear it |
| `max_words` | `20` | Words per round, 5–50 |
| `answer_seconds` | `60` | How long the teacher waits for an answer before asking again, 20–300 seconds |
| `show_board` | `true` | The word is written on the screen while it is said |
| `lists_file` | not set | Another file for the word lists |
| `sentences_path` | not set | Example sentences from another folder than the installed package |
| `pictures_path` | not set | Pictures from another folder than the installed package |
| `dictionary_path` | not set | The dictionary from another folder than the installed package |
| `learners_file` | not set | Another file for the learners and their progress than the one all the teachers share |

For example, shorter rounds, with the answers picked instead of typed:

```json
{
  "max_words": 10,
  "typed_answers": false
}
```

OpenVoiceOS makes the file the first time the skill runs: add your lines inside its `{ }` and keep
the rest. Changes work from the next round; restart OpenVoiceOS after changing a file or a folder.

## Guide for teachers and parents

[docs/guide](https://github.com/emkay-voice/ovos-skill-language-teacher/blob/main/docs/guide/README.md) – how a lesson goes, word lists and the control panel, the board as Emkay shows it, the basic course with every word in every language, its picture and example sentences, every kind of question as the teacher asks it, what to say, and a worksheet per theme – also as a [PDF](https://github.com/emkay-voice/ovos-skill-language-teacher/blob/main/docs/guide/emkay-language-teacher-guide.pdf). Made from the teacher itself by `tools/make_guide.py`.

## Category
**Education**

## Tags
#education #language #languages #vocabulary #teacher #family

## Questions and ideas

Ask, share an idea or show what you made in [Teachers](https://github.com/orgs/emkay-voice/discussions/categories/teachers) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-language-teacher/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
