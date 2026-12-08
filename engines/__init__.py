"""The language teacher's engines. They know no language: the words come from
the learner's lists (and later from courses), the languages' own little facts
(articles, letter names) from ``locale/``."""
from .vocabulary import VocabularyEngine


def all_engines():
    return [VocabularyEngine()]
