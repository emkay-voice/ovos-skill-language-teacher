"""Word lists – "ugens gloser" – kept on the device as JSON.

A list stands on its own, with an id, a name, its two languages and its
words; it is not tied to one learner. That keeps the door open to sharing a
list later (a class's list by link or QR card) without changing the format::

    {"lists": {"l1765190000": {"id": "l1765190000", "name": "Engelsk uge 50",
                               "target": "en-US", "native": "da-DK",
                               "words": [{"target": "dog", "native": "hund"},
                                         {"target": "der Hund", "native": "hund"}],
                               "created": 1765190000}},
     "current": {"sofie": "l1765190000", "": "l1765190000"}}

``current`` is the list each learner (by key; "" when nobody is named)
works on now. Nothing leaves the device.
"""
import json
import os
import time
from typing import List, Optional


def default_path() -> str:
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "ovos-skill-language-teacher", "wordlists.json")


def _key(name: Optional[str]) -> str:
    return " ".join((name or "").strip().lower().split())


class WordLists:
    def __init__(self, path: Optional[str] = None):
        self.path = path or default_path()
        self.data = {"lists": {}, "current": {}}
        if os.path.isfile(self.path):
            try:
                with open(self.path, encoding="utf-8") as f:
                    self.data = json.load(f)
            except (OSError, ValueError):
                pass

    def save(self):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def all(self) -> List[dict]:
        return sorted(self.data["lists"].values(), key=lambda wl: wl.get("created", 0))

    def get(self, list_id: str) -> Optional[dict]:
        return self.data["lists"].get(list_id)

    def find(self, name: str) -> Optional[dict]:
        """The list named (or nearly named) in what was said."""
        said = _key(name)
        best = None
        for wl in self.all():
            n = _key(wl["name"])
            if n == said:
                return wl
            if n and (n in said or said in n) and (best is None or len(n) > len(_key(best["name"]))):
                best = wl
        return best

    def new(self, name: str, target: str, native: str, learner: Optional[str] = None) -> dict:
        now = time.time()
        list_id = f"l{int(now * 1000)}"
        while list_id in self.data["lists"]:
            list_id += "x"
        wl = {"id": list_id, "name": name, "target": target, "native": native, "words": [],
              "created": int(now)}
        self.data["lists"][list_id] = wl
        self.use(wl, learner)
        return wl

    def add(self, wl: dict, target: str, native: str) -> dict:
        word = {"target": target.strip(), "native": native.strip()}
        for w in wl["words"]:
            if w["target"].casefold() == word["target"].casefold():
                w["native"] = word["native"]             # said again: the newest meaning
                return w
        wl["words"].append(word)
        return word

    def delete(self, wl: dict):
        self.data["lists"].pop(wl["id"], None)
        cur = self.data.get("current", {})
        for key in [k for k, v in cur.items() if v == wl["id"]]:
            del cur[key]


    def use(self, wl: dict, learner: Optional[str] = None):
        cur = self.data.setdefault("current", {})
        cur[_key(learner)] = cur[""] = wl["id"]

    def forget(self, learner: str):
        """Which list somebody was working on, away. The lists stay: they are nobody's in particular."""
        if self.data.get("current", {}).pop(_key(learner), None) is not None:
            self.save()

    def current(self, learner: Optional[str] = None) -> Optional[dict]:
        """The learner's list now – else the list used last by anyone, else the newest."""
        cur = self.data.get("current", {})
        for key in (_key(learner), ""):
            wl = self.get(cur.get(key, ""))
            if wl:
                return wl
        lists = self.all()
        return lists[-1] if lists else None
