"""The field edits of a case record, made on a small volume that mkudffs and the field editor write: what neighbour-rules.py tries the
rules on. A record gives its edits partly in words, so not every one can be read here: Cannot says which, and the caller lists it. The
volumes are models for the rules, no fixtures: a design still states its own steps."""
import contextlib
import io
import re
import struct
import subprocess
from pathlib import Path

import tally_udf as tu
import udfedit

SLOT = {"primaryVolDesc": 0, "logicalVolDesc": 1, "partitionDesc": 2, "unallocSpaceDesc": 3, "impUseVolDesc": 4, "terminatingDesc": 5}
BLOCKS = 4096                                                  # of the volume; the records' sector numbers are those of such an image
FIRST = 600                                                    # partition block of the first object made here
ATTRIBUTE = re.compile(r"(impUseExtAttr|appUseExtAttr|genericFormat|charSetInfo|altPerms|fileTimesExtAttr|infoTimesExtAttr|deviceSpec|timestamp of the file times)")


class Cannot(Exception):
    pass


def shut(ed):
    with contextlib.suppress(OSError):                         # a commit has closed it already
        ed.disk.close()


def run(img, name, *args):
    """One command of the field editor on the image"""
    ed = udfedit.Editor(str(img))
    try:
        getattr(ed, "do_" + name)(*args)
        with contextlib.redirect_stdout(io.StringIO()):
            ed.commit()
    except (udfedit.Missing, udfedit.Usage, tu.Unreadable, struct.error, KeyError, ValueError, IndexError) as x:
        raise Cannot(f"{name}: {x}")
    finally:
        shut(ed)


def format_volume(img, opts, env):
    bs = int(opts.get("--blocksize", "2048"))
    args = [f"{k}={v}" if v != "true" else k for k, v in sorted(opts.items(), key=lambda x: x[0] != "--media-type") if k.startswith("--")]
    if opts.get("--media-type") in ("cdr", "dvdr", "bdr"):
        args.append(f"--minblocks={BLOCKS}")
    with open(img, "wb") as f:
        f.truncate(BLOCKS * bs)
    r = subprocess.run(["mkudffs", "--utf8", *args, str(img)], capture_output=True, text=True, env=env)
    if r.returncode:
        raise Cannot("mkudffs " + " ".join(args) + ": " + r.stderr.strip()[:200])


def words(b):
    return " ".join(str(e.get("structure")) + " " + str(e.get("field")) for e in b["edits"])


def subject_name(b):
    m = re.search(r"of name (?:U\+0100 x (\d+)(?: \+ (\.[a-z.]+))?|([a-z]+\d?)) ?(?:in|\))", words(b))
    if m and m[1]:
        return "hex:10" + "0100" * int(m[1]) + "".join(f"{ord(c):04x}" for c in m[2] or "")
    if "of name N in" in words(b):
        return "8:" + "A" * 254
    return "8:" + (m[3] if m and m[3] not in ("the",) else "subject")


def make_subjects(img, cases, form):
    """A directory of its own for each case with one object in it, of the kind its edits speak of: {id: (directory, object)}. form: fe or
    efe."""
    at = [FIRST]
    out = {}
    root = udfedit.Editor(str(img))
    parent = tu.get(root.v.fsd["data"], "fsd", "root")[1]
    root.disk.close()
    common = ["icb.strategy=4", "icb.max_entries=1", "links=1", "permissions=0x1484"]
    stamp = "hex:0010ea070c15000000000000"
    common += [f"{t}={stamp}" for t in ("atime", "mtime", "ctime") + (("btime",) if form == "efe" else ())]

    def take(n):
        at[0] += n
        return at[0] - n

    def entry(kind, flags, *more):
        b = take(1)
        run(img, "make", f"lb:0:{b}", form, "both", [*common, f"icb.file_type={kind}", f"icb.flags={flags}", f"unique_id={b}", *more])
        return b

    def directory(where, above, name):
        b = entry(4, 3)
        run(img, "fid_add", where, -1, "8:" + name, f"{b}:0", ["characteristics=2"])
        path = where.rstrip("/") + "/" + name
        run(img, "fid_add", path, 0, "", f"{above}:0", ["characteristics=10"])
        return b, path

    for n, (cid, b, rule) in enumerate(cases):
        if n % 25 == 0:
            gb, group = directory("/", parent, f"g{n // 25}")
        db, path = directory(group, gb, f"c{n}")
        text, name = words(b), subject_name(b)
        if re.search(r"/dev0|character device|deviceSpec attribute", text):
            f = entry(7, 3)
        elif "SYMLINK" in cid or "/link" in text:
            f = entry(12, 3)
        elif re.search(r"\bdir1\b", text):
            f = entry(4, 3)
        else:
            f = entry(5, 0)
        run(img, "fid_add", path, -1, name, f"{f}:0", ["characteristics=2"] if "dir1" in text else [])
        with contextlib.closing(udfedit.Editor(str(img)).disk) as d:
            v = tu.Volume(d)
            fid = v.fids(v.icb(db, 0))[-1]
            obj = path + "/" + tu.file_name(fid["name"])[0].decode("utf-8", "surrogateescape")
        if re.search(r"/dev0|character device|deviceSpec attribute", text):
            run(img, "ea", obj, "both", None, None, 0, ["12:" + struct.pack("<III", 32, 1, 3).hex() + ("00" + b"*Linux UDFFS".hex()).ljust(64, "0")])
        elif "SYMLINK" in cid or "/link" in text:
            parts = [(5, b"\x08abc"), (5, b"\x08def")]
            parts = [(4, b""), (3, b""), *parts] if re.search(r"VAL-SYMLINK-00[23]", str(b.get("base"))) else parts
            data = b"".join(struct.pack("<BBH", t, len(x), 0) + x for t, x in parts)
            run(img, "set", "path:" + obj, "none", ["@%d=%s" % ({"fe": 176, "efe": 216}[form], data.hex()), f"size={len(data)}", f"ad_length={len(data)}"]
                + ([f"object_size={len(data)}"] if form == "efe" else []))
            run(img, "set", "path:" + obj, "both", [f"tag.crc_length={(160 if form == 'fe' else 200) + len(data)}"])
        elif "dir1" not in text and not re.search(r"in-ICB (?:bytes|file|data)|UDF-VAL-EXTENT-004\b", text + str(b.get("base"))):
            run(img, "ads", obj, "both", "long" if "long_ad" in text else "short", 6144, [f"0:6144:{take(3)}"])
            run(img, "set", "path:" + obj, "both", ["blocks=3"])
        elif "dir1" not in text:
            run(img, "set", "path:" + obj, "none", ["@%d=68656c6c6f" % {"fe": 176, "efe": 216}[form], "size=5", "ad_length=5", "icb.flags=3"]
                + (["object_size=5"] if form == "efe" else []))
            run(img, "set", "path:" + obj, "both", [f"tag.crc_length={165 if form == 'fe' else 205}"])
        out[cid] = (path, obj)
    run(img, "space", f"0:{FIRST}:{at[0] - FIRST}", True)
    with contextlib.closing(tu.Disk(str(img))):
        kinds = [o.get("udf:inode.type") for o in listed(tu.facts(str(img)))]
    run(img, "set", "lvid", "both", [f"unique_id={at[0] + 1}", f"iu.files={sum(k not in ('dir', None) for k in kinds)}", f"iu.dirs={kinds.count('dir')}"])
    return out


def value(e, old, bs):
    """The bytes of an edit's value"""
    t, n = str(e.get("value")).strip(), len(old)
    now = int.from_bytes(old, "little")
    whole = 1 << 8 * n

    def le(x):
        return (x % whole).to_bytes(n, "little")
    m = re.match(r"(?:u8|le(?:8|16|32|64))\s*[:=]?\s*(.*)$", t, re.S)
    body = (m[1] if m else t).strip()
    if n <= 8:
        x = re.match(r"\(?=?\s*(0x[0-9A-Fa-f]+|\d+)\)?(?=\s*(?:$|[(,;]|or\b|in\b|smaller))", body)
        if x and not (not m and re.fullmatch(r"[0-9A-Fa-f]{%d}" % (2 * n), x[1])):
            return le(int(x[1], 0))
        x = re.search(r"\bblocksize \d+ gives (\d+)", body)
        if x:
            return le(int(x[1]))
        x = re.search(r"\|\s*(0x[0-9A-Fa-f]+|\d+)", body)
        if x:
            return le((now & ~7 if "~7" in body or "~0x0007" in body else now) | int(x[1], 0))
        if re.match(r"0x[0-9A-Fa-f]+ \| \(", body):
            return le(now | int(body.split(" ")[0], 16))
        x = re.match(r"\(?=? ?(?:the )?(?:base |stored )?\w* ?(?:value)? ?(\+|plus|minus|-) ?(\d+)\b", body)
        if x and "R + 1" not in body:
            return le(now + int(x[2]) * (1 if x[1] in ("+", "plus") else -1))
        if re.match(r"=? ?(?:B\b|block ?size)(?! -)", body):
            return le(bs)
    x = re.search(r"(?:^|flags 00, ident )text '([^']+)'", t)
    if x:
        after = re.search(r"suffix bytes ((?:[0-9A-Fa-f]{2} ?){8})", t)
        return (b"\0" + x[1].encode().ljust(23, b"\0") + bytes.fromhex(after[1] if after else "00" * 8) if n == 32 else x[1].encode().ljust(n, b"\0"))
    x = re.match(r"d-string: byte 0 = 0x08, then ASCII (\w+)", t)
    if x:
        return (b"\x08" + x[1].encode()).ljust(n - 1, b"\0") + bytes([len(x[1]) + 1])
    if n == 4 and re.search(r"\b(?:free|last) block\b|^F \(le32\)|^le32 [BF]\b", t):
        return le(BLOCKS - 600)                                # a free block of the partition
    x = re.match(r"(\d+) as le32|freeSpaceTable\[0\] - (\d)", t)
    if x:
        return le(int(x[1]) if x[1] else now - int(x[2]))
    x = re.match(r"(?:hex:? ?)?((?:[0-9A-Fa-f]{2} ?)+)(?: x (\d+))?(?=$|[^0-9A-Za-z])", t)
    if x and (t.startswith("hex") or not re.match(r"\d+ bytes", t)):
        b = bytes.fromhex(x[1].replace(" ", "")) * int(x[2] or 1)
        if "fill" in t and len(b) < n:
            b = (b * n)[:n]
        return b
    x = re.search(r"(?:fill|repeated|bytes)(?: of)? (?:0x)?([0-9A-Fa-f]{2})\b", t) or re.match(r"0x([0-9A-Fa-f]{2}) repeated", t)
    if x:
        return bytes([int(x[1], 16)]) * n
    x = re.search(r"bytes 1-\d+ = '([^']+)'", t)
    if x:
        return (b"\x08" + x[1].encode()).ljust(n - 1, b"\0") + bytes([len(x[1]) + 1])
    x = re.match(r"ASCII '?([+*]?\w+)|'([^']+)' in ASCII", t)
    if x:
        return (x[1] or x[2]).encode().ljust(n, b"\0") if "zero" in t else (x[1] or x[2]).encode()
    if re.match(r"all zero|128 zero|zeros", t):
        return bytes(n)
    raise Cannot(f"value {t[:60]!r}")


def listed(facts):
    """The objects of a volume's facts, each with its path"""
    o = facts["objects"]
    return o if isinstance(o, list) else [dict(x, path=q) for q, x in o.items()]


class Case:
    """The edits of one case, made on a copy of the prepared volume"""

    def __init__(self, img, b, subject):
        self.img, self.b, self.subject = img, b, subject

    def vds(self, ed, word, s):
        """[(sector, sector it is a copy of or None)] of a descriptor in a sequence"""
        v = ed.v
        start = {w: v.sequences[w]["seq"][0]["block"] for w in ("main", "reserve")}
        m = re.search(r"copy at block (\d+)", s)
        if m:
            return [(int(m[1]), start["main"] + SLOT[word])]
        which = ["main", "reserve"] if "same edit in the reserve" in s or "both" in s else ["reserve"] if "reserve" in s and "main" not in s else ["main"]
        p = re.search(r"at position (\d+)", s)
        slot = int(p[1]) if p else SLOT.get(word)
        if slot is None:
            raise Cannot(f"place {s[:60]!r}")
        return [(start[w] + slot, start[w] + SLOT[word] if word in SLOT and SLOT[word] != slot else None) for w in which]

    def place(self, ed, e):
        """[(byte of the structure, byte of the descriptor whose tag covers it or None, bytes to copy there first or None)]"""
        s, bs, v = str(e.get("structure")), ed.v.bs, ed.v
        word = s.split(" ")[0].rstrip(",")
        last = v.disk.size // bs - 1
        if word == "anchorVolDescPtr":
            m = re.search(r"sector (N-256|N-1|\d+)", s)
            if not m:
                raise Cannot(f"place {s[:60]!r}")
            n = {"N-256": last - 256, "N-1": last}.get(m[1]) or int(m[1])
            return [(n * bs, n * bs, 256 * bs if "copy at" in s else None)]
        if re.match(r"(?:NSRDesc|\w*ExtendedAreaDesc|volStructDesc)$", word):
            m = re.search(r"sector (\d+)", s)
            k = int(m[1]) - 16 if m else 1 if word == "NSRDesc" else None
            if k is None:
                raise Cannot(f"place {s[:60]!r}")
            return [(32768 + 2048 * k, None, None)]
        if word.startswith("logicalVolIntegrityDesc") or "integrity descriptor" in s or "LVID" in s:
            lv = ed.places("lvid")[0][0]
            m = re.search(r"at LVID block (?:X ?)?\+ ?(\d)", s)
            at = lv + int(m[1]) * bs if m else lv
            if m and "terminating" in s:
                raise Cannot(f"place {s[:60]!r}")
            return [(at + (88 if word.endswith("ImpUse") else 0), at, lv if m else None)]
        if word == "fileSetDesc" and "copy" not in s:
            at = ed.places("fsd")[0][0]
            return [(at, at, None)]
        if word == "spaceBitmapDesc" or "space bitmap descriptor" in s:
            at = ed.places("space:unalloc_bitmap")[0][0]
            return [(at, at, None)]
        if word.startswith("sparing"):
            m = re.search(r"sparing table (\d)", s)
            at = ed.places(f"sparing:{m[1] if m else 0}")[0][0]
            k = re.match(r"sparingEntry (\d+)", s)
            return [(at + (56 + 8 * int(k[1]) if k else 0), at, None)]
        if word in ("genericPartitionMap1", "sparablePartitionMap"):
            return [(n * bs + 440, n * bs, None) for n, _ in self.vds(ed, "logicalVolDesc", re.sub(r"map \d", "", s))]
        if word in SLOT or "volume descriptor sequence" in s and "position" in s:
            return [(n * bs, n * bs, c and c * bs) for n, c in self.vds(ed, word, s)]
        return [self.object_place(ed, s, word, e)]

    def object_place(self, ed, s, word, e):
        if not self.subject or "copy" in s and "EFE copy" not in s or "stream" in s and "in-ICB" not in s:
            raise Cannot(f"place {s[:60]!r}")
        path, obj = self.subject
        v, bs = ed.v, ed.v.bs
        on_dir = re.search(r"path /(?=[ ,)]|$)|root directory EFE|directory /(?=[ ,)]|$)", s) is not None
        if re.match(r"fileIdent", word):
            d = ed.entry(path)
            f = v.fids(d)[0 if "parent" in s else 1]
            at = v.physical(d["block"], d["part"]) * bs + d["ads_at"]
            for x in v.fids(d):
                if x["raw"] == f["raw"]:
                    break
                at += len(x["raw"])
            return at + (38 + tu.get(f["raw"], "fid", "impl_length") if word == "fileIdent" or str(e.get("field")).startswith("fileIdent ") or e.get("field") == "fileIdent" else 0), at, None
        x = ed.entry(path if on_dir else obj)
        at = v.physical(x["block"], x["part"]) * bs
        if re.match(r"(?:extended)?[fF]ileEntry$|sector$", word):
            return at, at, None
        if word == "indirectEntry":
            return at + bs, at + bs, None
        if word == "extendedAttrHeaderDesc":
            return at + x["fixed"], at + x["fixed"], None
        m = re.search(r"EA(?:-space)? offset (\d+)", s)
        if ATTRIBUTE.match(s) and re.search(r"FE offset (\d+)\)", s):
            return at + int(re.search(r"FE offset (\d+)\)", s)[1]), at, None
        if ATTRIBUTE.match(s) and "offset counted from byte 48" in str(e.get("field")):
            return at + x["fixed"] + 72, at, None
        if ATTRIBUTE.match(s):
            return at + x["fixed"] + (int(m[1]) if m else 24), at, None
        if s.startswith("extended attributes"):
            return at + x["fixed"], at, None
        m = re.search(r"(?:the (\d+)-th|(?:long|short|ext)_ad (\d+))", s)
        if re.match(r"allocation descriptors|(?:short|long|ext)_ad", s):
            return at + x["ads_at"] + int((m[1] or m[2]) if m else 0) * udfedit.STEP.get(x["form"], 0), at, None
        m = re.search(r"path ?[cC]omponent (\d+)", s)
        if m:
            data, p = v.content(x), 0
            for _ in range(int(m[1])):
                p += 4 + data[p + 1]
            return at + x["ads_at"] + p, at, None
        raise Cannot(f"place {s[:60]!r}")

    def make_room(self):
        """An edit that gives the attribute space another length moves what lies behind it"""
        for e in self.b["edits"]:
            if re.match(r"lengthExtendedAttr|L_EA", str(e.get("field"))) and "copy" not in e["structure"]:
                where = self.subject[0] if re.search(r"path /(?=[ ,)]|$)", e["structure"]) else self.subject[1]
                ed = udfedit.Editor(str(self.img))
                x = ed.entry(where)
                bs, had = ed.v.bs, bytes(x["ea"])
                ed.disk.close()
                n = bs - x["fixed"] if "blocksize" in str(e["value"]) else int.from_bytes(value(e, bytes(4), bs), "little")
                if "blocksize" in str(e["value"]):
                    run(self.img, "ads", where, "both", "short", 0, [])
                keep = had[24:min(len(had), n)]
                run(self.img, "ea", where, "both", n, n, n - 24 - len(keep), ["raw:" + keep.hex()] if keep else ["header"])
                return True
        return False

    def make(self):
        room = self.make_room() if self.subject else False
        ed = udfedit.Editor(str(self.img))
        try:
            late, sealed, copies = [], {}, set()
            for e in self.b["edits"]:
                field, text = str(e.get("field")), str(e.get("value"))
                if room and (re.match(r"lengthExtendedAttr|L_EA|.*\bmoved\b|in-ICB bytes|stream$|short_ad 0 copied", field)
                             or e["structure"].startswith("extendedAttrHeaderDesc") and not re.match(r"(?:imp|app)AttrLocation", field)
                             or e["structure"].startswith("extendedAttrHeaderDesc") and "=" in text or field == "EA header"):
                    continue
                for at, tag, copy in self.place(ed, e):
                    if copy is not None and at not in copies and tag not in copies:
                        ed.write(tag, ed_disk(ed, copy, ed.v.bs))
                        copies.add(tag)
                    if tag is not None:
                        sealed[tag] = None
                    if re.search(r"tagChecksum", field) and re.search(r"sum|recompute|computed", text):
                        continue
                    if not isinstance(e.get("offset"), int):
                        raise Cannot(f"no offset for {field[:40]}")
                    size = e.get("size") if isinstance(e.get("size"), int) else None
                    if field.startswith(("whole descriptor", "whole block")):
                        size = ed.v.bs
                    off = at + e["offset"]
                    if e["structure"].startswith("fileIdent") and re.match(r"fileIdent\b(?! compression| character)", field) and e["offset"] >= 38:
                        off = at + e["offset"] - 38
                    if re.search(r"tagLocation", field) and tag is not None:      # the record's number is that of its own image
                        ed.write(off, struct.pack("<I", tag // ed.v.bs))
                        if re.search(r"stored value", text):
                            ed.write(off, struct.pack("<I", tag // ed.v.bs + 77))
                        continue
                    if re.search(r"desc(?:riptor)?CRCLength", field) and re.match(r"(?:data|allocation|fileEntry|extendedFileEntry)", e["structure"]):
                        continue                                                  # counted anew below
                    m = re.search(r"(?:read from LVID offset|copied from offsets) (\d+)", text)
                    if m and tag is not None and "integrity" in e["structure"]:
                        ed.write(tag + 80, ed_disk(ed, tag + int(m[1]), size))
                        continue
                    m = re.match(r"le32 LVID block \+ (\d)", text)
                    if m:
                        ed.write(off, struct.pack("<I", tag // ed.v.bs + int(m[1])))
                        continue
                    m = re.search(r"value of (mainVolDescSeqExt\.ext\w+)", text)
                    new = ed.read(at + {"mainVolDescSeqExt.extLength": 16, "mainVolDescSeqExt.extLocation": 20}[m[1]], 4) if m else \
                        value(e, ed.read(off, size or 1), ed.v.bs)
                    if re.search(r"descCRC$", field):
                        late.append((off, new, tag))
                    else:
                        ed.write(off, new)
            for tag in sorted(sealed, reverse=True):                           # what lies inside an entry before the entry
                d = bytearray(ed.read(tag, ed.v.bs))
                name = tu.NAMES.get(tu.get(d, "td", "tag.ident"))
                if not any(d[:16]):
                    continue
                if name in ("fe", "efe"):
                    ed.crc_all(d, name)
                ed.write(tag, ed.retag(d, "both")[:16])
            for tag in {self.entry_of(ed, t) for t in sealed} - {None} - set(sealed):
                ed.write(tag, ed.retag(bytearray(ed.read(tag, ed.v.bs)), "both")[:16])
            for off, new, tag in late:
                ed.write(off, new)
                ed.write(tag, ed.retag(bytearray(ed.read(tag, ed.v.bs)), "checksum")[:16])
            with contextlib.redirect_stdout(io.StringIO()):
                ed.commit()
        except (udfedit.Missing, udfedit.Usage, tu.Unreadable, struct.error, KeyError, ValueError, IndexError, TypeError) as x:
            raise Cannot(f"{type(x).__name__}: {x}")
        finally:
            shut(ed)

    def entry_of(self, ed, at):
        """The block of the file entry a descriptor inside it lies in"""
        return at - at % ed.v.bs if at % ed.v.bs else None


def ed_disk(ed, at, n):
    return ed.disk.read(at, n)                                 # as the volume was before the edits


def patch(img, b, chain, subject):
    """{offset: byte} that the edits of the case (after those of its bases, `chain`) change on the prepared volume `img`"""
    before = Path(img).read_bytes()
    copy = Path(str(img) + ".case")
    copy.write_bytes(before)
    try:
        for x in [*chain, b]:
            Case(copy, x, subject).make()
        after = copy.read_bytes()
    finally:
        copy.unlink()
    out = {}
    for k in range(0, len(before), 4096):
        x, y = before[k:k + 4096], after[k:k + 4096]
        if x != y:
            out.update({k + i: y[i] for i in range(len(x)) if x[i] != y[i]})
    return out
