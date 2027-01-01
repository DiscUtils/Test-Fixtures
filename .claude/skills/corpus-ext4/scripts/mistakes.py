"""The careless readers of the ext4 cases, for proofs.py: each is ext4read.py with pieces of its text replaced.

MISTAKES: {name: ((old, new), ...)}; CASES: {case: [name, ...]}; BY_HAND: {case: (kind, reason)}, where a run tells nothing. case() gives a mistake its
name and its cases; a mistake that is there already is named alone. The pieces in capitals are carelessness that goes with another mistake: a reader
that tests less gives wrong data where a strict one gives an error."""
MISTAKES, CASES, BY_HAND = {}, {}, {}


def case(cases, name, *pairs):
    if pairs:
        assert name not in MISTAKES, name
        MISTAKES[name] = pairs
    assert name in MISTAKES, name
    for c in cases.split():
        CASES.setdefault(c, []).append(name)


def hand(cases, kind, reason):
    for c in cases.split():
        BY_HAND[c] = kind, reason


# ---- carelessness --------------------------------------------------------------------------------------------------------------------

TRUST = ("TRUST_INDEX = False", "TRUST_INDEX = True")
EMPTY = ("nodes = self.without_index(i, e)", "return []")                       # a folder with a bad index shows nothing
NO_INDEX = ("nodes = self.without_index(i, e)", "raise")                        # or it fails
DROP = ('''                line["errors"] = {"lstat": str(e) or "EIO"}
                return
''', '''                out.remove(line)
                return
''')
OUTSIDE = ('raise Bad(f"a place outside the image: {off}")', "return bytes(n)")
BEHIND = ('raise Bad("data behind the end of the volume")', "pass")
POINTER = ("            if not 0 < block < self.blocks:\n", "            if False:\n")
BLOCK = ("        if not 0 < n < self.blocks:\n", "        if False:\n")
HEADER = ("if magic != 0xF30A or entries > most or most > room or deep > 5 or depth is not None and deep != depth:", "if False:")
EXTENT = ("if size == 0 or at < after or start + size > self.blocks or start <= self.first:", "if False:")
DESC_SUM = ("            if not ok:\n                raise Refused(", "            if False:\n                raise Refused(")
TABLE = ('            if not low <= d["table"] <= min(high, self.blocks) - size or d["table"] <= self.sb_block:\n', "            if False:\n")
INODE_SUM = ("            if self.creator == 0 and ino not in self.raw_over:\n", "            if False:\n")
CHECKS = (DESC_SUM, TABLE, OUTSIDE)
MAPS = (HEADER, EXTENT, POINTER, BLOCK, OUTSIDE, BEHIND)
LOG = (("        if bad:\n", "        if False:\n"), ('raise Bad("a block of the log goes behind the end of the volume")', "continue"))
COMMIT = ('raise Bad(f"the commit of transaction {number} is wrong")', "return number")
LAX = [*MAPS, DESC_SUM, TABLE, INODE_SUM, ('if self.has["metadata_csum"] and (s[373] != 1 or crc32c(M32, s[:1020]) != le32(s, 1020)):', "if False:"),
       ('if len(node) > 60 and self.has["metadata_csum"]:', "if False:"), ("        if tail:\n", "        if False:\n"), ('        if self.has["metadata_csum"]:\n            end = at', "        if False:\n            end = at"),
       ('if self.has["metadata_csum"] and crc32c(crc32c(self.seed, struct.pack("<Q", i.acl))', 'if False and crc32c(crc32c(self.seed, struct.pack("<Q", i.acl))')]
NO_JOURNAL = ('        if self.compat & COMPAT["has_journal"]:\n', "        if False:\n")
LINKS = ('            raise Bad(f"inode {ino} has no link")\n', "            pass\n")
FLAGS = "i.mode, i.links, i.flags = le16(raw, 0), le16(raw, 26), le32(raw, 32)"
MAP = "if i.flags & FL_EXTENTS else self.pointers(i)\n        return i.map"
LENGTH = '''        """The size that a reader gives a file."""
        return i.size
'''


def length(text):
    """The size that a reader gives a file."""
    return LENGTH, LENGTH.replace("return i.size", text)


END = "((self.map(i) or [(0, 0)])[-1][0] + (self.map(i) or [(0, 0)])[-1][1]) * self.bs"

# ---- access lists --------------------------------------------------------------------------------------------------------------------

def refusing(test):
    """A superblock that a reader refuses although it is sound."""
    return "        self.descs = {}\n", f'        if {test}:\n            raise Refused("not supported")\n        self.descs = {{}}\n'


case("VAL-ACL-001", "acl-entries-of-8", ("            if tag in (2, 8):\n                if", "            if True:\n                if"))
case("VAL-ACL-001", "acl-as-stored", ('        out, at = [], 4\n        while at < len(value):', '        return value\n        out, at = [], 4\n        while at < len(value):'))
case("VAL-ACL-002", "acl-default-unknown", ('3: "system.posix_acl_default", ', ""))
case("VAL-ACL-003", "acl-from-the-mode", ('                    value = self.acl(value)\n', '''                    value = self.acl(value) or struct.pack("<I", 2) + b"".join(struct.pack("<HHI", t, i.mode >> n & 7, M32) for t, n in ((1, 6), (4, 3), (32, 0)))
'''))
case("DMG-ACL-004", "acl-version-unchecked", (" or le32(value, 0) != 1:", ":"), ('                raise Bad("an access list with an entry that is not known")\n', "                out.append((tag, perm, M32))\n                at += 4\n"))
case("VAL-ACL-006", "acl-default-of-folders-only", ("            if idx in (2, 3):\n", '            if idx == 3 and i.type != "dir":\n                continue\n            if idx in (2, 3):\n'))
case("VAL-ACL-007", "acl-validated", ("            tag, perm = le16(value, at), le16(value, at + 2)\n",
     "            tag, perm = le16(value, at), le16(value, at + 2)\n            if perm > 7 or out and tag < out[-1][0]:\n                return None\n"))

# ---- block maps ----------------------------------------------------------------------------------------------------------------------

case("VAL-BLOCKMAP-001 VAL-EXTENT-001", "extents-always", (MAP, MAP.replace("if i.flags & FL_EXTENTS", "if True")), *MAPS)
case("VAL-BLOCKMAP-002 VAL-DIR-013", "no-single-indirect", ("        if top[12]:\n", "        if False:\n"))
case("VAL-BLOCKMAP-003", "double-one-late", ("below(top[13], 2, 12 + per)", "below(top[13], 2, 13 + per)"))
case("VAL-BLOCKMAP-004", "no-triple-indirect", ("        if top[14]:\n", "        if False:\n"))
case("VAL-BLOCKMAP-005", "last-pointer-left-out", ('enumerate(struct.unpack(f"<{per}I", self.block(block))):', 'enumerate(struct.unpack(f"<{per}I", self.block(block))[:-1]):'))
case("VAL-BLOCKMAP-006", "pointers-of-31-bits", ("                add(n, top[n])", "                add(n, top[n] & 0x7FFFFFFF)"), ("                    add(at + n, b)", "                    add(at + n, b & 0x7FFFFFFF)"))
case("VAL-BLOCKMAP-007", "pointers-1024-a-block", ("below(top[13], 2, 12 + per)", "below(top[13], 2, 12 + 1024)"), ("below(top[14], 3, 12 + per + per * per)", "below(top[14], 3, 12 + 1024 + 1024 * 1024)"),
     ("at + n * per ** (level - 1)", "at + n * 1024 ** (level - 1)"))
case("VAL-BLOCKMAP-008", "pointers-of-8-bytes", ('enumerate(struct.unpack(f"<{per}I", self.block(block))):', 'enumerate(x & M32 for x in struct.unpack(f"<{per // 2}Q", self.block(block))):'))
case("VAL-BLOCKMAP-009", "triple-end-of-32-bits", ("        if top[14]:\n", "        if top[14] and 12 + per + per ** 2 + per ** 3 & M32 > 12 + per + per ** 2:\n"))
case("VAL-BLOCKMAP-010", "zero-pointer-ends", ("            if top[n]:\n                add(n, top[n])\n", "            if not top[n]:\n                return out\n            add(n, top[n])\n"))
case("VAL-BLOCKMAP-010", "zero-pointer-is-block-0", ("            if top[n]:\n", "            if n * self.bs < i.size:\n"), POINTER)
case("VAL-BLOCKMAP-011 VAL-EXTENT-020 VAL-INODE-003", "ends-at-the-last-block", length(f"return min(i.size, {END})"))
case("VAL-BLOCKMAP-012", "no-blocks-no-size", length("return i.size if i.count else 0"))
case("VAL-BLOCKMAP-013", "zero-entry-is-block-0", ("                if b == 0:\n", "                if b == 0 and level > 1:\n"), POINTER)
case("VAL-BLOCKMAP-014", "zero-indirect-is-block-0", ("        if top[12]:\n", "        if True:\n"), BLOCK, POINTER, OUTSIDE, BEHIND)
case("GRD-BLOCKMAP-016", "pointers-untested", POINTER, OUTSIDE, BEHIND)

# ---- casefold ------------------------------------------------------------------------------------------------------------------------

case("VAL-CASEFOLD-001", "encoding-flags-refused", refusing("le16(s, 0x27E)"))
case("VAL-CASEFOLD-001 VAL-CASEFOLD-003 VAL-CASEFOLD-006 VAL-CASEFOLD-009 VAL-CASEFOLD-010", "gives-folded-names", ("        name = entry[0]\n        if not crypt:\n            return name",
     "        name = entry[0]\n        if not crypt:\n            return i.flags & FL_CASEFOLD and fold(name) or name"))
case("VAL-CASEFOLD-002", "hash-of-the-raw-name", ("        if i.flags & FL_CASEFOLD:\n            folded", "        if False:\n            folded"), TRUST)
case("VAL-CASEFOLD-005", "hash-computed-not-stored", ("h = entry[3][0] if self.hashed_names(i) else", "h ="), TRUST)
case("VAL-CASEFOLD-007 DMG-HTREE-017", "index-trusted", TRUST)
case("VAL-CASEFOLD-011", "fold-invalid-names", ('        text = raw.decode("utf-8")\n    except', '        text = raw.decode("utf-8", "replace")\n    except'), TRUST)
case("VAL-CASEFOLD-012", "fold-newer-unicode", ("c if ord(c) in NEWER else c.casefold()", "c.casefold()"), TRUST)
case("VAL-CASEFOLD-013", "fold-without-nfd", ('return unicodedata.normalize("NFD", text)', "return text"), TRUST)
case("VAL-CASEFOLD-014", "first-name-at-24-ends", ("        size, at, out = len(b), 0, []\n", "        size, at, out = len(b), 24 if n == 0 and len(b) == self.bs else 0, []\n"), ('raise Bad("a wrong record length in a folder")', "return out"))
case("VAL-CASEFOLD-014", "first-name-at-24", ("        size, at, out = len(b), 0, []\n", "        size, at, out = len(b), 24 if n == 0 and len(b) == self.bs else 0, []\n"))
case("VAL-CASEFOLD-015", "fold-keeps-ignorables", (" if not ignorable(c))", ")"), TRUST)

# ---- encryption ----------------------------------------------------------------------------------------------------------------------

CRYPT_NONE = ('raise Bad("an encrypted object without a context")', "return None")
case("VAL-CRYPT-001", "encrypted-bytes-as-content", ('crypt = self.crypt(i, "file") if i.flags & FL_ENCRYPT else None', "crypt = None"))
case("VAL-CRYPT-002", "context-in-the-inode-only", ("for idx, name, v in self.all_attributes(i) if idx == 9", "for idx, name, v in self.attributes_inside(i) if idx == 9"), CRYPT_NONE)
case("VAL-CRYPT-003", "decrypts-up-to-the-size", ("crypt.data((off + k) // unit, self.at(at + k, unit))", 'crypt.data((off + k) // unit, self.at(at + k, unit)[:max(0, i.size - off - k)].ljust(unit, b"\\0"))'))
case("VAL-CRYPT-004 VAL-NAME-007", "encrypted-names-end-at-nul", ("        name = entry[0]\n        if not crypt:", '        name = entry[0].split(b"\\0")[0] if crypt else entry[0]\n        if not crypt:'))
case("VAL-CRYPT-004 VAL-NAME-007", "encrypted-names-without-slash", ("                    out.append((name, ino, kind, own, n))", '                    if b"/" not in name and b"\\0" not in name:\n                        out.append((name, ino, kind, own, n))'))
case("VAL-CRYPT-005", "hash-of-the-shown-name", ("self.hash_of(i, name, version)[0]", "self.hash_of(i, shown_locked(name) if i.flags & FL_ENCRYPT else name, version)[0]"), TRUST)
case("VAL-CRYPT-006", "context-needed-everywhere", ('''                line.update(self.stat(i, kind))
''', '''                line.update(self.stat(i, kind))
                if above and self.inode(above[-1]).flags & FL_ENCRYPT and not i.flags & FL_ENCRYPT:
                    raise Bad("an object without a context in an encrypted folder")
'''))
case("VAL-CRYPT-007", "context-1-read-as-2", ("self.who, self.nonce = raw[4:12], raw[12:28]", 'self.who, self.nonce = raw[8:24], raw[12:28]'))
case("VAL-CRYPT-008", "context-2-read-as-1", ("self.who, self.nonce = raw[8:24], raw[24:40]", "self.who, self.nonce = raw[4:12], raw[12:28]"))
case("VAL-CRYPT-009", "hctr2-unknown", (" (1, 10), (7, 8))", " (7, 8))"))
case("VAL-CRYPT-012", "direct-key-refused-of-version-1", ("self.flags & (~7 if version == 1", "self.flags & (~3 if version == 1"))
case("VAL-CRYPT-013", "direct-key-refused-of-version-2", ("if version == 1 else ~31)", "if version == 1 else ~27)"))
case("VAL-CRYPT-010", "name-padding-kept", ('return out.rstrip(b"\\0")', "return out"))
case("VAL-CRYPT-011", "name-in-whole-blocks", ("out = self.unpadded(key, iv, raw)", "out = self.unpadded(key, iv, raw[:len(raw) // 16 * 16])"))
case("VAL-CRYPT-014", "lblk-flag-ignored", ("self.master = vol.keys.get(self.who)", "self.master, self.flags = vol.keys.get(self.who), self.flags & ~24"))
case("VAL-CRYPT-015", "data-unit-below-a-block", ("            if raw[4]:\n", '            if raw[4] and 1 << raw[4] >= vol.bs:\n                raise Bad("a data unit that is not below a block")\n            if raw[4]:\n'))
case("VAL-CRYPT-016 VAL-CRYPT-017", "link-text-as-stored", ("        if crypt:\n            n = le16(text, 0)", "        if False:\n            n = le16(text, 0)"))
case("VAL-CRYPT-017", "link-length-from-the-size", ("raw = text[2:2 + n]", "raw = text[2:]"))
case("VAL-CRYPT-018", "link-below-a-block", ("if n == 0 or n + 2 > len(text):", "if n == 0 or n + 2 >= min(len(text), self.bs - 1):"))
case("VAL-CRYPT-019", "crypt-by-the-feature", (FLAGS, FLAGS + '\n        i.flags &= M32 if self.has["encrypt"] else ~FL_ENCRYPT'))
case("VAL-CRYPT-020", "holes-decrypted", ("            if at is None:\n                out += bytes(n)\n                continue\n", '''            if at is None:
                for k in range(0, n, unit):
                    out += crypt.data((off + k) // unit, bytes(unit))
                continue
'''))
case("VAL-CRYPT-021", "sm4-in-version-1", ("((1, 4), (5, 6), (9, 9)) if version == 1", "((1, 4), (5, 6), (9, 9), (7, 8)) if version == 1"))
case("VAL-CRYPT-022", "zero-block-is-a-hole", ("                out += crypt.data((off + k) // unit, self.at(at + k, unit))", "                out += crypt.data((off + k) // unit, self.at(at + k, unit)) if any(self.at(at + k, unit)) else bytes(unit)"))
case("VAL-CRYPT-023", "data-unit-ignored", ("            if raw[4]:\n", "            if False:\n"))
case("VAL-CRYPT-024", "inode-hash-in-64-bits", ("+ index & 0xFFFFFFFF\n", "+ index\n"))
case("VAL-CRYPT-025", "one-key-for-all", ("self.master = vol.keys.get(self.who)", "self.master = next(iter(vol.keys.values()), None)"))
case("CHK-CRYPT-027 CHK-CRYPT-031", "failing-files-left-out", ("            except Bad as e:\n                errors[e.op or", "            except Bad as e:\n                out.remove(line)\n                return\n                errors[e.op or"))

# ---- checksums -----------------------------------------------------------------------------------------------------------------------

SUM_SB = 'if self.has["metadata_csum"] and (s[373] != 1 or crc32c(M32, s[:1020]) != le32(s, 1020)):'
SEED = 'self.seed = le32(s, 0x270) if self.has["csum_seed"] else crc32c(M32, self.uuid)'
case("VAL-CSUM-001", "sums-without-the-feature", (SUM_SB, "if crc32c(M32, s[:1020]) != le32(s, 1020):"))
case("VAL-CSUM-002", "crc16-unknown", ('            elif self.has["gdt_csum"]:\n                ok = crc16(crc16(crc16(0xFFFF, self.uuid), p32(g)), raw[:30] + (raw[32:] if self.has["64bit"] else b""))',
     '            elif self.has["gdt_csum"]:\n                ok = crc32c(crc32c(self.seed, p32(g)), raw[:30] + b"\\0\\0" + raw[32:]) & 0xFFFF'))
case("VAL-CSUM-003", "crc16-over-32-bytes", ('raw[:30] + (raw[32:] if self.has["64bit"] else b"")', "raw[:30]"))
case("VAL-CSUM-004", "sum-of-groups-whole", ("raw[:30] + b\"\\0\\0\" + raw[32:]) & 0xFFFF == le16(raw, 30)", "raw[:30] + b\"\\0\\0\" + raw[32:]) == le16(raw, 30)"))
case("VAL-CSUM-005 VAL-CSUM-013", "seed-without-the-feature", (SEED, SEED.replace('if self.has["csum_seed"]', "if True")))
case("VAL-CSUM-006", "seed-from-the-uuid", (SEED, "self.seed = crc32c(M32, self.uuid)"))
case("VAL-CSUM-007", "inode-sum-of-32-bits", ("wide = self.isize > 128 and stored >= 4\n        text", "wide = True\n        text"))
case("VAL-CSUM-008", "inode-sum-over-its-high-half", ('(b"\\0\\0" if wide else raw[130:132])', "raw[130:132]"))
case("VAL-CSUM-009", "inode-sum-wide-by-the-size", ("wide = self.isize > 128 and stored >= 4\n        text", "wide = self.isize > 128\n        text"))
case("VAL-CSUM-010", "index-tail-forgotten", (' - (8 if self.has["metadata_csum"] else 0)) // 8', ") // 8"), NO_INDEX)
SKIP = ('            out += self.in_block(i, b, n, self.has["metadata_csum"] and not (n == 0 and i.flags & FL_INDEX))\n', '''            try:
                out += self.in_block(i, b, n, self.has["metadata_csum"] and not (n == 0 and i.flags & FL_INDEX))
            except Bad:
                pass
''')
case("DMG-CSUM-011", "bad-folder-blocks-left-out", SKIP)
case("VAL-HTREE-018", "first-block-of-a-long-folder-is-an-index", (SKIP[0], '            if n == 0 and i.size > self.bs and self.has["dir_index"]:\n                continue\n' + SKIP[1]))
case("VAL-CSUM-012", "attribute-sum-without-the-block", ('crc32c(self.seed, struct.pack("<Q", i.acl))', "self.seed"))
case("VAL-CSUM-014", "seed-means-sums", (SUM_SB, 'self.has["metadata_csum"] |= self.has["csum_seed"]\n        ' + SUM_SB))
case("VAL-XATTR-024", "no-sums-no-seed", (SEED, SEED + '\n        self.seed = self.seed if self.has["metadata_csum"] else 0'))
case("CHK-CSUM-015 CHK-GROUP-036 CHK-JOURNAL-057 CHK-JOURNAL-058 GRD-GROUP-040", "broken-volume-is-empty", ("    def __init__(self, path, journal=None, replay=True, keys=()):\n", '''    def __init__(self, *given):
        self.broken = False
        try:
            self.begin(*given)
        except Refused:
            self.broken = True

    def begin(self, path, journal=None, replay=True, keys=()):
'''), ("        text = lambda b: b.decode", '''        if self.broken:
            return [{"volume": {"format": "ext4", "label": None, "uuid": None}}, {"path": "/", "type": "dir", "errors": None}]
        text = lambda b: b.decode'''))
case("VAL-CSUM-016", "crc16-wins", ('            if self.has["metadata_csum"]:\n                ok', '            if self.has["metadata_csum"] and not self.ro & 0x10:\n                ok'), ('            elif self.has["gdt_csum"]:\n', "            elif self.ro & 0x10:\n"))
case("CHK-CSUM-017 GRD-INODE-032 DMG-LINK-003 DMG-LINK-007 CHK-INODE-031 GRD-INODE-029", "bad-inodes-left-out", DROP)
case("VAL-CSUM-018", "inode-sum-of-every-system", ("if self.creator == 0 and ino not in self.raw_over:", "if ino not in self.raw_over:"))

# ---- folders -----------------------------------------------------------------------------------------------------------------------

STEP = "if step < 8 + 3 + nlen & ~3 or step & 3 or at + step > size:"
NLEN = ("nlen = le32(b, at), le16(b, at + 4), b[at + 6]\n", "nlen = le32(b, at), le16(b, at + 4), le16(b, at + 6)\n")
TYPE = "        return i.type\n"
KINDS = '{1: "file", 2: "dir", 3: "chardev", 4: "blockdev", 5: "fifo", 6: "socket", 7: "symlink"}'
case("VAL-DIR-001 VAL-DIR-004", "name-length-of-16-bits", NLEN, (STEP, "if step < 8 or step & 3 or at + step > size:"))
case("VAL-SUPER-007", "type-of-the-entry-alone", ('kind = b[at + 7] if self.has["filetype"] else None', "kind = b[at + 7]"), (TYPE, f'        return {KINDS}.get(listed, "file")\n'))
case("VAL-DIR-002 VAL-DIR-011", "type-of-the-entry", ('kind = b[at + 7] if self.has["filetype"] else None', "kind = b[at + 7]"), (TYPE, f"        return {KINDS}.get(listed, i.type)\n"))
case("VAL-DIR-003 VAL-DIR-021 VAL-DIR-011", "type-of-the-entry-or-unknown", ('kind = b[at + 7] if self.has["filetype"] else None', "kind = b[at + 7]"), (TYPE, f'        return {KINDS}.get(listed, "other" if listed is not None else i.type)\n'))
case("VAL-DIR-005 CHK-DIR-022 VAL-SUPER-002", "tail-is-an-entry", ("        if tail:\n", "        if False:\n"), ("            if ino:\n                name", "            if ino or b[at + 7] == 0xDE:\n                name"))
case("VAL-DIR-006", "slack-listed", ("            at += step\n        return out", '''            k = at + (8 + nlen + 3 & ~3)
            while ino and k + 8 < at + step and le32(b, k) and 8 + b[k + 6] <= le16(b, k + 4) and b[k + 6]:
                out.append((b[k + 8:k + 8 + b[k + 6]], le32(b, k), None, None, n))
                k += le16(b, k + 4)
            at += step
        return out'''))
case("VAL-DIR-007", "deleted-listed", ("            if ino:\n                name", "            if ino or 0 < nlen and b[at + 8]:\n                name"))
case("VAL-DIR-008", "block-ends-at-a-deleted-entry", ("            if ino:\n                name", "            if not ino and at == 0:\n                return out\n            if ino:\n                name"))
case("VAL-DIR-009", "length-65535-as-it-is", ("if step in (0, 65535):", "if step == 0:"), ("step = step & 65532 | (step & 3) << 16", "pass"))
case("VAL-DIR-010", "length-0-as-it-is", ("if step in (0, 65535):", "if step == 65535:"))
INLINE_DIR = "return [*self.in_block(i, i.data[4:], 0, False), *(self.in_block(i, value, 0, False) if len(value) >= 12 else [])]"
case("VAL-DIR-012", "inline-folder-as-one-run", (INLINE_DIR, "return self.in_block(i, (i.data[4:] + value)[:len(i.data) - 4 + len(value)], 0, False)"))
case("VAL-DIR-012", "inline-folder-in-the-inode-only", (INLINE_DIR, "return self.in_block(i, i.data[4:], 0, False)"))
case("VAL-DIR-014", "names-by-the-stored-hash", ("        same = lambda e: self.equal(i, e[0], name)  # noqa: E731\n", '''        same = lambda e: self.equal(i, e[0], name)  # noqa: E731
        if self.hashed_names(i):
            crypt = self.crypt(i, "names")
            if crypt.master:
                plain = crypt.name(name)
                h = siphash(crypt.hash_key(), fold(plain) or plain)
                same = lambda e: e[3] == (h >> 32 & ~1, h & M32)  # noqa: E731
'''))
case("DMG-DIR-015", "folder-by-its-map", ("        for n in range(i.size // self.bs):\n", f"        for n in range({END} // self.bs):\n"))
hand("GRD-DIR-016 GRD-DIR-017", "choice", "a reader that does not test the entry lists a and b, and Linux lists less without an error: both are right answers; what is left is the read past the block")
hand("GRD-DIR-018", "choice", "a reader that does not test the number finds no inode there and leaves a out, or has an error at a: both are right answers; what is left is the read outside the tables")
case("VAL-DIR-023", "length-0-ends-the-folder", ("if step in (0, 65535):", "if step == 65535:"), (SKIP[0], SKIP[1].replace("pass", "break")))
case("VAL-DIR-023", "length-0-for-ever", ("if step in (0, 65535):", "if step == 65535:"), (STEP, "if step and (step < 8 + 3 + nlen & ~3 or step & 3 or at + step > size):"))
case("VAL-DIR-019", "names-up-to-nul", ("name = b[at + 8:at + 8 + nlen]\n", 'name = b[at + 8:at + step].split(b"\\0")[0]\n'), ('if not (nlen == 1 and name[0:1] == b"." or nlen == 2 and name == b".."):', 'if name not in (b".", b".."):'))
case("GRD-DIR-020", "slash-in-a-name", ('if b"/" in name and not i.flags & FL_ENCRYPT:', "if False:"))
HOLE = "                continue                                               # a hole\n"
case("VAL-DIR-024", "folder-ends-at-a-hole", (HOLE, "                break\n"))
case("VAL-DIR-025", "names-in-a-table", ("                for entry in names:\n                    try:", "                for entry in {e[0]: e for e in names}.values():\n                    try:"))

# ---- extents ---------------------------------------------------------------------------------------------------------------------

UNWRITTEN = "            unwritten = size > 0x8000\n            size -= 0x8000 if unwritten else 0\n            if size"
CHILD = "                child = le32(e, 4) | le16(e, 8) << 32\n"
APPEND = "            out.append((at, size, start, unwritten))\n        return out"
case("VAL-EXTENT-002", "extents-in-the-inode-only", (CHILD, "                continue\n                child = le32(e, 4) | le16(e, 8) << 32\n"))
case("VAL-EXTENT-003", "first-index-only", ("        for n in range(entries):\n            e = node", "        for n in range(min(entries, 1) if deep else entries):\n            e = node"))
case("VAL-EXTENT-004", "one-index-level", ("        out, after = [], 0\n        for n in range(entries):\n            e = node", "        deep, out, after = 0 if depth is not None else deep, [], 0\n        for n in range(entries):\n            e = node"), *MAPS)
case("VAL-EXTENT-005", "depth-below-5", ("or deep > 5 or", "or deep > 4 or"))
case("VAL-EXTENT-006", "extent-low-half", ("le16(e, 4), le32(e, 8) | le16(e, 6) << 32", "le16(e, 4), le32(e, 8)"), EXTENT)
case("VAL-EXTENT-007", "leaf-low-half", (CHILD, "                child = le32(e, 4)\n"), ('crc32c(i.seed, node[:tail]) != le32(node, tail)', "False"), *MAPS)
case("VAL-EXTENT-008", "length-32768-unwritten", (UNWRITTEN, "            unwritten = size >= 0x8000\n            size = (size - 0x8000 or 0x8000) if unwritten else size\n            if size"))
case("VAL-EXTENT-009", "unwritten-bit-in-the-length", (UNWRITTEN, "            unwritten = False\n            if size"), EXTENT, OUTSIDE, BEHIND)
case("VAL-EXTENT-009 VAL-EXTENT-017", "unwritten-is-data", (APPEND, APPEND.replace("unwritten", "False")))
case("VAL-EXTENT-011 VAL-EXTENT-013 VAL-VERITY-001 VAL-EXTENT-021", "size-from-the-map", length(f"return {END}"))
case("VAL-EXTENT-012 VAL-INODE-003", "offsets-of-32-bits", ("lo, hi = max(at * self.bs, pos), min((at + count) * self.bs, end)", "lo, hi = max(at * self.bs & M32, pos), min((at * self.bs & M32) + count * self.bs, end)"), ("block * self.bs + lo - at * self.bs", "block * self.bs + lo - (at * self.bs & M32)"))
case("VAL-EXTENT-014", "extent-block-of-its-full-room", ("entries > most or most > room or", "entries > most or most != room or"))
SHIFT = "        if out and depth is None and i.type == 'file':\n            out = [(a - out[0][0], *rest) for a, *rest in out]\n        return out"
case("VAL-EXTENT-015 VAL-EXTENT-018", "first-extent-at-0", (APPEND, APPEND.replace("        return out", SHIFT)))
case("VAL-EXTENT-016", "unused-bits-of-an-index", (CHILD, "                child = le32(e, 4) | le32(e, 8) << 32\n"))
case("VAL-EXTENT-016", "stale-index-entries", ("        for n in range(entries):\n            e = node", "        for n in range(most if deep else entries):\n            e = node"), *MAPS)
case("VAL-EXTENT-019", "extents-end-to-end", ("            at = le32(e, 0)\n            if deep:", "            at = le32(e, 0) if deep else after\n            if deep:"))
case("GRD-EXTENT-028", "length-0-left-out", ("            if size == 0 or at < after or start + size > self.blocks or start <= self.first:", "            if size == 0:\n                continue\n            if False:"), BEHIND, OUTSIDE)
case("GRD-EXTENT-030", "extents-untested", EXTENT, OUTSIDE, BEHIND)
case("GRD-EXTENT-032", "extent-start-tested-alone", ("start + size > self.blocks or start <= self.first", "start >= self.blocks or start <= self.first"), OUTSIDE, BEHIND)
case("CHK-EXTENT-034", "bad-extent-block-is-empty", ('raise Bad("the checksum of an extent block is wrong")', "return []"))
case("VAL-EXTENT-035", "unwritten-folder-is-empty", ("if piece[2] is None and not self.unwritten_at(i, n):", "if piece[2] is None:"))
case("VAL-EXTENT-037", "room-of-a-root", ("or most > room or", "or most != room or"))

# ---- fast commits ---------------------------------------------------------------------------------------------------------------

FC = '        if not getattr(self, "fc", None):\n'
FC_ADD = "        unwritten = size > 0x8000\n        size -= 0x8000 if unwritten else 0\n        self.cut(ino, at, size)\n"
FC_CRC = ("total = crc32c(total, b[at:at + 4] + value)", "total = crc32c(total, b[at:at + 4] + b[at + 4:at + 4 + le16(b, at + 2)])")
FC_YIELD = "yield tag, b[at + 4:at + 4 + size], at"
FC_UNKNOWN = "                if tag not in range(1, 10):\n"
FC_TID = ("                    if le32(value, 4) != self.tid:\n", "                    if False:\n")
FC_TAIL_TID = ("if le32(value, 0) != self.tid or le32(value, 4) != total:", "if le32(value, 4) != total:")
case("VAL-FASTCOMMIT-001", "fc-needs-the-flag", (FC, FC.replace("):\n", ') or not self.has["fast_commit"]:\n')))
case("VAL-FASTCOMMIT-015 VAL-FASTCOMMIT-021 VAL-FASTCOMMIT-001", "fc-ignored", (FC, "        if True:\n"))
case("VAL-FASTCOMMIT-003", "fc-sum-goes-on", ("waiting, total, good = [], 0, True", "waiting, good = [], True"), ("                        if good:\n                            return out\n                        raise Bad(\"a fast commit without a tail that is right\")", "                        return out"))
case("VAL-FASTCOMMIT-004 VAL-FASTCOMMIT-007", "fc-last-byte-is-a-tag", ("        while at + 4 <= len(b):\n            tag, size", "        while at < len(b):\n            tag, size"), ("                    if good:\n                        return out\n                    raise Bad(f\"a fast commit's tag {tag} is not known\")", "                    return []"))
case("VAL-FASTCOMMIT-006", "fc-empty-pad-ends", (FC_UNKNOWN, "                if tag == 7 and not value:\n                    return out\n" + FC_UNKNOWN))
case("VAL-FASTCOMMIT-008", "fc-length-32768-unwritten", (FC_ADD, FC_ADD.replace("size > 0x8000", "size >= 0x8000").replace("size -= 0x8000 if unwritten else 0", "size = (size - 0x8000 or 0x8000) if unwritten else size")))
case("VAL-FASTCOMMIT-010", "fc-inode-of-256", ("        if tag == 6:\n", "        if tag == 6 and len(value) < 260:\n            return\n        if tag == 6:\n"))
case("VAL-FASTCOMMIT-034", "fc-inode-of-its-full-size", (FC_YIELD, "yield tag, b[at + 4:at + 4 + (size if tag != 6 else 4 + self.vol.isize)], at"), FC_CRC)
case("VAL-FASTCOMMIT-012", "fc-new-folder-is-empty", ("        names = list(vol.listed(i))\n", "        if vol.folders.get(folder) == []:\n            return\n        names = list(vol.listed(i))\n"))
case("VAL-FASTCOMMIT-013", "fc-unlink-ignored", ("        elif tag in (3, 4, 5):\n", "        elif tag in (3, 4):\n"))
case("VAL-FASTCOMMIT-014", "fc-name-up-to-nul", (FC_YIELD, 'yield tag, b[at + 4:at + 4 + size] if tag not in (3, 4, 5) else b[at + 4:at + 12] + b[at + 12:].split(b"\\0")[0], at'), FC_CRC)
case("VAL-FASTCOMMIT-016 DMG-FASTCOMMIT-018 CHK-FASTCOMMIT-043", "fc-tail-untested", ("                    if le32(value, 0) != self.tid or le32(value, 4) != total:\n", "                    if False:\n"),
     ("                    if good:\n                        return out\n                    raise Bad(f\"a fast commit's tag {tag} is not known\")", "                    return out + waiting"),
     ("                waiting.append((tag, value))\n        return out", "                waiting.append((tag, value))\n        return out + waiting"))
case("VAL-FASTCOMMIT-017", "fc-pad-ends", (FC_UNKNOWN, "                if tag == 7:\n                    return out\n" + FC_UNKNOWN))
case("DMG-FASTCOMMIT-018", "fc-failure-ignored", ('raise Refused(f"the fast commits: {e}")', "pass"))
case("VAL-FASTCOMMIT-019", "fc-by-the-volume", ("        if self.incompat & 32:\n", '        if vol.has["fast_commit"]:\n'))
case("VAL-FASTCOMMIT-019", "fc-flags-have-to-agree", ("        if self.incompat & 32:\n", '        if vol.has["fast_commit"] and not self.incompat & 32:\n            raise Bad("no fast commits in the journal")\n        if self.incompat & 32:\n'))
case("VAL-FASTCOMMIT-020", "log-wraps-behind-the-fc-area", ("        while at >= self.last:\n            at -= self.last - self.first\n", "        while at >= self.maxlen:\n            at -= self.maxlen - self.first\n"))
case("VAL-FASTCOMMIT-023", "fc-extent-low-half", ("le32(value, 12) | le16(value, 10) << 32", "le32(value, 12)"))
case("VAL-FASTCOMMIT-024", "fc-name-added-twice", ("        elif not there:\n", "        elif there is None or there[1] == ino:\n"))
case("VAL-FASTCOMMIT-026", "fc-sum-from-the-block's-start", ("waiting, total, good = [], 0, True\n                    continue", "waiting, good = [], True\n                    total = total if at + 4 + len(value) < len(b) else 0\n                    continue"))
case("VAL-FASTCOMMIT-027", "fc-first-mapping-stays", (FC_ADD, FC_ADD.replace("        self.cut(", "        if any(a <= at < a + n for a, n, _, _ in self.map(ino)):\n            return\n        self.cut(")))
case("DMG-FASTCOMMIT-028", "fc-plain-name-in-an-encrypted-folder", ('raise Bad("a plain name for an encrypted folder")', "pass"))
case("VAL-FASTCOMMIT-029", "fc-block-map-copied", ("        if ino not in vol.maps and le32(new, 32) & FL_EXTENTS:\n            vol.maps[ino] = self.map_before(ino, old)\n", "        vol.maps.pop(ino, None)\n"), ("return old[40:100] if le32(new, 32) & FL_EXTENTS else new[40:100]", "return new[40:100]"), *MAPS)
case("VAL-FASTCOMMIT-030", "fc-dropped-for-a-missing-inode", ("            self.apply(tag, value)\n", '''            if tag in (4, 5):
                ino = le32(value, 4)
                if not le16(vol.raw_over.get(ino) or vol.at(vol.place(ino), 128), 26):
                    vol.raw_over, vol.maps, vol.folders, vol.cache = {}, {}, {}, {}
                    return
            self.apply(tag, value)
'''))
case("VAL-FASTCOMMIT-031", "fc-old-map-stays", ("            links, self.vol.maps[ino] = 0, []\n", "            links = 0\n"), (" or not le16(old, 26):", ":"))
case("VAL-FASTCOMMIT-032 VAL-FASTCOMMIT-050", "fc-transaction-untested", FC_TID, FC_TAIL_TID)
case("VAL-FASTCOMMIT-033", "fc-content-in-the-inode-left-out", ("return old[40:100] if le32(new, 32) & FL_EXTENTS else new[40:100]", "return old[40:100]"))
case("VAL-FASTCOMMIT-034", "fc-rest-of-the-inode-zero", (" + new[100:] + old[len(new):]", " + new[100:] + bytes(len(old) - len(new))"))
case("VAL-FASTCOMMIT-035", "fc-range-with-a-sign", ("        self.cut(le32(value, 0), le32(value, 4), le32(value, 8))\n", "        if le32(value, 8) < 1 << 31:\n            self.cut(le32(value, 0), le32(value, 4), le32(value, 8))\n"))
case("VAL-FASTCOMMIT-037", "fc-area-of-zeros-refused", ("            if n == self.area[0] and le16(b, 0) != 9:\n                return []\n", '            if n == self.area[0] and le16(b, 0) != 9:\n                raise Bad("no head")\n'))
case("CHK-FASTCOMMIT-041", "fc-error-drops-the-log", ("            if n == self.area[0] and le16(b, 0) != 9:\n                return []\n", ""), ("                        if good:\n                            return out\n                        raise Bad(\"a fast commit without", "                        raise Bad(\"a fast commit without"),
     ('raise Refused(f"the fast commits: {e}")', "self.over, self.raw_over, self.maps, self.folders, self.cache = {}, {}, {}, {}, {}"))
case("VAL-FASTCOMMIT-039", "fc-area-of-0-blocks", ("size = be32(s, 84) or 256", "size = be32(s, 84)"))
case("VAL-FASTCOMMIT-040", "fc-unwritten-mark-dropped", ("*self.vol.maps[ino], (at, size, start, unwritten)]", "*self.vol.maps[ino], (at, size, start, False)]"))
case("CHK-FASTCOMMIT-043", "fc-features-unchecked", ('raise Bad("a fast commit with a feature that is not known")', "pass"))
case("CHK-FASTCOMMIT-044", "fc-unknown-tag-left-out", (FC_UNKNOWN, "                if False:\n"))
case("VAL-FASTCOMMIT-048", "fc-old-inode-checked", ("        old = vol.raw_over.get(ino) or vol.at(vol.place(ino), vol.isize)\n        raw = old[:0]", "        if ino not in vol.raw_over and any(vol.at(vol.place(ino), 128)):\n            try:\n                vol.inode(ino)\n            except Bad:\n                return\n        old = vol.raw_over.get(ino) or vol.at(vol.place(ino), vol.isize)\n        raw = old[:0]"))
case("VAL-FASTCOMMIT-049", "fc-names-by-bytes", ("there = next((e for e in names if vol.equal(i, e[0], name)), None)", "there = next((e for e in names if e[0] == name), None)"))
case("VAL-FASTCOMMIT-051", "fc-del-range-ignored", ("        elif tag == 2:\n", "        elif tag == 20:\n"))

# ---- groups -------------------------------------------------------------------------------------------------------------------------

SKIP_META = "        skip = 1 if self.has_super(g) else 0\n"
SB_BLOCK = "self.sb_block = 1 if self.bs == 1024 else 0"
DSIZE = 'self.dsize = le16(s, 254) if self.has["64bit"] else 32'
UNREAD = ("        i = Inode()\n        i.ino, i.raw = ino, raw\n", '        if (ino - 1) % self.ipg >= self.ipg - self.desc((ino - 1) // self.ipg)["unused"]:\n            raise Bad("not in use")\n        i = Inode()\n        i.ino, i.raw = ino, raw\n')
UNINIT = ("        i = Inode()\n        i.ino, i.raw = ino, raw\n", '        if self.desc((ino - 1) // self.ipg)["flags"] & 1:\n            raise Bad("not in use")\n        i = Inode()\n        i.ino, i.raw = ino, raw\n')
OPEN = "        self.check_groups()\n\n    def label"
case("VAL-GROUP-001", "crc16-without-the-feature", ("            else:\n                ok = True\n", '            else:\n                ok = crc16(crc16(crc16(0xFFFF, self.uuid), p32(g)), raw[:30]) == le16(raw, 30)\n'))
case("VAL-GROUP-002", "inodes-above-one-block", refusing("self.ipg <= self.bs // self.isize"))
SCAN = '''        walk("/", 2, None, ())
        have = {x.get("object") for x in out[1:]}
        for g in range(self.groups):
            for k in range(self.ipg):
                raw = self.at(self.desc(g)["table"] * self.bs + k * self.isize, 128)
                if g * self.ipg + k + 1 not in have and k + g * self.ipg > 10 and le16(raw, 26) and le16(raw, 0) >> 12 in TYPES:
                    out.append({"path": f"/inode {g * self.ipg + k + 1}", "type": TYPES[le16(raw, 0) >> 12], "size": le32(raw, 4), "errors": None})
'''
case("VAL-GROUP-004", "inode-tables-listed", ('        walk("/", 2, None, ())\n', SCAN))
case("VAL-GROUP-005 VAL-GROUP-006 VAL-GROUP-007", "descriptors-in-one-table", ('if not self.has["meta_bg"] or nr < le32(self.sb, 0x104):', "if True:"), *CHECKS)
case("VAL-GROUP-007", "descriptor-0-behind-block-1", ("            skip += 1\n", "            skip += 0\n"), *CHECKS)
case("VAL-GROUP-008", "table-in-its-own-group", ('return self.desc(g)["table"] * self.bs + i * self.isize', 'return (self.desc(0)["table"] + g * self.bpg) * self.bs + i * self.isize'), INODE_SUM, OUTSIDE)
case("VAL-GROUP-009", "descriptors-of-64", (DSIZE, 'self.dsize = 64 if self.has["64bit"] else 32'), *CHECKS)
case("VAL-GROUP-010", "first-meta-group-below", ("        self.descs = {}\n", '        if self.has["meta_bg"] and le32(s, 0x104) >= -(-self.groups // (self.bs // self.dsize)):\n            raise Refused("a wrong first meta group")\n        self.descs = {}\n'))
case("VAL-GROUP-011", "group-low-halves", ("wide = self.dsize >= 64\n", "wide = False\n"), *CHECKS)
case("VAL-GROUP-012", "descriptors-below-a-block", refusing("self.dsize >= self.bs"))
case("VAL-GROUP-013", "meta-group-without-a-backup", (SKIP_META, "        skip = 0\n"), *CHECKS)
case("VAL-GROUP-014", "sparse-super2-ignored", ('        if self.has["sparse_super2"]:\n', "        if False:\n"), *CHECKS)
case("VAL-GROUP-015", "descriptors-behind-the-first-block", ("            return self.sb_block + nr + 1\n", "            return self.first + nr + (1 if self.first else 1)\n"), *CHECKS)
case("VAL-GROUP-016", "cluster-above-a-block", ("if le32(s, 28) < log or", 'if le32(s, 28) < log + self.has["bigalloc"] or'))
case("VAL-GROUP-017", "cluster-below-256-mib", ("if le32(s, 28) < log or", "if le32(s, 28) < log or le32(s, 28) >= 18 or"))
case("VAL-GROUP-018", "superblock-in-block-0", (SB_BLOCK, "self.sb_block = 0"), *CHECKS)
case("VAL-GROUP-019", "superblock-in-block-1", (SB_BLOCK, "self.sb_block = 1"), *CHECKS)
case("VAL-GROUP-020", "last-group-dropped", ("(self.blocks - self.first + self.bpg - 1) // self.bpg", "(self.blocks - self.first) // self.bpg"))
case("VAL-GROUP-021", "descriptor-size-as-it-is", (DSIZE, "self.dsize = le16(s, 254)"))
case("VAL-GROUP-022", "one-block-of-descriptors", ("self.desc_block(g // per)", "self.desc_block(0)"), *CHECKS)
case("VAL-GROUP-023", "size-of-the-device", ("        self.first = le32(s, 20)\n", "        self.first, self.device_blocks = le32(s, 20), self.disk.size // self.bs\n"), ("        self.bpg, self.ipg, self.inodes =", "        self.blocks = self.device_blocks\n        self.bpg, self.ipg, self.inodes ="))
case("VAL-GROUP-024", "group-count-of-32-bits", ("(self.blocks - self.first + self.bpg - 1) // self.bpg", "(self.blocks - self.first + self.bpg - 1 & M32) // self.bpg"))
case("VAL-GROUP-026", "boot-block-has-to-be-empty", ("        s = self.sb = self.at(1024, 1024)\n", '        if any(self.at(0, 1024)):\n            raise Refused("a boot sector")\n        s = self.sb = self.at(1024, 1024)\n'))
case("VAL-GROUP-029", "inodes-behind-the-mark-left-out", UNREAD, DROP)
case("DMG-GROUP-032", "image-size-unchecked", ("if self.blocks * self.bs > self.disk.size or self.first >= self.blocks:", "if self.first >= self.blocks:"), OUTSIDE)
case("VAL-GROUP-034", "extents-by-the-feature", (MAP, MAP.replace("i.flags & FL_EXTENTS", 'self.has["extents"]')), POINTER, BLOCK, OUTSIDE, BEHIND)
case("VAL-EXTENT-001 VAL-GROUP-034", "extents-by-the-feature-strict", (MAP, MAP.replace("i.flags & FL_EXTENTS", 'self.has["extents"]')))
case("GRD-GROUP-035 GRD-GROUP-040", "table-place-untested", TABLE, OUTSIDE, INODE_SUM, LINKS, (TYPE, '        return i.type or "file"\n'))
case("CHK-GROUP-036", "bad-groups-left-out", (OPEN, "\n    def label"), DROP)
case("CHK-GROUP-036", "group-sum-unchecked", DESC_SUM)
case("VAL-GROUP-042", "inodes-of-a-group-16-bits", ("le32(s, 32), le32(s, 40), le32(s, 0)", "le32(s, 32), le16(s, 40), le32(s, 0)"))
case("VAL-GROUP-043", "last-inode-left-out", ("        i = Inode()\n        i.ino, i.raw = ino, raw\n", '        if ino % self.ipg == 0:\n            raise Bad("not in use")\n        i = Inode()\n        i.ino, i.raw = ino, raw\n'), DROP)
case("VAL-GROUP-044", "uninit-groups-left-out", UNINIT, DROP)

# ---- the index of a folder ----------------------------------------------------------------------------------------------------------

LEAF = "        k = max(j for j, (start, _) in enumerate(flat) if j == 0 or start & ~1 <= h)\n"
ROOT_CHECK = 'if version > 6 or version == 6 and not self.hashed_names(i) or le32(root, info) or levels > (3 if self.has["largedir"] else 2) or length != 8:'
INDEX = 'if not i.flags & FL_INDEX or not self.has["dir_index"] or i.flags & FL_INLINE:'
HAS_INDEX = "        root = self.at(self.where(i, 0), self.bs)\n        info = 24\n"
case("VAL-HTREE-001 CHK-HTREE-027 GRD-HTREE-028 VAL-HTREE-015", "folder-with-a-bad-index-is-empty", EMPTY)
case("VAL-HTREE-002", "index-without-the-feature-fails", (INDEX, 'if i.flags & FL_INDEX and not self.has["dir_index"]:\n            raise Bad("an index without the feature")\n        ' + INDEX), NO_INDEX)
case("VAL-HTREE-023 VAL-HTREE-002", "index-without-the-feature-is-empty", (INDEX, 'if i.flags & FL_INDEX and not self.has["dir_index"]:\n            raise Bad("an index without the feature")\n        ' + INDEX), EMPTY)
case("VAL-HTREE-003", "index-by-the-size", (INDEX, "if i.size <= self.bs or i.flags & FL_INLINE:"), (ROOT_CHECK, "if False:"), EMPTY)
case("VAL-HTREE-004", "next-index-entry", (LEAF, LEAF + "        k = min(k + 1, len(flat) - 1)\n"), TRUST)
case("VAL-HTREE-004 VAL-HTREE-005", "index-block-is-the-folder", ("        for n in range(i.size // self.bs):\n", "        for n in range(1 if i.flags & FL_INDEX else i.size // self.bs):\n"))
case("VAL-HTREE-005", "full-index-fails", ("1 <= count <= limit", "1 <= count < limit"), NO_INDEX)
case("VAL-HTREE-006", "one-level", ("            return tree[n]\n        out = []", "            return tree[n]\n        return tree[n]\n        out = []"), TRUST)
case("VAL-HTREE-007", "two-levels-at-most", ("self.leaves(tree, 0, h, root[30])", "self.leaves(tree, 0, h, min(1, root[30]))"), TRUST)
case("VAL-HTREE-008", "folder-size-signed", ("        for n in range(i.size // self.bs):\n", "        for n in range((i.size if i.size < 1 << 31 else 0) // self.bs):\n"))
case("VAL-HTREE-009", "no-second-leaf", ("        while k + 1 < len(flat) and", "        while False and"), TRUST)
case("VAL-HTREE-010", "hash-one-chunk-more", ("        while at < len(name):\n            buf = half_md4(", "        while at <= len(name):\n            buf = half_md4("), TRUST)
case("VAL-HTREE-010", "hash-of-full-chunks-only", ("        while at < len(name):\n            buf = half_md4(", "        while at < max(32, len(name) // 32 * 32):\n            buf = half_md4("), TRUST)
case("VAL-HTREE-011", "zero-seed-as-it-is", ("    if any(seed):\n", "    if True:\n"), TRUST)
case("VAL-HTREE-012", "index-block-of-32-bits", (" & 0x0FFFFFFF) for k in range(count)]", ") for k in range(count)]"), ('raise Bad("an index entry behind the end of the folder")', "continue"), TRUST)
case("VAL-HTREE-012", "index-block-of-32-bits-is-empty", (" & 0x0FFFFFFF) for k in range(count)]", ") for k in range(count)]"), EMPTY)
case("VAL-HTREE-013", "index-entries-at-32", ("self.node(i, 0, root, info + length, levels, out)", "self.node(i, 0, root, 32, levels, out)"), (" or length != 8:", ":"), EMPTY)
case("VAL-HTREE-014", "limit-of-plain-folders", ("head = at + 8 if n and self.hashed_names(i) else at", "head = at"), NO_INDEX)
case("VAL-HTREE-015", "limit-untested-by-the-listing", ("if limit != room or", "if"), EMPTY)
case("VAL-HTREE-016", "hash-of-the-end-ends", ("                    out.append((name, ino, kind, own, n))", '                    if not i.flags & FL_INDEX or self.hash_of(i, name)[0] != 0xFFFFFFFC:\n                        out.append((name, ino, kind, own, n))'))
case("VAL-HTREE-019", "hash-version-of-the-volume", ("self.hash_of(i, name, version)[0]", "self.hash_of(i, name)[0]"), TRUST)
case("VAL-HTREE-020 VAL-SUPER-024", "hash-signed-always", ("        if version <= 2 and not self.signed:\n", "        if False:\n"), ("    signed = version < 3\n", "    signed = True\n"), TRUST)
case("VAL-HTREE-021", "second-leaf-in-the-same-node", ('        flat = self.kept(("flat", id(tree), n, levels), lambda: self.flat(tree, n, levels))\n', '''        if levels:
            starts = tree[n]
            n = starts[max(j for j, (start, _) in enumerate(starts) if j == 0 or start & ~1 <= h)][1]
            levels -= 1
        flat = self.kept(("flat", id(tree), n, levels), lambda: self.flat(tree, n, levels))
'''), TRUST)
case("VAL-HTREE-022", "hash-keeps-bit-0", ("    major &= ~1\n", ""), TRUST)
case("CHK-HTREE-024", "unknown-hash-is-empty", (ROOT_CHECK, 'if version > 6:\n            raise Bad("a hash that is not known")\n        ' + ROOT_CHECK), EMPTY)
case("DMG-HTREE-031", "block-0-is-the-index", ("            if n in nodes and n:\n", "            if n in nodes or n == 0 and i.flags & FL_INDEX:\n"))

# ---- content in the inode ---------------------------------------------------------------------------------------------------------

NO_INLINE = (FLAGS, FLAGS.replace("le32(raw, 32)", "le32(raw, 32) & ~FL_INLINE"))
DATA_VALUE = 'value = next((v for idx, name, v in self.attributes_inside(i) if idx == 7 and name == b"data"), b"")'
case("VAL-INLINE-001 VAL-INLINE-012 VAL-SYMLINK-008 VAL-SYMLINK-012", "inline-flag-ignored", NO_INLINE)
case("VAL-INLINE-001 VAL-SYMLINK-008 VAL-SYMLINK-012 VAL-INLINE-012", "inline-text-is-a-map", NO_INLINE, *MAPS)
case("VAL-INLINE-002", "inline-59-bytes", ("return i.data + value", "return i.data[:59] + value"))
case("VAL-INLINE-003", "inline-60-bytes", ("return i.data + value", "return i.data"))
case("VAL-INLINE-004", "inline-folder-needs-dots", (INLINE_DIR, 'if not i.data[4:8].strip(b"\\0"):\n                raise Bad("a folder without its first two entries")\n            ' + INLINE_DIR))
case("VAL-INLINE-005", "inline-folder-from-byte-0-ends", (INLINE_DIR, INLINE_DIR.replace("i.data[4:]", "i.data")), ('raise Bad("a wrong record length in a folder")', "return out"))
case("VAL-INLINE-005", "inline-folder-from-byte-0", (INLINE_DIR, INLINE_DIR.replace("i.data[4:]", "i.data")))
case("VAL-INLINE-006", "inline-needs-the-attribute", (DATA_VALUE, 'if not any(idx == 7 and name == b"data" for idx, name, _ in self.attributes_inside(i)):\n            raise Bad("no system.data")\n        ' + DATA_VALUE))
case("VAL-INLINE-007 VAL-FASTCOMMIT-011", "inline-stored-bytes-only", length("return i.size if not i.flags & FL_INLINE else min(i.size, len(self.inline(i)))"))
case("VAL-INLINE-009", "inline-4096-bytes", length("return min(i.size, 4096) if i.flags & FL_INLINE else i.size"))
case("VAL-INLINE-010", "inline-first-attribute", (DATA_VALUE, 'value = next((v for idx, name, v in self.attributes_inside(i)), b"")'))
case("VAL-INLINE-011", "attributes-by-the-feature", ("        if not i.stored_extra or start", '        if not self.has["ext_attr"] or not i.stored_extra or start'))
case("VAL-INLINE-012", "inline-by-the-feature", (FLAGS, FLAGS + '\n        i.flags &= M32 if self.has["inline_data"] else ~FL_INLINE'))

# ---- inodes -----------------------------------------------------------------------------------------------------------------------------

HIGH = "            i.size |= le32(raw, 108) << 32\n"
WHEN = "when = lambda lo, ex: self.when(raw, lo, ex if self.isize > 128 and fits(ex) else None)  # noqa: E731"
OWNER = "i.uid = le16(raw, 2) | le16(raw, 120) << 16\n        i.gid = le16(raw, 24) | le16(raw, 122) << 16\n"
PROJECT = "i.project = le32(raw, 156) if self.has[\"project\"] and"
case("VAL-INODE-001", "size-below-4-gib", length("return min(i.size, M32)"))
case("VAL-INODE-004", "size-signed", length("return i.size if i.size >> 31 != 1 else 0"))
case("VAL-INODE-005", "size-low-half", (HIGH, "            pass\n"))
case("VAL-INODE-006", "empty-file-fails", ("        out, after = [], 0\n        for n in range(entries):\n            e = node", '        if not entries:\n            raise Bad("no extents")\n        out, after = [], 0\n        for n in range(entries):\n            e = node'))
case("VAL-INODE-007", "size-in-whole-blocks", length("return -(-i.size // self.bs) * self.bs"))
case("VAL-INODE-008", "size-high-by-the-feature", (HIGH, '            i.size |= le32(raw, 108) << 32 if self.has["large_file"] else 0\n'))
case("VAL-INODE-009", "owner-high-of-linux-only", (OWNER, OWNER + "        if self.creator:\n            i.uid, i.gid = i.uid & 0xFFFF, i.gid & 0xFFFF\n"))
case("VAL-INODE-010", "attribute-block-high-always", ("(le16(raw, 118) << 32 if self.has[\"64bit\"] else 0)", "le16(raw, 118) << 32"))
case("VAL-INODE-011", "attribute-gnu-unknown", (', 10: "gnu."', ""))
case("VAL-INODE-012", "extra-size-as-it-is", ("i.extra = stored or (32 if self.isize > 128 else 0)", "i.extra = stored"))
case("VAL-INODE-013", "extra-of-a-small-inode", (WHEN, "when = lambda lo, ex: self.when(self.at(self.place(ino), 160), lo, ex)  # noqa: E731"), ("i.btime = when(144, 148) if self.isize > 128 and fits(144) else None", "i.btime = when(144, 148)"))
case("VAL-INODE-014", "extra-fields-always", ("fits = lambda o: 128 + i.extra >= o + 4  # noqa: E731", "fits = lambda o: True  # noqa: E731"))
case("VAL-INODE-015", "inodes-of-256", ('self.desc(g)["table"] * self.bs + i * self.isize', 'self.desc(g)["table"] * self.bs + i * 256'), INODE_SUM)
case("VAL-INODE-016", "inode-place-of-32-bits", ('return self.desc(g)["table"] * self.bs + i * self.isize', 'return self.desc(g)["table"] * self.bs + i * self.isize & M32'), INODE_SUM)
case("VAL-INODE-016", "inode-number-signed", ("        first = 11 if self.rev == 0", '        if ino >> 31:\n            raise Bad("a negative inode number")\n        first = 11 if self.rev == 0'), DROP)
case("VAL-INODE-017", "blocks-low-half", ("            i.count |= le16(raw, 116) << 32\n", "            pass\n"))
case("VAL-INODE-018", "huge-flag-ignored", ("            if i.flags & FL_HUGE:\n", "            if False:\n"))
case("VAL-INODE-019", "project-ignored", (PROJECT, "i.project = 0 if self.has[\"project\"] and"))
case("VAL-INODE-020", "mode-of-9-bits", ('"0" + format(i.mode, "o")', '"0" + format(i.mode & 0o170777, "o")'))
case("VAL-INODE-021", "project-without-the-feature", (PROJECT, "i.project = le32(raw, 156) if"))
case("VAL-INODE-022", "special-files-are-files", (TYPE, '        return i.type if i.type in ("dir", "symlink") else "file"\n'))
case("VAL-INODE-023", "owner-sign-extended", (OWNER, OWNER + "        i.uid, i.gid = (i.uid ^ 0x8000) - 0x8000 & M32, (i.gid ^ 0x8000) - 0x8000 & M32\n"))
case("VAL-INODE-024 VAL-INODE-025", "owner-low-halves", (OWNER, OWNER + "        i.uid, i.gid = i.uid & 0xFFFF, i.gid & 0xFFFF\n"))
case("VAL-INODE-027", "project-minus-1-is-0", (PROJECT, "i.project = le32(raw, 156) if le32(raw, 156) != M32 and self.has[\"project\"] and"))
case("VAL-INODE-028", "root-made-up", ('            line["errors"] = errors or None\n        walk("/"', '            line["errors"] = errors or None\n            if path == "/":\n                line.update(mode_octal="040755", xattrs=None)\n        walk("/"'))
case("GRD-INODE-029", "extra-size-untested", ("        if self.isize > 128 and (128 + stored > self.isize or stored & 3):\n", "        if False:\n"))
case("VAL-INODE-030", "device-with-a-map", ('        if t == "file":\n            if not i.flags', '        if t in ("chardev", "blockdev") and i.flags & FL_EXTENTS:\n            line["ext4:rdev"] = None\n            self.map(i)\n        if t == "file":\n            if not i.flags'))
case("CHK-INODE-031", "unknown-type-is-a-file", (TYPE, '        return i.type or "file"\n'))
case("GRD-INODE-032", "size-untested", ('        if i.type == "file" and i.flags & FL_EXTENTS and i.size > self.bs << 32:\n', "        if False:\n"))
case("VAL-INODE-035", "folder-size-of-64-bits", ('        if i.type == "file" or self.has["largedir"]:\n', "        if True:\n"))
case("VAL-INODE-036", "blocks-high-always", ('        if self.has["huge_file"]:\n', "        if True:\n"))

# ---- the journal -------------------------------------------------------------------------------------------------------------------------

TAG32 = "return 8 + (4 if self.wide else 0) + (2 if self.csum2 else 0)"
OLDER = "                    if time < latest or self.asynchronous:\n"
START = "        if self.start == 0:\n            return {}\n"
case("VAL-JOURNAL-001", "journal-by-extents", ("                places = self.map(j)\n", "                places = self.map(j) if j.flags & FL_EXTENTS else []\n"), ('raise Refused(f"the journal: {e}")', "pass"))
case("VAL-JOURNAL-002", "journal-always", ('        if self.compat & COMPAT["has_journal"]:\n', "        if True:\n"))
case("VAL-JOURNAL-003", "journal-device-at-1024", ("start = (1024 // bs + 1) * bs", "start = 1024"))
case("VAL-JOURNAL-004", "journal-in-inode-8", ("        if self.other:\n            s", "        if False:\n            s"), ("        number = le32(self.sb, 0xE0)\n", "        number = 8\n"))
case("VAL-JOURNAL-005", "journal-of-version-2-only", ("be32(s, 4) not in (3, 4)", "be32(s, 4) != 4"))
case("VAL-JOURNAL-006", "journal-little-endian", ("if be32(s, 0) != 0xC03B3998 or be32(s, 4) not in (3, 4):", "if le32(s, 0) != 0xC03B3998 or le32(s, 4) not in (3, 4):"))
case("VAL-JOURNAL-008", "commit-sum-little-endian", ("total = crc32_be(total, b)", "total = zlib.crc32(b, total)"), ("total = crc32_be(total, self.block(self.next(at, n + 1)))", "total = zlib.crc32(self.block(self.next(at, n + 1)), total)"), COMMIT)
case("VAL-JOURNAL-009", "tags-without-their-sum", (TAG32, "return 8 + (4 if self.wide else 0)"), *LOG)
case("VAL-JOURNAL-010 VAL-JOURNAL-052", "tags-of-12", (TAG32, "return 12 + (2 if self.csum2 else 0)"), *LOG)
case("VAL-JOURNAL-011", "tags-of-8", (TAG32, "return 8 + (2 if self.csum2 else 0)"), *LOG)
WRITE = "        bad = False\n        for at, b, kind, number in self.walk(end):\n            if kind != 1:\n"
case("VAL-JOURNAL-013", "ends-at-a-second-descriptor", ("            if kind == 1:\n                if not self.tail_ok(b):\n                    doubt = True\n", '''            if kind == 1:
                if number in getattr(self, "begun", ()):
                    return end
                self.begun = {number}
                if not self.tail_ok(b):
                    doubt = True
'''))
case("VAL-JOURNAL-015", "escape-stays", ('                    data = struct.pack(">I", 0xC03B3998) + data[4:]\n', "                    pass\n"))
case("VAL-JOURNAL-015", "sum-after-the-escape", ('                    got = crc32c(crc32c(self.seed, struct.pack(">I", number)), data)\n', '                    got = crc32c(crc32c(self.seed, struct.pack(">I", number)), (struct.pack(">I", 0xC03B3998) + data[4:]) if flags & 1 else data)\n'))
case("VAL-JOURNAL-020", "unfinished-commit-replayed", ("                if not ok:\n", "                if False:\n"), *LOG)
case("VAL-JOURNAL-021", "first-transaction-only", ("                end = number + 1 & M32\n", "                return number + 1 & M32\n"))
case("VAL-JOURNAL-022", "log-without-a-wrap", ("            at -= self.last - self.first\n", "            return 0\n"))
case("VAL-JOURNAL-023", "start-0-is-the-first-block", ("            if replay and self.has[\"recover\"]:\n", "            if self.has[\"recover\"]:\n"), (START, "        self.start = self.start or self.first\n"))
case("VAL-JOURNAL-023", "start-0-fails", ("            if replay and self.has[\"recover\"]:\n", "            if self.has[\"recover\"]:\n"), (START, '        if self.start == 0:\n            raise Bad("no start")\n'))
case("VAL-JOURNAL-025", "journal-size-low-half", ("            count = j.size // self.bs\n", "            count = (j.size & M32) // self.bs\n"))
case("VAL-JOURNAL-027", "journal-map-in-the-inode-only", (CHILD, "                if i.ino == 8:\n                    continue\n                child = le32(e, 4) | le16(e, 8) << 32\n"), ('raise Refused(f"the journal: {e}")', "pass"))
case("VAL-JOURNAL-028", "journal-place-of-32-bits", ("return self.disk.at((block + n - at) * self.bs, self.bs)", "return self.disk.at((block + n - at & M32) * self.bs, self.bs)"))
case("VAL-JOURNAL-029", "journal-compat-refused", ("if self.incompat & ~0x3F or self.ro:", "if self.incompat & ~0x3F or self.ro or self.compat & ~1:"))
case("VAL-JOURNAL-032", "bad-commit-counts", ("                if not ok:\n                    if time", "                if False:\n                    if time"))
case("VAL-JOURNAL-034", "log-without-its-magic", ("            if be32(b, 0) != 0xC03B3998 or be32(b, 8) != number:\n", "            if be32(b, 0) not in (0, 0xC03B3998) or be32(b, 8) != number:\n"),
     ("                if not self.tail_ok(b):\n                    doubt = True\n                if self.compat", "                if self.compat"))
case("VAL-JOURNAL-035", "revoke-record-too-many", ("range(16, used - size + 1, size)", "range(16, used, size)"))
case("VAL-JOURNAL-039", "revokes-ignored", ("self.write(self.revokes(end), end, over)", "self.write({}, end, over)"))
case("VAL-JOURNAL-039", "revokes-forever", ("if to in revoked and not later(number, revoked[to]):", "if to in revoked:"))
case("VAL-JOURNAL-040", "revoked-block-not-stepped-over", ('''            for n, (to, flags, total) in enumerate(self.tags(b)):
                data = self.block(self.next(at, n + 1))
''', '''            n = 0
            for to, flags, total in self.tags(b):
                data = self.block(self.next(at, n + 1))
                n += not (to in revoked and not later(number, revoked[to]))
'''))
case("VAL-JOURNAL-041", "unfinished-tail-applied", (WRITE, WRITE.replace("self.walk(end)", "self.walk()")))
case("VAL-JOURNAL-041 VAL-JOURNAL-046", "revokes-of-the-unfinished-tail", ("        for _, b, kind, number in self.walk(end):\n", "        for _, b, kind, number in self.walk():\n"))
case("VAL-JOURNAL-042", "journal-inode-8-or-none", ("        number = le32(self.sb, 0xE0)\n", "        number = 8\n"),
     ("                raise Refused(f\"the journal's inode: {e}\")\n", "                return\n"))
case("VAL-JOURNAL-042", "journal-inode-8-always", ("        number = le32(self.sb, 0xE0)\n", "        number = 8\n"), ('raise Refused(f"the journal: {e}")', "pass"))
case("VAL-JOURNAL-043", "content-from-the-disk", ("bytes(n) if at is None else self.at(at, n) for _, n, at", "bytes(n) if at is None else self.disk.at(at, n) for _, n, at"))
case("VAL-JOURNAL-044", "superblock-before-the-replay", ("            if self.over: ", "            if False: "))
case("VAL-JOURNAL-045", "first-revoke-counts", ("if to not in out or later(number, out[to]):", "if to not in out:"))
case("VAL-JOURNAL-045", "revoke-below-only", ("if to in revoked and not later(number, revoked[to]):", "if to in revoked and later(revoked[to], number):"))
case("VAL-JOURNAL-046", "any-commit-ends-a-transaction", ("            if be32(b, 0) != 0xC03B3998 or be32(b, 8) != number:\n                return\n            kind = be32(b, 4)\n", "            kind = be32(b, 4)\n            if be32(b, 0) != 0xC03B3998 or be32(b, 8) != number and kind != 2:\n                return\n"))
case("VAL-JOURNAL-047", "transactions-unsigned", ("return 0 < (one - other & M32) < 0x80000000", "return one > other"))
case("VAL-JOURNAL-048", "bad-descriptor-fails", ("                    if time >= latest:\n", "                    if True:\n"))
case("VAL-JOURNAL-048", "bad-descriptor-drops-the-log", ("                    if time >= latest:\n                        raise Bad(f\"a wrong checksum in transaction {number}\")\n                    return number", "                    return self.sequence"))
case("VAL-JOURNAL-049", "journal-device-in-block-1", ("start = (1024 // bs + 1) * bs", "start = 1024"), ('raise Refused(f"the journal: {e}")', "pass"))
case("VAL-JOURNAL-050", "log-wraps-to-block-1", ("            at -= self.last - self.first\n", "            at -= self.last - 1\n"))
case("VAL-JOURNAL-051", "aborted-journal-left-out", (START, START + "        if be32(self.sb, 32):\n            return {}\n"))
case("CHK-JOURNAL-057", "journal-features-unchecked", ("if self.incompat & ~0x3F or self.ro:", "if False:"))
case("CHK-JOURNAL-057 CHK-JOURNAL-058", "journal-failure-ignored", ('raise Refused(f"the journal: {e}")', "pass"))
case("CHK-JOURNAL-058", "journal-sum-unchecked", ("if self.sums and (s[80] != 4 or crc32c(M32, s[:252] + bytes(4) + s[256:1024]) != be32(s, 252)):", "if False:"))
hand("GRD-JOURNAL-065", "choice", "a reader that leaves the logged block out shows the volume as it is, and that is a right answer too; what is left is the write behind the end of the image, or a crash")
case("VAL-JOURNAL-067", "revokes-by-the-feature", ("            if kind == 5:\n                size, used", "            if kind == 5 and self.incompat & 1:\n                size, used"))
case("VAL-JOURNAL-071", "tags-by-the-volume", (TAG32, 'return 8 + (4 if self.vol.has["64bit"] else 0) + (2 if self.csum2 else 0)'), *LOG)
case("VAL-JOURNAL-072", "tags-3-of-12", ("            return 16\n", "            return 12\n"), *LOG)
case("VAL-JOURNAL-073", "tags-to-the-last-flag", ("        while at + size <= end:\n", "        while True:\n"))
case("VAL-JOURNAL-073", "tags-over-the-tail", ("self.bs - (4 if self.sums else 0), self.tag_size()", "self.bs + 16, self.tag_size()"), *LOG)
case("VAL-JOURNAL-074", "one-revoke-block-a-transaction", ("        out = {}\n        for _, b, kind, number in self.walk(end):\n            if kind == 5:\n", "        out, done = {}, set()\n        for _, b, kind, number in self.walk(end):\n            if kind == 5 and number not in done and not done.add(number):\n"))
case("VAL-JOURNAL-075", "zero-commit-sum-counts", (" or b[12] == 0 and b[13] == 0 and found == 0\n", "\n"), COMMIT)
case("VAL-JOURNAL-076", "commit-sum-of-the-whole-block", (" or crc32c(self.seed, b[:16] + bytes(4) + b[20:60] + bytes(self.bs - 60)) == be32(b, 16)", ""), COMMIT)
case("VAL-JOURNAL-077", "tag-uuid-compared", (WRITE, WRITE.replace("            if kind != 1:\n", "            if kind != 1 or b[12 + self.tag_size():28 + self.tag_size()] != self.uuid:\n")))
case("VAL-JOURNAL-078", "journal-unwritten-is-zeros", ("return self.disk.at((block + n - at) * self.bs, self.bs)", "return bytes(self.bs) if unwritten else self.disk.at((block + n - at) * self.bs, self.bs)"))
case("CHK-JOURNAL-079", "bad-descriptor-ends-the-log", ('raise Bad(f"a wrong checksum in transaction {number}")', "return number"))
case("CHK-JOURNAL-080", "bad-block-left-out", ("        if bad:\n", "        if False:\n"))
case("CHK-JOURNAL-081 CHK-JOURNAL-082", "bad-commit-ends-the-log", COMMIT)
case("VAL-JOURNAL-083", "replay-by-the-start", ('            if replay and self.has["recover"]:\n', "            if True:\n"))
case("VAL-JOURNAL-084", "journal-1-tags-of-16", (" if self.v2 else (0, 0, 0)", ""), ("if self.sums and (s[80] != 4 or", "if False and (s[80] != 4 or"), *LOG)
case("VAL-JOURNAL-084", "journal-1-with-features", (" if self.v2 else (0, 0, 0)", ""), *LOG)

# ---- links, names, special files -------------------------------------------------------------------------------------------------

GIVEN = "        if not crypt:\n            return name\n"
case("VAL-LINK-001", "links-above-65000", ("        if i.links == 0:\n", "        if i.links == 0 or i.links > 65000:\n"))
case("VAL-LINK-002", "folder-with-one-link", ("        if i.links == 0:\n", '        if i.links == 0 or i.links == 1 and i.type == "dir":\n'))
SEEN = '            if i.type == "dir" and ino in above:\n                line["errors"] = {"readdir": "ELOOP"}\n                return\n'
case("DMG-LINK-005", "folder-shown-once", (SEEN, '            seen = self.__dict__.setdefault("seen", set())\n            if i.type == "dir" and ino in seen:\n                out.remove(line)\n                return\n            seen.add(ino)\n'))
case("GRD-LINK-006", "loop-without-an-error", (SEEN, SEEN.replace('                line["errors"] = {"readdir": "ELOOP"}\n', "")))
case("GRD-LINK-006", "loop-followed", (SEEN, ""))
case("VAL-NAME-001", "names-of-254", (GIVEN, GIVEN.replace("return name", "return name[:254]")))
case("VAL-NAME-002", "names-normalised", (GIVEN, GIVEN.replace("return name", 'return unicodedata.normalize("NFC", name.decode("utf-8", "surrogateescape")).encode("utf-8", "surrogateescape")')))
case("VAL-NAME-003", "names-in-utf-8-only", ("                    out.append((name, ino, kind, own, n))", '                    if i.flags & FL_ENCRYPT or name == name.decode("utf-8", "ignore").encode():\n                        out.append((name, ino, kind, own, n))'))
case("VAL-NAME-004", "names-without-case", ("            return a is not None and a == b\n        return False", "            return a is not None and a == b\n        return one.lower() == other.lower()"))
case("VAL-NAME-005", "names-trimmed", (GIVEN, GIVEN.replace("return name", 'return name.strip().replace(b"\\\\", b"/") or name')))
case("VAL-NAME-006", "names-with-a-dot-hidden", ('if not (nlen == 1 and name[0:1] == b"." or nlen == 2 and name == b".."):', 'if name[0:1] != b".":'))
case("VAL-SPECIAL-001", "device-halves-swapped", ("return [old >> 8 & 255, old & 255]", "return [old & 255, old >> 8 & 255]"))
case("VAL-SPECIAL-002", "device-in-the-old-word", ("        if old:\n", "        if True:\n"))
case("VAL-SPECIAL-003", "device-of-a-pipe", ('self.device(i) if t in ("chardev", "blockdev") else None', 'self.device(i) if t not in ("file", "dir", "symlink") else None'))
case("VAL-SPECIAL-004", "attributes-of-files-only", ('            line["xattrs"], failed = self.attributes(i)\n', '            line["xattrs"], failed = self.attributes(i) if i.type in ("file", "dir", "symlink") else (None, {})\n'))

# ---- the superblock ----------------------------------------------------------------------------------------------------------------------

BLOCKS = 'self.blocks = le32(s, 4) | (le32(s, 0x150) << 32 if self.has["64bit"] else 0)'
WORDS = "self.compat, self.incompat, self.ro = le32(s, 92), le32(s, 96), le32(s, 100)"
SMALL = "if self.blocks * self.bs > self.disk.size or self.first >= self.blocks:"

case("VAL-SUPER-001", "recovery-without-a-journal", refusing('self.has["recover"] and not self.has["has_journal"]'))
case("VAL-SUPER-003", "mmp-refused", refusing('self.has["mmp"] and le32(self.block(int.from_bytes(s[0x168:0x170], "little")), 4) == 0xE24D4D50'))
case("VAL-SUPER-004", "orphans-listed", ('        walk("/", 2, None, ())\n', '''        walk("/", 2, None, ())
        if le32(self.sb, 0xE8):
            raw = self.at(self.place(le32(self.sb, 0xE8)), 128)
            out.append({"path": f"/orphan {le32(self.sb, 0xE8)}", "type": TYPES.get(le16(raw, 0) >> 12), "size": le32(raw, 4), "errors": None})
'''))
case("VAL-SUPER-005", "deleted-by-its-time", ("        if i.links == 0:\n", "        if i.links == 0 or le32(raw, 20):\n"), DROP)
case("VAL-SUPER-008", "label-with-its-nuls", ('return self.sb[120:136].split(b"\\0")[0]', "return self.sb[120:136]"))
case("VAL-SUPER-009", "label-up-to-nul", ('return self.sb[120:136].split(b"\\0")[0]', 'return self.sb[120:].split(b"\\0")[0]'))
case("VAL-SUPER-010", "shared-blocks-refused", refusing('self.has["shared_blocks"]'))
case("VAL-SUPER-011", "preallocation-refused", refusing("self.compat & 3"))
case("VAL-SUPER-012", "volume-blocks-high-always", (BLOCKS, "self.blocks = le32(s, 4) | le32(s, 0x150) << 32"), (SMALL, "if self.first >= self.blocks:"), ("if self.groups <= 4096 else (0, 1, self.groups - 1)", "if self.groups <= 4096 else (0,)"))
case("VAL-SUPER-013", "descriptor-size-without-64bit", (DSIZE, "self.dsize = le16(s, 254) or 32"), *CHECKS)
case("VAL-SUPER-014", "volume-blocks-low-half", (BLOCKS, "self.blocks = le32(s, 4)"))
case("VAL-SUPER-017", "features-of-revision-1-only", (WORDS, WORDS + "\n        if self.rev == 0:\n            self.compat = self.incompat = self.ro = 0"), NLEN, (STEP, "if step < 8 or step & 3 or at + step > size:"), POINTER, BLOCK, OUTSIDE, BEHIND)
case("VAL-SUPER-018", "inode-size-of-revision-0", ("self.isize = 128 if self.rev == 0 else le16(s, 88)", "self.isize = le16(s, 88)"))
case("VAL-SUPER-019", "creator-refused", refusing("self.creator > 4"))
case("VAL-SUPER-020", "state-refused", refusing("not le16(s, 0x3A) & 1"))
case("CHK-SUPER-021", "magic-unchecked", ("        if le16(s, 56) != 0xEF53:\n            raise Refused(\"no ext4", "        if False:\n            raise Refused(\"no ext4"))
case("CHK-SUPER-022", "features-unchecked", ("        if self.incompat & ~KNOWN:\n", "        if False:\n"))
case("VAL-SUPER-023", "label-in-utf-8-only", ('first["volume"].update(stored("label", self.label()))', 'first["volume"].update(label_raw=text(self.label()).encode().hex())'))
case("CHK-SUPER-025", "encryption-level-unchecked", ('if self.has["encrypt"] and s[374]:', "if False:"))

# ---- symbolic links ----------------------------------------------------------------------------------------------------------------------

FAST = "        return i.count - (self.cluster // 512 if i.acl else 0) == 0"
EA_FAST = '        if self.has["ea_inode"]:\n            return 0 < i.size < 60\n'
LONG = ("            if i.size >= 60:\n", "            if False:\n")
case("VAL-SYMLINK-001 VAL-SYMLINK-002", "links-never-in-the-inode", (EA_FAST + FAST, "        return False"), *MAPS)
case("VAL-SYMLINK-002", "links-below-59-in-the-inode", (EA_FAST + FAST, "        return i.size < 59"), *MAPS)
case("VAL-SYMLINK-003", "links-of-60-in-the-inode", (EA_FAST + FAST, "        return i.size <= 60"), LONG)
case("VAL-SYMLINK-004", "links-without-extents-in-the-inode", (EA_FAST + FAST, "        return not i.flags & FL_EXTENTS or i.count == 0"), LONG)
case("VAL-SYMLINK-005", "links-below-a-block-in-the-inode", (EA_FAST + FAST, "        return i.size < self.bs"), LONG)
case("VAL-SYMLINK-006", "link-by-its-blocks-alone", (EA_FAST + FAST, "        return i.count == 0"), *MAPS)
case("VAL-SYMLINK-007", "link-with-a-value-inode", (EA_FAST, ""), *MAPS)
case("VAL-SYMLINK-010", "link-of-a-block-fails", ("            if i.size > self.bs:\n", "            if i.size >= self.bs:\n"))
case("VAL-SYMLINK-010", "link-runs-past-its-block", ("            text = self.raw_data(i, 0, i.size)\n", '            text = self.raw_data(i, 0, i.size)\n            if i.size == self.bs:\n                text += b"\\xAA" * 8\n'))
case("DMG-SYMLINK-011", "link-of-59-bytes", ("            text = self.inline(i)[:i.size]\n        elif", "            text = self.inline(i)[:min(i.size, 59)]\n        elif"))
case("VAL-SYMLINK-013", "attribute-block-is-no-cluster", (FAST, "        return i.count - (self.bs // 512 if i.acl else 0) == 0"), *MAPS)
FOLLOW = ('            line["target"] = target.decode("utf-8", "replace")\n', '''            line["target"] = target.decode("utf-8", "replace")
            at, steps, path = None, 0, line["path"]
            kinds = {}
            def look(p, depth=0):
                here, i2 = [], self.inode(2)
                for part in [x for x in p.split("/") if x and x != "."]:
                    if part == "..":
                        here, i2 = here[:-1], self.inode(2)
                        for y in here:
                            i2 = self.inode(next(e[1] for e in self.listed(i2) if e[0] == y.encode()))
                        continue
                    e = next((e for e in self.listed(i2) if e[0] == part.encode()), None)
                    if e is None or depth > 8:
                        raise Bad("a link that leads nowhere")
                    here, i2 = [*here, part], self.inode(e[1])
                    if i2.type == "symlink":
                        t = self.target(i2).decode()
                        return look(t if t[0] == "/" else "/".join(here[:-1]) + "/" + t, depth + 1)
                return i2
            line.update(self.stat(look(target.decode() if target[:1] == b"/" else path.rsplit("/", 1)[0] + "/" + target.decode()), None))
''')
case("VAL-SYMLINK-014", "links-followed-by-the-listing", FOLLOW)
case("VAL-SYMLINK-015", "targets-tidied", ('            line["target"] = target.decode("utf-8", "replace")\n', '            line["target"] = os.path.normpath(target.decode("utf-8", "replace"))\n'))
case("VAL-SYMLINK-016", "targets-relative-always", ('            line["target"] = target.decode("utf-8", "replace")\n', '            line["target"] = target.decode("utf-8", "replace").lstrip("/")\n'))
case("GRD-SYMLINK-018", "empty-target", ("        if i.size == 0:\n            raise Bad(\"a link without", "        if i.size == 0:\n            return b\"\"\n            raise Bad(\"a link without"))
case("VAL-SYMLINK-019", "link-by-its-extents-flag", (EA_FAST + FAST, "        return not i.flags & FL_EXTENTS"), LONG, *MAPS)
case("VAL-SYMLINK-021", "targets-in-utf-8-only", ('            line.update(stored("target", target))\n', '            line["target"] = target.decode("utf-8", "ignore")\n'))

# ---- times ------------------------------------------------------------------------------------------------------------------------------

case("VAL-TIME-001 VAL-TIME-002", "times-unsigned", ("        sec -= sec >> 31 << 32\n", ""))
case("VAL-TIME-003 VAL-TIME-006", "epoch-bits-ignored", ("return sec + ((more & 3) << 32), more >> 2", "return sec, more >> 2"))
case("VAL-TIME-004", "nanoseconds-with-the-epoch-bits", ("return sec + ((more & 3) << 32), more >> 2", "return sec + ((more & 3) << 32), more"))
case("VAL-TIME-005", "no-birth-time", ("i.btime = when(144, 148) if self.isize > 128 and fits(144) else None", "i.btime = None"))
case("VAL-TIME-007", "nanoseconds-above-a-second-dropped", ("    sec, nsec = t[0] + t[1] // 10 ** 9, t[1] % 10 ** 9 ", "    sec, nsec = t[0], t[1] if t[1] < 10 ** 9 else 0 "))

# ---- fs-verity --------------------------------------------------------------------------------------------------------------------------

VERITY = "        verity = Verity(self, i, crypt) if i.flags & FL_VERITY else None\n"
STORED = "        if self.crypt:\n            return self.vol.decrypted(self.i, self.crypt, start, end)\n"
AT_SIZE = "        at = (end - 4 - size) // vol.bs * vol.bs\n"
case("VAL-VERITY-003", "verity-behind-the-data", ("        if not places or not self.i.flags", "        if not self.i.size or not places or not self.i.flags"))
case("VAL-VERITY-004", "verity-leaves-first", ("for level in reversed(range(len(levels))):", "for level in range(len(levels)):"))
case("VAL-VERITY-005", "verity-blocks-of-4096", ("d[16:16 + self.digest], 1 << log", "d[16:16 + self.digest], 4096"))
case("VAL-VERITY-006", "verity-sha-256-only", ("self.alg, self.digest, pad = self.HASHES[alg]", "self.alg, self.digest, pad = self.HASHES[1]"))
case("VAL-VERITY-007", "verity-salt-as-it-is", ("self.salt = text + bytes(-len(text) % pad)", "self.salt = text"))
case("VAL-VERITY-008", "verity-salt-below-32", ("or salt > 32 or", "or salt >= 32 or"))
case("VAL-VERITY-010", "verity-descriptor-in-one-block", ("        return self.stored(at, at + size)\n", '        if size > vol.bs:\n            raise Bad("a descriptor above one block")\n        return self.stored(at, at + size)\n'))
case("VAL-VERITY-011", "verity-tree-not-decrypted", (STORED, ""))
case("VAL-VERITY-012", "verity-without-holes", ("        def read(a, b):\n", '        if verity and sum(n for at, n, _, _ in self.map(i) if at * self.bs < i.size) * self.bs < i.size:\n            raise Bad("a hole in a verity file")\n\n        def read(a, b):\n'))
case("VAL-VERITY-010", "verity-descriptor-by-the-size-word", (AT_SIZE, "        at = (end - 4) // vol.bs * vol.bs\n"))
case("VAL-VERITY-014", "verity-tree-capped", ("        if len(levels) > 8:\n", "        if sum(levels) >= 1 << 23 or len(levels) > 8:\n"))
case("VAL-VERITY-015", "verity-depth-capped", ("        if len(levels) > 8:\n", "        if len(levels) > 6:\n"))
case("VAL-VERITY-016", "verity-one-block-more", ("count, levels = (i.size + self.size - 1) // self.size, []", "count, levels = i.size // self.size + 1, []"))
case("VAL-VERITY-017", "verity-salt-to-64", ("self.salt = text + bytes(-len(text) % pad)", "self.salt = text + bytes(-len(text) % 64)"))
case("GRD-VERITY-018 CHK-VERITY-019", "verity-not-looked-at", (VERITY, "        verity = None\n"))
case("GRD-VERITY-018 CHK-VERITY-019 CHK-VERITY-020", "verity-failure-is-zeros", (VERITY, '''        try:
            verity = Verity(self, i, crypt) if i.flags & FL_VERITY else None
            if verity:
                verity.check(0, i.size, self.raw_data(i, 0, i.size))
        except Bad:
            return lambda a, b: bytes(b - a)
'''))

# ---- attributes ------------------------------------------------------------------------------------------------------------------------

INSIDE = "        if not i.stored_extra or start + 4 > self.isize or le32(i.raw, start) != 0xEA020000:\n            return []\n        return self.entries(i, i.raw, start + 4, start + 4, self.isize)"
JOINED = "i.attributes = inside + [x for x in self.attributes_block(i) if (x[0], x[1]) not in {(a, b) for a, b, _ in inside}]"
VALUE = "                value = self.big_value(i, inum, size, hashed, name)\n"
LEFT_OUT = ("                    raise Bad(\"an attribute's value behind the end\")\n", "                    at += 16 + nlen + 3 & ~3\n                    continue\n")
BOUND = "if size and (base + off + size > end or base + off < at):"
TAKEN = "            out.append((idx, name, value))\n            at +="


def inside(text):
    return INSIDE, text


case("VAL-XATTR-001", "attributes-inside-ignored", inside("        return []"))
case("VAL-XATTR-002", "no-attributes-in-small-inodes", ("            inside = self.attributes_inside(i)\n", "            if self.isize == 128:\n                i.attributes = []\n                return []\n            inside = self.attributes_inside(i)\n"))
case("VAL-XATTR-003", "attribute-block-ignored", ("        if not i.acl:\n            return []\n", "        return []\n"))
case("VAL-XATTR-004", "attribute-block-instead", (JOINED, "i.attributes = inside or self.attributes_block(i)"))
case("VAL-XATTR-005", "attributes-in-order", (TAKEN, "            if out and (idx, len(name), name) < (out[-1][0], len(out[-1][1]), out[-1][1]):\n                return out\n" + TAKEN))
case("VAL-XATTR-006", "empty-value-is-no-attribute", (BOUND, "if not size or base + off + size > end or base + off < at:"), LEFT_OUT)
case("VAL-XATTR-007 VAL-XATTR-008 VAL-XATTR-020", "value-below-the-end", (BOUND, "if size and (base + off + size >= end or base + off < at):"), LEFT_OUT)
case("VAL-XATTR-009", "shared-attribute-block-ignored", ("        if le32(b, 0) != 0xEA020000 or le32(b, 8) != 1:\n", "        if le32(b, 4) > 1:\n            return []\n        if le32(b, 0) != 0xEA020000 or le32(b, 8) != 1:\n"))
HASHED = '''            words = struct.unpack(f"<{(len(value) + 3) // 4}I", value + bytes(-len(value) %% 4))
            if base == 0 and not inum and hashed and hashed != self.entry_hash(name, words, %s):
                at += 16 + nlen + 3 & ~3
                continue
'''
case("VAL-XATTR-010", "entry-hash-unsigned", (TAKEN, HASHED % "False" + TAKEN))
case("CHK-XATTR-040", "entry-hash-compared", (TAKEN, HASHED % "True" + TAKEN))
case("VAL-XATTR-011", "value-inode-ignored", ("            if inum:\n", "            if False:\n"), (BOUND, "if False:"))
case("VAL-XATTR-012", "value-size-of-16-bits", ("        return value\n\n    @staticmethod\n    def entry_hash", "        return value[:size & 0xFFFF]\n\n    @staticmethod\n    def entry_hash"))
case("VAL-XATTR-013", "value-inode-by-extents", ("        lustre = le32(v.raw, 16)", "        if not v.flags & FL_EXTENTS:\n            return bytes(size)\n        lustre = le32(v.raw, 16)"))
case("VAL-XATTR-014", "value-hash-of-every-writer", ("lustre = le32(v.raw, 16) == i.ino and v.gen == i.gen ", "lustre = False "))
case("VAL-XATTR-015", "attribute-user-unknown", ('{1: "user.", ', '{1: "", '))
case("VAL-XATTR-017", "one-attribute-at-least", inside(INSIDE + ' or [(1, b"", b"")]'))
case("VAL-XATTR-018", "value-hash-signed", ("            if digest != le32(v.raw, 8):\n", "            if digest != (le32(v.raw, 8) ^ 1 << 31) - (1 << 31):\n"))
case("VAL-XATTR-019", "attribute-block-low-half-or-none", ("i.acl = le32(raw, 104) | (le16(raw, 118) << 32 if self.has[\"64bit\"] else 0)", "i.acl = le32(raw, 104)"), ('raise Bad("no attribute block")', "return []"))
case("VAL-XATTR-019", "attribute-block-low-half", ("i.acl = le32(raw, 104) | (le16(raw, 118) << 32 if self.has[\"64bit\"] else 0)", "i.acl = le32(raw, 104)"))
case("VAL-XATTR-019", "attribute-sum-of-4-bytes", ('struct.pack("<Q", i.acl)', "p32(i.acl)"))
case("VAL-XATTR-022", "attribute-names-to-7", (', 8: "system.richacl"', ""))
case("VAL-XATTR-023", "attributes-at-160", inside(INSIDE.replace("start + 4, start + 4", "164, 164").replace("start + 4 > self.isize", "False").replace("le32(i.raw, start)", "le32(i.raw, 160)")))
case("VAL-XATTR-025", "attributes-without-room", inside('''        raw = self.at(self.place(i.ino), self.isize * 2)
        if not i.stored_extra or le32(raw, start) != 0xEA020000:
            return []
        return self.entries(i, raw, start + 4, start + 4, len(raw))'''))
case("VAL-XATTR-028 VAL-XATTR-025", "attributes-need-room", inside('        if start + 8 > self.isize:\n            raise Bad("no room for attributes")\n' + INSIDE))
case("VAL-XATTR-027", "value-hash-unsigned", ("(self.entry_hash(name, (digest,), True), self.entry_hash(name, (digest,), False))", "(self.entry_hash(name, (digest,), False),)"))
case("CHK-XATTR-030", "bad-attribute-block-is-empty", ('raise Bad("the checksum of an attribute block is wrong")', "return []"))
case("VAL-XATTR-034", "value-places-compared", (TAKEN, '            if size and any(o == off for o in self.__dict__.setdefault("places", {}).setdefault((i.ino, base), [])):\n                raise Bad("two values at one place")\n            self.places[i.ino, base].append(off) if size else None\n' + TAKEN))
case("CHK-XATTR-038 CHK-XATTR-039", "bad-value-left-out", (VALUE, "                try:\n                    value = self.big_value(i, inum, size, hashed, name)\n                except Bad:\n                    at += 16 + nlen + 3 & ~3\n                    continue\n"))
case("GRD-XATTR-041", "attribute-block-untested", BLOCK, OUTSIDE, ("        if le32(b, 0) != 0xEA020000 or le32(b, 8) != 1:\n            raise", "        if le32(b, 0) != 0xEA020000 or le32(b, 8) != 1:\n            return []\n            raise"))
case("VAL-XATTR-046", "attribute-block-first", (JOINED, "block = self.attributes_block(i)\n            i.attributes = block + [x for x in inside if (x[0], x[1]) not in {(a, b) for a, b, _ in block}]"))
case("DMG-XATTR-047", "all-attributes-by-the-feature", ("            inside = self.attributes_inside(i)\n", '            if not self.has["ext_attr"]:\n                i.attributes = []\n                return []\n            inside = self.attributes_inside(i)\n'))
