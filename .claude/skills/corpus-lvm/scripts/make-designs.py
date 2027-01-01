#!/usr/bin/env python3
"""Writes catalog/lvm/designs/<slug>.json from the recipes in etc/recipes/<slug>.txt, and lists the designs whose records have changed.

    make-designs.py [SLUG...] [--catalog DIR] [--dry]    write the designs (default: of every recipe) and their rows of design-sources.tsv
    make-designs.py --check [SLUG...] [--catalog DIR]    write nothing: make every design of a recipe or a break again in memory and compare. Exit 1
                                                         when one can not be made, is missing, or has other disks or commands than the file. Listed without
                                                         failing: designs that differ only in text and case tags, and cases whose record or rule changed
                                                         after their design-sources.tsv row, or are gone
    make-designs.py --breaks [SLUG...]                   write the design of each break in etc/breaks.txt, named as its case in small letters: the base of its name in
                                                         etc/bases, made once for all designs on it (`seed`), then its edits
    make-designs.py --adopt FACTS SLUG                   add to a recipe the cases the plan has for it, or for others of
                                                         its numbered family that no design has yet, whose rule holds in the facts of a dry
                                                         run (try-design.py): each at the volume it holds on

--catalog: the folder with cases.jsonl (default catalog/lvm here; rules, designs and design-sources.tsv are always this repository's).
catalog/lvm/design-sources.tsv has a row per design and case: the first 12 hex digits of the SHA-256 of what the design rests on (the
record's scenario, build, requires, excludes and expected, and the case's rule). After a change: look at the case in the recipe, write the
design again, dry-run it with try-design.py. `record` lines take their values from the record, so those follow it by themselves.

A recipe is one line per step; `#` starts a comment. The head:
    purpose: TEXT          disks: 5*100M | 100M 2G         writer: lvm2=2.02.05 linux=4.8 (older releases)       flags: refuses kernel_warnings_expected
    size: TEXT             why the image stays above about 20 MB
    accept: TEXT => REASON       a line of the observation that is right, with its source
    also: CASES            cases the image holds as a whole: tagged on the first group's steps
The body (CASES: case names, `LVM-VAL-SEGMENT-001 ...`; `-SEG-003`: a name that stands on the disk and is no case's). A volume is named on the disk
after the first of the line, by the name that the case had when the image was built (catalog/lvm/names.tsv), else by its own:
    group NAME DISKS [ARGS]      pvcreate of the disks (`0-4`, `0,2`) with fixed UUIDs, then vgcreate -s 1m ARGS
    within NAME EXTENT           the group that plain pvcreate and vgcreate lines made, for the steps that follow
    own CASES [N] [pv: ARGS] [vg: ARGS]     a group of its own named after the first of them, on the next N disks (1);
                                 `pv1: ARGS` in place of `pv:` for its second disk
    @ CASES                      the cases of the steps that follow; `%` is that name on the disk (seg-001), `^` it in the group
    + CASES                      more cases of the steps since the last `@` or `own`
    lv [NAME] ARGS               lvcreate -n NAME (default %) ARGS in the group, then generated content in its first 256 KiB and its last 64 KiB
    raid [NAME] ARGS             the same with a wait for the sync before the content
    mk [NAME] ARGS               lvcreate alone
    fill NAME SIZE               content over the first SIZE bytes            sync NAME...
    map NAME SIZE                every block of a thin volume written with zeros (mapped, nothing to store), then content at the ends
    w NAME OFF:LEN...            newer data at the ranges ($OPS write; identity /VG/LV#2)        rd NAME OFF:LEN...
    edit EDIT ;; EDIT...         `$PV`, `$PD`: the group's first disk as pvN and as N, `$PV@1` its second; $LVMEDIT on the unmounted disks, after every other step wherever it stands (`stale` as the last one: --checksum stale)
    dirty NAME [N [SIZE]]        a writeback cache on NAME takes its first N (1) blocks of SIZE (64K), then newer data that stays in the cache alone
    cached NAME FORMAT CHUNK SIZE CB=OB[c]... [-- ARGS]   a cache pool NAME_fast of SIZE on NAME that holds block OB in its block CB, written as
                                 its data and with cache_restore, so that any block can be used: newer data the origin has not (`s`: newer data whose entry says clean; `c`: the origin's
                                 own; `o`: clean and older, for passthrough). Writeback, ARGS for lvconvert; the `content` follows
    old SIZE [ARGS]              data that a wrong reader would show: a volume of SIZE written full (identity /old/<case>) and removed,
                                 so that the next one takes its extents
    now EDIT ;; EDIT...          the same edits in the VM, where the step stands (stop the volume first): for what the kernel then writes itself
    has LV OFF LEN               those bytes of LV (`^_pool_tdata`; `0`: of the disk) are still that old data: the design's `old_data`, checked by olddata.py
    beside EDIT ;; EDIT...       edits that are not the case's form but make it show (an older text in another area)
    holds NAME OFF+LEN=WHAT...   what an LV reads as where the commands do not tell (an edit gave it other extents): the design's `content`. WHAT:
                                 a name in the group (its generated content; `NAME@OFF`: from there), `zero`, `0xNN`. The rest is zeros
    gone NAME                    an LV that no reader shows after the edits: `content` null
    record [LV]                  the field edits of the first case's record; LV: the volume that stands for the record's
    PROGRAM ARGS                 any other step; lvm2's programs get -qq -y; \\n and \\x23 in an argument are a newline and a '#'
etc/breaks.txt, a block per broken case:
    @ CASE[~X] BASE              the case and the base of its image; ~X: a trial, its design ends in -X. Its edits and their checksum are the case's entry
                                 of catalog/lvm/break-recipes.json
    shows: TEXT                  what a wrong reader does and what differs then (needed)       wrong: READER...
    template: WORD               how the form leads a reader that skips the check to other data (needed):
                                 second-copy      the copy that it takes first or takes for the newest is the bad one and says something else; the driver takes the good one
                                 misdirected      another valid block stands in the place of the right one, and only what it says of its own place is wrong
                                 stale-checksum   a field that moves the reads is changed, and the checksum over it is that of before
                                 contradiction    two fields disagree, or a number is out of range: by the one that the reader goes by it reads elsewhere
                                 gate             a version or feature nobody knows: no reader can go wrong but by reading on; the driver refuses
                                 none             no reader can go wrong: no case
    right: REASON                the driver itself reads other data than on the base, and why: readers are held against that then
    newest: EDIT ;; EDIT...      a second copy: the first area gets a newer text in which the volumes a and b have changed places, then these edits, `PATH: OLD => NEW` as in lvmedit.py's
                                 text: (`lv/` and `pv/` for the two long names, `/` the whole text; empty: none). The other area keeps the good text. Needs no `template`,
                                 `shows` or `wrong`, but a `why: TEXT`: what is wrong with that text; then `refused` where lvm2 looks at it
                                 only after it has chosen the text, and refuses the whole group (`down`: takes it, and no volume starts)
    change: EXPR                 the same with a Python expression of the text `t` in place of edits
    first: PYTHON                before the recipe's edits: another one
    do: PYTHON                   a line of Python in place of the recipe's edits; more of them follow each other
    py: FILE                     another edit, the Python of etc/breaks/FILE, and why in a comment
    accept:, gone, holds         as in a recipe
    listed                       lvm2 lists the volumes that it does not start: right-content.json, which has them as gone, is not used
etc/shows.tsv (case, line, readers) says for each case that is no plain read what a wrong reader does and what differs then: the design's
`shows`. Where the line means a reader of wrong.py, it names it: the design's `wrong`, which each try and final build proves."""
import argparse
import hashlib
import json
import re
import shlex
import sys
from importlib import import_module
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "tools" / "corpus").is_dir())
sys.path.insert(0, str(REPO / "tools" / "corpus" / "common"))
import casebook  # noqa: E402
import lvmdisk as ld  # noqa: E402
import tally as tl  # noqa: E402
import tally_lvm as tn  # noqa: E402

CAT = REPO / "catalog" / "lvm"
HEAD, TAIL = 256 << 10, 64 << 10      # what `lv` and `raid` write at the ends of a volume
TEMPLATES = ("second-copy", "misdirected", "stale-checksum", "contradiction", "gate", "refusal", "none")
SHOWS = Path(__file__).resolve().parent / "etc" / "shows.tsv"
RECIPES = Path(__file__).resolve().parent / "etc" / "recipes"
BASES = Path(__file__).resolve().parent / "etc" / "bases"
BREAKS = Path(__file__).resolve().parent / "etc" / "breaks.txt"
SOURCES = CAT / "design-sources.tsv"
RIGHT = BREAKS.with_name("right-content.json")      # probe-breaks.py --save
RAN = {}      # read_recipes(), read once
FORMS = CAT / "break-forms.tsv"
IMAGES = REPO / "images" / "lvm"
UNIT = {"": 1, "K": 1 << 10, "M": 1 << 20, "G": 1 << 30, "T": 1 << 40}


class Fatal(Exception):
    pass


def size_of(text):
    m = re.fullmatch(r"([0-9]+)([KMGT]?)", text.upper())
    if not m:
        raise Fatal(f"no size: {text}")
    return int(m[1]) * UNIT[m[2]]


def source_hash(rec, rule):
    what = [rec.get(k) for k in ("scenario", "build", "requires", "excludes", "expected")] + [rule]
    return hashlib.sha256(json.dumps(what, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def on_disk(word):
    """The name on the disks of the volume of a recipe's word: a case, or `-NAME`."""
    return ld.disk_name(f"LVM-{word[1:]}") if word.startswith("-") else tn.disk_names(word)[0]


def numbers(text):
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


# ---- the edits of a record ---------------------------------------------------------------------------------------------------------

ON_PV = (("label_header", "label", 0), ("pv_header_extension", "ext", 0), ("pv_header", "pvh", 0), ("mda_header", "mda", 0))
ON_LV = (("thin_superblock", "thin", "_tmeta"), ("cache_superblock", "cache", "_cmeta"), ("raid_superblock", "rsb", "_rmeta_0"),
         ("md_bitmap_superblock", "bitmap", "_rmeta_0"), ("integrity_superblock", "integrity", "_rimage_0_imeta"),
         ("writecache_superblock", "wc", "_fast_cvol"), ("snapshot_exception_store", "snap", ""), ("log_header_disk", "mlog", "_mlog"))


def record_edits(rec, lv, pv):
    """The $LVMEDIT words of a record's numeric field edits. Fatal for one that has to be written by hand."""
    b = rec["build"] if isinstance(rec["build"], list) else [rec["build"]]
    b = next((x for x in b if x["by"] == "field-edit"), None)
    if b is None:
        raise Fatal(f"{rec['id']}: no field edit in its record")
    out = []
    for e in b["edits"]:
        s, f = e["structure"], e["field"]
        if re.search(r"checksum|crc|csum", f):
            continue      # lvmedit.py makes them right
        m = re.match(r"(le8|le16|le32|le64|be32|be64):\s*(0x[0-9A-Fa-f]+|[0-9]+)(?=$|[ (])", str(e["value"]))
        if not m:
            raise Fatal(f"{rec['id']}: {f} = {e['value']!r} is no number: write the edit by hand")
        value = f"{m[1]}:{m[2]}"
        n = re.search(r"PV (?:P|[0-9])\b.*?mda.header ([01])|mda.header ([01])", s)
        if s.startswith("raw_locn slot"):
            at = 40 + 24 * int(re.search(r"slot (\d+)", s)[1]) + e["offset"]
            out.append(f"mda{1 + int((n and (n[1] or n[2])) or 0)}:{pv}:+{at}={value}")
            continue
        hit = next((x for x in ON_PV if s.startswith(x[0])), None)
        if hit:
            name = f"mda{1 + int((n and (n[1] or n[2])) or 0)}" if hit[1] == "mda" else hit[1]
            out.append(f"{name}:{pv}:+{e['offset']}={value}")
            continue
        hit = next((x for x in ON_LV if s.startswith(x[0])), None)
        if not hit:
            raise Fatal(f"{rec['id']}: no word for {s!r}: write the edit by hand")
        k = re.search(r"_(?:rmeta|rimage)_(\d+)", s)
        suffix = re.sub(r"(_rmeta_|_rimage_)0", lambda x: x[1] + (k[1] if k else "0"), hit[2])
        out.append(f"{hit[1]}:{lv}{suffix}:+{e['offset']}={value}")
    if not out:
        raise Fatal(f"{rec['id']}: nothing to edit")
    return out


# ---- the recipe --------------------------------------------------------------------------------------------------------------------

LVM = re.compile(r"(pv|vg|lv)[a-z]+$")


class Recipe:
    META = "8M"      # the least lvconvert takes, up to about 100000 cache blocks

    def __init__(self, slug, cases, text=None):
        self.slug, self.records = slug, cases
        self.accepted = []
        self.head, self.steps, self.tags, self.name, self.group = {}, [], None, "", ""
        self.extent, self.used, self.first, self.written, self.holds, self.stale = {}, 0, [], {}, {}, {}
        self.writers, self.old = {}, False
        lines = (text or (RECIPES / f"{slug}.txt").read_text(encoding="utf-8")).splitlines()
        for n, line in enumerate(lines, 1):
            line = re.sub(r"(^|\s)#.*", "", line).strip()
            if not line:
                continue
            try:
                m = re.match(r"(purpose|disks|writer|flags|also|size): (.*)", line)
                if m:
                    self.head[m[1]] = m[2]
                    if m[1] == "writer":
                        self.writers = dict(w.split("=", 1) for w in m[2].split())
                        old = self.writers.get("lvm2")
                        self.old = bool(old) and [int(x) for x in old.split(".")] < [2, 2, 117]   # knows neither -qq nor --norestorefile everywhere
                elif line.startswith("accept: "):
                    text, reason = line[8:].split(" => ")
                    self.accepted.append({"text": text, "reason": reason})
                else:
                    self.line(line)
            except (Fatal, ValueError, KeyError, IndexError) as e:
                raise Fatal(f"{slug}.txt:{n}: {line}: {type(e).__name__}: {e}") from e

    def ids(self, words):
        out = [w for w in words if not w.startswith("-")]
        for c in out:
            if c not in self.records:
                raise Fatal(f"{c} is not in the catalog")
        return out

    def add(self, argv, host=False, bare=False):
        if LVM.match(argv[0]):
            argv = [argv[0], *([] if self.old else ["-qq"]), "-y", *argv[1:]] if not (self.old and argv[0] != "lvcreate") \
                else argv
            if self.old:      # the first releases know neither for every command
                argv = [a for i, a in enumerate(argv) if not (i == 1 and a == "-y")]
        step = {"case": self.tags if self.tags is not None and not bare else []}
        if host:
            step["where"] = "host"
        step["argv"] = argv
        self.steps.append(step)

    def dev(self, n):
        self.used = max(self.used, n + 1)
        return "$DEV" + (str(n) if n else "")

    def make_group(self, name, disks, pvargs, vgargs, each={}):
        for i, n in enumerate(disks):
            uid = f"{n + 1:06d}"
            fixed = [] if self.old else ["--norestorefile", "--uuid", f"000000-0000-0000-0000-0000-0000-{uid}"]
            self.add(["pvcreate", *fixed, *each.get(i, pvargs), self.dev(n)])
        ext = next((b for a, b in zip(vgargs, vgargs[1:]) if a == "-s"), None)
        if ext is None:
            ext, vgargs = "1m", ["-s", "1m", *vgargs]
        self.group, self.extent[name] = name, size_of(ext)
        self.add(["vgcreate", *vgargs, name, *(self.dev(n) for n in disks)])

    def content(self, name, size, whole=True):
        """Generated content over the first `size` bytes, or only over their ends: the store keeps 1 MiB blocks, so every MiB written costs one."""
        self.write(name, [f"0:{size}"] if whole or size <= HEAD + TAIL else [f"0:{HEAD}", f"{size - TAIL}:{TAIL}"], 1)

    def write(self, name, ranges, version):
        """The generator's bytes at the ranges. Data over older data gets the next version's identity (/VG/LV#2, #3, ...)."""
        path, new = f"/{self.group}/{name}", [tuple(int(x) for x in r.split(":")) for r in ranges]
        while any(a < c + d and c < a + b for a, b in new for c, d in self.written.get((path, version), [])):
            version += 1
        self.written.setdefault((path, version), []).extend(new)
        self.add(["$OPS", "write", path[1:], *ranges, "--seed", "$SEED", "--identity", path if version == 1 else f"{path}#{version}"])

    def line(self, line):
        word, *a = shlex.split(line)
        if word in ("@", "+"):
            if word == "@":
                self.tags = self.ids(a)
                self.name = on_disk(a[0])
            else:
                self.tags += [c for c in self.ids(a) if c not in self.tags]
            return
        if word == "within":
            self.group, self.extent[a[0]] = a[0], size_of(a[1])
            return
        if word == "group":
            self.tags = self.first
            self.make_group(a[0], numbers(a[1]), [], a[2:])
            return
        if word == "own":
            cut = [i for i, x in enumerate(a) if re.fullmatch(r"(pv\d?|vg):", x)] + [len(a)]
            head, opts = a[:cut[0]], {a[i]: a[i + 1:j] for i, j in zip(cut, cut[1:])}
            count = int(head.pop()) if head[-1].isdigit() else 1
            self.tags = self.ids(head)
            self.name = on_disk(head[0])
            self.make_group(self.name, range(self.used, self.used + count), opts.get("pv:", []), opts.get("vg:", []),
                            {int(k[2]): v for k, v in opts.items() if re.fullmatch(r"pv\d:", k)})
            return
        full = f"{self.group}/{self.name}"
        disks = {f"$P{k}": f"$DEV{self.base() + k or ''}" for k in range(9)} if self.group else {}
        a = [re.sub(r"\$P\d", lambda m: disks[m[0]], re.sub(r"%(?!(ORIGIN|PVS|FREE|VG)$)", lambda m: self.name, x.replace("^", full))) for x in a]
        if word in ("lv", "raid", "mk"):
            name = self.name if not a or a[0].startswith("-") else a.pop(0)
            tail = []
            while a and (a[-1].startswith(("$DEV", "/dev/")) or re.fullmatch(rf"{re.escape(self.group)}(/\S+)?", a[-1])):
                tail.insert(0, a.pop())
            self.add(["lvcreate", *a, "-n", name, *(tail if tail and not tail[0].startswith("$DEV") else [self.group, *tail])])
            if word != "mk":
                if word == "raid":
                    self.add(["$OPS", "wait-sync", f"{self.group}/{name}"])
                size = next((size_of(b) for x, b in zip(a, a[1:]) if x in ("-V", "-L")), None) if "-V" not in a \
                    else size_of(a[a.index("-V") + 1])
                self.content(name, size or int(a[a.index("-l") + 1]) * self.extent[self.group], whole=False)
        elif word == "fill":
            self.content(a[0], size_of(a[1]))
        elif word == "map":      # every block of a thin volume mapped, and no data to store: zeros, then content over the ends
            self.add(["$OPS", "fill", f"{self.group}/{a[0]}", f"0:{size_of(a[1])}", "--byte", "0"])
            self.content(a[0], size_of(a[1]), whole=False)
        elif word == "old":
            n = size_of(a[0])
            self.earlier = (f"/old/{self.name}", n)
            self.add(["lvcreate", "-L", f"{n >> 10}K", "-Wn", "-n", "old", *(a[1:] or [self.group])])
            self.add(["$OPS", "write", f"{self.group}/old", f"0:{n}", "--seed", "$SEED", "--identity", self.earlier[0], "--stream", "2"])
            self.add(["lvremove", f"{self.group}/old"])
        elif word == "has":
            self.stale[f"{'disk' if a[0].isdigit() else '/'}{a[0]}@{size_of(a[1])}+{size_of(a[2])}"] = f"{self.earlier[0]}, an earlier volume"
        elif word == "dirty":
            count, size = int((a[1:] or [1])[0]), size_of((a[2:] or ["64K"])[0])
            ranges = [f"{k * size}:{size}" for k in range(count)]
            self.add(["$OPS", "promote", f"{self.group}/{a[0]}", str(count), *ranges])
            self.add(["dmsetup", "message", f"{self.group.replace('-', '--')}-{a[0].replace('-', '--')}", "0", "migration_threshold", "0"])
            self.write(a[0], ranges, 2)
            self.write(a[0], ranges, 2)
        elif word == "cached":
            cut = a.index("--") if "--" in a else len(a)
            name, fmt, chunk, size, *maps = a[:cut]
            more, chunk_k, size = a[cut + 1:], chunk, size_of(size)
            chunk = size_of(chunk)
            fast, meta, lv = f"{name}_fast", f"{name}_meta", f"/{self.group}/{name}"
            self.add(["lvcreate", "-L", f"{size >> 10}K", "-Wn", "-n", fast, self.group])
            self.add(["lvcreate", "-L", self.META if size // chunk <= 100000 else "12M", "-Wn", "-n", meta, self.group])
            spans = [(o, n, lv) for (p, v), rs in self.written.items() if (p, v) == (lv, 1) for o, n in rs]
            for m in maps:
                cb, ob = (int(x) for x in m.rstrip("cos").split("="))
                identity = lv if m.endswith("c") else f"/old/{name}" if m.endswith("o") else f"{lv}#2"
                self.add(["$OPS", "write", f"{self.group}/{fast}", f"{cb * chunk}:{chunk}", "--at", str(ob * chunk), "--seed", "$SEED", "--identity", identity,
                          *(["--stream", "2"] if m.endswith("o") else [])])
                if m.endswith("o"):
                    self.stale[f"/{self.group}/{fast}_cpool_cdata@{cb * chunk}+{chunk}"] = f"/old/{name}, in a block that passthrough mode does not read"
                if m[-1] in "co":
                    if not any(o <= ob * chunk and (ob + 1) * chunk <= o + n for o, n, _ in spans):
                        raise Fatal(f"{m}: the origin has no content there")
                    continue
                a0, a1 = ob * chunk, (ob + 1) * chunk
                spans = [x for o, n, i in spans for x in ((o, min(n, a0 - o), i), (max(o, a1), o + n - max(o, a1), i)) if x[1] > 0] + [(a0, chunk, identity)]
            free = next(k for k in range(size // chunk) if k not in {int(m.split("=")[0]) for m in maps}) if size // chunk > len(maps) else None
            if free is not None:      # in a block that no entry names: a reader that takes it for block 0 of the origin shows it
                self.add(["$OPS", "write", f"{self.group}/{fast}", f"{free * chunk}:{chunk}", "--at", "0", "--seed", "$SEED", "--identity", f"/old/{name}",
                          "--stream", "2"])
                self.stale[f"/{self.group}/{fast}_cpool_cdata@{free * chunk}+{chunk}"] = f"/old/{name}, in a cache block that no entry names"
            self.add(["$OPS", "cache-meta", f"{self.group}/{meta}", str(size // chunk), str(chunk >> 9), fmt, *(m.replace("o", "c").replace("s", "c") for m in maps)])
            # the origin is inactive, too: once the kernel starts the cache it writes the dirty blocks back and nothing tells them apart
            self.add(["lvchange", "-a", "n", f"{self.group}/{fast}", f"{self.group}/{meta}", f"{self.group}/{name}"])
            self.add(["lvconvert", "--type", "cache-pool", "--poolmetadata", f"{self.group}/{meta}", "-c", chunk_k.lower(), "--cachemetadataformat", fmt,
                      "-Zn", f"{self.group}/{fast}"])
            self.add(["lvconvert", "--type", "cache", "--cachepool", f"{self.group}/{fast}", "-Zn",
                      *([] if "--cachemode" in more else ["--cachemode", "writeback"]), *more, f"{self.group}/{name}"])
            out, at = [], 0
            for o, n, i in sorted(spans):
                if o > at:
                    out.append({"offset": at, "length": o - at, "kind": "zero"})
                out.append({"offset": o, "length": n, "kind": "content", "identity": i, "at": o})
                at = o + n
            self.holds[lv] = out
        elif word == "gone":
            self.holds["/" + (a[0] if "/" in a[0] else f"{self.group}/{a[0]}")] = None
        elif word == "holds":
            out, at = [], 0
            for w in a[1:]:
                m = re.fullmatch(r"(\d+[KMG]?)\+(\d+[KMG]?)=(?:(zero)|(0x[0-9a-f]{2})|([^@]+)(?:@(\d+[KMG]?))?)", w)
                if not m:
                    raise Fatal(f"no range: {w}")
                off, n = size_of(m[1]), size_of(m[2])
                if off > at:
                    out.append({"offset": at, "length": off - at, "kind": "zero"})
                out.append({"offset": off, "length": n, **(
                    {"kind": "zero"} if m[3] else {"kind": "other", "what": f"the byte {m[4]}, repeated", "byte": int(m[4], 0)} if m[4] else
                    {"kind": "content", "identity": "/" + (m[5] if "/" in m[5] else f"{self.group}/{m[5]}"), "at": size_of(m[6]) if m[6] else off})})
                at = off + n
            self.holds["/" + (a[0] if "/" in a[0] else f"{self.group}/{a[0]}")] = out
        elif word == "sync":
            self.add(["$OPS", "wait-sync", *(f"{self.group}/{x}" for x in a)])
        elif word in ("w", "rd"):
            if word == "w":
                self.write(a[0], a[1:], 2)
            else:
                self.add(["$OPS", "read", f"{self.group}/{a[0]}", *a[1:]])
        elif word in ("edit", "now", "beside", "record"):
            if word == "record":
                words = record_edits(self.records[self.tags[0]], a[0] if a else full, f"pv{self.base()}")
            else:
                raw = re.sub(r"\$P([VD])(?:@(\d))?", lambda m: ("pv" if m[1] == "V" else "") + str(self.base() + int(m[2] or 0)),
                             line[len(word):].strip().replace("^", full))
                words = [re.sub(r"(?<![0-9a-f])%", self.name, w.strip()) for w in raw.split(";;")]
            stale = words[-1] == "stale"
            if word == "now":
                n = sum(int(x.split('*')[0]) if '*' in x else 1 for x in self.head['disks'].split())
                self.add(["$OPS", "edit", *(f"$DEV{k or ''}" for k in range(n)), "--", *words])
                return
            self.add(["$LVMEDIT", "$IMGS", "--", *words[:len(words) - stale], *(["--checksum", "stale"] if stale else [])], host=True, bare=word == "beside")
        else:
            self.add([word, *(x.replace(r"\n", "\n").replace(r"\x23", "#") for x in a)])

    def base(self):
        """The first disk of the current group."""
        for s in reversed(self.steps):
            if s["argv"][0] == "vgcreate" and self.group in s["argv"]:
                d = s["argv"][s["argv"].index(self.group) + 1]
                return int(d.removeprefix("/dev/loop").removeprefix("$DEV") or 0)
        return 0

    def design(self):
        h = self.head
        disks = []
        for w in h["disks"].split():
            n, _, s = w.rpartition("*")
            disks += [s] * int(n or 1)
        if len(disks) < self.used:
            disks += [disks[-1]] * (self.used - len(disks))
        self.first += self.ids(h.get("also", "").split())
        if self.first and not any(s["case"] is self.first for s in self.steps):
            self.steps[0]["case"] = [*self.steps[0]["case"], *self.first]      # no `group` line: on the first disk's step
        images = ["$IMG" + (str(n) if n else "") for n in range(len(disks))]
        steps = []
        for s in sorted(self.steps, key=lambda s: s.get("where") == "host"):      # an lvm2 command after an edit would write the text again
            argv = [y for x in s["argv"] for y in (images if x == "$IMGS" else [x])]
            steps.append({**({"case": list(s["case"])} if s["case"] else {}), **{k: v for k, v in s.items() if k == "where"}, "argv": argv})
        d = {"slug": self.slug, "purpose": h["purpose"]}
        if "size" in h:
            d["size_note"] = h["size"]
        if self.accepted:
            d["accepted"] = self.accepted
        if self.writers:
            d["writers"] = self.writers
        for f in h.get("flags", "").split():
            d[f] = True
        d["configuration"] = {"size": disks[0], **({"devices": [{"role": "pv", "size": s} for s in disks[1:]]} if disks[1:] else {})}
        d["steps"] = steps
        if self.stale:
            d["old_data"] = self.stale
        if self.holds:
            d["content"] = self.holds
        return {**d, **told(d)}


# ---- the commands ------------------------------------------------------------------------------------------------------------------

def aimed(design):
    return sorted({c for s in design["steps"] for c in s.get("case", [])})


def told(design):
    """`shows`, the line of each case that has one, and `wrong`, the wrong readers (wrong.py) that a line means: the build proves those."""
    rows = {c: (line, readers.split()) for c, line, readers in (x.split("\t") for x in SHOWS.read_text(encoding="utf-8").splitlines()[1:])}
    mine = {c: rows[c] for c in aimed(design) if c in rows}
    wrong = {c: r[0] if len(r) == 1 else r for c, (_, r) in mine.items() if r}
    return {**({"shows": {c: x for c, (x, _) in mine.items()}} if mine else {}), **({"wrong": wrong} if wrong else {})}


def read_recipes():
    """{case: its entry} of catalog/lvm/break-recipes.json."""
    out = {}
    for r in json.loads((CAT / "break-recipes.json").read_text(encoding="utf-8")):
        if r["id"] in out:
            raise Fatal(f"break-recipes.json has more than one entry of {r['id']}")
        out[r["id"]] = r
    return out


def broken(rec, records):
    """The design of one break: a base and one host step."""
    case, area = rec["id"], records[rec["id"]]["area"]
    slug = case.lower() + (f"-{rec['trial']}" if rec.get("trial") else "")
    base = BASES / f"{rec['base']}.txt"
    if not base.is_file():
        raise Fatal(f"{slug}: no base {rec['base']}")
    odd = [e for e in rec["edits"] if not isinstance(e, str) and set(e) != {"py"}]
    if odd:
        raise Fatal(f"{slug}: an edit is no edit of lvmedit.py")
    d = Recipe(slug, records, base.read_text(encoding="utf-8") + f"purpose: {records[case]['scenario']}\n" + "".join(x + "\n" for x in rec["lines"])).design()
    if rec.get("refused"):
        d["content"] = {i: None for i in re.findall(r"--identity (/vg/[^\s#]+)", " ".join(x for s in d["steps"] for x in s["argv"]))}
        for argv in (s["argv"] for s in d["steps"]):      # a snapshot holds the files of its origin
            if argv[0] == "lvcreate" and "-s" in argv and "-n" in argv and argv[-1].startswith("vg/") and f"/{argv[-1]}" in d["content"]:
                d["content"][f"/vg/{argv[argv.index('-n') + 1]}"] = None
    edits = [e if isinstance(e, str) else f"py:{e['py']}" for e in rec["edits"]]
    images = ["$IMG", *(f"$IMG{n + 1}" for n in range(len(d["configuration"].get("devices", []))))]
    stale = [] if rec.get("checksum", "recompute") == "recompute" else ["--checksum", "stale"]
    d["steps"].append({"case": [rec["id"]], "where": "host", "argv": ["$LVMEDIT", *images, "--", *edits, *stale]})
    d["seed"] = f"base-{rec['base'].replace('_', '-')}"
    if rec.get("checksum") in ("leave-stale", "stale") or any(re.search(r"(crc|csum|checksum)=", e) for e in edits):
        d.setdefault("accepted", []).append({"text": "wrong checksum at", "reason": f"the checksum is what {rec['id']} breaks"})
    if area == "VDO" and re.search(r"The driver refuses (it|the volume)\.", rec.get("shows", "")):
        d.setdefault("accepted", []).extend([
            {"text": "Could not create VDO device. (VDO error", "reason": "how the driver refuses the volume over this break (linux:drivers/md/dm-vdo/dm-vdo-target.c:1602)"},
            {"text": "Could not start VDO device. (VDO error", "reason": "how the driver refuses the volume over this break (linux:drivers/md/dm-vdo/dm-vdo-target.c:1614)"},
            {"text": "VDO Status:", "reason": "what the driver says as it refuses, with the status of the check that fails; nothing else is wrong with the volume (linux:drivers/md/dm-vdo/encodings.c)"}])
    ran = RAN or RAN.update(read_recipes()) or RAN
    if rec["edits"] != ran.get(case, {}).get("edits") and not any(x["text"].startswith("reader word") for x in d.get("accepted", [])):
        d.setdefault("accepted", []).append({"text": f"reader word of {rec['id']}:", "reason": "the record's answer belongs to the record's own route, and this form has another"})
    if "content" not in d and not rec.get("listed") and RIGHT.is_file() and (known := json.loads(RIGHT.read_text(encoding="utf-8")).get(case)):
        d["content"] = known
    if area == "VDO":
        d.setdefault("accepted", []).extend([
            {"text": "Recovery aborted", "reason": "the driver gives the replay up over this break (linux:drivers/md/dm-vdo/repair.c)"},
            {"text": "VDO Status:", "reason": "what the driver says with the status of the check that fails; what the volume then reads as is held against the checked reader"},
            {"text": "Rebuilding reference counts to clear read-only mode", "reason": "the checker's boot repairs the volume by force, and this is how the driver begins (linux:drivers/md/dm-vdo/repair.c)"},
            {"text": '"dump": "Unsupported: the VDO volume was not cleanly stopped"', "reason": "the dump does not replay a recovery journal; the driver does"}])
    if not rec.get("shows") or not rec.get("template"):
        raise Fatal(f"{slug}: no `shows` or `template` line")
    wrong = rec.get("wrong", [])
    if wrong == ["harmless"] or read_proofs().get(case) in ("error", "nothing", "too strict"):
        wrong = []      # the reader without the check shows nothing, as the driver: `shows` tells the difference, and no reader can
    if (both := import_module("wrong").SAME.get(tn.old_rule(case))) and "unchecked" in wrong:
        rec = {**rec, "shows": f"{rec['shows']} The reader also leaves out the check that finds the same fault from another side (lvmcheck.py {' and '.join(both)})."}
    return {**d, "shows": {rec["id"]: rec["shows"]}, **({"wrong": {rec["id"]: wrong[0] if len(wrong) == 1 else wrong}} if wrong else {})}


def read_breaks():
    """The records of etc/breaks.txt, for broken()."""
    ran = read_recipes()
    out = []
    for line in BREAKS.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        word, _, rest = line.partition(" ")
        if word == "@":
            name, base = rest.split()
            name, _, trial = name.partition("~")
            if name not in ran:
                raise Fatal(f"{name}: no such break in break-recipes.json")
            out.append({"id": name, "trial": trial, "base": base, "edits": list(ran[name]["edits"]), "checksum": ran[name].get("checksum", "recompute"), "lines": []})
        elif word in ("newest:", "change:"):
            path = lambda e: re.sub(r"^pv/", "physical_volumes/", re.sub(r"^lv/", "logical_volumes/", e))  # noqa: E731
            before = out[-1]["edits"] if out[-1].get("own") else []      # what the block's `do:` lines above do
            out[-1].update(template="second-copy", wrong=["unchecked"], own=True, edits=[*before, *([{"py": f"newest(lambda t: {rest})"}] if word == "change:" else [
                {"py": "newest()"}, *(f"text@pv0.mda1:vg{'/' if not e.startswith(':') and e[0] != '/' else ''}{path(e)}" for e in filter(None, rest.split(" ;; ")))])])
        elif word == "first:":
            if out[-1]["edits"][:1] != [{"py": rest}]:      # the catalog may have this recipe already, with the edit
                out[-1]["edits"].insert(0, {"py": rest})
            out[-1].update(first=True)
        elif word == "do:":
            r = out[-1]
            keep = r["edits"] if r.get("own") else r["edits"][:1] if r.get("first") else []
            r.update(edits=[*keep, {"py": rest}], own=True, checksum="recompute")
        elif word == "why:":
            out[-1]["lines"].append(f"accept: reader word of {out[-1]['id']}: => lvm2 can't use the first area's text and goes on with the second's (lvm2:lib/metadata/metadata.c:4643 _vg_read)")
            out[-1]["shows"] = f"Takes the newest text, in the first area, although {rest}: there the volumes a and b have each other's extents. The driver takes the text of the second area."
        elif word == "listed":
            out[-1]["listed"] = True
        elif word == "refused":
            out[-1]["refused"] = True
            out[-1]["shows"] = out[-1]["shows"].replace("The driver takes the text of the second area.", "The driver takes this text, too, and refuses the whole group.")
            out[-1]["lines"] = ['accept: "fact": "listed", "view": null => lvm2 refuses the group over this break (lvm2:lib/metadata/metadata.c vg_validate); the dump reads it without that check']
        elif word == "down":
            out[-1]["shows"] = out[-1]["shows"].replace("The driver takes the text of the second area.", "The driver takes this text, too, and can start none of the volumes.")
        elif word in ("shows:", "template:", "right:"):
            out[-1][word[:-1]] = rest
            if word == "template:" and rest not in TEMPLATES:
                raise Fatal(f"{out[-1]['id']}: template {rest}")
        elif word == "wrong:":
            out[-1]["wrong"] = rest.split()
        elif word == "py:":
            out[-1].update(edits=[{"py": (BREAKS.parent / "breaks" / rest).read_text(encoding="utf-8")}])
        else:
            out[-1]["lines"].append(line)
    return out


def read_proofs():
    """{break: what a reader without the check gets}, as probe-breaks.py --save found it."""
    p = BREAKS.with_name("proofs.tsv")
    return dict(x.split("\t") for x in p.read_text(encoding="utf-8").splitlines()[1:]) if p.is_file() else {}


def table(designs, number):
    """break-forms.tsv: every break in one row. designs and number: {case: design} and {case: its record of breaks.txt}."""
    ran, proofs = read_recipes(), read_proofs()
    names = casebook.names(CAT)
    rows = ["case\ttemplate\tproof\tbuilt\trecipe\tbase\tslug"]
    for case, d in sorted(designs.items()):
        r = number[case]
        log = IMAGES / f"{d['slug']}.build.json"
        then = set(casebook.folders(None, case, names))      # a log keeps the names of the day of the build
        text = [x["text"] for x in json.loads(log.read_text(encoding="utf-8"))["log"] if then & set(x.get("cases_introduced", ())) and " -- " in x.get("text", "")] if log.is_file() else []
        edits = " ".join(d["steps"][-1]["argv"][d["steps"][-1]["argv"].index("--") + 1:]).replace("$SEED", d["seed"])
        built = "no" if not log.is_file() else "yes" if text and text[-1].split(" -- ", 1)[1].strip() == edits.strip() else "old form"
        tm, word = r["template"], proofs.get(case, "not probed")
        rows.append("\t".join([case, tm, "driver refuses only" if tm == "gate" else {"zeros": "silent zeros", "nothing": "silently nothing", "error": "an error, too", "judged": "judged: ends, loops or fails"}.get(word, word), built,
                               "catalog" if r["edits"] == ran[case]["edits"] else "own", r["base"], d["slug"]]))
    FORMS.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")


def read_sources():
    if not SOURCES.is_file():
        return {}
    return {tuple(x.split("\t")[:2]): x.split("\t")[2] for x in SOURCES.read_text(encoding="utf-8").splitlines()[1:]
            if (CAT / "designs" / f"{x.split(chr(9))[0]}.json").is_file()}


def family(slug):
    """lvm-thin-written-2-more -> lvm-thin-written"""
    return re.sub(r"(-[0-9]+)?(-more)?$", "", slug)


def adopt(facts_file, slug, cases, rules):
    facts = json.loads(Path(facts_file).read_text(encoding="utf-8"))
    recipe = Recipe(slug, cases)
    have = set(aimed(recipe.design()))
    planned = [x.split("\t")[0] for x in (CAT / "fixture-plan.tsv").read_text(encoding="utf-8").splitlines()[1:] if family(x.split("\t")[1]) == family(slug)]
    taken = {c for s, c in read_sources() if s != slug}
    skip = {x.split("\t")[0] for x in (RECIPES / "leave.tsv").read_text(encoding="utf-8").splitlines()[1:]}
    at, whole = {}, []
    for c in planned:
        if c in have or c in skip or c in taken or c not in cases or rules.get(c, ("-",))[0] == "-":
            continue
        if re.search("refuses|warn-continue|read-only-only", json.dumps(cases[c]["expected"])):
            continue      # its kernel lines have no place beside sound volumes
        where = tl.evaluate_all(tl.parse(rules[c][0]), facts, tl.plugin("lvm").VOLUME_PREFIXES)
        if where == "volume":
            whole.append(c)
        elif where:
            at.setdefault(where[0].split("#")[0], []).append(c)
    path = RECIPES / f"{slug}.txt"
    lines = path.read_text(encoding="utf-8").splitlines()
    group, name, ends = "", "", []      # (the line after which a volume's steps end, its name)
    for n, line in enumerate(lines):
        w = line.split()
        if w and w[0] in ("group", "own", "@"):
            ends.append([n, "", ""])
            if w[0] == "group":
                group = w[1]
            else:
                name = on_disk(w[1])
                group = name if w[0] == "own" else group
            ends[-1][1:] = [group, name if w[0] != "group" else ""]
    add = {}
    for p, ids in at.items():
        parts = p.split("/")[1:]
        hits = [(len(nm), n) for n, g, nm in ends if nm and (g == parts[0]) and len(parts) > 1 and parts[1].startswith(nm)]
        if hits:
            add.setdefault(max(hits)[1], []).extend(ids)
        else:
            whole += ids
    for n in sorted(add, reverse=True):
        lines.insert(n + 1, "+ " + " ".join(sorted(add[n])))
    if whole:
        k = next((i for i, x in enumerate(lines) if x.startswith("also: ")), None)
        if k is None:
            lines.insert(1, "also: " + " ".join(sorted(whole)))
        else:
            lines[k] += " " + " ".join(sorted(whole))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    left = [c for c in planned if c not in have and c not in whole and c not in sum(add.values(), [])]
    print(f"{slug}: {len(whole) + sum(map(len, add.values()))} case(s) added; of the plan's still without a volume: {' '.join(left) or 'none'}")


def remade(cases):
    """({slug: design} of every recipe and break, {slug: why it can not be made})."""
    made, bad = {}, {}
    for path in sorted(RECIPES.glob("*.txt")):
        try:
            made[path.stem] = Recipe(path.stem, cases).design()
        except Fatal as e:
            bad[path.stem] = str(e)
    for rec in read_breaks():
        if rec["trial"]:
            continue
        try:
            if rec["id"] not in cases:
                raise Fatal(f"{rec['id']} is not in the catalog")
            made[rec["id"].lower()] = broken(rec, cases)
        except Fatal as e:
            bad[rec["id"].lower()] = str(e)
    return made, bad


def built(d):
    """What of a design decides the image: all but its texts and its case tags."""
    out = {k: v for k, v in d.items() if k not in ("purpose", "size_note", "accepted", "shows", "wrong")}
    return {**out, "steps": [{k: v for k, v in s.items() if k != "case"} for s in d["steps"]]}


def check(cases, rules, slugs):
    """Prints what differs and returns the exit code (the head of this file)."""
    made, bad = remade(cases)
    hard, text = [f"can not be made: {s}: {why}" for s, why in bad.items() if not slugs or s in slugs], []
    for slug, d in sorted(made.items()):
        if slugs and slug not in slugs:
            continue
        path = CAT / "designs" / f"{slug}.json"
        if not path.is_file():
            hard.append(f"no design file: {slug}")
            continue
        have, d = json.loads(path.read_text(encoding="utf-8")), json.loads(json.dumps(d))
        if built(have) != built(d):
            hard.append(f"other disks or commands: {slug}")
        elif have != d:
            keys = sorted("case tags" if k == "steps" else k for k in have.keys() | d.keys() if have.get(k) != d.get(k))
            text.append(f"text differs: {slug}: {', '.join(keys)}")
    changed, gone = {}, {}
    rows = [(s, c, h) for (s, c), h in read_sources().items() if not slugs or s in slugs]
    for s, c, h in rows:
        if c not in cases:
            gone.setdefault(s, []).append(c)
        elif source_hash(cases[c], rules.get(c, ("-",))[0]) != h:
            changed.setdefault(s, []).append(c)
    for line in (hard + text + [f"record or rule changed: {s}{'' if s in made else ' (written by hand)'}: {', '.join(x)}" for s, x in changed.items()]
                 + [f"case gone: {s}: {', '.join(x)}" for s, x in gone.items()]):
        print(line)
    print(f"make-designs: {len(made)} design(s) made again, {len(hard)} failure(s), {len(text)} with other text, "
          f"{sum(map(len, changed.values()))} changed and {sum(map(len, gone.values()))} gone case(s) of {len(rows)} in design-sources.tsv")
    return 1 if hard else 0


def broken_slugs():
    return {w[1].partition("~")[0].lower() for w in (x.split() for x in BREAKS.read_text(encoding="utf-8").splitlines()) if w[:1] == ["@"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--catalog", type=Path, default=CAT)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--recipes", type=Path, help="recipes in another folder: checked only, as with --dry")
    ap.add_argument("--adopt", metavar="FACTS")
    ap.add_argument("--breaks", action="store_true")
    a = ap.parse_args()
    if a.recipes:
        global RECIPES
        RECIPES, a.dry = a.recipes, True
    cases = {r["id"]: r for r in map(json.loads, (a.catalog / "cases.jsonl").read_text(encoding="utf-8").splitlines())}
    if a.breaks:
        good = bad = 0
        designs, number, proofs = {}, {}, read_proofs()
        for rec in read_breaks():
            try:
                if rec["id"] not in cases:
                    raise Fatal(f"{rec['id']} is not in the catalog")
                d = broken(rec, cases)
            except Fatal as e:
                print(f"error: {e}")
                bad += 1
                continue
            if a.slugs and d["slug"] not in a.slugs:
                continue
            good += 1
            if not rec.get("trial"):
                designs[rec["id"]], number[rec["id"]] = d, rec
            if not a.dry:
                (CAT / "designs" / f"{d['slug']}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        if not a.dry and not a.slugs and not bad:
            table(designs, number)
        print(f"make-designs: {good} break(s)" + (f", {bad} not made" if bad else ""))
        return 1 if bad else 0
    rules = tl.load_rules("lvm")
    if a.adopt:
        adopt(a.adopt, a.slugs[0], cases, rules)
        return 0
    if a.check:
        return check(cases, rules, a.slugs)
    now = lambda c: source_hash(cases[c], rules.get(c, ("-",))[0]) if c in cases else "gone"  # noqa: E731
    have = read_sources()
    slugs = a.slugs or sorted(p.stem for p in RECIPES.glob("*.txt"))
    total, bad = 0, 0
    for slug in slugs:
        try:
            d = Recipe(slug, cases).design()
        except Fatal as e:
            print(f"error: {e}")
            bad += 1
            continue
        ids = aimed(d)
        total += len(ids)
        have = {k: v for k, v in have.items() if k[0] != slug} | {(slug, c): now(c) for c in ids}
        if not a.dry:
            (CAT / "designs" / f"{slug}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    for path in [] if a.dry or a.slugs else (CAT / "designs").glob("*.json"):
        if path.stem not in broken_slugs() and not (RECIPES / f"{path.stem}.txt").is_file():      # written by hand: only its `shows` and `wrong` follow the table
            d = json.loads(path.read_text(encoding="utf-8"))
            new = {**{k: v for k, v in d.items() if k not in ("shows", "wrong")}, **told(d)}
            if new != d:
                path.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    if not a.dry:
        SOURCES.write_text("design\tcase\tsource\n" + "".join(f"{s}\t{c}\t{h}\n" for (s, c), h in sorted(have.items())), encoding="utf-8", newline="\n")
    print(f"make-designs: {len(slugs) - bad} design(s), {total} case(s)" + (f", {bad} recipe(s) with an error" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
