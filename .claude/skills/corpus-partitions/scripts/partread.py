#!/usr/bin/env python3
"""The catalog's own reader of partition tables: MBR with its extended partition, GPT with its backup and hybrid MBR, Apple partition map.

It works from the definitions of rules.md section 0 alone. Its answers are the lenient ones of rules.md section 7; what a strict reader reports is in
`errors`, each with the case whose broken rule the disk shows, or None where the catalog has no case for it. It gives the tally its facts and the wrong readers their right one. It confirms nothing:
another program has to read an image for that (readers.py). A "mistake" is a switch that makes this reader wrong in one way (mistakes.py).

Usage: partread.py IMAGE [--sector-size N] [--table gpt|mbr|apm] [--strict] [MISTAKE ...]
Prints the table, the disk's ID, one line per partition and the errors. Exit 2 when the table is refused. Python 3.9+, standard library."""
import struct
import sys
import zlib

EXT = {5, 0x0F, 0x85}
# IOApplePartitionScheme's driver types: in the packed form of old CDs an entry at a place divisible by 4 counts its blocks in the size that block 0 records
DRIVERS = {"Apple_Driver", "Apple_Driver43", "Apple_Driver43_CD", "Apple_Driver_ATA", "Apple_Driver_ATAPI", "Apple_Patches"}
FREE = {"Apple_Free", "Apple_Void", "Apple_Scratch", "Apple_Extra"}
MOST = 1 << 22          # bytes of one read: a field can ask for any number


class Hang(Exception):
    """The reader would go on without an end."""


class Refuse(Exception):
    """The reader finds no table, or gives up."""


class Disk:
    def __init__(self, path, sector):
        self.f, self.S = open(path, "rb"), sector
        self.size = self.f.seek(0, 2)
        self.total = self.size // sector

    def rd(self, off, n):
        n = min(n, MOST)
        if off < 0 or off >= self.size:
            return bytes(n)
        self.f.seek(off)
        b = self.f.read(n)
        return b + bytes(n - len(b))


class Table:
    """What was read. parts: {number: {"start", "size" (sectors), "type", "id", "name", "flags", ...}}, size None where only the start counts."""

    def __init__(self, kind):
        self.kind, self.parts, self.id, self.errors, self.refused, self.ebrs, self.facts = kind, {}, None, [], None, [], {}

    def add(self, n, start, size, **info):
        self.parts[n] = {"start": start, "size": size, "id": None, "name": None, "flags": None, **info}

    def bad(self, rule, text):
        self.errors.append((rule, text))

    def overlaps(self):
        end, who = 0, None
        for a, b, n in sorted((p["start"], p["start"] + p["size"], n) for n, p in self.parts.items() if p["size"]):
            if who is not None and a < end:
                self.bad(None, f"partitions {who} and {n} overlap")
            if b > end:
                end, who = b, n

    def drop_overlap(self):
        end = 0
        for n, p in sorted(self.parts.items(), key=lambda x: x[1]["start"]):
            if p["start"] >= end:
                end = p["start"] + (p["size"] or 0)
            else:
                del self.parts[n]

    def by_start(self):
        self.parts = {i: p for i, (_, p) in enumerate(sorted(self.parts.items(), key=lambda x: x[1]["start"]), 1)}

    def show(self, strict=False):
        if self.refused:
            return "error: " + self.refused
        if strict and self.errors:
            return "error: " + self.errors[0][1]
        return " ".join(f"{n}:{p['start']}+{'?' if p['size'] is None else p['size']}" for n, p in sorted(self.parts.items()))


def guid(b, big=False):
    h = (b if big else b[0:4][::-1] + b[4:6][::-1] + b[6:8][::-1] + b[8:16]).hex()
    return "-".join((h[:8], h[8:12], h[12:16], h[16:20], h[20:]))


def kind_of(d):
    b = d.rd(0, 512)
    return "apm" if b[:2] == b"ER" else "gpt" if any(b[450 + 16 * i] == 0xEE for i in range(4)) else "mbr"


def read(path, sector=512, mistakes=(), table=None):
    d = Disk(path, sector)
    with d.f:
        t = Table(table or kind_of(d))
        try:
            {"apm": apm, "gpt": gpt, "mbr": mbr}[t.kind](d, set(mistakes), t)
        except Refuse as e:
            t.parts, t.refused = {}, str(e)
        except Hang as e:
            t.parts, t.refused = {}, "hang: " + str(e)
        t.facts.update({"disk.sector": sector, "disk.sectors": d.total})
        return t


# ---- the Apple partition map ---------------------------------------------------------------------------------------------------------

def apm(d, m, t):
    b0, f = d.rd(0, 512), t.facts
    if b0[:2] != b"ER":
        raise Refuse("no driver descriptor record")
    bs, blocks = struct.unpack(">HI", b0[2:8])
    f.update({"apm.block": bs, "apm.blocks": blocks})
    if bs == 0 or bs % 512:
        if "use_block_size" in m:
            raise Refuse("crash: division by the block size")
        t.bad("PARTITIONS-GRD-APM-017", f"block size {bs} is not usable")
        bs = 512
    unit = bs
    if bs > 512 and d.rd(512, 2) == b"PM":      # the packed form: entries every 512 bytes, counted in 512-byte blocks
        f["apm.packed"] = True
        if "recorded_block_size" not in m:
            unit = 512
    if "always_512" in m:
        unit = 512

    def fields(e):
        return struct.unpack("<III" if "little_endian" in m else ">III", e[4:16])

    def text(e, off):
        raw = e[off:off + 160] if "text_runs_on" in m else e[off:off + 32]
        return raw.split(b"\0")[0].decode("latin-1")
    first = d.rd(unit, 512)
    if first[:2] != b"PM":
        raise Refuse("no map entry 1")
    count, _, mapsize = fields(first)
    own = next((e for e in (d.rd(n * unit, 512) for n in range(1, min(count, 300) + 1)) if e[:2] == b"PM" and text(e, 48) == "Apple_partition_map"), first)
    if "size_of_entry_1" not in m:
        mapsize = fields(own)[2]
    f.update({"apm.count": count, "apm.map_size": mapsize})
    impossible = count < 1 or count > d.size // unit or count > mapsize
    last = mapsize if impossible or {"by_map_size", "until_no_signature"} & m else count
    if impossible:
        if "loop_by_count" in m:
            raise Hang(f"a loop over {count} entries")
        t.bad("PARTITIONS-GRD-APM-016", f"map count {count} is not possible")
    if "at_most_256" in m:
        last = min(last, 256)
    if "below_256" in m and count >= 256:
        raise Refuse("a map of 256 entries or more")
    place = n = unused = 0
    behind = [k for k in range(count + 1, min(mapsize, count + 200) + 1) if d.rd(k * unit, 2) == b"PM"]
    f["apm.behind"] = len(behind)
    while n < min(last, 100000):
        n += 1
        e = d.rd(n * unit, 512)
        c, start, size = fields(e)
        if "count_of_each_entry" in m:
            last = c
        if e[:2] != b"PM":
            if {"until_no_signature", "stop_at_bad"} & m:
                break
            if n > count or impossible:
                if not {"ignore_signature"} & m:
                    continue
            elif "skip_bad" in m:
                place += "renumber" not in m
                continue
            else:
                t.bad(None, f"map entry {n} has no signature")
        elif c != count and n <= count:
            t.bad("PARTITIONS-DMG-APM-015", f"map entry {n} says {c} entries, the first {count}")
        kind, name = text(e, 48), text(e, 16)
        if "trim_names" in m:
            name = name.strip()
        data_start, data_count, status = struct.unpack(">III", e[80:92])
        if n == 1 and "skip_entry_1" in m or kind in FREE and "drop_free" in m or not status & 3 and "allocated_only" in m:
            continue
        place += 1
        number = place if {"drop_free", "renumber"} & m else n
        if size == 0:                            # a slot not in use: rules.md section 7 does not compare it
            unused += 1
            if "zero_length_refused" in m:
                raise Refuse(f"map entry {n} has length 0")
            if "zero_length_listed" not in m:
                place -= 1
                continue
        u = bs if unit == 512 and bs > 512 and n % 4 == 0 and kind in DRIVERS and "packed_all_512" not in m else unit
        if "signed" in m:
            start, size = [v - (1 << 32) if v >= 1 << 31 else v for v in (start, size)]
        at, length = start * u // d.S, size * u // d.S
        if "data_area" in m:
            at, length = (start + data_start) * unit // d.S, data_count * unit // d.S
        if "bytes_32" in m:
            at, length = (at * d.S & 0xFFFFFFFF) // d.S, (length * d.S & 0xFFFFFFFF) // d.S
        if "bound_by_record" in m:
            end = blocks * unit // d.S
            if at >= end:
                continue
            length = min(length, end - at)
        if at + length > d.total:
            t.bad("PARTITIONS-GRD-APM-018", f"partition {number} ends past the end of the disk")
            if "clip_end" in m:
                length = max(0, d.total - at)
            if "drop_past_end" in m:
                continue
        t.add(number, at, length if e[:2] == b"PM" or n > count else None, type=kind, name=name, flags=f"0x{status & 0xFF if 'status_low_byte' in m else status:x}",
              blocks=[start, size], unit=u, data_start=data_start, data_count=data_count, name_full=b"\0" not in e[16:48], type_full=b"\0" not in e[48:80])
    f["apm.unused"] = unused
    if "by_start" in m:
        t.by_start()
    if "drop_overlap" in m:
        t.drop_overlap()
    else:
        t.overlaps()


# ---- GPT -----------------------------------------------------------------------------------------------------------------------------

def mbr_entries(sec, m=()):
    """[(boot flag, type, start, size, the 16 bytes)] of the four entries of a boot sector."""
    out = []
    for i in range(4):
        e = sec[446 + 16 * i:462 + 16 * i]
        out.append((e[0], e[4], *struct.unpack(">II" if "big_endian" in m else "<II", e[8:16]), e))
    return out


def gpt_header(d, lba, m=(), backup=False, unchecked=False, t=None):
    """The header at `lba` with its entry array, or None when it is not valid. t: the Table that gets the broken rule."""
    h, S = d.rd(lba * d.S, d.S), d.S

    def no(rule, text):
        if t:
            t.bad(rule, f"the {'backup' if backup else 'primary'} header: {text}")
    if h[:8] != b"EFI PART":
        return no(None if backup else "PARTITIONS-DMG-GPT-033", "no signature")
    hs, crc = struct.unpack("<II", h[12:20])
    my, alt, first, last = struct.unpack("<QQQQ", h[24:56])
    arr, n, es, acrc = struct.unpack("<QIII", h[72:92])
    if "size_unbounded" in m and hs > S:
        raise Refuse(f"crash: a CRC over {hs} bytes of a buffer of {S}")
    if not 92 <= hs <= S:
        return no("PARTITIONS-GRD-GPT-032", f"size {hs}")
    if my != lba and "any_my_lba" not in m:
        return no(None, f"MyLBA {my} at {lba}")
    if "any_entry_size" in m:
        if es == 0:
            return None
    elif "entries_128" not in m and (es < 128 or es & (es - 1)):
        return no(None, f"entry size {es}")
    if "no_header_crc" not in m and zlib.crc32(h[:16] + (h[16:20] if "crc_with_own_field" in m else bytes(4)) + h[20:92 if "crc_92_bytes" in m else hs]) != crc:
        return no("PARTITIONS-CHK-GPT-035", "wrong CRC")
    if "array_at_lba_2" in m:
        arr = 2
    if "array_before_backup" in m and backup:
        arr = lba - (n * es + S - 1) // S
    size = n * es & 0xFFFFFFFF if "product_32" in m else n * es
    if arr * S >= d.size:
        if "read_error_is_fatal" in m:
            raise Refuse("the read of the entry array fails")
        return no(None, f"entry array at {arr}, past the end of the disk")
    if arr * S + size > d.size or size > MOST or not backup and arr >= 2 and arr < first < arr + -(-size // S):
        return no(None, f"an entry array of {size} bytes at {arr}")
    a = d.rd(arr * S, size)[:size]
    if "whole_sectors_crc" in m:
        a_ = d.rd(arr * S, -(-size // S) * S)
        if zlib.crc32(a_) != acrc:
            return no("PARTITIONS-CHK-GPT-036", "wrong CRC of the entries")
    if "no_array_crc" not in m and not unchecked and zlib.crc32(a) != acrc:
        return no("PARTITIONS-CHK-GPT-036" if arr == 2 or backup else "PARTITIONS-DMG-GPT-034", "wrong CRC of the entries")
    if "all_reserved" in m:
        a = d.rd(arr * S, max(size, 16384))
        n = len(a) // es
    return dict(my=my, alt=alt, first=first, last=last, arr=arr, n=n, es=es, guid=h[56:72], a=a, hs=hs, reserved=h[92:hs])


def gpt(d, m, t):
    S, f = d.S, t.facts
    sec = d.rd(0, 512)
    ents = mbr_entries(sec)
    ee = [e for e in ents if e[1] == 0xEE]
    real = {i: e for i, e in enumerate(ents, 1) if e[1] not in (0, 0xEE) and e[3]}

    def mbr_list(which):
        for i, e in which:
            t.add(i, e[2], e[3], type=f"0x{e[1]:x}", flags=f"0x{e[0]:x}")
    f.update({"mbr.signature": sec[510:512] == b"\x55\xaa", "mbr.ee": [str(i) for i, e in enumerate(ents, 1) if e[1] == 0xEE],
              "mbr.ee_size": ee[0][3] if ee else None, "mbr.ee_boot": bool(ee and ee[0][0] == 0x80), "mbr.real": [str(i) for i in real] or None})
    if "one_ee_alone" in m and (len(ee) != 1 or real) or "one_ee_from_1" in m and (len(ee) != 1 or ee[0][2] != 1) or "one_ee" in m and len(ee) > 1 \
            or "last_ee_from_1" in m and ee and ee[-1][2] != 1 or "ee_in_slot_1" in m and ents[0][1] != 0xEE or "ee_without_boot" in m and any(e[0] for e in ee) \
            or "ee_size_exact" in m and ee and ee[0][3] != min(d.total - 1, 0xFFFFFFFF):
        raise Refuse("the protective MBR is not as expected")
    if "real_is_mbr" in m and real:
        return mbr_list(real.items())
    if not ee:
        if "mbr_without_ee" in m:
            return mbr_list(real.items())
        t.bad(None, "no protective MBR")
    primary = gpt_header(d, 1, m, t=t)
    h = primary
    if "backup_first" in m:
        h = gpt_header(d, d.total - 1, m, True, unchecked=True) or primary
    elif "prefer_backup" in m and primary:
        h = gpt_header(d, primary["alt"], m, True) or primary
    other = None
    if primary:
        if primary["alt"] >= d.total:
            t.bad("PARTITIONS-DMG-GPT-038", f"AlternateLBA {primary['alt']} is past the end of the disk")
        else:
            other = gpt_header(d, primary["alt"], (), True, t=t)
        if "backup_required" in m and not other:
            raise Refuse("no valid backup")
        if "alternate_at_end" in m and primary["alt"] != d.total - 1:
            raise Refuse("AlternateLBA is not the last LBA")
    elif "primary_only" not in m:
        h = other = gpt_header(d, d.total - 1, m, True, t=t)
    if h is None:
        if not d.rd(S, 8).startswith(b"EFI PART") and not d.rd((d.total - 1) * S, 8).startswith(b"EFI PART"):
            t.bad("PARTITIONS-DMG-GPT-039", "a 0xEE entry and no header")
        if "mbr_fallback" in m:
            return mbr_list((i, e) for i, e in enumerate(ents, 1) if e[1])
        raise Refuse("no valid GPT")
    t.id = guid(h["guid"], "guid_big_endian" in m)
    f.update({"gpt.copy": "primary" if h is primary else "backup", "gpt.header_size": h["hs"], "gpt.reserved_set": any(h["reserved"]), "gpt.array": h["arr"], "gpt.entries": h["n"],
              "gpt.entry_size": h["es"], "gpt.alternate_at_end": max(h["alt"], h["my"]) == d.total - 1, "gpt.first_usable": h["first"], "gpt.last_usable": h["last"],
              "gpt.copies_differ": bool(primary and other and primary["a"] != other["a"]), "gpt.partial_sector": h["n"] * h["es"] % S != 0})
    f["gpt.old_header_at_end"] = d.rd((d.total - 1) * S, 8) == b"EFI PART"
    if primary:
        reserved = d.rd(h["arr"] * S + h["n"] * h["es"], max(0, 16384 - h["n"] * h["es"])) if h["arr"] == 2 else b""
        f["gpt.behind"] = any(reserved)
        f["gpt.other_at_2"] = h["arr"] != 2 and any(d.rd(2 * S, 128))
    es, n = (128, h["n"] * h["es"] // 128) if "entries_128" in m else (h["es"], h["n"])
    n = min([n, *([128] if "at_most_128" in m else []), *([255] if "at_most_255" in m else []), *([len(h["a"]) // es] if "product_32" in m else [])])
    used_slots, residue = [], 0
    for i in range(1, min(n, 1 << 16) + 1):
        e = h["a"][(i - 1) * es:i * es].ljust(128, b"\0")
        first, last, attr = struct.unpack("<QQQ", e[32:56])
        used = first != 0 if "used_by_lba" in m else any(e[:16])
        if not used:
            residue += any(e)
            if "stop_at_unused" in m:
                break
            continue
        used_slots.append(i)
        if "lba_32" in m:
            first, last = first & 0xFFFFFFFF, last & 0xFFFFFFFF
        size = last - first + 1
        if "one_sector_is_empty" in m and last <= first:
            continue
        if last < first:
            t.bad(None, f"entry {i} ends before it starts")
            size = size % (1 << 64) if "unsigned_size" in m else None
            if "drop_bad" in m:
                continue
        raw = h["a"][(i - 1) * es + 56:(i - 1) * es + 456] if "name_unbounded" in m else e[56:128]
        u = list(struct.unpack(f"<{len(raw) // 2}H", raw[:len(raw) // 2 * 2]))
        full, rest = 0 not in u, 0 in u and any(u[u.index(0):])
        if "name_whole_field" in m:
            while u and u[-1] == 0:
                u.pop()
        elif 0 in u:
            u = u[:u.index(0)]
        u = u[:35] if "name_35" in m else [x & 0x7F for x in u] if "name_ascii" in m else u
        u = u[:u.index(0)] if 0 in u and "name_ascii" in m else u
        lone = False
        try:
            struct.pack(f"<{len(u)}H", *u).decode("utf-16-le")
        except UnicodeDecodeError:
            lone = True
            if "utf16_strict" in m:
                raise Refuse("a name is not UTF-16")
        name = struct.pack(f"<{len(u)}H", *u).decode("utf-16-le", "surrogatepass")
        if "trim_names" in m:
            name = name.strip()
        if "known_types" in m and guid(e[:16]) not in ("0fc63daf-8483-4772-8e79-3d69d8477de4", "ebd0a0a2-b9e5-4433-87c0-68b6b72699c7") or "hide_bit_1" in m and attr & 2:
            continue
        if last >= d.total:
            t.bad("PARTITIONS-DMG-GPT-042", f"entry {i} ends past the end of the disk")
            if "drop_past_end" in m:
                continue
            if "clip_end" in m:
                size = d.total - first
        t.add(i & 0xFF if "number_8_bits" in m else i, first, size, type=guid(e[:16], "guid_big_endian" in m), id=guid(e[16:32], "guid_big_endian" in m), name=name,
              flags=f"0x{attr & 0xFFFFFFFF if 'attributes_32' in m else attr:x}", attr=attr, name_full=full, name_rest=rest, name_lone=lone)
    if "empty_is_no_table" in m and not used_slots:
        raise Refuse("no entry in use")
    if "empty_is_the_mbr" in m and not used_slots:
        return mbr_list((i, e) for i, e in enumerate(ents, 1) if e[1])
    f.update({"gpt.used": [str(i) for i in used_slots] or None, "gpt.gap": bool(used_slots) and len(used_slots) != max(used_slots), "gpt.residue": residue})
    if "by_start" in m:
        t.by_start()
    if "drop_overlap" in m:
        t.drop_overlap()
    else:
        t.overlaps()


# ---- MBR -----------------------------------------------------------------------------------------------------------------------------

def chs(b):
    """The LBA of a head, sector and cylinder on a disk of 255 heads and 63 sectors; -1 for a sector of 0."""
    sec = b[1] & 63
    return ((b[2] | (b[1] & 0xC0) << 2) * 255 + b[0]) * 63 + sec - 1 if sec else -1


def mbr(d, m, t):
    S, f = d.S, t.facts
    sec = d.rd(0, 512)
    f["mbr.signature"] = sec[510:512] == b"\x55\xaa"
    if not f["mbr.signature"]:
        t.bad("PARTITIONS-CHK-MBR-032", "no signature at bytes 510 and 511")
        f["mbr.unsigned"] = sum(bool(e[1]) for e in mbr_entries(sec)) or None
        if "no_signature" not in m:
            raise Refuse("no signature")
    ents = mbr_entries(sec, m)
    # a volume's boot sector (a jump and a BIOS parameter block) is no MBR when every slot in use ends past the disk (uefi-spec 5.2.1)
    jump = sec[0] == 0xE9 or sec[0] == 0xEB and sec[2] == 0x90
    if jump and int.from_bytes(sec[11:13], "little") in (512, 1024, 2048, 4096) and "no_disk_test" not in m:
        slots = [e for e in ents if e[1] and e[3]]
        if slots and all(e[2] + e[3] > d.total for e in slots):
            raise Refuse("a volume's boot sector, not an MBR")
    if "zero_type_overlap" in m:
        sized = [(i, e[2], e[2] + e[3]) for i, e in enumerate(ents, 1) if e[3]]
        for i, a, b in sized:
            for j, c, end in sized:
                if i < j and a < end and c < b:
                    raise Refuse(f"entries {i} and {j} overlap")
    t.id = "%08x" % struct.unpack(">I" if "id_big_endian" in m else "<I", sec[440:444])[0]
    if "ee_is_no_mbr" in m and any(e[1] == 0xEE for e in ents):
        raise Refuse("a 0xEE entry")
    if "gives_the_gpt" in m:
        other = read(d.f.name, S, (), "gpt")
        t.parts, t.id = other.parts, other.id
        return
    if "boot_00_or_80" in m and any(e[0] not in (0, 0x80) for e in ents):
        raise Refuse("a boot flag that is neither 00 nor 80")
    f["mbr.old_gpt"] = d.rd(S, 8) == b"EFI PART" and not any(e[1] == 0xEE for e in ents)
    if "empty_is_no_table" in m and not any(e[1] for e in ents):
        raise Refuse("no entry")
    ext_types = {5} if "only_05" in m else EXT
    used = {i: e for i, e in enumerate(ents, 1) if e[1] and e[3]}
    exts = {i: e for i, e in used.items() if e[1] in EXT}
    f.update({"mbr.slots": [str(i) for i in used] or None, "mbr.types": [f"0x{e[1]:x}" for e in used.values()] or None, "mbr.gap": bool(used) and len(used) != max(used),
              "mbr.boot_other": any(e[0] not in (0, 0x80) for e in ents), "mbr.ee": [str(i) for i, e in used.items() if e[1] == 0xEE] or None,
              "mbr.real": [str(i) for i, e in used.items() if e[1] != 0xEE] or None, "mbr.extended": len(exts), "mbr.ext_type": f"0x{[*exts.values()][0][1]:x}" if exts else None,
              "mbr.ext_slot": next(iter(exts), None), "mbr.ext_before_primary": bool(exts) and any(i > next(iter(exts)) for i in used if i not in exts),
              "mbr.primaries": len(used) - len(exts), "mbr.chs_other": any(chs(e[4][1:4]) != e[2] for e in used.values() if e[2] + e[3] < 1023 * 255 * 63 and S == 512)})
    chains = []

    def put(n, start, size, typ, boot, **more):
        if start + size == d.total and {"end_is_outside", "end_is_an_error"} & m:
            if "end_is_an_error" in m:
                raise Refuse(f"partition {n} ends past the end of the disk")
            size -= 1
        if "end_32" in m and (start + size) & 0xFFFFFFFF < start:
            return
        if start + size > d.total:
            t.bad("PARTITIONS-DMG-MBR-034" if start >= d.total else "PARTITIONS-GRD-MBR-033", f"partition {n} ends past the end of the disk")
            if "drop_past_end" in m or "clip_end" in m and start >= d.total:
                return
            if "clip_end" in m:
                size = d.total - start
        if "always_512" in m:
            start, size = start * 512 // S, size * 512 // S
        t.add(n, start, size, type=f"0x{typ:x}", flags=f"0x{boot:x}", **more)
    for i, (boot, typ, start, size, e) in enumerate(ents, 1):
        if typ == 0 and "stop_at_empty_slot" in m:
            break
        if typ == 0 or size == 0 or typ == 0xEE or start == 0 and "start_0_is_unused" in m or "known_types" in m and typ not in (7, 0x0B, 0x82, 0x83) and typ not in ext_types:
            continue
        if typ in ext_types:
            chains.append((start, size))
            continue
        if "use_chs" in m:
            start, size = chs(e[1:4]), chs(e[5:8]) - chs(e[1:4]) + 1
        if "signed" in m:
            start, size = [v - (1 << 32) if v >= 1 << 31 else v for v in (start, size)]
        put(i, start, size, typ, ents[0][0] if "boot_of_slot_1" in m else boot)
    if "by_start" in m:
        t.by_start()
    spans = sorted((e[2], e[2] + e[3], i) for i, e in used.items() if e[1] != 0xEE)
    for (a, b, i), (c, _, j) in zip(spans, spans[1:]):
        if c < b and a:
            t.bad(None, f"entries {i} and {j} overlap")
    if len(exts) > 1:
        t.bad(None, "two extended partitions")
        if "first_extended_only" in m:
            chains = chains[:1]
    number = 5 if "after_the_primaries" not in m else max([0, *t.parts]) + 1
    for base, size in chains:
        if base + size > d.total:
            t.bad("PARTITIONS-GRD-MBR-031", "the extended partition ends past the end of the disk")
            if "drop_extended_past_end" in m:
                continue
        if base == 0:
            t.bad("PARTITIONS-GRD-MBR-028", "the extended partition starts at LBA 0")
            if "extended_at_0" not in m:
                continue
        number = chain(d, m, t, base, size, number, ext_types, put)
    if exts:
        f.update({"chain.ebrs": len(t.ebrs), "chain.backward": any(b < a for a, b in zip(t.ebrs, t.ebrs[1:])), "chain.logicals": sum(n > 4 for n in t.parts)})
    if "logical_by_start" in m:
        logical = sorted((p for n, p in t.parts.items() if n > 4), key=lambda p: p["start"])
        t.parts = {**{n: p for n, p in t.parts.items() if n < 5}, **dict(enumerate(logical, 5))}
    if "drop_overlap" in m:
        t.drop_overlap()


def chain(d, m, t, base, extsize, number, ext_types, put):
    """Follow the boot records of the extended partition at `base`; the next free number."""
    f, queue, seen, hops = t.facts, [base], set(), 0
    endless = {"no_loop_check", "extended_at_0"} & m
    while queue:
        pos = queue.pop(0)
        if pos in seen and not endless:
            t.bad("PARTITIONS-GRD-MBR-028", f"the chain comes back to {pos}")
            break
        seen.add(pos)
        hops += 1
        if endless and hops > 1000:
            raise Hang(f"a chain without an end, {len(t.parts)} partitions so far")
        if hops > 5000 or "few_logicals" in m and number > 63:
            break
        sec = d.rd(pos * (512 if "always_512" in m else d.S), 512)
        if sec[510:512] != b"\x55\xaa":
            t.bad(None, f"the boot record at {pos} has no signature")
            if "no_ebr_signature" not in m:
                break
        t.ebrs.append(pos)
        es = mbr_entries(sec, m)
        data = [(i, e) for i, e in enumerate(es, 1) if e[1] and e[1] not in EXT and e[3]]
        links = [(i, e) for i, e in enumerate(es, 1) if e[1] in ext_types and e[3]]
        if any(any(e[4]) for e in es[2:]):
            t.bad(None, f"the boot record at {pos} uses entry 3 or 4")
        if len(links) > 1:
            t.bad(None, f"the boot record at {pos} has two links")
        if data and links and links[0][0] < data[0][0]:
            t.bad(None, f"the boot record at {pos} has the link before the partition")
        f["chain.link_types"] = sorted({*(f.get("chain.link_types") or []), *(f"0x{e[1]:x}" for _, e in links)})
        f["chain.empty_record"] = f.get("chain.empty_record", False) or bool(links and not data)
        f["chain.no_logical"] = not data and not links and len(t.ebrs) == 1
        if "two_entries" in m:
            data, links = [x for x in data if x[0] < 3], [x for x in links if x[0] < 3]
        if "by_position" in m:
            data, links = [(1, es[0])] if es[0][3] else [], [(2, es[1])] if es[1][2] else []
        if "stop_at_empty_record" in m and not data:
            break
        if "empty_record_counts" in m and not data:
            t.add(number, pos, 0, type="0x0", flags="0x0")
            number += 1
        for slot, (boot, typ, start, size, _) in data:
            if start == 0:
                t.bad(None, f"the partition of the boot record at {pos} starts at the record")
                if "drop_start_0" in m:
                    number += 1
                    continue
            first = (base if "start_from_extended" in m else pos) + start
            if "lba_32" in m:
                first &= 0xFFFFFFFF
            if first + size > base + extsize:
                t.bad(None, f"partition {number} ends past the extended partition")
                if "clip_end" in m:
                    size = max(0, base + extsize - first)
            put(number, first, size, typ, 0 if "no_logical_boot" in m else boot, ebr=pos, relative=start, slot=slot)
            number += 1
        if "only_first_record" in m:
            break
        links = links[-1:] if "last_link" in m else links if "all_links" in m else links[:1]
        for slot, e in links:
            new = (pos if "link_from_record" in m else base) + e[2]
            if not base <= new < base + extsize:
                t.bad("PARTITIONS-GRD-MBR-029", f"the link of the boot record at {pos} leaves the extended partition")
                if "bad_link_drops_all" in m:
                    t.parts = {n: p for n, p in t.parts.items() if n < 5}
                    return number
                if "follow_outside" not in m:
                    continue
            if "forward_only" in m and new <= pos:
                continue
            nxt = mbr_entries(d.rd(new * d.S, 512))
            need = max([x[2] + x[3] for x in nxt if x[1] and x[1] not in EXT and x[3]] or [0])
            f["chain.link_small"] = f.get("chain.link_small", False) or bool(need) and e[3] < need
            f["chain.link_large"] = f.get("chain.link_large", False) or e[2] + e[3] > extsize
            if "link_size_bounds" in m and (e[3] < need or e[2] + e[3] > extsize):
                continue
            queue.append(new)
    return number


def main():
    args, sector, table = sys.argv[1:], 512, None
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    if "--sector-size" in args:
        i = args.index("--sector-size")
        sector = int(args[i + 1])
        del args[i:i + 2]
    if "--table" in args:
        i = args.index("--table")
        table = args[i + 1]
        del args[i:i + 2]
    t = read(args[0], sector, [a for a in args[1:] if a != "--strict"], table)
    print(t.kind, t.id, t.show("--strict" in args))
    for n, p in sorted(t.parts.items()):
        print(n, " ".join(f"{k}={ascii(v)}" for k, v in p.items() if v is not None))
    for rule, text in t.errors:
        print(f"error: {rule}: {text}" if rule else f"error: {text}")
    return 2 if t.refused else 0


if __name__ == "__main__":
    sys.exit(main())
