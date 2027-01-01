"""The mistakes of careless readers that the images of names, folders, path tables, trees and zisofs show, valid and broken, and those of the first images of each kind; mistakes.py says how they are
written. Imported by it, not run."""
from mistakes import CHOICE, ENHANCED, GROUP, IS_DIR, KEEPS, SECOND_TREE, SIZE, WHOLE, m, of
from mistakes_rock import DEVICE, FIELDS, KIND, LINK, MKISOFS, MORE, NAMED, NM_LAST, NM_TEXT, NO_SP, PARTS, PATH, PLACE, PX, RIDGE, SELF, UNSPECIFIED, XORRISO, ZONE7
from mistakes_volume import BOOT, FOR_ENTRIES, MADE, PLAIN

JOLIET, JOLIET_X = "iso9660-val-joliet-013", "iso9660-val-joliet-versions"

# ---- lines that several of them change
UCS2 = '            return r.id[:len(r.id) & ~1].decode("utf-16-be", "surrogatepass")   # half a unit at the end is no character\n'
BYTES = '        return r.id.decode("utf-8", "surrogateescape")\n'
TEXT = "        s = self.recorded(r)\n"
VERSION = '        s = re.sub(r";1$", "", s)\n'
DOT = '        return re.sub(r"\\.$", "", s) if self.kind == "plain" or s != self.recorded(r) else s\n'
FAULT = "        self.fault = self.len < 34 or not 1 <= self.fi <= self.len - 33 or o % SECTOR + self.len > SECTOR\n"
BEGINS = "        d, o = tree.d, (ext + xar) * tree.bs\n"
UP_TO = "        end = min(o + size, d.n)\n"
LONGER = "            size = own.size  "
NEXT_SECTOR = "                o = (o // SECTOR + 1) * SECTOR\n"
STEP = "            o += r.len\n"
FAULTY = '            if f.faults:\n                at.error = "record"\n'
RECORDS = "        for r in f.recs:\n            if r.fault or r.id in"
SAME = '                while k in self.nodes:\n                    k += "~"\n'
NO_FOLDER = "                    if r.size and (node.dir is None or r.ext in above or (r.ext + r.xar) * self.bs + r.size > self.d.n):   # of length 0: a folder with nothing in it\n"
ALL_OF_SET = "            for o, t, v in self.vds:\n"
YEAR = "    return epoch(1900 + b[0], b[1],"
LISTED = '        self.nodes["/"], todo = n, [(n, (self.root.ext,))]\n'
NODE_PART = "    # ---- what a node is\n"
NO_ZF = "        if not e or e.len != 16:\n            return None\n        size ="
ZF_ENTRY = '        e = n.last.first("ZF") or n.last.first("Z2")\n'
SPLIT = "        ver, alg, head, log, size = z\n"
HEADER = "        if h[:len(want)] != want:\n"
BLOCKS = "        blocks = -(-size // (1 << log))\n"
RECORDED = "        self.date, self.flags, self.fus, self.gap = b[18:25], b[25], b[26], b[27]\n"
TOTAL = "        total = sum(r.size for r in n.recs)\n        before = head"
POINTERS = '            if not before <= a <= b <= total:\n                raise ValueError("zisofs block pointer")\n'
HOLE = "            if a == b:\n"
INFLATED = "                out = inflate(self.stored(n, a, b - a))\n"
LONG = '            if len(out) != left:\n                raise ValueError("zisofs block length")\n'
SECTIONS = 'for k, e in enumerate(r.every("SL")):\n'
AT_ONCE = "            if not r.fus or not r.gap:\n                out.append((at * self.bs, left))\n"
TABLE_STEP = "            o += 8 + ln + ln % 2\n"
TABLE_ENDS = '            if not ln or o + 8 + ln > end:\n                return out, "empty" if not ln else "past"\n'


def named(name, what, new, sibling=PLAIN, kinds='("plain", "enhanced")'):
    """A reader that makes the shown name otherwise: `new` is an expression of s."""
    return m(name, what, (TEXT, TEXT + f"        if self.kind in {kinds}:\n            s = {new}\n"), sibling=sibling)


def fails(name, what, test, sibling=PLAIN):
    """A reader that ends with an error at the objects for which `test` holds."""
    return m(name, what, (PATH, PATH + f"                if {test}:\n                    node.error = {name!r}\n"), sibling=sibling)


# A reader that takes the folders from the path table, and of the directory records the files alone
BY_TABLE = '''    def by_table(self):
        got = {got}

        def path(k):
            out, n = [], 0
            while k:
                n += 1
                if n > 70000:
                    raise Endless
                if not 0 <= k < len(got):
                    out.append("?")
                    break
                t = got[k][1]
                out.append(t.decode("utf-8", "surrogateescape"))
                k = {parent} - 1
            return "/" + "/".join(reversed(out))
        self.nodes = {{}}
        for k, (num, name, xar, ext, up, o) in enumerate(got):
            r = Rec(self.d, ({place}) * self.bs)
            f = Dir(self, {place}, 0, 0 if r.fault or r.id != b"\\0" else r.size, r, None, "/")
            at = path(k)
            for q, name, recs, c in [(at, name.decode("utf-8", "surrogateescape"), [r], f)] + [(at.rstrip("/") + "/" + self.shown(g[-1]), self.shown(g[-1]), g, None) for g in self.files(f) if not g[-1].dir]:
                while q in self.nodes:
                    q += "~"
                self.nodes[q] = Node(q, name, recs, c, holder=f)
        return self.nodes

'''


def table(name, what, *changes, got='self.d.path_table(self.vd, "L")[0]', parent="got[k][4]", place="ext + xar", sibling=PLAIN):
    return m(name, what, (LISTED, LISTED + "        return self.by_table()\n"), (NODE_PART, BY_TABLE.format(got=got, parent=parent, place=place) + NODE_PART), *changes, sibling=sibling)


# ---- path tables

BY_L = table("folders-by-the-table", "lists the folders by the path table alone")
of("ISO9660-VAL-PATHTABLE-001", table("no-byte-behind-an-odd-name", "takes the folders from the path table, and reads its records without the byte that pads an odd identifier", (TABLE_STEP, "            o += 8 + ln + (ln % 2 if not out else 0)\n"), sibling="iso9660-val-boot-many"))
of("ISO9660-VAL-PATHTABLE-002", table("first-sector-of-the-table", "takes the folders from the path table, and reads one sector of it", ("        out, end = [], o + size\n", "        out, end = [], o + min(size, SECTOR)\n")))
of("ISO9660-VAL-PATHTABLE-003, ISO9660-GRD-PATHTABLE-007, ISO9660-GRD-PATHTABLE-010", BY_L)
of("ISO9660-VAL-PATHTABLE-005", table("table-without-its-attribute-length", "takes the folders from the path table, and does not add the length of an attribute record", place="ext"))
of("ISO9660-VAL-PATHTABLE-006", table("parent-number-is-signed", "takes the folders from the path table, and its parent numbers for 16 bits with a sign", parent="(got[k][4] - (got[k][4] & 0x8000) * 2)"))
of("ISO9660-GRD-PATHTABLE-009", table("table-record-of-length-0", "takes the folders from the path table, and does not get past a record of length 0", (TABLE_ENDS, "            if not ln:\n                raise Endless\n" + TABLE_ENDS)))

# ---- folders and their records

of("ISO9660-VAL-DIR-001", m("dots-are-listed", "lists the first two records of a folder like the others", (SELF, "            if r.fault:\n                continue\n            last =")))
of("ISO9660-VAL-DIR-002", m("ends-at-the-first-zero", "takes the first zero byte for the end of the folder", (NEXT_SECTOR, "                break\n"), sibling=PLAIN))
of("ISO9660-VAL-DIR-003", m("next-sector-at-every-end", "goes to the next sector where a record ends with its own, without a look", (STEP, STEP + "            if o % SECTOR == 0:\n                o += SECTOR\n"), sibling=PLAIN))
of("ISO9660-VAL-DIR-005", m("steps-by-the-identifier", "finds the next record by the length of the identifier", (STEP, "            o += 33 + r.fi + 1 - r.fi % 2\n"), sibling=PLAIN))
of("ISO9660-VAL-DIR-006", fails("eight-levels", "ends below the eighth level with an error", 'r.dir and node.path.count("/") > 7'))
of("ISO9660-VAL-DIR-007, ISO9660-VAL-JOLIET-009", fails("path-of-255-characters", "has room for a path of 255 characters, and ends with an error behind them", "len(node.path.lstrip('/')) + (0 if r.dir else 2) > 255"))
of("ISO9660-VAL-DIR-008", m("volume-number-must-be-1", "leaves out a record of another volume than the first", (RECORDS, "        for r in f.recs:\n            if r.vsn != 1:\n                continue\n            if r.fault or r.id in"), sibling=PLAIN))
of("ISO9660-VAL-DIR-010", m("folder-without-its-attribute-length", "reads a folder from its location, and does not add the length of an attribute record", (BEGINS, "        d, o = tree.d, ext * tree.bs\n"), sibling=PLAIN))
of("ISO9660-VAL-DIR-011", m("parent-by-its-record", "makes the path of a folder from the record of its parent", (PATH, "                c = self.by_ext.get(r.ext) if r.dir else None\n                if c and c.up() and c.up().ext == c.ext:\n                    raise Endless\n" + PATH), sibling=JOLIET))
of("ISO9660-VAL-DIR-012", m("flags-must-be-2", "takes a record for a folder when its flags are that bit alone", (IS_DIR, "        return self.flags == 2\n"), sibling=PLAIN))
of("ISO9660-VAL-DIR-013", m("associated-file-listed", "lists an associated file like the others", (KEEPS, "        return out\n"), sibling=PLAIN))
of("ISO9660-VAL-DIR-014", fails("record-format-not-known", "ends with an error at a file with a record format or a protection", "r.flags & 0x18"))

of("ISO9660-GRD-DIR-015", m("record-over-the-end-of-a-sector", "takes a record that runs over the end of a sector, and ends without a word where nothing follows", (FAULT, FAULT.replace(" or o % SECTOR + self.len > SECTOR", "")), (FAULTY, "")))
of("ISO9660-GRD-DIR-016", m("any-record-length", "goes on by any length that is recorded", (FAULT, "        self.fault = not self.fi\n"), (FAULTY, "")))
of("ISO9660-GRD-DIR-017", m("identifier-longer-than-its-record", "reads an identifier as long as is recorded, over the end of its record too", (FAULT, "        self.fault = False\n"), ("b[33:33 + min(self.fi, max(0, self.len - 33))]", "d.at(o + 33, self.fi)")))
of("ISO9660-GRD-DIR-020", m("nothing-there-is-the-end", "takes a folder outside the image for an empty one", (NO_FOLDER, "                    if False:\n")))
of("ISO9660-VAL-NAME-016", m("one-object-of-a-name", "keeps the objects of a folder by their names, and the last one of a name wins", (SAME, ""), sibling=PLAIN))
of("ISO9660-DMG-DIR-021", m("empty-sector-is-the-end", "takes a sector without a record for the end of the folder", (NEXT_SECTOR, "                if o % SECTOR == 0:\n                    break\n" + NEXT_SECTOR)))
of("ISO9660-DMG-DIR-022", m("shorter-length", "takes the shorter of the two lengths of a folder", (LONGER, "            pass  "), (UP_TO, '        size = min(size, own.size) if own.id == b"\\0" else size\n' + UP_TO)))
of("ISO9660-DMG-DIR-023", m("big-endian-halves", "takes the big-endian halves of a record's location and length", (RECORDED, RECORDED + "        self.ext, self.size = self.ext_be, self.size_be\n")))

# ---- names of the primary and the enhanced tree

of("ISO9660-VAL-NAME-001", m("version-is-a-part-of-the-name", "shows the identifier with its version", (VERSION, ""), sibling="iso9660-val-plain-long-names"))
of("ISO9660-VAL-NAME-002", m("dot-at-the-end-stays", "takes the version away and leaves the dot of an empty extension", (DOT, "        return s\n"), sibling=PLAIN))
of("ISO9660-VAL-NAME-003", named("no-name-before-the-dot", "splits a name at its dot, and has nothing where nothing stands before it", 's[1:] if s[:1] == "." else s'))
of("ISO9660-VAL-NAME-004, ISO9660-VAL-NAME-005", m("every-version-away", "takes any version away, so that several files have one name", (VERSION, '        s = re.sub(r";[0-9]+$", "", s)\n'), sibling=PLAIN))
of("ISO9660-VAL-NAME-006", m("last-two-characters-away", "takes two characters for the version, whatever they are", (VERSION, "        s = s[:-2]\n"), sibling=PLAIN))
of("ISO9660-VAL-NAME-007", named("names-of-8-and-3", "has room for eight and three characters", '".".join([s.partition(";")[0].partition(".")[0][:8], *([s.partition(";")[0].partition(".")[2][:3]] if "." in s else [])])'))
of("ISO9660-VAL-NAME-008", named("names-of-31-characters", "has room for the 31 characters of level 2", 's[:31]'))
of("ISO9660-VAL-NAME-009", named("names-in-capitals", "gives the names in capitals, as the standard has them", "s.upper()"))
of("ISO9660-VAL-NAME-010, ISO9660-VAL-NAME-015", named("ends-at-the-semicolon", "takes everything from the first semicolon for the version", 's.partition(";")[0]'))
of("ISO9660-VAL-NAME-011", named("folder-without-an-extension", "takes the dot of a folder's name for that before an extension", 's.partition(".")[0] if r.dir else s'))
of("ISO9660-VAL-NAME-012", m("names-without-case", "holds the names of a folder without case, and the first one of a name wins", (PATH, PATH + "                if node.path.lower() in {x.lower() for x in self.nodes}:\n                    continue\n"), sibling=PLAIN))
of("ISO9660-VAL-NAME-013", m("bytes-above-7F-replaced", "puts one replacement character for every byte above 7F", (BYTES, '        return r.id.decode("ascii", "replace")\n'), sibling=PLAIN))
of("ISO9660-VAL-NAME-014", m("one-byte-is-a-dot", "takes every record with an identifier of one byte for one of the first two", (SELF, "            if r.fault or len(r.id) == 1:\n                continue\n            last ="), sibling=PLAIN))

# ---- Joliet names

of("ISO9660-VAL-JOLIET-001", m("joliet-version-stays", "shows a Joliet name with its version", (VERSION, '        s = re.sub(r";1$", "", s) if self.kind == "plain" else s\n'), sibling=JOLIET))
of("ISO9660-VAL-JOLIET-002", m("joliet-dot-stays", "takes the version of a Joliet name away and leaves the dot before it", (DOT, '        return re.sub(r"\\.$", "", s) if self.kind == "plain" else s\n'), sibling=JOLIET))
of("ISO9660-VAL-JOLIET-003", m("every-dot-at-the-end-away", "takes every dot at the end of a name away", (DOT, '        return re.sub(r"\\.+$", "", s)\n'), sibling=JOLIET))
of("ISO9660-VAL-JOLIET-004", m("low-byte-of-a-unit", "takes the low byte of each unit", (UCS2, '            return r.id[1::2].decode("latin1")\n'), sibling=JOLIET))
of("ISO9660-VAL-JOLIET-005", m("units-one-by-one", "makes a character of each unit alone, and a half of a pair is none", (UCS2, UCS2.replace('"surrogatepass")', '"surrogatepass").translate({}) if not any(0xD8 <= x < 0xE0 for x in r.id[::2]) else "".join("\\ufffd" if 0xD8 <= a < 0xE0 else chr(a << 8 | b) for a, b in zip(r.id[::2], r.id[1::2]))')), sibling=JOLIET))
of("ISO9660-VAL-JOLIET-006, ISO9660-VAL-JOLIET-007", named("joliet-names-of-64", "has room for the 64 characters of a Joliet name", "s[:64]", sibling=JOLIET, kinds='("joliet",)'))
of("ISO9660-VAL-JOLIET-008", named("name-in-255-bytes", "has room for 255 bytes of UTF-8", 's.encode("utf-8", "surrogatepass")[:255].decode("utf-8", "ignore")', sibling=JOLIET, kinds='("joliet",)'))
of("ISO9660-VAL-JOLIET-011", named("joliet-names-of-103", "has room for the 103 characters that mkisofs writes at most", "s[:103]", sibling=JOLIET, kinds='("joliet",)'))
of("ISO9660-VAL-JOLIET-010", m("strict-decoder", "decodes the names strictly, and half a pair ends the listing", (UCS2, UCS2.replace(', "surrogatepass")', ")")), sibling=JOLIET))

of("ISO9660-VAL-JOLIET-015", m("joliet-label-in-bytes", "reads the label of a Joliet disc as text of 8 bits", ('.decode("utf-16-be", "replace").rstrip(" \\0")\n', '.rstrip(b" \\0").decode("latin1").partition("\\0")[0]\n'), sibling=PLAIN))

# ---- which tree

NO_JOLIET = m("joliet-not-known", "knows no Joliet and lists the primary tree", (CHOICE, '        return "rock-ridge" if t["plain"].rr else "enhanced" if "enhanced" in t else "plain"\n'), sibling=PLAIN)
of("ISO9660-VAL-JOLIET-012, ISO9660-VAL-VD-007", NO_JOLIET)
of("ISO9660-VAL-JOLIET-013", m("level-3-alone", "knows one of the three escape sequences", (SECOND_TREE, SECOND_TREE.replace("ESCAPES.get(", '{b"%/E": 3}.get(')), sibling=JOLIET_X))
of("ISO9660-VAL-JOLIET-014", m("joliet-at-sector-17", "looks for the Joliet descriptor behind the primary one alone", (ALL_OF_SET, "            for o, t, v in self.vds[1:2]:\n"), sibling=JOLIET))
of("ISO9660-VAL-ENHANCED-002", m("enhanced-names-in-units", "takes an enhanced tree for a Joliet one and decodes its names as units of two bytes", ('        if self.kind == "joliet":\n', '        if self.kind != "plain" and r.id not in (b"\\0", b"\\1"):\n'), sibling=PLAIN))
of("ISO9660-VAL-VD-002", m("joliet-before-rock-ridge", "takes a Joliet tree before Rock Ridge", (CHOICE, '        return "joliet" if own else "rock-ridge" if t["plain"].rr else "enhanced" if "enhanced" in t else "plain"\n'), sibling=XORRISO))
of("ISO9660-VAL-VD-003", m("enhanced-before-joliet", "takes an enhanced tree before a Joliet one", (CHOICE, '        return "rock-ridge" if t["plain"].rr else "enhanced" if "enhanced" in t else "joliet" if own else "plain"\n'), sibling=JOLIET))
of("ISO9660-VAL-VD-004", m("type-2-is-joliet", "takes every descriptor of type 2 and version 1 for a Joliet one", (SECOND_TREE, SECOND_TREE.rstrip("\n") + " or 1\n"), sibling=PLAIN))
of("ISO9660-VAL-VD-005", m("first-of-type-2-alone", "looks at the first descriptor of type 2 alone", (ALL_OF_SET, "            for o, t, v in [x for x in self.vds if x[1] == 2][:1]:\n"), sibling=JOLIET))
of("ISO9660-VAL-VD-006", m("any-ER-is-rock-ridge", "takes any ER entry for that of Rock Ridge", (RIDGE, "        self.rr = bool(self.er) or any("),
               ("                    e.known = chosen < len(self.er) and self.er[chosen] in RRIP\n", "                    e.known = True\n"), sibling=XORRISO))
of("ISO9660-VAL-VD-008", m("empty-tree-for-another", "leaves a tree without files for the Joliet one", (CHOICE, '        if own and not any(r.id not in (b"\\0", b"\\1") for r in t["plain"].root.recs):\n            return "joliet"\n' + CHOICE), sibling=XORRISO))
of("ISO9660-VAL-VD-009", m("tree-that-lies-first", "takes the tree whose root lies first on the disc", (CHOICE, '        if own and t["joliet"].root_rec.ext < t["plain"].root_rec.ext:\n            return "joliet"\n' + CHOICE), sibling=XORRISO))

# ---- dates of a record

of("ISO9660-VAL-TIME-001", m("zone-not-applied", "leaves the zone of a record's date out", (ZONE7, "b[5], 0, 0)\n"), sibling=PLAIN))
of("ISO9660-VAL-TIME-002", m("zeros-are-a-date", "makes a date of seven zero bytes", (UNSPECIFIED, "    if len(b) == 7 and not any(b):\n        return -2208988800 - 32 * 86400, 0\n" + UNSPECIFIED), sibling=PLAIN))
of("ISO9660-VAL-TIME-003", m("year-is-signed", "takes the year for a number with a sign", (YEAR, '    return epoch(1900 + struct.unpack("b", b[:1])[0], b[1],'), sibling=PLAIN))
of("ISO9660-VAL-TIME-004", m("year-from-1970", "takes a year below 70 for one after 2000", (YEAR, "    return epoch((1900 if b[0] >= 70 else 2000) + b[0], b[1],"), sibling=PLAIN))
of("ISO9660-VAL-TIME-005", m("year-of-two-digits", "takes the last two digits of the year for the whole", (YEAR, "    return epoch(1900 + b[0] % 100, b[1],")))
of("ISO9660-VAL-TIME-007", m("year-0-is-no-date", "takes a year of 0 for no date", (UNSPECIFIED, "    if len(b) == 7 and not b[0]:\n        return None\n" + UNSPECIFIED), sibling=PLAIN))

of("ISO9660-VAL-VD-011", m("root-by-the-wrong-half", "reads the location of the root from the big-endian half as if it were the other one", ("        r = self.root_rec\n", "        r = self.root_rec\n        r.ext = struct.unpack(\"<I\", struct.pack(\">I\", r.ext_be))[0]\n")))

# ---- extents of files

of("ISO9660-VAL-FILE-001", m("files-in-whole-blocks", "gives a file in whole blocks", (WHOLE, WHOLE.replace("r.size\n", "-(-r.size // self.bs) * self.bs\n")), (SIZE, SIZE.replace("sum(r.size for r in n.recs)", "sum(-(-r.size // self.bs) * self.bs for r in n.recs)")), sibling="iso9660-val-file-010"))
of("ISO9660-VAL-FILE-002", fails("loop-check-on-files", "takes a file at the place of a folder above it for a loop", "not r.dir and r.ext in above"))
of("ISO9660-VAL-FILE-003", m("file-by-its-extent", "takes two records with one location for one file, the first", (PATH, "                if not r.dir and r.ext:\n                    group = self.__dict__.setdefault(\"met\", {}).setdefault(group[0].ext, group)\n" + PATH), sibling=PLAIN))
of("ISO9660-VAL-FILE-004", m("location-once", "keeps the files by their location, and leaves out a second record with one that it has", (PATH, "                if not r.dir and r.size:\n                    if self.__dict__.setdefault(\"met\", {}).setdefault(r.ext, r) is not r:\n                        continue\n" + PATH), sibling=PLAIN))
of("ISO9660-VAL-FILE-005", m("never-goes-back", "reads the disc forwards alone, and fails at a file that lies before the last one", (AT_ONCE, "            if self.__dict__.setdefault(\"far\", {\"at\": 0})[\"at\"] > at and left:\n                raise ValueError(\"passed\")\n            self.far[\"at\"] = max(self.far[\"at\"], at if left else 0)\n" + AT_ONCE), sibling=PLAIN))
of("ISO9660-VAL-FILE-009", m("sections-in-whole-blocks", "gives the sections of a file in whole blocks, but for the last", (WHOLE, WHOLE + "            left = left if r is n.recs[-1] else -(-left // self.bs) * self.bs\n"), sibling=PLAIN))
of("ISO9660-VAL-FILE-010", m("sections-in-one-run", "reads a file of several sections from the place of the first, in one run", (WHOLE, WHOLE.replace("n.recs:", "n.recs[:1]:").replace("r.size\n", "sum(x.size for x in n.recs)\n")), sibling=PLAIN))
of("ISO9660-VAL-FILE-011", m("section-once", "reads a section that comes twice once", (WHOLE, WHOLE.replace("in n.recs:", "in {(x.ext, x.size): x for x in n.recs}.values():")), sibling=PLAIN))
of("ISO9660-VAL-FILE-012", m("ends-at-an-empty-section", "takes a section without a byte for the end of the file", (WHOLE, WHOLE + "            if not r.size:\n                break\n"), sibling=PLAIN))
of("ISO9660-VAL-FILE-013", m("chain-ends-with-the-sector", "ends the sections of a file at the end of a sector of the folder", (GROUP, GROUP.replace("r.id == last.id", "r.id == last.id and r.o // SECTOR == last.o // SECTOR")), sibling=PLAIN))
of("ISO9660-VAL-FILE-014", m("hundred-sections", "gives up a file after a hundred sections", (WHOLE, WHOLE.replace("n.recs:", "n.recs[:100]:")), sibling=PLAIN))
of("ISO9660-VAL-FILE-017", m("attribute-record-is-data", "gives the attribute record as the first bytes of the file", (WHOLE, WHOLE.replace("r.ext + r.xar", "r.ext")), sibling=PLAIN))
of("ISO9660-VAL-FILE-018", m("attribute-length-of-the-first", "takes the length of the first section's attribute record for all", (WHOLE, WHOLE.replace("r.ext + r.xar", "r.ext + n.recs[0].xar")), sibling=PLAIN))

# ---- the first Rock Ridge disc

of("iso9660-val-rock-ridge-joliet ISO9660-VAL-SYMLINK-007", m("links-are-empty-files", "shows a link as a file", (KIND, KIND + '            out["type"] = "file" if out["type"] == "symlink" else out["type"]\n'), sibling=XORRISO))

of("ISO9660-VAL-SUSP-001", m("SUSP-not-known", "knows nothing of the system use area", (NO_SP, "        self.sp = None\n" + NO_SP), sibling=PLAIN))
of("ISO9660-VAL-RRNAME-001", m("NM-not-known", "shows the identifiers though there are names", (NAMED, "            if False:\n"), sibling=PLAIN))
of("ISO9660-VAL-RRNAME-003", m("first-NM-alone", "takes the first piece of a name", (NM_LAST, "            break\n        return out if got else None\n"), sibling=XORRISO))
of("ISO9660-VAL-RRNAME-004", m("names-of-250-bytes", "has room for 250 bytes", (NAMED, "            n = n and n[:250]\n            if n:\n"), sibling=XORRISO))
of("ISO9660-VAL-RRNAME-005", m("NM-is-ASCII", "decodes a name as ASCII", ('                return n.decode("utf-8", "surrogateescape")\n', '                return n.decode("ascii", "replace")\n'), sibling=XORRISO))
of("ISO9660-VAL-RRNAME-006", m("version-of-a-Rock-Ridge-name", "takes a version away from a Rock Ridge name", (NAMED, '            n = n and re.sub(rb";1$", b"", n)\n            if n:\n'), sibling=XORRISO))
of("ISO9660-VAL-RRATTR-001", m("PX-of-44-bytes-alone", "knows a PX of 44 bytes alone", (PX, "        if px and px.len >= 44:\n"), sibling=MKISOFS))
of("ISO9660-VAL-RRATTR-003", m("root-without-attributes", "gives the root attributes of its own making", ("        if unread(r):\n            return out\n        px", '        if unread(r) or n.path == "/":\n            return out\n        px'), sibling=PLAIN))
of("ISO9660-VAL-RRATTR-004", m("permissions-alone", "leaves out the three bits above the permissions", (KIND, KIND + '            out["mode"] = mode & ~0o7000\n'), sibling=XORRISO))
of("ISO9660-VAL-RRATTR-005", m("owner-of-16-bits", "takes 16 bits of an owner", (FIELDS, FIELDS + "            v[2:4] = [x and x & 0xFFFF for x in v[2:4]]\n"), sibling=XORRISO))
of("ISO9660-VAL-RRATTR-007", m("special-files-are-files", "shows a device, a pipe or a socket as a file", (KIND, KIND + '            out["type"] = out["type"] if out["type"] in ("dir", "symlink") else "file"\n'), sibling=XORRISO))
of("ISO9660-VAL-RRATTR-009", m("halves-are-major-and-minor", "takes the high half for the major number and the low one for the minor, also when the high one is 0", (DEVICE, '            out["rdev"] = [hi, lo]\n'), sibling=XORRISO))
of("ISO9660-VAL-SYMLINK-001", m("components-without-a-slash", "puts nothing between the components of a target", ('        s += t + (b"/" if k + 1 < len(out) or root and k == 0 else b"")\n', '        s += t + (b"/" if root and k == 0 else b"")\n'), sibling=XORRISO))
of("ISO9660-VAL-SYMLINK-002", m("root-and-a-slash", "puts a slash for the root and one behind it", (PARTS, PARTS.replace('b"" if root else t', 'b"/" if root else t')), sibling=XORRISO))
of("ISO9660-VAL-SYMLINK-003", m("dots-without-text", "gives no text for the components of the folder itself and the one above", (PARTS, '        t = b"" if f & 14 else t\n'), sibling=XORRISO))
of("ISO9660-VAL-SYMLINK-005", m("component-ends-with-its-record", "ends a component where its piece ends", ("        goes_on = bool(f & 1)\n", "        goes_on = False\n"), sibling=XORRISO))
of("ISO9660-VAL-SYMLINK-006", m("first-SL-alone", "takes the first SL entry of a target", (SECTIONS, 'for k, e in enumerate(r.every("SL")[:1]):\n'), sibling=XORRISO))
of("ISO9660-VAL-SYMLINK-008", m("target-is-ASCII", "decodes a target as ASCII", (LINK, LINK + '            out["target"] = out["target"].decode("ascii", "replace").encode()\n'), sibling=XORRISO))
of("ISO9660-VAL-SUSP-007", m("CE-not-known", "does not follow a CE", (MORE, "                    pass\n"), sibling=PLAIN))
of("ISO9660-VAL-SUSP-008", m("area-from-its-block", "reads a continuation area from the start of its block", (PLACE, "            o = loc * self.bs\n"), sibling=XORRISO))
of("ISO9660-VAL-SUSP-009", m("first-CE-alone", "does not follow a CE that lies in a continuation area", (MORE, "                    more += [e] if len(r.areas) == 1 else []\n"), sibling=XORRISO))

# ---- boot catalog of the first Joliet disc

of("ISO9660-VAL-ELTORITO-006", m("boot-image-is-the-file", "gives a boot image the length of the file at its place", (MADE, '        size = next((r.size for f in self.trees["plain"].dirs for r in f.recs if r.ext == lba and r.size and not r.dir), FLOPPY.get(media) or count * 512)\n'), sibling="iso9660-val-eltorito-003"))
of("ISO9660-VAL-ELTORITO-012", m("platforms-of-1995", "leaves out an entry of a platform that the document does not have", (FOR_ENTRIES, '    for e in [x for x in b["entries"] if x["platform"] in (0, 1, 2)] if b else []:\n'), sibling=BOOT))
of("ISO9660-VAL-ELTORITO-013", m("default-entry-alone", "gives the default entry of a catalog alone", (FOR_ENTRIES, '    for e in b["entries"][:1] if b else []:\n'), sibling=BOOT))

# ---- zisofs

of("ISO9660-VAL-ZISOFS-001", m("zisofs-not-known", "gives the stored bytes of a compressed file", (ZF_ENTRY, "        e = None\n"), sibling=MKISOFS))
of("ISO9660-VAL-ZISOFS-002", m("blocks-of-32-KiB", "takes every block for 32 KiB", (SPLIT, SPLIT + "        real, log = log, 15\n"), (HEADER, "        if False:\n"), sibling=MKISOFS))
of("ISO9660-VAL-ZISOFS-003", m("empty-block-is-damage", "fails at a block without a stored byte", (HOLE, '            if a == b:\n                raise ValueError("no stream")\n' + HOLE), sibling=MKISOFS))
of("ISO9660-VAL-ZISOFS-004", m("no-block-is-damage", "fails at a compressed file without a block", (BLOCKS, BLOCKS + '        if not blocks:\n            raise ValueError("no block")\n'), sibling=MKISOFS))
of("ISO9660-VAL-ZISOFS-005", m("compressed-by-the-magic", "takes a file for a compressed one by its first bytes", (NO_ZF, "        h = self.stored(n, 0, 16)\n        if not e and h[:8] == MAGIC1:\n            return 1, b\"pz\", h[12] * 4, h[13], struct.unpack(\"<I\", h[8:12])[0]\n" + NO_ZF), sibling=MKISOFS))
of("ISO9660-VAL-ZISOFS-006", m("version-1-alone", "knows a ZF entry of version 1, and passes over the others", (NO_ZF, "        if e and e.ver != 1:\n            return None\n" + NO_ZF), sibling=MKISOFS))
of("ISO9660-VAL-ZISOFS-007", m("zisofs-size-of-32-bits", "keeps 32 bits of the size", (SPLIT, SPLIT + "        size, want32 = size & 0xFFFFFFFF, None\n"), (HEADER, "        if False:\n"), (SIZE, SIZE.replace("return z[4] if z", "return z[4] & 0xFFFFFFFF if z")), sibling=MKISOFS))
of("ISO9660-VAL-ZISOFS-008", m("stored-block-within-a-block", "takes a stored block that is longer than a block for damage", (HOLE, '            if b - a > 1 << log:\n                raise ValueError("too long")\n' + HOLE), sibling=MKISOFS))
of("ISO9660-VAL-ZISOFS-017", m("stored-form-within-the-size", "reads no more of the stored form than the file's size", (TOTAL, TOTAL.replace("sum(r.size for r in n.recs)", "min(sum(r.size for r in n.recs), size)")), sibling=MKISOFS))
of("ISO9660-VAL-ZISOFS-018", m("block-of-full-length-is-unencoded", "takes a stored block of the block size for one that is not compressed", (INFLATED, "                out = self.stored(n, a, b - a) if b - a == 1 << log else inflate(self.stored(n, a, b - a))\n"), sibling=MKISOFS))
of("ISO9660-VAL-ZISOFS-019", m("last-block-by-the-remainder", "gives the last block the length of the size modulo the block size", (LONG, LONG + "            if k == blocks - 1:\n                out = out[:size % (1 << log)]\n"), sibling=MKISOFS))
of("ISO9660-VAL-ZISOFS-009", m("blocks-to-128-KiB", "takes a block size above 128 KiB for damage", (HEADER, HEADER.replace("!= want:", "!= want or log > 17:")), sibling=MKISOFS))
of("ISO9660-VAL-ZISOFS-011", m("zisofs-size-is-signed", "takes the size for a number with a sign", (SPLIT, SPLIT + '        if size >> 31 == 1:\n            raise ValueError("a negative size")\n'), sibling=MKISOFS))
of("ISO9660-GRD-ZISOFS-012", m("unknown-block-size-is-not-compressed", "gives the stored bytes of a file whose entry it does not understand", (NO_ZF, "        if e and not 15 <= e.b[7] <= 20:\n            return None\n" + NO_ZF)))
of("iso9660-grd-zisofs-013 ISO9660-GRD-ZISOFS-013", m("damaged-block-is-zeros", "gives zeros for a block that it cannot read, and says nothing", (POINTERS, "            if not before <= a <= b <= total:\n                yield min(1 << log, size - (k << log))\n                continue\n"), ("                raise ValueError(f\"zisofs block: {e}\") from None\n", "                out = bytes(left)\n")))
of("iso9660-grd-zisofs-014 ISO9660-GRD-ZISOFS-014", m("block-behind-the-file", "reads a block where its pointer says, also behind the end of the stored file", (POINTERS, ""), (INFLATED, "                out = inflate(self.d.at(self.pieces(n)[0][0] + a, b - a))\n")))
of("iso9660-chk-zisofs-016 ISO9660-CHK-ZISOFS-016", m("no-sum-of-a-block", "does not test the sum behind a block", (INFLATED, "                out = zlib.decompressobj(-15).decompress(self.stored(n, a, b - a)[2:])\n")))
of("ISO9660-GRD-ZISOFS-015, ISO9660-CHK-ZISOFS-016", m("blocks-as-long-as-they-are", "puts what each block holds behind the one before", (LONG, "")))

# ---- the cut variants, beside the reader of the case
of("iso9660-val-joliet-bom ISO9660-VAL-JOLIET-004", "low-byte-of-a-unit", m("bom-dropped", "drops a U+FEFF at the start of a name as a byte order mark", (UCS2, UCS2.replace('"surrogatepass")', '"surrogatepass").removeprefix("\\ufeff")')), sibling=JOLIET))
of("iso9660-val-plain-shorter ISO9660-VAL-FILE-004", "location-once", m("first-name-size", "gives a second record with a location the size of the first", (PATH, "                if not r.dir and r.size:\n                    r.size = self.__dict__.setdefault(\"sizes\", {}).setdefault(r.ext, r.size)\n" + PATH), sibling=PLAIN))
of("iso9660-val-rock-names-cut ISO9660-VAL-RRNAME-003", "first-NM-alone", m("NM-decoded-piece-by-piece", "decodes each piece of a name alone", (NM_TEXT, NM_TEXT.replace('split(b"\\0")[0]', 'split(b"\\0")[0].decode("utf-8", "replace").encode()')), sibling=XORRISO))
