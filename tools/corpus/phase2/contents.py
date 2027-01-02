#!/usr/bin/env python3
"""What every byte of a fixture's files must be, worked out from its build log: for a format with content stream 2 (Format.CONTENT_STREAM),
observe.py gives it to the view job, which compares each file with it and writes it into the view (`content.ranges`, fixture.md section 4).

The log's commands become operations on paths of the view (operations(), and a plug-in's content_steps for its own commands), and Files
applies them in order:
    ("write", path, [(offset, length)...], {"stream", "seed", "identity"})     generated content; what is written to a partition inside a disk
                                                                               goes to the disk's bytes (on_disk)
    ("zero", path, [(offset, length)...])                                      zeros, inside the size
    ("byte", path, [(offset, length)...], value, what)                         one byte repeated
    ("size", path, n)        cut or grow to n bytes       ("grow", path, n)    at least n bytes
    ("copy", from, to)       all of it (a snapshot)       ("clone", from, to, offset, to offset, length)       a range of it
    ("cut", path, offset, length), ("insert", path, offset, length)            fallocate's collapse and insert range
    ("move", from, to), ("link", from, to), ("remove", path), ("folder", path)
Bytes inside the size that nothing wrote are zero. A path no command names is expected to hold zeros only, of any size. What cannot be told
from the commands (an edit of the image, a race, a write that a crash lost) the design says itself, for the whole file:
`"content": {"<path>": [{"offset", "length", "kind", ...}, ...]}`, or null: the volume has no such file. Of a volume with a log it is
what the file holds once the log is replayed, as in the view."""
import getopt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import envlib as el  # noqa: E402
import formats  # noqa: E402
sys.path.insert(0, str(el.COMMON))
import content  # noqa: E402
import fsop  # noqa: E402

MARK = "content stream "   # starts the note of a build whose files have ranges (prepare.py)
ROOTS = re.compile(r"^(\$MOUNT|\$MNT|\$WORK/source|\$SRC)(?=/|$)")


def stream_of(fx):
    """The content stream a design's steps write: its `"content_stream"`, else the format's."""
    n = fx.get("content_stream", el.FMT.CONTENT_STREAM)
    if n not in content.STREAMS:
        raise el.Fatal(f'"content_stream" is 1 or 2: {n!r}')
    return n


def with_stream(fx):
    """The design with `--stream 2` on each command that takes a `--seed` for content ($CONTENT, $FSOP fill and hold-unlinked, $OPS)."""
    n = stream_of(fx)

    def step(s):
        argv = s.get("argv") or []
        seeded = any(str(a).split("=")[0] == "--seed" for a in argv) and not any(str(a).split("=")[0] == "--stream" for a in argv)
        takes = argv[:1] in (["$CONTENT"], ["$OPS"]) or argv[:1] == ["$FSOP"] and argv[1:2] in (["fill"], ["hold-unlinked"])
        return dict(s, argv=[*argv, "--stream", str(n)]) if seeded and takes else s
    return fx if n == 1 else {**fx, **{k: [step(s) for s in fx[k]] for k in ("source", "steps") if fx.get(k)}}


def view_path(arg):
    """The view's path of a command's path on the volume or in the source tree; None for another word."""
    m = ROOTS.match(arg)
    return "/" + arg[m.end():].strip("/") if m else None


def options(args, short="", long=()):
    """({option: value}, operands) of a command's arguments."""
    try:
        got, rest = getopt.gnu_getopt(args, short, long)
    except getopt.GetoptError as e:
        raise el.Fatal(f"the content of the files cannot be told from the log: {' '.join(args)[:120]}: {e}")
    return dict(got), rest


def old_operations(word, args):
    """The operations of one of oldjob.c's commands (a 2.6 kernel's step), None for another command."""
    path = view_path(args[0]) if args else None
    if path is None:
        return None
    n = [int(a) if re.fullmatch(r"\d+", a) else None for a in args[1:]]
    if word in ("fill", "append") and len(n) == 2 or word == "write" and len(n) == 3 or word == "pwrite" and len(n) == 2:
        off, ln = {"fill": (0, n[0]), "append": (None, n[0]), "write": (n[0], n[1]), "pwrite": (n[0], 1)}[word]
        return [("byte", path, [(off, ln)], ord(args[-1][0]), f"the byte {args[-1][0]!r}, repeated")]
    if word == "create" and not n:
        return [("grow", path, 0)]
    if word in ("rename", "link") and len(n) == 1:
        return [("move" if word == "rename" else "link", path, view_path(args[1]))]
    if word == "truncate" and len(n) == 1 and n[0] is not None:
        return [("size", path, n[0])]
    if word == "fallocate" and len(n) == 3 and None not in n:
        mode, off, ln = n
        if mode & 8 or mode & 32:
            return [("cut" if mode & 8 else "insert", path, off, ln)]
        return ([("zero", path, [(off, ln)])] if mode & (2 | 16) else []) + ([] if mode & 1 else [("grow", path, off + ln)])
    return None


def operations(argv):
    """The operations of one command, as a design's step or the log has it."""
    argv = [str(a) for a in argv]
    argv = argv[formats.program(argv):]
    tool = Path(argv[0]).name
    if re.fullmatch(r"python3?(\.\d+)?", tool) and len(argv) > 1:
        argv = argv[1:]
        tool = Path(argv[0]).name
    word = {"$CONTENT": "content.py", "$FSOP": "fsop.py"}.get(argv[0], tool)
    args = argv[1:]
    if word == "content.py" and args[:1] == ["write"]:
        o, (f, *_) = options(args[1:], "", ["seed=", "identity=", "stream=", "size=", "ranges="])
        path = view_path(f) or el.FMT.device_name(f)
        if path and not view_path(f) and o["--identity"].split("#")[0] != path:
            raise el.Fatal(f"$CONTENT write {f}: a volume's identity is its name in the view, {path} ({path}#2 for later data): {o['--identity']}")
        ranges = [(0, int(o["--size"]))] if "--size" in o else content.parse_ranges(o.get("--ranges"))
        return [("write", path, ranges, {"stream": int(o.get("--stream", 1)), "seed": o["--seed"], "identity": o["--identity"]})] if path else []
    if word == "fsop.py" and args[:1] in (["fill"], ["link-many"], ["unlink-many"]):
        o, rest = options(args[1:], "", ["count=", "seed=", "size=", "name-len=", "prefix=", "identity-root=", "stream=", "keep-every="])
        folder, count = view_path(rest[-1]), int(o["--count"])
        names = fsop.names(count, o.get("--prefix", "f" if args[0] == "fill" else "l"), int(o.get("--name-len", 0)))
        if folder is None:
            return []
        if args[0] == "link-many":
            return [("link", view_path(rest[0]), f"{folder}/{n}") for n in names]
        if args[0] == "unlink-many":
            keep = int(o.get("--keep-every", 0))
            return [("remove", f"{folder}/{n}") for i, n in enumerate(names) if not (keep and i % keep == 0)]
        gen = {"stream": int(o.get("--stream", 1)), "seed": o["--seed"]}
        size, root = int(o.get("--size", 0)), o["--identity-root"].rstrip("/")
        return [("write", f"{folder}/{n}", [(0, size)] if size else [], dict(gen, identity=f"{root}/{n}")) for n in names]
    old = old_operations(word, args)   # before the programs of the same names
    if old is not None:
        return old
    if word == "truncate" and any(view_path(a) for a in args):
        o, rest = options(args, "s:co", ["size=", "no-create", "io-blocks"])
        return [("size", view_path(p), el.parse_size(o.get("-s", o.get("--size")))) for p in rest if view_path(p)]
    if word == "fallocate":
        o, rest = options(args, "cdinpxzo:l:", ["collapse-range", "dig-holes", "insert-range", "keep-size", "punch-hole", "posix", "zero-range", "offset=",
                                                "length="])
        path = view_path(rest[0]) if rest else None
        if path is None or {"-d", "--dig-holes"} & set(o):
            return []
        off, ln = (el.parse_size(o.get(a, o.get(b, "0"))) for a, b in (("-o", "--offset"), ("-l", "--length")))
        if {"-c", "--collapse-range"} & set(o):
            return [("cut", path, off, ln)]
        if {"-i", "--insert-range"} & set(o):
            return [("insert", path, off, ln)]
        punched = {"-p", "--punch-hole"} & set(o)
        return ([("zero", path, [(off, ln)])] if punched or {"-z", "--zero-range"} & set(o) else []) \
            + ([] if punched or {"-n", "--keep-size"} & set(o) else [("grow", path, off + ln)])
    paths = [view_path(a) for a in args if not a.startswith("-") and view_path(a)]
    flags = "".join(a[1:] for a in args if re.fullmatch(r"-[A-Za-z]+", a))
    if word == "mkdir":
        return [("folder", p) for p in paths]
    if word == "touch":
        return [("grow", p, 0) for p in paths]
    if word in ("rm", "rmdir"):
        return [("remove", p) for p in paths]
    if word == "mv" and len(paths) > 1:
        return [("move", p, paths[-1]) for p in paths[:-1]]
    if word == "ln" and "s" not in flags and len(paths) > 1:
        return [("link", p, paths[-1]) for p in paths[:-1]]
    return el.FMT.content_steps(argv)


DISK_PATH = re.compile(r"/@disk\d*")   # a disk itself, as the content writer's target (Format.DISK_WRITES)


class Files:
    """The files the operations leave: {path: {"size", "parts"}}, `parts` the sorted ranges that something wrote (the rest is zero)."""

    def __init__(self):
        self.files, self.folders, self.written, self.problems = {}, {"/"}, {}, []

    def file(self, path):
        return self.files.setdefault(path, {"size": 0, "parts": []})

    @staticmethod
    def part(parts, start, end):
        """The parts of [start, end), cut at its ends."""
        out = []
        for r in parts:
            a, b = max(r["offset"], start), min(r["offset"] + r["length"], end)
            if a < b:
                out.append({**r, "offset": a, "length": b - a, **({"at": r["at"] + a - r["offset"]} if "at" in r else {})})
        return out

    @staticmethod
    def moved(parts, by):
        return [{**r, "offset": r["offset"] + by} for r in parts]

    def put(self, f, off, ln, new):
        """Replace [off, off+ln) by the parts `new`."""
        if ln:
            f["parts"] = self.part(f["parts"], 0, off) + new + self.part(f["parts"], off + ln, float("inf"))

    def cut_out(self, inside):
        """The disks ("/@disk", "/@disk<N>") give way to what is inside the image: each entry with a start and a length has those bytes."""
        disks = {p: self.files.pop(p) for p in list(self.files) if DISK_PATH.fullmatch(p)}
        for path, e in (inside or {}).items():
            start, length = e.get("start"), e.get("length")
            parts = disks.get(f"/@disk{e.get('disk') or ''}", {"parts": []})["parts"]
            if start is not None and length is not None and e.get("content", True) is not None:
                self.files[path] = {"size": length, "parts": self.moved(self.part(parts, start, start + length), -start)}

    def under(self, path):
        return [p for p in self.files if p == path or p.startswith(path + "/")]

    def target(self, source, to):
        return f"{to.rstrip('/')}/{source.rsplit('/', 1)[1]}" if to in self.folders else to

    def apply(self, op, *a):
        if op == "folder":
            self.folders.add(a[0])
        elif op == "write":
            path, ranges, gen, base = *a[:3], a[3] if len(a) > 3 else 0
            f, key = self.file(path), (gen["seed"], gen["identity"])
            owner, taken = self.written.setdefault(key, (f, []))
            for off, ln in ranges:
                if owner is not f or any(off < e and s < off + ln for s, e in taken):
                    self.problems.append(f"{path}: the identity {gen['identity']} is used twice; another file or version has its own "
                                         f"({gen['identity']}#2), so that old and new data cannot be confused")
                taken.append((off, off + ln))
                self.put(f, base + off, ln, [{"offset": base + off, "length": ln, "kind": "content", **gen, "at": off}])
                f["size"] = max(f["size"], base + off + ln)
        elif op in ("zero", "byte"):
            f = self.file(a[0])
            for off, ln in a[1]:
                off = f["size"] if off is None else off   # appended
                new = [] if op == "zero" or a[2] == 0 else [{"offset": off, "length": ln, "kind": "other", "what": a[3], "byte": a[2]}]
                self.put(f, off, ln, new)
                if op == "byte":
                    f["size"] = max(f["size"], off + ln)
        elif op in ("size", "grow"):
            f = self.file(a[0])
            f["size"] = a[1] if op == "size" else max(a[1], f["size"])
            f["parts"] = self.part(f["parts"], 0, f["size"])
        elif op == "copy":
            f = self.file(a[0])
            self.files[a[1]] = {"size": f["size"], "parts": list(f["parts"])}
        elif op == "clone":
            f, to = self.file(a[0]), self.file(a[1])
            self.put(to, a[3], a[4], self.moved(self.part(f["parts"], a[2], a[2] + a[4]), a[3] - a[2]))
            to["size"] = max(to["size"], a[3] + a[4])
        elif op in ("cut", "insert"):
            f, (off, ln) = self.file(a[0]), a[1:]
            tail = off + (ln if op == "cut" else 0)
            by = -ln if op == "cut" else ln
            f["parts"] = self.part(f["parts"], 0, off) + self.moved(self.part(f["parts"], tail, float("inf")), by)
            f["size"] += by
        elif op == "remove":
            if self.files.pop(a[0], None):   # a file has nothing below it
                return
            for p in self.under(a[0]):
                del self.files[p]
            self.folders -= {p for p in self.folders if p == a[0] or p.startswith(a[0] + "/")}
        elif op == "move":
            to = self.target(*a)
            gone = {p: self.files.pop(p) for p in self.under(a[0])}
            for p in self.under(to) if gone else []:
                del self.files[p]
            self.files.update({to + p[len(a[0]):]: f for p, f in gone.items()})
            self.folders = {to + p[len(a[0]):] if p == a[0] or p.startswith(a[0] + "/") else p for p in self.folders}
        elif op == "link":
            if a[0] in self.files:
                self.files[self.target(*a)] = self.files[a[0]]
        else:
            raise el.Fatal(f"content_steps: no operation {op!r}")

    def ranges(self, path):
        f, out, pos = self.files[path], [], 0
        for r in self.part(f["parts"], 0, f["size"]) + [{"offset": f["size"]}]:
            if r["offset"] > pos:
                out.append({"offset": pos, "length": r["offset"] - pos, "kind": "zero"})
            if "kind" in r:
                last = out[-1] if out else {}
                same = lambda x: {k: v for k, v in x.items() if k not in ("offset", "length", "at")}  # noqa: E731
                if same(last) == same(r) and r.get("at", 0) == last.get("at", 0) + (last["length"] if "at" in r else 0):
                    last["length"] += r["length"]
                else:
                    out.append(dict(r))
            pos = r["offset"] + r.get("length", 0)
        return [{k: v for k, v in r.items() if k != "at" or v != r["offset"]} for r in out]


def on_disk(op, inside):
    """A write to an object of the listing `inside` (a partition's block device), as the disk's own: at the object's start, with the generator's
    position (`at`) counted from the object's first byte. Any other operation as it is."""
    e = (inside or {}).get(op[1]) if op[0] == "write" else None
    if not e or e.get("start") is None:
        return op
    return ("write", f"/@disk{e.get('disk') or ''}", op[2], op[3], e["start"])


def expected(commands, fx, seed, inside=None):
    """({path: {"size", "ranges"}, or None: no such file}, [problem]) of the commands (argvs, in order), with what the design `fx` says
    itself. inside: the format's listing (Format.inside) when the caller has it."""
    files = Files()
    if el.FMT.DISK_WRITES and inside is None:
        inside = el.FMT.inside(commands, fx)
    for argv in commands:
        for op in operations([str(a).replace("$SEED", seed) for a in argv]):
            files.apply(*(on_disk(op, inside) if el.FMT.DISK_WRITES else op))
    if el.FMT.DISK_WRITES:
        files.cut_out(inside)
    out = {p: {"size": f["size"], "ranges": files.ranges(p)} for p, f in files.files.items()}
    out.update(said(fx, seed))
    return out, files.problems


def objects(commands, seed):
    """(the folders, {symbolic link: target}, the paths that a command names whole and that has no operation here) of the commands."""
    files, links, unclear = Files(), {}, set()
    for argv in commands:
        argv = [str(a).replace("$SEED", seed) for a in argv]
        ops = operations(argv)
        for op in ops:
            files.apply(*op)
        rest = [a for a in argv[formats.program(argv):]]
        if Path(rest[0]).name == "ln" and any(re.fullmatch(r"-[A-Za-z]*s[A-Za-z]*", a) for a in rest) and len(rest) > 3:
            links[files.target("/" + rest[-2], view_path(rest[-1]) or rest[-1])] = rest[-2]
        elif not ops:
            unclear |= {view_path(a) for a in rest[1:] if view_path(a)}
        gone = [op[1] for op in ops if op[0] == "remove"]
        links = {p: t for p, t in links.items() if not any(p == g or p.startswith(g + "/") for g in gone)}
    return files.folders, links, unclear


def said(fx, seed):
    """{path: {"size", "ranges"} or None} that the design says itself (`content`)."""
    given, out = fx.get("content") or {}, {}
    if not isinstance(given, dict):
        raise el.Fatal('the design\'s "content" is {"<path>": [{"offset", "length", "kind", ...}] or null}')
    for path, ranges in given.items():
        if ranges is None:
            out[path] = None
            continue
        ranges = [{**r, **({"seed": r.get("seed", seed), "stream": r.get("stream", stream_of(fx))} if r.get("kind") == "content" else {})}
                  if isinstance(r, dict) else r for r in ranges] if isinstance(ranges, list) else ranges
        size = sum(r["length"] for r in ranges if isinstance(r, dict) and isinstance(r.get("length"), int)) if isinstance(ranges, list) else 0
        bad = content.range_problem(ranges, size)
        if bad:
            raise el.Fatal(f'the design\'s "content" of {path}: {bad}')
        out[path] = {"size": size, "ranges": ranges}
    return out


def check_design(fx, slug):
    """el.Fatal when the design's own steps give one identity to two files or versions, or what it says of a file is no list of ranges."""
    _, problems = expected([s["argv"] for k in ("source", "steps") for s in fx.get(k) or [] if s.get("argv")], fx, slug)
    if problems:
        raise el.Fatal(problems[0])
