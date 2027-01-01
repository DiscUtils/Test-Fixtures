"""Old case names, breaks and image names to those of names.tsv, in text, tables and JSON. For to-format-6.py and rename-cases.py; no command of its own.

A name in a path that starts with `/`, `../` or a `$` word may be one on a disk and stays; it is listed, but for the folder right behind `/cases/`. A name that became several cases is all of them in prose; in a file or a row of one
fixture it is the one of that fixture's image. A merged case is its survivor in prose and links; what was keyed by it is dropped.
"""
import re
from collections import Counter, defaultdict

REMOVED = "-"
IMAGE_COLUMNS = ("image", "fixture", "slug", "disk", "home")
MANY = ", "


def behind_cases(m):
    return m.string[max(0, m.start() - 6):m.start()].endswith("cases/")


def on_disk(m):
    """Whether the name of the match stands in a path from a root, a parent folder or a placeholder."""
    head = re.search(r"[^\s\"'`(),;|=<>\[\]{}]*$", m.string[max(0, m.start() - 400):m.start()])[0]
    return behind_cases(m) or head.startswith(("/", "../", "$"))


class Map:
    def __init__(self, target, rows, rule_words=()):
        """rows: names.tsv as dicts. A merged old name has its survivor in `new` and a reason that starts `merged`."""
        self.target = target.upper()
        self.rows = defaultdict(list)
        for r in rows:
            self.rows[r["old"]].append(r)
        self.slugs = {r["old_image"]: r["new_image"] for r in rows if r["old_image"] and r["new_image"]}
        self.gone = {r["old_image"] for r in rows if r["old_image"]} - set(self.slugs)
        t = re.escape(self.target)
        self.full = re.compile(r"(?<![A-Za-z0-9_-])" + t + r"-(?:[A-Z][A-Z0-9]*-)+\d{3,}(?:#\d+|-b\d+)?(?![A-Za-z0-9_]|-[a-z0-9])")
        words = sorted({o[len(self.target) + 1:].rsplit("-", 1)[0].removeprefix("INV-") for o in self.rows if o.startswith(self.target + "-")}, key=len, reverse=True)
        self.short = re.compile(r"(?<![A-Za-z0-9_-])(INV-)?(" + "|".join(map(re.escape, words or ["-"])) + r")-(\d{3,})(-b\d+|#\d+)?(?![A-Za-z0-9_-])")
        names = sorted((s for s in self.slugs if self.slugs[s] != s), key=len, reverse=True)
        self.slug = re.compile(r"(?<![A-Za-z0-9_-])(?:" + "|".join(map(re.escape, names)) + r")(?![A-Za-z0-9_]|-(?!img\d))") if names else None
        self.left = Counter()       # (file, old name, why) -> times
        self.where = ""

    # ---- one name ----

    def own(self, old, image=None, number=None):
        """The cases that the old name became itself (not those it was merged into)."""
        return self._pick([r for r in self.rows.get(old, ()) if not r["reason"].startswith("merged")], image, number)

    def new(self, old, image=None, number=None):
        """The cases that stand for the old name: its own, else the survivor."""
        return self.own(old, image, number) or self._pick(self.rows.get(old, ()), image, number)

    @staticmethod
    def _pick(rows, image, number):
        rows = [r for r in rows if r["new"] not in ("", REMOVED)]
        for key, value in (("old_image", image), ("number", None if number is None else str(number))):
            hit = [r for r in rows if value and r[key] == value]
            rows = hit or rows
        return list(dict.fromkeys(r["new"] for r in rows))

    def split(self, word):
        """(old name, number) of `ID`, `ID#n` or `ID-bn`."""
        m = re.fullmatch(r"(.*-\d{3,})(?:#|-b)(\d+)", word)
        return (m[1], int(m[2])) if m else (word, None)

    # ---- text ----

    def text(self, s, image=None, one=False, short=None):
        """s with today's names. one: code, where a name that is not exactly one case stays and is listed. short: `cases` or `rules`, what a name without
        the format stands for where both tracks have it; None lists it."""
        def full(m):
            if on_disk(m):
                return m[0] if behind_cases(m) else self._leave(m[0], "in a path")
            old, n = self.split(m[0])
            if old not in self.rows:
                return self._leave(m[0], "unknown")
            new = self.new(old, image, n)
            if not new:
                return self._leave(m[0], "removed")
            return new[0] if len(new) == 1 else self._leave(m[0], "several") if one else MANY.join(new)

        def brief(m):
            if on_disk(m):
                return m[0]
            old, n = self.brief(m, short)
            if old is None:
                return self._leave(m[0], n) if n else m[0]
            new = self.new(old, image, n)
            return new[0] if len(new) == 1 else self._leave(m[0], "several" if new else "removed" if old in self.rows else "unknown")

        s = self.short.sub(brief, self.full.sub(full, s))
        return self.slug.sub(lambda m: self.slugs[m[0]], s) if self.slug else s

    def brief(self, m, short):
        """(old name, number) that a match of a name without the format means; (None, why it stays) when that is open, (None, None) when it is none."""
        case, rule = f"{self.target}-{m[2]}-{m[3]}", f"{self.target}-INV-{m[2]}-{m[3]}"
        n = int(re.sub(r"\D", "", m[4])) if m[4] else None
        if m[1] or n is not None or short == "rules":
            return rule, n
        if short == "cases":
            return case, n
        known = [x for x in (case, rule) if x in self.rows]
        return (known[0], n) if len(known) == 1 else (None, "short name of a case and a rule" if known else None)

    def _leave(self, word, why):
        self.left[(self.where, word, why)] += 1
        return word

    def ids(self, cell):
        """The old names of a cell or string that holds nothing but names, else None."""
        parts = [x for x in re.split(r"[,;\s]+", cell.strip()) if x]
        return parts if parts and all(self.full.fullmatch(x) and self.split(x)[0] in self.rows for x in parts) else None

    # ---- tables ----

    def table(self, text, short=None):
        """A TSV: a row of a name goes to each of its own cases, or to the one of the row's image; a row of a removed name or image goes. (text, rows dropped)"""
        crlf = "\r\n" if "\r\n" in text else "\n"
        lines = text.replace("\r\n", "\n").split("\n")
        end = lines.pop() if lines and lines[-1] == "" else None
        if not lines:
            return text, 0
        head = lines[0].split("\t")
        at = next((i for i, h in enumerate(head) if h.lower() in IMAGE_COLUMNS), None)
        key = next((i for i, h in enumerate(head) if h.lower() in ("id", "case", "record", "invariant", "break")), None)
        out, dropped = [lines[0]], 0
        for line in lines[1:]:
            if line.startswith("#") or not line.strip():
                out.append(self.text(line, short=short))
                continue
            cells = line.split("\t")
            image = cells[at] if at is not None and at < len(cells) else None
            if image in self.gone:
                dropped += 1
                continue
            many = [None]
            if key is not None and key < len(cells):
                word, brief = self.full.fullmatch(cells[key].strip()), self.short.fullmatch(cells[key].strip())
                if word or brief:
                    old, n = self.split(word[0]) if word else self.brief(brief, short)
                    if old in self.rows:
                        many = self.own(old, image, n)
                        if not many:
                            dropped += 1
                            continue
            for name in many:
                row = []
                for i, c in enumerate(cells):
                    names = self.ids(c)
                    if i == key and name:
                        row.append(name)
                    elif names and i != at:
                        row.append(("," if ";" not in c else ";").join(dict.fromkeys(x for w in names for x in self.new(self.split(w)[0], image, self.split(w)[1]))))
                    else:
                        row.append(self.text(c, image, short=short))
                out.append("\t".join(row))
        return crlf.join(out + ([""] if end is not None else [])), dropped

    # ---- JSON ----

    def json(self, x, image=None, short=None):
        """The value with today's names: keys and lists of names lose the removed ones, a list or object of a name that became several has all."""
        if isinstance(x, str):
            return self.text(x, image, short=short)
        if isinstance(x, list):
            out = []
            for v in x:
                names = self.ids(v) if isinstance(v, str) else None
                if names and len(names) == 1:
                    old, n = self.split(names[0])
                    out += [y for y in self.new(old, image, n) if y not in out]
                else:
                    out.append(self.json(v, image, short))
            return out
        if isinstance(x, dict):
            out = {}
            for k, v in x.items():
                old, n = self.split(k)
                if self.full.fullmatch(k) and old in self.rows:
                    for y in self.own(old, image, n):
                        out[y] = self.json(v, image, short)
                elif k in self.gone:
                    continue
                else:
                    k2 = self.text(k, image, short=short)
                    out[k2] = self.json(v, self._image(k) or image, short)
            names = [k for k in out if re.fullmatch(self.target + r"-(VAL|DMG|GRD|CHK)-\w+-\d{3}", k)]
            return dict(sorted(out.items())) if names and len(names) == len(out) else out
        return x

    def _image(self, k):
        return k if k in self.slugs else None
