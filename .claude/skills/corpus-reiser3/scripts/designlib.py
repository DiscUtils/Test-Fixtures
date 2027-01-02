"""How the designs of the ReiserFS images are written. An Image is one fixture: the options of mkreiserfs, its disks and its steps; `with im.case("SUPER-001")` names the case that the
steps after it belong to (REISER3-VAL- in front, unless the word begins with another class). In names `@` is the case's folder, /cases/<the ID of when the set was built> (names.tsv); with root=True there is none and `@` is the
root. What a wrong reader shows (`shows`) is the record's own `mistake`.

Contents are the generator's; the path of a file is its identity. The UUID follows from the configuration and the steps before the first edit, so volumes that lie beside each other in
one VM never share one. A crash step ends the steps on the mounted volume. Python 3.9+, standard library only; imported, not run."""
import hashlib
import json
import re
import uuid
from pathlib import Path

import stored

SEED = "reiserfs"                                              # of the contents on the disks, which were made before the set was called reiser3
CATALOG = Path(__file__).resolve().parents[4] / "catalog" / "reiser3"
IMAGES = {}                                                    # slug -> Image, in the order of the tables
RECORDS = {r["id"]: r for r in map(json.loads, (CATALOG / "cases.jsonl").read_text(encoding="utf-8").splitlines()) if "scenario" in r}


def full(c):
    return f"REISER3-{c}" if re.match(r"(VAL|DMG|GRD|CHK)-", c) else f"REISER3-VAL-{c}"


class Case:
    def __init__(self, im, cid, root):
        self.im, self.id, self.root = im, cid, root

    def __enter__(self):
        self.outer, self.im.now = self.im.now, self
        return self

    def __exit__(self, *_):
        self.im.now = self.outer


class Image:
    def __init__(self, slug, size="12M", form="3.6", log="513", options=(), mount=(), others=(), missing=0, purpose="", one_boot=True, reader="6.12", tool=None, **extra):
        """log: -s of mkreiserfs, None for the standard one. others: [(role, size)] of further disks; missing: how many of the last ones the
        image does not have any more. reader: the kernel of the view.
        tool: a whole format command instead."""
        slug = "reiser3-" + slug
        if slug in IMAGES:
            raise ValueError(f"two images are named {slug}")
        self.slug, self.size, self.form, self.tool = slug, size, form, tool
        self.options = [*(["-s", str(log)] if log else []), *options]
        self.mount, self.others, self.purpose, self.one_boot, self.extra = ["noatime", "user_xattr", "acl", *(["attrs"] if form == "3.6" else []), *mount], list(others), purpose, one_boot, extra
        self.missing, self.reader = missing, reader
        self.steps, self.cases, self.now = [], {}, None
        IMAGES[slug] = self

    def case(self, *cids, root=False):
        """Several cases: one thing on the disk shows them all; the first has the folder."""
        cids = [full(c) for c in cids]
        for c in cids:
            if c not in RECORDS:
                raise ValueError(f"no case {c}")
        new = cids[0] not in self.cases
        for c in cids:
            self.cases.setdefault(c, Case(self, c, root))
        c = self.cases[cids[0]]
        if new and not c.root:
            self._add(["mkdir", "$MOUNT" + stored.folder(c.id)], cids)
        return c

    def state(self, *cids):
        """Cases that are a state of the whole volume."""
        return self.case(*cids, root=True)

    # ---- steps
    def _add(self, argv, case=None, host=False):
        case = case or ([self.now.id] if self.now else None)
        self.steps.append({"argv": [str(a) for a in argv], **({"where": "host"} if host else {}), **({"case": case} if case else {})})

    def at(self, text):
        top = "" if self.now is None or self.now.root else stored.folder(self.now.id)
        return re.sub(r"^@(?=/|$)", "$MOUNT" + top, str(text))

    def vm(self, *argv):
        self._add([self.at(a) for a in argv])

    def path(self, name):
        return self.at(name if name[:1] in "@$" else "@/" + name)

    def mkdir(self, *names):
        self.vm("mkdir", *[self.path(n) for n in names])

    def w(self, name, size=100, ranges=None, version=None):
        """The generator's bytes into a file: `size` from its start, or the ranges OFF:LEN[,...]."""
        p = self.path(name)
        if not size and not ranges:
            return self.vm("touch", p)
        self.vm("$CONTENT", "write", p, "--seed", "$SEED", "--identity", p.replace("$MOUNT", "") + (f"#{version}" if version else ""), *(["--ranges", ranges] if ranges else ["--size", size]))

    def ops(self, word, name, *args):
        made = word in ("files", "links", "collide", "turns", "steps", "spin")
        self.vm("$OPS", word, self.path(name), *args, *(["--root", "$MOUNT", "--seed", "$SEED"] if made else []))

    def files(self, folder, name, count, size, *more, first=0):
        self.ops("files", folder, name, first, count, size, *more)

    def setx(self, name, attribute, value):
        self.ops("setxattr", name, attribute.encode().hex(), value.hex() if isinstance(value, bytes) else value.encode().hex() or "-")

    def fsync(self, *names):
        self.vm("$OPS", "fsync", *[self.path(n) for n in names])

    def sync(self):
        self.vm("sync", "-f", "$MOUNT")

    def remount(self, *options):
        self.vm("mount", "-o", ",".join(["remount", *options]), "$MOUNT")

    def open(self, *options):
        self.vm("mount", "-t", "reiserfs", "-o", ",".join([*self.mount, *options]), "$DEV", "$MOUNT")

    def close(self):
        self.vm("umount", "$MOUNT")

    def again(self, *options):
        """A session ends, the next begins."""
        self.close()
        self.open(*options)

    def crash(self):
        """The power goes with the volume mounted: what fsync wrote is in the log only."""
        self.steps.append({"crash": "poweroff", **({"case": [self.now.id]} if self.now else {})})

    def power(self):
        """The volume as a power cut would leave it now, with files open; the next session can begin in the same boot."""
        self.vm("$OPS", "freeze", "$DEV", "frozen")
        self.vm("$OPS", "let-go", "$MOUNT")
        self.close()
        self.vm("$OPS", "thaw", "frozen", "$DEV")

    def as_cut(self):
        """The power goes; then a read-only mount replays the log and does not finish what was under way."""
        self.power()
        self.vm("mount", "-t", "reiserfs", "-o", "ro", "$DEV", "$MOUNT")
        self.close()

    def ed(self, *edits, log=False):
        """Each edit is a text of reiserfsedit.py; `@/` in it is the case's folder."""
        argv = []
        for e in edits:
            e = e.replace("@/", self.at("@/").replace("$MOUNT", ""))
            argv += ([";"] if argv else []) + e.split(" ")
        self._add(["$REISERFSEDIT", "$IMG", *(["$IMG1"] if log else []), "--", *argv], host=True)

    def host(self, *argv):
        self._add(argv, host=True)

    # ---- the design
    def design(self):
        first = []
        for s in self.steps:
            if s.get("where") == "host":
                break
            first.append(s.get("argv") or [s["crash"]])
        key = hashlib.sha256(json.dumps([self.form, self.options, self.size, self.mount, first]).encode()).digest()
        fmt = self.tool or ["mkreiserfs", "-f", "-f", "-q", "--format", self.form, *(["-u", str(uuid.UUID(bytes=key[:16], version=4))] if self.form == "3.6" else []), *self.options, "$IMG"]
        cfg = {"size": self.size, "exact_size": True, "format": fmt, "mount": self.mount, "one_boot": self.one_boot}
        if self.others:
            n = len(self.others) - self.missing
            cfg["devices"] = [{"role": r, "size": s, **({"missing": True} if i >= n else {})} for i, (r, s) in enumerate(self.others)]
        steps = [dict(s) for s in self.steps]
        told = {c for s in steps for c in s.get("case") or []}
        silent = [c for c in self.cases if c not in told]
        if silent:
            s = next(s for s in steps if s.get("argv", [""])[0] in ("$CONTENT", "touch", "$OPS"))
            s["case"] = [*(s.get("case") or []), *silent]
        d = {"slug": self.slug, "purpose": self.purpose, "seed": SEED, "configuration": cfg, "steps": steps, "shows": {c: RECORDS[c]["mistake"] for c in self.cases}}
        d.update(self.extra)
        return d
