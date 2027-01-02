#!/usr/bin/env python3
"""What the build log asked for against what the view says (conventions.md section 5, the order of truth, step 1): a name, a size, bytes, an
owner, a mode, an attribute, a link target or a time that a command gave is the right answer, whatever a reader shows.

Usage:
    python tools/corpus/common/written.py <format> [SLUG ...] [--images DIR] [--store DIR] [--out FILE] [--jobs N]

--images   the folder of the manifests and build logs (default images/<format>); --store: a further folder with views, plain or .zst
--out      the lines `fixture, case, verdict, compared, path, field, asked, shown, note` (tab separated, with that header)

A line per entry of `expect.cases`, or one per difference (at most 20 for an entry). Verdicts:
    agrees     every value that a command gave for the entry's objects is in the view
    differs    a value is not: the view is wrong, the format cannot store it, or a later step changed it. A person says which
    edited     it differs, and the disk was edited after it was written, or its writer crashed: the edit decides, not the command
    named      only names and types were given for them, and they agree
    unasked    no command gave anything for the entry's objects, or the entry is about the volume, whose own values are not compared (the
               note counts the values of its objects that agree): the source that defines the format decides
    unfollowed the log, a program in it or the listing cannot be followed here, or a closed writer made the disk: nothing is known. A person looks
What a command leaves to the writer (the time of a write, a default mode, the size of a folder) is not compared, nor is what a program that
this script does not know may have changed. Prints one line of counts. Exit 0; 1 with a `failed`; 2 when it could not run. Python 3.9+, standard library."""
import argparse
import base64
import collections
import copy
import datetime
import hashlib
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "phase2")]
import content  # noqa: E402
import contents  # noqa: E402
import envlib as el  # noqa: E402
import expect  # noqa: E402
import fixturelib as fl  # noqa: E402
import formats  # noqa: E402

COLUMNS = ("fixture", "case", "verdict", "compared", "path", "field", "asked", "shown", "note")
MOST = 20                  # differences listed for an entry
LARGEST = 200 << 20        # a longer view is not read into memory: its entries are `unfollowed`
MOST_OBJECTS = 2_000_000   # nor is a log followed that makes more than this
HASHED = 64 << 20          # more bytes than this of one file are not generated again
KINDS = {"c": "chardev", "u": "chardev", "b": "blockdev", "p": "fifo"}
HARMLESS = {"sync", "mount", "umount", "vm-run.sh", "true", "sleep", "sh", "stat", "ls", "cat", "readdir", "read", "checkpoint", "freeze",
            "quotacheck", "quotaon", "quotaoff", "xfs_freeze", "hold-writeback", "measure-verity", "crypt-keys", "add-keys", "fallocate",
            "chattr", "setquota", "set-quota", "xfs_quota", "swap-boot", "resize", "tune-sb", "crash", "xfs_growfs", "xfs_spaceman", "log-to-end",
            "mkfs.btrfs", "mkfs.ext4", "btrfstune", "fsync", "verity", "relocate"}   # they change no value that is compared
QUIET_IO = {"chattr", "fsync", "fdatasync", "syncfs", "sync", "chproj", "extsize", "cowextsize", "stat", "statfs", "bmap", "fiemap", "shutdown", "freeze", "thaw", "fsmap"}   # of xfs_io
CRASH = re.compile(r"\b(crash|poweroff|gdbcut\.py|shutdown)\b")
MAKERS = re.compile(r"^(truncate|mkfs\S*|mke2fs|mkudffs|mksquashfs|gensquashfs|sqfstar|genisoimage|vm-run\.sh|pvcreate|cp|qemu-img|fallocate)$")


class Node:
    """An object, with only what a command said of it."""

    def __init__(self, kind):
        self.kind, self.said, self.xattrs, self.loose, self.volume = kind, {}, {}, False, False   # volume: a subvolume of Btrfs


class Tree:
    """The objects that the log's commands leave, by path. `unclear`: paths below which an unknown program may have done anything."""

    def __init__(self):
        self.nodes, self.unclear, self.many = {"/": Node("dir")}, set(), 0

    def into(self, source, to):
        return f"{to.rstrip('/')}/{source.rsplit('/', 1)[1]}" if to in self.nodes and self.nodes[to].kind == "dir" else to

    def under(self, path):
        n = self.nodes.get(path)
        return [] if n is None else [path] if n.kind != "dir" else [p for p in self.nodes if p == path or p.startswith(path + "/")]

    def touched(self, path):
        """An entry of its folder came or went: the folder's times are the writer's."""
        up = self.nodes.get(path.rsplit("/", 1)[0] or "/")
        if up:
            up.said.pop("mtime", None)

    def make(self, path, kind):
        if path not in self.nodes:
            parts = path.strip("/").split("/")[:-1]
            for i in range(len(parts)):   # mkdir -p, or a folder that a program made
                self.nodes.setdefault("/" + "/".join(parts[:i + 1]), Node("dir"))
            self.nodes[path] = Node(kind)
            self.touched(path)
        return self.nodes[path]

    def apply(self, op, *a):
        if op == "folder":
            self.make(a[0], "dir")
        elif op in ("write", "zero", "byte", "size", "grow", "cut", "insert", "copy", "clone"):
            n = self.make(a[1] if op in ("copy", "clone") else a[0], "file")
            if op != "grow" or a[1]:
                n.said.pop("mtime", None)
        elif op == "remove":
            for p in self.under(a[0]):
                del self.nodes[p]
            self.touched(a[0])
        elif op == "move":
            to = self.into(*a)
            moved = {p: self.nodes.pop(p) for p in self.under(a[0])}
            for p in self.under(to) if moved else []:
                del self.nodes[p]
            self.nodes.update({to + p[len(a[0]):]: n for p, n in moved.items()})
            self.touched(a[0])
            self.touched(to)
        elif op == "link" and a[0] in self.nodes:
            to = self.into(*a)
            self.nodes[to] = self.nodes[a[0]]
            self.touched(to)
        elif op == "link":   # a file that a program made on its own (a quota file)
            self.unclear.add(self.into(*a))

    def run(self, argv):
        """One command of the log."""
        argv = argv[formats.program(argv):]
        word = Path(argv[0]).name
        if re.fullmatch(r"python3?(\.\d+)?", word) and len(argv) > 1:
            argv, word = argv[1:], Path(argv[1]).name
        args = argv[1:]
        if word in ("fsop.py", "ops.py") and args:
            word, args = args[0], args[1:]
        count = re.search(r" --count (\d+)", " ".join(args[:12]))
        self.many += int(count[1]) if count else 0
        if self.many > MOST_OBJECTS:
            raise ValueError(f"it makes over {MOST_OBJECTS} objects")
        ops = contents.operations(argv)
        for op in ops:
            if word == "rmdir":   # an empty folder: nothing below it to look for
                self.nodes.pop(op[1], None)
                self.touched(op[1])
            else:
                self.apply(*op)
        paths = [p for p in (contents.view_path(x) for x in args if not x.startswith("-")) if p]
        known = getattr(self, "do_" + re.sub(r"\W", "_", word), None)
        if known:
            try:
                known(args, paths)
            except (IndexError, KeyError, ValueError):   # another program's command of the same name
                self.unclear |= set(paths)
        elif not ops and word not in HARMLESS:
            self.unclear |= set(paths)

    # ---- commands that give a value
    @staticmethod
    def flags(args):
        return "".join(x[1:] for x in args if re.fullmatch(r"-[A-Za-z]+", x))

    def do_ln(self, args, paths):
        if "s" in self.flags(args) and paths:
            words = [x for x in args if not x.startswith("-")]
            target = words[-2] if len(words) > 1 else ""
            to = paths[-1] if "n" in self.flags(args) else self.into("/" + target, paths[-1])
            self.make(to, "symlink").said["target"] = target

    def do_mknod(self, args, paths):
        words = [x for x in args if not x.startswith("-")]
        kind = next((KINDS[w] for w in words[1:] if w in KINDS), None)
        if paths and kind:
            self.make(paths[0], kind)

    def do_mkfifo(self, args, paths):
        for p in paths:
            self.make(p, "fifo")

    def do_mksock(self, args, paths):
        self.make(paths[0], "socket")

    do_socket = do_mksock

    def do_mkdir(self, args, paths):   # -m gives a mode
        o, _ = self.options(args, "m:pv", ["mode=", "parents"])
        self.mode(o.get("-m", o.get("--mode")), paths)

    def mode(self, text, paths):
        for p in paths:
            n = self.nodes.get(p)
            if n and re.fullmatch(r"[0-7]{3,5}", text or ""):
                n.said["mode"] = int(text, 8)
            elif n and text:
                n.said.pop("mode", None)

    def do_chmod(self, args, paths):
        self.mode(next((x for x in args if not x.startswith("-")), None), paths)
        self.deep(args, paths, "mode")

    def deep(self, args, paths, *fields):
        """-R: what is below is not followed, so it is not compared."""
        if "R" in self.flags(args):
            for p, n in self.nodes.items():
                if any(p.startswith(q.rstrip("/") + "/") for q in paths):
                    for f in fields:
                        n.said.pop(f, None)

    def do_chown(self, args, paths):
        m = re.fullmatch(r"(\d*)(?::(\d*))?", next((x for x in args if not x.startswith("-")), ""))
        for p in paths:
            n = self.nodes.get(p)
            if n and n.kind == "symlink" and "h" not in self.flags(args):
                self.unclear.add(p)
            elif n and m:
                n.said.update({k: int(v) for k, v in (("uid", m[1]), ("gid", m[2])) if v})
                if n.said.get("mode", 0) & 0o6000:   # the kernel takes the bits away
                    del n.said["mode"]
        self.deep(args, paths, "uid", "gid")

    def do_setfacl(self, args, paths):   # the mask is in the mode's group bits
        for p in paths:
            if p in self.nodes:
                self.nodes[p].said.pop("mode", None)

    do_acl_many = do_setfacl

    def do_setfattr(self, args, paths):
        o, rest = self.options(args, "n:v:x:h", ["name=", "value=", "remove=", "no-dereference"])
        for p in paths[-1:]:
            n, name = self.nodes.get(p), o.get("-n", o.get("--name"))
            if n is None:
                continue
            if "-x" in o or "--remove" in o:
                n.xattrs[o.get("-x", o.get("--remove"))] = None
            elif name.startswith("system."):
                n.said.pop("mode", None)
            else:
                n.xattrs[name] = value_of(o.get("-v", o.get("--value", "")))

    def do_touch(self, args, paths):
        o, _ = self.options(args, "d:t:r:amch", ["date=", "reference=", "no-dereference", "no-create", "time="])
        when, which = o.get("-d", o.get("--date")), ("atime", "mtime")
        if "-a" in o or "-m" in o:
            which = tuple(w for w, f in (("atime", "-a"), ("mtime", "-m")) if f in o)
        for p in paths:
            n = self.nodes.get(p)
            for w in which if n else ():
                t = time_of(when)
                n.said.pop(w, None)
                if t is not None and not (n.kind == "symlink" and "-h" not in o):
                    n.said[w] = t

    def do_utime(self, args, paths):
        for p in paths:
            if p in self.nodes:
                self.nodes[p].said.pop("mtime", None)

    def do_times(self, args, paths):   # SquashFS's ops.py: everything below a folder
        for p, n in self.nodes.items():
            if any(expect.covers(q, p) for q in paths):
                n.said["mtime"] = (int(args[-1]), 0)

    def do_link_many(self, args, paths):
        self.make(paths[1], "dir")

    def do_xfs_io(self, args, paths):
        words = [args[i + 1].split()[0] for i, x in enumerate(args[:-1]) if x == "-c"]
        if not contents.operations(["xfs_io", *args]) and not set(words) <= QUIET_IO:
            self.unclear |= set(paths)

    # ---- Btrfs
    def do_btrfs(self, args, paths):
        """Subvolumes; what the other commands change (devices, places, quotas) no listing shows."""
        if args[0] == "subvolume" and args[1] == "snapshot":
            self.twin(paths[0], self.into(*paths[:2]))
        elif args[0] == "subvolume" and args[1] in ("create", "delete"):
            for p in paths:
                if args[1] == "delete":
                    self.apply("remove", p)
                else:
                    self.make(p, "dir").volume = True
        elif args[0] in ("receive", "restore"):
            self.unclear |= set(paths)

    def twin(self, source, to):
        """What is below `source` once more at `to`, a subvolume in it as an empty folder; the bytes of its files are not followed."""
        inner = [p for p in self.under(source) if p != source and self.nodes[p].volume]
        nodes = copy.deepcopy({p: self.nodes[p] for p in self.under(source) if not any(p.startswith(q + "/") for q in inner)})
        for p in inner:
            if p in nodes:
                nodes[p] = Node("dir")
        self.make(to, "dir")
        for p, n in nodes.items():
            n.loose = n.kind == "file"
            self.nodes[to + p[len(source):]] = n
        self.nodes[to].volume = True

    def do_resend(self, args, paths):
        self.twin(paths[0], f"{paths[1].rstrip('/')}/{paths[0].rsplit('/', 1)[1]}")

    def do_hold_unlinked(self, args, paths):   # files without a name
        for p in paths:
            self.touched(p + "/x")

    def do_names(self, args, paths):
        for x in args[1:]:
            self.make(f"{paths[0].rstrip('/')}/{bytes.fromhex(x).decode('utf-8', 'surrogateescape')}", "file")

    def do_symlink(self, args, paths):
        self.make(paths[0], "symlink").said["target"] = bytes.fromhex(args[1]).decode("utf-8", "surrogateescape")

    def do_setxattr(self, args, paths):
        name, value = (b"" if x == "-" else bytes.fromhex(x) for x in args[1:3])
        n = self.nodes[paths[0]]
        if name.startswith(b"system."):
            n.said.pop("mode", None)
        else:
            n.xattrs[name.decode("utf-8", "surrogateescape")] = value

    # ---- SquashFS: the helper's file makers, and what the writer changes on the way to the image
    def loose(self, path, kind="file"):
        """A file whose bytes this script does not work out: its name and what is said of it count, its size and bytes do not."""
        self.make(path, kind).loose = kind == "file"

    def do_files(self, args, paths):
        for n in names(args[2:]):
            self.loose(f"{paths[0].rstrip('/')}/{n}")

    def do_numbered(self, args, paths):
        for k in range(int(args[2])):
            self.loose(f"{paths[0].rstrip('/')}/" + args[3].replace("{n}", str(int(args[1]) + k).zfill(len(args[1]))))

    def do_many(self, args, paths):
        for k in range(int(args[2]), int(args[3]) + 1):
            self.loose(f"{paths[0].rstrip('/')}/{args[1] % k}")

    def do_data(self, args, paths):
        self.loose(paths[0])

    do_bytes = do_text = do_series = do_data

    def do_append(self, args, paths):   # FAT's writes to several files, and its operations are known; SquashFS's adds one file to another
        for p in paths[-1:] if len(args) == 2 else ():
            self.loose(p)

    def do_copy(self, args, paths):
        self.loose(paths[1])

    def do_folders(self, args, paths):
        for n in names(args):
            self.make(contents.view_path(n), "dir")

    def do_links(self, args, paths):
        for n in names(args[1:]):
            self.apply("link", paths[0], contents.view_path(n))

    def do_nodes(self, args, paths):
        kind = {"fifo": "fifo", "socket": "socket", "char": "chardev", "block": "blockdev"}[args[1].split(":")[0]]
        for n in names(args[3:]):
            self.make(f"{paths[0].rstrip('/')}/{n}", kind).said["mode"] = int(args[2], 8)

    def do_owners(self, args, paths):
        for k in range(int(args[2])):
            p = f"{paths[0].rstrip('/')}/" + args[3].replace("{n}", str(int(args[1]) + k).zfill(len(args[1])))
            self.make(p, "file").said.update(uid=int(args[4]) + k, gid=int(args[5]) + k)

    def do_mksquashfs(self, args, paths):
        for i, x in enumerate(args):
            if x in ("-pf", "-action", "-e", "-ef", "-sort", "-tar"):
                self.unclear.add("/")
            elif x in ("-p", "-pd") and args[i + 1:]:   # `name type ...`: it makes or changes one object
                self.unclear.add("/" + args[i + 1].split()[0].strip('"/'))
            for flags, fields in (((r"-all-root|-force-(uid|gid)|-(uid|gid)-.*"), ("uid", "gid")), ("-(inode|all)-time", ("mtime",)), ("-.*-mode", ("mode",))):
                if re.fullmatch(flags, x):
                    for n in self.nodes.values():
                        for f in fields:
                            n.said.pop(f, None)
            if x in ("-no-xattrs", "-xattrs-add", "-xattrs-exclude", "-xattrs-include"):
                name = args[i + 1].split("=")[0] if x == "-xattrs-add" else None
                for n in self.nodes.values():
                    n.xattrs = {k: v for k, v in n.xattrs.items() if name and k != name}

    def do_gensquashfs(self, args, paths):   # a list or a filter of its own
        self.unclear.add("/")

    do_sqfstar = do_tar = do_gensquashfs

    @staticmethod
    def options(args, short, long):
        try:
            return contents.options(args, short, long)
        except el.Fatal:
            return {}, []


def names(items):
    """The names that a helper's arguments stand for: `f{000..499}` is f000 to f499."""
    for x in items:
        m = re.fullmatch(r"(.*)\{(\d+)\.\.(\d+)\}(.*)", x, re.S)
        if m:
            yield from (m[1] + str(n).zfill(len(m[2])) + m[4] for n in range(int(m[2]), int(m[3]) + 1))
        else:
            yield x


def value_of(text):
    """The bytes of setfattr's -v."""
    if re.fullmatch(r"0[xX]([0-9a-fA-F]{2})*", text):
        return bytes.fromhex(text[2:])
    if text[:2] in ("0s", "0S"):
        return base64.b64decode(text[2:])
    if len(text) > 1 and text[0] == text[-1] == '"':
        text = text[1:-1]
    raw = os.fsencode(text) if os.name != "nt" else text.encode("utf-8", "surrogateescape")
    return re.sub(rb"\\([0-7]{3})|\\(.)", lambda m: bytes([int(m[1], 8) & 255]) if m[1] else m[2], raw)


def time_of(text):
    """(seconds, nanoseconds) of a date in UTC that touch takes; None for another, and for one without a zone, which is the build machine's."""
    m = re.fullmatch(r"@(-?)(\d+)(?:\.(\d{1,9}))?", text or "")
    if m:   # the sign is the whole number's: @-0.5 is half a second before 1970, seconds -1
        ns = int(m[2]) * 10 ** 9 + int((m[3] or "0").ljust(9, "0"))
        return divmod(-ns if m[1] else ns, 10 ** 9)
    m = re.fullmatch(r"(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d:\d\d)(?:\.(\d{1,9}))?(?: ?(?:Z|UTC|\+00:?00))", text or "")
    if not m:
        return None
    t = datetime.datetime.fromisoformat(f"{m[1]}T{m[2]}+00:00") - datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)
    return t.days * 86400 + t.seconds, int((m[3] or "0").ljust(9, "0"))


def display(path):
    return path.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def bytes_of(want, line):
    """Whether the file's bytes are those that the commands wrote, by the view's SHA-256; None when it is not told."""
    holes = (line["content"] or {}).get("holes") or []
    if want["size"] != line["size"] or line["size"] - sum(n for _, n in holes) > HASHED or line["content"].get("sha256") is None:
        return None
    digest, pos = hashlib.sha256(), 0
    for off, ln in [*holes, (line["size"], 0)]:
        for r in contents.Files.part([dict(r, at=r.get("at", r["offset"])) for r in want["ranges"]], pos, off):
            if r["kind"] == "content":
                digest.update(content.stream(r["seed"], r["identity"], r["at"], r["length"], r.get("stream", 1)))
            elif r["kind"] == "zero" or "byte" in r:
                digest.update(bytes([r.get("byte", 0)]) * r["length"])
            else:
                return None
        pos = off + ln
    return digest.hexdigest() == line["content"]["sha256"]


def in_steps(asked, shown, step):
    """Whether a time is the asked one, as a format stores it that counts in steps of `step` seconds (None: a day; 0: to the nanosecond)."""
    if step is None:
        return shown[0] == asked[0] // 86400 * 86400
    return shown == asked or shown[1] == 0 and 0 <= asked[0] - shown[0] < step


def seconds_of(text):
    """(seconds, nanoseconds) of a time in a view."""
    m = re.fullmatch(r"@(-?\d+)\.(\d{9})", text)
    return (int(m[1]), int(m[2])) if m else time_of(text)


def compared(node, line, want, fs, inside=False):
    """(field, asked, shown, equal) of each value that a command gave for one object. inside: the object is one of the format's listing of
    what is inside, which says its size."""
    yield "type", node.kind, line["type"], node.kind == line["type"]
    said = node.said
    if "target" in said and "target_raw" not in line:
        yield "target", said["target"], line["target"], display(said["target"]) == line["target"]
    if "mode" in said and line.get("mode_octal"):
        shown = int(line["mode_octal"], 8) & 0o7777
        yield "mode", oct(said["mode"]), oct(shown), said["mode"] & 0o7777 == shown
    for k in ("uid", "gid"):
        if k in said and line.get("owner"):
            yield k, said[k], line["owner"].get(k), said[k] == line["owner"].get(k)
    for k in ("mtime", "atime"):
        if k in said and line.get(k):
            step = {"fat": None if k == "atime" else 2, "squashfs": 1}.get(fs, 0)
            yield k, fl.iso_time(*said[k]), line[k], in_steps(said[k], seconds_of(line[k]), step)
    shown = line.get("xattrs") or {}
    alike = collections.Counter(map(display, node.xattrs))
    for name, value in node.xattrs.items():
        name = display(name)
        if alike[name] > 1:   # bytes that are no UTF-8: the view shows them all as one name
            continue
        have = shown.get(name)
        if value is None:
            yield f"xattr {name}", "removed", "there" if have else "removed", have is None
        else:
            ok = have is not None and have.get("bytes") == len(value) and have.get("sha256") in (None, hashlib.sha256(value).hexdigest())
            yield f"xattr {name}", f"{len(value)} bytes", f"{have.get('bytes')} bytes" + ("" if ok else ", or other ones") if have else "absent", ok
    if want is not None and not node.loose and node.kind == "file" and line["type"] == "file":
        if not inside:   # of a volume the log tells how far it was written, not its size
            yield "size", want["size"], line["size"], want["size"] == line["size"]
        if line.get("content"):
            plain = lambda rs: [{k: v for k, v in r.items() if k != "what"} for r in rs]  # noqa: E731
            sure = not any(r["kind"] == "undefined" for r in want["ranges"])
            same = True if sure and plain(line["content"].get("ranges", [])) == plain(want["ranges"]) else bytes_of(want, line)   # observe.py compared every byte with `ranges`
            if same is not None:
                yield "content", "as written", "as written" if same else "other bytes", same


def read_view(manifest, folders):
    """{path: its first line} of the view; None when it is not there or lists nothing."""
    entry = next(iter(manifest.get("views") or []), None)
    chunks = expect.sidecar(entry, folders) if entry and entry["bytes"] <= LARGEST else None
    if chunks is None:
        return None
    lines = {}
    for raw in expect.split_lines(chunks):
        line = json.loads(raw)
        if "path" in line:
            lines.setdefault(line["path"], line)
    return lines or None


def closed(build, folder):
    """Whether the disk, or the one that it was made from, was imported from a closed writer."""
    while not build.get("closed"):
        base = folder / f"{(build.get('base_fixture') or {}).get('slug')}.build.json"
        if not base.is_file():
            return False
        build = fl.load_json(base)
    return True


def of_fixture(path, folders):
    """The rows of one fixture."""
    slug = path.name.removesuffix(".manifest.json")
    manifest = fl.load_json(path)
    owner = re.sub(r"-img\d+\.\w+$", "", manifest["images"][0]["file"])   # another fixture's image, read with its keys: that one's log
    build = fl.load_json(path.parent / f"{owner}.build.json")
    entries = manifest.get("expect", {}).get("cases", [])
    if closed(build, path.parent):
        return [(slug, e["id"], "unfollowed", 0, "", "", "", "", "a closed writer made the disk: its steps are in `closed` of the build record, and no command of the log wrote them") for e in entries]
    design = path.parents[2] / "catalog" / path.parent.name / "designs" / f"{owner}.json"   # says itself which bytes a volume has that no command names
    whole = fl.load_json(design) if design.is_file() else {}
    design = {k: v for k, v in whole.items() if k == "content"}
    runs = [e for e in fl.log_runs(build) if e.get("exit") == 0]
    argvs = [[str(a) for a in fl.entry_argv(e)] for e in runs]
    edits = [a for e, a in zip(runs, argvs) if e.get("on") == "linux-host" and any(re.search(r"-img\d+\.dd", x) for x in a)
             and not MAKERS.match(Path(a[formats.program(a)]).name)]
    into = [a for a in argvs if MAKERS.match(Path(a[formats.program(a)]).name) and any(re.match(r"^(\$WORK/source|\$SRC)$", x) for x in a)]
    top = next((x for a in argvs if MAKERS.match(Path(a[formats.program(a)]).name) for x in a if re.match(r"^\$WORK/source/[^/]+$", x)
                and any(b[0] == "mkdir" and x in b for b in argvs)), None)
    if top:            # the writer was given a folder of the source folder: that is the disk's root, and the rest its lists
        put = lambda x: re.sub(r"^\$WORK/source(?=/|$)", "$WORK/lists", x) if not expect.covers(top, x) else "$WORK/source" + x[len(top):]  # noqa: E731
        argvs = [[put(x) for x in a] for a in argvs]
    elif not into:   # a source folder that no writer was given is no part of the disk
        argvs = [a for a in argvs if MAKERS.match(Path(a[formats.program(a)]).name) or not any(re.match(r"^(\$WORK/source|\$SRC)(/|$)", x) for x in a)]
    if el.FMT.DISK_WRITES:   # the writers of what is inside are not the makers above: only the format's editors edit
        edits = [a for e, a in zip(runs, argvs) if e.get("on") == "linux-host" and any(re.search(r"-img\d+\.dd", x) for x in a)
                 and any(re.fullmatch(el.FMT.EDIT_TOOLS, Path(x).name) for x in a[formats.program(a):][:2])]
    changed = "edited after it was written" if edits else "its writer crashed" if any(CRASH.search(" ".join(a[:6])) for a in argvs) else ""
    tree = Tree()
    try:
        inside = el.FMT.inside(argvs, whole)   # None: a file tree
        for a in argvs:
            tree.run(a)
        if el.FMT.DISK_WRITES:
            for p in [p for p in tree.nodes if contents.DISK_PATH.fullmatch(p)]:
                del tree.nodes[p]
        if inside is not None and el.FMT.INSIDE_IS_ALL:
            for p in inside:
                tree.make(p, "file")
        files = contents.expected([a for a in argvs if Path(a[0]).name != "rmdir"], design, fl.content_seed(build, owner), inside)[0]
    except (el.Fatal, KeyError, ValueError, IndexError, StopIteration) as e:
        return [(slug, e_["id"], "unfollowed", 0, "", "", "", "", f"the log cannot be followed: {type(e).__name__} {str(e)[:100]}") for e_ in entries]
    vague = lambda p: "/" in tree.unclear or any(expect.covers(q, p) for q in tree.unclear)  # noqa: E731
    shown = read_view(manifest, folders)
    if shown is None:
        opens = manifest["expect"]["open"] == "ok"
        return [(slug, e["id"], "unfollowed" if opens else "unasked", 0, "", "", "", "", "the listing is missing or too long" if opens else "the volume does not open") for e in entries]
    found, asked, values = compare(tree, files, shown, vague, inside)
    return judged(slug, entries, found, asked, values, changed, vague)


def compare(tree, files, shown, vague, inside=None):
    """([(path, field, asked, shown)] of the differences, names compared by path, values compared by path). inside: the format's listing of
    what is inside a target without files (Format.inside), whose objects are of the type file here."""
    volumes = inside is not None
    found, asked, values = [], collections.Counter(), collections.Counter()
    sealed = [p for p, x in shown.items() if x.get("errors") and "readdir" in str(x["errors"])]
    for p, node in tree.nodes.items():
        q = display(p)
        if p == "/" or vague(p) or any(expect.covers(s, q) for s in sealed):
            continue
        line = shown.get(q)
        if line is None:
            asked[q] += 1
            found.append((q, "name", "written", "not in the view"))
            continue
        if line["type"] == "other" or line.get("errors") and "lstat" in line["errors"]:
            continue
        asked[q] += 1
        if volumes and node.kind == "file":
            said = inside.get(p, {})
            line, asked_size = {**line, "type": "file"}, said.get("length")
            if asked_size and line["size"]:
                values[q] += 1
                if asked_size != line["size"]:
                    found.append((q, "size", asked_size, line["size"]))
            node.loose = not line.get("content")
        for key, value in (inside or {}).get(p, {}).items():
            if key not in ("length", "content", "disk") and value is not None:
                field = f"{el.FS}:{key}" if key in ("start", "type") else key
                values[q] += 1
                if line.get(field) != value:
                    found.append((q, field, value, line.get(field)))
        for field, a, b, ok in compared(node, line, files.get(p), el.FS, volumes):
            if field != "type":
                values[q] += 1
            if not ok:
                found.append((q, field, a, b))
    written = {display(p) for p in tree.nodes}
    for q, line in shown.items() if not volumes or el.FMT.INSIDE_IS_ALL else ():
        if q not in written and q != "/lost+found" and line.get("category") == "ordinary" and not vague(q):
            found.append((q, "name", "nothing wrote it", "in the view"))
    return found, asked, values


def judged(slug, entries, found, asked, values, changed, vague):
    """The rows of the entries, and of the differences that no entry is about."""
    by_entry = collections.defaultdict(list)
    for d in found:
        for e in expect.owners_of(entries, d[0]) or [None]:
            by_entry[e["id"] if e else "-"].append(d)
    rows = []
    for e in [*entries, *([{"id": "-"}] if by_entry.get("-") else [])]:
        count = lambda c: sum(c.values()) if e.get("volume") else sum(n for p, n in c.items() if any(expect.covers(q, p) for q in e.get("paths", [])))  # noqa: E731
        n, diffs = count(values), by_entry.get(e["id"], [])
        lost = vague("/") if e.get("volume") else any(vague(p) for p in e.get("paths", []))
        verdict = ("edited" if changed else "differs") if diffs else "unfollowed" if lost else "unasked" if e.get("volume") else "agrees" if n else "named" if count(asked) else "unasked"
        note = "; ".join(x for x in (changed, "a program that this script does not know" if verdict == "unfollowed" else "",
                                     "the volume; its objects agree" if e.get("volume") and n and not diffs else "",
                                     "basis says written" if e.get("basis") == "written" and verdict not in ("agrees", "named") else "") if x)
        rows += [(slug, e["id"], verdict, n, *d, note) for d in diffs[:MOST]] or [(slug, e["id"], verdict, n, "", "", "", "", note)]
    return rows


def start(fs):
    el.use(fs)


def job(a):
    path, folders = a
    try:
        return of_fixture(path, folders)
    except Exception as e:  # noqa: BLE001  one fixture never stops the others
        return [(path.name.split(".")[0], "-", "failed", 0, "", "", "", "", f"{type(e).__name__}: {str(e)[:160]}")]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("format")
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--images", type=Path)
    ap.add_argument("--store", type=Path, action="append", default=[])
    ap.add_argument("--out", type=Path)
    ap.add_argument("--jobs", type=int, default=min(8, os.cpu_count() or 1))
    a = ap.parse_args()
    folder = a.images or Path("images") / a.format
    files = [folder / f"{s}.manifest.json" for s in a.slugs] or sorted(folder.glob("*.manifest.json"))
    if not files or not all(f.is_file() for f in files):
        raise fl.Fatal(f"no manifest in {folder}")
    rows = []
    with ProcessPoolExecutor(a.jobs, initializer=start, initargs=(a.format,)) as pool:
        for r in pool.map(job, [(f, [folder, *a.store]) for f in files], chunksize=2):
            rows += r
    text = "".join("\t".join(re.sub(r"[\t\r\n]", " ", str(x))[:300] for x in r) + "\n" for r in [COLUMNS, *rows])
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        fl.atomic_write_text(a.out, text.encode("utf-8", "replace").decode("utf-8"))
    count = collections.Counter({(r[0], r[1]): r[2] for r in rows}.values())
    print(f"written: {len(files)} fixtures, " + ", ".join(f"{count[v]} {v}" for v in ("agrees", "named", "differs", "edited", "unasked", "unfollowed", "failed") if count[v]))
    return 1 if count["failed"] else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (fl.Fatal, el.Fatal, formats.Fatal) as e:
        print(f"written: {e}", file=sys.stderr)
        sys.exit(2)
