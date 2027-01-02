"""ReiserFS's part of the image tally (tally.py): a volume's structures from the bytes of its disks, as facts.

It reads the raw disks with the catalog's own parser (.claude/skills/corpus-reiser3/scripts/reiserread.py), with nothing from the build log, a ReiserFS tool or a mount. The disk
with the log of a volume is given with it (SIBLING_FACTS). Facts are a volume dict and one dict per name of the tree, after the replay of the log; what the log held is under
`log.`. VOCABULARY lists every name; catalog/reiser3/facts.md is generated from it. Python 3.10+. Not run by itself."""
import collections
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / ".claude" / "skills" / "corpus-reiser3" / "scripts"))
import reiserread as rr  # noqa: E402

CATALOG = "reiser3"
SIBLING_FACTS = True
VOLUME_PREFIXES = tuple(f"reiser3:{x}." for x in ("super", "log", "tree", "vol"))
WRONG_CHECKSUMS = ()                                           # the one sum of the format, of an attribute value, is the fact xattr.bad_sum
CHECKSUM_CASES = ()
MOST_OBJECTS = 20000
ATTRS = {8: "sync", 16: "immutable", 32: "append", 64: "nodump", 128: "noatime", 4: "compress", 1: "secrm", 2: "unrm", 0x8000: "notail"}

VOCABULARY = [("reiser3:" + n, scope, src, meaning) for scope, names in (
    ("volume", [
        ("super.at", "computed", "the byte where the superblock that counts stands: 8192 or 65536"), ("super.second", "computed", "there is another superblock at 65536: `same` or `other root`"),
        ("super.bs", "read", "the block size"), ("super.blocks", "read", "the block count"), ("super.magic", "read", "the magic up to its NUL, before a replay"),
        ("super.version", "read", "s_version"), ("super.form", "computed", "3.5 or 3.6, as magic and version say"), ("super.hash", "read", "the code of the hash function"),
        ("super.height", "read", "the tree height"), ("super.root", "read", "the root block"), ("super.umount", "read", "s_umount_state: 1 clean, 2 not"), ("super.fs_state", "read", "s_fs_state"),
        ("super.flags", "read", "s_flags of a 3.6 superblock"), ("super.label", "read", "the label up to its NUL"), ("super.label_bytes", "computed", "its length"),
        ("super.map_over_label", "computed", "the object-id map of a 3.5 volume lies over the bytes where 3.6 keeps UUID and label"),
        ("super.magic_zero", "computed", "the superblock at 65536 has no magic, and the rest of it is there"), ("super.sector_zero", "computed", "bytes 65536 to 66047 are zeros"),
        ("vol.refused", "computed", "why the volume cannot be opened"), ("vol.missing_bytes", "computed", "the image is shorter than the block count says"),
        ("vol.priv", "computed", "the root has the folder for attributes"), ("vol.top_block", "computed", "the highest block that a file's pointers name"),
        ("vol.past_4g", "computed", "file blocks at or past byte 4294967296"), ("vol.block0", "computed", "the first block holds bytes that are not zero"),
        ("vol.attrs", "computed", "attribute bits in the stat data of any object, by name"), ("vol.mode_bits", "computed", "setuid, setgid and sticky, of any object"),
        ("vol.dirs_size_under", "computed", "folders whose size is less than their entries take"), ("vol.dirs_size_over", "computed", "folders whose size is more"),
        ("vol.xattr_types", "computed", "the types of the objects that have attributes"), ("vol.old_owner_high", "computed", "old stat data with an owner or group above 32767"),
        ("vol.root_dotdot", "computed", "`no object`: the key of the root's `..` has no stat data"), ("vol.tails_ffff", "computed", "files whose tail has 0xFFFF in the free-space word of its item head"),
        ("vol.hidden_dirs", "computed", "names `.reiserfs_priv` and `xattrs` that are no folder for attributes"),
        ("log.outside", "computed", "the log is on another disk"), ("log.missing", "computed", "and that disk is not given"), ("log.zero_place", "computed", "the superblock gives device 0 and first block 0"),
        ("log.size", "read", "blocks of the log"), ("log.first", "read", "its first block"), ("log.odd_size", "computed", "its size is no power of two"),
        ("log.last", "read", "the journal header's last flushed transaction"), ("log.mount", "read", "its mount number"), ("log.header_zero", "computed", "the journal header is zeros"),
        ("log.params_zero", "computed", "superblock and journal header give 0 for every parameter of the log"), ("log.other_magic", "computed", "superblock and journal header have different magic numbers"),
        ("log.waiting", "computed", "transactions to replay"), ("log.done", "computed", "whole transactions in the log that are not to be replayed"),
        ("log.done_on_data", "computed", "blocks of these that are data blocks of files now"), ("log.blocks", "computed", "different blocks that the replay writes"),
        ("log.super", "computed", "the replay writes a superblock with another root block or height than the one at home"), ("log.wraps", "computed", "a waiting transaction goes over the end of the log"),
        ("log.round", "computed", "the oldest waiting transaction lies behind the newest"), ("log.repeated", "computed", "the most waiting transactions that hold one block"),
        ("log.longest", "computed", "the most blocks of a waiting transaction"), ("log.in_commit", "computed", "targets that stand in the commit block"),
        ("log.jump", "computed", "the largest step between the numbers of two waiting transactions, when above 1"),
        ("log.left_over", "computed", "right behind the last waiting transaction lies a whole one with the next higher numbers of another mount"),
        ("log.no_commit", "computed", "right behind the last waiting transaction lies a description without its commit block, and then whole transactions of the same mount"),
        ("log.data", "computed", "blocks that the replay writes and that are data blocks of files"), ("log.old_home", "computed", "of these, with other bytes at home"), ("log.inner", "computed", "description blocks inside the body of a waiting transaction"),
        ("log.home_clean", "computed", "the superblock at home says cleanly unmounted"),
        ("tree.leaves", "computed", "leaves"), ("tree.nodes", "computed", "internal nodes"), ("tree.root_level", "read", "the level in the head of the root block"),
        ("tree.delim_stat", "computed", "delimiting keys that are keys of stat data of files"), ("tree.delim_dir", "computed", "delimiting keys of directory items, in the 3.5 form"),
        ("tree.delim_body", "computed", "delimiting keys of indirect items, in the 3.6 form"), ("tree.delim_past_4g", "computed", "of these, with an offset past 4 GiB"),
        ("tree.delim_safe", "computed", "delimiting keys with the folder id 0xFFFFFFFF"), ("tree.badblocks", "computed", "blocks in the bad-block list"), ("tree.safe_links", "computed", "safe links"),
        ("tree.safe_leaves", "computed", "leaves that hold safe links"), ("tree.old_items", "computed", "items of version 0 that are no directory item and no link target"), ("tree.new_items", "computed", "items of another version"),
        ("tree.mixed_leaves", "computed", "leaves with 32-byte and 44-byte stat data"), ("tree.bad", "computed", "blocks named by the tree that are no node of the level"),
        ("tree.zero_leaf", "computed", "of these, all zeros"), ("tree.root_copy", "computed", "of these, equal to the root block"), ("tree.unknown_items", "computed", "items of no known type"),
        ("tree.right_key", "computed", "leaves that are not the last and hold the first key of the next one in their head"), ("tree.no_right_key", "computed", "leaves that are not the last and hold something else there"),
        ("tree.stat_last_file", "computed", "files whose stat data is the last item of a leaf and whose body is in the next"), ("tree.stat_last_symlink", "computed", "links of that kind"),
    ]),
    ("object", [
        ("inode.type", "read", "file, dir, symlink, char, block, fifo, socket"), ("inode.error", "computed", "why the object of the name cannot be read"), ("inode.bad_mode", "read", "a mode that names no type, octal"),
        ("inode.perm", "read", "the permission bits, octal"), ("inode.nlink", "read", "the link count"), ("inode.size", "read", "the size"), ("inode.uid", "read", "the owner"), ("inode.gid", "read", "the group"),
        ("inode.mtime", "read", "seconds since 1970, unsigned"), ("inode.old", "computed", "stat data of 32 bytes"), ("inode.version", "read", "ih_version of the stat data"), ("inode.dir_id", "read", "of the key"),
        ("inode.objectid", "read", "of the key"), ("inode.attrs", "read", "the attribute bits, by name"), ("inode.major", "read", "of a device"), ("inode.minor", "read", "of a device"),
        ("inode.word", "read", "the last word of 44-byte stat data of an object that is no device: the generation"), ("inode.first_direct", "read", "of old stat data"), ("inode.same_objectid", "computed", "another object has the same object id"),
        ("inode.root", "computed", "the root folder"),
        ("name.bytes", "computed", "the length of the name"), ("name.non_utf8", "computed", "the name is no UTF-8"), ("name.slash", "computed", "the name holds a slash"),
        ("name.other_parent", "computed", "the dir_id of the object's key is not the object id of this folder"), ("name.unusual", "computed", "backslash, colon, blank at the end, control characters in the name"),
        ("dir.entries", "computed", "the entries, `.` and `..` too"), ("dir.items", "computed", "directory items"), ("dir.parents", "computed", "different internal nodes above their leaves"), ("dir.subfolders", "computed", "folders in it"),
        ("dir.types", "computed", "the types of what it holds"), ("dir.unpadded", "computed", "names whose entry is no multiple of 8 bytes"), ("dir.padded", "computed", "names with NULs behind them"), ("dir.full", "computed", "names that fill their entry, without a NUL"),
        ("dir.after_nul", "computed", "names with other bytes behind the NUL"), ("dir.shuffled", "computed", "the order of the names is not that of their object ids"), ("dir.lengths", "computed", "different name lengths"), ("dir.longest", "computed", "the longest name"),
        ("dir.hidden", "computed", "entries without the visible bit"), ("dir.other_bits", "computed", "entries with other state bits than the visible one"), ("dir.short_item", "computed", "a directory item shorter than 24 bytes per entry"),
        ("dir.run", "computed", "the most names with one hash value"), ("dir.run_items", "computed", "directory items that such a run is in"), ("dir.run_gap", "computed", "a run whose generation numbers have gaps"),
        ("dir.zero_hash", "computed", "names whose hash bits are all zero, stored as 128"), ("dir.high_names", "computed", "names with bytes above 127"), ("dir.twins", "computed", "entries with the same name"),
        ("dir.case_twins", "computed", "names that differ in the case of letters only"),
        ("ext.indirect", "computed", "indirect items"), ("ext.direct", "computed", "direct items"), ("ext.none", "computed", "a file without a body"), ("ext.next_file", "computed", "the next item of the tree is the stat data of another file"),
        ("ext.holes", "computed", "pointers of 0"), ("ext.hole_items", "computed", "indirect items of holes only"), ("ext.not_full", "computed", "an indirect item that is not full in front of another one"), ("ext.short", "computed", "bytes of the size that no item covers, at the end"),
        ("ext.gap", "computed", "bytes between two items that no item names"), ("ext.past_items", "computed", "items that begin past the size"), ("ext.rest", "computed", "bytes that are not zero behind the size, in the last block"),
        ("ext.data_past_4g", "computed", "block pointers past byte 4 GiB of the file"), ("ext.past_32", "computed", "an item of a 3.5 file reaches past 4 GiB"), ("ext.unknown", "computed", "items of no known type"), ("ext.leaves", "computed", "leaves that hold items of the object"),
        ("tail.pieces", "computed", "direct items of one tail"), ("tail.rest", "computed", "bytes that are not zero behind the size, in the direct item"), ("tail.odd", "computed", "a direct item whose length is no multiple of 8"),
        ("sym.bytes", "computed", "the length of the target"), ("sym.free_zero", "computed", "0 in the free-space word of its direct item"), ("sym.old_key", "computed", "a direct item of version 0 under stat data of 44 bytes"), ("sym.new_key", "computed", "a direct item of version 1"),
        ("sym.block", "computed", "the target lies in a block of its own"), ("sym.padded", "computed", "NULs behind the target"), ("sym.exact", "computed", "the target fills its item"), ("sym.pieces", "computed", "direct items of the target"), ("sym.loop", "computed", "the link leads to itself in the end"),
        ("sym.dotdot", "computed", "the target goes through `..`"),
        ("xattr.names", "computed", "the attributes"), ("xattr.count", "computed", "their number"), ("xattr.folder", "computed", "the name of their folder"), ("xattr.letter", "computed", "a letter A to F in it"), ("xattr.by_dir_id", "computed", "its second number is the dir_id of a device"),
        ("xattr.empty", "computed", "attributes with an empty value"), ("xattr.longest", "computed", "bytes of the longest value"), ("xattr.sum32", "computed", "values whose stored sum is above 65535"), ("xattr.folded", "computed", "values whose stored sum is folded and differs from the unfolded one"),
        ("xattr.bad_sum", "computed", "values with a wrong sum"), ("xattr.short", "computed", "attribute files shorter than their header"), ("xattr.stale", "computed", "a folder for this object id with another generation"), ("xattr.spaces", "computed", "the parts of the names before the dot"),
        ("xattr.folder_items", "computed", "directory items of the attribute folder"),
        ("acl.access", "computed", "entries of the access ACL"), ("acl.default", "computed", "entries of the default ACL"), ("acl.default_bytes", "computed", "bytes of its value"), ("acl.users", "computed", "named users"), ("acl.groups", "computed", "named groups"), ("acl.big_id", "computed", "an id above 65535"),
        ("acl.empty", "computed", "an ACL that is its version alone"), ("acl.not_mode", "computed", "owner, mask and others of the access ACL differ from the mode"), ("acl.version", "read", "of the access ACL, when not 1"), ("acl.unknown_tag", "computed", "an entry with an unknown tag"),
    ])) for n, src, meaning in names]

u16 = lambda b, o: struct.unpack_from("<H", b, o)[0]  # noqa: E731
u32 = lambda b, o: struct.unpack_from("<I", b, o)[0]  # noqa: E731


def text(b):
    return b.decode("utf-8", "backslashreplace")


def utf8(b):
    try:
        b.decode()
        return True
    except UnicodeDecodeError:
        return False


class Walk:
    def __init__(self, disks):
        self.vol, self.objects, self.errors = {}, [], []
        self.disks = disks
        self.v = rr.Vol(disks)

    @staticmethod
    def put(to, name, x):
        """A fact, left out when it does not hold; a number stays, a 0 too."""
        if x is None or x is False or isinstance(x, (str, list, dict)) and not x:
            return
        to["reiser3:" + name] = x

    def some(self, to, prefix, d):
        """Facts of which a 0 says no more than the absence."""
        for n, x in d.items():
            if x:
                self.put(to, prefix + n, x)

    def all(self):
        v, P = self.v, lambda n, x: self.put(self.vol, n, x)
        why = None
        try:
            v.open()
        except (rr.Refused, rr.Bad) as e:
            why = str(e)
        self.supers(P, why)
        P("vol.refused", why)
        if not why:
            self.tree(P)
            self.paths(P)
        if v.log:
            self.logs(P)
        return {"volume": self.vol, "objects": self.objects, "errors": self.errors}

    def supers(self, P, why):
        v = self.v
        b = v.raw(65536, 512)
        if len(b) == 512 and not v.super_at(65536) and not v.super_at(8192):
            P("super.sector_zero", not any(b))
            P("super.magic_zero", any(b[:44]) and not any(b[52:62]))
            return
        s = getattr(v, "s", None)
        if s is None:
            at, sb = v.find_super()
            bare = struct.unpack_from("<H", sb, 72)[0]
            P("super.at", at)
            P("super.magic", text(sb[52:62].split(b"\0")[0]))
            P("super.version", bare)
            P("super.bs", u16(sb, 44))
            return
        P("super.at", v.at)
        if v.at == 8192 and v.super_at(65536):
            P("super.second", "same" if u32(b, 8) == s["root"] else "other root")
        for n, k in (("bs", "bs"), ("blocks", "block_count"), ("version", "version"), ("hash", "hash"), ("height", "height"), ("root", "root"), ("umount", "umount"), ("fs_state", "fs_state")):
            P("super." + n, s[k])
        P("super.magic", text(v.raw(v.at + 52, 10).split(b"\0")[0]))
        P("super.form", "3.6" if s["new"] else "3.5")
        if s["new"]:
            P("super.flags", s["flags"])
            P("super.label", text(s["label"] or b""))
            P("super.label_bytes", len(s["label"] or b"") or None)
        else:
            P("super.map_over_label", any(v.sb_raw[84:116]))
        short = s["block_count"] * s["bs"] - v.size
        P("vol.missing_bytes", short if short > 0 else None)
        P("vol.block0", any(v.raw(0, 4096)))

    # ---- the log
    def logs(self, P):
        v, lg, s = self.v, self.v.log, self.v.s
        P("log.outside", lg["outside"])
        P("log.missing", lg["outside"] and "header" not in lg)
        P("log.zero_place", s["log_dev"] == 0 and s["log_first"] == 0)
        if "header" not in lg:
            return
        bs, size = v.bs, lg["size"]
        f, first, _ = v.log_place()
        rd = lambda n: v.raw((first + n % size) * bs, bs, f)  # noqa: E731
        last, start, mount = lg["header"]
        P("log.size", size)
        P("log.first", first)
        P("log.odd_size", bool(size & size - 1))
        P("log.last", last)
        P("log.mount", mount)
        P("log.header_zero", not any(v.raw((first + size) * bs, 44, f)))
        P("log.params_zero", not any(lg["params"]) and not any(s[k] for k in ("trans_max", "log_magic", "max_batch", "commit_age", "trans_age")))
        P("log.other_magic", lg["params"][4] != s["log_magic"] and any(lg["params"]))
        P("log.home_clean", u16(v.raw(v.at, 512), 50) == 1)
        todo = lg["transactions"]
        P("log.waiting", len(todo))
        places = {t["at"] for t in todo}
        done = [x for x in lg["found"] if x[0] not in places]
        n = collections.Counter(done=len(done), blocks=len(v.over))
        owned = self.owned if hasattr(self, "owned") else set()
        half = (bs - 24) // 4
        hit = set()
        for at, _, length, _ in done:
            d, c = rd(at), rd(at + length + 1)
            hit |= {u32(d, 12 + 4 * i) if i < half else u32(c, 8 + 4 * (i - half)) for i in range(length)} & owned
        n["done_on_data"] = len(hit)
        home = v.raw(v.at, 512)
        new = v.over.get(v.at // bs)
        if new:
            new = new[v.at % bs:][:512]
            n["super"] = new[8:12] != home[8:12] or new[68:70] != home[68:70]
        if todo:
            count = collections.Counter(b for t in todo for b in set(t["targets"]))
            n["wraps"] = sum(t["at"] + t["length"] + 1 >= size for t in todo)
            n["round"] = todo[0]["at"] > todo[-1]["at"]
            n["repeated"] = max(count.values())
            n["longest"] = max(t["length"] for t in todo)
            n["in_commit"] = sum(max(0, t["length"] - half) for t in todo)
            jump = max((b["id"] - a["id"] for a, b in zip(todo, todo[1:])), default=1)
            n["jump"] = jump if jump > 1 else 0
            n["inner"] = sum(rd(t["at"] + 1 + i)[bs - 12:bs - 4] == rr.DESC for t in todo for i in range(t["length"]))
            end, tail = todo[-1], {x[0]: x for x in lg["found"]}
            at = (end["at"] + end["length"] + 2) % size
            nxt = tail.get(at)
            n["left_over"] = bool(nxt) and nxt[1] > end["id"] and nxt[3] != end["mount"]
            d = rd(at)
            if not nxt and d[bs - 12:bs - 4] == rr.DESC and u32(d, 8) == end["mount"] and u32(d, 0) == end["id"] + 1:
                n["no_commit"] = (at + u32(d, 4) + 2) % size in tail
        data = set(v.over) & owned
        n["data"] = len(data)
        n["old_home"] = sum(v.raw(b * bs, bs) != v.over[b] for b in data)
        self.some(self.vol, "log.", {k: (x if type(x) is bool else int(x)) for k, x in n.items()})

    # ---- the tree
    def tree(self, P):
        v, n = self.v, collections.Counter()
        root = v.block(v.s["root"])
        P("tree.root_level", u16(root, 0))
        self.ids, self.parent, self.next_item = collections.defaultdict(set), {}, {}
        leaves = []

        def go(block, level, above):
            try:
                x = v.node(block, level)
            except rr.Bad as e:
                n["bad"] += 1
                self.errors.append(str(e))
                try:
                    b = v.block(block)
                    n["zero_leaf"] += not any(b)
                    n["root_copy"] += b == root
                    if level == 1 and u16(b, 0) == 1:
                        n["unknown_items"] += sum(b[39 + 24 * i] >> 4 > 3 for i in range(min(u16(b, 2), (v.bs - 24) // 24)) if u16(b, 46 + 24 * i))
                except rr.Bad:
                    pass
                return
            if isinstance(x, list):
                leaves.append((block, x))
                self.parent[block] = above
                return
            n["nodes"] += 1
            for k in x[0]:
                n["delim_safe"] += k[0] == rr.M32
                if k[3] == rr.IND:
                    n["delim_body"] += 1
                    n["delim_past_4g"] += k[2] > 1 << 32
                n["delim_dir"] += k[3] == rr.DIR
                self.delims.append(k)
            for k in x[1]:
                go(k, level - 1, block)
        self.delims = []
        go(v.s["root"], v.s["height"] - 1, None)
        self.stat_delims = {k for k in self.delims if k[3] == rr.SD}
        n["leaves"] = len(leaves)
        before = None
        for i, (block, x) in enumerate(leaves):
            safe = False
            forms = set()
            for it in x:
                if before is not None:
                    self.next_item[before] = it.key
                before = it.key
                self.ids[it.id[1]].add(it.id)
                n["unknown_items"] += it.type == rr.ANY
                if it.id[0] == rr.M32:
                    n["safe_links"] += 1
                    safe = True
                elif it.id == (1, rr.M32):
                    n["badblocks"] += sum(u32(it.body, 4 * k) != 0 for k in range(it.length // 4))
                elif it.type == rr.SD:
                    forms.add(it.version != 0)
                if it.version == 0 and it.type in (rr.SD, rr.IND):
                    n["old_items"] += 1
                n["new_items"] += it.version != 0
            n["safe_leaves"] += safe
            n["mixed_leaves"] += len(forms) == 2
            if i + 1 < len(leaves) and leaves[i + 1][1]:
                head, k = v.block(block)[8:24], leaves[i + 1][1][0]
                n["right_key" if head == k.raw[:16] else "no_right_key"] += 1
        self.some(self.vol, "tree.", n)

    # ---- the names
    def paths(self, P):
        v = self.v
        P("vol.priv", bool(v.priv))
        self.owned, self.n, self.seen = set(), collections.Counter(), {}
        self.attrs, self.bits, self.xtypes = set(), set(), set()
        self.attribute_folders = {}
        if v.priv:
            try:
                e = v.look(v.stat(v.priv), b"xattrs")
                for e in v.entries(v.stat(e.key)) if e else ():
                    if e.name not in (b".", b".."):
                        a, _, g = e.name.partition(b".")
                        self.attribute_folders.setdefault(int(a, 16), {})[int(g, 16)] = e.key
            except (rr.Bad, ValueError) as e:
                self.errors.append(f"attributes: {e}")
        root = v.stat(rr.ROOT)
        self.paths = set()
        todo = [("/", root, None, None, {rr.ROOT})]
        while todo and len(self.objects) < MOST_OBJECTS:
            path, o, e, folder, above = todo.pop()
            f = {"path": f"{path}<{o.id[1]}>" if path in self.paths and not isinstance(o, str) else path}   # a folder can hold one name twice
            self.paths.add(f["path"])
            self.objects.append(f)
            if e is not None:
                self.name(f, e, folder)
            if isinstance(o, str):
                self.put(f, "inode.error", o)
                if e is not None:
                    self.mode(f, e)
                continue
            if o.id in self.seen and o.kind != "dir":          # a further name: the object's facts again
                f.update({k: x for k, x in self.seen[o.id].items() if k not in f and not k.startswith("reiser3:name.")})
                continue
            self.inode(f, o)
            self.seen[o.id] = f
            try:
                if o.kind == "dir":
                    for name, k, entry in self.folder(f, o, path):
                        try:
                            c = v.stat(k.key)
                        except rr.Bad as x:
                            c = str(x)
                        if not isinstance(c, str) and c.id in above:
                            c = "the folder leads back to itself"
                        todo.append(((path if path != "/" else "") + "/" + text(name), c, entry, o, above | {k.key}))
                elif o.kind in ("file", "symlink"):
                    self.body(f, o, folder)
            except rr.Bad as x:
                self.put(f, "inode.error", str(x))
            self.attributes(f, o)
        if todo:
            self.errors.append(f"only the first {MOST_OBJECTS} names have facts")
        dd = next((e for e in v.entries(root) if e.name == b".."), None)
        try:
            v.stat(dd.key)
        except (rr.Bad, AttributeError):
            P("vol.root_dotdot", "no object")
        P("vol.attrs", sorted(self.attrs))
        P("vol.mode_bits", sorted(self.bits))
        P("vol.xattr_types", sorted(self.xtypes))
        top = self.n.pop("top_block", 0)
        P("vol.top_block", top)
        P("vol.past_4g", top * v.bs >= 1 << 32)
        for k in ("stat_last_file", "stat_last_symlink", "delim_stat"):
            P("tree." + k, self.n.pop(k, 0) or None)
        self.some(self.vol, "vol.", self.n)

    def mode(self, f, e):
        """The mode of stat data that no reader takes."""
        try:
            x = next(iter(self.v.items(*e.key)), None)
            if x is not None and x.type == rr.SD and u16(x.body, 0) & 0o170000 not in rr.KINDS:
                self.put(f, "inode.bad_mode", f"{u16(x.body, 0):o}")
        except rr.Bad:
            pass

    def name(self, f, e, folder):
        b = e.name
        self.put(f, "name.bytes", len(b))
        self.put(f, "name.non_utf8", not utf8(b))
        self.put(f, "name.slash", b"/" in b)
        self.put(f, "name.other_parent", e.key[0] != folder.id[1])
        self.put(f, "name.unusual", b"\\" in b or b":" in b or b != b.strip() or any(c < 32 for c in b))

    def inode(self, f, o):
        v, p = self.v, lambda n, x: self.put(f, n, x)
        b = o.item.body
        p("inode.type", o.kind)
        p("inode.perm", f"{o.mode & 0o7777:o}")
        for n in ("nlink", "size", "uid", "gid", "mtime", "old"):
            p("inode." + n, getattr(o, n))
        p("inode.version", o.item.version)
        p("inode.dir_id", o.id[0])
        p("inode.objectid", o.id[1])
        p("inode.root", o.id == rr.ROOT)
        bits = [ATTRS.get(1 << i, f"bit{i}") for i in range(16) if o.attrs >> i & 1]
        p("inode.attrs", bits)
        self.attrs |= set(bits)
        self.bits |= {n for m, n in ((0o4000, "setuid"), (0o2000, "setgid"), (0o1000, "sticky")) if o.mode & m}
        p("inode.same_objectid", len(self.ids[o.id[1]]) > 1)
        if o.kind in ("char", "block"):
            d = o.rdev
            p("inode.major", d >> 8 & (0xff if o.old else 0xfff))
            p("inode.minor", d & 255 if o.old else d & 255 | d >> 12 & 0xfff00)
        elif not o.old:
            p("inode.word", u32(b, 40))
        if o.old:
            p("inode.first_direct", o.first_direct)
            self.n["old_owner_high"] += o.uid > 32767 or o.gid > 32767
        self.n["delim_stat"] += o.kind == "file" and o.item.key in self.stat_delims

    def folder(self, f, o, path):
        v, p = self.v, lambda n, x: self.put(f, n, x)
        items = [x for x in v.items(*o.id) if x.type == rr.DIR]
        every, c = [], collections.Counter()
        v.w = "DIR-004"                                        # the hidden entries too
        try:
            every = list(v.entries(o))
        finally:
            v.w = None
        heads = sum(x.free for x in items)
        p("dir.items", len(items))
        p("dir.entries", heads)
        p("dir.parents", len({self.parent.get(x.block) for x in items}))
        c["short_item"] = any(x.length < 24 * x.free for x in items)
        shown, size, types = [], sum(x.length for x in items), set()
        runs = collections.defaultdict(list)
        for e in every:
            dot = e.name in (b".", b"..")
            c["hidden"] += not e.state & 4
            c["other_bits"] += e.state & ~4 != 0
            if dot:
                continue
            rest = e.raw[len(e.name):]
            c["unpadded"] += len(e.raw) % 8 != 0
            c["full"] += not rest
            c["padded"] += bool(rest) and not any(rest)
            c["after_nul"] += any(rest)
            c["high_names"] += any(x > 127 for x in e.name)
            h = v.hash(e.name) & 0x7fffff80
            c["zero_hash"] += h == 0 and e.offset & 0x7fffff80 == 128
            runs[e.offset & 0x7fffff80].append(e)
            if e.state & 4:
                shown.append(e)
        run = max(runs.values(), key=len, default=[])
        c["run"] = len(run)
        c["run_items"] = len({e.item.key for e in run}) if len(run) > 1 else 0
        c["run_gap"] = any(sorted(e.offset & 127 for e in r) != list(range(len(r))) for r in runs.values())
        names = [e.name for e in shown]
        c["twins"] = len(names) - len(set(names))
        c["case_twins"] = len(set(names)) - len({n.lower() for n in names})
        c["lengths"] = len({len(n) for n in names})
        c["longest"] = max(map(len, names), default=0)
        ids = [e.key[1] for e in shown]
        c["shuffled"] = ids != sorted(ids) and names != sorted(names)
        self.n["dirs_size_under"] += o.size < size
        self.n["dirs_size_over"] += o.size > size
        self.n["hidden_dirs"] += sum(n == rr.PRIV and path != "/" or n == b"xattrs" for n in names)
        for e in shown:
            if path == "/" and e.key == v.priv:
                continue
            try:
                x = next(iter(v.items(*e.key)), None) if len(shown) < 5000 or len(types) < 2 else None
            except rr.Bad:
                x = None
            kind = rr.KINDS.get(u16(x.body, 0) & 0o170000) if x is not None and x.type == rr.SD else None
            if kind:
                types.add(kind)
                c["subfolders"] += kind == "dir"
            yield e.name, e, e
        self.some(f, "dir.", {k: (x if type(x) is bool else int(x)) for k, x in c.items()})
        p("dir.types", sorted(types))

    def body(self, f, o, folder):
        v, p, bs = self.v, lambda n, x: self.put(f, n, x), self.v.bs
        every = list(v.items(*o.id))
        body = [x for x in every if x.type != rr.SD]
        c, t = collections.Counter(), collections.Counter()
        c["leaves"] = len({x.block for x in every})
        c["unknown"] = sum(x.type == rr.ANY for x in body)
        ind, drct = [x for x in body if x.type == rr.IND], [x for x in body if x.type == rr.DRCT]
        c["indirect"], c["direct"] = len(ind), len(drct)
        if every and every[0].last and body and body[0].block != every[0].block:
            self.n["stat_last_" + o.kind] += 1
        at, full = 0, (bs - 48) // 4
        for x in body:
            start = x.off - 1
            if start >= o.size:
                c["past_items"] += 1
                continue
            if start > at and x.type != rr.ANY:
                c["gap"] += start - at
            if x.type == rr.IND:
                ps = struct.unpack_from(f"<{x.length // 4}I", x.body)
                n = len(ps)
                c["holes"] += ps.count(0)
                c["hole_items"] += not any(ps)
                c["not_full"] += n < full and x is not ind[-1]
                c["past_32"] += x.version == 0 and start + n * bs > 1 << 32
                own = {q for q in ps if q}
                self.owned |= own
                self.n["top_block"] = max(self.n["top_block"], *own) if own else self.n["top_block"]
                c["data_past_4g"] += sum(1 for i, q in enumerate(ps) if q and start + i * bs >= 1 << 32)
                last = (o.size - 1 - start) // bs
                if 0 <= last < n and ps[last] and o.size % bs:
                    c["rest"] += sum(y != 0 for y in v.block(ps[last])[o.size % bs:])
                at = start + n * bs
            elif x.type == rr.DRCT:
                t["pieces"] += 1
                t["rest"] += any(x.body[max(0, o.size - start):])
                t["odd"] += x.length % 8 != 0
                at = start + x.length
        c["short"] = max(0, o.size - at)
        if o.kind == "file":
            p("ext.none", not body)
            p("ext.next_file", not body and self.follower(o))
            self.some(f, "ext.", {k: int(x) for k, x in c.items()})
            self.some(f, "tail.", {k: int(x) for k, x in t.items()})
            self.n["tails_ffff"] += any(x.free == 0xffff for x in drct)
            return
        s = collections.Counter()
        b = v.target(o)
        s["bytes"] = len(b)
        s["block"] = bool(ind)
        if drct:
            whole = sum(x.length for x in drct)
            s["free_zero"] = drct[0].free == 0
            s["old_key"] = drct[0].version == 0 and not o.old
            s["new_key"] = drct[0].version != 0
            s["pieces"] = len(drct)
            s["padded"] = whole > len(b)
            s["exact"] = whole == len(b)
        s["dotdot"] = b".." in b.split(b"/")
        try:
            v.resolve(folder, b, 1)
        except rr.Bad as e:
            s["loop"] = "too many links" in str(e)
        self.some(f, "sym.", {k: (x if type(x) is bool else int(x)) for k, x in s.items()})

    def follower(self, o):
        k = self.next_item.get(o.item.key)
        if k is None or k[3] != rr.SD:
            return False
        x = next(iter(self.v.items(*k[:2])), None)
        return x is not None and u16(x.body, 0) & 0o170000 == 0o100000

    def attributes(self, f, o):
        v, p = self.v, lambda n, x: self.put(f, n, x)
        folders = self.attribute_folders.get(o.id[1], {})
        g = o.id[0] if o.old else o.generation
        p("xattr.stale", any(k != g for k in folders))
        if g not in folders or o.old:
            return
        name = f"{o.id[1]:X}.{g:X}"
        p("xattr.folder", name)
        p("xattr.letter", any(c in "ABCDEF" for c in name))
        p("xattr.by_dir_id", o.kind in ("char", "block"))
        c, spaces, names = collections.Counter(), set(), []
        d = v.stat(folders[g])
        p("xattr.folder_items", sum(x.type == rr.DIR for x in v.items(*d.id)))
        for e in v.entries(d):
            if e.name in (b".", b".."):
                continue
            names.append(text(e.name))
            spaces.add(text(e.name.split(b".")[0]))
            try:
                b = v.read(v.stat(e.key))
            except rr.Bad:
                continue
            if len(b) < 8:
                c["short"] += 1
                continue
            h, val = u32(b, 4), b[8:]
            s = rr.attribute_sum(val)
            c["sum32"] += h == s > 65535
            c["folded"] += h == rr.folded(s) != s
            c["bad_sum"] += h not in (s, rr.folded(s))
            c["empty"] += not val
            c["longest"] = max(c["longest"], len(val))
            if e.name.startswith(b"system.posix_acl_"):
                self.acl(p, e.name.endswith(b"default"), val, o)
        p("xattr.names", sorted(names))
        p("xattr.count", len(names))
        p("xattr.spaces", sorted(spaces))
        if names:
            self.xtypes.add(o.kind)
        self.some(f, "xattr.", {k: int(x) for k, x in c.items()})

    def acl(self, p, default, val, o):
        if len(val) >= 4 and u32(val, 0) != 1:
            p("acl.version", u32(val, 0))
            return
        p("acl.empty", len(val) == 4)
        out, at = [], 4
        while at + 4 <= len(val):
            tag, perm = struct.unpack_from("<HH", val, at)
            if tag not in (1, 2, 4, 8, 16, 32):
                p("acl.unknown_tag", True)
                return
            i = u32(val, at + 4) if tag in (2, 8) and at + 8 <= len(val) else None
            out.append((tag, perm, i))
            at += 4 if i is None else 8
        p("acl.default" if default else "acl.access", len(out))
        if default:
            p("acl.default_bytes", len(val))
        p("acl.users", sum(t == 2 for t, _, _ in out) or None)
        p("acl.groups", sum(t == 8 for t, _, _ in out) or None)
        p("acl.big_id", any(i is not None and i > 65535 for _, _, i in out))
        by = {t: m for t, m, _ in out if t not in (2, 8)}
        if not default and out:
            p("acl.not_mode", (by.get(1, 0) << 6 | by.get(16, by.get(4, 0)) << 3 | by.get(32, 0)) != o.mode & 0o777)


def facts(disk, others=()):
    return Walk([str(disk), *[str(x[0] if isinstance(x, (tuple, list)) else x) for x in others]]).all()


def own_paths(cid, objects):
    """What the build made for the case: its folder and all below it."""
    top = f"/cases/{cid}"
    return {o["path"] for o in objects if o["path"] == top or o["path"].startswith(top + "/")}


def facts_md():
    """catalog/reiser3/facts.md, generated from VOCABULARY (tally.py facts-md)."""
    rows = ["# ReiserFS facts", "",
            "Generated by `tools/corpus/common/tally.py facts-md --fs reiser3` from `VOCABULARY` in `tools/corpus/common/tally_reiser3.py`; do not edit by hand.", "",
            "Every fact of a ReiserFS tally (fixture.md section 8) is `reiser3:<structure>.<field>`. The case rules (`tally-rules.tsv`) are expressions over these facts. Scope `volume`: a fact "
            "of the volume; `object`: a fact of one name of the tree, after the replay of the log. Source `read`: a field of the disk; `computed`: the tally derives it from fields. A fact that "
            "does not hold is left out.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    rows += [f"| `{n}` | {scope} | {src} | {meaning.replace('|', '/')} |" for n, scope, src, meaning in VOCABULARY]
    return "\n".join(rows) + "\n"
