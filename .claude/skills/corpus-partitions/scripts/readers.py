#!/usr/bin/env python3
"""Which programs that are not ours read an image as its design says: the table that decides whether an image is finished (rules.md section 7).

Usage (WSL, root, from the repository root): readers.py SLUG ... [--out FILE]     without a slug: every built one
       readers.py --check                                                        which rows are of another image or design than today's
Each image is unpacked from the store and read by
  linux, linux+gpt   the pinned kernel in the build VM, without and with `gpt` on its command line: its partition devices, and their bytes read through them
  libblkid           partx, blkid    number, start, length, type, name, ID, flags; the disk's ID
  libfdisk           sfdisk          number, start, length, type, name, ID; the disk's ID
  gptfdisk           sgdisk -p, -i   number, start, length, type, name, ID, flags; the disk's ID (GPT only: it would convert another table)
  parted             print           number, start, length
  grub               grub-fstest     number, start, length, and bytes
  7zip               7z l, 7z x      start and length (it numbers otherwise), the GUIDs, and bytes
  sleuthkit          mmls, mmcat     number, start, length, and bytes; it is told the kind of table
  disktype           disktype        number, start, length (512-byte sectors only)
  file               file -k         Apple maps: start, length, type, name and the status word's bits of the first entries
The expected answer is the design's `listing` and the bytes that its content step writes: what was asked for, never what a reader said. Bytes are compared
whole up to 1 GiB; of a larger partition its first and last MiB; of one that ends past the disk its first MiB.

One row per case of the image and reader, in the columns of the catalog's readers.tsv. result: `reads-as-valid` (all it shows is as expected, and it shows every partition),
`refuses` (no table, or no partition; right where the rule is broken and a strict reader may), `error-on-access` (it shows something else, or its bytes are others or
cannot be read). shows: the verdict, the bytes compared, what is right for every partition, and the first partitions. run: `readers.py` and the digest of image and
expected answer that the row is about. A program that does not say whether there is a table has no row. Printed for each image: `confirmed` (Linux and another program),
`others only`, `only refused` (a strict answer, and no program shows the lenient one), or `NOT CONFIRMED`; and what no program but Linux shows right.
Rows of other images in FILE (default catalog/partitions/readers.tsv) stay. Exit 1 when an image is not `confirmed`.
Python 3.9+, standard library."""
import hashlib
import json
import os
import re
import resource
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(REPO / "tools" / "corpus" / "common"), str(REPO / "tools" / "corpus" / "phase2"), str(HERE)]
import content  # noqa: E402
import envlib as el  # noqa: E402
import fixturelib as fl  # noqa: E402
from phase2 import COLUMNS, EXTENDED, listed, unescaped  # noqa: E402

TOOLS = Path("/opt/corpus/tools")
MOST, MIB = 1 << 30, 1 << 20
HEAD = ("case", "image", "reader", "version", "origin", "role", "result", "shows", "seconds", "memory_mb", "run")
VERSIONS = {"linux": "7.3", "linux+gpt": "7.3", "libblkid": "2.42.4", "libfdisk": "2.42.4", "gptfdisk": "1.0.10", "parted": "3.8", "grub": "2.12-1ubuntu7.3", "7zip": "23.01+dfsg-11",
            "sleuthkit": "4.12.1+dfsg-1.1ubuntu2", "disktype": "9-12", "file": "5.45"}
KIND = {"dos": "mbr", "msdos": "mbr", "gpt": "gpt", "mac": "apm", "MBR": "mbr", "GPT": "gpt", "APM": "apm"}
STATUS = ("valid", "allocated", "in use", "has boot info", "readable", "writable", "pic boot code", "chain-compatible driver", "real driver", "chain driver")


def program(name, folder):
    return str(next(TOOLS.glob(f"{folder}-[0-9]*")) / "sbin" / name)


def run(argv, timeout=120, most=64 << 20, env=None):
    """A program that has no end within the limit, of time or of what it writes, raises TimeoutExpired: that is its answer (read())."""
    with tempfile.TemporaryFile() as out:
        r = subprocess.run([str(x) for x in argv], stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.PIPE, timeout=timeout, env={**os.environ, "LC_ALL": "C.UTF-8", **(env or {})},
                           preexec_fn=(lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (most, most))) if most else None)
        if r.returncode == -signal.SIGXFSZ or most and out.seek(0, 2) >= most:
            raise subprocess.TimeoutExpired(argv, timeout)
        out.seek(0)
        r.stdout = out.read()
    return r


def stream(argv, pieces, env=None):
    """The SHA-256 of what a program writes for a partition, or of its start; None where the end of a large one would be needed."""
    if len(pieces) != 1:
        return None
    h, left = hashlib.sha256(), pieces[0][1]
    with subprocess.Popen([str(x) for x in argv], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={**os.environ, **(env or {})}) as p:
        while left > 0 and (b := p.stdout.read(min(MIB, left))):
            h.update(b)
            left -= len(b)
        p.kill()
    return h.hexdigest() if not left else "failed"


def words(r):
    return r.stdout.decode("utf-8", "replace")


def sample(start, length, size):
    """The pieces of a partition that are compared, as (offset in it, bytes): readvm.py has the same rule."""
    if start >= size or length <= 0:
        return []
    if start + length > size:
        return [(0, min(MIB, size - start))]
    return [(0, length)] if length <= MOST else [(0, MIB), (length - MIB, MIB)]


def is_broken(slug):
    """Whether the image holds damage or breaks a rule or a checksum, by the class in its name."""
    return bool(re.search(r"-(?:dmg|grd|chk)-", slug))


def is_strict(slug):
    """Images where a strict reader may refuse the whole table (rules.md section 7)."""
    return bool(re.search(r"-(?:dmg|grd|chk)-(?:mbr|apm)-|-grd-gpt-04[12]$", slug))


class Expected:
    """The design's answer: parts {number: {"start", "length", "type", "partitions:name", ...}} in bytes, and the SHA-256 of each one's compared bytes."""

    def __init__(self, design, img):
        self.table, self.parts, self.size = design["table"], {int(p[1:]): x for p, x in design["listing"].items()}, img.stat().st_size
        self.refused = not self.parts and is_broken(design["slug"])        # an empty list is an answer; for a broken rule it means that there is no table
        self.sector, self.ident = design["configuration"].get("sector_size", 512), design.get("disk_id")
        # rules.md section 7: a fault without a second copy, where a strict reader may refuse the whole table
        self.strict = is_strict(design["slug"]) and bool(self.parts)
        self.told = self.table == "mbr" and any("sgdisk" in s["argv"] for s in design["steps"])                     # the disk holds a GPT too, and the reader is told to read the MBR
        build = json.loads((REPO / "images" / "partitions" / f"{design['slug']}.build.json").read_text(encoding="utf-8"))
        self.ranges, self.seed, self.img = [], fl.content_seed(build, design["slug"]), img
        for s in design["steps"]:
            if s["argv"][0] == "$CONTENT":
                self.ranges = [tuple(map(int, r.split(":"))) for r in s["argv"][s["argv"].index("--ranges") + 1].split(",")]
        self.sums = {n: self.digest(x) for n, x in self.parts.items()}

    def digest(self, x):
        """The digest of what the design wrote there; where the partition holds the table itself, of the image's bytes at the expected place. None without a length."""
        a, h = x["start"], hashlib.sha256()
        pieces = sample(a, x.get("length") or 0, self.size)
        for off, n in pieces:
            at, end = a + off, a + off + n
            if "content" in x:
                with open(self.img, "rb") as f:
                    f.seek(at)
                    while at < end:
                        b = f.read(min(MIB, end - at))
                        h.update(b)
                        at += len(b)
                continue
            for r, length in sorted(self.ranges):
                lo, hi = max(r, at), min(r + length, end)
                if lo < hi:
                    h.update(bytes(lo - at))
                    h.update(content.stream(self.seed, "/@disk", lo, hi - lo, 2))
                    at = hi
            h.update(bytes(end - at))
        return h.hexdigest() if pieces else None


class Answer:
    """What one reader gives: parts {number: {"start", "length", and the design's keys that it shows}}, sums {number: SHA-256}, the table it found
    (None: it does not say), the disk's ID, and `only`: the entries it can show at all."""

    def __init__(self, note=None):
        self.parts, self.sums, self.note, self.unnumbered, self.table, self.ident, self.only = {}, {}, note, False, None, None, None

    def add(self, n, start, length, **more):
        self.parts[n] = {"start": start, "length": length, **{k if k == "type" else f"partitions:{k}": v for k, v in more.items() if v is not None}}


def judge(want, got):
    """(verdict, bytes, what is right) of an Answer."""
    if got.note:
        return got.note, "-", "-"
    if want.strict and not got.parts and got.table in ("none", None, want.table):
        return "refuses, as a strict reader may", "-", "-"
    if want.refused:
        if got.parts:
            return f"differs: lists partitions of {got.table or 'a table'}", "-", "-"
        if got.table in ("none", None) or got.table != want.table:
            return ("n/a: does not say whether there is a table", "-", "-") if got.table is None else ("confirms", "-", "no table")
        return f"differs: finds an empty {got.table}", "-", "-"
    if got.table and got.table != want.table:
        return "finds no table" if got.table == "none" else f"differs: reads the disk as {got.table}", "-", "-"
    if not got.parts:
        if want.parts:
            return "lists nothing", "-", "-"
        if got.table is None:
            return "n/a: does not say whether there is a table", "-", "-"
    ours, theirs = {n: x for n, x in want.parts.items() if not got.only or n in got.only}, got.parts
    sums = got.sums
    if got.unnumbered:                      # by place, and numbered as ours
        at = {}
        for n, x in ours.items():
            at.setdefault(x["start"], n)
        theirs, sums = {}, {}
        for i, x in got.parts.items():
            n = at.get(x["start"], f"at {x['start']}")
            n = n if n not in theirs else f"{n} again"
            theirs[n] = x
            if i in got.sums:
                sums[n] = got.sums[i]
    bad = [f"no {n}" for n in ours if n not in theirs] + [f"also {n}" for n in theirs if n not in ours]
    shown = {k for x in theirs.values() for k in x}
    right = {k for k in shown if any(k in x for x in ours.values())} if not bad else set()
    for n in ours:
        for k, v in (theirs.get(n) or {}).items():
            w = ours[n].get(k)
            if k == "length" and w is None:
                continue                    # an entry that ends before it starts: only its start is compared (rules.md section 7)
            if w is not None and v != w or w is None and k == "partitions:id":
                bad.append(f"{n} {k.split(':')[-1]} {v!r}")
                right.discard(k)
        right -= {k for k in right if k in ours[n] and k not in (theirs.get(n) or {})}
    if got.ident is not None and want.ident:
        if got.ident == want.ident:
            right.add("disk")
        else:
            bad.append(f"disk {got.ident}")
    # bytes of another length than the expected one say nothing: the length is what differs
    sums = {n: x for n, x in sums.items() if n not in ours or theirs[n]["length"] == ours[n].get("length", theirs[n]["length"])}
    due = [n for n in ours if want.sums[n]]
    wrong, compared = [n for n in due if n in sums and sums[n] != want.sums[n]], [n for n in due if n in sums]
    b = "-" if not sums or not due else "differ: " + ", ".join(f"{n} ({sums[n]})" if len(sums[n]) < 64 else str(n) for n in wrong) if wrong else \
        "all" if len(compared) == len(due) else f"{len(compared)} of {len(due)}"
    places = {(got.parts[n]["start"], got.parts[n]["length"]): x for n, x in got.sums.items()}
    if b == "all" or due and all(places.get((ours[n]["start"], ours[n].get("length"))) == want.sums[n] for n in due):     # also where it numbers otherwise
        right.add("bytes")
    if not want.parts and got.table == want.table:
        right.add("empty")
    order = ("start", "length", "bytes", "type", "partitions:name", "partitions:id", "partitions:flags", "disk", "empty")
    bad += [f"bytes of {n}" + (f" ({sums[n]})" if len(sums[n]) < 64 else "") for n in wrong]    # also those that it fails to give out
    verdict = "differs: " + ", ".join(bad[:6]) + (f" and {len(bad) - 6} more" if len(bad) > 6 else "") if bad else "confirms" if len(ours) == len(want.parts) else f"confirms the {len(ours)} it looks at"
    return verdict, b, " ".join(k.split(":")[-1] for k in order if k in right) or "-"


# ---- the readers ---------------------------------------------------------------------------------------------------------------------

def linux(img, want, with_gpt):
    argv = [el.VM_RUN, "--kernel", el.kernel(), "--smp", "1", *(["--append", "gpt"] if with_gpt else []), *(["--sector-size", str(want.sector)] if want.sector != 512 else []),
            "--disk", str(img), "--", "python3", str(HERE / "readvm.py")]
    r = run(argv, timeout=600, most=None)
    line = next((x for x in words(r).splitlines() if x.startswith("READVM ")), None)
    if line is None:
        raise SystemExit(f"readers: the VM gave no answer (exit {r.returncode}): {(words(r) + r.stderr.decode('utf-8', 'replace'))[-400:]}")
    said, a = json.loads(line[7:]), Answer()
    if said["words"] != with_gpt:
        raise SystemExit("readers: the kernel's command line is not the asked one")
    guids = [len(x[4] or "") == 36 for x in said["parts"]]
    # it writes the line ` vda:` for a table that it takes, an empty one too, and does not say of which kind it is
    a.table = "gpt" if any(guids) else "mbr" if any(x[4] for x in said["parts"]) else want.table if said["parts"] or any(re.match(r" ?vda:(?! unable)", x) for x in said["log"]) else "none"
    for n, start, size, name, ident, digest in said["parts"]:
        if want.table == "mbr" and n < 5 and size in (1024, want.sector) and n not in want.parts:
            continue                        # the extended partition, which the kernel lists as a device of two sectors or one large one (block/partitions/msdos.c)
        gpt = a.table == "gpt"
        full = (want.parts.get(n) or {}).get("partitions:name") or ""
        a.add(n, start, size, **({"name": (name or "") if full.isascii() else None, "id": (ident or "").lower()} if gpt else {}))   # it cuts other characters; it names no Apple partition
        if a.table == "mbr" and ident:
            a.ident = ident[:8]
        if digest:
            a.sums[n] = digest
    return a


def libblkid(img, want):
    size = ["--sector-size", str(want.sector)] if want.sector != 512 else []
    a = Answer()
    if not size:
        said = dict(x.split("=", 1) for x in words(run([program("blkid", "util-linux"), "-p", "-o", "export", img])).splitlines() if "=" in x)
        a.table, a.ident = KIND.get(said.get("PTTYPE"), "none"), said.get("PTUUID")
    for x in listed(words(run([program("partx", "util-linux"), "--bytes", "-P", *size, "-o", COLUMNS, img]))):
        n, a.table = int(x["NR"]), KIND.get(x["SCHEME"], x["SCHEME"])
        if a.table == "mbr" and n < 5 and x["TYPE"] in EXTENDED:
            continue
        a.add(n, int(x["START"]) * 512, int(x["SIZE"]), type=x["TYPE"], name=None if a.table == "mbr" else x["NAME"], id=x["UUID"].lower() if a.table == "gpt" else None,
              flags=None if a.table == "apm" else x["FLAGS"])
    return a


def attributes(text):
    """The value behind sfdisk's words for the attributes of a GPT entry."""
    value = sum(1 << b for b, w in enumerate(("RequiredPartition", "NoBlockIOProtocol", "LegacyBIOSBootable")) if w in text)
    return value | sum(1 << int(b) for b in re.findall(r"\d+", text.split("GUID:", 1)[1] if "GUID:" in text else ""))


def libfdisk(img, want):
    if want.table == "apm":
        return Answer("n/a: does not read Apple maps")
    size, a = ["--sector-size", str(want.sector)] if want.sector != 512 else [], Answer()
    if want.told:                           # --dump takes the table it finds itself; the list of a named kind shows the MBR
        text = words(run([program("sfdisk", "util-linux"), "-Y", "dos", "-l", img]))
        a.table, a.ident = "mbr" if "Disklabel type: dos" in text else "none", (re.findall(r"Disk identifier: 0x(\w+)", text) or [None])[0]
        for n, boot, start, length, kind in re.findall(re.escape(str(img)) + r"(\d+) +(\*?) *(\d+) +\d+ +(\d+) +\S+ +(\w+) ", text):
            if kind != "ee":
                a.add(int(n), int(start) * 512, int(length) * 512, type=f"0x{int(kind, 16):x}", flags="0x80" if boot else "0x0")
        return a
    text = words(run([program("sfdisk", "util-linux"), *size, "--dump", img]))
    head = dict(re.findall(r"^([a-z-]+): (\S+)$", text, re.M))
    a.table, a.ident = KIND.get(head.get("label"), "none"), (head.get("label-id") or "").lower().removeprefix("0x") or None
    for n, start, length, rest in re.findall(re.escape(str(img)) + r"(\d+) : start= *(\d+), size= *(\d+)(.*)", text):
        kind, mbr = re.search(r"type=([^,]+)", rest)[1].lower(), a.table == "mbr"
        kind = f"0x{kind}" if mbr else kind
        if mbr and kind in EXTENDED:
            continue
        name, ident, attrs = re.search(r'name="((?:[^"\\]|\\.)*)"', rest), re.search(r"uuid=([^,]+)", rest), re.search(r'attrs="([^"]*)"', rest)
        wanted = (want.parts.get(int(n)) or {}).get("partitions:flags", "0x0")      # it says bootable or not, and a byte that is neither 00 nor 80 is not
        flags = ("0x80" if "bootable" in rest else wanted if wanted != "0x80" else "0x0") if mbr else f"0x{attributes(attrs[1]) if attrs else 0:x}"
        a.add(int(n), int(start) * want.sector, int(length) * want.sector, type=kind, name=None if mbr else unescaped(name[1]) if name else "", id=ident and ident[1].lower(), flags=flags)
    return a


def gptfdisk(img, want):
    if want.table != "gpt":
        return Answer("n/a: converts another table to GPT")
    if want.sector != 512:
        return Answer("n/a: takes 512-byte sectors on a file")
    a, tool = Answer(), program("sgdisk", "gptfdisk")
    text = words(run([tool, "-p", img]))
    if "Creating new GPT entries" in text or "converting MBR to GPT" in text or "Disk identifier" not in text:
        a.table = "none"
        return a
    a.table, a.ident = "gpt", re.search(r"Disk identifier \(GUID\): (\S+)", text)[1].lower()
    for n, first, last in (map(int, x) for x in re.findall(r"^ *(\d+) +(\d+) +(\d+) +[\d.]+ \w+ ", text.split("Number  Start", 1)[-1], re.M)):
        x = words(run([tool, "-i", str(n), img]))
        if "First sector" not in x:         # it lists an entry and then says that there is none
            a.add(n, first * 512, (last - first + 1) * 512)
            continue
        field = lambda p: re.search(p, x)[1]  # noqa: E731
        first = int(field(r"First sector: (\d+)"))
        a.add(n, first * 512, (int(field(r"Last sector: (\d+)")) - first + 1) * 512, type=field(r"Partition GUID code: (\S+)").lower(), id=field(r"unique GUID: (\S+)").lower(),
              name=field(r"Partition name: '(.*)'"), flags=f"0x{int(field(r'Attribute flags: (\w+)'), 16):x}")
    return a


def parted(img, want):
    a = Answer()
    text = words(run([program("parted", "parted"), "-s", img, "unit", "s", "print"], env={"PARTED_SECTOR_SIZE": str(want.sector)}))
    a.table = KIND.get((re.findall(r"^Partition Table: (\S+)", text, re.M) or ["none"])[0], "none")
    for n, start, length, kind in re.findall(r"^ *(\d+) +(\d+)s +\d+s +(\d+)s *(\w*)", text, re.M):
        if not (a.table == "mbr" and kind == "extended"):
            a.add(int(n), int(start) * want.sector, int(length) * want.sector)
    return a


def grub(img, want):
    if want.sector != 512:
        return Answer("n/a: takes 512-byte sectors on a file")
    tool, a = program("grub-fstest", "grub-common"), Answer()
    kinds = {"msdos": "mbr", "gpt": "gpt", "apple": "apm"}
    for name, start, size in re.findall(r"Partition loop0,([a-z0-9,]+): .*Partition start at ([\d.]+)KiB - Total size ([\d.]+)KiB", words(run([tool, img, "ls", "--", "-l"]))):
        kind, n = re.search(r"([a-z]+)(\d+)$", name).groups()
        if kinds.get(kind) != want.table:
            if want.told:
                continue                    # it lists the partitions of every table it finds, each under the table's name
            a.table = kinds.get(kind, kind)
        first, length = int(float(start) * 1024), int(float(size) * 1024)
        a.add(int(n), first, length)
        pieces = sample(first, length, want.size)
        if pieces:
            h, well = hashlib.sha256(), True
            for off, x in pieces:           # one at a time: of a list of block ranges it reads a far one wrong
                with tempfile.NamedTemporaryFile(dir=img.parent) as out:
                    well &= not run([tool, img, "cp", f"(loop0,{name}){off // 512}+{x // 512}", out.name], most=None).returncode
                    h.update(Path(out.name).read_bytes())
            a.sums[int(n)] = h.hexdigest() if well else "failed"
    return a


def sevenzip(img, want):
    if want.sector != 512:
        return Answer("n/a: takes 512-byte sectors on a file")
    tool, a, told = program("7z", "7zip"), Answer(), ["-tmbr"] if want.told else []
    a.unnumbered = True
    text = words(run([tool, "l", "-slt", *told, img]))
    head, _, rest = text.partition("----------\n")
    a.table = KIND.get((re.findall(r"^Type = (\S+)", head, re.M) or ["none"])[0], "none")
    a.ident = ((re.findall(r"^ID = (\S+)", head, re.M) or [""])[0]).lower() or None
    for i, block in enumerate(re.split(r"\n\n+", rest)):
        x = dict(re.findall(r"^([A-Za-z ]+) = (.*)$", block, re.M))
        if "Offset" not in x or a.table == "mbr" and (not x.get("Primary") or want.told and x.get("File System") == "GPT"):      # an MBR's free space has a row without this word
            continue
        a.add(i, int(x["Offset"]), int(x["Size"]), id=x["ID"].lower() if a.table == "gpt" and x.get("ID") else None,
              name=x["Path"].rsplit(".", 1)[0] if a.table == "apm" else None)
        if rest.count(f"Path = {x['Path']}\n") > 1:       # it takes a name for all entries that have it
            continue
        digest = stream([tool, "x", "-so", *told, img, x["Path"]], sample(int(x["Offset"]), int(x["Size"]), want.size))
        if digest:
            a.sums[i] = digest
    return a


def sleuthkit(img, want):
    a, base = Answer(), next(TOOLS.glob("sleuthkit-[0-9]*"))
    env, how = {"LD_LIBRARY_PATH": str(base / "root/usr/lib/x86_64-linux-gnu")}, ["-t", {"mbr": "dos", "gpt": "gpt", "apm": "mac"}[want.table], "-b", str(want.sector)]
    r = run([base / "sbin" / "mmls", *how, img], env=env)
    a.table = want.table if not r.returncode else "none"
    logical = 4
    rows = [(tuple(map(int, slot.split(":"))), int(at), int(start), int(n), text) for at, slot, start, n, text in
            re.findall(r"^(\d+): +(\d+(?::\d+)?) +(\d+) +\d+ +(\d+) +(.*)$", words(r), re.M)]
    for slot, at, start, length, text in sorted(rows):          # its list is in the order of the disk; the slot is the table's place in the chain and the entry in it
        kind = re.search(r"\((0x\w+)\)$", text)
        if want.table == "mbr" and kind and int(kind[1], 16) == 0xEE:
            continue
        if want.table == "mbr" and slot[0]:
            logical += 1
        n = slot[-1] + 1 if want.table != "mbr" or not slot[0] else logical
        first, size = start * want.sector, length * want.sector
        a.add(n, first, size, type=f"0x{int(kind[1], 16):x}" if want.table == "mbr" and kind else text if want.table == "apm" else None, name=text if want.table == "gpt" else None)
        digest = stream([base / "sbin" / "mmcat", *how, img, at], sample(first, size, want.size), env)
        if digest:
            a.sums[n] = digest
    return a


def disktype(img, want):
    if want.sector != 512:
        return Answer("n/a: takes 512-byte sectors on a file")
    text, a = words(run([program("disktype", "disktype"), img])), Answer()
    heads = {"mbr": "DOS/MBR partition map", "gpt": "GPT partition map", "apm": "Apple partition map"}
    if not re.search(f"^{heads[want.table]}", text, re.M):
        a.table = "none"
        return a
    a.table = want.table
    text = re.split(f"^{heads[want.table]}.*$", text, maxsplit=1, flags=re.M)[1]
    text = re.split(r"^(?:GPT|Apple|DOS/MBR) partition map", text, maxsplit=1, flags=re.M)[0]
    for n, length, start, more, rest in re.findall(r"^(?:  )?Partition (\d+): .*?(\d+) sectors from (\d+)(?:\+(\d+))?(.*\n(?: +Type.*\n)*)", text, re.M):
        kind = re.search(r'Type (?:(0x\w+)|"(.*)")', rest)
        kind = f"0x{int(kind[1], 16):x}" if kind and kind[1] else kind[2] if kind else None
        if want.table == "mbr" and kind in (*EXTENDED, "0xee"):
            continue
        a.add(int(n), (int(start) + int(more or 0)) * 512, int(length) * 512, type=None if want.table == "gpt" else kind)
    return a


def file(img, want):
    if want.table != "apm":
        return Answer("n/a: shows the partitions of Apple maps only")
    text, a = words(run(["file", "-b", "-k", img])), Answer()
    found = re.findall(r"contains\[@(0x[0-9a-f]+)\]: Apple Partition Map, map block count \d+, start block (\d+), block count (\d+), name (.*?), type ([^,\\]*)((?:, [a-z -]+)*)", text)
    unit = int(found[0][0], 16) if found else 512       # it gives block numbers and no size; an entry's place in the map is that of its block
    for at, start, n, name, kind, status in found:
        a.table, had = "apm", status.split(", ")
        value = sum(1 << b for b, w in enumerate(STATUS) if w in had) | (1 << 30 if "mount at startup" in had else 0) | (1 << 31 if "is the startup partition" in had else 0)
        a.add(int(at, 16) // unit, int(start) * unit, int(n) * unit, type=kind, name=name, flags=f"0x{value:x}")
    a.table = a.table or "none"
    a.only = {1, 2, 3, 4, 8}         # its rules look at a few places only
    return a


READERS = {"linux": lambda i, w: linux(i, w, False), "linux+gpt": lambda i, w: linux(i, w, True), "libblkid": libblkid, "libfdisk": libfdisk, "gptfdisk": gptfdisk, "parted": parted, "grub": grub,
           "7zip": sevenzip, "sleuthkit": sleuthkit, "disktype": disktype, "file": file}


def design_of(slug):
    return json.loads((REPO / "catalog" / "partitions" / "designs" / f"{slug}.json").read_text(encoding="utf-8"))


def stamp(slug):
    """What the rows of an image are about: its file and the expected answer."""
    d, m = design_of(slug), json.loads((REPO / "images" / "partitions" / f"{slug}.manifest.json").read_text(encoding="utf-8"))
    return hashlib.sha256(json.dumps([m["images"][0]["sha256"], d["table"], d.get("disk_id"), d["listing"], *([d["also_right"]] if "also_right" in d else [])], sort_keys=True).encode()).hexdigest()[:12]


def read(slug):
    design, rows, right = design_of(slug), [], {}
    show = lambda parts, s: " ".join(f"{n}:{x['start'] // s}+{x['length'] // s if x.get('length') is not None else '?'}" for n, x in list(sorted(parts.items()))[:8]) + (" ..." if len(parts) > 8 else "")  # noqa: E731
    with tempfile.TemporaryDirectory(prefix="readers-", dir=os.environ.get("CORPUS_WORK_ROOT", "/root")) as work:
        img = fl.unpack_image(fl.image_dir("partitions") / f"{slug}-img0.vhdx", Path(work) / "disk.img")
        want = Expected(design, img)
        other = Expected({**design, "listing": design["also_right"]}, img) if "also_right" in design else None
        for name, fn in READERS.items():
            if name == "linux+gpt" and want.table != "gpt":
                continue                    # the word changes nothing for the other tables
            try:
                a = fn(img, want)
            except subprocess.TimeoutExpired:
                a = Answer("differs: no end within the limit")
            verdict, same, fields = judge(want, a)
            if other and verdict != "confirms":     # the second right answer of a rule that has two
                verdict, same, fields = max((verdict, same, fields), judge(other, a), key=lambda x: x[0] == "confirms")
            right[name] = set(fields.split()) - {"-"}
            rows.append((slug, name, verdict, same, fields, show(a.parts, want.sector)))
        good = [r[1] for r in rows if r[2] == "confirms" and not r[3].startswith("differ")]
        kernel, others = [n for n in good if n.startswith("linux")], [n for n in good if not n.startswith("linux")]
        due = {k.split(":")[-1] for x in want.parts.values() for k in x if k != "content"} | ({"disk"} if want.ident and not want.refused else set()) | ({"bytes"} if any(want.sums.values()) else set())
        open_ = due - set().union(*(right[n] for n in right if not n.startswith("linux")))
        first = (slug, "=", "confirmed" if kernel and others else "others only" if others else "only refused" if any(r[2].startswith("refuses") for r in rows) else "NOT CONFIRMED", " ".join(sorted(open_)) or "-", stamp(slug), show(want.parts, want.sector) if want.parts else "no table" if want.refused else "an empty table")
    return [first, *rows]


def filed(slug, rows):
    """The rows of read() as the catalog has them, once for each case of the image."""
    out, build = [], json.loads((REPO / "images" / "partitions" / f"{slug}.build.json").read_text(encoding="utf-8"))
    cases = [*design_of(slug)["shows"], *build.get("cases_added", [])]
    refused = not design_of(slug)["listing"] and is_broken(slug)
    for _, name, verdict, same, fields, parts in rows:
        if verdict.startswith("n/a"):
            continue
        result = "error-on-access" if verdict.startswith("differs") else "refuses" if refused or not verdict.startswith("confirms") else "reads-as-valid"
        shows = "; ".join([verdict, *([f"bytes {same}"] if same != "-" else []), *([f"right {fields}"] if fields != "-" else []), *([parts] if parts else [])])
        out += [(c, slug, name, VERSIONS[name], "system" if name.startswith("linux") else "tool", "reader", result, shows, "", "", f"readers.py {stamp(slug)}") for c in cases]
    return out


def main():
    args, out = sys.argv[1:], REPO / "catalog" / "partitions" / "readers.tsv"
    if args[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 2
    if "--out" in args:
        i = args.index("--out")
        out = Path(args[i + 1])
        del args[i:i + 2]
    built = sorted(p.name[:-len(".manifest.json")] for p in (REPO / "images" / "partitions").glob("*.manifest.json"))
    rows = [tuple(x.split("\t")) for x in out.read_text(encoding="utf-8").splitlines()[1:]] if out.is_file() else []
    if args == ["--check"]:
        have = {r[1]: r[10].split()[-1] for r in rows if r[10].startswith("readers.py ")}
        old = [s for s in built if have.get(s) != stamp(s)] + [f"{s} (no such image)" for s in have if s not in built]
        print(f"readers: {len(built)} image(s), {len(old)} without rows of today" + (": " + ", ".join(old) if old else ""))
        return 1 if old else 0
    el.use("partitions")
    bad = 0
    for slug in args or built:
        new = read(slug)
        rows = [r for r in rows if r[1] != slug or not r[10].startswith("readers.py ")] + filed(slug, new[1:])     # rows of other runs stay
        fl.atomic_write_text(out, "\n".join("\t".join(r) for r in [HEAD, *sorted(rows, key=lambda r: r[:3])]) + "\n")
        bad += new[0][2] != "confirmed"
        good = [r for r in new[1:] if r[2] == "confirms" and not r[3].startswith("differ")]
        rest = [f"{r[1]} {r[2]}{' bytes ' + r[3] if r[3].startswith('differ') else ''}" for r in new[1:] if r not in good and not r[2].startswith("n/a")]
        print(f"{slug}: {new[0][2]}" + (f" (only Linux or nobody shows: {new[0][3]})" if new[0][3] != "-" else "") + f": {', '.join(r[1] + (' (bytes)' if r[3] == 'all' else '') for r in good) or 'nobody'}"
              + (f"; {'; '.join(rest)}" if rest else ""), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
