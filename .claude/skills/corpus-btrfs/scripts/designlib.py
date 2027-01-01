"""How the designs of the Btrfs images are written. An Image is one fixture: the options of mkfs.btrfs, its devices and its steps; `with im.case(ID, shows)` names
the case that the steps after it belong to. In names `@` is the case's folder, /cases/<name>, with the name that the disks carry (names.tsv: the case's older name where it had one); with
root=True there is none and `@` is the root.

Contents are the generator's; the path of a file is its identity, `path#2` that of bytes written later. The volume's and the device's UUID follow from
the configuration and the steps before the first edit, so volumes that lie beside each other in one VM never share one, and images of one base do. A crash step ends the steps on the
mounted volume. Python 3.9+, standard library only; imported, not run."""
import hashlib
import json
import re
import uuid
from pathlib import Path

SEED = "btrfs"
MOUNT = ["noatime", "nodiscard", "commit=300"]
CATALOG = Path(__file__).resolve().parents[4] / "catalog" / "btrfs"
IMAGES = {}                                                    # slug -> Image, in the order of the tables
OK = []                                                        # (check, case, reason) for rule-ok.tsv


class Case:
    def __init__(self, im, cid, shows, root):
        self.im, self.id, self.shows, self.root, self.forms = im, cid, shows, root, []
        self.folder = FOLDERS.get(cid, cid)

    def __enter__(self):
        self.outer, self.im.now = self.im.now, self
        return self

    def __exit__(self, *_):
        self.im.now = self.outer


def _folders():
    """{case: the name of its folder under /cases}: a disk keeps the names of the day it was built (catalog/btrfs/names.tsv)."""
    p = CATALOG / "names.tsv"
    rows = [x.split("\t") for x in p.read_text(encoding="utf-8").splitlines()[1:]] if p.is_file() else []
    return {r[2]: r[0] for r in rows if r[0] and r[2] not in ("", "-") and not r[5].startswith(("merged", "back"))}


FOLDERS = _folders()


def _accept():
    """catalog/btrfs/accept.tsv: image, a part of what the build names, and why that is right."""
    p = CATALOG / "accept.tsv"
    return [x.split("\t") for x in p.read_text(encoding="utf-8").splitlines()[1:]] if p.is_file() else []


ACCEPT = _accept()


def expand(rule):
    """The short names of the tables: `ext.holes>=1` is btrfs:ext.holes>=1."""
    return re.sub(r"(^|[&|] )(!?)(?!btrfs:)(?=[a-z_]+\.)", r"\1\2btrfs:", rule)


class Image:
    def __init__(self, slug, options=(), size="256M", others=(), mount=(), plain=False, purpose="", tool="mkfs.btrfs", spare=(), order=None, breaks=(), missing=0, **extra):
        """others: the sizes of the further devices. spare: of devices behind these that the format leaves blank. order: the disks' numbers as the format takes them,
        when not 0, 1, 2 ...; the view opens disk 0. missing: how many of the last disks are no part of the fixture. breaks: the rules that a valid case breaks all the same, one copy of several damaged. plain: the engine's /cases is taken away again, so the first file has the inode number that the catalog's records count with."""
        if slug in IMAGES:
            raise ValueError(f"two images are named {slug}")
        self.slug, self.tool, self.options, self.size, self.others = slug, tool, list(options), size, list(others)
        self.mount, self.purpose, self.extra = [*MOUNT, *mount], purpose, extra
        self.old = "btrfs-progs" in extra.get("writers", {})      # an old mkfs.btrfs cannot be told the device's UUID
        self.spare, self.order, self.breaks, self.missing = list(spare), order, breaks, missing
        self.steps, self.cases, self.now, self.plain, self.source = [], {}, None, plain, None
        if plain:
            self.vm("rmdir", "$MOUNT/cases")
        self.gone = {}
        IMAGES[slug] = self

    def case(self, cid, shows="", root=False, forms=()):
        """forms: rules that must each hold on an object of the case (make-designs.py try): a record that is about more than one object."""
        c = self.cases.get(cid)
        if c is None:
            c = self.cases[cid] = Case(self, cid, shows, root)
            if not root:
                self._add(["mkdir", f"$MOUNT/cases/{c.folder}"], [cid])
        c.forms += [expand(x) for x in forms]
        return c

    def left(self, folder):
        """What stays on the disk of a case that left the catalog: its steps under its folder, and no case."""
        c = self.gone.get(folder)
        if c is None:
            c = self.gone[folder] = Case(self, None, "", False)
            c.folder = folder
            self._add(["mkdir", f"$MOUNT/cases/{folder}"])
        return c

    def tree(self):
        """The steps from here on make the folder that `mkfs.btrfs --rootdir $SRC` reads; there are none on the volume, which the build does not mount."""
        self.source = self.steps
        self._add(["mkdir", "$MOUNT/cases"])

    # ---- steps
    def _add(self, argv, case=None, host=False):
        case = case or ([self.now.id] if self.now else None)
        self.steps.append({"argv": [str(a) for a in argv], **({"where": "host"} if host else {}), **({"case": case} if case else {})})

    def at(self, text):
        top = "" if self.now is None or self.now.root else f"/cases/{self.now.folder}"
        return re.sub(r"^@(?=/|$)", "$MOUNT" + top, str(text))

    def vm(self, *argv):
        self._add([self.at(a) for a in argv])

    def path(self, name):
        return self.at(name if name[:1] in "@$" else "@/" + name.lstrip("/"))

    def w(self, name, size=700, ranges=None, stream=None, version=None):
        """The generator's bytes into a file: `size` from its start, or the ranges OFF:LEN[,...]. stream=1 does not compress. version: a later content of the same file."""
        p = self.path(name)
        if not size and not ranges:
            return self.vm("touch", p)
        self.vm("$CONTENT", "write", p, "--seed", "$SEED", "--identity", p.replace("$MOUNT", "") + (f"#{version}" if version else ""),
                *(["--ranges", ranges] if ranges else ["--size", str(size)]), *(["--stream", str(stream)] if stream else []))

    def ops(self, word, name, *args):
        self.vm("$OPS", word, self.path(name), *args)

    def zeros(self, name, ranges):
        self.ops("zeros", name, ranges)

    def fsync(self, *names):
        self.vm("$OPS", "fsync", *[self.path(n) for n in names])

    def sync(self):
        self.vm("sync", "-f", "$MOUNT")

    def remount(self, *options):
        self.vm("mount", "-o", ",".join(["remount", *options]), "$MOUNT")

    def swap(self, disk):
        """The volume is unmounted, and disk 0 changes places with another: the engine mounts disk 0 only."""
        self.close()
        self.vm("$OPS", "swap-disks", "$DEV", disk)

    def open(self, *options, scan=()):
        """Mount disk 0; scan: the other disks of its volume, those the kernel shall know."""
        if scan:
            self.vm("btrfs", "device", "scan", *scan)
        self.vm("mount", "-t", "btrfs", "-o", ",".join([*self.mount, *options]), "$DEV", "$MOUNT")

    def close(self):
        """Unmount, and the kernel forgets which disks belong together."""
        self.vm("umount", "$MOUNT")
        self.vm("btrfs", "device", "scan", "--forget")

    def reopen(self, *options):
        """Unmount and mount: what the driver keeps in memory about the volume is gone."""
        self.vm("umount", "$MOUNT")
        self.open(*options)

    def crash(self, *cases):
        """The power goes, with the volume mounted: what fsync wrote is in the log only."""
        self.steps.append({"crash": "poweroff", **({"case": list(cases)} if cases else {})})

    def ed(self, *argv):
        self._add(["$BTRFSEDIT", "$IMG", "--", *argv], host=True)

    def host(self, *argv):
        self._add(argv, host=True)

    # ---- the design
    def design(self):
        images = [f"$IMG{n or ''}" for n in self.order or range(len(self.others) + 1)]
        first = []
        for s in self.steps:
            if s.get("where") == "host":
                break
            first.append(s.get("argv") or [s["crash"]])
        key = hashlib.sha256(json.dumps([self.tool, self.options, self.size, self.others, self.mount, first]).encode()).digest()
        uuids = ["-U", str(uuid.UUID(bytes=key[:16], version=4))] + ([] if self.others else ["--device-uuid", str(uuid.UUID(bytes=key[16:], version=4))])
        cfg = {"size": self.size, "exact_size": True, "format": [self.tool, "-q", *(uuids[:len(uuids) if not self.old else 2] if self.tool == "mkfs.btrfs" else ["-U", uuids[1], "-E", f"hash_seed={uuids[3]}"]), *self.options, *images], "mount": self.mount, "one_boot": self.source is None, **({"read_only": True} if self.source is not None else {})}
        if self.others or self.spare:
            sizes = self.others + self.spare
            cfg["devices"] = [{"role": "device", "size": x, **({"missing": True} if n >= len(sizes) - self.missing else {})} for n, x in enumerate(sizes)]
        d = {"slug": self.slug, "purpose": self.purpose or "; ".join(self.cases), "seed": SEED, "configuration": cfg, "steps": [dict(s) for s in self.steps]}
        if self.source is not None:
            n = next((i for i, s in enumerate(d["steps"]) if s.get("where") == "host"), len(d["steps"]))
            d["source"] = [{**s, "argv": [a.replace("$MOUNT", "$SRC") for a in s["argv"]]} for s in d["steps"][:n]]
            d["steps"] = d["steps"][n:]
            cfg["format"][-1:-1] = ["--rootdir" if self.tool == "mkfs.btrfs" else "-d", "$SRC"]
        told = {c for s in d["steps"] + d.get("source", []) for c in s.get("case") or []}
        silent = [c for c in self.cases if c not in told]
        if silent:                                             # a state of the volume: the first file written after the format shows it
            s = next(s for s in d.get("source", []) + d["steps"] if s.get("argv", [""])[0] in ("$CONTENT", "touch", "$OPS"))
            s["case"] = [*(s.get("case") or []), *silent]
        d["shows"] = {c: x.shows for c, x in self.cases.items()}
        d.update(self.extra)
        if any(s.get("argv", [])[:3] == ["btrfs", "subvolume", "snapshot"] for s in d["steps"]):        # what is received is one too
            d["content"] = {**snapshots(d), **(d.get("content") or {})}
        ok = [{"text": t, "reason": why} for slug, t, why in ACCEPT if slug == self.slug]
        if ok:
            d["accepted"] = ok
        return d


def snapshots(d):
    """The `content` of the files that lie in a snapshot at the end: the engine's reading of the log knows no copy of a whole folder."""
    import copy

    import contents
    import envlib
    if envlib.FMT is None:
        envlib.use("btrfs")
    fs, tops = contents.Files(), {"/"}
    made = []
    for s in contents.with_stream(d)["steps"]:
        a = [x.replace("$SEED", d["seed"]) for x in s.get("argv") or [] if x != "-r"]
        if a[:3] == ["btrfs", "subvolume", "create"]:
            tops |= {contents.view_path(x) for x in a[3:]}
        elif a[:3] == ["btrfs", "subvolume", "snapshot"] or a[:2] == ["$OPS", "resend"]:
            src, dst = (contents.view_path(a[2]), contents.view_path(a[3]).rstrip("/") + "/" + a[2].rsplit("/", 1)[1]) if a[1] == "resend" else (contents.view_path(a[3]).rstrip("/"), contents.view_path(a[4]))
            inner = [t for t in tops if t != "/" and t.startswith(src + "/")]
            for p, f in list(fs.files.items()):
                if p.startswith(src + "/") and not any(p.startswith(t + "/") for t in inner):
                    fs.files[dst + p[len(src):]] = copy.deepcopy(f)
            fs.folders |= {dst} | {dst + p[len(src):] for p in list(fs.folders) if p.startswith(src + "/") and not any((p + "/").startswith(t + "/") for t in inner)}
            tops.add(dst)
            made.append(dst + "/")
            continue
        for op in contents.operations(a) if a and s.get("where") != "host" else ():
            if op[0] == "move" and op[1] in tops:
                tops.add(fs.target(op[1], op[2]))
            fs.apply(*op)
    return {p: fs.ranges(p) for p in sorted(fs.files) if any(p.startswith(m) for m in made)}


def dump(d):
    return json.dumps(d, indent=1, ensure_ascii=True) + "\n"
