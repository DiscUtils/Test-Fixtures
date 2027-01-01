#!/usr/bin/env python3
"""Gives a format's cases and images their names of names.tsv, and puts the converted catalog in place. Once per format, after to-format-6.py.

Usage:
    rename-cases.py <fs> [--root DIR] [--from DIR] [--images DIR] [--rules GLOB]... [--cases GLOB]... [--apply]

  --from    what to-format-6.py wrote (default: <root>/.corpus-work/<fs>/format6)
  --images  the image store (default: the one of fixturelib.py); one that lacks an image is reported, and its file is not renamed
  --rules, --cases   which files mean a rule or a case with a name that lacks the format (`BOOT-006`), as globs of paths from the root. The tally
            rules, the tally plug-in and break-*.tsv mean rules anyway. In other files such a name is replaced only when one of the two exists.

Without --apply it writes the new files and a plan beside --from (rename/), changes nothing else, and prints what it would do. --apply carries out
exactly that plan: a file that is neither as before nor as after stops it, one that is as after is done already, so a run that was cut off is
repeated. Nothing is deleted: what goes is moved to .corpus-work/<fs>/removed/; image files of removed fixtures stay in the store and are listed.

What changes, and what does not:
  - catalog/<fs>: the converted files replace the old records and lists; designs/ get new names, `slug`, `case` tags and texts; every other text file has
    its names replaced. A design's commands stay as they were run, but for the names of files that belong to a design.
  - images/<fs>: names of files; in the manifest names, classes and the hashes of the sidecars; in the build record `fixture`, `built_as` (the
    old name, which seeds the contents) and `base_fixture`, never a line of the log; in the view `fixture`, in the dump its first line and its `$` lines, in
    the tally the cases and the files' names.
  - .claude/skills/corpus-<fs> and tools/corpus/common/tally_<fs>.py: names, where one name stands for one case.
  - never: the bytes of an image, and names that are on a disk (`/cases/<old name>`); names.tsv says whose they are.
Afterwards: make the derived files again (`tally.py rematch`, `expect.py images/<fs>`, which adds the limits, `candidates.py <fs> report` for
not-covered.md, checklist, coverage, facts, plan), then run lint-catalog.py --images, lint-fixture.py and verify-manifest.py.
Releases: the published files still have the old names, so upload the new ones (`publish.py --upload`) before the manifests are pushed. The plan's `assets` lists
the old ones; in a release that would pass GitHub's 1,000 files they have to go first, which only the user decides.
rename/left.tsv lists each old name that stayed: file, name, why, times.
Exit 0 done or could be done, 1 when something stands in the way, 2 on a wrong call. Prints a few lines.
"""
import argparse
import fnmatch
import hashlib
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook as cb  # noqa: E402
import fixturelib as fl  # noqa: E402
import renaming  # noqa: E402

GONE = ("invariants.jsonl", "case-rules.tsv", "pruned.tsv", "reduced.tsv", "planned.tsv", "left-out.md", "not-covered.md", "renumbered.tsv")
RULES = ("catalog/*/tally-rules.tsv", "catalog/*/break-*.tsv", "tools/corpus/common/tally_*.py")
SCHEMAS = {"manifest": "fixture-manifest-7", "build": "fixture-build-5"}
SIDECARS = (".manifest.json", ".build.json", ".readme.md", ".view.jsonl", ".dump.txt", ".tally.json", ".keys.json", ".proofs.json")
DECIDES = ("seed", "configuration", "source", "steps", "writers", "content_stream", "closed", "base_fixture")      # as phase2/stale.py


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def design_hash(design):
    part = {k: design[k] for k in DECIDES if k in design}
    for k in ("source", "steps"):
        if k in part:
            part[k] = [{a: b for a, b in s.items() if a not in ("case", "may_fail")} for s in part[k] or []]
    return hashlib.sha256(json.dumps(part, sort_keys=True).encode()).hexdigest()


class Rename:
    def __init__(self, a):
        self.fs, self.root, self.store = a.fs, a.root, a.images
        self.src = a.source
        self.work = self.src.parent / "rename"
        self.new = self.work / "new"
        self.rows = cb.table(self.src / "names.tsv", cb.NAME_COLUMNS)
        self.map = renaming.Map(a.fs, self.rows)
        self.pairs = {(r["old"], r["old_image"]) for r in self.rows if r["new"] not in ("", "-")}
        self.rules, self.cases = list(RULES) + a.rules, a.cases
        self.files, self.moved, self.images, self.problems, self.notes = [], [], [], [], Counter()
        self.design_hashes, self.assets = {}, set()

    # ---- the plan's entries ----

    def rel(self, p):
        return p.relative_to(self.root).as_posix()

    def put(self, old, new, data):
        """The file `new` gets `data` (bytes, or a path of the staging folder) in place of `old` (None: it is new)."""
        to = self.new / new
        if isinstance(data, bytes):
            if old == new and (self.root / old).read_bytes() == data:
                return
            to.parent.mkdir(parents=True, exist_ok=True)
            to.write_bytes(data)
        self.files.append([old, new, digest(self.root / old) if old else None, digest(to)])

    def gone(self, p):
        self.moved.append([self.rel(p), digest(p)])

    def short(self, rel):
        return "rules" if any(fnmatch.fnmatch(rel, g) for g in self.rules) else "cases" if any(fnmatch.fnmatch(rel, g) for g in self.cases) else None

    @staticmethod
    def dumps(x, like):
        """x as JSON in the form of the text `like`."""
        for indent in (2, 1, 4, None):
            for ascii_ in (False, True):
                for end in ("\n", ""):
                    if json.dumps(json.loads(like), indent=indent, ensure_ascii=ascii_) + end == like:
                        return json.dumps(x, indent=indent, ensure_ascii=ascii_) + end
        plain = json.dumps(x, indent=2, ensure_ascii=False) + "\n"
        try:
            plain.encode("utf-8")
        except UnicodeEncodeError:      # a name that is no valid text (NTFS: half a surrogate pair) can only stand escaped
            return json.dumps(x, indent=2) + "\n"
        return plain

    # ---- text files ----

    def one_text(self, p, code=False):
        rel = self.rel(p)
        self.map.where = rel
        try:
            text = p.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            return None
        if text.startswith("version https://git-lfs"):
            self.problems.append(f"{rel} is a git LFS pointer: fetch it first")
            return None
        short = self.short(rel)
        if code:
            new = self.map.text(text, one=True, short=short)
        elif p.suffix == ".tsv":
            new, n = self.map.table(text, short)
            self.notes["rows of removed names dropped"] += n
        elif p.suffix == ".jsonl":
            new = "".join((json.dumps(self.map.json(json.loads(x), short=short), ensure_ascii=False) if x.strip() else x) + "\n" for x in text.splitlines())
        elif p.suffix == ".json":
            value = json.loads(text)
            changed = self.map.json(value, short=short)
            new = text if changed == value else self.dumps(changed, text)
        else:
            new = self.map.text(text, short=short)
        return new.encode("utf-8")

    def file_name(self, name):
        """A file's name with its slug, or its case name, as of today; None for one of a removed fixture."""
        stem = name.split(".", 1)[0]
        m = re.fullmatch(r"(.*?)(-img\d+)?", stem)
        for s, tail in ((stem, ""), (m[1], m[2] or "")):
            if s in self.map.slugs:
                return self.map.slugs[s] + tail + name[len(stem):]
            if s in self.map.gone:
                return None
        new = self.map.own(stem) if self.map.full.fullmatch(stem) else None
        if new is None or stem not in self.map.rows:
            return name
        return new[0] + name[len(stem):] if new else None

    def catalog(self):
        cat = self.root / "catalog" / self.fs
        put = {p.name for p in self.src.iterdir() if p.is_file() and p.name != "report.txt"}
        for p in sorted(self.src.iterdir()):
            if p.name in put:
                old = cat / p.name
                self.put(self.rel(old) if old.is_file() else None, self.rel(old), p.read_bytes())
        for p in sorted(x for x in cat.rglob("*") if x.is_file()):
            rel, part = self.rel(p), p.relative_to(cat).parts
            if len(part) == 1 and part[0] in put:
                continue
            if rel.endswith("/case-rules.tsv") and len(part) == 1:
                self.map.where = rel
                text, n = self.map.table(p.read_bytes().decode("utf-8"), "rules")
                self.put(None, self.rel(cat / "tally-rules.tsv"), text.encode("utf-8"))
            if len(part) == 1 and part[0] in GONE:
                self.gone(p)
                continue
            name = self.file_name(p.name) if len(part) > 1 else p.name
            if name is None:
                self.gone(p)
                continue
            if part[0] == "designs" and p.suffix == ".json" and p.stem in self.map.slugs:
                data = self.design(p)
            elif part[0] == "designs" and p.suffix != ".json":
                data = p.read_bytes()       # what a step writes on the disk
            else:
                data = self.one_text(p)
                data = p.read_bytes() if data is None else data
            self.put(rel, self.rel(p.with_name(name)), data)

    def design(self, p):
        slug, text = p.stem, p.read_bytes().decode("utf-8")
        self.map.where = self.rel(p)
        d = json.loads(text)
        beside = {x.name for x in p.parent.iterdir() if x.suffix != ".json"}

        def files(x):       # commands stay, but for the names of files in designs/
            if isinstance(x, str):
                return re.sub(r"[a-z0-9][a-z0-9-]*\.[A-Za-z0-9_.-]+", lambda m: (self.file_name(m[0]) or m[0]) if m[0] in beside else m[0], x)
            return [files(v) for v in x] if isinstance(x, list) else {k: files(v) for k, v in x.items()} if isinstance(x, dict) else x
        out = {}
        for k, v in d.items():
            if k == "slug":
                out[k] = self.map.slugs[slug]
            elif k in ("steps", "source"):
                out[k] = []
                for s in v or []:
                    s = {a: b if a == "case" else files(b) for a, b in s.items()}
                    if s.get("case"):
                        s["case"] = [n for c in s["case"] for n in self.here(c, slug)]
                        if not s["case"]:
                            del s["case"]
                    out[k].append(s)
            elif k == "base_fixture":
                out[k] = dict(v, slug=self.map.slugs.get(v.get("slug"), v.get("slug"))) if isinstance(v, dict) else self.map.slugs.get(v, v)
            elif k in DECIDES or k in ("content", "break_steps"):
                out[k] = files(v)
            else:
                out[k] = self.map.json(v, slug)
        self.design_hashes[slug] = (design_hash(d), design_hash(out))
        return self.dumps(out, text).encode("utf-8")

    def here(self, old, slug):
        """The cases of an old name that this fixture is an image of. A broken one is only the one with this image."""
        old, n = self.map.split(old)
        slug = next((s for s in (slug, slug.removesuffix("-unlocked")) if (old, s) in self.pairs), slug)      # an unlocked fixture reads its owner's image
        new = self.map.own(old, slug, n)
        return [x for x in new if not cb.is_broken(x) or (old, slug) in self.pairs]

    # ---- the files beside the images ----

    def sidecars(self):
        img = self.root / "images" / self.fs
        slugs = sorted(p.name[:-len(".manifest.json")] for p in img.glob("*.manifest.json"))
        for slug in slugs:
            mine = [img / (slug + x) for x in SIDECARS if (img / (slug + x)).is_file()]
            new = self.map.slugs.get(slug)
            if slug in self.map.gone:
                for p in mine:
                    self.gone(p)
                continue
            if new is None:
                self.problems.append(f"{slug} has a manifest and no row in names.tsv")
                continue
            made = {}
            for p in mine:
                if not p.name.endswith(".manifest.json"):
                    to = self.rel(p.with_name(new + p.name[len(slug):]))
                    self.sidecar(p, slug, new, self.new / to)
                    self.put(self.rel(p), to, None)
                    made[p.name] = self.new / to
            p = img / f"{slug}.manifest.json"
            self.put(self.rel(p), self.rel(p.with_name(new + ".manifest.json")), self.manifest(p, slug, new, made))
        for s in sorted(set(self.map.slugs) - set(slugs)):
            self.problems.append(f"{s} is in names.tsv and has no manifest")

    def owner_file(self, name):
        """A file's name that starts with a fixture's slug, that fixture's own or another's."""
        return self.file_name(name) or name

    def sidecar(self, p, slug, new, to):
        to.parent.mkdir(parents=True, exist_ok=True)
        kind = p.name[len(slug):]
        self.map.where = self.rel(p)
        if kind in (".view.jsonl", ".dump.txt"):
            with open(p, "rb") as f, open(to, "wb") as g:
                first = f.readline().decode("utf-8")
                named = json.loads(first).get("fixture") if kind == ".view.jsonl" else first.removeprefix("# fixture:").strip()
                now = re.sub(r'("fixture"\s*:\s*")' + re.escape(slug) + '"', lambda m: f'{m[1]}{new}"', first, count=1) if kind == ".view.jsonl" else first.replace(slug, new, 1)
                g.write(now.encode("utf-8"))
                if named != slug or now == first and new != slug:
                    self.problems.append(f"{p.name}: its first line does not name the fixture")
                for line in f if kind == ".dump.txt" else ():
                    if line.startswith(b"$ "):
                        line = self.map.slug.sub(lambda m: self.map.slugs[m[0]], line.decode("utf-8", "surrogateescape")).encode("utf-8", "surrogateescape") if self.map.slug else line
                    g.write(line)
                shutil.copyfileobj(f, g, 1 << 22)
            return
        text = p.read_bytes().decode("utf-8")
        if kind == ".readme.md":
            to.write_bytes(self.map.text(text, slug).encode("utf-8"))
            return
        d = json.loads(text)
        d["fixture"] = new
        if kind == ".build.json":
            out = {}
            for k, v in d.items():
                out[k] = v
                if k == "catalog":
                    out["built_as"] = d.get("built_as") or slug
            d = out
            d["$schema"] = d["$schema"].replace("fixture-build-4", SCHEMAS["build"])
            before, after = self.design_hashes.get(slug, (None, None))
            if d.get("design") and d["design"] == before:
                d["design"] = after
            if d.get("base_fixture"):
                b = d["base_fixture"]
                d["base_fixture"] = dict(b, slug=self.map.slugs.get(b["slug"], b["slug"]))
            if "note" in d:
                d["note"] = self.map.text(d["note"], slug)
        elif kind == ".tally.json":
            for v in (d.get("cases") or {}).values():
                if isinstance(v, dict) and v.get("file"):
                    v["file"] = self.owner_file(v["file"])
            d["cases"] = dict(sorted((n, v) for k, v in (d.get("cases") or {}).items() for n in self.map.own(k, slug)))
            for e in d.get("images") or []:
                e["file"] = self.owner_file(e["file"])
        elif kind == ".proofs.json":
            d = dict(self.map.json({k: v for k, v in d.items() if k != "fixture"}, slug), fixture=new)
        to.write_bytes(self.dumps(d, text).encode("utf-8"))

    def manifest(self, p, slug, new, made):
        text = p.read_bytes().decode("utf-8")
        self.map.where = self.rel(p)
        m = json.loads(text)
        m["fixture"] = new
        m["$schema"] = m["$schema"].replace("fixture-manifest-6", SCHEMAS["manifest"])
        for e in m.get("images") or []:
            was, e["file"] = e["file"], self.owner_file(e["file"])
            if e.get("published"):
                self.assets.add(e["published"]["path"])
                e["published"]["path"] = e["published"]["path"].replace(was, e["file"])
            if (was, e["file"], e["sha256"]) not in self.images and was != e["file"]:
                self.images.append((was, e["file"], e["sha256"]))
        for part in ("views", "dumps", "tally"):
            for e in m.get(part) or []:
                at = made.get(e["file"])
                if at is None:
                    self.problems.append(f"{p.name}: {e['file']} is not there")
                    continue
                e.update(file=at.name, bytes=at.stat().st_size, sha256=digest(at))
                if e.get("keys"):
                    e["keys"] = self.owner_file(e["keys"])
                if e.get("published"):          # its published file is of the old text
                    self.assets.add(e.pop("published")["path"])
        x = m.get("expect") or {}
        cases = []
        for c in x.get("cases") or []:
            for n in self.here(c["id"], slug):
                cases.append({"id": n, "class": cb.class_of(n), **{k: self.owner_file(v) if k == "file" else self.map.text(v, slug) if isinstance(v, str) and k not in ("result", "basis", "unproven") else v
                                                                   for k, v in c.items() if k not in ("id", "class")}})
            if not self.here(c["id"], slug):
                self.notes["cases taken out of a manifest"] += 1
        if "cases" in x:
            x["cases"] = sorted(cases, key=lambda c: c["id"])
        owner = slug.removesuffix("-unlocked")
        left = {c["id"] for c in cases} or {r["new"] for r in self.rows if r["old_image"] == owner and cb.parse(r["new"])}
        for part in ("right", "linux", "not_compared"):
            if isinstance(x.get(part), list):
                keep = []
                for e in x[part]:
                    if isinstance(e, dict) and e.get("case"):
                        now = self.here(e["case"], slug)       # an unlocked fixture may name cases and hold none itself
                        now = [n for n in now or self.map.new(e["case"], slug) if now or n in left] or sorted(left)[:1]
                        if not now:
                            self.problems.append(f"{p.name}: a correction names {e['case']}, and the fixture has no case left")
                            continue
                        if not self.here(e["case"], slug):
                            self.notes["corrections given to another case of the image"] += 1
                        e = dict(e, case=now[0])
                    keep.append(e)
                x[part] = keep
        return self.dumps(m, text).encode("utf-8")

    def tools(self):
        for g in (f".claude/skills/corpus-{self.fs}/**/*", f"tools/corpus/common/tally_{self.fs}.py"):
            for p in sorted(self.root.glob(g)):
                if p.is_file() and "__pycache__" not in p.parts:
                    data = self.one_text(p, code=True)
                    if data is not None:
                        self.put(self.rel(p), self.rel(p), data)

    # ---- the plan ----

    def plan(self):
        if self.new.exists():
            shutil.rmtree(self.new)
        self.work.mkdir(parents=True, exist_ok=True)
        self.catalog()
        self.sidecars()
        self.tools()
        twice = [n for n, k in Counter(x[1] for x in self.files).items() if k > 1]
        self.problems += [f"two files become {n}" for n in twice]
        olds, moved = {x[0] for x in self.files}, {x[0] for x in self.moved}
        self.problems += [f"{new} is there and stays" for _, new, _, _ in self.files if (self.root / new).is_file() and new not in olds | moved]
        try:
            files, images = ordered(self.files), ordered([list(x) for x in self.images])
        except ValueError as e:
            files, images = self.files, self.images
            self.problems.append(str(e))
        here = [x for x in images if fl.is_kept(self.store / x[0])]
        for x in here:
            if fl.sha256_file(self.store / x[0]) != x[2]:
                self.problems.append(f"{x[0]} is not the image of its manifest")
        dropped = [p.name for p in sorted(self.store.iterdir()) if re.sub(r"-img\d+\..*$", "", p.name) in self.map.gone] if self.store.is_dir() else []
        plan = {"names": digest(self.src / "names.tsv"), "problems": self.problems, "files": files, "moved": self.moved, "images": here, "images_of_removed": dropped, "assets": sorted(self.assets)}
        (self.work / "plan.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
        rows = [dict(file=f, name=w, why=y, times=n) for (f, w, y), n in sorted(self.map.left.items())]
        (self.work / "left.tsv").write_text(cb.table_text(("file", "name", "why", "times"), rows), encoding="utf-8", newline="\n")
        for x in self.problems[:40]:
            print(f"error: {x}")
        why = Counter()
        for r in rows:
            why[r["why"]] += r["times"]
        print(f"rename-cases {self.fs}: {len(files)} file(s) change, {sum(a is not None and a != b for a, b, _, _ in files)} of them get a new name; {len(self.moved)} go; "
              f"{len(images)} image file(s) get a new name, {len(images) - len(here)} of them not in the store here; {len(dropped)} image file(s) of removed fixtures stay in the store")
        print("  " + "; ".join([f"{n} {k}" for k, n in sorted(self.notes.items())] + [f"{n} name(s) left ({k})" for k, n in sorted(why.items())]) + f". {self.work / 'left.tsv'}")
        print(f"  {len(self.problems)} problem(s). Plan: {self.work / 'plan.json'}")
        return 1 if self.problems else 0

    def apply(self):
        at = self.work / "plan.json"
        plan = json.loads(at.read_text(encoding="utf-8")) if at.is_file() else None
        if not plan or plan["names"] != digest(self.src / "names.tsv") or plan["problems"]:
            print("error: no plan without problems for this names.tsv: run it without --apply first")
            return 1
        # every file is looked at before the first change
        takes = {x[0] for x in plan["files"]} | {x[0] for x in plan["moved"]}
        keep = self.src.parent / "removed"
        for old, new, before, after in plan["files"]:
            a, b = self.root / (old or new), self.root / new
            if not (b.is_file() and digest(b) == after) and not (old and a.is_file() and digest(a) == before) and not (old is None and (not b.exists() or new in takes)):
                print(f"error: {old or new} is neither as before nor as after: nothing is done")
                return 1
        done = 0
        for old, sha in plan["moved"]:
            a = self.root / old
            if a.is_file() and digest(a) == sha:
                (keep / old).parent.mkdir(parents=True, exist_ok=True)
                shutil.move(a, keep / old)
                done += 1
        for old, new, before, after in plan["files"]:
            a, b = self.root / (old or new), self.root / new
            if b.is_file() and digest(b) == after:
                if old and a != b and a.is_file() and digest(a) == before:
                    a.unlink()
                continue
            if b.exists() and a != b:
                print(f"error: {new} is in the way of {old}")
                return 1
            b.parent.mkdir(parents=True, exist_ok=True)
            tmp = b.with_name(b.name + ".new")
            shutil.copyfile(self.new / new, tmp)
            tmp.replace(b)
            if old and a != b:
                a.unlink()
            done += 1
        for old, new, sha in plan["images"]:
            a, b = fl.kept(self.store / old), fl.kept(self.store / new)
            if a is None and b:
                continue
            if a is None or b:
                print(f"error: {new} is in the way of {old} in the store" if b else f"error: {old} is no longer in the store")
                return 1
            a.rename(a.with_name(a.name.replace(old, new, 1)))        # packed (.zst) or not
            done += 1
        print(f"rename-cases {self.fs}: {done} file(s) changed, renamed or moved; what went is in {keep}")
        return 0


def ordered(moves):
    """The moves (old, new, ...) so that each target is free when its turn comes; ValueError on a ring."""
    left = {m[0] or f"\0{m[1]}": list(m) for m in moves}
    waits, out = {}, []
    for k, m in left.items():
        if m[1] != k and m[1] in left:
            waits.setdefault(m[1], []).append(k)
    ready = [k for k, m in left.items() if m[1] == k or m[1] not in left]
    while ready:
        k = ready.pop(0)
        out.append(left.pop(k))
        ready += waits.pop(k, [])
    if left:
        raise ValueError(f"a ring of names: {', '.join(list(left)[:4])}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fs")
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    ap.add_argument("--from", dest="source", type=Path)
    ap.add_argument("--images", type=Path)
    ap.add_argument("--rules", action="append", default=[], metavar="GLOB")
    ap.add_argument("--cases", action="append", default=[], metavar="GLOB")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    a.root = a.root.resolve()
    a.source = (a.source or a.root / ".corpus-work" / a.fs / "format6").resolve()
    if not (a.source / "names.tsv").is_file():
        print(f"error: {a.source} has no names.tsv: run to-format-6.py first", file=sys.stderr)
        return 2
    if a.images is None:
        a.images = fl.image_dir(a.fs)
    r = Rename(a)
    return r.apply() if a.apply else r.plan()


if __name__ == "__main__":
    sys.exit(main())
