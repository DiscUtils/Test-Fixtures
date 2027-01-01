#!/usr/bin/env python3
"""The designs of planned images (catalog/xfs/designs/<slug>.json), written from the plan, the recipes of run-break.py and the records.

Each case of a design has its steps in catalog/xfs/case-steps.json: `vm`, the commands on the mounted volume, and `host`, those on the
unmounted image, with `$C` for the case's folder. `by` says where they come from:
  recipe  translated from the case's experiment for run-break.py
  record  the field edits its record names, when all are fixed bytes of a superblock, an AG header
  form    a volume just formatted with the design's options holds the case's rule (tried here, as a value of the whole volume)
  hand    written by a person, into that file; never changed here
  design  no steps there: the design was written whole by hand, only its records are watched
What cannot be translated without a guess is refused with the reason, never written half. `of` holds a short hash of each part of the
record, of its rule and of its recipe as they were then.

Usage (from the repository root; `write` and `refresh` in WSL as root, the pinned xfsprogs on PATH: they format a volume):
  make-designs.py write SLUG... [--add ID,...] [--without ID,...] [--partial]
                                the design of a planned image with the plan's cases, or one made here anew with its own. Nothing is
                                written while a case has no steps, unless --partial, which leaves those cases out and names them
  make-designs.py stale         the images whose records, rules or recipes changed since, with the parts; exit 1 if any
  make-designs.py refresh [SLUG...]   make the steps of the changed cases again and write their designs. Hand-written ones stay listed
                                until `accept`; a retired case leaves its design. The image then has to be built again
  make-designs.py accept ID...|SLUG...   the hand-written steps, or a hand-made design's cases, still fit the changed record
  make-designs.py check-break FILE...   whether each break file (catalog/xfs/breaks/, breaks.md: one experiment of run-break.py with its
                                base inline) can become an image: exit 1 and the reason when not
  make-designs.py break FILE... the design of each file's broken case, <case in lower case>, one image each
  make-designs.py sources [SLUG...]   where the steps of each planned case would come from, and why not; nothing is written
Options: --catalog DIR, when another branch has the newer records; --recipes DIR, a folder of experiments (`*.tsv` whose
first column is a record's ID and whose last is `<part>/out/<experiment>.txt`, `<part>/*.json` as run-break.py reads them). Without it
recipes are neither used nor compared. Exit 0, or 1 when something was refused or is stale."""
import argparse
import collections
import hashlib
import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools" / "corpus" / "common"))
import casebook as cb  # noqa: E402
import tally  # noqa: E402
import tally_xfs as tx  # noqa: E402

CAT = ROOT / "catalog" / "xfs"
STORE = CAT / "case-steps.json"
UUID = "5f3b1c2a-0d4e-4a6b-9c11-"
LOOP_MAX = 200   # commands one loop of a recipe may become


class Cannot(Exception):
    pass


def make_plan():
    spec = importlib.util.spec_from_file_location("make_plan", HERE / "make-plan.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def short(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


# ---- a recipe's shell and edits as steps
def unrolled(text, most=LOOP_MAX):
    """The `;`-separated commands of a recipe's shell, its counted loops written out. Cannot for what needs a shell to know."""
    def loop(m):
        words = m[2]
        seq = re.fullmatch(r"\$\(seq( -w)? (-?\d+)(?: (-?\d+))?(?: (-?\d+))?\)", words.strip())
        if seq:
            n = [int(x) for x in seq.groups()[1:] if x]
            lo, step, hi = (1, 1, n[0]) if len(n) == 1 else (n[0], 1, n[1]) if len(n) == 2 else n
            if not step:
                raise Cannot(f"a loop over `{words.strip()}`")
            words = [str(i) for i in range(lo, hi + (1 if step > 0 else -1), step)]
            words = [w.zfill(max(map(len, words))) for w in words] if seq[1] else words
        elif re.fullmatch(r"[\w.\s-]+", words):
            words = words.split()
        else:
            raise Cannot(f"a loop over `{words.strip()[:40]}`")
        if len(words) > (most if m[3].split()[0].endswith("xfs_io") else LOOP_MAX):
            raise Cannot(f"a loop of {len(words)} rounds: use `$FSOP fill` or `$CONTENT`")
        return "; ".join(re.sub(r"\$\{%s\}|\$%s(?!\w)" % (m[1], m[1]), w, m[3].strip().rstrip(";")) for w in words)
    text = re.sub(r"(^|;|\bdo\b)\s*:?\s*>(?=[\w$/])", r"\1 touch ", re.sub(r"\d?>/dev/null", "", text))   # `:>f`
    text = re.sub(r"\bfor (\w+) in (.*?); *do\b((?:(?!\bfor\b).)*?); *done\b", loop, text.replace("\n", "; "), flags=re.S)
    lex = shlex.shlex(text, posix=True, punctuation_chars=";|&()<>")
    lex.whitespace_split, lex.commenters = True, ""
    out, now = [], []
    for w in lex:
        if w in (";", "&&"):
            out, now = out + [now], []
        elif set(w) <= set("|&()<>") and w != ">":
            raise Cannot(f"shell `{w}`")
        else:
            now.append(w)
    return [c for c in out + [now] if c]


PATHS = {"mkdir": 0, "touch": 0, "rm": 0, "rmdir": 0, "mv": 0, "mkfifo": 0, "ln": 0, "chmod": 1, "chown": 1, "truncate": 0, "setfattr": 0,
         "setfacl": 0, "fallocate": 0, "cp": 0}   # program: operands before its paths
VALUED = {"-s": ("truncate",), "-n": ("setfattr",), "-v": ("setfattr",), "-x": ("setfattr", "setfacl"), "-m": ("setfacl", "mkdir"),
          "-o": ("fallocate",), "-l": ("fallocate",)}   # an option that takes the next word, for these programs


def vm_steps(shell, crash=False, most=LOOP_MAX):
    """The commands of a recipe's `steps`, on the root of its volume, as step argvs in the case's folder. With `crash` the log's content
    counts: a sync is one, and a sleep, which waits for the workers that free inodes, is their flush."""
    cwd, out = "", []

    def to(p):
        if p.startswith("$M/") or p == "$M":
            p = p[2:] or "/"
        elif not p.startswith("/"):
            p = f"/{cwd}/{p}"
        p = os.path.normpath(p.lstrip("/") or ".").replace("\\", "/")   # relative: normpath drops a `..` above a root
        if p.startswith("..") or "$" in p or re.search(r"[*?\[`]", p):
            raise Cannot(f"the path `{p[:40]}`")
        return "$C" + (f"/{p}" if p not in ("", ".") else "")

    for c in unrolled(shell, most):
        c = [re.sub(r"^\$X/", "", c[0])] + c[1:]
        if crash and c[0] in ("sync", "sleep"):
            out.append(["sync", "-f", "$MOUNT"] if c[0] == "sync" else ["xfs_spaceman", "-c", "prealloc -s", "$MOUNT"])
            continue
        if c[0] in (":", "ls", "cat", "getfattr", "stat", "sync", "sleep"):   # they change nothing that the unmount does not
            continue
        if any("$(" in w or "`" in w or re.search(r"\$(?!M\b)\w", w) for w in c):
            raise Cannot(f"shell values in `{' '.join(c)[:50]}`")
        if c[0] == "__fill":
            folder, _, prefix = c[1].rpartition("/")
            where = to(folder or ".")
            out.append(["$FSOP", "fill", where, "--count", c[2], "--seed", "$SEED", "--identity-root", where.replace("$C", "$I"), "--size", c[3], "--prefix", prefix.strip(".") or "n"])
        elif c[0] == "single-blocks" and len(c) == 4:   # words of break-images/ only: PATH COUNT BLOCK, and FOLDER COUNT [LENGTH] for empty files with names of that length
            out.append(["xfs_io", "-x", "-c", "resblks 0", "$MOUNT"])
            out.append(["$OPS", "single-blocks", to(c[1]), "--count", c[2], "--block", c[3]])
        elif c[0] == "fill" and len(c) in (3, 4):
            out.append(["$FSOP", "fill", to(c[1]), "--count", c[2], "--seed", "$SEED", "--identity-root", to(c[1]).replace("$C", "$I"), "--size", "0", "--prefix", "n",
                        *(["--name-len", c[3]] if len(c) == 4 else [])])
        elif c[0] == "cd":
            cwd = to(c[1])[3:] if len(c) == 2 else ""
        elif c[0] == "echo" and ">" in c:
            i = c.index(">")
            if len(c) != i + 2:
                raise Cannot(f"`{' '.join(c)[:50]}`")
            words = c[1:i]
            size = len(" ".join(words[1:] if words[:1] == ["-n"] else words).encode()) + (words[:1] != ["-n"])
            out.append(["$CONTENT", "write", to(c[-1]), "--size", str(size)] if size else ["touch", to(c[-1])])
        elif c[0] == "echo":
            continue
        elif ">" in c:
            raise Cannot(f"a redirection of `{c[0]}`")
        elif c[0] == "mknod" and len(c) in (3, 4, 5) and not c[1].startswith("-"):
            out.append(["mknod", to(c[1]), *c[2:]] if len(c) == 5 or c[2:] == ["p"] else None)
        elif c[0] == "xfs_io":
            opts, cmds, i = [], [], 1
            while i < len(c) - 1:
                if c[i] == "-c":
                    cmds.append(c[i + 1])
                    i += 2
                elif re.fullmatch(r"-[fxrdst]+", c[i]):
                    opts.append(c[i])
                    i += 1
                else:
                    raise Cannot(f"xfs_io {c[i]}")
            for x in cmds:
                if not re.match(r"(pwrite|falloc|fpunch|fzero|fcollapse|finsert|truncate|fsync|fdatasync|chattr|extsize|cowextsize|chproj|allocsp|unshare|label)\b", x):
                    raise Cannot(f"xfs_io `{x[:40]}`")
            out.append(["xfs_io", *opts, *[w for x in cmds for w in ("-c", x)], to(c[-1])])
        elif c[0] in PATHS:
            if c[0] == "cp" and "--reflink=always" in c and len(c) == 4:
                out.append(["xfs_io", "-f", "-c", f"reflink {to(c[2])}", to(c[3])])
                continue
            if c[0] == "cp" and "--reflink=always" not in c:   # a plain cp's extents depend on its version
                raise Cannot("a cp that does not say --reflink=always")
            done, skip, plain, target = [c[0]], 0, 0, c[0] == "ln" and any(re.fullmatch(r"-\w*s\w*", w) for w in c[1:])
            for w in c[1:]:
                if skip:
                    done, skip = done + [w], 0
                elif w.startswith("-") and len(w) > 1:
                    done, skip = done + [w], c[0] in VALUED.get(w, ())
                else:
                    done.append(w if plain < PATHS[c[0]] or target and not plain else to(w))
                    plain += 1
            if c[0] == "touch" and out and out[-1][0] == "touch" and len(done) == 2:
                out[-1].append(done[1])
            else:
                out.append(done)
        else:
            raise Cannot(f"the program `{c[0][:30]}`")
    if None in out:
        raise Cannot("a mknod without its numbers")
    return out


STRUCT = r"(?:(agi|agf|agfl|sb)\((\d+)\)|I\('(/[^']*)'\))"


def host_steps(edits, crc):
    """The edits of a recipe as host steps."""
    out = []
    for e in edits:
        if e.get("db"):
            cmds = []
            for x in e["db"]:
                w = x.split()
                if w[0] in ("inode", "fsblock", "daddr", "agblock", "dblock", "ablock", "rtblock") or not re.match(
                        r"(sb|agf|agi|agfl) \d+$|(path|write|print|p|addr|type|a|ring|echo)\b", x):
                    raise Cannot(f"xfs_db `{x[:40]}` names a place of the recipe's own volume")
                cmds += ["-c", f"path $c{w[1]}" if w[0] == "path" else x]
            out.append(["xfs_db", "-x", *cmds, "$IMG"])
        elif "sh" in e:
            m = re.fullmatch(r"python3 \S*/ed\.py \$IMG (?:\"([^\"]*)\"|'([^']*)')((?: stale=1)?)", e["sh"].strip())
            if not m:
                raise Cannot(f"the host shell `{e['sh'][:50]}`")
            alias = {}
            for x in (m[1] or m[2]).replace("\n", ";").split(";"):
                x = x.strip()
                a = re.fullmatch(r"(\w+) *= *(" + STRUCT + ")", x)
                if a or not x or re.fullmatch(r"print\((?:[^()]|\([^()]*\))*\)", x):
                    alias.update({a[1]: a[2]} if a else {})
                    continue
                x = re.sub(r"^(\w+)(?=\.w\()", lambda n: alias.get(n[1], n[1]), x)
                s = re.fullmatch(STRUCT + r"\.w\((\d+), *(\d+), *(0x[0-9a-fA-F]+|\d+)\)", x.strip())
                if not s:
                    raise Cannot(f"the edit `{x.strip()[:60]}` computes its place or value")
                where = f"{s[1]}:{s[2]}" if s[1] else f"inode:$c{s[3]}"
                out.append(["$EDIT", "set", where, "--crc", "stale" if m[3] else "recompute", f"+{s[4]}:{s[5]}={s[6]}"])
        elif "append" in e:
            recs = []
            for n, items in enumerate(e["append"], 1):
                recs.append({"tid": n, "items": [[region(r) for r in it] for it in items]})
            out.append(["$EDIT", "log-append", json.dumps(recs)])
        else:
            raise Cannot("an edit of a record of the recipe's own log" if "rec" in e or "item" in e or "batch" in e else f"the edit {str(e)[:50]}")
    return out


def region(words):
    """[code, value, ...] of run-break.py, as a region of `$EDIT log-append`."""
    codes, vals = "", []
    if len(words) % 2:
        raise Cannot("a log region of an unknown form")
    for code, v in zip(words[::2], words[1::2]):
        if code == "s" and isinstance(v, str):
            b = v.encode()
            codes, vals = codes + "B" * len(b), vals + list(b)
            continue
        m = re.fullmatch(r"<?([BHIQ])", code)
        if not m:
            raise Cannot(f"the log region code `{code}`")
        if isinstance(v, str):
            p = re.fullmatch(r"(/.+)\.(ino|fsb)", v)
            if not p:
                raise Cannot(f"the log value `{v[:30]}`")
            v = f'ino("$c{p[1]}")' if p[2] == "ino" else f'start("$c{p[1]}", 0)'
        codes, vals = codes + m[1], vals + [v]
    return {"le": codes, "v": vals}


def record_steps(build):
    """The host steps of a field-edit build whose places and values are fixed numbers in a volume just formatted."""
    out = {}
    if build.get("base") != "fresh image":
        raise Cannot(f"its record edits the volume of {str(build.get('base'))[:40]}")
    crc = {"recompute": "recompute", "none": None}.get(build.get("checksum"), "stale")
    for e in build["edits"]:
        m = re.match(r"xfs_(dsb|agf|agi|agfl)\b[^;,]*? of AG (\d+)(?! and| to|-)", str(e.get("structure")))
        v = str(e.get("value")).strip()
        fill = re.fullmatch(r"fill (?:0x)?([0-9a-fA-F]{2}) (\d+)", v)
        if not m or not str(e.get("offset")).isdigit() or not str(e.get("size")).isdigit():
            raise Cannot(f"its record edits `{str(e.get('structure'))[:60]}`")
        if fill and int(fill[2]) != int(e["size"]):
            raise Cannot(f"its record's value `{v}` is not {e['size']} bytes")
        if fill:
            v = f"fill:0x{fill[1]}:{fill[2]}"
        n = re.fullmatch(r"((?:sb_\w+ [|+-] )?(?:0x[0-9a-fA-F]+|\d+))(?: \([^()]*\))?", v)   # `0x1 (ITS_NAME)`, `sb_field | 0x10`
        if n and int(e["size"]) in (1, 2, 4, 8):
            v = n[1].replace(" ", "")
        elif not fill:
            raise Cannot(f"its record's value `{v[:40]}` is not a number")
        out.setdefault({"dsb": "sb"}.get(m[1], m[1]) + ":" + m[2], []).append(f"+{e['offset']}:{e['size']}={v}")
    return [["$EDIT", "set", w, *(["--crc", crc] if crc else []), *x] for w, x in out.items()]


# ---- the work
class Work:
    def __init__(self, a):
        self.a, self.mp = a, make_plan()
        self.cases = {c["id"]: c for c in self.mp.load(a.catalog)[0]}
        self.rules = tally.load_rules("xfs")
        self.rows = {r[0]: r for r in (x.split("\t") for x in self.mp.make(a.catalog)[0].splitlines()[1:])}
        self.broken = {c: r for c, r in cb.cases(a.catalog).items() if r["class"] != "VAL"}   # their designs come from break files
        self.store = json.loads(STORE.read_text(encoding="utf-8")) if STORE.is_file() else {}
        self.recipes = self.read_recipes(a.recipes) if a.recipes else None
        self.fresh = {}

    def save(self):
        STORE.write_text(json.dumps(dict(sorted(self.store.items())), indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    @staticmethod
    def read_recipes(folder):
        """{ID: [(experiment, base)]} in the order of the tables."""
        if not folder.is_dir():
            sys.exit(f"make-designs: no folder {folder}")
        runs, out = {}, {}
        for p in sorted(folder.glob("*/*.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict) and "experiments" in d:
                for x in d["experiments"]:
                    b = x.get("base")
                    runs[p.parent.name, x["id"]] = (x, d.get("bases", {}).get(b) if isinstance(b, str) else b)
        for p in sorted(folder.glob("*.tsv")):
            for line in p.read_text(encoding="utf-8").splitlines():
                w = line.split("\t")
                for ref in w[-1].split(";") if re.fullmatch(r"XFS(-INV)?-[A-Z0-9]+-\d+", w[0]) else ():
                    m = re.fullmatch(r"([\w-]+)/out/([^;]+)\.txt", ref.strip())
                    if not m:
                        continue
                    if (m[1], m[2]) not in runs:
                        print(f"make-designs: {w[0]}: no experiment {ref.strip()}", file=sys.stderr)
                    else:
                        out.setdefault(w[0], []).append(runs[m[1], m[2]])
        return out

    # -- what a design was made from
    def record(self, cid):
        return self.cases.get(cid) or self.broken.get(cid)

    def of(self, cid):
        r = self.record(cid)
        out = {k: short(r.get(k)) for k in ("scenario", "build", "requires", "excludes")}
        out["reader"] = short((r.get("expected") or {}).get("reader"))
        out["tally-rule"] = short(self.rules[cid][0] if cid in self.rules else "-")
        if self.recipes is not None:
            out["recipe"] = short(self.recipes[cid]) if cid in self.recipes else None
        return out

    def changed(self, cid):
        if not self.record(cid):
            return ["retired"]
        then = self.store.get(cid, {}).get("of")
        if then is None:
            return ["never accepted"]
        return [k for k, v in self.of(cid).items() if v != then.get(k)]

    # -- the steps of one case
    def steps(self, cid, slug):
        had = self.store.get(cid)
        if had and had["by"] != "design" and (had["by"] == "hand" or not self.changed(cid)):
            return had
        new = {**self.make(cid, slug), "of": self.of(cid)}
        return new

    def make(self, cid, slug):
        edit, why, cfg = self.rows[cid][4] == "field-edit", [], None
        for x, base in (self.recipes or {}).get(cid, []):
            if bool(x.get("edits")) != edit or not base:
                why.append("its recipe is of the other method")
                continue
            try:
                cfg = cfg or self.configuration(slug)
                self.same_volume(base, cfg)
                if x.get("mount", "rw") != "rw" and x.get("mount") != base.get("mount"):
                    raise Cannot(f"it is mounted with `{x['mount']}` for the look")
                return {"by": "recipe", "from": x["id"], "vm": vm_steps(base.get("steps") or ":", base.get("end") == "shutdown"), "host": host_steps(x.get("edits") or [], x.get("crc")),
                        **({"end": base["end"]} if base.get("end", "umount") not in ("umount", "none") else {})}
            except Cannot as e:
                why.append(f"recipe {x['id']}: {e}")
        if edit:
            b = self.cases[cid].get("build", [])
            b = next(x for x in (b if isinstance(b, list) else [b]) if x["by"] == "field-edit")
            try:
                return {"by": "record", "vm": [], "host": record_steps(b)}
            except Cannot as e:
                why.append(str(e))
        elif self.formatted(slug).get(cid) == "volume":
            return {"by": "form", "vm": [], "host": []}
        raise Cannot("; ".join(why) or "no recipe, and the format alone does not make it")

    @staticmethod
    def same_volume(base, cfg):
        """Cannot when the recipe's volume has an option that the design's has not: its steps may give another form there."""
        have = {f: w.split(",") for f, w in zip(cfg["format"], cfg["format"][1:]) if re.fullmatch(r"-\w", f)}
        words = str(base.get("mkfs") or "").split()
        if ("crc=0" in str(base.get("mkfs"))) != ("crc=0" in have.get("-m", [])):
            raise Cannot("of the other version")
        for f, w in zip(words[::2], words[1::2]):
            for x in w.split(","):
                if x not in have.get(f, []) and not (x.endswith("=$RT") and any(y.startswith(x[:-3]) for y in have.get(f, []))):
                    raise Cannot(f"its volume has {f} {x}")
        if len(words) % 2:
            raise Cannot(f"its format `{' '.join(words)[:40]}`")
        for x in str(base.get("mount") or "rw").split(","):
            if x != "rw" and x not in cfg["mount"] and x != "rtdev=$R" and x != "logdev=$R":
                raise Cannot(f"its volume is mounted with {x}")

    def formatted(self, slug):
        """{ID: where} of the rules that a volume just formatted with the design's options holds."""
        if slug not in self.fresh:
            cfg = self.configuration(slug)
            with tempfile.TemporaryDirectory(prefix="xfs-design-", dir=os.environ.get("CORPUS_WORK_ROOT", "/root")) as d:
                disks = [Path(d) / f"{n}.img" for n in range(1 + len(cfg.get("devices", [])))]
                for p, size in zip(disks, [cfg["size"], *[x["size"] for x in cfg.get("devices", [])]]):
                    try:
                        with open(p, "wb") as f:
                            f.truncate(int(size[:-1]) << {"M": 20, "G": 30, "T": 40}[size[-1]])
                    except OSError as e:
                        raise Cannot(f"{slug}: a disk of {size} does not fit in {d} ({e.strerror}): set CORPUS_WORK_ROOT") from None
                argv = cfg["format"]
                for n in range(len(disks) - 1, 0, -1):
                    argv = [w.replace(f"$IMG{n}", str(disks[n])) for w in argv]
                r = subprocess.run([argv[0], "-q", "-f", *argv[1:], str(disks[0])], capture_output=True, text=True,
                                   env={**os.environ, "SOURCE_DATE_EPOCH": "1700000000", "DETERMINISTIC_SEED": "1"})
                if r.returncode:
                    raise Cannot(f"{slug}: {' '.join(cfg['format'])[:200]}: {(r.stderr + r.stdout).strip()[:300]}")
                facts = tx.facts(str(disks[0]), [(str(p), x["role"]) for x, p in zip(cfg.get("devices", []), disks[1:])])
            if facts["errors"]:
                raise Cannot(f"{slug}: the formatted volume does not read: {facts['errors'][:2]}")
            self.fresh[slug] = tally.match(facts, self.rules, tx.VOLUME_PREFIXES)
        return self.fresh[slug]

    # -- a design
    def configuration(self, slug):
        """From the plan's format column; Cannot when it says more than options. A design that is there keeps its own."""
        p = CAT / "designs" / f"{slug}.json"
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))["configuration"]
        text, state, size, _ = self.mp.FIXTURES[slug]
        opts, _, rest = re.sub(r"\([^)]*\)", "", text).partition(";")
        rest = re.sub(r"(one |several )?field edits?.*|the cut|\$EDIT log-append", "", rest).strip()
        if re.match(r"\s*(field edit|\$EDIT)", opts):
            opts = ""
        words, given, plain = opts.split(), collections.OrderedDict(), []
        while words:
            w = words.pop(0)
            if w == "--unsupported":
                plain.append(w)
            elif re.fullmatch(r"-[mbdilnrsL]", w) and words:
                given.setdefault(w, []).extend(words.pop(0).split(","))
            else:
                raise Cannot(f"the plan's format is not only options (`{w}`): write the design's `configuration` by hand")
        if rest:
            raise Cannot(f"the plan's format says `{rest[:60]}`: write the design's `configuration` by hand")
        if "-L" in given:
            raise Cannot("the plan names a label: write the design's `configuration` by hand")
        v4 = "crc=0" in given.get("-m", [])
        have = collections.OrderedDict([
            ("-m", ["crc=0"] if v4 else ["crc=1", "finobt=1", "inobtcount=1", "bigtime=1", "rmapbt=1", "reflink=1", "metadir=1", "autofsck=repair"]),
            ("-b", ["size=4096"]), ("-s", ["size=512"]), ("-d", ["agcount=4", "noalign"]),
            ("-i", ["size=512", "attr=2", "projid32bit=1"] if v4 else ["size=512", "maxpct=25", "align=1", "sparse=1", "projid32bit=1", "nrext64=1", "exchange=1", "attr=2"]),
            ("-l", ["internal=1", "version=2", "size=64m", "lazy-count=1"]),
            ("-n", ["size=4096", "version=2", "ftype=1"] + ([] if v4 else ["parent=1"]))])
        sizes = [int(x) for x in str(size).split("+")]
        roles = [r for r, on in (("log", any(x.startswith("logdev=") for x in given.get("-l", []))),
                                 ("realtime", any(x.startswith("rtdev=") for x in given.get("-r", [])))) if on]
        if len(roles) != len(sizes) - 1:
            raise Cannot(f"the plan's sizes {size} do not fit its devices {roles}: write the design's `configuration` by hand")
        for flag, new in given.items():
            old = have.setdefault(flag, [])
            for x in new:
                k = x.split("=")[0]
                gone = {k} | ({"agcount"} if k == "agsize" else set()) | ({"noalign"} if k in ("su", "sunit") else set()) | ({"internal"} if k == "logdev" else set())
                old[:] = [y for y in old if y.split("=")[0] not in gone]
                if k in ("logdev", "rtdev"):
                    x = f"{k}=$IMG{1 + roles.index('log' if k == 'logdev' else 'realtime')}"
                old.append(x)
        have["-m"].append("uuid=" + UUID + hashlib.sha256(slug.encode()).hexdigest()[:12])
        cfg = {"size": f"{sizes[0]}M"}
        if roles:
            cfg["devices"] = [{"role": r, "size": f"{n}M"} for r, n in zip(roles, sizes[1:])]
        cfg["format"] = ["mkfs.xfs", *plain, *[w for f, x in have.items() for w in (f, ",".join(x))], "-L", re.sub(r"^xfs-(4k-)?", "", slug)[:12].rstrip("-"), "-K"]
        cfg["mount"] = [f"{'logdev' if r == 'log' else 'rtdev'}=/dev/vd{chr(ord('b') + n)}" for n, r in enumerate(roles)]
        return cfg

    def write(self, slug, ids):
        p = CAT / "designs" / f"{slug}.json"
        had = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
        parts, bad = {}, []
        cfg = self.configuration(slug)
        state = self.mp.FIXTURES[slug][1]
        for c in ids:
            try:
                x = self.steps(c, slug)
                if ("end" in x) != (state == "dirty log"):
                    raise Cannot("its recipe ends in a crash, the plan's image does not" if "end" in x else "the plan's image ends in a crash, its steps do not say so")
                parts[c] = x
            except Cannot as e:
                bad.append((c, str(e)))
        for c, why in bad:
            print(f"{slug}\t{c}\t{why}")
        if not parts or bad and not self.a.partial:
            print(f"{slug}: not written: {len(bad)} of {len(ids)} cases have no steps")
            return False
        d = {"slug": slug, "purpose": had.get("purpose") or self.mp.FIXTURES[slug][3].rstrip(".") + "."}
        d.update({k: v for k, v in had.items() if k not in ("slug", "purpose", "configuration", "steps")})
        d["configuration"], d["steps"] = cfg, self.assemble(cfg, parts, state == "dirty log")
        p.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.store.update(parts)
        by = collections.Counter(x["by"] for x in parts.values())
        print(f"{slug}: {len(parts)} cases ({', '.join(f'{n} {k}' for k, n in sorted(by.items()))}), {len(d['steps'])} steps" + (f"; {len(bad)} left out" if bad else ""))
        return not bad

    @staticmethod
    def assemble(cfg, parts, dirty):
        ids, steps = list(parts), []
        one = lambda c, argv: {"case": [c], "argv": argv}  # noqa: E731
        if dirty:   # write-back held off, or the time since the mount decides what is in the log (SKILL.md)
            mount = ["mount", "-t", "xfs", *(["-o", ",".join(cfg["mount"])] if cfg["mount"] else []), "$DEV", "$MOUNT"]
            steps += [{"case": ids, "argv": a} for a in (["umount", "$MOUNT"], ["$OPS", "hold-writeback"], mount)]
        vm = {c: list(x["vm"]) for c, x in parts.items()}
        if not any(vm.values()):   # a volume with one file at least, so that a reader has something to read
            vm[ids[0]] = [["$CONTENT", "write", "$C/subject", "--size", "8192"]]
        folders = [c for c in ids if vm[c]]
        steps.append({"case": ids, "argv": ["mkdir", "-p", *[f"$MOUNT/cases/{c}" for c in folders]]})
        for c in ids:
            for a in vm[c]:
                if a[:2] == ["$CONTENT", "write"] and "--seed" not in a:
                    a = [*a[:3], "--seed", "$SEED", "--identity", a[2].replace("$C", f"/cases/{c}"), *a[3:]]
                if dirty and a[0] == "$CONTENT" and "," in (a[a.index("--ranges") + 1] if "--ranges" in a else ""):
                    a = ["$OPS", "write-direct", *a[2:]]
                steps.append(one(c, [re.sub(r"\$C(?![A-Z])", f"$MOUNT/cases/{c}", w) for w in a]))
        if dirty:
            steps += [{"case": ids, "argv": a} for a in (["xfs_spaceman", "-c", "prealloc -s", "$MOUNT"], ["sync", "-f", "$MOUNT"])] + [{"crash": "shutdown", "case": ids}]
        disks = [w for n, x in enumerate(cfg.get("devices", []), 1) for w in ("--log" if x["role"] == "log" else "--rt", f"$IMG{n}")]
        for c in ids:
            for a in parts[c]["host"]:
                a = [w.replace("$c", f"/cases/{c}").replace("$C", f"/cases/{c}") for w in a]
                steps.append({"where": "host", **one(c, [a[0], *disks, *a[1:]] if a[0] == "$EDIT" else a)})
        return steps


# ---- break files
def break_files(catalog=CAT):
    """{stem of a break file: (case, the name its folder under /cases has, the image name that seeds its UUID, or None)}: a file is named by
    its case, or by an older rule and number, which names.tsv translates."""
    records, out = cb.cases(catalog), {}
    for r in cb.names(catalog):
        m = re.fullmatch(r"xfs-\w+-inv-.*-(\d+)", r["old_image"])
        if r["new"] in records and m:
            out[f"{r['old']}-{m[1]}"] = (r["new"], r["old"], r["old_image"])
    return {**{c: (c, c, None) for c in records}, **out}


def break_file(cid, catalog=CAT):
    """The break file of a case, or None."""
    stems = [s for s, x in break_files(catalog).items() if x[0] == cid]
    return next((p for s in stems for p in [catalog / "breaks" / f"{s}.json"] if p.is_file()), None)


EDIT_KEYS = ({"db"}, {"ed"}, {"at", "size", "value", "order"}, {"rec", "off", "size", "value", "order"}, {"rec", "data", "size", "value", "order"}, {"rec", "zero"},
             {"item", "region", "off", "size", "value", "order", "op", "hdr", "match", "nth", "resize"}, {"batch"}, {"append"}, {"word", "size", "value"})
LOG_EDITS = {"rec", "item", "batch", "append", "word"}


def moved(edits, top):
    """The edits of a break file for a volume whose files lie in `top` and not at the root; None when one is about the root itself, or about
    what group 0 has: a folder below the root lies in another group."""
    def path(m):
        return m[1] + top + m[2]
    out = []
    for e in edits:
        t = json.dumps(e, ensure_ascii=False)
        if re.search(r"'/'|\"path /\"|\"/\\.|(agi|agf|short)\(0[,)]", t):
            return None
        out.append(json.loads(re.sub(r"('path |'|\"path |\")(/(?!company/)[^'\"]+)(?!['\"], *(?:meta=)?1\))(?=['\"])", path, t)))
    return out


def many(shell):
    """A break base's shell for unrolled(): variables filled in, and a loop that makes a file for each number one `__fill PREFIX COUNT SIZE`."""
    for m in re.finditer(r"(?:^|;)\s*([A-Z])=(\w+);", shell):
        shell = re.sub(r"\$%s\b" % m[1], m[2], shell.replace(m[0], ";", 1))
    used = set()

    def fill(m):
        lo, hi = ([1, int(m[2])] if not m[3] else [int(m[2]), int(m[3])])
        parts = [re.fullmatch(r"\s*(?::|echo ([^>]*?)) *>([\w./]*)\$%s\s*" % m[1], x) for x in m[4].strip().rstrip(";").split(";")]
        if hi - lo < 20 or not all(parts):
            return m[0]
        again = f"{lo}_" if any(x[2] in used for x in parts) else ""   # a second loop that goes on with the numbers of the first
        used.update(x[2] for x in parts)
        return "; ".join(f"__fill {(x[2] or '.') + again} {hi - lo + 1} {0 if x[1] is None else len(x[1].replace('$' + m[1], str(hi)).encode()) + 1}" for x in parts)
    return re.sub(r"for (\w+) in \$\(seq (?:-w )?(\d+)(?: (\d+))?\); *do +((?:(?!\bdone\b|\bfor\b).)*?); *done", fill, shell)


def patterned(c):
    """A write of one repeated byte as content that says where it belongs: `xfs_io ... pwrite` in pieces; more than four ranges with direct I/O."""
    if c[0] != "xfs_io" or not any(w.startswith("pwrite") for w in c):
        return [c]
    size = lambda w: int(w.rstrip("kmgKMG")) << {"k": 10, "m": 20, "g": 30}.get(w[-1].lower(), 0)  # noqa: E731
    opts, path, out, now, ranges = [w for w in c[1:-1] if re.fullmatch(r"-[fxrdst]+", w)], c[-1], [], [], []

    def flush():
        nonlocal now, ranges
        if ranges:
            how = ["$OPS", "write-direct"] if len(ranges) > 4 else ["$CONTENT", "write"]
            out.append([*how, path, "--seed", "$SEED", "--identity", path.replace("$C", "$I"), "--ranges", ",".join(ranges)])
        if now:
            out.append(["xfs_io", *opts, *[w for x in now for w in ("-c", x)], path])
        now, ranges = [], []
    cmds = [c[i + 1] for i, w in enumerate(c) if w == "-c"]
    for x in cmds:
        w = x.split()
        if w[0] == "pwrite":
            if now:
                flush()
            ranges.append(":".join(str(size(n)) for n in w[-2:]))
        else:
            if ranges:
                flush()
            now.append(x)
    flush()
    return out


def merged(steps):
    """xfs_io on one file, many times in a row: one call."""
    out = []
    for c in steps:
        if out and c[0] == "xfs_io" == out[-1][0] and c[-1] == out[-1][-1] and c[1] == "-c":
            out[-1] = [*out[-1][:-1], *c[1:]]
        else:
            out.append(c)
    return out


def break_design(path, files, records):
    """The design of a break file; Cannot when a part of it has no translation. The files lie at the volume's root, as in the file: an edit finds
    them by path. The options are the file's own words, with a fixed UUID: the volume must be the one run-break.py looked at."""
    if path.stem not in files:
        raise Cannot("no case has this break")
    cid, folder, image = files[path.stem]
    x = json.loads(path.read_text(encoding="utf-8"))
    b = x.get("base")
    if x.get("id") != path.stem:
        raise Cannot(f"its id is `{x.get('id')}`")
    known = {"id", "base", "edits", "crc", "mount", "note", "expected", "after", "needs", "run"}   # `after`, a write the run tried on the damage, and `needs` are not the image's
    if set(x) - known or not isinstance(b, dict) or set(b) - {"mkfs", "size", "mount", "rt", "steps", "end"}:
        raise Cannot("fields the format has not: " + ", ".join(sorted(set(x) - known | (set(b) if isinstance(b, dict) else {"base"})
                                                                          - {"mkfs", "size", "mount", "rt", "steps", "end"})))
    if x.get("run") is False:
        raise Cannot(f"run-break.py cannot run it: {x.get('needs')}")
    x.setdefault("crc", "recompute")
    if x["crc"] not in ("recompute", "stale", "force"):
        raise Cannot("`crc` is recompute, stale or force")
    if not x.get("edits"):
        raise Cannot("no edits")
    for e in x["edits"]:
        if not isinstance(e, dict) or not any(set(e) <= k for k in EDIT_KEYS):
            raise Cannot(f"the edit {json.dumps(e)[:60]}")
        if "at" in e and not 0 <= e["at"] < 512:   # the superblock of AG 0 is the one structure with a fixed place
            raise Cannot("an edit at a byte of the disk: name the structure")
        if "ed" in e and re.search(r"(?<!w)\(\s*\d{3,}\s*\)", e["ed"]) or any(re.match(r"(inode|fsblock|daddr) \d", w) for w in e.get("db", [])):
            raise Cannot(f"the edit {json.dumps(e)[:60]} names an inode or block by number")
    words, size, end = str(b.get("mkfs") or "").split(), str(b.get("size") or ""), b.get("end", "umount")
    if not re.fullmatch(r"\d+[mgt]", size) or not any(w.startswith("size=") or ",size=" in w for f, w in zip(words, words[1:]) if f == "-l"):
        raise Cannot("the base names its size (64m) and its log's (-l size=9m)")
    if end not in ("none", "umount", "shutdown"):
        raise Cannot(f"the end `{end}`")
    if end == "none" and (b.get("steps") or any(LOG_EDITS & set(e) for e in x["edits"])):
        raise Cannot("a volume that was never mounted, with steps or edits of its log: an image is always mounted once")
    if (x.get("mount") or "rw").replace("ro", "rw") != (b.get("mount") or "rw"):
        raise Cannot(f"the look is mounted with `{x.get('mount')}`, the base with `{b.get('mount')}`")
    role = "log" if "logdev=$RT" in str(b.get("mkfs")) else "realtime"
    if ("$RT" in str(b.get("mkfs"))) != bool(b.get("rt")):
        raise Cannot("a second disk needs both `rt` and $RT")
    block = next((re.search(r"(?:^|,)size=(\w+)", w)[1] for f, w in zip(words, words[1:]) if f == "-b" and "size=" in w), "4096")
    nbytes = int(block[:-1]) << 10 if block.endswith("k") else int(block)
    slug = cid.lower()
    image = image or f"xfs-{nbytes if nbytes < 1024 else f'{nbytes >> 10}k'}-{slug[4:]}"
    uuid = "uuid=" + UUID + hashlib.sha256(image.encode()).hexdigest()[:12]
    words = [w.replace("$RT", "$IMG1") for w in words]
    if "--unsupported" in words:
        words.remove("--unsupported")
    if not any("uuid=" in w for w in words):
        n = next((i for i, w in enumerate(words) if w == "-m"), None)
        words = [*words, "-m", uuid] if n is None else [*words[:n + 1], words[n + 1] + "," + uuid, *words[n + 2:]]
    cfg = {"size": size.upper()}
    if b.get("rt"):
        cfg["devices"] = [{"role": role, "size": str(b["rt"]).upper()}]
    cfg["format"] = ["mkfs.xfs", "--unsupported", *words, "-K"]
    cfg["mount"] = [o.replace("$RT", "/dev/vdb").replace("$R", "/dev/vdb") for o in str(b.get("mount") or "rw").split(",") if o != "rw"]
    steps, crash = [], end == "shutdown"
    # observe's reader reads the case's folder: a break that only shows when something is read has its files there
    word, top = str((x.get("expected") or {}).get("reader")), f"/cases/{folder}"
    edits = None if word in ("refuses", "read-only-only") or not b.get("steps") else moved(x["edits"], top)
    if edits is None:
        edits, top = x["edits"], ""
    if top:
        steps.append({"argv": ["mkdir", "-p", f"$MOUNT{top}"]})
    if crash:
        steps += [{"argv": a} for a in (["umount", "$MOUNT"], ["$OPS", "hold-writeback"],
                                        ["mount", "-t", "xfs", *(["-o", ",".join(cfg["mount"])] if cfg["mount"] else []), "$DEV", "$MOUNT"])]
    for a in (y for x in merged(vm_steps(many(b.get("steps") or ":"), crash, 6000)) for y in patterned(x)):
        if a[:2] == ["$CONTENT", "write"] and "--seed" not in a:
            a = [*a[:3], "--seed", "$SEED", "--identity", a[2].replace("$C", top), *a[3:]]
        steps.append({"argv": [re.sub(r"\$C(?![A-Z])", f"$MOUNT{top}", re.sub(r"^\$I(?=/|$)", top, w)) for w in a]})
    if crash:
        steps.append({"crash": "shutdown-logflush"})   # run-break.py's `shutdown -f`
    steps.append({"where": "host", "case": [cid], "argv": ["$BREAK", json.dumps({"edits": edits, "crc": x["crc"]}, ensure_ascii=False), "$IMG"]})
    return {"slug": slug, "purpose": f"{cid}: {str(x.get('note') or records[cid].get('mistake') or records[cid].get('scenario')).strip()[:400]}", "configuration": cfg, "steps": steps}


def breaks(what, names):
    files, records = break_files(), cb.cases(CAT)
    bad = 0
    for f in names:
        try:
            d = break_design(Path(f), files, records)
        except (Cannot, ValueError) as e:
            bad += 1
            print(f"{Path(f).name}\t{e}")
            continue
        if what == "break":
            (CAT / "designs" / f"{d['slug']}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
            print(d["slug"])
    print(f"make-designs: {len(names) - bad} of {len(names)} break files " + ("have a design" if what == "break" else "can become an image"))
    return 1 if bad else 0


def designs():
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((CAT / "designs").glob("*.json"))}


def held_by(d):
    return list(dict.fromkeys(c for s in d["steps"] for c in s.get("case") or []))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("write", "stale", "refresh", "accept", "sources", "check-break", "break"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--add", default="")
    ap.add_argument("--without", default="")
    ap.add_argument("--partial", action="store_true")
    ap.add_argument("--catalog", type=Path, default=CAT)
    ap.add_argument("--recipes", type=Path)
    a = ap.parse_args()
    if a.what in ("check-break", "break"):
        return breaks(a.what, a.names)
    os.chdir(ROOT)
    w, have, good = Work(a), designs(), True
    planned = lambda slug: [c for c, r in w.rows.items() if r[1] == slug]  # noqa: E731
    if a.what == "write":
        for slug in a.names:
            whole = slug in have and any(w.store.get(c, {}).get("by", "design") == "design" for c in held_by(have[slug]))
            if whole:
                sys.exit(f"{slug}: written whole by hand; it is not made here")
            ids = (held_by(have[slug]) if slug in have else planned(slug)) + [c for c in a.add.split(",") if c]
            ids = [c for c in dict.fromkeys(ids) if c in w.cases and c not in a.without.split(",")]
            if not ids or slug not in w.mp.FIXTURES:
                sys.exit(f"{slug}: not in the plan, or without a case")
            good &= w.write(slug, ids)
            w.save()
    elif a.what == "accept":
        for name in a.names:
            for c in held_by(have[name]) if name in have else [name]:
                if not w.record(c):
                    sys.exit(f"{c}: no such active record: take it out of the design")
                old = w.store.setdefault(c, {"by": "design"})
                old["of"] = {**old.get("of", {}), **w.of(c)}
        w.save()
    elif a.what == "stale":
        n = 0
        for slug, d in have.items():
            hits = {c: x for c in held_by(d) for x in [w.changed(c)] if x}
            n += bool(hits)
            if hits:
                built = "built" if (ROOT / "images" / "xfs" / f"{slug}.manifest.json").is_file() else "not built"
                print(f"{slug}\t{built}\t" + "; ".join(f"{c} {'+'.join(x)}" + ("" if w.store.get(c, {}).get("by") in ("recipe", "record", "form") else " (by hand)")
                                                       for c, x in hits.items()))
        print(f"make-designs: {n} of {len(have)} images have a changed record" + ("" if a.recipes else "; recipes not compared"))
        good = not n
    elif a.what == "refresh":
        for slug in a.names or list(have):
            ids = held_by(have[slug])
            if not any(w.changed(c) for c in ids):
                continue
            hand = [c for c in ids if w.store.get(c, {}).get("by", "design") == "design"]
            if hand:
                print(f"{slug}: written whole by hand: look at {', '.join(c for c in ids if w.changed(c))}, then `accept`")
                good = False
                continue
            before = json.dumps(have[slug])
            good &= w.write(slug, [c for c in ids if c in w.cases])
            w.save()
            print(f"{slug}: " + ("the steps stay as they were" if json.dumps(designs()[slug]) == before else "changed: build it again"))
    else:
        total = collections.Counter()
        for slug in a.names or [s for s in w.mp.FIXTURES if planned(s)]:
            for c in planned(slug):
                try:
                    by, why = w.steps(c, slug)["by"], ""
                except Cannot as e:
                    by, why = "hand needed", str(e)
                total[by] += 1
                if a.names:
                    print(f"{slug}\t{c}\t{by}\t{why}")
        print("make-designs: " + ", ".join(f"{n} {k}" for k, n in total.most_common()))
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
