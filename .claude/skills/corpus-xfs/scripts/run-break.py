#!/usr/bin/env python3
"""Run edited XFS images through the pinned kernel and xfs_repair, and record what each does.

Usage (inside WSL, as root):
  nice -n 19 python3 run-break.py EXPERIMENTS.json OUTDIR --work /root/xfs-runs/NAME [--only ID,ID] [--keep] [--reuse]
  python3 run-break.py --ops IMAGE        list the records, ops and log items of the internal log with their byte offsets
Needs: /opt/corpus/vm/vm-run.sh with kernel 7.3-all, xfsprogs 7.3.0 under /opt/corpus/tools. Python standard library only.
Writes OUTDIR/<id>.txt, OUTDIR/base-<name>.txt and OUTDIR/summary.tsv; the images stay in --work and go unless --keep.
A base that cannot be made, or an edit that fails, drops only its own experiments: they are named at the end and the exit is 1.
--reuse takes the base images an earlier run left in --work (--keep, or a failed run) when OUTDIR/base-<name>.txt has the same base text.

EXPERIMENTS.json: {"bases": {NAME: {"mkfs": "-m crc=0", "size": "512m", "grow": "image size after mkfs", "steps": "shell, cwd = the mounted volume",
    "end": "none" (never mounted) | "umount" | "shutdown", "show": ["shell on the host, $IMG $X $SELF"]}},
  "experiments": [{"id", "base", "edits": [...], "crc": "recompute" | "stale" | "force", "mount": "rw", "after": "shell in the mounted volume",
    "repair_L": true, "view": true (tree, sizes, times, content, xattrs of base, edited and repaired image, as differences; each mounted with "mount"), "show": [host shell, edited image], "show_after": [the image after the mount], "show_repaired": [after -e]}]}
"base" may also be an inline object. In guest shells $X is the xfsprogs sbin folder, $L the loop device, $M the mount.
Edits, applied in order; each must change bytes or the run stops:
  {"db": ["agi 0", "write unlinked[0] 128"]}               xfs_db -x, one session (it recomputes metadata CRCs itself)
  {"ed": "I('/f').w(76, 4, 1)"}                            statements of ed.py (beside this script): structures by path or number, big-endian fields by
                                                           byte offset, CRCs recomputed; the edit form for the files in catalog/xfs/breaks/
  {"sh": "host shell on $IMG, for example xfs_repair before the mount"}; with "optional": true it may change nothing
  {"at": BYTE, "size": 4, "value": V, "order": "be"|"le"}  from the start of the image
  {"rec": R, "off": BYTE, "size", "value", "order"}        from the start of log record R: number, "first" (after mkfs's record 0),
                                                           "last" (last before the head), "last-1", ...
  {"rec": R, "data": BYTE, "size", "value", "order"}       in the unpacked record data (a cycle word goes to h_cycle_data)
  {"word": TEXT, "size": 4, "value": V}                    the saved cycle word of data block 64 or later, in the last record that has one whose
                                                           four bytes are part of TEXT: a word whose loss shows in a name or symlink target
  {"rec": R, "zero": BLOCKS | "record" | "to-head"}        zero the header block (or more), the record, or all from it to the head
R may also be "item:ATTRD": the last record that holds such an item.
  {"item": "BUF", "region": K, "off", "size", "value", "order"}   in region K (0 = the format structure) of a log item, in the unpacked data
    (host order fields need "order": "le"); with "op": true in the 12-byte op header before the region, with "hdr": true in the header of the record that holds it;
    "match": [[K, OFF, "<H", V], ...] picks the item, "nth": N the Nth match (default 0, -1 the last)
  {"item", "region", "resize": N}                          the region gets N bytes (zeros added, or cut): oh_len is set, the later ops move,
                                                           h_len and h_num_logops stay
  {"batch": [item edits]}                                  the items are found before the first of them is made (an oh_len edit moves the later ops)
  {"append": [[REGION, ...], ...]}                         a new record after the last one: START, transaction header, the items (each a list of
    regions), COMMIT; tail = the record that was last. REGION: ["<H", 0x1236, "<Q", "/f.ino", "s", "text", ...], struct codes and values
A base with "rt": SIZE gets a realtime device: mkfs has $RT for -r rtdev=$RT, the guest has $R, so "mount": "rw,rtdev=$R".
  The same device serves as an external log: "mkfs": "-l logdev=$RT,size=SIZE", "mount": "rw,logdev=$R"; the record edits and --ops then do not see the log.
The environment variable HANG is the number of seconds before a job counts as hung (default 60).
V is a number, "+N"/"-N"/"^N"/"<N" (shift left) on the old value, "/path.ino|gen|size|off|fsb|len" (a file of the image, its extent 0), "HEAD" (the LSN of the block after the last record), "TID" (oh_tid of the region's op), or "hex:..." (then size is not needed). "crc" says whether h_crc of the edited
records is recomputed (a record whose stored h_crc is 0 or already wrong keeps it,
unless "crc" is "force") or left as it was.
"""
import argparse, concurrent.futures as cf, json, os, re, shutil, struct, subprocess as sp, sys, time
from pathlib import Path

X = "/opt/corpus/tools/xfsprogs-7.3.0/sbin"
VM = "/opt/corpus/vm/vm-run.sh"
MAGIC = 0xFEEDBABE
HANG = int(os.environ.get("HANG", 60))  # seconds before an experiment counts as hung
TYPES = {0x1236: "EFI", 0x1237: "EFD", 0x1238: "IUNLINK", 0x123b: "INODE", 0x123c: "BUF", 0x123d: "DQUOT", 0x123e: "QUOTAOFF",
         0x123f: "ICREATE", 0x1240: "RUI", 0x1241: "RUD", 0x1242: "CUI", 0x1243: "CUD", 0x1244: "BUI", 0x1245: "BUD",
         0x1246: "ATTRI", 0x1247: "ATTRD", 0x1248: "XMI", 0x1249: "XMD",
         0x124a: "EFI_RT", 0x124b: "EFD_RT", 0x124c: "RUI_RT", 0x124d: "RUD_RT", 0x124e: "CUI_RT", 0x124f: "CUD_RT"}
FLAGS = ((1, "START"), (2, "COMMIT"), (4, "CONTINUE"), (8, "WAS_CONT"), (16, "END"), (32, "UNMOUNT"))
CRCT = []
for n in range(256):
    for _ in range(8):
        n = (n >> 1) ^ (0x82F63B78 if n & 1 else 0)
    CRCT.append(n)


def crc32c(crc, data):
    for b in data:
        crc = CRCT[(crc ^ b) & 255] ^ (crc >> 8)
    return crc


def run(cmd, timeout=180, **kw):
    try:
        p = sp.run(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, timeout=timeout, errors="replace", **kw)
        return p.returncode, p.stdout
    except sp.TimeoutExpired as e:
        o = e.stdout or ""
        return "timeout", o.decode(errors="replace") if isinstance(o, bytes) else o


class Log:
    """The internal log of an image: its records from block 0 up to the head."""

    def __init__(self, img):
        self.f = open(img, "r+b")
        sb = self.rd(0, 512)
        if sb[:4] != b"XFSB":
            sys.exit(f"{img}: no XFS superblock")
        bs, agb = struct.unpack(">I", sb[4:8])[0], struct.unpack(">I", sb[84:88])[0]
        ls, self.blocks, agl = struct.unpack(">Q", sb[48:56])[0], struct.unpack(">I", sb[96:100])[0] * bs // 512, sb[124]
        self.start = ((ls >> agl) * agb + (ls & ((1 << agl) - 1))) * bs
        self.recs, blk, cyc = [], 0, None
        while blk < self.blocks:
            h = self.rd(self.start + blk * 512, 512)
            magic, c, _, ln = struct.unpack(">4I", h[:16])
            if magic != MAGIC or (cyc is not None and c != cyc):
                break
            cyc, hsz = c, struct.unpack(">I", h[320:324])[0]
            hb = max(1, -(-hsz // 32768))
            self.recs.append({"blk": blk, "hb": hb, "len": ln, "ops": struct.unpack(">I", h[40:44])[0], "size": hsz,
                              "lsn": struct.unpack(">2I", h[16:24]), "tail": struct.unpack(">2I", h[24:32]),
                              "crc": struct.unpack("<I", h[32:36])[0], "crc_ok": h[32:36] == self.crc(blk, hb, ln)})
            blk += hb + -(-ln // 512)
        self.head = blk

    def rd(self, at, n):
        self.f.seek(at)
        return self.f.read(n)

    def wr(self, at, b):
        self.f.seek(at)
        self.f.write(b)
        self.f.flush()

    def crc(self, blk, hb, ln):
        """h_crc as xlog_cksum has it: 328 header bytes with h_crc zero, the extended headers, h_len data bytes."""
        at = self.start + blk * 512
        h = self.rd(at, 328)
        c = crc32c(0xFFFFFFFF, h[:32] + bytes(4) + h[36:])
        for i in range(1, max(1, -(-min(ln, 1 << 18) // 32768))):
            c = crc32c(c, self.rd(at + i * 512, 260))
        return struct.pack("<I", crc32c(c, self.rd(at + hb * 512, min(ln, 1 << 20))) ^ 0xFFFFFFFF)

    def rec(self, r):
        if isinstance(r, str) and r.startswith("item:"):
            hits = [n for n in range(len(self.recs)) if f"item {r[5:]}," in "\n".join(self.ops(n))]
            if not hits:
                sys.exit(f"no {r[5:]} item in the log")
            r = hits[-1]
        if isinstance(r, str):
            m = re.fullmatch(r"(first|last)([+-]\d+)?", r)
            if not m:
                sys.exit(f"bad record name {r}")
            r = (1 if m[1] == "first" else len(self.recs) - 1) + int(m[2] or 0)
        if not 0 <= r < len(self.recs):
            sys.exit(f"log record {r} is not there: the log has {len(self.recs)}")
        return r

    def data_pos(self, r, d):
        """Image position of byte d of the unpacked data of record r (the first word of each block is kept in the header)."""
        at = self.start + r["blk"] * 512
        b, o = divmod(d, 512)
        if o >= 4:
            return at + (r["hb"] + b) * 512 + o
        return at + (44 + b * 4 + o if b < 64 else (b // 64) * 512 + 4 + (b % 64) * 4 + o)

    def data(self, n):
        """The unpacked data of record n."""
        r = self.recs[n]
        d = bytearray(self.rd(self.start + (r["blk"] + r["hb"]) * 512, r["len"]))
        for b in range(0, len(d), 512):
            d[b:b + 4] = self.rd(self.data_pos(r, b), 4)
        return d

    def items(self):
        """The log items: {"type", "regs": [{"op": (record, data byte of the op header), "at": [(record, data byte), ...], "b": bytes}]}."""
        out, tr = [], {}
        for n, r in enumerate(self.recs):
            d, p = self.data(n), 0
            for _ in range(r["ops"]):
                if p + 12 > len(d):
                    break
                tid, ln, _, fl = struct.unpack(">IIBB", d[p:p + 10])
                at, b = [(n, p + 12 + i) for i in range(ln)], bytes(d[p + 12:p + 12 + ln])
                if fl & 1:
                    tr[tid] = {"hdr": False, "left": 0, "it": None}
                elif tid in tr and ln and not fl & 0x22:
                    t = tr[tid]
                    if fl & 8 and t["it"]:
                        t["it"]["regs"][-1]["at"] += at
                        t["it"]["regs"][-1]["b"] += b
                    elif not t["hdr"]:
                        t["hdr"] = True
                    else:
                        if not t["left"]:
                            t["left"] = max(1, struct.unpack("<H", b[2:4].ljust(2, b"\0"))[0])
                            t["it"] = {"type": TYPES.get(struct.unpack("<H", b[:2])[0], "?"), "regs": []}
                            out.append(t["it"])
                        t["left"] -= 1
                        t["it"]["regs"].append({"op": (n, p), "at": at, "b": b})
                p += 12 + ln
        return out

    def find(self, e, val):
        """The item an edit names."""
        hits = [i for i in self.items() if i["type"] == e["item"] and all(
            len(i["regs"]) > k and len(i["regs"][k]["b"]) >= o + struct.calcsize(c) and struct.unpack_from(c, i["regs"][k]["b"], o)[0] == val(v)
            for k, o, c, v in e.get("match", []))]
        n = e.get("nth", 0)
        if not -len(hits) <= n < len(hits) or e["region"] >= len(hits[n]["regs"]):
            sys.exit(f"{len(hits)} items match, or the region is not there: {json.dumps(e)}")
        return hits[n]["regs"][e["region"]]

    def resize(self, g, size):
        """Give a region another length; the later ops of the record move."""
        n, p = g["op"]
        r, d = self.recs[n], self.data(n)
        old, end = struct.unpack(">I", d[p + 4:p + 8])[0], 0
        if len(g["b"]) != old:
            sys.exit("resize: the region is split over records")
        for _ in range(r["ops"]):
            end += 12 + struct.unpack(">I", d[end + 4:end + 8])[0]
        if end + size - old > r["len"]:
            sys.exit(f"resize: no room, the ops end at {end} of {r['len']}")
        d[p + 4:p + 8] = struct.pack(">I", size)
        d = (d[:p + 12 + min(old, size)] + bytes(max(0, size - old)) + d[p + 12 + old:end]).ljust(r["len"], b"\0")
        for b in range(0, r["len"], 512):
            self.wr(self.data_pos(r, b), d[b:b + 4])
            self.wr(self.start + (r["blk"] + r["hb"]) * 512 + b + 4, d[b + 4:b + 512])
        return n

    def append(self, items):
        """Write a record with one transaction after the last record."""
        last, tid = self.recs[-1], 0x1000 + len(self.recs)
        h = bytearray(self.rd(self.start + last["blk"] * 512, 512))

        def op(b, fl=0):
            return struct.pack(">IIBBH", tid, len(b), 0x69, fl, 0) + b
        d = op(b"", 1) + op(struct.pack("<4I", 0x5452414E, 40, tid, len(items))) + b"".join(op(g) for i in items for g in i) + op(b"", 2)
        ops, d = 3 + sum(map(len, items)), bytearray(d)
        d += bytes(-(len(d) + 64) % 512 + 64)
        words = bytearray(256)
        for b in range(0, len(d), 512):
            words[b // 128:b // 128 + 4], d[b:b + 4] = d[b:b + 4], h[4:8]
        if len(d) > 32768 or self.head + 1 + len(d) // 512 > self.blocks:
            sys.exit("append: the record is too long")
        h[12:16], h[16:24], h[24:32], h[36:44] = (struct.pack(">I", len(d)), h[4:8] + struct.pack(">I", self.head), h[16:24],
                                                  struct.pack(">II", last["blk"], ops))
        h[44:300] = words
        self.wr(self.start + self.head * 512, bytes(h) + bytes(d))
        self.wr(self.start + self.head * 512 + 32, self.crc(self.head, 1, len(d)))

    def ops(self, only=None):
        out, tr = [], {}
        for n, r in enumerate(self.recs):
            if only not in (None, n):
                continue
            at = self.start + r["blk"] * 512
            out.append(f"record {n}: log block {r['blk']} (image byte {at}), header blocks {r['hb']}, h_len {r['len']}, h_num_logops {r['ops']}, "
                       f"h_size {r['size']}, h_lsn {r['lsn']}, h_tail_lsn {r['tail']}, h_crc {r['crc']:#x} {'ok' if r['crc_ok'] else 'does not match'}")
            data, p = self.data(n), 0
            for k in range(r["ops"]):
                if p + 12 > r["len"]:
                    out.append(f"  op {k}: past the end of the data")
                    break
                tid, ln, cl, fl = struct.unpack(">IIBB", data[p:p + 10])
                t, what, d = tr.setdefault(tid, {"left": 0, "hdr": False}), "", bytes(data[p + 12:p + 12 + min(ln, 48)])
                if fl & 1:
                    t.update(left=0, hdr=False)
                elif fl & 8:
                    what = "rest of a region"
                elif ln and not fl & 0x22:
                    if not t["hdr"]:
                        t["hdr"], what = True, "trans header" + (", th_num_items %d" % struct.unpack("<I", d[12:16]) if len(d) >= 16 else "")
                    elif t["left"]:
                        t["left"] -= 1
                        what = "  region"
                    else:
                        d = d.ljust(48, b"\0")
                        ty, sz = struct.unpack("<HH", d[:4])
                        t["left"], what = sz - 1, f"item {TYPES.get(ty, hex(ty))}, {sz} regions"
                        if ty == 0x123c:
                            what += ", blf_flags %#x len %d blkno %d" % (*struct.unpack("<HH", d[4:8]), struct.unpack("<q", d[8:16])[0])
                        elif ty == 0x123b:
                            what += ", ilf_fields %#x ino %d" % (struct.unpack("<I", d[4:8])[0], struct.unpack("<Q", d[16:24])[0])
                        elif ty >= 0x1240 or ty in (0x1236, 0x1237):
                            what += ", id %#x" % struct.unpack("<Q", d[8:16])[0]
                            if ty == 0x1246:
                                what += " op_flags %d" % struct.unpack("<I", d[24:28])[0]
                out.append(f"  op {k}: data {p}, image {at + (r['hb'] + p // 512) * 512 + p % 512}, tid {tid:#x}, len {ln}, client {cl:#x}, "
                           f"flags {fl:#x} {'|'.join(v for b, v in FLAGS if fl & b)} {what}")
                p += 12 + ln
            if p != r["len"] and n:
                out.append(f"  the ops end at data byte {p}, h_len is {r['len']}")
        return out + [f"head by walking: log block {self.head}, {len(self.recs)} records; log at image byte {self.start}, {self.blocks} blocks"]


def data_at(f, pos):
    """The next offset at or after pos that is not in a hole; the file's end if there is none."""
    try:
        return os.lseek(f.fileno(), pos, os.SEEK_DATA)
    except OSError:
        return os.fstat(f.fileno()).st_size


def ranges(a, b):
    """Changed byte ranges between two images: [(offset, before, after)]."""
    out, pos = [], 0
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            pos = max(pos, min(data_at(fa, pos), data_at(fb, pos)) >> 20 << 20)   # nothing to compare in holes of both
            fa.seek(pos)
            fb.seek(pos)
            x, y = fa.read(1 << 20), fb.read(1 << 20)
            if not x and not y:
                return out
            for s in range(0, len(x), 512) if x != y else ():
                u, v = x[s:s + 512], y[s:s + 512]
                i = [k for k in range(len(u)) if u[k] != v[k]] if u != v else []
                lo = i[0] if i else 0
                for p, q in zip(i, i[1:] + [None]):
                    if q is None or q - p > 4:
                        out.append((pos + s + lo, u[lo:p + 1], v[lo:p + 1]))
                        lo = q
            pos += len(x)


def lookup(img, name):
    """A value of a file of the image: "/f.ino", gen, size, or off, fsb, len of its extent 0."""
    path, what = name.rsplit(".", 1)
    rc, o = run([f"{X}/xfs_db", "-r", "-c", f"path {path}", "-c", "inode", "-c", "print core.gen core.size", "-c", "print u3.bmx[0]", "-f", str(img)])
    m = re.search(r"current inode number is (\d+)", o)
    v = {"ino": m and m[1], **{k: x for k, x in re.findall(r"core\.(gen|size) = (\d+)", o)}}
    m = re.search(r"\[(\d+),(\d+),(\d+),\d+\]", o)
    v.update(zip(("off", "fsb", "len"), m.groups()) if m else ())
    if not v.get(what):
        sys.exit(f"{img}: no {name}: {o[-300:]}")
    return int(v[what])


def region(img, g):
    """The bytes of an appended region: struct codes and values."""
    b = b""
    for c, v in zip(g[::2], g[1::2]):
        b += v.encode() if c == "s" else struct.pack(c, lookup(img, v) if isinstance(v, str) else v)
    return b


def edit(img, ex):
    txt, log, touched = [], Log(img), set()
    had_crc = [r["crc_ok"] for r in log.recs]

    def val(v):
        return lookup(img, v) if isinstance(v, str) else v
    todo = list(ex["edits"])
    while todo:
        e = todo.pop(0)
        if "batch" in e:
            todo[:0] = [{**b, "found": log.find(b, val)} for b in e["batch"]]
            continue
        g = e.pop("found", None)
        if "db" in e or "sh" in e or "ed" in e:
            pre = f"{img}.pre"
            log.f.close()
            cp(img, pre)
            if "sh" in e:
                rc, o = 0, "\n".join(shows([e["sh"]], img))
            elif "ed" in e:
                rc, o = run(["python3", str(Path(__file__).with_name("ed.py")), str(img), e["ed"]])
                if rc:
                    os.unlink(pre)
                    sys.exit(f"{ex['id']}: ed.py exit {rc}: {o.strip()[-400:]}")
            else:
                rc, o = run([f"{X}/xfs_db", "-x", *[a for c in e["db"] for a in ("-c", c)], "-f", str(img)])
            ch = ranges(pre, img)
            os.unlink(pre)
            txt += [f"{'xfs_db' if 'db' in e else 'ed.py' if 'ed' in e else 'shell'} (exit {rc}): " + o.rstrip()]
            try:
                new = Log(img)
            except (SystemExit, struct.error, ArithmeticError, OSError, ValueError):
                new = None
            if new is None or len(new.recs) < len(log.recs):   # the edit moved or hid the log in the superblock: keep the log as it was found
                log.f = open(img, "r+b")
            else:
                log = new
        elif "append" in e or "resize" in e:
            pre = f"{img}.pre"
            cp(img, pre)
            if "append" in e:
                log.append([[region(img, g) for g in i] for i in e["append"]])
                had_crc.append(True)
            else:
                touched.add(log.resize(log.find(e, val), e["resize"]))
            ch = ranges(pre, img)
            os.unlink(pre)
            log = Log(img)
            if len(had_crc) != len(log.recs):
                sys.exit(f"{ex['id']}: the log now has {len(log.recs)} records, not {len(had_crc)}")
        else:
            order, base = "little" if e.get("order") == "le" else "big", 0
            if "word" in e:
                hit = [(n, b) for n in range(len(log.recs)) for b in range(32768, log.recs[n]["len"], 512)
                       if len(w := log.rd(log.data_pos(log.recs[n], b), 4)) == 4 and w in e["word"].encode()]
                if not hit:
                    sys.exit(f"{ex['id']}: no saved word of data block 64 or later is part of the text")
                e = {**e, "rec": hit[-1][0], "data": hit[-1][1]}
            if "rec" in e:
                n = log.rec(e["rec"])
                r = log.recs[n]
                touched.add(n)
                base = log.start + r["blk"] * 512
            v = e.get("value")
            if isinstance(v, str) and v[0] == "/":
                v = lookup(img, v)
            if "zero" in e:
                nb = r["hb"] + -(-r["len"] // 512) if e["zero"] == "record" else log.head - r["blk"] if e["zero"] == "to-head" else e["zero"]
                pos, new = [(base, nb * 512)], bytes(nb * 512)
                touched.discard(n)
            else:
                new = bytes.fromhex(v[4:]) if str(v).startswith("hex:") else None
                size = len(new) if new else e["size"]
                if e.get("hdr"):
                    n = (g or log.find(e, val))["op"][0]
                    touched.add(n)
                    pos = [(log.start + log.recs[n]["blk"] * 512 + e["off"], size)]
                elif "item" in e:
                    g = g or log.find(e, val)
                    r = log.recs[g["op"][0]]
                    at = [(g["op"][0], g["op"][1] + i) for i in range(12)] if e.get("op") else g["at"]
                    if e["off"] + size > len(at):
                        sys.exit(f"{ex['id']}: past the end of the region: {json.dumps(e)}")
                    at = at[e["off"]:e["off"] + size]
                    touched.update(a[0] for a in at)
                    pos = [(log.data_pos(log.recs[a], b), 1) for a, b in at]
                    if v == "TID":
                        v = int.from_bytes(log.data(g["op"][0])[g["op"][1]:g["op"][1] + 4], "big")
                else:
                    pos = [(log.data_pos(r, e["data"] + i), 1) for i in range(size)] if "data" in e else [(base + e.get("off", e.get("at", 0)), size)]
            old = b"".join(log.rd(*p) for p in pos)
            if new is None:
                o = int.from_bytes(old, order)
                if v == "HEAD":
                    v = (r["lsn"][0] << 32) + log.head
                elif isinstance(v, str):
                    k = int(v.lstrip("+-^<"), 0)
                    v = {"+": o + k, "-": o - k, "^": o ^ k, "<": (o << k) % (1 << 8 * size)}.get(v[0], k)
                new = v.to_bytes(size, order)
            ch, i = [(pos[0][0], old, new)] if old != new else [], 0
            for at, k in pos:
                log.wr(at, new[i:i + k])
                i += k
        if not ch and not e.get("optional"):
            sys.exit(f"{ex['id']}: this edit changed nothing: {json.dumps(e)}\n" + "\n".join(txt[-1:]))
        txt += [f"edit {json.dumps(e)}"] + [f"  byte {a}: {o[:40].hex()} -> {w[:40].hex()}{' ...' if len(w) > 40 else ''}" for a, o, w in ch[:24]]
        if len(ch) > 24:
            txt.append(f"  ... {len(ch)} ranges")
    for n in sorted(touched):
        r = log.recs[n]
        at = log.start + r["blk"] * 512
        if ex.get("crc") == "stale":
            txt.append(f"record {n}: h_crc left stale")
        elif not had_crc[n] and ex.get("crc") != "force":
            txt.append(f"record {n}: h_crc was {r['crc']:#x}, not a valid CRC before the edit; left")
        else:
            ln, old = struct.unpack(">I", log.rd(at + 12, 4))[0], log.rd(at + 32, 4)
            new = log.crc(r["blk"], r["hb"], ln)
            log.wr(at + 32, new)
            txt.append(f"record {n}: h_crc {old.hex()} -> {new.hex()} (recomputed, h_len {ln})")
    log.f.close()
    return txt


GUEST = f"""mount -t devtmpfs dev /dev; mount -t tracefs t /sys/kernel/tracing 2>/dev/null; T=/sys/kernel/tracing
dmesg -n 1; echo 0 >/proc/sys/kernel/printk_ratelimit; echo 1 >$T/events/xfs/xfs_log_recover/enable
export X={X} M=/run/m
"""


def boot_all(work, jobs, name, timeout):
    """Boot jobs; a job that hangs ends its VM, and the jobs after it get a new one."""
    res, n = {}, 0
    while jobs:
        k, total = 0, 0   # one VM disk holds them all: at most 8 TiB, what ext4 lets a sparse file be
        while k < len(jobs) and (not k or total + os.path.getsize(jobs[k][1]) <= 8 << 40):
            total, k = total + os.path.getsize(jobs[k][1]), k + 1
        got, done = boot(work, jobs[:k], f"{name}-{n}", timeout)
        m = min(done + 1, k)
        res.update({j[0]: got[j[0]] for j in jobs[:m]})
        jobs, n = jobs[m:], n + 1
    return res


def watch(cmd, first, keep):
    """Run a VM; stop it when no job ends for HANG + 30 s: a kernel that spins on the only CPU also stops the guest's own hang check.
    vm-run.sh copies its job folder only at its own end, so a stopped VM's results are copied here first."""
    began = last = time.time()
    p, n, job = sp.Popen(cmd, stdout=sp.PIPE, stderr=sp.STDOUT, stdin=sp.DEVNULL, errors="replace"), 0, None
    while True:
        try:
            return p.returncode if p.poll() is not None else p.wait(5), p.communicate()[0]
        except sp.TimeoutExpired:
            pass
        job = job or next((f.parent for f in Path("/tmp").glob(f"vm-job.*/{first}.txt") if f.stat().st_mtime >= began - 2), None)
        d = job and job / "done"
        c = d.read_text().count("done") if d and d.exists() else 0
        if c != n:
            n, last = c, time.time()
        if time.time() - last > HANG + 30 + (0 if job else 60):
            if job:
                shutil.copytree(job, keep, dirs_exist_ok=True)
            p.terminate()
            return "stalled", p.communicate()[0]


def sparse(src, s0, dst, d0, n):
    """Copy n bytes at s0 of src to d0 of dst (a hole there), reading only what is not a hole: dd reads a 3 TiB volume's holes for minutes."""
    with open(src, "rb") as f, open(dst, "r+b") as g:
        p, end = s0, min(s0 + n, os.path.getsize(src))
        while p < end:
            try:
                p = os.lseek(f.fileno(), p, os.SEEK_DATA)
            except OSError:
                break
            hole = min(os.lseek(f.fileno(), p, os.SEEK_HOLE), end)
            while p < hole:
                f.seek(p)
                b = f.read(min(1 << 20, hole - p))
                if b.strip(b"\0"):
                    g.seek(p - s0 + d0)
                    g.write(b)
                p += len(b)


def boot(work, jobs, name, timeout):
    """jobs: [(id, image, guest shell)]; the images go into one sparse disk and come back from it as <image>.vm. Returns {id: text}, jobs done."""
    at = [0]
    for j in jobs:
        at.append(at[-1] + (os.path.getsize(j[1]) + (1 << 20) - 1 >> 20 << 20))
    disk, keep, script = work / "disk.img", work / f"job-{name}", work / f"{name}.sh"
    shutil.rmtree(keep, ignore_errors=True)
    disk.unlink(missing_ok=True)
    with open(disk, "wb") as f:
        f.truncate(at[-1])
    body = GUEST
    for i, (k, img, sh) in enumerate(jobs):
        sparse(img, 0, disk, at[i], os.path.getsize(img))
        body += (f"export L=$(losetup -f --show -o {at[i]} --sizelimit {os.path.getsize(img)} /dev/vda); dmesg -C; echo >$T/trace\n"
                 f"(\n{sh}\n) >/job/{k}.txt 2>&1 </dev/null &\np=$!; n=0; while kill -0 $p 2>/dev/null; do sleep 0.1; n=$((n+1)); [ $n -lt {HANG * 10} ] || "
                 f"{{ (echo 'HUNG: no end after {HANG} s; blocked tasks:'; dmesg -c; echo w >/proc/sysrq-trigger; dmesg) >>/job/{k}.txt; echo 9 >/job/exit; echo o >/proc/sysrq-trigger; sleep 99; }}; done\n"
                 f"cd /; umount $M 2>/dev/null; losetup -d $L; sync; echo done >>/job/done\n")
    script.write_text(body)
    rc, o = watch(["timeout", "-k", "5", str(timeout), VM, "--kernel", "7.3-all", "--keep-job", str(keep), "--disk", str(disk), "--", "sh", str(script)], jobs[0][0], keep)
    done = (keep / "done").read_text().count("done") if (keep / "done").exists() else 0
    if rc or done != len(jobs):
        print(f"VM {name}: exit {rc}, {done} of {len(jobs)} jobs finished: {o[-600:]}")
    res = {}
    for i, (k, img, _) in enumerate(jobs):
        with open(f"{img}.vm", "wb") as f:
            f.truncate(os.path.getsize(img))
        sparse(disk, at[i], f"{img}.vm", 0, os.path.getsize(img))
        t = keep / f"{k}.txt"
        res[k] = t.read_text(errors="replace") if t.exists() else "NO RESULT: the VM ended before this job\n"
        if i == done and rc == "stalled":
            res[k] += f"HUNG: this experiment did not end within {HANG + 30} s and the guest's own check did not stop it (a kernel that spins, or died in the call); the VM was stopped from outside; end of its console:\n"
            con = keep / "console.log"
            res[k] += "\n".join(con.read_text(errors="replace").splitlines()[-40:] if con.exists() else ["(no console)"]) + "\n"
    disk.unlink()
    return res, done


def cp(a, b):
    sp.run(["cp", "--sparse=always", str(a), str(b)], check=True)


def shows(cmds, img):
    out = []
    for c in cmds:
        rc, o = run(["sh", "-c", c], env={**os.environ, "IMG": str(img), "X": X, "SELF": os.path.abspath(__file__)})
        out += [f"$ {c}", o.rstrip() + (f"\n(exit {rc})" if rc else "")]
    return out


NOISE = re.compile(r"\s+- (agno = |process |scan (and|file)|found root|check for|traversing|zero log|generate|reset|setting up|rebuild AG|moving)|Phase [^2]")


def repairs(img, ex):
    txt, codes, c, rt = [], {}, Path(f"{img}.rep"), []
    if ex.get("rt_at"):
        rt = [ex.get("dev", "-r"), f"{img}.rt"]
        run(["dd", f"if={img}", f"of={img}.rt", "bs=1M", f"skip={ex['rt_at'] >> 20}", "conv=sparse", "status=none"])

    def one(tag, args, on):
        rc, o = run([f"{X}/xfs_repair", *args, *rt, "-f", str(on)])
        codes[tag] = rc
        txt.extend([f"## xfs_repair {' '.join(args)}: exit {rc}", "\n".join(l for l in o.splitlines() if not NOISE.match(l))])

    rc, o = run([f"{X}/xfs_logprint", "-t", *(rt if "-l" in rt else []), str(img)])
    m = re.search(r"log tail: (-?\d+) head: (-?\d+) state: <(\w+)>", o)
    codes["lp"] = f"head {m[2]} tail {m[1]} {m[3]}" if m else "none: " + " / ".join(o.splitlines()[-3:])[:160]
    txt.append(f"## xfs_logprint -t: exit {rc}\n" + "\n".join(o.splitlines()[:16]))
    one("n", ["-n"], img)
    cp(img, c)
    one("e", ["-e"], c)
    one("n2", ["-n"], c)
    if ex.get("show_repaired"):
        txt += ["## the image after xfs_repair -e"] + shows(ex["show_repaired"], c)
    if ex.get("repair_L"):
        cp(img, c)
        one("L", ["-e", "-L"], c)
        one("Ln2", ["-n"], c)
    if ex.get("view"):
        cp(img, c)
        run([f"{X}/xfs_repair", "-e", *rt, "-f", str(c)])
        if rt:
            os.truncate(c, os.path.getsize(img))
            run(["dd", f"if={img}.rt", f"of={c}", "bs=1M", f"seek={ex['rt_at'] >> 20}", "conv=sparse,notrunc", "status=none"])
    else:
        c.unlink()
    if rt:
        os.unlink(rt[1])
    return txt, codes


VIEW = r"""echo '-- view'; cd $M && { find . -printf 'V %p|%y|%m|links %n|%U:%G|size %s|blocks %b|m %T@|c %C@|to %l\n'; find . -type f -exec sha256sum {} +; \
getfattr -R -P -h -d -m - -e hex . ; } 2>&1 | grep -v '^$' | awk '/^# file: /{f=$0; next} {print "@V", (/^[a-z]+\.[^ ]*(=|$)/ ? f " " : "") $0}' | LC_ALL=C sort; df -B1 --output=size,avail $M | tail -1 | sed 's/^/@V df /'; cd /
"""


def vkey(e):
    return "view-" + re.sub(r"\W+", "_", f"{e['base']}-{e.get('mount', 'rw')}")


def views(base, view, rep):
    """the view of the base, the edited image and the repaired image, as two differences (record-format section 7)"""
    get = lambda s: [l[3:] for l in s.splitlines() if l.startswith("@V ")] if re.search(r"exit 0", s) else None  # noqa: E731
    b, v, r = get(base), get(view), get(rep)
    diff = lambda x, y: [f"- {l}" for l in x if l not in y] + [f"+ {l}" for l in y if l not in x]  # noqa: E731
    out = ["## view: base (-) against the edited image (+)"] + (["the edited image does not mount"] if v is None else diff(b or [], v) or ["same"])
    out += ["## view: " + ("base" if v is None else "edited image") + " (-) against the repaired image (+)"]
    return out + (["the repaired image does not mount"] if r is None else diff(b or [] if v is None else v, r) or ["same"])


def rtdev(s):
    return f"export R=$(losetup -f --show -o {s['rt_at']} $L)\n" if s.get("rt_at") else ""


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("spec")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--ops", action="store_true")
    ap.add_argument("--work")
    ap.add_argument("--only")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--reuse", action="store_true")
    a = ap.parse_args()
    if a.ops:
        print("\n".join(Log(a.spec).ops()))
        return
    if not a.out or not a.work:
        ap.error("OUTDIR and --work are needed")
    spec = json.loads(Path(a.spec).read_text())
    bases, exps = dict(spec.get("bases", {})), spec["experiments"]
    if a.only:
        exps = [e for e in exps if e["id"] in a.only.split(",")]
    if not exps or len({e["id"] for e in exps}) != len(exps):
        sys.exit("no experiments, or two with one id")
    for e in exps:
        if isinstance(e["base"], dict):
            bases[e["id"]], e["base"] = e["base"], e["id"]
        if e["base"] not in bases:
            sys.exit(f"{e['id']}: no base {e['base']}")
    used = [b for b in bases if any(e["base"] == b for e in exps)]
    out, work = Path(a.out), Path(a.work)
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)

    jobs, notes, failed, have = [], {}, {}, set()
    for b in used:
        s, img = bases[b], work / f"base-{b}.img"
        old = out / f"base-{b}.txt"
        if a.reuse and img.exists() and old.exists() and old.read_text(errors="replace").split("\n", 1)[0] == f"# base {b}: {json.dumps(s)}":
            if s.get("rt"):
                n = re.fullmatch(r"(\d+)([kmg]?)", s["rt"].lower())
                s["rt_at"] = img.stat().st_size - (int(n[1]) << {"": 0, "k": 10, "m": 20, "g": 30}[n[2]])
            have.add(b)
            continue
        img.unlink(missing_ok=True)
        rt = f"{img}.rt"
        if s.get("rt"):
            run(["truncate", "-s", s["rt"], rt])
        cmd = f"RT={rt}; {X}/mkfs.xfs -f --unsupported -d file=1,size={s.get('size', '512m')} {s.get('mkfs', '')} {img}"
        rc, o = run(["sh", "-c", cmd])
        if rc:
            failed[b] = f"base {b}: {cmd}: {o}"
            continue
        head = f"# base {b}: {json.dumps(s)}"
        if s.get("rt"):
            s["rt_at"] = img.stat().st_size
            run(["dd", f"if={rt}", f"of={img}", "bs=1M", f"seek={s['rt_at'] >> 20}", "conv=sparse,notrunc", "status=none"])
            os.truncate(img, s["rt_at"] + os.path.getsize(rt))
            os.unlink(rt)
        if s.get("grow"):
            run(["truncate", "-s", s["grow"], str(img)])
        cp(img, f"{img}.sp")
        os.replace(f"{img}.sp", img)
        notes[b] = [head, o.rstrip()]
        end = s.get("end", "umount")
        if end != "none":
            fin = {"umount": "", "shutdown": "$X/xfs_io -x -c 'shutdown -f' $M; echo shutdown: $?"}[end]
            jobs.append((f"base-{b}", img, rtdev(s) + f"mount -t xfs -o {s.get('mount', 'rw')} $L $M; echo mount: $?; cd $M\n{s.get('steps', ':')}\n{fin}\ncd /; umount $M; echo umount: $?; dmesg; [ -z \"$R\" ] || losetup -d $R"))
    if jobs:
        res = boot_all(work, jobs, "bases", 1500)
        for k, img, _ in jobs:
            os.replace(f"{img}.vm", img)
            notes[k[5:]] += ["## guest", res[k]]
            if "mount: 0" not in res[k].splitlines() or "umount: 0" not in res[k].splitlines():
                failed[k[5:]] = f"{k}: the base was not made:\n{res[k]}"
    for b in used:
        if b in failed or b in have:
            continue
        img = work / f"base-{b}.img"
        (out / f"base-{b}.txt").write_text("\n".join(notes[b] + ["## log"] + Log(img).ops() + shows(bases[b].get("show", []), img)) + "\n")

    jobs, txt = [], {}
    for e in exps:
        k, img, opt = e["id"], work / f"{e['id']}.img", e.get("mount", "rw")
        if e["base"] in failed:
            failed[k] = failed[e["base"]]
            continue
        cp(work / f"base-{e['base']}.img", img)
        e.setdefault("edits", [])
        try:
            txt[k] = [f"# {k}: {json.dumps(e)}", "## edits"] + (edit(img, e) or ["none"]) + shows(e.get("show", []), img)
        except SystemExit as x:
            failed[k] = f"{k}: {x}"
            img.unlink()
            continue
        e["rt_at"] = bases[e["base"]].get("rt_at")
        if "logdev=" in bases[e["base"]].get("mkfs", ""):
            e["dev"] = "-l"
        jobs.append((k, img, rtdev(e) + f"""timeout 60 mount -t xfs -o {opt} $L $M; r=$?; echo "mount -o {opt}: exit $r"
if [ $r = 0 ]; then cd $M; echo '-- ls'; ls -lniR --time-style=+%s; echo '-- sha256'; find . -type f -exec sha256sum {{}} +; echo '-- after'
{e.get('after', ':')}
{VIEW if e.get('view') else ''}
cd /; echo '-- dmesg of the mount'; dmesg; dmesg -C; umount $M; echo "umount: exit $?"; fi
echo '-- dmesg'; dmesg; echo '-- trace'; grep xfs_log_recover: $T/trace; [ -z "$R" ] || losetup -d $R"""))
    exps = [e for e in exps if e["id"] not in failed]
    with cf.ThreadPoolExecutor(4) as pool:
        reps = dict(zip([e["id"] for e in exps], pool.map(lambda e: repairs(work / f"{e['id']}.img", e), exps)))
    res = {}
    for i in range(0, len(jobs), 60):
        res.update(boot_all(work, jobs[i:i + 60], f"run{i // 60}", 900))
    extra, vres = [], {}
    if any(e.get("view") for e in exps):
        look = lambda e: f'{rtdev(e)}timeout 60 mount -t xfs -o {e.get("mount", "rw")} $L $M; echo "mount: exit $?"\nmountpoint -q $M && {{ {VIEW}\numount $M; }}; [ -z "$R" ] || losetup -d $R'  # noqa: E731
        for e in exps:
            if e.get("view"):
                k = vkey(e)
                if k not in [x[0] for x in extra]:
                    cp(work / f"base-{e['base']}.img", work / f"{k}.img")
                    extra.append((k, work / f"{k}.img", look(e)))
                extra.append((f"rep-{e['id']}", Path(f"{work}/{e['id']}.img.rep"), look(e)))
        for i in range(0, len(extra), 60):
            vres.update(boot_all(work, extra[i:i + 60], f"view{i // 60}", 900))
        for _, img, _ in extra:
            for s in ("", ".vm"):
                Path(f"{img}{s}").unlink(missing_ok=True)
    rows, bad = [], 0
    for e in exps:
        k, (rtxt, c), g = e["id"], reps[e["id"]], res[e["id"]]
        t = txt[k] + ["## VM", g.rstrip()] + rtxt
        if e.get("view"):
            t += views(vres[vkey(e)], g, vres[f"rep-{k}"])
        if e.get("show_after"):
            t += ["## the image after the mount"] + shows(e["show_after"], work / f"{k}.img.vm")
        (out / f"{k}.txt").write_text("\n".join(t) + "\n")
        m = re.search(r"mount -o .*: exit (\S+)", g)
        bad += not m
        tr = re.search(r"xfs_log_recover: .*?headblk (\S+) tailblk (\S+)", g)
        d = [re.sub(r"^\[ *[\d.]+\] (XFS \(\w+\): )?", "", l) for l in g.splitlines() if re.match(r"\[ *\d+\.\d+\]", l)]
        d = [l for l in d if not re.match(r"Mounting V\d|Ending clean mount|Unmounting Filesystem|loop\d+: detected|[0-9a-f]{8}: |Call Trace|\s|<|CPU:|Hardware|Code|RIP|RSP|RAX|RDX|RBP|R1\d|R0\d|FS:|CS:|CR2", l)]
        rows.append([k, f"mount {m[1] if m else 'NO RESULT'}", f"replay head {int(tr[1], 0)} tail {int(tr[2], 0)}" if tr else "no replay", "libxlog " + c["lp"],
                     f"repair -n {c['n']}, -e {c['e']}, -n {c['n2']}" + (f", -L {c['L']}, -n {c['Ln2']}" if "L" in c else ""), ("HUNG | " if "\nHUNG: " in g else "") + " | ".join(d)[:420]])
        if not a.keep:
            for s in ("", ".vm"):
                Path(f"{work}/{k}.img{s}").unlink(missing_ok=True)
    if not a.keep:
        for b in used:
            (work / f"base-{b}.img").unlink(missing_ok=True)
    s = out / "summary.tsv"
    old = [l for l in s.read_text().splitlines() if l.split("\t")[0] not in {r[0] for r in rows}] if s.exists() else []
    s.write_text("\n".join(old + ["\t".join(map(str, r)) for r in rows]) + "\n")
    print("\n".join("\t".join(map(str, r)) for r in rows))
    print(f"{len(rows)} experiments on {len(used)} bases, {bad} without a result")
    for k in failed:
        print(f"FAILED {k}: {failed[k]}")
    sys.exit(1 if bad or failed else 0)


if __name__ == "__main__":
    main()
