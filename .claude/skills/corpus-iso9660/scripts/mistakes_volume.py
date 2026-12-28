"""The mistakes of careless readers that the valid images of descriptors, large files, small blocks, boot catalogs and sessions show; mistakes.py says how they are written. Imported by it, not run."""
from mistakes import BLOCK, BOOTED, DATED, OPENED, PRIMARY, RECORD17, SIZE, START, UNITS, WHOLE, m, of, refusing

PLAIN, BOOT = "iso9660-volume-dates", "iso9660-boot-single"

# ---- descriptors

of("VD-002", m("partition-table-first", "reads the descriptors at the start of the partition that the system area names", (START, START + "        if self.at(510, 2) == b\"\\x55\\xaa\" and self.at(450, 1) != b\"\\0\":\n            self.start = self.le32(454) // 4\n"), sibling=PLAIN))
of("VD-003", m("first-sector-is-the-primary", "takes the descriptor at sector 16 for the primary one", (PRIMARY, "        self.pvd = (self.start + 16) * SECTOR\n"), sibling=PLAIN))
of("VD-004", m("partition-location-added", "counts the blocks of the tree from the partition that a descriptor names", (BLOCK, BLOCK + "        d.moved = next((d.le32(o + 72) for o, t, v in d.vds if t == 3), 0)\n"),
               ("        d, o = tree.d, (ext + xar) * tree.bs\n", "        d, o = tree.d, (ext + xar + tree.d.moved) * tree.bs\n"), sibling=PLAIN))
of("VD-005", refusing("one-primary-descriptor", "refuses a second primary descriptor", "len(d.primaries) > 1", sibling=PLAIN))
of("VD-006", m("identifiers-end-with-their-filler", "reads an identifier up to its filler, two blanks or a zero byte, and so over the end of a full field",
               ('    return d.at(o, n).rstrip(b" \\0").decode("utf-8", "backslashreplace")\n', '    return re.split(rb"  |\\0", d.at(o, 2048))[0].rstrip(b" ").decode("utf-8", "backslashreplace")\n'), sibling="iso9660-boot-single"))
of("VD-007", m("label-in-capitals", "gives the label in capitals, as the standard has it", (DATED, DATED + '    out["label"] = out["label"].upper()\n'), sibling=BOOT))
UNSET = "    for o in DATES.values():\n        b = d.at(d.pvd + o, 17)\n        if {}:\n            raise Refused('no date')\n    return d\n"
of("VD-008", m("digits-0-are-a-date", "makes a date of sixteen digits 0 when it opens the disc, and fails", (OPENED, OPENED.replace("    return d\n", UNSET.format("b[4:6] == b'00'"))), sibling=PLAIN))
of("VD-009", refusing("image-as-long-as-the-volume", "refuses an image that is longer than the volume", "d.n > d.le32(d.pvd + 80) * d.le16(d.pvd + 128)", sibling=PLAIN))
of("VD-011", refusing("reserved-byte-is-0", "refuses a primary descriptor with a value in its reserved byte", "d.b[d.pvd + 882]", sibling=PLAIN))
of("VD-012", refusing("one-terminator", "refuses a descriptor behind the terminator", "d.vds[-1][1] == 255 and d.at(d.vds[-1][0] + SECTOR + 1, 5) == b'CD001'", sibling=PLAIN))
of("VD-013", m("eight-descriptors", "reads the eight sectors from 16 on and refuses a set without a terminator there", ("k < start + 16 + 256:", "k < start + 16 + 8:"), (OPENED, OPENED.replace("    return d\n", "    if not d.terminated:\n        raise Refused(d.refusal)\n    return d\n")), sibling=PLAIN))
of("VD-014", m("volume-zone-unsigned", "takes the zone of a volume date for a number without a sign", ('int(t[14:16]), struct.unpack("b", b[16:17])[0])', "int(t[14:16]), b[16])"), sibling=BOOT))
of("VD-015", m("zero-bytes-are-no-digits", "reads the digits of the volume dates when it opens the disc, and fails on zero bytes", (OPENED, OPENED.replace("    return d\n", UNSET.format("not b[:16].isdigit()"))), sibling=BOOT))
of("VD-016", refusing("terminator-of-zeros", "takes no terminator with a value behind its version", "any(any(d.at(o + 7, 2041)) for o, t, v in d.vds if t == 255)", sibling=PLAIN))
of("VD-017", refusing("nothing-but-CD001", "takes a sector behind the terminator with another identifier for damage", "d.at(d.vds[-1][0] + SECTOR + 1, 5) not in (bytes(5), b'CD001') and not d.at(d.vds[-1][0] + SECTOR, 1)[0]", sibling="iso9660-boot-single"))

# ---- files

of("VD-010", m("byte-offset-of-32-bits", "counts a byte offset in 32 bits", ("            if not r.fus or not r.gap:\n                out.append((at * self.bs, left))\n", "            if not r.fus or not r.gap:\n                out.append((at * self.bs & 0xFFFFFFFF, left))\n"), sibling=PLAIN))
of("FILE-006", m("size-is-signed", "reads the length as a number with a sign", ("                if o + k > d.n:\n", "                if k & 1 << 31:\n                    raise ValueError(\"a negative length\")\n                if o + k > d.n:\n"), sibling=PLAIN))
of("FILE-007", m("rounded-up-in-32-bits", "rounds the length up to blocks in 32 bits, and gives as many", ("                if o + k > d.n:\n", "                k = min(k, (k + 2047 & 0xFFFFFFFF) // 2048 * 2048)\n                if o + k > d.n:\n"), sibling=PLAIN))
of("FILE-008", m("last-section-alone", "keeps the last record of a name", (WHOLE, WHOLE.replace("n.recs:", "n.recs[-1:]:")), (SIZE, SIZE.replace("sum(r.size for r in n.recs)", "n.last.size")), sibling=PLAIN))

# ---- blocks of 512 bytes

of("BLOCK-001", m("extents-begin-with-a-sector", "rounds the place of a file down to its sector", ("            if not r.fus or not r.gap:\n                out.append((at * self.bs, left))\n", "            if not r.fus or not r.gap:\n                out.append((at * self.bs // SECTOR * SECTOR, left))\n"), sibling=PLAIN))
of("XAR-002", m("attribute-record-of-one-block", "passes over one block for an attribute record", (WHOLE, WHOLE.replace("r.ext + r.xar", "r.ext + min(r.xar, 1)")), sibling=PLAIN))
of("INTERLEAVE-005", m("units-in-sectors", "counts the file unit and the gap in sectors", (UNITS, UNITS + "                pass\n            else:\n                w = SECTOR // self.bs\n                for k in range(0, left, r.fus * SECTOR):\n                    out.append(((at + k // (r.fus * SECTOR) * (r.fus + r.gap) * w) * self.bs, min(left - k, r.fus * SECTOR)))\n                continue\n            if True:\n"), sibling=PLAIN))
of("DIR-004", m("records-end-with-the-block", "takes a record that runs over a block's end for damage", ("or o % SECTOR + self.len > SECTOR\n", "or o % 512 + self.len > (512 if d.le16(d.pvd + 128) == 512 else 2048)\n"), sibling=PLAIN))

# ---- boot catalogs

COUNTED = "            if last:\n                break\n"
HEADED = '            elif e[0] in (0x88, 0) and any(e) and not out["headers"]:\n'
SECTIONS = '            if e[0] in (0x90, 0x91):\n                plat, left, last = e[1], struct.unpack("<H", e[2:4])[0], e[0] == 0x91\n'
FOR_ENTRIES = '    for e in b["entries"] if b else []:\n'
MADE = "        size = FLOPPY.get(media) or count * 512\n"
MEDIA = 'media, count, lba = e[1] & 15, struct.unpack("<H", e[6:8])[0], struct.unpack("<I", e[8:12])[0]'
MORE = "                more = e[1] & 0x20\n                while more:\n"
of("ELTORITO-001", m("zeros-are-an-entry", "takes the zeros behind the default entry for a further one", (HEADED, '            elif len(out["entries"]) == 1 and not out["headers"]:\n'), sibling="iso9660-boot-direct-entries"))
of("ELTORITO-002", m("any-boot-record", "takes every boot record for El Torito's", (' and b[7:39].rstrip(b"\\0") == b"EL TORITO SPECIFICATION"', ""), sibling=PLAIN))
of("ELTORITO-003", m("indicator-not-read", "says of every entry that it can boot", ('"bootable": e["indicator"] == 0x88', '"bootable": True'), sibling=BOOT))
of("ELTORITO-004", m("not-0-is-bootable", "takes every indicator but 0 for bootable", ('"bootable": e["indicator"] == 0x88', '"bootable": e["indicator"] != 0'), sibling=BOOT))
of("ELTORITO-005", m("boot-image-in-blocks", "rounds a boot image up to blocks of 2048 bytes", ('        size = FLOPPY.get(media) or count * 512\n', '        size = FLOPPY.get(media) or -(-count // 4) * 2048\n'), sibling="iso9660-boot-direct-entries"))
of("ELTORITO-007", m("empty-image-is-damage", "fails on an entry that loads nothing", ("        elif media == 0 and count == 0:\n            size = 0\n", ""), ('        fails = "the image leaves the disc" if e["offset"] + e["bytes"] > d.n else None\n', '        fails = "the image leaves the disc" if e["offset"] + e["bytes"] > d.n or not e["bytes"] else None\n'), sibling=BOOT))
of("ELTORITO-008", m("floppy-by-its-sector-count", "takes the sector count for the length of a floppy's image", (MADE, "        size = count * 512\n"), sibling=BOOT))
of("ELTORITO-009", m("hard-disk-by-its-sector-count", "takes the sector count for the length of a hard disk's image", ("        if media == 4:", "        if media == 99:"), sibling=BOOT))
of("ELTORITO-010", m("segment-is-the-address", "gives the load segment for the address", ('(e["segment"] or 0x7C0) * 16', '(e["segment"] or 0x7C00)'), sibling=BOOT))
of("ELTORITO-011", m("always-x86", "says x86 of every entry", ('{"platform": e["platform"]', '{"platform": 0'), sibling=BOOT))
of("ELTORITO-014", m("second-header-is-an-entry", "reads one section header, and what follows its entries as entries too", (COUNTED, '            if out["headers"] and any(e):\n                out["entries"].append(self.boot_entry(at, plat, "section", 1))\n                at += 32\n                continue\n' + COUNTED), sibling=BOOT))
of("ELTORITO-015", m("every-record-that-is-not-zero", "takes every record that is not zero for an entry, whatever the headers count", (COUNTED, '            if last and any(e):\n                out["entries"].append(self.boot_entry(at, plat, "section", len(out["headers"])))\n                at += 32\n                continue\n' + COUNTED), sibling=BOOT))
of("ELTORITO-016", m("passes-over-indicator-0", "passes over an entry that cannot boot, and the numbers behind it shift", (FOR_ENTRIES, '    for e in [e for e in b["entries"] if e["indicator"]] if b else []:\n'), sibling=BOOT))
of("ELTORITO-017", m("whole-media-byte", "compares the whole byte with the media types", (MEDIA, MEDIA.replace("e[1] & 15", "e[1]")), sibling=BOOT))
of("ELTORITO-018", m("one-extension", "passes over one extension of an entry", (MORE, MORE + "                    if x[\"extensions\"]:\n                        break\n"), sibling=BOOT))
of("ELTORITO-019", m("catalog-of-one-sector", "reads the first sector of the catalog", ("        while at + 32 <= self.n:\n            e = self.at(at, 32)\n", "        while at + 32 <= cat + SECTOR:\n            e = self.at(at, 32)\n"), sibling=BOOT))
of("ELTORITO-020", m("images-are-files", "takes a boot image for a file of the tree and passes over one that is in no folder", (FOR_ENTRIES, '    at = {n.last.ext * SECTOR for t in d.trees.values() for n in t.listing().values() if not n.dir}\n    for e in [e for e in b["entries"] if e["offset"] in at] if b else []:\n'), sibling=BOOT))
of("ELTORITO-021", m("entries-by-their-address", "keeps the entries by the address of their image, one for each", (FOR_ENTRIES, '    for e in {e["lba"]: e for e in b["entries"]}.values() if b else []:\n'), sibling=BOOT))
of("ELTORITO-022", m("a-header-has-an-entry", "reads one entry at least behind each header", (SECTIONS, SECTIONS.replace('struct.unpack("<H", e[2:4])[0], ', 'max(1, struct.unpack("<H", e[2:4])[0]), ')), sibling=BOOT))
of("ELTORITO-023", m("last-boot-record", "takes the last boot record of the set", (RECORD17, "        o = next((o for o, t, v in reversed(self.vds) if t == 0), 0)\n"), ("o = next((o for o, t, v in self.vds if torito(self.at(o, 75))), None)", "o = None"), sibling=BOOT))
of("ELTORITO-024", m("boot-images-inside-the-volume", "refuses a boot image behind the volume space", ('e["offset"] + e["bytes"] > d.n', 'e["offset"] + e["bytes"] > d.le32(d.pvd + 80) * d.le16(d.pvd + 128)'), sibling=BOOT))
of("ELTORITO-025", m("headers-until-the-last", "waits for a header marked as the last, and calls the catalog damaged without one", (BOOTED, BOOTED + '    if b and b["headers"] and not b["headers"][-1]["final"]:\n        return {"fails": "no last header"}\n'), sibling="iso9660-boot-many"))
of("ELTORITO-026", m("boot-image-by-the-volume's-blocks", "multiplies the address of a boot image by the volume's block size", ("        at = lba * SECTOR\n", "        at = lba * self.le16(self.pvd + 128)\n"), sibling=BOOT))
of("ELTORITO-027", m("entries-behind-a-header-only", "reads no entry behind the default one without a header", (HEADED, "            elif False:\n"), sibling="iso9660-boot-many"))

# ---- sessions

ONE = "iso9660-volume-dates"
of("SESSION-001", m("first-session", "reads sector 16", (START, "        self.start = 0\n"), sibling=ONE))
of("SESSION-002", m("newest-set-by-a-search", "takes the last descriptor set that a search over the disc finds, at whatever place", (START, """        k = 16
        while (k + 1) * SECTOR <= self.n:
            if self.at(k * SECTOR, 6) == b"\\1CD001" and k >= 48:
                self.start = k - 16
                break
            k += 1
        else:
            self.start = 0
"""), sibling=ONE))
of("SESSION-003", m("one-step", "goes one session on from the first", (START, "        self.start = self.sessions[1] if len(self.sessions) > 1 else 0\n"), sibling="iso9660-session-boot-both"))
of("SESSION-004", m("next-session-behind-the-volume", "looks for the next session where the volume before it ends, and keeps the one that it has", (START, """        self.start = 0
        while True:
            p = self.primary_at(self.start)
            at = self.start + self.le32(p + 80)
            if self.primary_at(at) is None:
                break
            self.start = at
"""), sibling=ONE))
of("SESSION-005", m("tree-by-the-first-session", "chooses the tree by the descriptors of the first session, and reads it there", (OPENED, OPENED.replace("    return d\n", "    first = Disc(path, 0)\n    if 'joliet' in first.trees:\n        d.trees['joliet'] = first.trees['joliet']\n        d.trees['plain'].rr = False\n    return d\n")), sibling="iso9660-session-three"))
of("SESSION-006", m("boot-record-of-the-first-session", "reads the boot record at sector 17 of the disc", (RECORD17, "        o = 17 * SECTOR\n"), sibling=BOOT))
of("SESSION-007", refusing("sector-16-first", "looks for a volume at sector 16 of the disc before it goes to a session", "d.at(16 * SECTOR + 1, 5) != b'CD001'", sibling="iso9660-session-three"))
