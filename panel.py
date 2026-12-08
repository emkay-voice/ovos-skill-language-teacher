"""The control-panel page: word lists made and changed, the learners and how
far each has come with each list.

Typing twenty words by voice gets old; on the page a list is written or pasted
one word per line ("dog = hund"). Every message starts with the page's bus
prefix, ``ovos.teacher.language.``, and is answered with ``message.response``.
"""
import base64
import csv
import io
import threading
import time

from .drill import Drill, engine_key
from .engines.vocabulary import alternatives

BUS = "ovos.teacher.language."


class PanelMixin:
    """The page's messages, for LanguageTeacherSkill."""

    def register_panel(self):
        if getattr(self, "_panel_registered", False):       # initialize() may run again
            return
        self._panel_registered = True
        for name, handler in (("lists", self.handle_panel_lists), ("lists.use", self.handle_panel_use),
                              ("lists.rename", self.handle_panel_rename),
                              ("lists.delete", self.handle_panel_delete),
                              ("lists.drill", self.handle_panel_drill),
                              ("lists.export", self.handle_panel_export),
                              ("list.read", self.handle_panel_read), ("list.save", self.handle_panel_save),
                              ("list.blank", self.handle_panel_blank),
                              ("list.new", self.handle_panel_new)):
            self.add_event(BUS + name, handler)

    def _reply(self, message, data=None):
        self.bus.emit(message.response(data or {}))

    # ---- the lists -----------------------------------------------------------
    def handle_panel_lists(self, message):
        cur = self.lists.current(self._learner_key())
        rows = []
        for wl in reversed(self.lists.all()):
            words = [alternatives(w["target"])[0] for w in wl["words"]]
            rows.append({"id": wl["id"], "name": wl["name"], "count": len(words),
                         "languages": f'{self.lang_name(wl["target"])} → {self.lang_name(wl["native"])}',
                         "words": ", ".join(words[:8]) + (" …" if len(words) > 8 else ""),
                         "current": bool(cur and cur["id"] == wl["id"]),
                         "created": wl.get("created", 0)})
        self._reply(message, {"items": rows})

    def _list_in(self, message):
        return self.lists.get((message.data or {}).get("id") or "")

    def handle_panel_use(self, message):
        wl = self._list_in(message)
        if not wl:
            return self._reply(message, {"error": "language.err.gone"})
        self.lists.use(wl, self._learner_key())
        self.lists.save()
        self._reply(message)

    def handle_panel_rename(self, message):
        wl = self._list_in(message)
        name = ((message.data or {}).get("name") or "").strip()
        if not wl or not name:
            return self._reply(message, {"error": "language.err.gone"})
        wl["name"] = name
        self.lists.save()
        self._reply(message)

    def handle_panel_delete(self, message):
        wl = self._list_in(message)
        if not wl:
            return self._reply(message, {"error": "language.err.gone"})
        self.lists.delete(wl)
        # the learners' progress on it goes too
        for name in self.progress.names():
            self.progress.learner(name).get("teachers", {}).get(self.teacher_id, {}).pop(engine_key(wl), None)
        self.progress.save()
        self.lists.save()
        self._reply(message)

    def handle_panel_drill(self, message):
        """The test starts on the device, with the list chosen on the page."""
        wl = self._list_in(message)
        if not wl:
            return self._reply(message, {"error": "language.err.gone"})
        if not wl["words"]:
            return self._reply(message, {"error": "language.err.empty"})
        self.lists.use(wl, self._learner_key())
        self.lists.save()
        threading.Thread(target=self._drill_list, args=(wl,), daemon=True).start()
        self._reply(message)

    def handle_panel_export(self, message):
        """The list as a CSV file: target word, meaning – to keep, or to load elsewhere."""
        wl = self._list_in(message)
        if not wl:
            return self._reply(message, {"error": "language.err.gone"})
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow([wl["target"], wl["native"]])
        for word in wl["words"]:
            w.writerow([word["target"], word["native"]])
        data = base64.b64encode(out.getvalue().encode("utf-8")).decode("ascii")
        self._reply(message, {"csv": data, "file": wl["name"]})

    # ---- one list's words ------------------------------------------------------
    def handle_panel_read(self, message):
        """The list in use, for the form: its name, language and words, one per line."""
        wl = self.lists.current(self._learner_key())
        if not wl:
            return self._reply(message, {"name": "", "target": self._default_target(), "words": []})
        self._reply(message, {"name": wl["name"], "target": wl["target"],
                              "words": [f'{w["target"]} = {w["native"]}' for w in wl["words"]]})

    def handle_panel_blank(self, message):
        """A new list starts empty, in the language most lists here are in."""
        self._reply(message, {"name": "", "target": self._default_target(), "words": []})

    def _pairs(self, lines):
        """[(target, native)] from the form's lines, or the first line that has
        no meaning (to say which)."""
        pairs = []
        for line in lines or []:
            line = (line or "").strip()
            if not line:
                continue
            pair = self.split_pair(line)
            if not pair or not pair[1]:
                return None, line
            pairs.append(pair)
        return pairs, None

    def handle_panel_save(self, message):
        data = message.data or {}
        wl = self.lists.current(self._learner_key())
        pairs, bad = self._pairs(data.get("words"))
        if bad is not None:
            return self._reply(message, {"error": "language.err.pair"})
        if wl is None:
            return self.handle_panel_new(message)
        wl["name"] = (data.get("name") or "").strip() or wl["name"]
        if data.get("target") and data["target"] != wl["target"]:
            wl["target"] = data["target"]
        old = {w["target"].casefold(): w for w in wl["words"]}
        wl["words"] = []
        for target, native in pairs:
            word = old.get(target.casefold(), {})
            wl["words"].append({**word, "target": target, "native": native})
        self.lists.save()
        self._reply(message)

    def handle_panel_new(self, message):
        data = message.data or {}
        pairs, bad = self._pairs(data.get("words"))
        if bad is not None:
            return self._reply(message, {"error": "language.err.pair"})
        target = data.get("target") or self._default_target()
        r = self._teacher().renderer
        name = (data.get("name") or "").strip() or \
            r.line("list_default_name", {"language": self.lang_name(target), "week": time.strftime("%V")})
        wl = self.lists.new(name[:1].upper() + name[1:], target, self.lang, self._learner_key())
        for t, n in pairs:
            self.lists.add(wl, t, n)
        self.lists.save()
        self._reply(message)

    # ---- the learners ------------------------------------------------------------
    def handle_panel_learners(self, message):
        r = self._teacher().renderer
        rows = []
        for name in self.progress.names():
            ln = self.progress.learner(name)
            mine = ln.get("teachers", {}).get(self.teacher_id, {})
            known = []
            for wl in self.lists.all():
                st = mine.get(engine_key(wl))
                if not st or not wl["words"]:
                    continue
                levels = st.get("levels", {})
                def sits(w):
                    known = {d for d in ("to_native", "to_target", "to_target_choice")
                             if "mastered_at" in levels.get(f"{d}:{alternatives(w['target'])[0]}", {})}
                    return "to_native" in known and bool(known & {"to_target", "to_target_choice"})
                known.append(r.line("panel_list_known", {"list": wl["name"], "count": len(wl["words"]),
                                                          "known": sum(1 for w in wl["words"] if sits(w))}))
            courses = {}
            for key, st in mine.items():                     # list:course-basics-animals-en
                if key.startswith("list:course-"):
                    lang = key.rsplit("-", 1)[-1]
                    courses.setdefault(lang, 0)
            for lang in courses:
                target = self.TARGETS.get(lang)
                if not target:
                    continue
                done = sum(1 for m in self.course["modules"] if self.module_known(ln, self.course_module(m, target)))
                known.append(r.line("panel_course_known", {"language": self.lang_name(target), "known": done,
                                                            "count": len(self.course["modules"])}))
            grade = f'grade_{ln["grade"]}'
            rows.append({"name": ln["name"], "grade": r.line(grade) if r.has(grade) else ln["grade"],
                         "lists": " · ".join(known)})
        self._reply(message, {"items": rows})
