"""The mistakes of careless readers that the Rock Ridge and SUSP images show, valid and broken; mistakes.py says how they are written. Imported by it, not run."""
from mistakes import ALL, OFFSET, SIBLING, m, of

BEFORE = set(ALL)

MKISOFS, XORRISO = "iso9660-volume-udf-bridge", "iso9660-zisofs-v1"   # Rock Ridge discs of the two writers with none of these forms

# ---- lines that several of them change
FOUND = "                r.entries.append(e)\n"
FIRST = "        return next((e for e in self.entries if e.sig == sig and e.known), None)\n"
EVERY = "        return [e for e in self.entries if e.sig == sig and e.known]\n"
SP_AT = "        for at in (0, 14):\n"
SP_IS = ' and b[4:6] == b"\\xbe\\xef":\n'
NO_SP = "        if self.sp is None:\n            return\n        self.system_use(dot, first=True)\n"
RIDGE = "        self.rr = any(x in RRIP for x in self.er) or any("
BY_TEXT = " or any(e.b[8:].startswith(RRIP) and e.len != 8 + sum(e.b[4:7]) for e in dot.entries if e.sig == \"ER\")"
XA_THERE = "        if self.skip == 0 and xa and not entry and r.end - r.su >= 14:\n"
XA_NOT = "        return 0 if self.xa and self.skip == 14 and entry and not xa else self.skip\n"
CUT = "                if ln < 4 or o + ln > end:\n"
AFTER_ES = "                elif e.sig not in SUSP_OWN and chosen is not None and self.er:\n"
MORE = "                    more.append(e)\n"
ENDS = '                if e.sig == "ST":\n                    stop = True\n'
MOST = "            if not more or len(r.areas) > MOST_AREAS:\n"
AREA = '            loc, _, off, _, ln, _ = struct.unpack("<IIIIII", '
PLACE = "            o = loc * self.bs + off\n"
END = "            end = o + ln\n"
AGAIN = "            if (o, end) in seen or end > d.n:\n"
NAMED = "            if n:                                              # an empty one names nothing: the identifier does\n"
CUTS = '        if self.kind == "enhanced" or r.dir:\n            return s\n'
NM_LESS = "            if e.len < 5 or e.b[4] & 0x26:\n                continue\n"
NM_TEXT = '            got, out = True, out + e.b[5:].split(b"\\0")[0]\n'
NM_LAST = "            if not e.b[4] & 1:\n                break\n        return out if got else None\n"
HIDDEN = '                if self.rr and r.first("RE") and self.moved(f, r):\n'
NAME = "                name = self.shown(r)\n"
PATH = '                node = Node(at.path.rstrip("/") + "/" + name, name, group, holder=f)\n'
CHILD = "                cl = self.placed(f, r) if self.rr else None\n"
SOUND = '                if self.rr and (unread(r) or any(short(e) for e in r.every("TF"))):\n'
HAS_CL = "                if cl and len(cl.b) >= 12:\n"
CL_AT = '                    loc = struct.unpack("<I", cl.b[4:8])[0]\n'
CL_DIR = "                    node.dir = self.dir_at(loc)\n"
CL_BAD = "                    if node.dir is None or loc in above:\n"
CL_SAYS = '                        node.error = "relocated"\n'
SELF = '            if r.fault or r.id in (b"\\0", b"\\1"):\n                continue\n            last ='
OF_CL = "        return cls[0] if cls else None\n"
OF_TWO = "        for e in cls if len(cls) > 1 else []:\n"
LAST = "        r = n.last\n        if n.dir and self.rr:\n"
OWN = "            r = n.dir.own() or r\n"
PX = "        if px and px.len >= 20:                                # a short one: the fields that it holds\n"
FIELDS = '            v = [struct.unpack("<I", px.b[k:k + 4])[0] for k in range(4, px.len - 7, 8)] + [None] * 3\n'
FLAG = "            if isdir != (mode & 0o170000 == 0o040000) or mode & 0o170000 not in TYPES:"
KIND = '            out["type"] = TYPES[mode & 0o170000]\n'
PUTS = "            out.update(mode=mode, nlink=v[1], "
PN = '        pn = r.first("PN")\n'
HI_LO = '            hi, lo = struct.unpack("<I", pn.b[4:8])[0], struct.unpack("<I", pn.b[12:16])[0]\n'
DEVICE = '            out["rdev"] = [hi, lo] if hi else [lo >> 8 & 0xFFF, lo & 0xFF | lo >> 12 & 0xFFF00]\n'
NONE = '            out["rdev"] = [0, 0]\n'
TFS = '        for tf in r.every("TF"):\n'
WHOLE_TF = "stamps(tf) if not short(tf) else []:\n"
STAMP = 'date17(raw) if tf.b[4] & 0x80 else date7(raw)\n'
MODIFIED = '        if out["times"].get("modify"):\n            out["mtime"] = out["times"]["modify"]\n'
LINK = '        if out["type"] == "symlink":\n            out["target"] = target(r)\n'
SF = '        e = n.last.first("SF") if self.rr else None\n'
SF_SIZE = '        return struct.unpack("<I", e.b[4:8])[0] << 32 | struct.unpack("<I", e.b[12:16])[0], e.b[20]\n'
TABLE = "                elif v & 0x40000000:\n"
TOO_DEEP = '                        raise ValueError("sparse table below depth 1")\n'
TOO_FAR = '                    if v * 256 + left > total:\n                        raise ValueError("sparse data outside the section")\n                    yield self.stored(n, v * 256, left)\n'
STAMP_OF = "            out.append((name, raw + "
PARTS = '        t = b"." if f & 2 else b".." if f & 4 else b"" if root else t\n'
SL_LAST = "        if k and any(not e.b[4] & 1 for e in sls[:k]):         # the entry before was the last\n"
JOINED = '        s += t + (b"/" if k + 1 < len(out) or root and k == 0 else b"")\n    return s\n'
CONTENT = "        z, s, d = self.zf(n), self.sf(n), self.d\n"
UNSPECIFIED = "    if len(b) < 7 or not any(b)"
ZONE7 = 'b[5], 0, struct.unpack("b", b[6:7])[0])\n'


def stops(sig):
    return FOUND, FOUND + f"                if e.sig == {sig!r}:\n                    break\n"


# ---- attributes
of("RRATTR-006", m("one-link", "says one link for every object", (PUTS, "            out.update(mode=mode, nlink=v[1] if n.dir else 1, ")))
of("RRATTR-008", m("one-number-of-the-device", "makes one number of the high and the low half and takes major and minor from it", (DEVICE, '            out["rdev"] = [lo >> 8 & 0xFFF, lo & 0xFF | lo >> 12 & 0xFFF00]\n')))
of("RRATTR-010", m("time-of-the-record", "shows the date of the directory record for the time of the last change", (MODIFIED, "")))
of("RRATTR-014", m("offset-unsigned", "reads the offset from Greenwich as a number without a sign", (OFFSET, ""), (ZONE7, "b[5], 0, b[6])\n")))
of("iso9660-rock-mkisofs RRATTR-016", "one-number-of-the-device")
of("RRATTR-016", m("minor-of-8-bits", "takes the minor number from the lowest 8 bits, and the major one from all above", (DEVICE, '            out["rdev"] = [hi, lo] if hi else [lo >> 8, lo & 0xFF]\n')))
of("RRATTR-011", m("stamps-by-position", "takes the first stamp for the last change, whatever the flags say", (STAMP_OF, "            name = STAMPS[1:][min(len(out), 5)]\n" + STAMP_OF)))
of("iso9660-rock-bsdtar RRATTR-011", m("modify-is-the-first-stamp", "takes the first stamp for the last change, as if there were never a time of creation", (STAMP_OF, "            name = STAMPS[min(len(out) + 1, 6)]\n" + STAMP_OF)))
of("RRATTR-012", m("four-stamps-only", "refuses a TF with other stamps than the first four", (SOUND, SOUND.replace("short(e)", "short(e) or e.b[4] & 0x70"))))
of("RRATTR-017", m("zeros-are-damage", "fails at a stamp of zeros, which says that there is no date", (PATH, PATH + "                if self.rr and any(not any(raw) for tf in node.last.every(\"TF\") for _, raw in stamps(tf)):\n                    node.error = \"no date\"\n")))
of("RRATTR-019", m("device-before-its-type", "takes a PN only when the PX has told that the object is a device", (PN, '        pn = next((e for e in r.every("PN") if px and r.entries.index(e) > r.entries.index(px)), None)\n')))
of("RRATTR-020", m("one-entry-of-a-kind", "keeps one TF of a record, the last", (TFS, '        for tf in r.every("TF")[-1:]:\n')))
of("RRATTR-021", m("attributes-of-the-child's-parent", "takes a folder's attributes from the '..' record of a folder below it", (OWN, "            r = next((c.up() for c in n.dir.children if c.up()), None) or n.dir.own() or r\n")))
of("RRATTR-013", m("long-stamps-as-short", "reads the first 7 bytes of a long stamp as a short one", (STAMP, "date7(raw[:7])\n"), (OFFSET, "")))
of("RRATTR-018", m("digits-0-are-damage", "fails at a stamp of the digit 0, which says that there is no date", (PATH, PATH + "                if self.rr and any(raw[:16] == b\"0\" * 16 for tf in node.last.every(\"TF\") for _, raw in stamps(tf)):\n                    node.error = \"no date\"\n")))
of("RRATTR-022", m("long-stamps-without-offset", "leaves out the offset of a long stamp", (STAMP, 'date17(raw[:16] + b"\\0") if tf.b[4] & 0x80 else date7(raw)\n')))
of("RRATTR-002", m("attributes-of-36-bytes", "takes a PX only when it has 36 bytes", (PX, "        if px and px.len == 36:\n")))
of("RRATTR-015", m("sparse-as-stored", "does not know SF and shows the bytes as they are stored", (SF, "        e = None\n")))
of("RRATTR-023", m("tables-are-data", "takes the entry of a table for one of data", (TABLE, "                elif False:\n"), (TOO_FAR, "                    v &= 0x3FFFFFFF\n                    yield self.stored(n, v * 256, left)\n")))

# ---- links and names
of("RRLINK-004", m("no-empty-components", "leaves out empty components", (PARTS, "        if not t and not f & 14:\n            continue\n" + PARTS)))
of("iso9660-rock-fields-edited RRLINK-004", m("root-starts-again", "begins the target anew at a ROOT component", (PARTS, PARTS + "        if root:\n            out, goes_on = [], False\n")))
of("RRLINK-007", m("data-is-the-target", "takes the data of the record for the target", (LINK, LINK.replace("target(r)", "d_of(self, r)")), ("class Dir:\n", 'def d_of(t, r):\n    return t.d.at(r.ext * t.bs, r.size).rstrip(b"\\0") if r.size else target(r)\n\n\nclass Dir:\n')))
of("RRLINK-009", m("a-target-makes-a-link", "takes every object with an SL for a symbolic link", (LINK, '        if r.every("SL"):\n            out["type"] = "symlink"\n' + LINK)))
of("RRNAME-008", m("ends-at-RR", "does not know RR, and stops at what it does not know", stops("RR")))
of("RRNAME-002", m("identifier-as-recorded", "shows the whole identifier, with its version, where there is no NM", (CUTS, '        if self.kind == "enhanced" or r.dir or self.rr:\n            return s\n')))
of("iso9660-rock-makefs RRNAME-002", m("identifier-in-lower-case", "shows the identifier in lower case where there is no NM", (CUTS, "        if self.rr:\n            return s.lower()\n" + CUTS)))
TOLD = 'def told(r, sig):\n    """What the RR entry says of the record."""\n    rr = next((e for e in r.entries if e.sig == "RR" and e.len >= 5), None)\n    bit = {"PX": 1, "PN": 2, "SL": 4, "NM": 8, "CL": 16, "PL": 32, "RE": 64, "TF": 128}.get(sig)\n    return rr is None or bit is None or bool(rr.b[4] & bit)\n\n\n'
of("RRNAME-010", m("trusts-RR", "looks only for the entries that RR names", (FIRST, FIRST.replace("e.known)", "e.known and told(self, sig))")), (EVERY, EVERY.replace("e.known]", "e.known and told(self, sig)]")), ("class Dir:\n", TOLD + "class Dir:\n")))
of("RRNAME-007", m("names-of-dot-and-dot-dot", "lists the records '.' and '..' when they have an NM", (SELF, SELF.replace('r.id in (b"\\0", b"\\1")', 'r.id in (b"\\0", b"\\1") and not r.every("NM")'))))
of("RRNAME-009", m("names-of-255-bytes", "cuts a name after 255 bytes", (NM_LAST, NM_LAST.replace("return out if", "return out[:255] if"))))
of("FILE-015", m("name-of-every-section", "puts the names of all records of a file together", (NAME, '                name = "".join(self.shown(x) for x in group)\n')))
of("FILE-016", m("attributes-of-the-first-record", "takes the attributes from a file's first record", (LAST, LAST.replace("n.last", "n.recs[0]"))))

# ---- relocated directories
of("RRRELOC-001", m("no-child-link", "does not know CL: the place is an empty file, and the folder stays where it was put", (CHILD, "                cl = None\n"), (HIDDEN, "                if False:\n")))
of("RRRELOC-002", m("attributes-of-the-placeholder", "shows the attributes of the record that stands for the folder", (OWN, "            r = n.placeholder or n.dir.own() or r\n")))
of("RRRELOC-003", m("listed-twice", "lists a relocated folder at both places", (HIDDEN, "                if False:\n")))
of("RRRELOC-004", m("hides-by-the-name", "leaves out the folder rr_moved, whatever is in it", (HIDDEN, '                if self.rr and (self.recorded(r).upper() in RELOCATION or r.first("RE") and self.moved(f, r)):\n')))
of("iso9660-rock-relocated-root RRRELOC-004", m("relocated-in-rr-moved-only", "looks for relocated folders in rr_moved alone, and lists one that lies elsewhere twice", (HIDDEN, '                if self.rr and r.first("RE") and self.moved(f, r) and (f.path.upper()[1:] in RELOCATION or self.recorded(r).upper() in RELOCATION):\n')))
of("RRRELOC-005", m("paths-by-the-parent-record", "makes the path of what lies in a relocated folder from the folder's own '..'", (PATH, '                q = at.dir.up() if at.placeholder else None\n                q = next((x.path.rstrip("/").lower() for x in self.dirs if q and x.ext == q.ext), None)\n' + PATH.replace('at.path.rstrip("/")', '(at.path.rstrip("/") if q is None else q + "/" + at.name)'))))
of("RRRELOC-006", m("name-of-the-moved-record", "shows the identifier that the folder has where it was put", (PATH, '                if cl_of := (self.placed(f, r) if self.rr else None):\n                    c = self.dir_at(struct.unpack("<I", cl_of.b[4:8])[0])\n                    name = self.recorded(c.rec) if c else name\n' + PATH)))
of("RRRELOC-007", m("one-block-of-the-folder", "reads one block at the place that CL names", (CL_DIR, CL_DIR + "                    if node.dir and node.dir.size > SECTOR:\n                        c = Dir(self, loc, 0, SECTOR, node.dir.rec, node.dir.parent, node.dir.path)\n                        c.recs = [x for x in c.recs if x.o < c.start + SECTOR]\n                        for x in c.recs:\n                            self.system_use(x)\n                        node.dir = c\n")))
of("DIR-009", m("folders-forward-only", "reads the image forward and does not go back to a folder that lies before its parent", (CL_BAD, "                    if node.dir is None or loc in above or loc < f.ext:\n")))

# ---- the system use area
of("SUSP-006", m("ends-at-PD", "stops at a PD", stops("PD")))
of("SUSP-017", m("ends-at-another-version", "takes the fourth byte of every entry for a version, and stops where it is not 1", (FOUND, FOUND + "                if ver != 1:\n                    break\n")))
of("SUSP-011", m("leaves-at-CE", "goes to the continuation at once and does not come back", (MORE, MORE + "                    break\n")))
of("SUSP-012", m("eight-areas", "follows no more than eight continuation areas", (MOST, "            if not more or len(r.areas) > 8:\n")))
of("SUSP-013", m("areas-forward-only", "reads the image forward and fails for an area before the record", (AGAIN, "            if (o, end) in seen or end > d.n or o < r.o:\n")))
of("SUSP-014", m("area-ends-before-the-block", "takes an area that ends with its block for one that leaves it", (AGAIN, "            if (o, end) in seen or end > d.n or end % SECTOR == 0:\n")))
of("SUSP-004", m("ends-at-ES", "stops at an ES", stops("ES")))
of("iso9660-susp-foreign-first SUSP-004", m("first-extension-only", "knows a disc by the first ER alone", (RIDGE, RIDGE.replace("in self.er)", "in self.er[:1])"))))
of("SUSP-005", m("ends-at-an-unknown-entry", "stops at an entry that it does not know", stops("AL")))
of("SUSP-020", m("no-ES", "does not look at ES, and puts the names of both extensions together", (AFTER_ES, "                elif False:\n"), (NM_LAST, "        return out if got else None\n")))
of("SUSP-003", m("RRIP-1991A-only", "knows Rock Ridge by the identifier RRIP_1991A alone", (RIDGE, RIDGE.replace("x in RRIP", 'x == b"RRIP_1991A"'))))
of("SUSP-002", m("no-XA", "looks for SP at the first byte alone, and takes the XA record for entries", (SP_AT, "        for at in (0,):\n"), (XA_THERE, "        if False:\n"), (NO_SP, "        self.sp = self.sp or 0\n        self.system_use(dot, first=True)\n")))
of("iso9660-rock-prefix-no-xa SUSP-002", m("no-LEN-SKP", "does not look at LEN_SKP", (XA_NOT, "        return 0\n")))
of("SUSP-019", m("LEN-SKP-alone", "goes by LEN_SKP alone, also for a record of an earlier session", (XA_THERE, "        if False:\n"), (XA_NOT, "        return self.skip\n")))
of("iso9660-session-xa-plain SUSP-019", m("LEN-SKP-not-held-against-the-record", "takes LEN_SKP bytes from every record, though one has fewer", ("        d, o, end, seen, chosen = self.d,", "        if not first and self.prefix(r) > r.end - r.su:\n            raise Refused(\"negative length\")\n        d, o, end, seen, chosen = self.d,"), sibling="iso9660-session-xa"))
of("SUSP-007", m("no-ST", "does not know ST and reads what lies behind it as entries", (ENDS, "                if False:\n                    stop = True\n")))
of("SUSP-015", m("area-in-one-block", "reads no more of an area than lies in its first block", (END, "            end = min(o + ln, (o // SECTOR + 1) * SECTOR)\n")))
of("SUSP-016", m("offset-inside-the-block", "takes the offset of an area modulo the block", (PLACE, "            o = loc * self.bs + off % self.bs\n")))
of("SUSP-018", m("ST-ends-all", "ends the walk at ST and forgets the CE before it", (ENDS, ENDS + "                    more.clear()\n")))

for name in ("one-link", "ends-at-RR", "minor-of-8-bits", "no-child-link", "RRIP-1991A-only", "no-LEN-SKP", "attributes-of-36-bytes", "sparse-as-stored"):
    SIBLING[name] = XORRISO
for name in [n for n in ALL if n not in BEFORE and n not in SIBLING]:
    SIBLING[name] = MKISOFS

# ---- broken attributes
of("INV-RRATTR-001", m("device-without-a-number-is-a-file", "shows a device without PN as a file", (NONE, '            out["type"], out["rdev"] = "file", None\n')))
of("INV-RRATTR-002", m("the-last-branch", "takes a mode that names no type for the last type that it tests", (FLAG, "            if False:"), (KIND, '            out["type"] = TYPES.get(mode & 0o170000, "fifo")\n')))
of("INV-RRATTR-003", m("type-by-the-mode", "takes the type from the mode and does not look at the Directory flag", (FLAG, "            if False:")))
of("INV-RRATTR-004", m("no-PX-no-type", "takes the type from a mode that is 0 when there is no PX", (PN, '        if not px and not r.dir:\n            out["type"] = "unknown"\n' + PN)))
of("INV-RRATTR-005", m("big-endian-half-of-PX", "takes the big-endian halves of PX", (FIELDS, FIELDS.replace('"<I", px.b[k:k + 4]', '">I", px.b[k + 4:k + 8]'))))
of("INV-RRATTR-006", m("stamps-behind-the-entry", "reads the stamps that the flags name, also behind the entry's end", (SOUND, "                if self.rr and unread(r):\n"), (WHOLE_TF, "stamps(tf):\n"), ("ver, d.at(o, ln))", 'ver, d.at(o, ln + (40 if sig == b"TF" else 0)))')))
of("INV-RRATTR-007", m("a-bad-stamp-drops-the-file", "leaves out a file with a stamp that is no date", (PATH, PATH + "                if self.rr and not node.dir and any(any(raw) and not (date17(raw) if tf.b[4] & 0x80 else date7(raw)) for tf in node.last.every(\"TF\") for _, raw in stamps(tf)):\n                    continue\n")))
of("INV-RRATTR-008", m("one-serial-one-file", "takes two names with one serial number for one file, and gives the data of the first", (CONTENT, '        if not hasattr(self, "serials"):\n            self.serials = {}\n        px = n.last.first("PX")\n        if px and px.len >= 44:\n            n = self.serials.setdefault(px.b[36:40], n)\n' + CONTENT)))
of("INV-RRATTR-009", m("big-endian-half-of-PN", "takes the big-endian halves of PN", (HI_LO, HI_LO.replace('"<I", pn.b[4:8]', '">I", pn.b[8:12]').replace('"<I", pn.b[12:16]', '">I", pn.b[16:20]'))))
of("INV-RRATTR-010", m("big-endian-half-of-SF", "takes the big-endian halves of the size in SF", (SF_SIZE, SF_SIZE.replace('"<I", e.b[4:8]', '">I", e.b[8:12]').replace('"<I", e.b[12:16]', '">I", e.b[16:20]'))))
of("iso9660-inv-rrattr-011-b0 INV-RRATTR-011", m("sparse-data-anywhere", "follows an entry of the table out of the file's section", (TOO_FAR, "                    yield d_at(self, n, v * 256, left)\n"), ("class Dir:\n", "def d_at(t, n, o, k):\n    return t.d.at(t.pieces(n)[0][0] + o, k)\n\n\nclass Dir:\n")))
of("iso9660-inv-rrattr-011-b2 INV-RRATTR-011", m("tables-without-depth", "goes from table to table and does not count the depth", (TOO_DEEP, "                        raise Endless\n")))

# ---- broken links and names
of("INV-RRLINK-001", m("component-behind-the-entry", "reads a component by its length, also behind the end of its entry", ('            out["cut"] = any(', '            out["cut"] = False and any('),
   ("ver, d.at(o, ln))", 'ver, d.at(o, ln + (40 if sig == b"SL" else 0)))')))
of("INV-RRLINK-002", m("text-before-the-flag", "takes the text of a component, also where the flag says '..'", (PARTS, PARTS.replace("t = b", "t = t or b", 1).replace("t = t or b\".\" if", "t = t if t else b\".\" if"))))
of("INV-RRLINK-003", m("link-without-a-target-is-a-file", "shows a link without SL as a file", (LINK, '        if out["type"] == "symlink" and not r.every("SL"):\n            out["type"] = "file"\n' + LINK)))
of("INV-RRLINK-004", m("slash-for-what-follows", "puts the '/' for a component that is announced and does not come", (JOINED, '        s += t + (b"/" if k + 1 < len(out) or root and k == 0 or k + 1 == len(out) and (goes_on or sls[-1].b[4] & 1) else b"")\n    return s\n')))
of("INV-RRLINK-005", m("every-SL", "puts all SL entries together, also behind the last one", (SL_LAST, "        if False:\n")))
of("INV-RRLINK-006", m("no-slash-in-a-component", "leaves out a component that has a '/'", (PARTS, '        if b"/" in t:\n            continue\n' + PARTS)))
of("INV-RRNAME-001", m("current-is-a-name", "gives a file with the flag CURRENT the name '.'", (NM_LESS, '            if e.len >= 5 and e.b[4] & 2:\n                return b"."\n' + NM_LESS)))
of("INV-RRNAME-002", m("host-name-is-a-name", "takes the bytes of an NM that stands for the host's name", (NM_LESS, NM_LESS.replace("0x26", "0x06"))))
of("INV-RRNAME-003", m("NUL-in-a-name", "takes all bytes of an NM, a NUL and what lies behind it too", (NM_TEXT, "            got, out = True, out + e.b[5:]\n")))
of("iso9660-inv-rrname-004-b0 INV-RRNAME-004", m("last-part-of-the-name", "takes what stands behind the last '/' of a name", (NAME, NAME + '                name = name.rsplit("/", 1)[-1]\n')))
of("iso9660-inv-rrname-004-b1 INV-RRNAME-004", m("dot-dot-in-a-path", "resolves the name '..' as a part of a path", (PATH, PATH + "                node.path = os.path.normpath(node.path)\n")))
of("iso9660-inv-rrname-004-b2 INV-RRNAME-004", m("empty-names", "shows an empty name", (NAMED, "            if n is not None:\n")))
of("INV-RRNAME-005", m("every-NM", "puts all NM entries together, also behind the last one", (NM_LAST, "        return out if got else None\n")))
of("INV-RRNAME-006", m("unfinished-names", "drops a name whose last piece is announced and does not come", (NM_LAST, NM_LAST.replace("if got else", 'if got and not r.every("NM")[-1].b[4] & 1 else'))))

# ---- broken relocation
of("INV-RRRELOC-001", m("goes-round", "follows CL into a folder that it is in", (CL_BAD, "                    if loc in above:\n                        raise Endless\n" + CL_BAD)))
of("iso9660-inv-rrreloc-002-b0 INV-RRRELOC-002", m("lost-folder-is-empty", "shows a folder that is not there as an empty one", (CL_SAYS, "                        pass\n")))
of("iso9660-inv-rrreloc-002-b2 INV-RRRELOC-002", m("location-0-is-no-CL", "takes a CL with location 0 for none", (HAS_CL, '                if cl and len(cl.b) >= 12 and cl.b[4:8] != bytes(4):\n')))
of("INV-RRRELOC-003", m("RE-alone-hides", "leaves out every record with RE, though no CL leads to it", (HIDDEN, '                if self.rr and r.first("RE"):\n')))
of("INV-RRRELOC-004", m("big-endian-half-of-CL", "takes the big-endian half of CL", (CL_AT, CL_AT.replace('"<I", cl.b[4:8]', '">I", cl.b[8:12]')), (CL_BAD, "                    if node.dir is None:\n")))
of("INV-RRRELOC-005", m("paths-by-PL", "makes the path of what lies in a relocated folder from its PL", (PATH, '                q = at.dir.up() if at.placeholder else None\n                q = q and q.first("PL")\n                q = next((x.path.rstrip("/").lower() for x in self.dirs if q and x.ext == struct.unpack("<I", q.b[4:8])[0]), None)\n' + PATH.replace('at.path.rstrip("/")', '(at.path.rstrip("/") if q is None else q + "/" + at.name)'))))
of("INV-RRRELOC-006", m("first-CL", "takes the first CL of two", (OF_TWO, "        for e in []:\n")))

# ---- a broken system use area
of("INV-SUSP-001", m("entries-without-SP", "applies the entries though there is no SP", (NO_SP, "        self.sp = self.sp or 0\n        self.system_use(dot, first=True)\n"), (RIDGE, RIDGE.replace("= any(", "= True or any(", 1))))
of("INV-SUSP-002", m("SP-by-its-signature", "does not look at the check bytes of SP", (SP_IS, ":\n")))
of("INV-SUSP-003", m("every-SP-counts", "takes LEN_SKP from an SP in any record", (FOUND, FOUND + '                if e.sig == "SP" and ln >= 7 and not first:\n                    self.skip = e.b[6]\n')))
of("INV-SUSP-004", m("entries-without-ER", "knows Rock Ridge by its entries and needs no ER", (RIDGE, RIDGE.replace("= any(", "= True or any(", 1))))
of("INV-SUSP-005", m("no-ER-with-wrong-lengths", "knows no extension by an ER whose lengths do not add up", (BY_TEXT, "")))
of("INV-SUSP-006", m("areas-as-far-as-they-go", "reads of an area what the image has of it", (AGAIN, "            if (o, end) in seen:\n")))
of("INV-SUSP-007", m("areas-round-and-round", "goes from area to area and does not see that it was there", (AGAIN, "            if (o, end) in seen:\n                raise Endless\n" + AGAIN)))
of("INV-SUSP-008", m("big-endian-half-of-CE", "takes the big-endian halves of CE", (AREA, '            _, loc, _, off, _, ln = struct.unpack(">IIIIII", ')))
of("iso9660-inv-susp-009-b0 INV-SUSP-009", m("steps-by-0", "goes on by the length of an entry, whatever it is", (CUT, "                if not ln:\n                    raise Endless\n" + CUT)))
of("iso9660-inv-susp-009-b1 INV-SUSP-009", m("ends-at-a-short-length", "takes a length below 4 for the end of the entries, and says nothing", (CUT, "                if ln < 4:\n                    break\n" + CUT)))
of("INV-SUSP-010", m("entry-behind-the-record", "does not hold the length of an entry against its area", (CUT, "                if ln < 4:\n")))
of("iso9660-inv-susp-011-b0 INV-SUSP-011", m("fields-behind-the-entry", "takes all fields of a PX, also behind its end", (FIELDS, FIELDS.replace("px.b[k:k + 4]", "self.d.at(px.o + k, 4)").replace("px.len - 7", "36"))))
of("iso9660-inv-susp-011-b2 INV-SUSP-011", m("length-minus-5", "takes the length less 5 for that of the name, also when it is less than 5", (NM_LESS, "            if e.len < 5:\n                got, out = True, out + self.d.at(e.o + 5, 40)\n                continue\n" + NM_LESS)))
of("INV-SUSP-012", m("version-1-only", "passes over an entry of another version than 1", (FIRST, FIRST.replace("e.known)", "e.known and e.ver == 1)")), (EVERY, EVERY.replace("e.known]", "e.known and e.ver == 1]"))))
of("INV-SUSP-013", m("one-CE-of-an-area", "follows the last CE of an area alone", (MORE, "                    more[:] = [e]\n")))
