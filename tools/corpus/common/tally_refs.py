#!/usr/bin/env python3
"""ReFS part of tally.py: the on-disk facts of the volume and of every name, from raw bytes.

The reader of the bytes is rawrefs.py of the corpus-refs skill (ours; no second implementation here). Stdlib only. Run through tally.py.
"""
import importlib.util
import struct
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[3] / ".claude" / "skills" / "corpus-refs" / "scripts"
READ_ERRORS = (struct.error, IndexError, KeyError, ValueError, TypeError, AttributeError, StopIteration, OverflowError, OSError, RecursionError)
MOST_OBJECTS = 30000
DIGESTS = {1: "crc32c", 2: "crc64", 4: "sha256"}

VOLUME_PREFIXES = ("refs:boot.", "refs:super.", "refs:checkpoint.", "refs:table.", "refs:page.", "refs:container.", "refs:log.", "refs:vol.")
WRONG_CHECKSUMS = ("refs:boot.sum_wrong", "refs:super.digest_wrong", "refs:checkpoint.digest_wrong", "refs:page.digest_wrong", "refs:dir.digest_wrong", "refs:data.digest_wrong")



def own_paths(name, objects):
    """A case's folder, whatever its files are called; files may lie in the folder itself."""
    return [f"/cases/{name}"] if any(o["path"].startswith(f"/cases/{name}/") for o in objects) else []


VOCABULARY = [("refs:" + n, scope, src, meaning) for n, scope, src, meaning in (
    ("boot.", "volume", "read", "a field of the boot sector: name, version, sector_size, cluster_size, sectors, container_size"),
    ("boot.lost", "volume", "computed", "sector 0 is no boot sector; the fields are those of the copy"),
    ("boot.copy_differs", "volume", "computed", "the copy in the last sector of the size that the boot sector gives differs from sector 0, or is not there"),
    ("boot.sum_wrong", "volume", "computed", "the 16-bit sum does not match the bytes"),
    ("super.lost", "volume", "computed", "the superblock at cluster 0x1E has no signature"),
    ("super.copies", "volume", "computed", "how many of the two copies near the end have the signature"),
    ("super.digest_wrong", "volume", "computed", "the superblock's checksum of itself does not match"),
    ("checkpoint.clocks", "volume", "read", "the clock of each slot, null for a lost one"),
    ("checkpoint.newest_lost", "volume", "computed", "a slot has no signature"),
    ("checkpoint.roots", "volume", "read", "how many roots the newest checkpoint names"),
    ("checkpoint.other_trees", "volume", "computed", "how many roots the older checkpoint names differently"),
    ("checkpoint.log_number", "volume", "read", "the log number the newest checkpoint stands for"),
    ("checkpoint.digest_wrong", "volume", "computed", "a slot's checksum of itself does not match"),
    ("table.lost", "volume", "computed", "first tables whose page has no signature: containers, objects"),
    ("table.levels", "volume", "read", "levels of each root, NAME:LEVELS"),
    ("table.object_rows", "volume", "read", "rows of the object table"),
    ("table.last_key_empty", "volume", "computed", "the last row of the object table's root page has an empty key"),
    ("page.digest", "volume", "read", "kind of the digest in page references"),
    ("page.reference_size", "volume", "read", "bytes of a page reference"),
    ("page.count", "volume", "computed", "pages that were reached"),
    ("page.lost", "volume", "computed", "pages reached that have no signature"),
    ("page.digest_wrong", "volume", "computed", "a page of a system table does not match the digest in the reference to it"),
    ("container.count", "volume", "read", "rows of the container table"),
    ("container.row_size", "volume", "read", "bytes of a container row"),
    ("container.clusters", "volume", "read", "clusters per container"),
    ("container.moved", "volume", "computed", "containers whose place is not the one of their number"),
    ("container.formats", "volume", "read", "compression formats of packed containers"),
    ("container.packed", "volume", "computed", "packed containers"),
    ("container.ranges", "volume", "read", "most ranges that one packed container lies in"),
    ("log.records", "volume", "computed", "log records with data"),
    ("log.waiting", "volume", "computed", "log records with data whose number is the checkpoint's, the first to replay, or above it"),
    ("log.transactions", "volume", "computed", "most transactions in one waiting record"),
    ("log.blocks", "volume", "computed", "most 4 KiB blocks of one waiting record"),
    ("log.parts", "volume", "computed", "waiting records that hold a part of a transaction only"),
    ("log.round", "volume", "read", "upper half of the highest log number: turns and mounts"),
    ("log.round_in_waiting", "volume", "computed", "the waiting records stand on both sides of the end of the log's area"),
    ("log.old_behind", "volume", "computed", "a whole record of an earlier round stands right behind the last record"),
    ("log.control", "volume", "read", "clusters of the two control blocks"),
    ("log.kinds", "volume", "read", "kinds of the operations in the waiting records, hex"),
    ("log.partial_rows", "volume", "computed", "waiting operations that change a part of a row only"),
    ("log.no_table", "volume", "computed", "waiting records that go on with a transaction and whose first operation names no table"),
    ("log.first_has_none_before", "volume", "computed", "the first waiting record gives 0 as the number of the record before it, though older records are there"),
    ("log.other_volume_behind", "volume", "computed", "the record right behind the last one has the next number and the signature of another volume"),
    ("vol.image_short", "volume", "computed", "the image ends before the volume does"),
    ("vol.no_label", "volume", "computed", "the row of the label is empty"),
    ("table.security_rows", "volume", "computed", "most rows that one security descriptor has"),
    ("vol.major", "volume", "read", "1 or 3"),
    ("vol.stopped", "volume", "computed", "why the walk ended early"),
    ("name.raw", "object", "computed", "the last name in UTF-16, hex, where it is not plain ASCII"),
    ("name.length", "object", "computed", "UTF-16 units of the last name"),
    ("name.half_pair", "object", "computed", "the last name holds half a surrogate pair"),
    ("name.separator", "object", "computed", "the last name holds a separator"),
    ("name.row", "object", "read", "record (the name row holds the file) or short (it points to it), with the row's length"),
    ("file.home", "object", "read", "number of the folder whose table holds the record"),
    ("file.number", "object", "read", "file number within that folder"),
    ("file.away", "object", "computed", "the record is in another folder's table"),
    ("file.links", "object", "read", "link count of the record"),
    ("file.attributes", "object", "read", "attribute bits, hex"),
    ("file.times", "object", "read", "created, written, changed, accessed in FILETIME"),
    ("file.security", "object", "read", "number of the security descriptor"),
    ("file.rows", "object", "read", "kinds of rows in the record: type, and :name of a named one"),
    ("file.ea_size", "object", "read", "bytes of all extended attributes"),
    ("file.ea_rows", "object", "computed", "rows that hold them"),
    ("file.reparse", "object", "read", "reparse tag, hex"),
    ("file.reparse_rows", "object", "computed", "rows that hold the reparse data"),
    ("file.no_access_list", "object", "read", "the security descriptor says that it has no access list"),
    ("file.came", "object", "read", "1.2: the record names another folder than the one it stands in"),
    ("file.home_gone", "object", "computed", "the record is in the table of a folder that no name leads to"),
    ("file.reparse_relative", "object", "read", "a symbolic link's flags say that its target is relative"),
    ("dir.number", "object", "read", "number of the folder's table"),
    ("dir.levels", "object", "read", "levels of the folder's tree"),
    ("dir.pages", "object", "computed", "pages of the folder's tree"),
    ("dir.names", "object", "computed", "name rows"),
    ("dir.kinds", "object", "computed", "types of rows, hex"),
    ("dir.gone", "object", "computed", "removed names in rows that still stand in the row area of a leaf page and that its key index does not name"),
    ("dir.again", "object", "computed", "live names in such rows, beside the row that counts"),
    ("dir.short_files", "object", "computed", "short name rows of files"),
    ("dir.case_sensitive", "object", "computed", "two names that differ only in case"),
    ("dir.row_tail", "object", "computed", "the last bytes of the folder's own name row are not zero"),
    ("dir.counted", "object", "read", "the number of rows that the root page gives, where it is another than there are"),
    ("dir.empty_leaves", "object", "computed", "leaf pages without a row, in a folder of several pages"),
    ("dir.separators", "object", "computed", "types of the keys in inner pages, hex"),
    ("dir.separator_case", "object", "computed", "keys in inner pages that equal the first name of the next page but for the case"),
    ("dir.shared_numbers", "object", "computed", "1.2: files of the folder whose records give the same number"),
    ("dir.page_lost", "object", "computed", "a page of the folder has no signature"),
    ("dir.digest_wrong", "object", "computed", "a page of the folder does not match the digest in the reference to it"),
    ("data.size", "object", "read", "size of the unnamed stream"),
    ("data.allocated", "object", "read", "allocated size"),
    ("data.valid", "object", "read", "valid length"),
    ("data.inline", "object", "computed", "the content stands in the record"),
    ("data.runs", "object", "computed", "runs of the unnamed stream"),
    ("data.map_levels", "object", "read", "levels of the run table"),
    ("data.unwritten", "object", "computed", "runs marked as not written"),
    ("data.hole", "object", "computed", "clusters below the size that no run covers"),
    ("data.above_4g", "object", "computed", "a run stands above 4 GiB"),
    ("data.digest", "object", "read", "kind and number of the digests per cluster of file data"),
    ("data.digest_zeroed", "object", "computed", "zeroed runs that keep their digests"),
    ("data.digest_spare", "object", "computed", "run rows with more digests than clusters"),
    ("data.unenforced", "object", "read", "the run table or the content says that a wrong checksum does not stop the reading"),
    ("data.hole_row", "object", "computed", "run rows that say hole"),
    ("data.row_order", "object", "computed", "the run rows stand in another order than their key index gives"),
    ("data.digest_wrong", "object", "computed", "a digest of file data does not match its cluster"),
    ("data.map_lost", "object", "computed", "a page of the run table has no signature"),
    ("data.packed", "object", "computed", "a run stands in a packed container"),
    ("stream.names", "object", "read", "named streams as NAME:SIZE:inline or runs"),
    ("stream.flags", "object", "read", "flags of the stream rows, hex"),
    ("stream.pieces", "object", "computed", "most rows one named stream has"),
    ("stream.unwritten", "object", "computed", "named streams with runs that are not written, or with less written than their size"),
    ("stream.hole", "object", "computed", "named streams with clusters that no run covers"),
    ("stream.twins", "object", "computed", "two named streams of one length, both in runs"),
    ("stream.packed", "object", "computed", "a run of a named stream or a snapshot stands in a packed container"),
    ("snap.names", "object", "read", "snapshots as NAME:SIZE"),
    ("snap.tables", "object", "computed", "run tables in the record, by their number, with the runs of each"),
)]


def facts_md():
    rows = ["# ReFS facts", "", "Generated by `tools/corpus/common/tally.py facts-md --fs refs` from `VOCABULARY` in `tools/corpus/common/tally_refs.py`; do not edit by hand.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    return "\n".join(rows + [f"| `{n}` | {scope} | {src} | {meaning.replace('|', ',')} |" for n, scope, src, meaning in VOCABULARY]) + "\n"


def load(name):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
        sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


def vsum(b, n):
    s = 0
    for i, x in enumerate(b[:n]):
        if i >= 3 and i not in (0x16, 0x17):
            s = ((s >> 1 | s << 15) & 0xFFFF) + x & 0xFFFF
    return s


def text(b):
    return b.decode("utf-16-le", "surrogatepass")


def shown(s):
    """A path for the tally: half a pair as U+FFFD, as the view has it."""
    return s.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


class Walk:
    def __init__(self, raw, v):
        self.raw, self.v, self.one = raw, v, isinstance(v, raw.V1)
        self.pages, self.wrong = {}, set()

    def tree(self, ref, real=None):
        """rows of a tree; (rows, levels, pages, lost, wrong)"""
        v, raw = self.v, self.raw
        if self.one:
            pages = []
            rows = list(v.walk(ref, pages))
            return rows, max((n.level for _, n in pages), default=0) + 1, [(b, None, n) for b, n in pages], 0, 0
        before, pages = len(v.bad_pages), []
        rows = list(v.walk(ref, real, pages))
        lost, wrong = len(v.bad_pages) - before, 0
        for r, re, n, _ in pages:
            k = tuple(r[0])
            if k not in self.pages:
                self.pages[k] = raw.DIGEST[r[1]](bytes(n.buf)) == r[2] if r[1] in raw.DIGEST else True
            wrong += not self.pages[k]
        return rows, max((n.level for _, _, n, _ in pages), default=0) + 1, [(r, re, n) for r, re, n, _ in pages], lost, wrong

    def no_list(self, number):
        if not hasattr(self, "sd"):
            self.sd = {bytes(x.key[8:16]): bytes(x.value) for x in self.v.rows(0x530) if not self.raw.u32(x.key, 4)} if 0x530 in self.v.objects else {}
        b = self.sd.get(struct.pack("<II", number >> 32, number & 0xFFFFFFFF))
        return b is not None and not self.raw.u32(b, 12 + 16)

    def folder(self, oid):
        v = self.v
        return self.tree(self.raw.u64(v.objects[oid], 0) if self.one else v.objref(v.objects[oid]))


def volume(raw, v, disk, log):
    u16, u32, u64 = raw.u16, raw.u32, raw.u64
    b, one = v.boot, isinstance(v, raw.V1)
    n = u16(b, 0x14)
    f = {"vol.major": b[0x28], "boot.name": b[3:11].rstrip(b"\0").decode("latin-1"), "boot.version": f"{b[0x28]}.{b[0x29]}", "boot.sector_size": v.sec,
         "boot.cluster_size": v.cl, "boot.sectors": u64(b, 0x18), "boot.sum_wrong": vsum(b, n) != u16(b, 0x16)}
    if "boot" in v.lost:
        f["boot.lost"] = True
    v.f.seek(0)
    first = v.f.read(512)
    v.f.seek(v.size - v.sec)
    f["boot.copy_differs"] = first != v.f.read(512)
    if v.length < v.size:
        f["vol.image_short"] = True
    if one:
        f.update({"checkpoint.clocks": [u64(c, 0x40) for c in v.cks], "checkpoint.roots": len(v.roots), "table.object_rows": len(v.objects),
                  "checkpoint.other_trees": sum(u64(c, u32(c, 0x5C + 4 * i)) != r for c in v.cks for i, r in enumerate(v.roots))})
        return f
    f["boot.container_size"] = u64(b, 0x40)
    f["super.copies"] = sum(x[:4] == b"SUPB" for x in v.supers[1:])
    if "superblock" in v.lost:
        f["super.lost"] = True

    def own(c, at, ln):
        o, l = u32(c, at), u32(c, ln)
        t, d = c[o + 0x22], c[o + 0x20 + c[o + 0x23]:][:u32(c, o + 0x24)]
        return raw.DIGEST[t](c[:o] + bytes(l) + c[o + l:]) == d
    f["super.digest_wrong"] = not own(v.sb, 0x78, 0x7C)
    good = [c if c[:4] == b"CHKP" else None for c in v.cks]
    f["checkpoint.clocks"] = [c and u64(c, 0x60) for c in good]
    f["checkpoint.digest_wrong"] = any(c and not own(c, 0x58, 0x5C) for c in good)
    if None in good:
        f["checkpoint.newest_lost"] = True
    f["checkpoint.roots"] = len(v.roots)
    f["checkpoint.log_number"] = u64(v.ck, 0x70)
    f["checkpoint.other_trees"] = sum(x != y for c in good if c for x, y in zip(v.rootlist(c), v.roots))
    lost = [x for x in v.lost if x in ("containers", "objects")]
    if lost:
        f["table.lost"] = lost
    f["page.digest"] = DIGESTS.get(v.roots[0][1], str(v.roots[0][1]))
    f["page.reference_size"] = 0x28 + len(v.roots[0][2])
    f["table.object_rows"] = len(v.objects)
    root = v.node(v.object_root)
    f["table.last_key_empty"] = bool(root.level and not root.rows[-1].key)
    rows = [x[2] for x in v.map.values()]
    f["container.count"], f["container.row_size"] = len(rows), sorted({len(x) for x in rows})
    f["container.clusters"] = u32(rows[0], 0x18)
    f["container.moved"] = sum(x[0] != k * x[1] for k, x in v.map.items())
    packed = [x for x in rows if u32(x, 0x14) & 10]
    if packed:
        f["container.ranges"] = max(u32(x, 0x4C) for x in packed)
        f["container.packed"], f["container.formats"] = len(packed), sorted({u32(x, 0x30) for x in packed})
    if any(bytes(x.key[:2]) == b"\x10\x05" and not x.value for x in v.rows(0x500)) if 0x500 in v.objects else False:
        f["vol.no_label"] = True
    sd = {}
    for x in v.rows(0x530) if 0x530 in v.objects else ():
        k = bytes(x.key[8:16])
        sd[k] = sd.get(k, 0) + 1
    f["table.security_rows"] = max(sd.values(), default=0)
    data = sorted((x for x in log if x["type"] == 2), key=lambda x: x["lsn"])
    wait = [x for x in data if x["lsn"] >= u64(v.ck, 0x70)]
    f["log.records"], f["log.waiting"] = len(data), len(wait)
    f["log.control"] = sorted(x["at"] // v.cl for x in log if x["type"] == 1)
    if data:
        last = data[-1]; f["log.round"] = last["lsn"] >> 32
        if any(x["at"] == last["at"] + 4096 * max(1, x0) and x["lsn"] >> 32 < last["lsn"] >> 32 for x0 in [last["blocks4k"]] for x in data):
            f["log.old_behind"] = True
    if wait:
        if any(b["mark"] != wait[0]["mark"] for b in wait):
            own = [x for x in wait if x["mark"] == wait[0]["mark"]][-1]
            if any(b["mark"] != own["mark"] and b["prev"] == own["lsn"] and b["at"] == own["at"] + 4096 * max(1, own["blocks4k"]) for b in wait):
                f["log.other_volume_behind"] = True
            wait = [x for x in wait if x["mark"] == wait[0]["mark"]]
            f["log.waiting"] = len(wait)
        kinds, partial, none = set(), 0, 0
        for x in wait:
            for i, t in enumerate(x["ops"]):
                for j, (op, parts, values) in enumerate(t):
                    kinds.add(op)
                    partial += op == 3 and values > 2
                    none += not i and not j and not parts and not x["tx"][0][0][1] & 1
        f["log.kinds"] = [hex(k) for k in sorted(kinds)]
        if partial:
            f["log.partial_rows"] = partial
        if none:
            f["log.no_table"] = none
        f["log.first_has_none_before"] = not wait[0]["prev"] and data[0]["lsn"] < wait[0]["lsn"]
        f["log.transactions"] = max(len(x["tx"]) for x in wait)
        f["log.blocks"] = max(x["blocks4k"] for x in wait)
        f["log.parts"] = sum(any(t and (not t[0][1] & 1 or not t[-1][1] & 2) for t in x["tx"]) for x in wait)
        f["log.round_in_waiting"] = any(a["at"] > c["at"] for a, c in zip(wait, wait[1:]))
    return f


def runs(raw, w, a, o, pre="data."):
    """facts of a run table `a` (the value of its row)"""
    u16, u32, u64, v = raw.u16, raw.u32, raw.u64, w.v
    n = raw.Node(a, 0)
    before = len(v.bad_pages)
    l = []
    for r in v.embedded(a):
        l.append((u64(r.value, 12), u32(r.value, 20), u64(r.value, 0), u16(r.value, 8), bytes(r.value[24:])))
    if u32(a, 8) & 2:
        o[pre + "unenforced"] = True
    for key, want in (("hole_row", lambda x: x[3] & 0x20), ("digest_zeroed", lambda x: x[3] & 0x80 and not x[3] & 0x10)):
        if n_ := sum(bool(want(x)) for x in l):
            o[pre + key] = n_
    if not n.level and [e & 0xFFFF for e in n.index] != sorted(e & 0xFFFF for e in n.index):
        o[pre + "row_order"] = True
    size = u64(a, 0x38)
    o[pre + "size"], o[pre + "allocated"], o[pre + "valid"] = size, u64(a, 0x30), u64(a, 0x40)
    o[pre + "runs"], o[pre + "map_levels"] = len(l), n.level + 1
    if len(v.bad_pages) > before:
        o[pre + "map_lost"] = True
    un = sum(not x[3] & 0x10 for x in l)
    if un:
        o[pre + "unwritten"] = un
    need = -(-size // v.cl) - sum(min(x[0] + x[1], -(-size // v.cl)) - x[0] for x in l if x[0] * v.cl < size)
    if need > 0:
        o[pre + "hole"] = need
    if any(x[0] * v.cl >= 1 << 32 for x in l):
        o[pre + "above_4g"] = True
    digests = [(x, len(x[4]) // x[1]) for x in l if len(x[4]) >= 4 * x[1] and x[3] & 0x80]
    if digests:
        per = digests[0][1]
        kind, unit = (1, v.cl) if per == 4 else (2, 16384) if v.cl > 16384 and v.roots[0][1] == 2 else (4, v.cl)
        w_ = {1: 4, 2: 8, 4: 32}[kind]
        o[pre + "digest"] = f"{DIGESTS[kind]}:{per // w_}"
        spare = sum(len(x[4]) > x[1] * per for x, _ in digests if v.roots[0][1] != 4)
        if spare:
            o[pre + "digest_spare"] = spare
        for x, _ in digests:
            if not x[3] & 0x10:
                continue
            blob = b"".join(v.at(v.real(x[2] + i) * v.cl, v.cl) for i in range(x[1]))
            if any(raw.DIGEST[kind](blob[i * unit:(i + 1) * unit]) != x[4][i * w_:(i + 1) * w_] for i in range(len(blob) // unit)):
                o[pre + "digest_wrong"] = True
    if v.map:
        bits = next(iter(v.map.values()))[1].bit_length()
        if any(u32(v.map[x[2] >> bits][2], 0x14) & 10 for x in l if x[2] >> bits in v.map):
            o[pre + "packed"] = True
    return o[pre + "size"]


def record(raw, w, value, o):
    u16, u32, u64, v = raw.u16, raw.u32, raw.u64, w.v
    s = value[0x28:]
    o["file.attributes"], o["file.times"] = hex(u32(s, 0x20)), [u64(s, 8 * i) for i in range(4)]
    kinds, streams, flags, pieces, snaps, tables = [], [], set(), {}, [], {}
    if w.one:
        o["data.size"], o["data.allocated"], o["file.number"], o["file.home"] = u64(s, 0x40), u64(s, 0x48), u64(s, 0x30), u64(s, 0x28)
        for a in v.emb(value):
            t, nm = u16(a.key, 8) or u16(a.key, 10), text(a.key[12:]).strip("\0") if len(a.key) > 12 else ""
            kinds.append(f"{t:#x}{':' + nm if nm else ''}")
            if t == 0x80 and len(a.value) > 0x90:
                o["data.map_levels"] = raw.Node(a.value, 0).level + 1
                l = [(u64(x.value, 0), u32(x.value, 0x14)) for x in v.emb(a.value)]
                o["data.runs"], o["data.valid"] = len(l), u64(a.value, 0x44)
            if t == 0xB0:
                pieces[nm] = pieces.get(nm, 0) + 1
                if pieces[nm] == 1:
                    streams.append(f"{nm}:{u64(a.value, 0x20) if len(a.value) > 0x20 else 0}")
                    if len(a.value) > 0x30 and u64(a.value, 0x28) < u64(a.value, 0x20):
                        o["stream.unwritten"] = o.get("stream.unwritten", 0) + 1
    else:
        o["file.security"], o["file.links"], o["file.number"] = u64(s, 0x28), u32(s, 0x70), u64(s, 0x58)
        o["data.size"], o["data.allocated"] = u64(s, 0x30), u64(s, 0x38)
        for a in v.embedded(value):
            k, t = a.key, u16(a.key, 12)
            if u32(k, 8) == 3:                          # a run table that belongs to a named stream
                kinds.append("runs-of-stream")
                if len(a.value) >= 0xB0 and u32(a.value, 0) == 0x88:
                    t2 = {}
                    runs(raw, w, a.value, t2)
                    for key, yes in (("unwritten", t2.get("data.unwritten")), ("hole", t2.get("data.hole")), ("packed", t2.get("data.packed"))):
                        if yes:
                            o["stream." + key] = o.get("stream." + key, 0) + 1
                continue
            if u32(k, 8) not in (0x80000001, 0x80000002):
                kinds.append("?" + k[8:16].hex())
                continue
            if t == 0x80 and len(k) >= 40:
                num = u64(k, 0x10)
                if len(a.value) >= 0xB0 and u32(a.value, 0) == 0x88:
                    t2 = {}
                    runs(raw, w, a.value, t2)
                    tables[num] = t2
                    kinds.append("0x80:runs")
                continue
            nm = text(k[16:]) if t == 0xB0 else ""
            kinds.append(f"{t:#x}")
            if t == 0x80:
                o["data.inline"] = True
                if len(a.value) > 0x14 and u32(a.value, 0x10) & 1:
                    o["data.unenforced"] = True
            elif t == 0xE0:
                o["file.ea_rows"] = o.get("file.ea_rows", 0) + 1
            elif t == 0xD0:
                o["file.ea_size"] = u32(a.value, 0x10)
            elif t == 0xC0 and (o.__setitem__("file.reparse_rows", o.get("file.reparse_rows", 0) + 1) or u32(k, 4)):
                continue
            elif t == 0xC0:
                o["file.reparse"] = hex(u32(a.value, 12))
                if u32(a.value, 12) == 0xA000000C:
                    o["file.reparse_relative"] = bool(u32(a.value, 12 + 16) & 1)
            elif t == 0xB0:
                fl = u32(a.value, 0)
                flags.add(hex(fl))
                size = u64(a.value, 0x20)
                if fl & 0x0C000000:
                    snaps.append(f"{nm}:{size}")
                else:
                    streams.append(f"{nm}:{size}:{'runs' if fl & 0x10000000 else 'inline'}")
        if tables:
            main = next((k for k, x in sorted(tables.items()) if x["data.size"] == o["data.size"] and k == min(tables)), min(tables))
            o.update({k: x for k, x in tables[main].items()})
            if any(x.get("data.packed") for k, x in tables.items() if k != main):
                o["stream.packed"] = o.get("stream.packed", 0) + 1
            if snaps:
                o["snap.tables"] = [f"{k:#x}:{x['data.runs']}" for k, x in sorted(tables.items())]
    o["file.rows"] = sorted(set(kinds))
    for k, x in (("stream.names", streams), ("snap.names", snaps), ("stream.flags", sorted(flags))):
        if x:
            o[k] = x
    long = {tuple(x.rsplit(":", 2)[:2]) for x in streams if x.endswith(":runs")}
    if len(long) > len({n for _, n in long}):
        o["stream.twins"] = True
    if not w.one and w.no_list(o["file.security"]):
        o["file.no_access_list"] = True
    if pieces:
        o["stream.pieces"] = max(pieces.values())


def gone(raw, pages, live):
    """(names that are no more, live names once more) in the row areas of a folder's leaf pages: name rows that the key index of the page does not name"""
    old, again = set(), set()
    for _, _, n in pages:
        if n.level:
            continue
        b, at, named = bytes(n.buf), n.ro[0], {e & 0xFFFF for e in n.index}
        while at + 16 <= n.ro[1]:
            r = n.h + at
            size, key = raw.u32(b, r), b[r + raw.u16(b, r + 4):][:raw.u16(b, r + 6)]
            if size < 16:
                break
            if at not in named and key[:2] == b"\x30\x00":
                (again if key in live else old).add(key)
            at += size
    return len(old), len(again)


def facts(disk):
    raw, log = load("rawrefs"), load("rawlog")
    disk = str(disk)
    try:
        v = raw.opened(disk)
        vol = volume(raw, v, disk, [] if isinstance(v, raw.V1) else log.scan(disk))
    except (raw.Lost, *READ_ERRORS) as e:
        return {"volume": {"refs:vol.stopped": f"{type(e).__name__}: {e}"}, "objects": [], "errors": [f"rawrefs: {type(e).__name__}: {e}"]}
    w, errors, objects, seen = Walk(raw, v), [], [], set()
    u16, u32, u64, one = raw.u16, raw.u32, raw.u64, w.one
    wrong = lost = 0
    if not one:
        levels = []
        for i, r in enumerate(v.roots):
            _, l, _, a, c = w.tree(r, i in (7, 8, 12))
            lost, wrong = lost + a, wrong + c
            levels.append(f"{raw.ROOTS[i]}:{l}")
        vol["table.levels"] = levels
        for k in v.objects:
            if k < 0x600:
                _, _, _, a, c = w.folder(k)
                lost, wrong = lost + a, wrong + c
    away = []
    homes, todo, count = {}, [(0x600, "/", "/")], 0

    def table(oid):
        if oid not in homes:
            homes[oid] = w.folder(oid)
        return homes[oid]

    def add(path, o):
        p = shown(path)
        while p in seen:
            p += "<2>"
        seen.add(p)
        objects.append({"path": p, **{"refs:" + k: x for k, x in o.items()}})
    while todo:
        oid, path, _ = todo.pop(0)
        o = {"dir.number": oid}
        try:
            rows, o["dir.levels"], pages, a, c = table(oid)
        except READ_ERRORS as e:
            errors.append(f"folder {oid:#x}: {type(e).__name__}: {e}")
            add(path, o)
            continue
        names = [r for r in rows if u16(r.key, 0) == 0x30]
        o["dir.pages"], o["dir.names"], o["dir.kinds"] = len(pages), len(names), sorted({hex(u16(r.key, 0)) for r in rows})
        for key, x in zip(("dir.gone", "dir.again"), gone(raw, pages, {bytes(r.key) for r in rows})):
            if x:
                o[key] = x
        if a:
            o["dir.page_lost"], lost = True, lost + a
        if c:
            o["dir.digest_wrong"] = True
        nodes = [x[2] for x in pages]
        leaves = [x for x in nodes if not x.level]
        if len(nodes) > 1 and not one:
            said = u64(nodes[0].buf, 0x70)
            if said != len(rows):
                o["dir.counted"] = said
            if empty := sum(not x.rows for x in leaves):
                o["dir.empty_leaves"] = empty
            inner = [r.key for x in nodes if x.level for r in x.rows if len(r.key) > 1]
            o["dir.separators"] = sorted({hex(u16(k, 0)) for k in inner})
            firsts = {text(x.rows[0].key[4:]).lower(): text(x.rows[0].key[4:]) for x in leaves if x.rows and u16(x.rows[0].key, 0) == 0x30}
            keys = [text(k[4:]) for k in inner if u16(k, 0) == 0x30]
            if same := sum(firsts.get(k.lower(), k) != k for k in keys):
                o["dir.separator_case"] = same
        if one:
            own = [(u64(r.value, 0x28 + 0x28), u64(r.value, 0x28 + 0x30)) for r in names if u16(r.key, 2) != 2]
            if shared := len(own) - len({n_ for _, n_ in own}):
                o["dir.shared_numbers"] = shared
        low = [text(r.key[4:]).lower() for r in names]
        if len(set(low)) < len(low):
            o["dir.case_sensitive"] = True
        for r in rows:
            if u16(r.key, 0) == 0x10 and len(r.value) > 0xD0 and not one:
                try:
                    record(raw, w, r.value, o)
                except READ_ERRORS as e:
                    errors.append(f"record of folder {oid:#x}: {type(e).__name__}: {e}")
        for k in ("data.size", "data.allocated", "file.links", "file.number"):
            o.pop(k, None)
        children = []
        for r in names:
            nm = text(r.key[4:])
            short = u16(r.key, 2) == 2 if one else len(r.value) < 100
            folder = short if one else short and bool(u32(r.value, 0x40) & 0x10000000)
            child = path.rstrip("/") + "/" + nm
            e = {"name.length": len(nm.encode("utf-16-le", "surrogatepass")) // 2, "name.row": f"{'short' if short else 'record'}:{len(r.value)}"}
            if not nm.isascii():
                e["name.raw"] = nm.encode("utf-16-le", "surrogatepass").hex()
            if any(0xD800 <= ord(ch) < 0xE000 for ch in nm):
                e["name.half_pair"] = True
            if "/" in nm or "\\" in nm:
                e["name.separator"] = True
            if folder:
                if not one and len(r.value) == 84 and any(r.value[72:]):
                    e["dir.row_tail"] = True
                k = u64(r.value, 0 if one else 8)
                if k in v.objects:
                    todo.append((k, child, e))
                    children.append((child, e))
                continue
            count += 1
            if count > MOST_OBJECTS:
                continue
            try:
                value = r.value
                e["file.home"] = oid
                if short:
                    o["dir.short_files"] = o.get("dir.short_files", 0) + 1
                    number, home = u64(r.value, 0), u64(r.value, 8)
                    e["file.home"], e["file.away"] = home, home != oid
                    value = next(q.value for q in table(home)[0] if u16(q.key, 0) == 0x40 and u64(q.key, 8) == number and u64(q.key, 16) == home) if home in v.objects else None
                home = e["file.home"]
                record(raw, w, value, e)
                if one and e["file.home"] != home:
                    e["file.came"] = True
                if e.get("file.away"):
                    away.append((e["file.home"], shown(child)))
                e["file.home"] = home
            except READ_ERRORS as x:
                errors.append(f"{shown(child)}: {type(x).__name__}: {x}")
            add(child, e)
        o.update(next((n for p, n in NAMES.pop(path, {}).items() if p == path), {}))
        NAMES.update({p: {p: n} for p, n in children})
        add(path, o)
    NAMES.clear()
    reached, by = {o.get("refs:dir.number") for o in objects}, {o["path"]: o for o in objects}
    for home, p in away:
        if home not in reached and p in by:
            by[p]["refs:file.home_gone"] = True
    if not one:
        vol["page.count"] = len(w.pages)
        if wrong:
            vol["page.digest_wrong"] = True
        if lost:
            vol["page.lost"] = lost
    if count > MOST_OBJECTS:
        errors.append(f"{count - MOST_OBJECTS} files not walked")
    objects.sort(key=lambda o: o["path"])
    return {"volume": {k if k.startswith("refs:") else "refs:" + k: x for k, x in vol.items()}, "objects": objects, "errors": errors}


NAMES = {}      # facts of a folder's own name, until the folder itself is read
