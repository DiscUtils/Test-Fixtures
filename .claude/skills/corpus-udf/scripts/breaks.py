"""The designs of the invariants' breaks, made from the break files of the catalog's break check (tools/corpus/udf/buildcheck/breaks,
applied there by breakcheck.py) with no step written by hand. See `breaks` in the usage of make-designs.py.

A break file names a base recipe and the bytes it changes. The base's volume is formatted with the recipe's own options and size, its
files are made by the recipe's steps, and what the break changes is turned into the field editor's commands (recipesteps.derive).
Every break has an image to itself, never two in one. The base's files are made in the break's own folder.

Which breaks are built is said by the build check's break-list.tsv: the first choice of every rule, and another one only where a reader
fails in a different way. LEFT_OUT holds those that are not built all the same, with the reason; the plan lists them without a design.

Shared bases: the recipes are made anew with 2048-byte blocks on a disk of 8 MiB (`shared`), so that the breaks of one medium and one
revision start from the same volume, and a volume that Linux can write to gets one file in the break's own folder, for a reader that
goes on to show what it reads. Where the break file or the recipe does not fit such a volume, the recipe's own form is the base.
Where the record's strongest word needs a state of the volume (`state` of the break file's ENTRIES), the base is brought into it."""
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

import onebreak
import recipesteps as rs
import tally
import tally_udf as tu

HERE = Path(__file__).resolve().parent
CAT = HERE.parents[3] / "catalog" / "udf"
STORE, PLAN, SHOWS, HAND = CAT / "break-steps.json", CAT / "break-plan.tsv", CAT / "break-shows.tsv", CAT / "break-hand.json"
RANK = {w: n for n, ws in enumerate(("refuses error-on-access oops goes-read-only read-only-only", "warn-continue uses-redundant-copy other-result", "not-detected unobserved")) for w in ws.split()}
IN_VAT = "The entry of this file is a virtual block that the table maps to block 8 of the partition below it.\n"      # what the one file of a volume with a VAT says
TIMES = re.compile(r"time|recorded|volume_set_ident|unique|label")     # what two formats of one volume do not share
CODE = "".join((HERE / f"{f}.py").read_text(encoding="utf-8") for f in ("recipesteps",))      # the steps are theirs too
DEFAULT = {"--media-type=hd", "--ad=inicb", "--udfrev=0x0201", "--new-file", "--space=unallocbitmap", "--strategy=4"}


LEFT_OUT = {
    "UDF-INV-FE-007-b1": "the same failure as -b0: one comparison of both lengths with the block, and the same EIO",
    "UDF-INV-LVID-005-b1": "the same failure as -b0: one size check over both numbers, and the same line of the kernel",
    "UDF-INV-STREAM-028-b0": "no reader gets anything wrong: the address leads to the volume's own stream directory, which is empty; rule to retire",
    "UDF-INV-SPARING-003-b0": "no reader gets anything wrong: the longer table gives the right data; rule to retire",
    "UDF-INV-META-030-b0": "no reader gets anything wrong that AD-008 does not show: the driver has no bounds check here and refuses only as the block is behind the disk; rule to retire",
    "UDF-INV-AD-026-b0": "no reader gets anything wrong: the file's size ends it before the byte too many, and the driver reads no such descriptor at all; rule to retire",
    "UDF-INV-PMAP-026-b0": "nothing on the volume shows the wrong result; -b1 has the overlap",
    "UDF-INV-SPARING-021-b1": "sparing space that starts inside a packet is a valid form, which mkudffs writes: case UDF-SPARING-033",
}

# What a spoiled copy leads to when a reader takes it all the same: another valid volume. The commands of the field editor behind the base.
TO_OTHER = [["other", "vds", "112"], ["set", "anchor:256", "--tag", "both", "main=32768:112"]]


def older_root(sector, entry, to=21):
    """The root directory in a block of its own, as the next session writes it; the block with its virtual number keeps an older one"""
    return [["copy", "lb:0:1", f"lb:0:{to}"], ["other", "root", "1", str(sector), "1"], ["set", *entry[:-1], entry[-1] + f"={to:02x}000000"]]


OLDER_ROOT = older_root(258, ["vat", "--tag", "both", "@372"])
FSD_BELOW = [["copy", "fsd", "sector:294"], ["set", "sector:294", "--tag", "both", "tag.location=5"], ["zero", "sector:289"],      # the file set in block 5 of the metadata, another one in block 5 of the partition
             ["set", "main:lvd", "--tag", "both", "fsd=2048:5:1:000000000000"], ["set", "reserve:lvd", "--tag", "both", "fsd=2048:5:1:000000000000"], ["other", "fsd", "5", "262", "1"]]
OTHER = {
    "UDF-INV-ANCHOR-001-b0": TO_OTHER[:1],                     # the break itself names block 112
    "UDF-INV-ANCHOR-002-b0": TO_OTHER,
    "UDF-INV-ANCHOR-002-b1": TO_OTHER[:1],                     # the break itself names block 112
    "UDF-INV-ANCHOR-007-b0": [["other", "main"]],
    "UDF-INV-TAG-004-b0": [["other", "main"]],
    "UDF-INV-VDS-010-b0": [["other", "main"]],
    "UDF-INV-AD-023-b0": [["make", "lb:1:4", "aed", "--tag", "both", "tag.crc_length=24", "ad_length=16", "@24=00080000050000000100000000000000"],
                          ["set", "lb:1:5", "--tag", "none", "@0=" + b"A reader that shows this took the list from the other partition.\n".hex()]],
    "UDF-INV-FSD-006-b0": [["other", "fsd", "2147483632", "241"]],      # 241: where the byte offset, kept in 32 bits, leads
    "UDF-INV-ICB-013-b0": [["other", "file", "3576", "3833"]],     # the partition's length, the first block too high
    "UDF-INV-META-022-b0": [["other", "fsd", "16777200", "273", "1"]],
    "UDF-INV-PMAP-007-b0": [["other", "fsd", "1", "0"]],
    "UDF-INV-PMAP-034-b0": [["other", "fsd", "1", "1"]],
    "UDF-INV-SPACE-002-b0": [["other", "fsd", "1", "1"]],
    "UDF-INV-SPARING-028-b0": [["copy", "sector:1344", "sector:320", "--count", "32"]],
    "UDF-INV-VAT-022-b0": [["other", "root", "986", "1243", "1"]],      # where a reader without the table looks for the root
    "UDF-INV-VAT-003-b0": [["other", "root", "3", "260", "1"]],
    **{f"UDF-INV-VAT-{n}": OLDER_ROOT for n in ("002-b0", "004-b1", "009-b0", "012-b0", "013-b0", "014-b1", "016-b0", "020-b0")},
    "UDF-INV-VAT-001-b0": older_root(289, ["vat", "--tag", "both", "@180"], 9),
    "UDF-INV-VAT-019-b0": older_root(258, ["sector:2046", "--tag", "none", "@4"]),
    "UDF-INV-VAT-029-b0": [["copy", "lb:0:0", "lb:0:20"], ["other", "fsd", "0", "257", "1"], ["set", "vat", "--tag", "both", "@368=14000000"]],
    **{f"UDF-INV-{n}-b0": FSD_BELOW for n in ("META-002", "META-005", "META-015", "PMAP-028")},
    **{f"UDF-INV-SPARING-014-b{n}": [["other", "root", "64", "1376", "0"]] for n in (0, 1)},
    **{f"UDF-INV-EA-{n}-b0": [["set", "vat", "--tag", "both", "@266=" + (b"\x08NameOfTheTable".ljust(127, b"\0") + b"\x0f").hex()]] for n in ("031", "042", "079")},      # not the older name in the descriptors
    "UDF-INV-STREAM-003-b0": [["other", "file", "3000", "3257"], ["fid-add", "sysstream", "-1", "8:stream", "3000:0"]],
    **{f"UDF-INV-META-{n}": [["other", "meta"]] for n in ("001-b0", "010-b0", "011-b0", "013-b0", "014-b0", "014-b1")},
}

WITH_FILE = {f"UDF-INV-{n}" for n in ("META-001-b0", "META-003-b0", "META-006-b0", "META-010-b0", "META-010-b1", "META-011-b0", "META-012-b0", "META-013-b0", "META-014-b0", "META-014-b1",
                                        "META-023-b0", "META-024-b0", "META-029-b0", "META-031-b0", "META-031-b1", "REV-006-b0")}      # the build check's volume is empty: nobody would miss it. Not META-019, whose break writes the bitmap that counts the file
TEXT = "The file of a volume that a reader must open.\n"
VM = {                                                         # what the files hold, where the build check left them empty and a reader's mistake would not show
    "UDF-INV-UNIQUE-011-b0": [{"mount": "", "do": [["write", "$C/file1", 700], ["write", "$C/file2", 900], ["mkdir", "$C/dir1"]]}],
}
AFTER = {                                                      # behind the marks: zeros where the break lets its object grow into the slack
    "UDF-INV-SPACE-046-b0": [["set", "sysstream:*UDF Unique ID Mapping Data", "--tag", "none", "@216=" + "00" * 64]],
    "UDF-INV-FE-017-b0": [["set", "path:$C/f1", "--tag", "none", "@184=00"]],      # as in the record's run: the block number shifted by a byte is a low one
    "UDF-INV-STREAM-016-b0": [["set", "sector:1440", "--tag", "none", "@264=" + "00" * 16]],
}
SAYS_SO = ("UDF-INV-ANCHOR-007", "UDF-INV-TAG-004", "UDF-INV-VDS-010")      # the driver takes the other copy, and its log or the volume shown says so
REFUSAL = {"UDF-INV-VAT-022-b0": "Cannot allocate memory"}      # the driver refuses with a text that a VM out of memory gives too: the design names it
REPAIR = {                                                     # values that a break leaves behind and `repairs` does not see
    "UDF-INV-SPACE-013-b0": [["set", "lvid", "--tag", "both", "free0=+4294967288"]],      # 8 free blocks fewer in the bitmap
    "UDF-INV-UNIQUE-011-b0": [["fid-set", "$C", "2", "@32=+ffffffff"]],                   # the number in the name's entry is the file's
    "UDF-INV-FE-020-b0": [["fid-set", "$C", "1", "@32=+01000000"]],
    "UDF-INV-FE-007-b0": [["set", "path:$C/f2", "--tag", "both", "ea_length=4294967280"]],     # a second form, not of the break file: a sum in 32 bits
    "UDF-INV-FID-002-b0": [["data", "$C/d", "76", "0000"], ["fid-set", "$C/d", "1", "use=" + (b"\0*Test".ljust(32, b"\0") + bytes(1980)).hex()]],     # the whole long entry, not only its length
    "UDF-INV-AD-003-b0": [["ads", "$C/b", "--tag", "both", "--form", "short", "--split", "512", "--aed", "3001", "--per", "1", "--loop", "1"]],     # a loop that brings extents
}


def shared(r, size=True):
    """The recipe with 2048-byte blocks (and a disk of 8 MiB), or None where its script says another block size"""
    k = "HOST" if "HOST" in r else "GUEST"

    def words(m):
        w = [x for x in m[1].split() if x != "--blocksize=512"]
        if not any(x.startswith("--blocksize") for x in w):
            w.insert(0, "--blocksize=2048")
        if size:
            w = [str(min(int(x), 4096)) if x.isdigit() and int(x) > 4096 else x for x in w]
        return "$MKUDFFS " + " ".join(w)
    t = re.sub(r"\$MKUDFFS((?: +[^\s;&|>'\"]+)+)", words, r[k])
    if size:
        t = re.sub(r"\btruncate -s \d+M\b", "truncate -s 8M", t)
    if t == r[k]:
        return None
    own = {} if "python" in t or "EDITS" in r else {"CHECKS": [("avdp", 0, 2, 2)]}       # only made by a writer: the checks count in the recipe's own blocks
    return {**r, k: t, **own, "name": r["name"] + ("-2k8" if size else "-2k")}


def key(b):
    return f"{b['ID']}-b{b['ELEMENT']}"


def elements(r):
    return r["break"] if isinstance(r["break"], list) else [r["break"]]


def says(r, i):
    """[(index, entry)] of what the record expects of the reader for element i"""
    return [(n, e) for n, e in enumerate(r["expected"].get("reader") or [])
            if not (nums := re.findall(r"\d+", str(e.get("element") if e.get("element") is not None else ""))) or str(i) in nums]


def words(r, i):
    return {e["action"] for _, e in says(r, i)} or {"unobserved"}


def rank(r, i):
    return min(RANK[w] for w in words(r, i))


def moved(loc, paths):
    """A locator with a path of the recipe's volume as one of the design's"""
    m = re.fullmatch(r"([a-z]+(?::\d+)?:)(/.*)", loc)
    if not m or m[2].startswith("/cases/"):
        return loc
    for a, b in paths:
        if m[2] == a or m[2].startswith(a.rstrip("/") + "/") or m[2].startswith((a + ":", a + "+")):
            rest = m[2][len(a):]
            return m[1] + b + ("/" if a == "/" and (rest or m[1] == "fid:") else "") + rest       # fid:DIR/ is DIR's parent entry
    return loc


class Breaks:
    def __init__(self, w):
        self.w = w
        sys.path.insert(0, str(w.a.recipes))
        import breakcheck
        self.bk = breakcheck
        self.records = breakcheck.catalog("invariants.jsonl")
        folder = w.a.recipes / "breaks"
        self.files = {key(b): b for b in breakcheck.load_breaks(str(folder), self.records)} if folder.is_dir() else {}
        self.text = {k: (folder / f"{k}.py").read_text(encoding="utf-8") for k in self.files}
        with (w.a.recipes / "break-list.tsv").open(encoding="utf-8", newline="") as f:
            self.role = {f"{x['id']}-b{x['element']}": x for x in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}
        self.hand = json.loads(HAND.read_text(encoding="utf-8")) if HAND.is_file() else {}      # steps written by hand: {break: {format, size, bs, vm, base, host, paths}}
        with SHOWS.open(encoding="utf-8", newline="") as f:    # what a wrong reader shows of a break, by hand
            rows = {f"UDF-INV-{x['break']}": x for x in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}
        self.shows = {k: x["shows"] for k, x in rows.items()}
        self.also = {k: [dict(zip(("text", "reason"), a.split(" => "))) for a in x["accept"].split(" ;; ")] for k, x in rows.items() if x["accept"]}      # TEXT => REASON ;; ...
        with (w.a.recipes / "breaks-results.tsv").open(encoding="utf-8", newline="") as f:
            self.seen = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
        self.form = {}                                         # break: which form of its recipe is the base (0, 1: shared; 2: the recipe's own)
        self.store = json.loads(STORE.read_text(encoding="utf-8")) if STORE.is_file() else {}

    # -- the base
    def recipe(self, b):
        r = self.plain(b)
        n = self.form.setdefault(key(b), self.store.get(key(b), {}).get("form", 0))
        return r if n == 2 else shared(r, n == 0) or r

    def leave_out(self, k):
        """Why the break is not built, or None"""
        x = self.role.get(k)
        return LEFT_OUT.get(k) or ("not in the list of breaks" if not x else x["why"] if x["role"] == "same" else None)

    def plain(self, b):
        if "HOST" in b or "GUEST" in b:
            return {"name": "own-" + key(b), "CASE": b["ID"], "ROUTE": 0, "WRITER": (), "CHECKS": [("avdp", 0, 2, 2)], **{k: b[k] for k in ("HOST", "GUEST") if k in b}}
        r = self.w.recipes.get(b["BASE"])
        if not r or "NOTCHECKABLE" in r:
            raise rs.Cannot(f"no recipe {b['BASE']}" if not r else f"{b['BASE']}: {r['NOTCHECKABLE'][:80]}")
        if "JOB" in r or r["WRITER"] and ("GUEST" in r or len(r["WRITER"]) > 1 or not r["WRITER"][0].startswith("udftools@")):
            raise rs.Cannot(f"the base {b['BASE']} is made by an older writer: written by hand")
        return r

    def guests(self, todo):
        """Makes the volumes of the recipes that run in the VM, all in one go"""
        want = {}
        for b in todo:
            try:
                r = self.recipe(b)
            except rs.Cannot:
                continue
            if "GUEST" in r and not self.w.is_run(r):
                want[r["name"]] = r
        if not want:
            return
        print(f"  running {len(want)} recipes in the VM", flush=True)
        work = self.w.a.work / "guests"
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        plain = self.bk.bc.verdict
        bases = self.bk.Bases(str(work), {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root", "LANG": "C.UTF-8", "TZ": "UTC"}, str(Path(rs.udfedit.__file__).resolve()))
        try:
            bases.build(want.values())
        finally:
            self.bk.bc.verdict = plain
        for n, r in want.items():
            if bases.results[n][0] != "made":
                print(f"  {n}: {': '.join(bases.results[n])[:200]}")
                continue
            folder = self.w.a.work / n
            shutil.rmtree(folder, ignore_errors=True)
            for to in (folder, folder / "pre"):
                to.mkdir()
                for p in bases.images(n).values():
                    subprocess.run(["cp", "--sparse=always", p, to], check=True)
            self.w.stamp(r)
        shutil.rmtree(work)

    @staticmethod
    def formatted(script, image):
        """The words of the one mkudffs command that makes the image"""
        hits = [m for m in re.findall(r"\$MKUDFFS((?: +[^\s;&|>'\"]+)+)", script) if f"{image}.img" in m.split()]
        if len(hits) != 1:
            raise rs.Cannot(f"the base recipe has {len(hits)} mkudffs commands for {image}.img: written by hand")
        return hits[0].split()

    # -- what is added to the base and to the break
    def marks(self, k, x):
        """The steps between the base and the break: where a copy that must be rejected leads, and text behind every bound"""
        return [["meta-file", "file", TEXT.encode().hex()]] * (k in WITH_FILE) + OTHER.get(k, []) + [["mark"]] + AFTER.get(k, [])

    @staticmethod
    def repairs(k, x):
        """The values that the break's own edits leave behind and that no rule of the break is about"""
        out, done = [*REPAIR.get(k, [])], {w.split("=")[0] for c in x["host"] for w in c[2:]}
        old = any(o in ("--udfrev=0x0102", "--udfrev=0x0150") for o in x["format"])
        for c in x["host"]:
            if c[0] != "set" or "both" not in c:
                continue
            size = next((w[5:] for w in c if w.startswith("size=")), None)
            if size and not old and c[1].split(":")[0] == "path" and "object_size" not in done:
                out.append(["set", c[1], "--tag", "both", f"object_size={size}"])
            length = next((w[7:] for w in c if w.startswith("length=")), None)
            if length and c[1] in ("main:pd", "both:pd") and not {"size0", "@84"} & done:
                out.append(["set", "lvid", "--tag", "both", f"size0={length}"])
        return out

    def all_steps(self, k, x):
        n = len(x["base"]) - x.get("state", 0)                 # the state's commands are the last of the base
        return x["base"][:n] + self.marks(k, x) + x["base"][n:] + x["host"] + self.repairs(k, x)

    # -- the steps of one break
    def of(self, b):
        r = self.recipe(b)
        return hashlib.sha256((json.dumps([self.form.get(key(b), 0), self.hand.get(key(b))]) + CODE + self.text[key(b)] + repr([r.get(k) for k in ("HOST", "GUEST", "EDITS")])).encode()).hexdigest()[:12]

    def state(self, b):
        """The index of the ENTRIES state the base needs for the strongest word of the record, or None"""
        ranked = sorted(says(self.records[b["ID"]], b["ELEMENT"]), key=lambda x: RANK[x[1]["action"]])
        first = [n for n, e in ranked if RANK[e["action"]] == RANK[ranked[0][1]["action"]]]
        with_state = [n for n in first if b.get("ENTRIES", {}).get(n, {}).get("state")]
        return with_state[0] if first and len(with_state) == len(first) else None

    def steps(self, b):
        """{"format", "size", "bs", "vm", "base": commands that finish the base, "host": those of the break, "paths"}"""
        state = self.state(b)
        r, image, cid = self.recipe(b), b.get("IMAGE", "img"), b["ID"]
        if b.get("SESSION"):
            raise rs.Cannot("a later session: written by hand")
        folder = self.w.ran(r)
        pre, post, broken = folder / "pre" / f"{image}.img", folder / f"{image}.img", self.w.a.work / "broken.img"
        if not post.exists() or not pre.exists():
            raise rs.Cannot(f"{r['name']} leaves no {image}.img")
        try:
            made = self.bk.images_of(b, str(post), b["ENTRIES"][state]["state"] if state is not None else None)[1]
        except self.bk.BadBreak as x:
            raise rs.Cannot(f"the break file does not fit its base: {x}")
        broken.write_bytes(made["broken"])
        scratch = self.w.a.work / "scratch.img"
        script = r["HOST"] if "HOST" in r else r["GUEST"]
        plain = rs.of_image(script, image)
        phases = [p for p in rs.vm_phases(plain) if p[1]]
        base, places = rs.derive(pre, post, scratch, not phases) if pre.read_bytes() != post.read_bytes() else ([], [])
        ready, extra = post, []
        if state is not None:                                  # the volume in the entry's state is the base of the break
            ready = self.w.a.work / "ready.img"
            ready.write_bytes(made["base"])
            extra, there = rs.derive(post, ready, scratch, not phases)
            base, places = base + extra, places + there
        cmds, more = rs.derive(ready, broken, scratch, not phases)
        stale = [e for e in self.wrong(broken) if e not in self.wrong(ready)]
        turned = re.search(r"\^ *(0x[0-9A-Fa-f]+|\d+)", self.text[key(b)])
        if turned:                                             # a checksum that the break file turns bits of
            n = int(turned[1], 0)
            cmds = [[re.sub(r"^(tag\.(?:checksum|crc))=\+\d+$", rf"\1=^{n}", w) for w in c] for c in cmds]
        for e in b["EDITS"]:
            if isinstance(e["value"], int) and (e["offset"], e["size"]) in ((4, 1), (8, 2)):
                name = "tag.checksum" if e["size"] == 1 else "tag.crc"
                cmds = [[f"{name}={e['value']}" if w.startswith(name + "=") else w for w in c] for c in cmds]
        if turned:
            for e in b["EDITS"]:
                if e["size"] == 1 and callable(e["value"]):
                    at = r"\d+" if e["at"].startswith("eahd:") else e["offset"]
                    cmds = [[re.sub(rf"^(@{at})=[0-9a-f]{{2}}$", rf"\1=^{n:02x}", w) for w in c] for c in cmds]
        cmds = self.relative(b, cmds, ready, broken)
        words, v = self.formatted(plain, image), self.bk.Where(str(post))
        count = next((int(o) for o in words if o.isdigit()), 0)
        if count * v.bs > post.stat().st_size and r["WRITER"]:
            raise rs.Cannot("an older mkudffs that cuts its image short, on a disk of a fixed size it does not start: written by hand")
        if count * v.bs > post.stat().st_size:                 # a VAT ends the image early: formatted at that size, the partition is not as long
            n = v.num("pd", 192, 4)
            base = [["set", "both:pd", "--tag", "both", f"length={n}"], ["set", "lvid", "--tag", "both", f"free0={v.num('lvidfree', 0, 4)}", f"size0={n}"]] + base
        grown = False
        if not phases and "truncate" in plain[plain.index("$MKUDFFS"):]:     # a disk that grew after its format: the design's is formatted at its full size
            grown = True
        one = {"format": [o for o in words if o.startswith("--")], "size": post.stat().st_size, "bs": v.bs, **({"stale": stale} if stale else {}), **({"grown": True} if grown else {}), **({"state": len(extra), "entry": state} if state is not None else {}),
               **({"minblocks": int(least[0])} if (least := [o[12:] for o in words if o.startswith("--minblocks=")]) else {"minblocks": post.stat().st_size // v.bs} if count else {}),
               **({"writer": r["WRITER"][0].split("@")[1]} if r["WRITER"] else {})}
        if not phases and "--vat" in words and v.bs == 2048 and "writer" not in one and all(c[1] in ("both:pd", "lvid") for c in base):
            return {**one, "format": ["--media-type=cdr"] + [o for o in words if o.startswith("--udfrev")], "minblocks": 4096, "size": 8 << 20, "vm": [], "added": True,
                    "base": [["vat-file", "file", "8", IN_VAT.encode().hex()]], "host": cmds, "paths": []}
        if not phases and not base and "writer" not in one and not grown and not any(o == "--vat" or o in ("--media-type=cdr", "--media-type=worm", "--strategy=4096") for o in words):
            return {**one, "vm": [{"mount": "", "do": [["write", "$C/subject", 5000]]}], "added": True, "base": [], "host": cmds, "paths": []}
        if not phases:                                         # never mounted: the same volume, block for block
            return {**one, "vm": [], "base": base, "host": cmds, "paths": []}
        if any(c[0] == "write" and c[3] for _, do in phases for c in do):
            raise rs.Cannot("an append: written by hand")
        made_by_format = any(re.match(r"ad\d", w) for c in base + cmds if self.names_root(c) for w in c[2:])       # a folder's data is in its ICB
        def held(vm):
            """A folder that stands for the recipe's root has its entries where that one has them: mkudffs may have put them into a block"""
            form = v.num("fe:/", 34, 2) & 7
            if form == 3 or not any(self.names_root(c) for c in base + cmds):
                return vm
            return [{**p, "mount": p["mount"] or ("noadinicb,shortad" if form == 0 else "noadinicb")} for p in vm]
        if not any(self.names_root(c) for c in base + cmds) or not made_by_format and not re.search(r"\broot\b", self.records[cid]["rule"]):       # else any directory will do
            try:
                got = self.w.own_folder(cid, phases, {"img": (base + cmds, places + more)}, rename=False)
                return {**one, "vm": held(got["vm"]), "base": got["host"][:len(base)], "host": got["host"][len(base):], "paths": got["paths"]}
            except rs.Cannot:
                pass
        if places + more:
            raise rs.Cannot(f"the edits name blocks of the recipe's own volume ({', '.join(map(str, (places + more)[:4]))}): written by hand")
        tops = {p.split("/")[1] for _, do in phases for c in do for p in map(str, c[1:]) if p.startswith("/") and len(p) > 1}
        paths = [["/" + t, f"$C/{t}"] for t in sorted(tops, key=len, reverse=True)]

        def to(p, k=""):
            return next((n + p[len(o):] for o, n in paths if p == o or p.startswith(o + "/")), p)
        if any(re.match(r"ad\d", w) for c in base + cmds if self.names_root(c) for w in c[2:]):
            raise rs.Cannot("the allocation descriptors of the root directory, which mkudffs made: written by hand")
        got = self.w.placed(phases, {"img": ([], [])}, to, [])

        def host(c):
            if c[0] in ("fid-set", "fid-add", "fid-remove") and c[1] == "/":
                raise rs.Cannot("an entry of the root directory on a volume with other entries: written by hand")
            word = c[1].split(":", 1) if c[1].startswith(("path:", "next:")) else [None, c[1]]
            return [c[0], (word[0] + ":" if word[0] else "") + to(word[1]), *[rs.within(x, to) for x in c[2:]]]
        return {**one, "vm": held(got["vm"]), "base": [host(c) for c in base], "host": [host(c) for c in cmds], "paths": paths}

    def relative(self, b, cmds, ready, broken):
        """The commands with the unique ids and header locations, which the design's volume has others of, as distances from the value there"""
        was, now = self.bk.Where(str(ready)), self.bk.Where(str(broken))
        out = []
        for c in cmds:
            if c[0] == "fid-set":
                ids = [e for e in b["EDITS"] if e["at"].startswith("fid:") and e["offset"] < 36 and e["offset"] + e["size"] > 30]
                c = [re.sub(r"^(icb=.*):[0-9a-f]{12}$", r"\1", w) for w in c]
                c += [f"@{e['offset']}=+{(now.num(e['at'], e['offset'], e['size']) - was.num(e['at'], e['offset'], e['size']) & (1 << 8 * e['size']) - 1).to_bytes(e['size'], 'little').hex()}" for e in ids]
            for e in b["EDITS"]:
                step = lambda o, n: (now.num(e["at"], o, n) - was.num(e["at"], o, n) & (1 << 8 * n) - 1)  # noqa: E731
                if callable(e["value"]) and (e["at"].startswith("fe:/") and c[1] == "path:" + e["at"][3:] or e["at"].startswith("lvid") and c[1] == "lvid"):
                    for word, size, at in (("unique_id", 8, e["offset"]), ("tag.location", 4, 12)):
                        if e["size"] == size and e["offset"] == at:
                            c = [f"{word}=+{step(at, size)}" if w.startswith(word + "=") else w for w in c]
                spots = [w for w in c if re.match(r"@\d+=[0-9a-f]", w)]
                if e["at"].startswith("eahd:") and c[0] == "set" and c[1] == "path:" + e["at"][5:] and spots:
                    at, _, had = min(spots, key=lambda w: int(w[1:].split("=")[0]))[1:].partition("=")      # the header's checksum comes first
                    at = int(at)
                    more = [f"@{at}=+{step(4, 1):02x}"] + ([f"@{at + 1}={had[2:]}"] if had[2:] else [])
                    if callable(e["value"]) and e["offset"] == 12:
                        more = [more[0], f"@{at + 8}=+{step(12, 4).to_bytes(4, 'little').hex()}"]
                        spots = [w for w in c if w.startswith("@")]
                    else:
                        spots = [f"@{at}={had}"]
                    c = [w for w in c if w not in spots] + more
            out.append(c)
        return out

    @staticmethod
    def names_root(c):
        return c[1] in ("/", "path:/", "next:/") and (c[0] != "fid-set" or c[2] == "0")

    @staticmethod
    def wrong(img):
        return tally.file_facts(tu, img, [])["volume"].get("udf:vol.wrong_checksums") or []

    @staticmethod
    def accept(cid, x):
        """What the build finds of the checksums that the break makes wrong, for the design's `accepted`"""
        out = []
        for e in x.get("stale", []):                           # STRUCTURE at BLOCK+BYTE[ of PATH]: FAULTS
            place, _, path = e.rpartition(": ")[0].partition(" of ")
            path = moved("fe:" + path, x["paths"])[3:].replace("$C", f"/cases/{cid}") if path.startswith("/") else path
            out.append({"text": e if not x["vm"] else f" of {path}: {e.rpartition(': ')[2]}" if path else place.split(" at ")[0] + " at ",
                        "reason": f"the break {cid} is this wrong checksum, or leaves it"})
        return out

    def words(self, cid, i):
        """The reader words that the observation gives although the build check, which also looked at the unbroken volume and at the volume
        with the other copy broken, saw what the record says"""
        rows = [x for x in self.seen if x["id"] == cid and x["element"] == i and x["side"] == "reader" and x["verdict"] == "agree"]
        out = []
        if any("uses-redundant-copy" in x["observed"] for x in rows) and "-META-" not in cid and cid not in SAYS_SO:      # of a metadata file the driver has a line
            out.append({"text": f"reader word of {cid}: reads-as-valid", "reason": "the driver takes the other copy without a line; that it does was seen with that copy broken too (the catalog's build check)"})
        if any("warn-continue" in x["observed"] and "(base EACCES)" in x["facts"] for x in rows):
            out.append({"text": f"reader word of {cid}: read-only-only (also warn-continue), and the catalog expects warn-continue, which holds beside it",
                        "reason": "the driver opens this volume read-only only before the break too; the record's word is what the break adds"})
        return out

    def against_base(self, k, x):
        """The design's `break_steps`, and its `refusal`, where observe has to look at the volume before the break too"""
        cid, i = k.rsplit("-b", 1)
        read_only = any(y["id"] == cid and y["element"] == i and y["side"] == "reader" and "(base EACCES)" in y["facts"] for y in self.seen)
        if not (read_only or k in REFUSAL):
            return {}
        return {"break_steps": len(x["host"]) + len(self.repairs(k, x)), **({"refusal": REFUSAL[k]} if k in REFUSAL else {})}

    # -- the plan and the designs
    @staticmethod
    def shape(x):
        """The words of a slug for the form of the volume: 2k-r150-cdr ..."""
        bs = f"{x['bs'] >> 10}k" if x["bs"] >= 1024 else str(x["bs"])
        out = []
        for o in x["format"]:
            if o in DEFAULT or o.startswith(("--blocksize", "--minblocks")):
                continue
            k, _, v = o.lstrip("-").partition("=")
            out.append("r" + v[-3:] if k == "udfrev" else v if k == "media-type" else k if not v else f"p{v}" if k == "packetlen" else f"{k}-{v}")
        return "-".join([bs, *sorted(out), *([f"old-{x['writer']}".replace(".", "-")] if "writer" in x else [])]).lower()

    def make(self, names):
        """Writes the steps of the break files `names` (all that are built when none is given), every design and the plan. True when none was refused"""
        todo = [self.files[n] for n in names or self.files if not self.leave_out(n)]
        good = True
        for form in range(3):
            for b in todo:
                self.form[key(b)] = form if names or "why" in self.store.get(key(b), {"why": 0}) else self.store[key(b)].get("form", 0)
            self.guests(todo)
            again = []
            for b in todo:
                k = key(b)
                try:
                    now = self.of(b)
                    if not names and self.store.get(k, {}).get("of") == now and "why" not in self.store[k]:
                        continue
                    self.store[k] = {"of": now, "form": self.form[k], **({"hand": True, **self.hand[k]} if k in self.hand else self.steps(b))}
                except Exception as x:                         # a break file is code, and a broken volume is what it makes
                    if not isinstance(x, rs.Cannot):
                        at = traceback.extract_tb(x.__traceback__)[-2:]
                        x = f"fails: {type(x).__name__}: {x} ({' < '.join(f'{f.name}:{f.lineno}' for f in reversed(at))})"
                    self.store[k] = {"of": None, "why": str(x)}
                    print(f"{k}\tform {form}\t{str(x)[:260]}")
                    again.append(b)
            todo = again
        good = not todo
        self.store = {k: x for k, x in sorted(self.store.items()) if k in self.files and not self.leave_out(k)}
        STORE.write_text(json.dumps(self.store, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        self.write()
        return good

    def slug(self, k):
        cid, element = k.rsplit("-b", 1)
        area, n = re.fullmatch(r"UDF-INV-(.+)-(\d+)", cid).groups()
        name = f"udf-{self.shape(self.store[k])}-inv-{area.lower()}-{n}" + (f"-b{element}" if len(elements(self.records[cid])) > 1 else "")
        return name if len(name) <= 40 else name.replace("-spartable-", "-st")      # a slug has at most 40 characters

    def base(self, x):
        """A short name of the volume before the break: images with the same one are copies of one base"""
        return hashlib.sha256(json.dumps([x[k] for k in ("format", "size", "bs", "vm", "base")]).encode()).hexdigest()[:8]

    def write(self):
        folder, homes, bases, left = CAT / "designs", {}, set(), 0
        with PLAN.open("w", encoding="utf-8", newline="") as f:
            t = csv.writer(f, delimiter="\t", lineterminator="\n")
            t.writerow(["break", "home", "base", "linux", "note"])
            for cid, r in sorted(self.records.items()):
                if r.get("status") in ("retired", "not-relevant"):
                    continue
                for i in range(len(elements(r))):
                    k = f"{cid}-b{i}"
                    out = self.leave_out(k)
                    x = {"why": f"not built: {out}"} if out else self.store.get(k, {"why": "no break file yet"})
                    left += bool(out)
                    if "why" not in x:
                        homes[self.slug(k)] = k
                        bases.add(self.base(x))
                    t.writerow([k, "-" if "why" in x else self.slug(k), "-" if "why" in x else self.base(x), ",".join(sorted(words(r, i))), x.get("why", "")[:200]])
        for p in folder.glob("udf-*-inv-*.json"):
            if p.stem not in homes:
                p.unlink()
        for slug, k in homes.items():
            (folder / f"{slug}.json").write_text(json.dumps(self.design(slug, k), indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
        print(f"breaks: {len(homes)} designs on {len(bases)} bases, {left} left out, {sum('why' in x for x in self.store.values())} without steps")

    def design(self, slug, k):
        x, (cid, i) = self.store[k], k.rsplit("-b", 1)
        x = {**x, "vm": VM.get(k, x["vm"])}
        size, bs, r = x["size"], x["bs"], self.records[cid]
        opts = [o for o in x["format"] if o != "--new-file" and not o.startswith(("--minblocks", "--blocksize"))]
        if not any(o.startswith(("--vid", "--lvid", "--label", "--fullvsid", "--uuid")) for o in opts):
            opts.append("--uuid=0123456789abcdef")
        argv = ["mkudffs", *opts, f"--blocksize={bs}"]
        if "minblocks" in x and "writer" not in x and ("--vat" in opts or any(o == f"--media-type={m}" for o in opts for m in self.w.mp.READ_ONLY_MEDIA)):
            argv.append(f"--minblocks={x['minblocks']}")
        cfg = {"size": f"{size >> 20}M" if size % (1 << 20) == 0 else f"{size >> 10}K", "exact_size": True, **({} if x["vm"] else {"read_only": True}),
               "format": argv, "mount": [f"bs={bs}"]}
        cfg = x.get("configuration", cfg)
        what = "; ".join(f"{e['field']} of the {e['structure']} = {e['value']}" for e in elements(r)[int(i)]["edits"])
        purpose = f"Break of {cid} ({r['rule']}): {what}." + (" The volume is in the state in which the reader uses the field." if "entry" in x else "")
        accepted, writers = self.accept(cid, x) + self.words(cid, i) + self.also.get(k, []), {"udftools": x["writer"]} if "writer" in x else {}
        content = {}
        for c in x["base"] + self.marks(k, x):
            if c[0] in ("vat-file", "meta-file"):
                data = bytes.fromhex(c[-1])
                content["/" + c[1]] = [{"offset": 0, "length": len(data), "kind": "other", "what": "the text the field editor put into the file's entry", "sha256": hashlib.sha256(data).hexdigest()}]
        shows = {cid: self.shows[k]} if k in self.shows else {}
        return {"slug": slug, "purpose": purpose, **({"writers": writers} if writers else {}), "configuration": cfg, **({"accepted": accepted} if accepted else {}), **({"shows": shows} if shows else {}), **({"content": content} if content else {}), **self.against_base(k, x),
                "steps": [{**s, "cut": True} if s["argv"][0] == "truncate" and int(s["argv"][2]) < size else s      # build.py cuts an image only when told
                          for s in self.w.assemble(cfg, writers, {cid: {"vm": x["vm"], "host": self.all_steps(k, x)}})]}

    # -- the dry run's check
    def broken_by(self, slug):
        """How many of the design's last steps are the break"""
        k = next(k for k, x in self.store.items() if "why" not in x and self.slug(k) == slug)
        return len(self.store[k]["host"]) + len(self.repairs(k, self.store[k]))

    def differs(self, slug, base, img, edit, d):
        """What keeps the design's own edits on `base` (after the VM steps) from giving what the break file gives there; [] when every byte is equal"""
        k = next(k for k, x in self.store.items() if "why" not in x and self.slug(k) == slug)
        cid, x, b = k.rsplit("-b", 1)[0], self.store[k], self.files[k]
        got, out = Path(img).with_name("steps.dd"), []
        shutil.copyfile(base, got)
        todo = [s for s in d["steps"] if s.get("where") == "host" and cid in s["case"]]
        made = len(x["base"]) - x.get("state", 0)              # the state's commands are the last of the base
        for s in todo[:made]:
            edit(got, s["argv"])
        if "unchecked" in x:                                   # the break file makes the disk longer: nothing to compare with
            print(f"{slug}\tnot compared with the break file: {x['unchecked']}")
            return []
        if not x["vm"] and "added" not in x and "hand" not in x:
            here, there = ({n: y for n, y in tally.file_facts(tu, str(p), [])["volume"].items() if not TIMES.search(n)}
                           for p in (got, self.w.ran(self.recipe(b)) / f"{b.get('IMAGE', 'img')}.img"))
            out += [(k, f"the base is not the recipe's: {n} is {here.get(n)}, not {there.get(n)}") for n in sorted(here.keys() | there.keys())
                    if here.get(n) != there.get(n) and not (n.startswith("udf:usd.") and "minblocks" in x) and not ("grown" in x and re.match(r"udf:(usd|anchor|lvid|pd|space|vol\.blocks_after)[._]", n))][:3]     # a shorter disk has less space outside the partition
        paths = [(a, n.replace("$C", f"/cases/{cid}")) for a, n in x["paths"]]
        more = len(self.marks(k, x))
        for s in todo[made:made + more]:
            edit(got, s["argv"])
        out += self.shapes(k, b, got, paths)

        class There(self.bk.Where):
            def spot(self, loc):
                return super().spot(moved(loc, paths))

            def get(self, loc):
                return super().get(moved(loc, paths))
        v = There(str(got))
        if "entry" in x:
            b["ENTRIES"][x["entry"]]["state"](v)
            for s in todo[made + more:len(x["base"]) + more]:
                edit(got, s["argv"])
            if got.read_bytes() != bytes(v.d):
                return out + [(k, "the design's edits do not give the state of the break file's entry")]
        try:
            self.bk.make_break(b, v)
        except (self.bk.BadBreak, self.bk.NotFound) as e:
            return out + [(k, f"the break file does not fit the design's volume: {e}")]
        whole, first = got.with_name("whole.dd"), len(x["base"]) + more
        shutil.copyfile(got, whole)
        for s in todo[first:first + len(x["host"])]:
            edit(got, s["argv"])
        now = got.read_bytes()
        if now != bytes(v.d):
            got.with_name("wanted.dd").write_bytes(v.d)        # kept with CORPUS_KEEP_TRY
            n = next(i for i in range(len(now)) if now[i] != v.d[i])
            out.append((k, f"the design's edits do not give the break file's image: byte {n} is {now[n]:02x}, not {v.d[n]:02x}"))
        for s in todo[first + len(x["host"]):]:
            edit(got, s["argv"])
        before, after = onebreak.relations(whole), onebreak.relations(got)
        listed = elements(self.records[cid])[int(k.rsplit("-b", 1)[1])].get("also_breaks") or []
        for name in sorted(set(after) - set(before)):
            print(f"{slug}\tRELATION\t{name}\t{after[name][:120]}\talso_breaks {','.join(listed) or '-'}")
        return out

    def shapes(self, k, b, got, paths):
        """The objects that the break file edits have the same shape on the design's volume as on the recipe's: file type and where the data
        lies. A rule about a folder in a block of its own is not broken by one inside its entry."""
        try:
            was = self.bk.Where(str(self.w.ran(self.recipe(b)) / f"{b.get('IMAGE', 'img')}.img"))
        except (rs.Cannot, OSError, self.bk.NotFound) as e:
            print(f"{k}\tshape not compared: {str(e)[:100]}")
            return []
        now, out, seen = self.bk.Where(str(got)), [], set()
        for e in b["EDITS"]:
            m = re.match(r"[a-z]+(?::\d+)?:(/.*?)(?:[@+].*)?$", e["at"])
            if not m or e["at"].startswith("fid:") or m[1] in seen:
                continue
            seen.add(m[1])
            try:
                a, z = ((v.num(to, 27, 1), v.num(to, 34, 2) & 7) for v, to in ((was, "fe:" + m[1]), (now, moved("fe:" + m[1], paths))))
            except (self.bk.NotFound, self.bk.BadBreak):
                continue
            if a != z:
                out.append((k, f"{m[1]}: file type and form of the data {z} here, {a} on the recipe's volume"))
        return out
