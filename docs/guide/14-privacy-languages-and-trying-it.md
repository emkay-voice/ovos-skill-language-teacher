# Privacy, languages, and how to try it

## Privacy

- Word lists and each child's progress are kept on the device. Nothing is sent anywhere.
- The dictionary, the example sentences and the pictures are installed with the teacher and work **offline**. Emkay leaves OpenVoiceOS' online translation plugins out on purpose: they would send what is said out of the house.
- When the browser's own speech recognition is used, the sound goes to the browser maker (Google or Apple). Emkay says so. Emkay's own on-device recognition sends nothing.

## Languages

The teacher speaks English, Danish, German, Swedish, Norwegian, Dutch, French, Spanish, Italian, Portuguese (Portugal and Brazil), Catalan, Galician and Basque. English and Danish are written by hand; the others are machine translated, only loosely read through by a native Dane – not by a Norwegian or a Swede – and gladly corrected by people who speak them, in the repository or in OVOS Localize.

The same 13 languages can be learnt. The course's words, with their genders and articles, are our own; the letter names for spelling are there for most of them. A language needs a voice on the device to be heard: the browser's voice, or a Piper voice where the device can carry it.

## The data, and where it comes from

| What | From | Licence | Size |
|---|---|---|---|
| Dictionary | Wiktionary, through [ovos-teacher-data-wiktionary](https://github.com/emkay-voice/ovos-teacher-data-wiktionary) | CC BY-SA 4.0 | 6 MB |
| Example sentences | Tatoeba, through [ovos-teacher-data-tatoeba](https://github.com/emkay-voice/ovos-teacher-data-tatoeba) – only short sentences fit for children | CC BY 2.0 FR | 0.1 MB |
| Pictures | Twemoji, through [ovos-teacher-data-pictures](https://github.com/emkay-voice/ovos-teacher-data-pictures) | CC BY 4.0 | 1 MB |

The teacher's own code is Apache-2.0; the data lives in packages of its own, under its own licence.

## How to try it

- **On Emkay:** open [app.emkay.ai/?install=ovos-skill-language-teacher](https://app.emkay.ai/?install=ovos-skill-language-teacher) in a browser – Emkay offers to install the teacher – and say "teach me German".
- **On any OpenVoiceOS:** `pip install ovos-skill-language-teacher`. Everything works; the keyboard opening by itself and listening in the language being learnt need Emkay.
- **The code** and this guide are at [github.com/emkay-voice/ovos-skill-language-teacher](https://github.com/emkay-voice/ovos-skill-language-teacher). Issues and corrections are welcome.
