"""Reads names, contents, streams, snapshots, attributes and links of a ReFS volume through rawrefs.py, without replaying the log. Ours: it plays the wrong readers of
mistakes.py, one switch per mistake, and is never a witness of a right answer.

  Files(IMAGE, {SWITCH...}).listing()    (label, {path: object in the form of confirm.py}); Refused for a volume that it does not open
"""
import hashlib, struct
import rawrefs as raw
from confirm import descriptor
from rawrefs import u16, u32, u64
try: import lz4.block as fast
except ImportError: fast = None
LINK, MOUNT = 0xA000000C, 0xA0000003


class Refused(Exception): pass
class Bad(Exception): pass


def units(b): return b.decode("utf-16-le", "surrogatepass")


class Files:
    def __init__(self, path, on=frozenset(), verify=False):
        self.on, self.verify, self.units_read, self.budget = set(on), verify, {}, 20 << 30
        with open(path, "rb") as f: size = f.seek(0, 2); f.seek(0); b = f.read(512)
        self.length = size; on = self.on
        if "by_mark" not in on and b[3:11] != b"ReFS\0\0\0\0": raise Refused("no file system name in the boot sector")
        if b[0x28] not in (1, 3) and "any_version" not in on: raise Refused(f"version {b[0x28]}.{b[0x29]}")
        if b[0x28] == 1 and "only_3x" in on: raise Refused("version 1")
        n = u16(b, 0x14); s = 0
        for i, x in enumerate(b[:n]):
            if i >= 3 and i not in (0x16, 0x17): s = ((s >> 1 | s << 15) & 0xFFFF) + x & 0xFFFF
        if s != u16(b, 0x16) and "no_sum" not in on: raise Refused("the sum of the boot sector")
        self.boot = b; sec, per = u32(b, 0x20), u32(b, 0x24)
        if b[0x28] == 1 and sec != 512 and "v1_sector_512" in on: raise Refused(f"version 1 with sectors of {sec} bytes")
        if "fixed_cluster" in on: per = 4096 // sec
        if "sector_512" in on: sec = 512
        self.sec, self.cl = sec, sec * per
        if u64(b, 0x18) * sec > size and "short_is_zeros" not in on: raise Refused("the image is shorter than the volume")
        self.old = b[0x28] == 1; self.v = v = (self.first if self.old else self.third)(path, sec, self.cl)
        self.minor = b[0x29]; self.labels = None
        if 0x500 in v.objects or 0x501 in v.objects:
            self.labels = next((units(bytes(r.value)) for r in self.table(0x500) if u64(r.key, 0) == 0x510), None)
        if "label_in_boot" in on: self.labels = units(b[0x48:0x58]).strip("\0")

    def first(self, path, sec, cl):
        v = raw.V1(path)
        if "older_checkpoint" in self.on:
            v.best = 1 - v.best; c = v.cks[v.best]; v.roots = [u64(c, u32(c, 0x5C + 4 * i)) for i in range(u32(c, 0x58))]; v.objects = {u64(r.key, 8): r.value for r in v.walk(v.roots[0])}
        return v

    def third(self, path, sec, cl):
        on, me = self.on, self

        class V(raw.Volume):
            def real(s, l):
                if not s.map: return l
                if "boot_container" in on: n = u64(me.boot, 0x40) // s.cl; m = s.map.get(l // n); return m[0] + l % n if m else l
                m = super().real(l)
                return m

            def walk(s, ref, real=None, pages=None, path_=()):
                before = len(s.bad_pages)
                if "one_level" in on and path_: return
                for r in super().walk(ref, real, pages, path_): yield r
        f = open(path, "rb"); old_boot = raw.boot_of

        def boot_of(g, size):
            b = bytearray(me.boot); b[0x20:0x28] = struct.pack("<II", sec, cl // sec); return bytes(b), "sector 0"
        raw.boot_of = boot_of
        try: v = V(path)
        except raw.Lost as e: raise Refused(str(e))
        finally: raw.boot_of = old_boot; f.close()
        lost = set(v.lost)
        for switch, what in (("first_super", "superblock"), ("both_checkpoints", "checkpoint"), ("first_containers", "containers"), ("first_objects", "objects")):
            if switch in on and what in lost: raise Refused("no " + what)
        if "torn_used" in on and v.torn and u64(v.cks[v.torn[0]], 0x60) > u64(v.ck, 0x60) and not all(r[0] and r[0][0] for r in v.rootlist(v.cks[v.torn[0]])): raise Refused("the checkpoint lacks roots")
        if "row_160" in on:
            v.map = {u64(x[2], 0): (u64(x[2], 144), x[1], x[2]) for x in v.map.values()}; v.objects = {u64(r.key, 8): r.value for r in v.walk(v.object_root)}
        if "first_containers_page" in on:
            n = v.node(v.roots[7], True)
            if n.level: v.map = {u64(r.value, 0): (u64(r.value, len(r.value) - 16), u32(r.value, 0x18), r.value) for r in v.walk(v.ref(n.rows[0].value, 0), True)}
        return v

    def table(self, oid, want=None):
        v = self.v
        if self.old: return list(v.walk(u64(v.objects[oid], 0)))
        before, pages = len(v.bad_pages), []; ref = v.objref(v.objects[oid])
        if "inner_is_leaf" in self.on: return list(v.node(ref).rows)
        rows = list(v.walk(ref, None, pages))
        if len(v.bad_pages) > before and "skip_lost" not in self.on: raise Bad("a page is lost")
        if oid >= 0x600:
            said = u64(pages[0][2].buf, 0x50 + 0x20); leaves = [n for _, _, n, _ in pages if not n.level]
            if "count_demanded" in self.on and said != len(rows): raise Bad(f"{len(rows)} rows, not {said}")
            if "count_is_limit" in self.on: rows = rows[:said]
            if "stop_at_empty" in self.on and len(leaves) > 1: rows = [r for n in leaves[:next((i for i, n in enumerate(leaves) if not n.rows), len(leaves))] for r in n.rows]
            if "known_separators" in self.on and (odd := {u16(r.key, 0) for _, _, n, _ in pages if n.level for r in n.rows if len(r.key) > 1} - {0x10, 0x20, 0x30, 0x40}): raise Bad(f"a separator of type {min(odd):#x}")
        if self.verify and "no_page_check" not in self.on:
            for r, _, n, _ in pages:
                if r[1] == 4 and "crc_only" in self.on: continue
                if raw.DIGEST[r[1]](bytes(n.buf)) == r[2]: continue
                if "drop_bad_page" not in self.on: raise Bad("a page does not match its checksum")
                gone = {bytes(x.key) for x in n.rows}; rows = [x for x in rows if bytes(x.key) not in gone]
        if "row_area" in self.on:
            live, more = {bytes(r.key) for r in rows}, {}
            for _, _, n, _ in pages:
                b, at = bytes(n.buf), n.ro[0]
                while not n.level and at + 16 <= n.ro[1] and (size := u32(b, n.h + at)) >= 16:
                    r = n.h + at; k = b[r + u16(b, r + 4):][:u16(b, r + 6)]; at += size
                    if k[:2] == b"\x30\0" and k not in live: more[k] = raw.Row(0, k, b[r + u16(b, r + 10):][:u32(b, r + 12)], 0)
            rows += more.values()
        return rows

    # ---- content
    def cluster(self, l, plain=False):
        v, on = self.v, self.on
        if self.old: return v.at(l * 16384, 16384)
        if "virtual_is_real" in on: return v.at(v.real(l) * v.cl, v.cl) if not self.packed(l) else v.at(l * v.cl, v.cl)
        u = None if plain or not self.packed(l) else v.unit(l)
        if u is None:
            b = v.at(v.real(l) * v.cl, v.cl)
            if len(b) < v.cl and "short_is_zeros" not in on: raise Bad("behind the end of the image")
            return b.ljust(v.cl, b"\0")
        at, n, size, first, ours = u; m = self.row(l); kind = u32(m, 0x30); k = (ours - first) * v.cl
        if kind not in (1, 2) and "any_format" not in on: raise Bad(f"compression format {kind}")      # for the units stored as they are too, as Windows
        if "place_in_container" in on:
            c = next(iter(v.map.values()))[1]; want = l & c - 1; u = self.by_place(l, want)
            if u is None: raise Bad("no unit for the cluster")
            at, n, size, k = u
        if "unit_is_cluster" in on: k = 0; size = v.cl
        b = self.units_read.get((at, n))
        if b is None:
            b = v.packed_bytes(l, at, n)
            if "first_range" in on:             # the data runs on behind the first range, where another file's clusters lie
                done = 0
                for a, size_ in (spans := v.spans((0, 0, m))):
                    if a <= at < a + size_: b = v.at(spans[0][0] + done + at - a, n); break
                    done += size_
            if n < size or "unpack_all" in on or "unit_is_cluster" in on:
                if kind == 1 or "any_format" in on: b = self.lz4(b, max(size, 1))
                elif kind == 2:
                    if "lz4_only" in on: raise Bad("compression format 2")
                    import zstandard
                    try: b = zstandard.ZstdDecompressor().decompress(b, max_output_size=size)
                    except zstandard.ZstdError as e: raise Bad(f"zstd: {e}")
            if len(self.units_read) > 2000: self.units_read.clear()
            self.units_read[at, n] = b
        return b[k:k + v.cl].ljust(v.cl, b"\0")

    def lz4(self, b, size):
        if fast and not self.on & {"keep_partial", "unit_is_cluster", "any_format"}:
            try: return fast.decompress(bytes(b), uncompressed_size=size).ljust(size, b"\0")
            except fast.LZ4BlockError as e: raise Bad(f"lz4: {e}")
        try: out = raw.unlz4(b, size)
        except (IndexError, struct.error) as e: out = b""
        if len(out) != size and not self.on & {"keep_partial", "unit_is_cluster", "any_format"}: raise Bad("lz4: wrong length")
        return out.ljust(size, b"\0")

    def row(self, l):
        c = next(iter(self.v.map.values()))[1]; return self.v.map[l >> c.bit_length()][2]

    def packed(self, l):
        v = self.v
        if not v.map: return False
        c = next(iter(v.map.values()))[1]; m = v.map.get(l >> c.bit_length()); return bool(m and u32(m[2], 0x14) & 2)

    def by_place(self, l, want):
        """the unit that a reader takes who counts every cluster of the container, used or not"""
        v = self.v; c = next(iter(v.map.values()))[1]; cid = l >> c.bit_length(); m = v.map[cid]; v.unit(l); size = u32(m[2], 0x34); i = 0
        while (h := v.packing.get((cid, i, 7))) is not None:
            a, ln = u64(h, 0x10), u64(h, 0x18)
            if a <= want * v.cl < a + ln:
                j = (want * v.cl - a) // size; ends = [u32(h, 0x20)] + [u32(h, u32(h, 0x38) + 4 * q) for q in range(u32(h, 0x34))]
                return v.packed_at(m, ends[j]), ends[j + 1] - ends[j], size, want * v.cl - a - j * size
            i += 1

    def runs(self, value, folder=None):
        """(size, valid, [(first cluster, count, place, flags, digests)])"""
        v, on, old = self.v, self.on, self.old
        late = old or u32(value, 0x2C) != 0x28
        if "late_layout" in on: late = False
        if "form_by_version" in on: late = self.minor < 7
        o = 0x34 if late else 0x30; size, valid = u64(value, o + 8), u64(value, o + 16); rows = []
        if old and "demand_owner" in on and raw.Node(value, 0).level:
            pages = [v.at(u64(r.value, 0) * 16384, 16384) for r in raw.Node(value, 0).rows]
            if any(u64(b, 0x18) != folder for b in pages): raise Bad("a page of another table")
        if old: return size, valid, [(u64(r.value, 0), u64(r.value, 8), u64(r.value, 16), 0x10, b"") for r in v.emb(value)]
        before = len(v.bad_pages); top = raw.Node(value, 0); places = []
        if "rows_in_record" in on and top.level: return size, valid, []
        if "demand_owner" in on and top.level:
            pages = []
            for r in top.rows: list(v.walk(v.ref(r.value, 0), None, pages))
            if any(u64(n.buf, 0x48) != folder for _, _, n, _ in pages): raise Bad("a page of another table")
        for r in v.embedded(value):
            if "run_24" in on and len(r.value) != 24: continue
            dig, n = bytes(r.value[24:]), u32(r.value, 20); w = 4 if v.cl == 4096 and v.roots[0][1] != 4 else 32      # of one cluster; a row that was cut keeps more of them
            if "exact_digests" in on and u16(r.value, 8) & 0x80 and len(dig) != n * w: raise Bad("the length of a run row")
            if u32(value, 8) & 2 and "always_enforced" not in on: dig = b""                                          # a wrong checksum does not stop the reading
            rows.append((u64(r.value, 12), n, u64(r.value, 0), u16(r.value, 8), dig[:n * w]))
            places.append(r.at)
        if len(v.bad_pages) > before and "skip_lost" not in on: raise Bad("a page of the run table is lost")
        if "first_run" in on: rows = rows[:1]
        if "stored_order" in on and not top.level: rows = [r for _, r in sorted(zip(places, rows))]
        if "runs_joined" in on or "stored_order" in on:
            at, out = 0, []
            for r in rows: out.append((at, *r[1:])); at += r[1]
            rows = out
        if "size_from_runs" in on: size = min(size, max((r[0] + r[1] for r in rows), default=0) * v.cl)
        return size, valid, rows

    def content(self, tables, number, size=None):
        """(size, sha256) of the run table with that number, what it lacks taken from the tables that it is based on"""
        on = self.on; cl = 16384 if self.old else self.v.cl; top = tables[number]; total = top[0] if size is None else size; chain, k, seen = [], number, set()
        while k in tables and k not in seen: seen.add(k); chain.append(tables[k][2]); k = tables[k][3]
        if "own_runs" in on: chain = chain[:1]
        if "from_newest" in on and number != min(tables): chain = [chain[0], tables[min(tables)][2]]
        self.budget -= total
        if self.budget < 0: raise Bad(f"a size of {total} bytes")       # a reader that takes other fields for sizes would hash zeros for hours
        place, stream = {}, number[0] == "stream"
        for l in reversed(chain):
            if "stream_runs_joined" in on and stream: at = 0; l = [(at := at + n, (at - n, n, *r))[1] for _, n, *r in l]
            for first, n, lcn, flags, dig in l:
                if "check_unwritten" in on and flags & 0x80: flags |= 0x10      # digests taken for a sign of written data
                for i in range(n):
                    if flags & 8:
                        if "cover_ignored" not in on: place.pop(first + i, None)
                    elif flags & 0x10 or "unwritten_read" in on or "hole_read" in on and flags & 0x20 or "stream_unwritten_read" in on and stream: place[first + i] = (lcn + i, dig[i * (len(dig) // n):(i + 1) * (len(dig) // n)] if dig else b"")
                    else: place.pop(first + i, None)
        h, zero = hashlib.sha256(), bytes(cl); valid = total if "valid_ignored" in on else min(top[1], total)
        for i in range(-(-total // cl)):
            k = i & (1 << 32) // cl - 1 if "offset_32" in on else i; left = min(cl, total - i * cl)
            if k not in place or i * cl >= valid: h.update(zero[:left]); continue
            b = self.cluster(place[k][0], "only_main_packed" in on and number != ("file", 0x1000))
            if (d := place[k][1]) and (self.verify or "digest_4" in on) and "no_data_check" not in on:
                try: self.match(b, d)
                except Bad:
                    if "zero_bad_data" not in on: raise
                    b = zero
            if (i + 1) * cl > valid: b = b[:valid - i * cl].ljust(cl, b"\0")
            h.update(b[:left])
        return total, h.hexdigest(), ()

    def match(self, b, d):
        if len(d) == 4 or "digest_4" in self.on: good = raw.crc32c(b) == d[:4]
        else: unit = 16384 if len(b) > 16384 else len(b); k = len(d) * unit // len(b); good = all(raw.DIGEST[{8: 2, 32: 4}.get(k, 2)](b[i * unit:(i + 1) * unit]) == d[i * k:(i + 1) * k] for i in range(len(b) // unit))
        if not good: raise Bad("the data does not match its checksum")

    # ---- a record
    def record(self, value, folder, kind):
        v, on, one = self.v, self.on, self.old; s = value[0x28:]
        o = {"type": kind, "size": None, "sha": (None, ()), "times": [u64(s, 0), u64(s, 24), u64(s, 8), u64(s, 16)], "nlink": None, "streams": {}, "snapshots": {}, "eas": {}, "target": None, "tag": None, "error": None, "label": None}
        if "times_swapped" in on: o["times"][0], o["times"][1] = o["times"][1], o["times"][0]
        if "times_seconds" in on: o["times"] = [t // 10**7 * 10**7 for t in o["times"]]
        if "unix_unsigned" in on: o["times"] = [((t - 116444736000000000) // 10**7 & 0xFFFFFFFF) * 10**7 + 116444736000000000 + t % 10**7 for t in o["times"]]
        if "unix_ns_64" in on: o["times"] = [(((t - 116444736000000000) * 100 + (1 << 63)) % (1 << 64) - (1 << 63)) // 100 + 116444736000000000 for t in o["times"]]
        size = u64(s, 0x40 if one else 0x30)
        if not one: o["nlink"] = u32(s, 0x70)
        tables, inline, streams, ea, rep, rows = {}, None, {}, {}, {}, []
        if "first_rows" in on and raw.Node(value, 0).level: rows = []
        else: rows = list(v.emb(value) if one else v.embedded(value))
        for a in rows:
            k = a.key; new = not one and u32(k, 8) in (0x80000001, 0x80000002)
            if not one and u32(k, 8) == 3:
                if u64(k, len(k) - 24) and len(a.value) >= 0xB0 and u32(a.value, 0) == 0x88: tables["stream", u64(k, 48)] = (*self.runs(a.value, folder), None)
                continue
            if "late_layout" in on and not new: raise Bad("an unknown row in the record")
            t = u16(k, 12) if new else u16(k, 8)
            if "later_types" in on and len(a.value) in (352, 400): continue
            piece = u32(k, 4)
            if t == 0x80 and len(a.value) >= 0xB0 and u32(a.value, 0) == 0x88:
                n, base = (u64(k, 16), u64(k, 24)) if new and len(k) >= 32 else (0x1000, None)
                if "last_table" in on: n = 0x1000
                tables["file", n] = (*self.runs(a.value, folder), ("file", base))
            elif t == 0x80 and not (new and len(k) >= 40): inline = a.value
            elif t == 0xE0: ea[piece] = bytes(a.value[12 if not piece else 0:])
            elif t == 0xC0 and "no_reparse" not in on and not (kind == "dir" and "link_in_row" in on): rep[piece] = bytes(a.value[0 if piece else 12:])
            elif t == 0xB0: streams.setdefault(units(bytes(k[16 if new else 12:])).strip("\0"), {})[piece] = bytes(a.value)
        if rep: self.reparse(rep[0] if "first_reparse_row" in on else b"".join(x for _, x in sorted(rep.items())), o)
        if self.split and "link_from_row" in on: o["target"] = None
        if self.split and "streams_in_row" in on: streams = {}
        if kind == "file":
            try:
                main = ("file", 0x1000)
                if self.split and "split_needs_runs" in on and main not in tables and not rep: raise Bad("no run table")
                if self.split and "older_map" in on and main in tables and tables[main][3] in tables: main = tables[main][3]
                if inline is not None and "inline_flags_zero" in on and u32(inline, 0x10): raise Bad("the flags of content in the record")
                if main in tables:
                    if "small_is_inline" in on and size < 2048: o["size"], o["sha"] = size, (hashlib.sha256(b"").hexdigest(), ())
                    else:
                        n, h, _ = self.content(tables, main); o["size"], o["sha"] = n, (h, ())
                elif inline is not None and u32(inline, 4): at = u32(inline, 4) + 4 if u32(inline, 4) < 0x3c else 0x3c; o["size"] = size; o["sha"] = (hashlib.sha256(bytes(inline[0x3C:0x3C + size])).hexdigest(), ())
                else: o["size"], o["sha"] = size, (hashlib.sha256(bytes(size)).hexdigest() if size < 1 << 26 else None, ())
                if "sizes_32" in on: o["size"] &= 0xFFFFFFFF
            except Bad as e: o["error"] = str(e)
        if "no_streams" not in on and not ("files_only" in on and kind == "dir"):
            try: self.streams(streams, tables, o)
            except Bad as e: o["error"] = str(e)
        if ea:
            b = ea[0] if "first_ea_row" in on else b"".join(x for _, x in sorted(ea.items())); at = 0
            while at + 8 <= len(b):
                step, nl, vl = u32(b, at), b[at + 5], u16(b, at + 6)
                if not step and not nl: break
                o["eas"][b[at + 8:at + 8 + nl].decode("latin-1")] = b[at + 9 + nl:at + 9 + nl + vl].hex()
                if "first_ea" in on or not step: break
                at += 9 + nl + vl if "ea_unaligned" in on else step
        return o

    def streams(self, streams, tables, o):
        on = self.on
        for name, parts in streams.items():
            head = parts.get(0)
            if head is None: continue
            fl = u32(head, 0); size = u64(head, 0x20)
            if fl & 0x0C000000 and "snapshot_is_stream" not in on:
                n = ("file", u64(head, 0x5C) if u64(head, 0x5C) else u64(head, 0x3C))
                if n not in tables: n = next((t for t in tables if t[0] == "file" and t[1] != 0x1000 and t[1] in {u64(head, i) for i in range(0x38, len(head) - 7)}), None)
                if n is None: raise Bad("no run table for the snapshot")
                o["snapshots"][name] = self.content(tables, n, o["size"] if "snapshot_file_length" in on else None if "snapshot_table_length" in on else size)
            elif fl & 0x10000000 and "reference_is_content" not in on and not fl & 0x0C000000:
                n = ("stream", u64(head, 0x3C))
                if "streams_by_length" in on: n = {x[0]: k for k, x in tables.items() if k[0] == "stream"}.get(size)
                if n not in tables: raise Bad("no run table for the stream")
                o["streams"][name] = self.content(tables, n)
            else:
                b = head[0x3C:] if "first_piece" in on else b"".join(x for _, x in sorted(parts.items()))[0x3C:]
                if fl & 0x0C000000: size = len(b)
                if self.old:
                    written = u64(head, 0x28)
                    if written < size and "stream_all_written" in on: raise Bad("a stream that is not written to its end")
                    b = b[:written].ljust(size, b"\0")
                o["streams"][name] = (size, hashlib.sha256(b[:size]).hexdigest(), ())

    def reparse(self, b, o):
        if "refuse_tags" in self.on and u32(b, 0) not in (LINK, MOUNT): raise Bad("an unknown reparse tag")
        tag = o["tag"] = u32(b, 0)
        if tag in (LINK, MOUNT):
            at, n = u16(b, 8), u16(b, 10); start = 20 if tag == LINK or "symlink_layout" in self.on else 16; o["target"] = units(b[start + at:start + at + n])
            if "join_target" in self.on: o["target"] = "\\" + o["target"].removeprefix("\\??\\")

    # ---- names
    def name(self, key):
        b, on = bytes(key[4:]), self.on; n = units(b)
        if "unit_by_unit" in on: n = "".join("\ufffd" if 0xD800 <= u16(b, i) < 0xE000 else chr(u16(b, i)) for i in range(0, len(b), 2))
        if "replace_half" in on: n = b.decode("utf-16-le", "replace")
        if "bytes_255" in on: n = n.encode("utf-8", "surrogatepass")[:255].decode("utf-8", "replace")
        if "trim" in on: n = n.rstrip(". ")
        return n

    def listing(self, only=None):
        """only: the folder whose content is wanted, others are left out"""
        v, on, out, homes = self.v, self.on, {}, {}; self.folders = {}
        todo = [(0x600, "/")]; self.split = False

        def table(oid):
            if oid not in homes: homes[oid] = self.table(oid)
            return homes[oid]
        while todo:
            oid, path = todo.pop(0)
            if oid not in v.objects: out[path] = {**self.empty("dir"), "error": "no such folder"}; continue
            try: rows = table(oid)
            except Bad as e: out[path] = {**self.empty("dir"), "error": str(e)}; continue
            own = next((r for r in rows if u16(r.key, 0) == 0x10 and len(r.value) > 0xA8), None)
            self.split = False
            try: o = self.record(own.value, oid, "dir") if own else self.empty("dir")
            except Bad as e: o = {**self.empty("dir"), "error": str(e)}
            o["size"] = o["nlink"] = None
            if path in out: path += "<2>"
            out[path] = o; self.folders[path] = (oid, rows)
            if "zero_tail" in on and any(u16(r.key, 0) == 0x30 and len(r.value) == 84 and u32(r.value, 0x40) & 0x10000000 and any(r.value[72:]) for r in rows): out[path]["error"] = "an entry of a folder is not as expected"; continue
            for r in rows:
                if len(r.key) < 2: continue      # only where an inner page is taken for a leaf
                if u16(r.key, 0) != 0x30:
                    if "every_row" in on: out[path.rstrip("/") + "/" + r.key[:20].hex()] = self.empty("file")
                    continue
                child = path.rstrip("/") + "/" + self.name(r.key)
                if "joined" in on: child = child.rstrip("/")
                if only and path.count("/") < 3 and not (only.startswith(child) or child.startswith(only)): continue
                short = u16(r.key, 2) == 2 if self.old else len(r.value) < 100
                if short and not u32(r.value, 0x40) & 0x10000000 and ("only_84" in on and len(r.value) != 84 or "only_72" in on and len(r.value) != 72): continue
                if short and (self.old or u32(r.value, 0x40) & 0x10000000 or "short_is_folder" in on): todo.append((u64(r.value, 0 if self.old else 8), child)); continue
                if "fold_ascii_all" in on: child = path.rstrip("/") + "/" + child[len(path.rstrip("/")) + 1:].upper()
                while child in out: child += "<2>"
                try: out[child] = self.file(r, oid, table, short)
                except (struct.error, IndexError, KeyError) as e:
                    if "row_area" not in on: raise
                    out[child] = {**self.empty("file"), "error": f"a name that is no more: {e}"}
                if set(self.name(r.key)) & {"/", "\\"} and "joined" not in on: out[child] = {**self.empty("file"), "error": "a separator in the name"}
        return self.labels, out

    def empty(self, kind): return {"type": kind, "size": None, "sha": (None, ()), "times": [None] * 4, "nlink": None, "streams": {}, "snapshots": {}, "eas": {}, "target": None, "tag": None, "error": None}

    def named(self):
        """the folders that a walk by names reaches"""
        if not hasattr(self, "reached"):
            v, todo = self.v, [0x600]; self.reached = {0x600}
            while todo:
                for r in v.rows(todo.pop()):
                    if u16(r.key, 0) == 0x30 and len(r.value) < 100 and u32(r.value, 0x40) & 0x10000000 and (k := u64(r.value, 8)) in v.objects and k not in self.reached: self.reached.add(k); todo.append(k)
        return self.reached

    def file(self, r, oid, table, short):
        on, value, home = self.on, r.value, oid; self.split = short
        try:
            if short:
                number, home = u64(value, 0), u64(value, 8)
                if "record_in_row" in on: raise Bad("no record in the name row")
                if "listing_folder" in on: home = oid
                if "named_homes" in on and home not in self.named(): raise Bad("no record")
                row = next((q.value for q in table(home) if u16(q.key, 0) == 0x40 and u64(q.key, 8) == number and (u64(q.key, 16) == home or "listing_folder" in on)), None) if home in self.v.objects else None
                if row is None and "listing_folder" in on: row = next((q.value for q in table(oid) if u16(q.key, 0) == 0x30 and len(q.value) > 100 and u64(q.value, 0x28 + 0x58) == number), None)
                if row is None: raise Bad("no record")
                value = row
            o = self.record(value, home, "file")
            if not self.old: o["rights"] = self.permissions(u64(next(q.value for q in table(oid) if u16(q.key, 0) == 0x10) if "parent_security" in on else value, 0x28 + 0x28))
            if short and "size_from_row" in on: n = u64(r.value, 0x38); o["size"] = n
            if not self.old:
                number = u64(value, 0x28 + 0x58); first = u64(value, 0x28 + 0x60) if len(value) > 0x90 else 0
                o["id"] = number if "number_alone" in on else (home, number) if "folder_and_number" in on else (home, number, r.key[4:] if not short else b"")
            else: home, number = u64(value, 0x50), u64(value, 0x58); o["id"] = number if "number_alone" in on else (oid if "folder_and_number" in on else home, number)
            return o
        except Bad as e: return {**self.empty("file"), "error": str(e)}
        except (struct.error, IndexError) as e: return {**self.empty("file"), "error": f"{type(e).__name__}: {e}"}

    def permissions(self, number):
        """(owner, access list) of the descriptor that a record names in the security table; a long one stands in several rows, told apart by the offset in their key"""
        if not hasattr(self, "security"):
            rows = {}; [rows.setdefault((u32(r.key, 12), u32(r.key, 8)), {}).__setitem__(u32(r.key, 4), bytes(r.value)) for r in self.table(0x530)]
            self.security = {k: b"".join(b for o, b in sorted(x.items()) if not o or "first_security_row" not in self.on)[12:] for k, x in rows.items()}
        b = self.security.get((number & 0xFFFFFFFF, number >> 32))
        if b is None: return None
        if "first_security_row" in self.on and u32(b, 16):      # as many entries as stand there
            acl = u32(b, 16); at, n = acl + 8, 0
            while n < u16(b, acl + 4) and at + u16(b, at + 2) <= len(b): at += u16(b, at + 2); n += 1
            b = b[:acl + 4] + struct.pack("<H", n) + b[acl + 6:]
        owner, acl = descriptor(b); return owner, frozenset() if acl is None and "no_list_is_empty" in self.on else acl

    # ---- asking for a name
    def fold(self, n):
        if not hasattr(self, "up"): b = b"".join(bytes(r.value) for r in self.table(7)[2:]); self.up = struct.unpack_from("<65536H", b)
        if "language_fold" in self.on: return n.upper()
        if "fold_ascii" in self.on: return "".join(c.upper() if c < "\x80" else c for c in n)
        if "exact_case" in self.on: return n
        b = n.encode("utf-16-le", "surrogatepass"); return b"".join(struct.pack("<H", self.up[u16(b, i)]) for i in range(0, len(b), 2)).decode("utf-16-le", "surrogatepass")

    def order(self, n):
        n = n if "plain_order" in self.on else n.lower() if "lower_order" in self.on else self.fold(n); b = n.encode("utf-16-le", "surrogatepass"); return [u16(b, i) for i in range(0, len(b), 2)]

    def ask(self, folder, n):
        """the stored name that a lookup in the folder gives, by halving as the key order allows; None when it finds none"""
        oid, rows = self.folders[folder]; own = next((r.value for r in rows if u16(r.key, 0) == 0x10), b""); exact = len(own) > 0x60 and self.sensitive(own) and "fold_always" not in self.on
        same = (lambda x: x) if exact else self.fold; by = {1: [], 2: []}; want = self.order(n)
        for r in rows:
            if u16(r.key, 0) == 0x30: by[u16(r.key, 2)].append(units(bytes(r.key[4:])))
        if exact or "fold_always" in self.on: return next((x for l in by.values() for x in l if same(x) == same(n)), None)
        for l in by.values():                       # records stand before short rows
            lo, hi = 0, len(l)
            while lo < hi:
                m = (lo + hi) // 2
                if same(l[m]) == same(n): return l[m]
                if self.order(l[m]) < want: lo = m + 1
                else: hi = m
        return None

    def descend(self, folder, n):
        """the stored name that a lookup gives when it goes down the tree. An inner key closes its page, and is a shortened name that may equal the first one of the next page but for the case: then that page has to be looked at too"""
        v, want = self.v, (0x30, self.order(n)); todo = [v.objref(v.objects[self.folders[folder][0]])]
        while todo:
            node = v.node(todo.pop(0))
            if not node.level:
                if (g := next((x for r in node.rows if u16(r.key, 0) == 0x30 and self.fold(x := units(bytes(r.key[4:]))) == self.fold(n)), None)) is not None: return g
                continue
            keys = [(u16(r.key, 0), self.order(units(bytes(r.key[4:])))) if len(r.key) > 3 else None for r in node.rows]; i = next(k for k, x in enumerate(keys) if x is None or want <= x)
            todo = [v.ref(node.rows[k].value, 0) for k in ([i, i + 1] if keys[i] == want and i + 1 < len(keys) and "one_path" not in self.on else [i])] + todo
        return None

    def sensitive(self, own): return bool(u32(own, 0x28 + 0x24) & 2)

    def object(self, oid):
        """whether the object table gives the object when it is asked by key, from the top"""
        v = self.v; ref = v.object_root
        while True:
            n = v.node(ref)
            if not n.level: return any(u64(r.key, 8) == oid for r in n.rows)
            keys = [u64(r.key, 8) if len(r.key) >= 16 else None for r in n.rows]
            if "smallest_key" in self.on: i = max((k for k, x in enumerate(keys) if x is None or x <= oid), default=0)
            elif "empty_is_smallest" in self.on: i = next((k for k, x in enumerate(keys) if x is not None and oid <= x), None)
            else: i = next(k for k, x in enumerate(keys) if x is None or oid <= x)
            if i is None: return False
            ref = v.ref(n.rows[i].value, 0)
