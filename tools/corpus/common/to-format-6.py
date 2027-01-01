#!/usr/bin/env python3
"""Converts a catalog of an older record format (cases.jsonl and invariants.jsonl) to record format 6. Once per format, before rename-cases.py.

Usage:
    to-format-6.py <fs> --table cases.tsv --disks disks.tsv --areas areas.tsv [--root DIR] [--out DIR]

  --table  what became of each old record: set case stays class cause kind bound disks merged_into reason sentence. `disks` holds the staying
           images of a staying record, `merged_into` a case or `<case>@<image>`; `<ID>-DMG` (or another class) is a further image of record <ID>,
           `<FS>-NEW-n` a case without a record.
  --disks  what became of each image: set disk stays serves ...
  --areas  area old structure: `old` holds the old area words (`SB`, `INV-SUPERBLOCK`) and, where a record belongs elsewhere than its word,
           whole old names, which win.
  --out    default <root>/.corpus-work/<fs>/format6; the catalog itself is not touched

Writes to --out: names.tsv, cases.jsonl, candidates.tsv, gaps.tsv, areas.tsv, writer-recipes.jsonl, variation.tsv, map.tsv, and report.txt with
what a person has to look at. Nothing is invented: what no input says is a row of gaps.tsv.
- Numbers go from 1 in each area, over all classes: old cases first, then rules, by their old numbers.
- One broken image is one case. A record with several staying ones becomes several; each but the first has a gap `mistake`, as their
  sentences must differ. A broken case in an image that holds more has a gap `split`.
- An image made for one case gets the case's name; one that several valid cases share is <fs>-val-<its old topic>.
- A record that goes is a `removed` candidate with its old name and reason. The older lists of forms without an image (pruned.tsv, reduced.tsv,
  planned.tsv, left-out.md, not-covered.md) become candidates too, each row or list item whole. Their paragraphs are `prose` lines of report.txt: a form
  that only a paragraph names is added by hand.
Exit 0 written, 1 with problems in the inputs (nothing written), 2 on a wrong call. Prints one line.
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook as cb  # noqa: E402
import renaming  # noqa: E402

KEEP = ("requires", "excludes", "files", "device", "reader_parameters", "lookup", "variants", "anchors", "open")
RESULT = {"reads-as-valid": "reads-as-valid", "warn-continue": "reads-as-valid", "goes-read-only": "reads-as-valid", "read-only-only": "reads-as-valid",
          "uses-redundant-copy": "reads-as-valid", "not-detected": "reads-as-valid", "error-on-access": "error-on-access", "refuses": "refuses"}
REMARK = {"warn-continue": "The reference reader logs a warning.", "goes-read-only": "The reference reader makes the volume read-only.",
          "read-only-only": "The reference reader opens it read-only.", "uses-redundant-copy": "The reference reader uses the second copy."}
WORDS = {"pointer-outside": "outside", "zero-size": "zero", "length-past": "past", "loop": "loop"}      # the table's own words, which win
KINDS = (("escape", r"name with|leads? out|out of (its|the) folder|\bname\b.*separator"), ("loop", r"\bloop|cycle"), ("zero", r"zero-size|zero|impossible|divisor"),
         ("outside", r"pointer-outside|outside|beyond"), ("past", r"length-past|length|count|size"))
BOUND = {"C": "container", "V": "volume", "W": "wrap"}
SLUG_MAX = 40


def aslist(x):
    return x if isinstance(x, list) else [] if x in (None, "") else [x]


def flat(x):
    return " ".join(str(x or "").split())


def words(x):
    return set(re.findall(r"[a-z0-9_]{2,}", json.dumps(x, ensure_ascii=False).lower()))


class Convert:
    def __init__(self, fs, root, table, disks, areas):
        self.fs, self.target, self.root = fs, fs.upper(), root
        self.cat, self.img = root / "catalog" / fs, root / "images" / fs
        self.problems, self.report, self.gaps = [], [], []
        self.old = {}
        for name in ("cases.jsonl", "invariants.jsonl"):
            p = self.cat / name
            for line in p.read_text(encoding="utf-8").splitlines() if p.is_file() else ():
                if line.strip():
                    r = json.loads(line)
                    self.old[r["id"]] = r
        self.table = [r for r in cb.table(table) if r["set"] == fs]
        self.disks = {r["disk"]: r for r in cb.table(disks) if r["set"] == fs}
        self.areas = cb.table(areas, cb.AREA_COLUMNS)
        self.area_of = {}
        for r in self.areas:
            for w in cb.listed(r["old"]):
                if w in self.area_of:
                    self.problems.append(f"areas: {w} is there twice")
                self.area_of[w] = r["area"]
        self.expect, self.edits = {}, {}
        for p in sorted(self.img.glob("*.manifest.json")):
            m = json.loads(p.read_text(encoding="utf-8"))
            for c in (m.get("expect") or {}).get("cases") or []:
                self.expect[(c["id"], m["fixture"])] = c
        self.locators = {r["structure"].casefold() for r in cb.table(self.cat / "locators.tsv")}

    # ---- which images, which numbers ----

    def base_id(self, case):
        """(old record, or None; the table's name for it)"""
        name = case.split(" (")[0].strip()
        m = re.fullmatch(r"(.+-\d{3,})-(DMG|GRD|CHK|VAL)", name)
        return (m[1] if m else name if name in self.old else None), name

    def area(self, name, old):
        word = (old or name)[len(self.target) + 1:].rsplit("-", 1)[0]
        for w in (name, old, word):
            if w in self.area_of:
                return self.area_of[w]
        self.problems.append(f"{name}: no area for {word} in the areas table")
        return "NONE"

    def owner(self, image):
        """The fixture that has the image: of an unlocked one the fixture whose image it reads."""
        owner = image.removesuffix("-unlocked")
        return owner if owner in self.disks else image

    def number(self, old, image):
        """The place of the image's break in the old record's list."""
        breaks = aslist((self.old.get(old) or {}).get("break"))
        if len(breaks) < 2:
            return 0
        tail = old[len(self.target) + 1:].lower().removeprefix("inv-")
        m = re.search(re.escape(tail) + r"(?:-b?(\d{1,2}))?$", image)
        if m:
            n = int(m[1] or 0)
            zero = any(re.search(re.escape(tail) + r"(-b?0)?$", d) for d in self.disks)
            n = n if zero or not m[1] else n - 1
            if n < len(breaks):
                return n
        edit = words((self.expect.get((old, image)) or {}).get("edit") or image)
        score = [len(edit & words(b)) / (len(words(b)) ** 0.5) for b in breaks]
        self.report.append(f"check: {old}: the break of {image} was taken as number {score.index(max(score))} by its words")
        return score.index(max(score))

    def plan(self):
        """self.new: [{id, old, name, row, image, number}], self.rows: names.tsv"""
        order = lambda r: ((x := self.base_id(r["case"]))[0] is None, "-INV-" in r["case"], x[1])  # noqa: E731
        made = []
        for r in sorted(self.table, key=order):
            old, name = self.base_id(r["case"])
            if r["stays"] != "yes":
                continue
            cls = r["class"].split("+")[0]
            if cls not in cb.CLASSES:
                self.problems.append(f"{name}: class {r['class']!r}")
                continue
            if "+" in r["class"]:
                self.report.append(f"check: {name} has classes {r['class']}; the first was taken")
            images = [d for d in cb.listed(r["disks"])]
            for d in images:
                if d not in self.disks:
                    self.problems.append(f"{name}: its image {d} is not in the table of images")
                elif self.disks[d]["stays"] != "yes":
                    self.problems.append(f"{name}: its image {d} does not stay")
            if cls == "VAL":
                made.append(dict(old=old, name=name, row=r, cls=cls, images=images, number=None, first=True))
            else:
                for i, d in enumerate(dict.fromkeys(self.owner(d) for d in images) or [None]):
                    number = self.number(old, d) if d and old and "-INV-" in old else None
                    made.append(dict(old=old, name=name, row=r, cls=cls, images=[d] if d else [], number=number, first=i == 0))
        last = Counter()
        for m in made:
            area = self.area(m["name"], m["old"])
            last[area] += 1
            m["area"], m["id"] = area, f"{self.target}-{m['cls']}-{area}-{last[area]:03d}"
        if max(last.values(), default=0) > 999:
            self.problems.append("an area has more than 999 cases")
        self.new = made
        self.images = self.name_images()
        return made

    def name_images(self):
        serves, out = defaultdict(list), {}
        second = {d: self.owner(d) for d in self.disks if self.owner(d) != d}
        for m in self.new:
            for d in dict.fromkeys(second.get(d, d) for d in m["images"]):
                serves[d].append(m)
        taken = set()
        for d, ms in sorted(serves.items()):
            if len(ms) == 1 and (ms[0]["cls"] != "VAL" or len({second.get(x, x) for x in ms[0]["images"]}) == 1):
                out[d] = ms[0]["id"].lower()
                taken.add(out[d])
        for d in sorted(serves):
            if d in out:
                continue
            topic = re.sub(r"(?<![a-z0-9])(?:inv-)?(?:" + "|".join(sorted({re.escape(o[len(self.target) + 1:].rsplit("-", 1)[0].lower().removeprefix("inv-")) for o in self.old},
                                                                             key=len, reverse=True)) + r")-\d{3,}(?:-b?\d+)?(?![a-z0-9])", "", d.removeprefix(self.fs + "-"))
            topic = re.sub(r"-+", "-", topic).strip("-") or "shared"
            out[d] = self.fit(topic, taken, SLUG_MAX - (len("-unlocked") if d in second.values() else 0))
            taken.add(out[d])
        for d, owner in second.items():      # an unlocked fixture is named after the one whose image it reads
            if owner in out and self.disks[d]["stays"] == "yes":
                out[d] = out[owner] + "-unlocked"
        for d, r in self.disks.items():
            if r["stays"] == "yes" and d not in out:
                self.problems.append(f"{d} stays and serves no case")
        return out

    def fit(self, topic, taken, most):
        head = f"{self.fs}-val-"
        name = topic
        while len(head + name) > most and "-" in name:
            name = name.rsplit("-", 1)[0]
        name = name[:most - len(head)]
        n, out = 2, head + name
        while out in taken:
            out = f"{head}{name[:most - len(head) - 1 - len(str(n))]}-{n}"
            n += 1
        return out

    def names(self):
        rows = []
        by_name = defaultdict(list)
        for m in self.new:
            by_name[m["name"]].append(m)
            for d in m["images"] or [""]:
                rows.append(dict(old=m["old"] or m["name"], number="" if m["number"] is None else m["number"], new=m["id"], old_image=d,
                                 new_image=self.images.get(d, ""), reason=""))
        served = {d for m in self.new for d in m["images"]}
        rows += [dict(old="", number="", new="", old_image=d, new_image=self.images[d], reason="") for d in self.images if d not in served]
        for r in self.table:
            if r["stays"] == "yes":
                continue
            _, name = self.base_id(r["case"])
            into, image = self.into(r, by_name)
            rows.append(dict(old=name, number="", new=into or "-", old_image="", new_image="", reason=("merged: " if into else "removed: ") + flat(r["reason"])))
        for d, r in self.disks.items():
            if d not in served and d not in self.images:
                rows.append(dict(old="", number="", new="-", old_image=d, new_image="", reason="removed: no case that stays needs the image"))
        self.rows = rows
        self.map = renaming.Map(self.target, rows)
        return rows

    def into(self, r, by_name):
        name, _, image = r["merged_into"].partition("@")
        name = name.strip()
        if not name:
            return "", ""
        hits = by_name.get(name) or [m for m in self.new if m["old"] == name]
        hits = [m for m in hits if image in m["images"]] or [m for m in self.new if m["old"] == name and image in m["images"]] or hits
        if not hits:
            self.problems.append(f"{r['case']}: merged into {r['merged_into']}, which does not stay")
            return "", ""
        return hits[0]["id"], image

    # ---- one record ----

    def gap(self, rid, field, note=""):
        self.gaps.append(dict(id=rid, field=field, note=flat(note)[:300]))

    def say(self, s, image=None):
        return self.map.text(flat(s), image)

    def link(self, old):
        new = self.map.new(old)
        return new[0] if new else None

    def record(self, m):
        old, row, rid, cls = self.old.get(m["old"]) or {}, m["row"], m["id"], m["cls"]
        image = m["images"][0] if m["images"] else None
        shown = next((self.expect[(m["old"], d)] for d in m["images"] if (m["old"], d) in self.expect), {})
        rule = "rule" in old
        brk = aslist(old.get("break"))
        place = m["number"] if m["number"] is not None else self.number(m["old"], image) if rule and image else 0      # a valid case names no break
        element = brk[place] if rule and brk else None
        rec = {"id": rid, "class": cls, "area": m["area"]}
        notes = [flat(old.get("notes"))]
        if rule:
            edit = shown.get("edit") or "; ".join(f"{e.get('field')} of {e.get('structure')} is {e.get('value')}" for e in (element or {}).get("edits") or [])
            rec["scenario"] = self.say(edit, image)
            notes.insert(0, "The rule it breaks: " + flat(old["rule"]).rstrip(".") + ".")
        else:
            rec["scenario"] = self.say(old.get("scenario"), image)
        said = re.match(r"Mistake: (.*?)(?:(?<=[.;]) |$)(?:Right(?: answer)?:.*)?", notes[-1]) if notes[-1].startswith("Mistake:") else None
        sentence = flat(row["sentence"]) or flat(shown.get("mistake")) or (said[1] if said else "")
        if m["first"]:
            rec["mistake"] = self.say(sentence, image)
        else:
            rec["mistake"] = ""
            self.gap(rid, "mistake", f"a further image of {m['old']}, whose sentence is: {self.say(sentence)}")
        rec["build"] = self.routes(old, element, image, rid)
        rec["expected"] = self.answer(m, old, shown, element, notes)
        if cls == "DMG":
            c = re.match(r"\s*([a-e])\b[:.,)]?\s*(.*)", row["cause"])
            rec["cause"] = {"kind": c[1] if c else "", "key": "", "written": self.say(c[2] if c else row["cause"]), "not_written": ""}
            rec["cause"] = {k: v for k, v in rec["cause"].items() if v}
            for k in ("kind", "key", "written", "not_written") + (("reference",) if c and c[1] == "e" else ()):
                if not rec["cause"].get(k):
                    self.gap(rid, f"cause.{k}")
        if cls == "GRD":
            rec["guard"] = self.guard(rid, row)
        if cls == "CHK":
            rec["check"] = self.check(rid, row)
        for k in KEEP:
            if old.get(k):
                rec[k] = self.settings(k, old[k], rid)
                if not rec[k]:
                    del rec[k]
        rec["pointers"] = [flat(p) for p in aslist(old.get("pointers"))] + ["example " + flat(p) for p in aslist(old.get("examples"))]
        rec["old"] = [m["old"] + (f"#{m['number']}" if m["number"] is not None and len(brk) > 1 else "")] if m["old"] else []
        text = " ".join(self.say(n, image) for n in notes if n)
        if text:
            rec["notes"] = text
        for k in ("scenario", "mistake"):
            if not rec[k] and not (k == "mistake" and not m["first"]):
                self.gap(rid, k)
        if not rec["pointers"]:
            self.gap(rid, "pointers")
        if not m["images"]:
            self.gap(rid, "image", "no image was made yet")
        elif cls != "VAL" and self.images[image] != rid.lower():
            self.gap(rid, "split", f"its image {self.images[image]} holds other cases too")
        if m["images"]:
            self.gap(rid, "readers", "the older format did not record who read the image")
        return {k: v for k, v in rec.items() if v not in ("", [], {})}

    def routes(self, old, element, image, rid):
        out, lacks = [], []
        for b in ([dict(element, by="field-edit")] if element else aslist(old.get("build"))):
            b = {k: v for k, v in b.items() if k in ("by", "writer", "options", "era", "how", "base", "edits", "checksum", "requires", "excludes")}
            b["how"] = self.say(b.get("how"), image)
            base = b.get("base")
            if base and base in self.map.rows:
                new = self.link(base)
                if new:
                    b["base"] = new
                else:
                    first = next(iter(aslist((self.old.get(base) or {}).get("build"))), {})
                    b["base"] = "fresh image"
                    b["how"] = flat(f"The base is what {base} was: {self.say(first.get('how')) or 'see its candidate'} {b['how']}")
            for k in ("requires", "excludes"):
                if k in b:
                    b[k] = self.settings(k, b[k], rid)
            for k in ("how", "writer", "era", "options") if b.get("by") == "writer" else ("how", "base", "edits", "checksum"):
                if b.get(k) in (None, "", []) and not (k == "options" and k in b) and f"build.{k}" not in lacks:
                    lacks.append(f"build.{k}")
            out.append({k: v for k, v in b.items() if v not in (None, "", {}) or k == "options"})
        for k in lacks:
            self.gap(rid, k)
        if not out:
            self.gap(rid, "build")
        return out

    def settings(self, key, value, rid):
        if key in ("requires", "excludes", "files"):
            out = []
            for v in value:
                if isinstance(v, dict) and v.get("case"):
                    new = self.link(v["case"])
                    if not new:
                        self.report.append(f"dropped: {key} names {v['case']}, which is no case any more")
                        continue
                    v = dict(v, case=new)
                if v not in out and not (isinstance(v, dict) and v.get("case") == rid):
                    out.append(v)
            return out
        return self.map.json(value)

    def answer(self, m, old, shown, element, notes):
        rid, cls = m["id"], m["cls"]
        said = old.get("expected") or {}
        out = {}
        reader = said.get("reader")
        seen = [reader] if isinstance(reader, str) else [e.get("action") for e in aslist(reader) if isinstance(e, dict) and e.get("element") in (None, m["number"])]
        got = shown.get("result") or next((RESULT[w] for w in seen if w in RESULT), "")
        out["result"] = got
        out["basis"] = shown.get("basis") if shown.get("basis") in cb.BASES else ""
        shows = [self.say(said.get("logical_effect"))] + [REMARK[w] for w in dict.fromkeys(seen) if w in REMARK]
        out["shows"] = " ".join(x for x in shows if x)
        where = [flat(f"{e.get('path')}: {e.get('action')}" + (f" ({e['depends_on']})" if e.get("depends_on") else "")) for e in aslist(reader) if isinstance(e, dict)]
        if where:
            notes.append("What the reference reader was expected to do: " + "; ".join(where) + ".")
        checks = [flat(f"{e.get('tool')}: {e.get('action')} {e.get('problem') or ''}") for e in aslist(said.get("checker")) if isinstance(e, dict)]
        if checks:
            notes.append("What the checker was expected to do: " + "; ".join(checks) + ".")
        for k in ("result", "basis"):
            if not out[k]:
                self.gap(rid, f"expected.{k}", "one program alone" if k == "basis" and got else "")
        if cls != "VAL":
            if got == "refuses":
                out["fails"] = "the volume"
            for k in ("fails", "still_reads"):
                if not out.get(k):
                    self.gap(rid, f"expected.{k}")
        if cls == "CHK" and self.check(None, m["row"]).get("kind") == "checksum":
            self.gap(rid, "expected.lenient_answer", "the values are in the manifest" if shown.get("lenient") else "")
        elif shown.get("lenient"):
            self.report.append(f"check: {rid}: its manifest has the answer of a reader with the mistake; say it in expected.lenient_answer where that helps")
        return {k: v for k, v in out.items() if v}

    def guard(self, rid, row):
        text = flat(row["kind"])
        word = re.search("|".join(WORDS), text, re.I)
        likely = [k for k, rx in KINDS if re.search(rx, text, re.I) and (row["bound"] not in BOUND or k in cb.BOUNDED)]
        kind = "escape" if row["bound"] == "name" else {"loop": "loop", "zero": "zero"}.get(row["bound"]) or (WORDS[word[0].lower()] if word else next(iter(likely), ""))
        if kind and row["bound"] in BOUND and kind not in cb.BOUNDED:
            self.report.append(f"check: {rid} is {kind} and the table gives it the bound {BOUND[row['bound']]}, which {kind} has not: {text}")
        structure = self.structure(text)
        out = {"structure": structure, "kind": kind}
        if kind in cb.BOUNDED:
            out["bound"] = BOUND.get(row["bound"], "")
        for k, v in list(out.items()):
            if not v:
                del out[k]
                self.gap(rid, f"guard.{k}", text)
        if structure and self.locators and structure.casefold() not in self.locators:
            self.gap(rid, "guard.structure", "no row of locators.tsv has this name")
        return out

    @staticmethod
    def structure(text):
        """The structure in the table's words: what stands before the word of the kind, or behind it."""
        word = r"(?:pointer-outside|length-past|zero-size|loop)"
        m = re.match(rf"{word}\s*[:(]?\s*(.*)", text, re.I) or re.match(rf"(.*?)[\s;:,(]*{word}\b", text, re.I)
        found = (m[1] if m else text) or text
        return flat(re.split(r"[(;:]|, ", found)[0]).strip(" .)")[:90]

    def check(self, rid, row):
        text = flat(row["kind"])
        m = re.match(r"(checksum|version|magic|unknown type|unknown|required feature|feature)\b\s*[:(]?\s*(.*?)\)?$", text, re.I)
        word = (m[1] if m else "").lower()
        kind = "checksum" if word == "checksum" else "magic" if word == "magic" else "unknown" if word else ""
        out = {"kind": kind, "of": (m[2] if m else text) or ("the volume" if kind == "magic" else "")}
        for k, v in list(out.items()):
            if not v:
                del out[k]
                if rid:
                    self.gap(rid, f"check.{k}", text)
        return out

    # ---- forms without an image ----

    def candidates(self):
        out, taken = [], set()

        def add(form, state, **more):
            form = flat(form)
            key = re.sub(r"[,\t]", " ", form)
            key = flat(key)[:90].rsplit(" ", 1)[0] if len(flat(key)) > 90 else flat(key)
            key = key or "form without words"
            n, k = 2, key
            while k.casefold() in taken or cb.key_fault(k):
                k, n = f"{key} ({n})", n + 1
            taken.add(k.casefold())
            row = dict.fromkeys(cb.CANDIDATE_COLUMNS, "")
            row.update(more, key=k, state=state, form=form)
            out.append(row)

        for r in sorted((r for r in self.table if r["stays"] != "yes"), key=lambda r: r["case"]):
            old, name = self.base_id(r["case"])
            rec = self.old.get(old) or {}
            into = next((x["new"] for x in self.rows if x["old"] == name and x["reason"].startswith("merged")), "")
            cls = r["class"].split("+")[0]
            add(self.say(rec.get("scenario") or rec.get("rule") or name), "removed", **{"class": cls if cls in cb.CLASSES else ""}, mistake=self.say(r["sentence"]),
                pointer=flat(next(iter(aslist(rec.get("pointers"))), "")), reason=self.say(r["reason"]), old=name, into=into)
        for file in ("pruned.tsv", "reduced.tsv"):
            for r in cb.table(self.cat / file):
                cols = list(r)
                low = {c.lower().split(" (")[0].split(":")[0]: c for c in cols}
                first = flat(r[cols[0]])
                form = flat(r.get(low.get("rule") or low.get("rule in one line") or low.get("form") or "", "")) or (first if file == "pruned.tsv" else "")
                kept = flat(r.get(low.get("kept instead") or low.get("kept_instead") or low.get("survivor") or "", ""))
                into = next((x for w in renaming.re.findall(self.map.full, kept) for x in self.map.new(self.map.split(w)[0])), "")
                why = flat(r.get(low.get("reason", ""), ""))
                brk = flat(r.get(low.get("break", ""), ""))
                named = re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{3,}(?:#\d+)?", first)
                add(self.say(form or f"{first}, a case of an earlier round"), "removed", reason=self.say("; ".join(x for x in (flat(r.get(low.get("class", ""), "")), why, f"kept: {kept}" if kept and not into else "", "" if named else first) if x)),
                    old=first + (f"#{brk}" if brk.isdigit() else "") if named else "", into=into)
        for r in cb.table(self.cat / "planned.tsv"):
            add(self.say("; ".join(f"{k}: {v}" for k, v in r.items() if v)), "wanted")
        for file in ("left-out.md", "not-covered.md"):
            p = self.cat / file
            for head, text, form in blocks(p.read_text(encoding="utf-8")) if p.is_file() else ():
                if not form:
                    self.report.append(f"prose: {file}: {head}: {text}")
                    continue
                cannot = re.search(r"cannot (be )?(buil|mak|made)|no (writer|tool|program|host) (we have|that|makes|can)|unbuildable|not buildable", f"{head} {text}", re.I)
                add(self.say(text), "cannot-build" if cannot else "open", reason=f"{file}: {head}" if head else file)
        return out

    # ---- the tables that name records ----

    def tables(self, cands):
        by_old = {r["old"]: r["into"] or r["key"] for r in cands if r["old"] and r["state"] == "removed"}
        lists = {}

        def names(cell):
            out = []
            for w in re.split(r"[,;\s]+", cell):
                old, n = self.map.split(w)
                if old in self.map.rows:
                    out += self.map.new(old, None, n) or [by_old.get(old, "")]
                elif w and w != "not-relevant":
                    self.report.append(f"unknown name in a table: {w}")
            return ",".join(dict.fromkeys(x for x in out if x))
        rows = []
        for r in cb.table(self.cat / "variation.tsv"):
            ids = names(r.get("ids", ""))
            kind = "n/a" if r["kind"] == "n/a" else "case" if any(cb.parse(x) for x in cb.listed(ids)) else "candidate"
            rows.append(dict(r, ids=ids, kind=kind, basis=self.say(r["basis"]), **{"class": self.say(r["class"])}))
        if rows:
            lists["variation.tsv"] = cb.table_text(cb.VARIATION_COLUMNS, rows)
        rows = [dict(r, cases=names(r.get("cases", "")), **{k: self.say(v) for k, v in r.items() if k not in ("list", "key", "cases")}) for r in cb.table(self.cat / "map.tsv")]
        if rows:
            lists["map.tsv"] = cb.table_text(cb.MAP_COLUMNS, rows)
        p = self.cat / "writer-recipes.jsonl"
        if p.is_file():
            out = []
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    r = {k: v for k, v in json.loads(line).items() if k in ("id", "what", "writer", "options", "pointers", "forms", "notes") and v not in (None, "")}
                    if json.loads(line).get("status") == "retired":
                        continue
                    out.append(self.map.json(r))
            lists["writer-recipes.jsonl"] = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out)
        return lists

    def run(self):
        missing = set(self.old) - {self.base_id(r["case"])[0] for r in self.table}
        self.problems += [f"{x} is in the catalog and not in the table" for x in sorted(missing)]
        self.plan()
        self.names()
        if self.problems:
            return {}
        recs = sorted((self.record(m) for m in self.new), key=lambda r: r["id"])
        cands = self.candidates()
        out = {"names.tsv": cb.table_text(cb.NAME_COLUMNS, self.rows), "cases.jsonl": "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs),
               "candidates.tsv": cb.table_text(cb.CANDIDATE_COLUMNS, cands), "gaps.tsv": cb.table_text(cb.GAP_COLUMNS, sorted(self.gaps, key=lambda g: (g["id"], g["field"]))),
               "areas.tsv": cb.table_text(cb.AREA_COLUMNS, self.areas)}
        out.update(self.tables(cands))
        left = [f"left: {w} ({why}) {n}x" for (_, w, why), n in sorted(self.map.left.items())]
        out["report.txt"] = "\n".join(self.report + left) + "\n"
        self.recs, self.cands = recs, cands
        return out


def blocks(text):
    """[(heading path, text, whether it is a list item or table row)] of a page: each list item, table row (`column: cell`) and paragraph whole."""
    out, heads, item, table, form = [], [], [], None, False

    def flush():
        nonlocal form
        if item:
            out.append((" / ".join(h for h in heads[1:] if h), flat(" ".join(item)), form))
            item.clear()
        form = False
    for line in text.splitlines():
        h = re.match(r"(#+)\s+(.*)", line)
        if h:
            flush()
            table = None
            del heads[len(h[1]) - 1:]
            heads += [""] * (len(h[1]) - 1 - len(heads)) + [h[2].strip()]
        elif line.lstrip().startswith("|"):
            flush()
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            if table is None:
                table = cells
            elif not all(re.fullmatch(r":?-+:?", c) for c in cells):
                item.append("; ".join(f"{a}: {b}" for a, b in zip(table, cells) if b))
                form = True
                flush()
        elif not line.strip():
            flush()
            table = None
        elif re.match(r"\s*([-*]|\d+\.)\s", line):
            flush()
            item.append(re.sub(r"^\s*([-*]|\d+\.)\s+", "", line))
            form = True
        else:
            item.append(line.strip())
    flush()
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fs")
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--disks", required=True, type=Path)
    ap.add_argument("--areas", required=True, type=Path)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if not (a.root / "catalog" / a.fs / "invariants.jsonl").is_file():
        print(f"error: {a.root / 'catalog' / a.fs} has no invariants.jsonl: nothing to convert", file=sys.stderr)
        return 2
    c = Convert(a.fs, a.root, a.table, a.disks, a.areas)
    files = c.run()
    if c.problems:
        for p in c.problems:
            print(f"error: {p}", file=sys.stderr)
        print(f"to-format-6 {a.fs}: {len(c.problems)} problem(s), nothing written")
        return 1
    out = a.out or a.root / ".corpus-work" / a.fs / "format6"
    out.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    n = Counter(r["class"] for r in c.recs)
    print(f"to-format-6 {a.fs}: {len(c.old)} records -> {len(c.recs)} cases ({', '.join(f'{n[k]} {k}' for k in cb.CLASSES)}), {len(c.cands)} candidates, {len(c.gaps)} gaps, "
          f"{len(c.images)} images named, {len(c.report)} line(s) to look at -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
