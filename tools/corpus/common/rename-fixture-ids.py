#!/usr/bin/env python3
"""Carry a finished catalog renumbering (renumber.py) over to what Phase 2 made from the old IDs: designs, lists, scripts, the records beside the
images, and the images' own file names. The bytes of an image never change.

Usage:
    rename-fixture-ids.py <fs> MAP [--short GLOB]... [--exclude GLOB]... [--also GLOB]... [--images DIR] [--unmapped FILE] [--apply]

  MAP          renumber.py's id-map.tsv: old, new, kind (renamed, successor, neutral, dangling)
  --short      files that name records without the format's prefix too (`SNAP-004` for LVM-SNAP-004), such as recipes
  --exclude    tracked files to leave alone: the catalog files that come from the renumbered catalog itself
  --also       files that git does not track, to rename in as well (the records of images not committed yet are taken anyway)
  --images     the image store (default: the one of fixturelib.py)
  --unmapped   a list of the designs with a case whose record is gone (`-`) or was merged into another (`successor`): id, new, kind, designs
Without --apply it writes nothing but the plan and that list, and prints what it would do.

What it does, everything worked out before the first write:
  - each ID in one pass over the old text, token-exact, so that a freed number that is used again is never renamed twice;
  - a slug that has the ID of a case of its own in it (`lvm-inv-snap-004-1`) gets the new number: the design's name, its records, its image
    files, and every mention of that slug;
  - a name that stands on a disk stays as it is: what follows `/cases/` (up to the next `/`), and lower-case names. disk-names.tsv in the
    catalog folder then has a row for each case whose name on disk is no longer that of its ID: `id`, `name` (as the old ID was written there,
    in lower case, without the format's prefix). The format's plug-in reads it where it looks for a case's own objects;
  - an object whose keys are IDs in order, and the rows of a TSV in the order of their first cell, are in that order again afterwards. A key whose
    record is gone is dropped with its value (a tally's); in any other place the old ID stays, and is reported as `left`;
  - the size and SHA-256 that a manifest has of its fixture's other records are worked out again. Those of the images are compared, and must be
    those of the files.
The plan (.corpus-work/<fs>/rename-plan.json) holds the SHA-256 of every file before and after, and the map's. --apply runs exactly the plan of the
last dry run: a file that is neither as before nor as after stops it, and one that is as after is done already, so a run that was cut off can be
repeated and no file is renamed twice.
Exit: 0 done (or: could be done), 1 when something stands in the way, 2 on a wrong call.
"""
import argparse
import fnmatch
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixturelib as fl  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
RECORDS = (".build.json", ".tally.json", ".manifest.json", ".readme.md", ".dump.txt", ".view.jsonl", ".keys.json", ".proofs.json")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def big_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


class Renamer:
    def __init__(self, fs, rows):
        self.pre = fs.split("-")[0].upper() + "-"
        self.to = {o: (n, k) for o, n, k in rows}
        self.live = {n for n, k in self.to.values() if k == "renamed"}
        kinds = sorted({o[len(self.pre):].rsplit("-", 1)[0] for o in self.to if o.startswith(self.pre)}, key=len, reverse=True)
        tail = "(?:" + "|".join(map(re.escape, kinds)) + r")-\d+(?![A-Za-z0-9_])"
        self.full = re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(self.pre) + tail)
        self.any = re.compile(r"(?<![A-Za-z0-9_-])(?:" + re.escape(self.pre) + ")?" + tail)
        self.slugs = {}
        self.left = Counter()

    def one(self, m, where):
        old = m[0] if m[0].startswith(self.pre) else self.pre + m[0]
        if m.string[max(0, m.start() - 7):m.start()] == "/cases/":
            return m[0]
        new, kind = self.to.get(old, ("-", "unknown"))
        if new == "-":
            self.left[(where, old, kind)] += 1
            return m[0]
        return new if m[0].startswith(self.pre) else new[len(self.pre):]

    def text(self, s, where, short=False):
        s = (self.any if short else self.full).sub(lambda m: self.one(m, where), s)
        if self.slugs:
            s = self.slug_re.sub(lambda m: self.slugs[m[0]], s)
        return s

    def set_slugs(self, slugs):
        self.slugs = slugs
        if slugs:
            self.slug_re = re.compile(r"(?<![A-Za-z0-9_-])(?:" + "|".join(sorted(map(re.escape, slugs), key=len, reverse=True)) + r")(?![A-Za-z0-9_]|-(?!img\d))")

    def slug_of(self, slug, ids):
        """The slug with the new number of the one case of `ids` whose ID stands in it, else None."""
        for old in sorted(ids, key=len, reverse=True):
            tail = old[len(self.pre):].lower()
            m = re.search(r"(?<![a-z0-9])" + re.escape(tail) + r"(?![0-9a-z])", slug)
            new = self.to.get(old, ("-",))[0]
            if m and new != "-":
                return slug[:m.start()] + new[len(self.pre):].lower() + slug[m.end():]
        return None

    # ---- order ----

    def is_ids(self, keys):
        return len(keys) > 1 and all(self.full.fullmatch(k) for k in keys)

    def json(self, before, after, where):
        """The changed text of a JSON file, with its ID keys in order again; the text as it is when nothing needs it."""
        old = json.loads(before)
        dropped = []

        def go(x):
            if isinstance(x, list):
                return [go(v) for v in x]
            if not isinstance(x, dict):
                return self.text(x, None) if isinstance(x, str) else x
            keys = list(x)
            ids = keys and all(self.full.fullmatch(k) for k in keys)
            out = {}
            for k, v in x.items():
                if ids and self.to.get(k, ("-",))[0] == "-":
                    dropped.append(k)
                    continue
                n = self.text(k, None)
                if n in out:
                    if self.to[k][1] != "successor" and out[n] != go(v):
                        raise SystemExit(f"error: {where}: two keys become {n}")
                    continue
                out[n] = go(v)
            return dict(sorted(out.items())) if ids and keys == sorted(keys) else out
        saved, self.left = self.left, Counter()
        new = go(old)
        self.left = saved
        for k in dropped:
            for w, o, kind in [x for x in self.left if x[0] == where and x[1] == k]:
                self.left[(w, o, kind)] -= 1
                if self.left[(w, o, kind)] <= 0:
                    del self.left[(w, o, kind)]
        if json.dumps(new) == json.dumps(json.loads(after)):
            return after
        for indent in (1, 2, 4, None):
            for ascii_ in (False, True):
                for end in ("\n", ""):
                    form = lambda x: json.dumps(x, indent=indent, ensure_ascii=ascii_) + end  # noqa: E731,B023
                    if form(old) == before:
                        return form(new)
        raise SystemExit(f"error: {where}: its IDs are out of order and the file has no form that json.dumps writes")

    def tsv(self, before, after):
        a, b = before.split("\n"), after.split("\n")
        end = [""] if a[-1] == "" else []
        a, b = a[:len(a) - len(end)], b[:len(b) - len(end)]
        for col in (0, 1):      # by the first cell, or by the two
            key = lambda r: r.split("\t")[:col + 1]  # noqa: E731,B023
            if len(a) > 2 and [key(r) for r in a[1:]] == sorted(key(r) for r in a[1:]):
                b = b[:1] + sorted(b[1:], key=key)
                break
        return "\n".join(b + end)


def run_plan(plan, store):
    done = 0
    for old, new, before, after, text in plan["files"]:
        a, b = REPO / old, REPO / new
        have = sha(b.read_bytes()) if b.is_file() else None
        if have == after and (a == b or not a.is_file() or sha(a.read_bytes()) != before):
            continue
        if not a.is_file() or sha(a.read_bytes()) != before:
            raise SystemExit(f"error: {old} is neither as before nor as after: nothing further is done")
        # a slug whose new name is another's old one: that one goes first (the plan is in that order)
        if a != b and b.exists():
            raise SystemExit(f"error: {new} is in the way of {old}")
        b.write_bytes(text.encode("utf-8"))
        if a != b:
            a.unlink()
        done += 1
    for old, new, digest in plan["images"]:
        a, b = store / old, store / new
        if not a.is_file() and b.is_file() and big_sha(b) == digest:
            continue
        if b.exists():
            raise SystemExit(f"error: {new} is in the way of {old} in the store")
        if big_sha(a) != digest:
            raise SystemExit(f"error: the image {old} is not the one of the plan")
        a.rename(b)
        done += 1
    return done


def ordered(moves):
    """The moves (old, new, ...) so that each target is free when its turn comes: exit 1 on a ring."""
    left, out = {m[0]: m for m in moves}, []
    while left:
        free = [k for k, m in left.items() if m[1] == k or m[1] not in left]
        if not free:
            raise SystemExit(f"error: a ring of names: {', '.join(list(left)[:4])}")
        out += [left.pop(k) for k in free]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fs")
    ap.add_argument("map", type=Path)
    for x in ("short", "exclude", "also"):
        ap.add_argument(f"--{x}", action="append", default=[], metavar="GLOB")
    ap.add_argument("--images", type=Path)
    ap.add_argument("--unmapped", type=Path)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    store = a.images or fl.image_dir(a.fs)
    planned = REPO / ".corpus-work" / a.fs / "rename-plan.json"
    raw = a.map.read_bytes()
    if a.apply:
        plan = json.loads(planned.read_text(encoding="utf-8"))
        if plan["map"] != sha(raw):
            print("error: the plan is of another map: dry run first")
            return 1
        print(f"rename-fixture-ids {a.fs}: {run_plan(plan, store)} file(s) changed or renamed of {len(plan['files']) + len(plan['images'])}")
        return 0

    r = Renamer(a.fs, [x.split("\t")[:3] for x in raw.decode("utf-8").splitlines()[1:] if x.strip()])
    cat, img = REPO / "catalog" / a.fs, REPO / "images" / a.fs
    names = cat / "disk-names.tsv"
    if names.is_file():
        print(f"error: {names} is there: this catalog's fixtures were renamed once")
        return 1

    # the cases of each design, its new slug, and the records that are gone
    cases, moves, gone = {}, {}, {}
    for p in sorted((cat / "designs").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        ids = {c for s in (d.get("source") or []) + (d.get("steps") or []) for c in s.get("case") or []}
        cases[p.stem] = ids
        new = r.slug_of(p.stem, ids)
        if new and new != p.stem:
            moves[p.stem] = new
        for c in ids:
            if r.to.get(c, ("-", "unknown"))[1] != "renamed":
                gone.setdefault(c, []).append(p.stem)
    after = [moves.get(s, s) for s in cases]
    twice = [s for s, n in Counter(after).items() if n > 1]
    if twice:
        print(f"error: two designs become {', '.join(twice)}")
        return 1
    r.set_slugs(moves)

    git = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    files = {f for f in git if f and (REPO / f).is_file()}
    files |= {p.relative_to(REPO).as_posix() for p in img.glob("*") if p.is_file()}
    files |= {p.relative_to(REPO).as_posix() for p in (cat / "designs").glob("*") if p.is_file()}
    for g in a.also:
        files |= {p.relative_to(REPO).as_posix() for p in REPO.glob(g) if p.is_file()}
    hit = lambda f, globs: any(fnmatch.fnmatch(f, g) for g in globs)  # noqa: E731
    out, changed_ids = {}, 0
    for f in sorted(files):
        if hit(f, a.exclude) or f == a.map.as_posix():
            continue
        data = (REPO / f).read_bytes()
        name = f
        folder, _, base = f.rpartition("/")
        for ext in ("." + base.split(".", 1)[1],) if "." in base else ():
            stem = base[:-len(ext)]
            if stem in moves and folder in (f"catalog/{a.fs}/designs", f"images/{a.fs}"):
                name = f"{folder}/{moves[stem]}{ext}"
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        # what the disks hold is no mention of a record: a view and a dump change in their fixture's name only
        fixed = f.startswith(f"images/{a.fs}/") and f.endswith((".view.jsonl", ".dump.txt"))
        new = r.slug_re.sub(lambda m: moves[m[0]], text) if fixed and moves else text if fixed else r.text(text, f, hit(f, a.short))
        if new != text:
            changed_ids += 1
            if f.endswith(".json"):
                new = r.json(text, new, f) if not hit(f, a.short) else new
            elif f.endswith(".tsv"):
                new = r.tsv(text.replace("\r\n", "\n"), new.replace("\r\n", "\n")).replace("\n", "\r\n" if "\r\n" in text else "\n")
        if new != text or name != f:
            out[f] = [name, sha(data), new]

    # the manifests: other records' sizes and hashes, and the images'
    bad, images = [], []
    new_text = {v[0]: v[2].encode("utf-8") for v in out.values()}
    was = {v[0]: k for k, v in out.items()}
    for p in sorted(img.glob("*.manifest.json")):
        f = p.relative_to(REPO).as_posix()
        text = out[f][2] if f in out else p.read_bytes().decode("utf-8")
        man = json.loads(text)
        for part in ("views", "dumps"):
            for e in man.get(part) or []:
                at = f"images/{a.fs}/{e['file']}"
                if at in new_text and new_text[at] != (REPO / was[at]).read_bytes():
                    b = new_text[at]
                    text = text.replace(e["sha256"], sha(b)).replace(f'"bytes": {e["bytes"]},\n      "sha256": "{sha(b)}"', f'"bytes": {len(b)},\n      "sha256": "{sha(b)}"')
                    e2 = next(x for x in json.loads(text)[part] if x["file"] == e["file"])
                    if (e2["bytes"], e2["sha256"]) != (len(b), sha(b)):
                        raise SystemExit(f"error: {f}: the entry of {e['file']} could not be set")
        if f in out:
            out[f][2] = text
        elif text != p.read_bytes().decode("utf-8"):
            raise SystemExit(f"error: {f} changes only in its hashes")
        for e in json.loads(p.read_text(encoding="utf-8")).get("images") or []:
            slug = fl.image_owner(e["file"])
            to = moves.get(slug)
            if to and (store / e["file"]).is_file():
                have = big_sha(store / e["file"])
                if have != e["sha256"]:
                    bad.append(f"{e['file']} is not the image of its manifest")
                images.append([e["file"], e["file"].replace(slug, to, 1), have])
    listed = {x[0] for x in images}
    for p in sorted(store.glob("*")):      # an image whose build stopped before its manifest named it
        slug = fl.image_owner(p.name)
        if slug in moves and p.name not in listed:
            images.append([p.name, p.name.replace(slug, moves[slug], 1), big_sha(p)])

    rows = [f"{n}\t{o[len(r.pre):].lower()}" for o, (n, k) in r.to.items() if k == "renamed" and n != o and "-INV-" not in o]
    out[f"catalog/{a.fs}/disk-names.tsv"] = None
    plan = {"map": sha(raw), "files": [], "images": ordered([tuple(x) for x in images])}
    table = "id\tname\n" + "\n".join(sorted(rows)) + "\n"
    del out[f"catalog/{a.fs}/disk-names.tsv"]
    plan["files"] = [list(x) for x in ordered([(k, v[0], v[1], sha(v[2].encode("utf-8")), v[2]) for k, v in out.items()])]
    planned.parent.mkdir(parents=True, exist_ok=True)
    empty = planned.parent / "disk-names.empty"
    empty.write_text("", encoding="utf-8")
    plan["files"].append([empty.relative_to(REPO).as_posix(), f"catalog/{a.fs}/disk-names.tsv", sha(b""), sha(table.encode("utf-8")), table])
    planned.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    if a.unmapped:
        a.unmapped.write_text("id\tnew\tkind\tdesigns\n" + "".join(f"{c}\t{r.to.get(c, ('-', ''))[0]}\t{r.to.get(c, ('-', 'unknown'))[1]}\t{' '.join(s)}\n"
                                                                  for c, s in sorted(gone.items())), encoding="utf-8", newline="\n")
    for (f, old, kind), n in sorted(r.left.items()):
        print(f"left: {f}: {old} ({kind}) {n}x")
    for b in bad:
        print(f"error: {b}")
    print(f"rename-fixture-ids {a.fs}: {len(cases)} design(s) with {len(set().union(*cases.values()))} case(s), {len(gone)} of them without a record of their own; "
          f"{changed_ids} file(s) change, {len(moves)} slug(s), {len(images)} image file(s) renamed, {len(rows)} name(s) on disk kept; {sum(r.left.values())} mention(s) left. Plan: {planned}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
