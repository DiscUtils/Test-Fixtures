"""Btrfs's part of the image tally (tally.py): a volume's structures from the bytes of its disks, as facts.

It reads the raw disks with the catalog's own parser (.claude/skills/corpus-btrfs/scripts/btrfsread.py, btrfscheck.py, btrfslog.py), with nothing from the build log, a Btrfs
tool or a mount. The same parser holds every rule of the catalog as a check; the broken ones are the fact btrfs:check.broken, so the case rule of a broken rule is
`btrfs:check.broken~<case>`. The other disks of a volume are given with it (SIBLING_FACTS).

Facts are a volume dict and one dict per path of the tree that a mount with subvolid=5 shows, after the replay of a log. VOCABULARY lists every name; catalog/btrfs/facts.md is
generated from it. Python 3.10+. Not run by itself."""
import collections
import sys
import unicodedata
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / ".claude" / "skills" / "corpus-btrfs" / "scripts"))
import btrfsread as br  # noqa: E402
from btrfscheck import Check, block_groups, is_file_tree  # noqa: E402
from btrfsread import M64, Bad, Extent, Refused, Vol, dir_records, le, name_hash, ref_records  # noqa: E402

CATALOG = "btrfs"
SIBLING_FACTS = True
STRUCTS = ("super", "copy", "backup", "array", "chunk", "raid", "dev", "tree", "csum", "space", "logs", "roots", "uuid", "check", "vol")
VOLUME_PREFIXES = tuple(f"btrfs:{x}." for x in STRUCTS)
WRONG_CHECKSUMS = ()                                           # a wrong checksum is a broken rule: check.broken
CHECKSUM_CASES = ()
MOST_OBJECTS = 20000
FLAGS = ("nodatasum", "nodatacow", "readonly", "nocompress", "prealloc", "sync", "immutable", "append", "nodump", "noatime", "dirsync", "compress")
COMP = {1: "zlib", 2: "lzo", 3: "zstd"}

VOCABULARY = [("btrfs:" + n, scope, src, meaning) for scope, names in (
    ("volume", [
        ("super.", "read", "a field of the super block that the volume is opened by: generation, sectorsize, nodesize, csum_type, total_bytes, bytes_used, num_devices, root_level, "
         "chunk_root_level, log_root_level, cache_generation, devid; dev_total and dev_used of its device item"),
        ("super.incompat", "read", "the incompat features, by name; an unknown bit as bitN"), ("super.compat_ro", "read", "the compat_ro features, by name"),
        ("super.compat", "read", "compat_flags, when not 0"), ("super.flags", "read", "the super flags, by name"), ("super.label", "read", "the label up to its NUL"),
        ("super.label_bytes", "computed", "its length"), ("super.label_non_utf8", "computed", "its bytes are not UTF-8"), ("super.label_tail", "computed", "there are other bytes behind its NUL"),
        ("super.unaligned_total", "computed", "total_bytes is no multiple of the sector size"), ("super.csum_tail", "computed", "the bytes behind the digest in the csum field are not 0"),
        ("super.metadata_uuid", "computed", "the tree blocks carry another UUID than the volume's fsid"), ("super.boot_code", "computed", "bytes 0 to 445 hold data and byte 510 has 55 AA"),
        ("copy.there", "computed", "super block copies that lie inside the first device"), ("copy.same", "computed", "of these, equal to the primary but for bytenr and checksum"),
        ("copy.newer", "computed", "of these, of a higher generation"), ("copy.older", "computed", "of a lower one, same fsid"), ("copy.other_fsid", "computed", "of another fsid"),
        ("copy.bad", "computed", "without a magic or with a wrong checksum"),
        ("backup.filled", "computed", "backup roots with a tree root"), ("backup.newest", "computed", "the slot whose tree root is the super block's"), ("backup.older", "computed", "slots of a lower generation"),
        ("array.entries", "computed", "entries of the system chunk array"), ("array.bytes", "read", "sys_chunk_array_size"), ("array.stripe_counts", "computed", "the entries' stripe counts, each once"),
        ("array.root_entry", "computed", "the entry that the chunk root lies in"),
        ("chunk.count", "computed", "chunk items"), ("chunk.level", "computed", "the chunk tree's root level"), ("chunk.leaves", "computed", "the chunk tree's leaves"),
        ("chunk.highest", "computed", "the highest logical start"), ("chunk.beyond", "computed", "all chunks start above the size of every device"), ("chunk.gaps", "computed", "gaps between chunks"),
        ("chunk.low_stripes", "computed", "stripes that begin below 1 MiB of a device"), ("chunk.top_stripe", "computed", "the highest device offset of a stripe"),
        ("chunk.mixed", "computed", "chunks of data and metadata at once"), ("chunk.profiles.", "computed", "of data, metadata, system: the profiles, each once"),
        ("chunk.many_profiles", "computed", "block group types with more than one profile"), ("chunk.sub_stripes", "computed", "sub_stripes of the chunks that are not RAID10, each once"),
        ("chunk.unaligned", "computed", "striped chunks whose start is no multiple of their full stripe"), ("chunk.empty_single", "computed", "single chunks with nothing in them beside another profile"),
        ("raid.stripes.", "computed", "of a profile: the stripe counts of its chunks, each once"), ("raid.pairs", "computed", "different sets of devices among the raid1 chunks"),
        ("raid.single_devices", "computed", "devices that hold single chunks"), ("raid.bad.", "computed", "of a profile: sectors and tree blocks with a copy that fails its checksum"),
        ("raid.bad_blocks.", "computed", "of these, tree blocks"), ("raid.bad_columns.", "computed", "of a profile: the most columns that are bad in one sector row"),
        ("raid.bad_units.", "computed", "of a profile: the most columns of one full stripe that hold a bad sector"), ("raid.bad_parity", "computed", "one of them is a parity"),
        ("raid.no_whole_copy", "computed", "a data extent of which each copy has a bad sector, but no sector is bad in all"),
        ("raid.missing.", "computed", "of a profile: the most devices that one of its chunks lacks"), ("raid.missing_pairs", "computed", "RAID10 pairs that lack a device"),
        ("raid.missing_data", "computed", "the most data columns with data or tree blocks that a row lacks"), ("raid.missing_p", "computed", "a row with some lacks P"), ("raid.missing_q", "computed", "a row with some lacks Q"),
        ("raid.lost", "computed", "chunks that lack more than their profile allows"),
        ("dev.count", "computed", "device items"), ("dev.images", "computed", "images given"), ("dev.ids", "read", "their devids"), ("dev.missing", "computed", "device items without an image"),
        ("dev.missing_empty", "computed", "of these, devices that hold no stripe"), ("dev.sizes", "read", "their total_bytes, each once"), ("dev.smaller", "computed", "devices of fewer bytes than their image"),
        ("dev.generations", "read", "the generations of the members' super blocks, each once"), ("dev.stale", "computed", "members of a lower generation"),
        ("dev.stale_first", "computed", "the member of devid 1 is one"), ("dev.stale_leaf", "computed", "a stale member holds a sound tree block of an older generation at the place of a current one"),
        ("dev.duplicate", "computed", "images of one devid, device UUID and fsid"), ("dev.clone", "computed", "the same, of two volumes on one device each"), ("dev.stray", "computed", "images of the volume's fsid whose devid has no device item"),
        ("dev.reused_id", "computed", "images of a member's devid with another device UUID"), ("dev.changing", "computed", "a member is marked as changing its fsid"),
        ("dev.seeds", "computed", "fsids of seed devices below the volume"), ("dev.seed_devices", "computed", "the most devices of one seed"), ("dev.seed_missing", "computed", "device items of a seed without an image"),
        ("dev.replace", "read", "state of the device replace item"), ("dev.replace_target", "computed", "the image of the target, devid 0, is there"), ("dev.replace_source_missing", "computed", "a device is missing during a replace"),
        ("dev.stats", "computed", "device statistics items"), ("dev.stats_bytes", "read", "the length of the shortest"), ("dev.stats_errors", "computed", "the sum of their counters"),
        ("tree.count", "computed", "root items"), ("tree.levels.", "computed", "of a tree: its root's level (fs, root, extent, csum)"), ("tree.stale_space", "computed", "leaves with bytes that are not 0 between items and data"),
        ("tree.high_ids", "computed", "the root tree has ids near 2^64 behind a subvolume's"), ("tree.generations", "computed", "different generations among the blocks of the file trees"),
        ("tree.old_child", "computed", "blocks older than their parent"), ("tree.reloc_flag", "computed", "blocks of the file trees with the RELOC bit"), ("tree.unknown_type", "computed", "items of a type that the format does not name"),
        ("tree.unaligned", "computed", "blocks whose address is no multiple of the node size"), ("tree.csum_tail", "computed", "blocks with other bytes than 0 behind the digest"),
        ("csum.items", "computed", "checksum items"), ("csum.leaves", "computed", "leaves of the checksum tree"), ("csum.touching", "computed", "checksum items that begin where the one before ends"),
        ("space.extent_items", "computed", "extent items"), ("space.metadata_items", "computed", "skinny metadata items"), ("space.keyed_refs", "computed", "back references with a key of their own"),
        ("space.shared_refs", "computed", "extent items with a shared back reference"), ("space.group_tree", "computed", "the block groups have a tree of their own"),
        ("space.free_extents", "computed", "free space extent items"), ("space.free_bitmaps", "computed", "free space bitmap items"), ("space.v1", "computed", "caches of the old kind"),
        ("space.v1_valid", "computed", "cache_generation is the super block's"), ("space.quota", "read", "the status flags of the quota tree"), ("space.qgroups", "computed", "qgroup info items"),
        ("space.qrelations", "computed", "qgroup relation items"), ("space.qlimits", "computed", "limits set"), ("space.owner_refs", "computed", "owner references in extent items"),
        ("space.balance", "computed", "a balance item"), ("space.reloc_trees", "computed", "relocation trees"),
        ("logs.level", "read", "log_root_level"), ("logs.trees", "computed", "logged subvolumes"), ("logs.tree_level", "computed", "the highest root level of a log tree"),
        ("logs.shared_ids", "computed", "inode numbers logged in more than one tree"), ("logs.dead", "computed", "logs of subvolumes that are gone"), ("logs.missing_child", "computed", "logged names of an inode that is in neither tree"),
        ("logs.unlinked", "computed", "logged inodes of link count 0"), ("logs.old_types", "computed", "DIR_ITEM and DIR_LOG_ITEM items in a log"), ("logs.new_dirs", "computed", "new folders in the log of generation 0 without a DIR_INDEX of their own"),
        ("roots.subvolumes", "computed", "root items of subvolumes beside 5"), ("roots.internal", "computed", "root items of internal trees"), ("roots.deleted", "computed", "root items of refs 0"),
        ("roots.drop_progress", "computed", "of these, partly freed"), ("roots.orphans", "computed", "orphan items of subvolumes in the root tree"), ("roots.default", "computed", "the tree of the `default` entry, when it is not 5"),
        ("roots.default_snapshot", "computed", "that tree is a snapshot"), ("roots.no_default", "computed", "there is no such entry"),
        ("uuid.items", "computed", "subvolume UUID items"), ("uuid.received", "computed", "received UUID items"), ("uuid.many", "computed", "items with more than one id"), ("uuid.stale", "computed", "ids of no such subvolume"),
        ("vol.orphans", "computed", "orphan items in the file trees"), ("vol.orphan_inodes", "computed", "of these, with an inode of link count 0"), ("vol.free_ino", "computed", "inode items of the old inode number cache"),
        ("vol.objects", "computed", "paths"), ("vol.refused", "computed", "why our reader stops before the trees"), ("vol.not_shown", "computed", "paths left out of the facts"),
        ("check.broken", "computed", "the cases whose rule the volume breaks, by name; a broken rule that is no case stands in plain words"), ("check.where", "computed", "where, a line each"),
    ]),
    ("object", [
        ("inode.type", "read", "file, dir, symlink, char, block, fifo, socket"), ("inode.tree", "computed", "the tree it lies in"), ("inode.id", "read", "its number"),
        ("inode.", "read", "perm (octal), uid, gid, size, nlink, nbytes, generation, major, minor, flags (by name), flags_upper"), ("inode.nbytes_is", "computed", "less, equal or more, against the size"),
        ("inode.twin_id", "computed", "another tree has an inode of this number"), ("inode.compress_differs", "computed", "the compress or nocompress flag does not fit its extents"),
        ("inode.top", "computed", "a subvolume's top folder"),
        ("time.", "read", "atime, mtime, ctime, otime: seconds, signed"), ("time.differ", "computed", "all four differ"), ("time.before_1970", "computed", "of these, below 0"),
        ("time.after_2038", "computed", "of these, from 2^31 on"), ("time.after_2106", "computed", "from 2^32 on"), ("time.wrapped", "computed", "far beyond any date: an unsigned wrap"), ("time.nsec_over", "computed", "nanoseconds of 10^9 or more"),
        ("name.bytes", "computed", "length of its name"), ("name.non_utf8", "computed", "not UTF-8"), ("name.control", "computed", "a control byte"), ("name.special", "computed", "a backslash, a colon or a dot at the end"), ("name.dots", "computed", "the name is . or .., which the driver treats as no name"),
        ("name.case_twin", "computed", "another name in the folder differs only in case"), ("name.norm_twin", "computed", "only in normalisation"), ("name.shared_item", "computed", "records in its DIR_ITEM, when more than one"),
        ("name.encrypted", "read", "the type byte has bit 80h"), ("name.index", "read", "its DIR_INDEX offset"),
        ("link.per_item", "computed", "the most names in one INODE_REF item"), ("link.parents", "computed", "INODE_REF items"), ("link.ext", "computed", "names in INODE_EXTREF items"),
        ("link.ext_shared", "computed", "the most names in one of these"), ("link.ext_parents", "computed", "different parents in one of these"), ("link.ext_only", "computed", "a parent has INODE_EXTREF names and no INODE_REF item"),
        ("link.depth", "computed", "folders above it in its tree"),
        ("dir.entries", "computed", "names in it"), ("dir.subdirs", "computed", "of these, folders"), ("dir.gaps", "computed", "unused indexes below the highest"), ("dir.unordered", "computed", "index order is neither hash nor name order"),
        ("dir.leaves", "computed", "leaves that its items lie in"), ("dir.nodes", "computed", "nodes above these"),
        ("ext.inline", "computed", "inline items"), ("ext.inline_ram", "read", "ram_bytes of the inline item"), ("ext.inline_short", "computed", "size less ram_bytes, when above 0"), ("ext.inline_over", "computed", "ram_bytes less size, when above 0"),
        ("ext.regular", "computed", "regular items with data"), ("ext.prealloc", "computed", "preallocated items"), ("ext.stale", "computed", "of these, items whose bytes on the disk are not all zero"), ("ext.holes", "computed", "hole items"), ("ext.hole_offset", "computed", "of these, with an offset field"),
        ("ext.gaps", "computed", "ranges below the size without an item"), ("ext.gap_first", "computed", "one at the start"), ("ext.gap_last", "computed", "one at the end"), ("ext.none", "computed", "no item and a size"),
        ("ext.scattered", "computed", "addresses neither in a row nor rising"), ("ext.part", "computed", "uncompressed items that use an extent from a later byte on"), ("ext.less", "computed", "items of fewer bytes than their extent"),
        ("ext.part_written", "computed", "an extent with items of both types 1 and 2"), ("ext.ram_less", "computed", "uncompressed items with ram_bytes below disk_num_bytes"),
        ("ext.past_size", "computed", "whole items from the size on"), ("ext.end_inside", "computed", "the last item runs over the size by less than a sector"), ("ext.far_over", "computed", "it runs over by a sector or more"),
        ("ext.other_encoding", "read", "other_encoding, when not 0"), ("ext.identity", "computed", "items whose address is the file offset"), ("ext.moved", "computed", "items of the same file whose address is not"),
        ("ext.next_leaf", "computed", "an item that is the last of its leaf, the file's next one the first of the following"), ("ext.leaves", "computed", "leaves that its extent items lie in"),
        ("comp.kinds", "computed", "algorithms of its items"), ("comp.", "computed", "zlib, lzo, zstd: regular items of that algorithm"), ("comp.inline", "computed", "the algorithm of its inline item"), ("comp.no_flag", "computed", "the super block lacks its feature bit"),
        ("comp.extents", "computed", "compressed extents"), ("comp.tail", "computed", "bytes on the disk behind the stream"), ("comp.part", "computed", "items of a part of the decompressed data"), ("comp.unordered", "computed", "two neighbours use one extent, the later part first"),
        ("comp.short", "computed", "a stream of fewer bytes than ram_bytes or than its item needs"), ("comp.no_saving", "computed", "disk_num_bytes is ram_bytes"), ("comp.longer", "computed", "disk_num_bytes above ram_bytes"),
        ("comp.lzo_padded", "computed", "LZO segments with padding before the next length"), ("comp.lzo_crossing", "computed", "LZO segments that cross a sector"), ("comp.lzo_long", "computed", "the longest LZO segment, when over a sector"),
        ("comp.lzo_pad_last", "computed", "padding behind the last segment, counted by the total"),
        ("sum.none", "computed", "an extent without checksum entries"), ("sum.at_start", "computed", "a checksum item starts at an extent and covers more than one sector"), ("sum.before", "computed", "the checksum item starts before the extent"),
        ("sum.split", "computed", "the most checksum items of one extent"), ("sum.split_leaves", "computed", "these lie in more than one leaf"),
        ("on.", "computed", "of its data: profile, stripes, layout (each profile with its stripe count, as raid5x3), rows (full stripes touched), columns; devices: the devids; logical_high: above every device's size; moved: a byte of it lies elsewhere on the device than its logical address says"),
        ("sym.bytes", "computed", "length of the target"), ("sym.nul", "computed", "a NUL is stored with it"), ("sym.compressed", "computed", "its item is compressed"), ("sym.non_utf8", "computed", "not UTF-8"),
        ("sym.multibyte", "computed", "UTF-8 characters of more than a byte, or such bytes"), ("sym.to", "computed", "the type of what it names"), ("sym.chain", "computed", "links up to its end"), ("sym.loop", "computed", "it comes round"),
        ("xattr.count", "computed", "attributes"), ("xattr.leaves", "computed", "leaves of its attributes"), ("xattr.shared", "computed", "the most in one item"), ("xattr.empty", "computed", "of an empty value"), ("xattr.nul", "computed", "with a NUL in the value"),
        ("xattr.longest", "computed", "the longest value"), ("xattr.full_item", "computed", "name and value fill a leaf's one item"), ("xattr.name_bytes", "computed", "the longest name"), ("xattr.non_utf8", "computed", "a name that is not UTF-8"),
        ("xattr.multibyte", "computed", "a name with bytes above 7Fh"), ("xattr.names", "computed", "their names, at most 20"), ("xattr.acl", "computed", "an access ACL"), ("xattr.default_acl", "computed", "a default ACL"),
        ("xattr.acl_named", "computed", "the ACL has a named user or group and a mask"), ("xattr.acl_unknown_tag", "computed", "entries of a version 2 ACL whose tag is none of 1, 2, 4, 8, 16, 32"), ("xattr.empty_acl", "computed", "an ACL of an empty value"),
        ("verity.items", "computed", "verity items"), ("verity.flag", "computed", "the inode has the verity flag"), ("verity.orphan", "computed", "it has an orphan item"),
        ("sub.id", "read", "at a subvolume's top folder: its id"), ("sub.parent", "computed", "the tree that names it"), ("sub.depth", "computed", "subvolumes above it"), ("sub.in_folder", "computed", "it lies in a folder that is no top folder"),
        ("sub.readonly", "read", "flags bit 0"), ("sub.dead_flag", "read", "flags bit 48 with refs above 0"), ("sub.snapshot", "computed", "it has a parent UUID"), ("sub.source_gone", "computed", "of no subvolume"),
        ("sub.received", "computed", "it has a received UUID"), ("sub.no_stime", "computed", "and an stime of 0"), ("sub.shared_received", "computed", "another has the same"), ("sub.foreign_blocks", "computed", "blocks whose owner is another tree"),
        ("sub.no_init", "computed", "the embedded inode lacks the bit INODE_ROOT_ITEM_INIT"), ("sub.no_init_flags", "computed", "and its flags are not 0"), ("sub.short", "computed", "a root item of 239 bytes"), ("sub.stale_v2", "computed", "generation_v2 is not generation"),
        ("sub.template", "computed", "the embedded inode differs from the top folder's"), ("sub.uuid", "computed", "it has a UUID"),
        ("stub.why", "computed", "an entry that opens no root: no-root, no-ref (not named there), other-name (the reference is for another entry)"), ("stub.id", "read", "the root it names"),
        ("log.new", "computed", "it is not in the committed tree"), ("log.inode", "computed", "the log has its inode item"), ("log.gen0", "computed", "of generation 0"), ("log.meta", "computed", "mode, owner, times or flags differ from the committed ones"),
        ("log.extents", "computed", "logged extent items"), ("log.sums", "computed", "of these, with checksums in the log"), ("log.old_sums", "computed", "with checksums in the committed tree only"), ("log.overlap", "computed", "a logged item covers a committed one in part"),
        ("log.shrunk", "computed", "the logged size is smaller"), ("log.size_inside", "computed", "and ends inside a sector"), ("log.hole", "computed", "logged hole items over committed data"), ("log.inline", "computed", "a logged inline item"), ("log.inline_over", "computed", "over a committed inline item"),
        ("log.xattr_new", "computed", "attributes added or changed"), ("log.xattr_shared", "computed", "in an item of several"), ("log.xattr_gone", "computed", "committed attributes that the log lacks"), ("log.xattr_none", "computed", "the log has none"),
        ("log.renamed", "computed", "it had another name in the same folder"), ("log.moved", "computed", "in another folder"), ("log.name_taken", "computed", "its name was another inode's"), ("log.linked", "computed", "names added to an old inode"),
        ("log.unlinked", "computed", "names gone from it"), ("log.count_differs", "computed", "the link count is not the logged one"), ("log.ranges", "computed", "a folder's DIR_LOG_INDEX items"), ("log.names", "computed", "a folder's logged DIR_INDEX items"),
        ("log.outside", "computed", "committed names outside the ranges that the log lacks"), ("log.size_ignored", "computed", "a folder's size is not the logged one"), ("log.parent_gen0", "computed", "its folder is new and logged with generation 0 only"),
    ])) for n, src, meaning in names]



ACL_TAGS = {1, 2, 4, 8, 16, 32}   # ACL_USER_OBJ, ACL_USER, ACL_GROUP_OBJ, ACL_GROUP, ACL_MASK, ACL_OTHER (linux:include/uapi/linux/posix_acl.h)


def acl_unknown_tags(values):
    """The number of entries, in the POSIX ACL values of version 2 with whole 8-byte entries, whose tag is not one of ACL_TAGS; 0 for none."""
    return sum(int.from_bytes(b[i:i + 2], "little") not in ACL_TAGS for b in values
               if len(b) >= 4 and int.from_bytes(b[:4], "little") == 2 and (len(b) - 4) % 8 == 0 for i in range(4, len(b), 8))

def once(xs):
    return sorted(set(xs))


def utf8(b):
    try:
        b.decode()
        return True
    except UnicodeDecodeError:
        return False


def text(b):
    return b.decode("utf-8", "backslashreplace")


class Walk:
    def __init__(self, disks):
        self.vol, self.objects = {}, []
        self.c = Check(disks)
        self.v = self.c.v

    @staticmethod
    def put(to, name, x):
        """A fact, left out when it does not hold; a number stays, a 0 too."""
        if x is None or x is False or isinstance(x, (str, list, dict)) and not x:
            return
        to["btrfs:" + name] = x

    def some(self, to, prefix, d):
        """Facts of which a 0 says no more than the absence."""
        for n, x in d.items():
            if x:
                self.put(to, prefix + n, x)

    def all(self):
        v, c = self.v, self.c
        P = lambda n, x: self.put(self.vol, n, x)  # noqa: E731
        self.supers(P)
        if v.opened:
            self.chunks(P)
            self.raid(P)
            self.trees(P)
            self.space(P)
            self.roots(P)
            self.paths(P)
        P("vol.refused", c.ended)
        P("check.broken", sorted(c.broken))
        P("check.where", [f"{r}: {w}"[:300] for r in sorted(c.broken) for w in c.broken[r][:3]][:60])
        return {"volume": self.vol, "objects": self.objects, "errors": []}

    def supers(self, P):
        v = self.v
        s, d = v.sb, v.main
        for n in ("generation", "sectorsize", "nodesize", "csum_type", "total_bytes", "bytes_used", "num_devices", "root_level", "chunk_root_level", "log_root_level", "cache_generation", "devid", "dev_total", "dev_used"):
            P("super." + n, getattr(s, n))
        bits = lambda x, names: [names.get(i, f"bit{i}") for i in range(64) if x >> i & 1]  # noqa: E731
        P("super.incompat", bits(s.incompat_flags, br.INCOMPAT))
        P("super.compat_ro", bits(s.compat_ro_flags, br.COMPAT_RO))
        P("super.compat", hex(s.compat_flags) if s.compat_flags else None)
        P("super.flags", bits(s.flags, br.SFLAGS))
        label, _, tail = s.label.partition(b"\0")
        P("super.label", text(label))
        P("super.label_bytes", len(label) or None)
        P("super.label_non_utf8", not utf8(label))
        P("super.label_tail", any(tail))
        w = br.CSUMS.get(s.csum_type, (0, 32))[1]
        P("super.csum_tail", any(s.csum[w:]))
        P("super.unaligned_total", bool(s.sectorsize and s.total_bytes % s.sectorsize))
        P("super.metadata_uuid", s.meta_fsid != s.fsid)
        boot = d.read(0, 512) or b""
        P("super.boot_code", any(boot[:446]) and boot[510:] == b"\x55\xaa")
        n = collections.Counter()
        for at in br.COPIES[1:]:
            b = d.read(at, 4096)
            if b is None:
                continue
            n["there"] += 1
            k = br.Super(b)
            if b[64:72] != br.MAGIC or k.csum_type in br.CSUMS and br.digest(k.csum_type, b[32:]) != k.csum[:br.CSUMS[k.csum_type][1]]:
                n["bad"] += 1
            elif k.fsid != s.fsid:
                n["other_fsid"] += 1
            elif b[56:] == s.b[56:]:
                n["same"] += 1
            else:
                n["newer" if k.generation > s.generation else "older"] += 1
        P("copy.there", n.pop("there", 0))
        self.some(self.vol, "copy.", n)
        k = s.backups()
        P("backup.filled", sum(bool(x["root"]) for x in k))
        P("backup.newest", next((i for i, x in enumerate(k) if x["root"] == s.root and x["root_gen"] == s.generation), None))
        P("backup.older", sum(bool(x["root"]) and x["root_gen"] < s.generation for x in k) or None)
        a = s.array()
        P("array.entries", len(a))
        P("array.bytes", s.sys_chunk_array_size)
        P("array.stripe_counts", once(le(b, 44, 2) for _, _, b in a))
        P("array.root_entry", next((i for i, (_, key, b) in enumerate(a) if key[2] <= s.chunk_root < key[2] + le(b, 0)), None))
        self.devices(P)

    def devices(self, P):
        v = self.v
        items = getattr(v, "items_dev", {})
        P("dev.images", len(v.devs))
        P("dev.count", len(items) or None)
        P("dev.ids", sorted(items))
        P("dev.sizes", once(le(it.data, 8) for _, _, it in items.values()))
        ids = collections.Counter((d.sb.devid, d.sb.dev_uuid, d.sb.fsid) for d in v.devs if d.magic)
        twin = max(ids.values(), default=0)
        n = collections.Counter(duplicate=twin if twin > 1 else 0)
        n["clone"] = twin if twin > 1 and v.sb.num_devices == 1 else 0
        used = {x[0] for ch in v.chunks.values() for x in ch.stripes}
        seeds = collections.Counter()
        for devid, (uuid, fsid, it) in items.items():
            d = v.device(devid, uuid)
            seed = fsid != v.sb.meta_fsid
            if seed:
                seeds[fsid] += 1
            if d is None:
                n["missing"] += 1
                n["missing_empty"] += devid not in used
                n["seed_missing"] += seed
            else:
                n["smaller"] += le(it.data, 8) < d.size
        for d in v.devs:
            if d.magic and d.sb.fsid == v.sb.fsid:
                n["stray"] += bool(items) and d.sb.devid not in items and d.sb.devid != 0
                n["reused_id"] += d.sb.devid in items and items[d.sb.devid][0] != d.sb.dev_uuid
                n["replace_target"] += d.sb.devid == 0
                n["changing"] += d.sb.flags >> 35 & 3 > 0
        live = [d for d in v.group if d.sb.devid in items]
        n["stale"] = sum(d.sb.generation < v.sb.generation for d in live)
        n["stale_first"] = any(d.sb.devid == 1 and d.sb.generation < v.sb.generation for d in live)
        n["seeds"], n["seed_devices"] = len(seeds), max(seeds.values(), default=0)
        P("dev.generations", once(d.sb.generation for d in live))
        if n["stale"] and v.opened:
            old = {d.sb.devid for d in live if d.sb.generation < v.sb.generation}
            for t in self.c.files():
                for k in t.blocks:
                    ch = v.chunk(k.lg)
                    for (j, at), (_, b) in zip(ch.copies(k.lg - ch.start), v.ways(ch, k.lg - ch.start, v.ns)):
                        if ch.stripes[j][0] in old and b and le(b, 48) == k.lg and le(b, 80) < k.gen and br.digest(v.csum_type, b[32:]) == b[:br.CSUMS[v.csum_type][1]]:
                            n["stale_leaf"] += 1
        t = v.tree(4) if v.opened else None
        if t:
            b = t.get(0, br.REPLACE, 0)
            P("dev.replace", {0: "never", 1: "started", 2: "finished", 3: "canceled", 4: "suspended"}.get(le(b, 32)) if b else None)
            n["replace_source_missing"] = bool(b) and le(b, 32) in (1, 4) and n["missing"] > 0
            st = [it.data for it in t.items if it.key[:2] == (0, br.PERSISTENT)]
            n["stats"] = len(st)
            P("dev.stats_bytes", min(map(len, st), default=None))
            n["stats_errors"] = sum(le(b, i) for b in st for i in range(0, len(b), 8))
        self.some(self.vol, "dev.", {k: int(x) for k, x in n.items()})

    def chunks(self, P):
        v = self.v
        cs = [br.Chunk(it.key[2], it.data) for it in v.chunk_items]
        size = max((le(it.data, 8) for _, _, it in v.items_dev.values()), default=0)
        P("chunk.count", len(cs))
        P("chunk.level", v.sb.chunk_root_level)
        P("chunk.leaves", sum(k.level == 0 for k in v.chunk_blocks))
        P("chunk.highest", max(c.start for c in cs))
        P("chunk.beyond", min(c.start for c in cs) >= size)
        P("chunk.gaps", sum(a.end < b.start for a, b in zip(cs, cs[1:])) or None)
        P("chunk.low_stripes", sum(o < 1 << 20 for c in cs for _, o, _ in c.stripes) or None)
        P("chunk.top_stripe", max((o for c in cs for _, o, _ in c.stripes), default=0))
        P("chunk.mixed", sum(c.type & 5 == 5 for c in cs) or None)
        many = 0
        for n, bit in (("data", br.DATA), ("metadata", br.META), ("system", br.SYSTEM)):
            p = once(br.PROFILES.get(c.profile, "many") for c in cs if c.type & bit)
            P("chunk.profiles." + n, p)
            many += len(p) > 1
        P("chunk.many_profiles", many or None)
        P("chunk.sub_stripes", once(c.sub for c in cs if not c.profile & br.RAID10))
        P("chunk.unaligned", sum(c.start % (c.data * br.K64) != 0 for c in cs if c.profile & br.STRIPED and c.data) or None)
        used = {a: u for a, _, u, _ in block_groups(v)}
        P("chunk.empty_single", sum(not c.profile and not used.get(c.start, 1) for c in cs) if many else None)
        for p in once(c.profile for c in cs):
            P(f"raid.stripes.{br.PROFILES.get(p, 'many')}", once(c.num for c in cs if c.profile == p))
        P("raid.pairs", len({tuple(sorted(s[0] for s in c.stripes)) for c in cs if c.profile & br.RAID1}) or None)
        P("raid.single_devices", len({c.stripes[0][0] for c in cs if not c.profile and c.stripes}) or None)

    def raid(self, P):
        """Copies that fail their checksum, and what the missing devices take away."""
        v, n = self.v, collections.Counter()
        bad = collections.defaultdict(set)                     # chunk start -> {(sector row, stripe)}
        per, blocks = collections.Counter(), collections.Counter()
        for lg in {k.lg for k in v.blocks.values()}:
            c = v.chunk(lg)
            ways = v.ways(c, lg - c.start, min(v.ns, br.K64)) if v.ns <= br.K64 else []
            for (j, at), (w, b) in zip(c.copies(lg - c.start), ways):
                if b is not None and br.digest(v.csum_type, b[32:]) != b[:br.CSUMS[v.csum_type][1]]:
                    bad[c.start] |= {(at // v.ss + i, j) for i in range(v.ns // v.ss)}
                    per[br.PROFILES[c.profile]] += 1
                    blocks[br.PROFILES[c.profile]] += 1
        good = True
        for (disk, size, _), x in self.c.extents.items():
            whole = collections.defaultdict(lambda: True)
            lost = False
            if size > 64 << 20 or not x["summed"]:
                continue
            for i, w in enumerate(v.sums(disk, size // v.ss)):
                if w is None:
                    continue
                try:
                    c, off, _ = v.split(disk + i * v.ss, v.ss)[0]
                    c.copies(off)
                except Bad:
                    break
                ok = []
                for k, ((j, at), (_, b)) in enumerate(zip(c.copies(off), v.ways(c, off, v.ss))):
                    if b is None:
                        continue
                    ok.append(br.digest(v.csum_type, b) == w)
                    if not ok[-1]:
                        bad[c.start].add((at // v.ss, j))
                        per[br.PROFILES[c.profile]] += 1
                        whole[k] = False
                    whole[k] &= ok[-1]
                lost |= bool(ok) and not any(ok)
            if len(whole) > 1 and not any(whole.values()) and not lost:
                good = False
        for p, k in per.items():
            P("raid.bad." + p, k)
        for p, k in blocks.items():
            P("raid.bad_blocks." + p, k)
        columns, units = collections.Counter(), collections.Counter()
        for start, xs in bad.items():
            c = v.chunks[start]
            lines, rows, p = collections.defaultdict(set), collections.defaultdict(set), br.PROFILES[c.profile]
            for line, j in xs:
                lines[line].add(j)
                rows[line // (br.K64 // v.ss)].add(j)
            columns[p] = max(columns[p], max(map(len, lines.values())))
            units[p] = max(units[p], max(map(len, rows.values())))
            for row, js in rows.items() if c.parity else ():   # a parity that is wrong too: rebuilt from the data columns
                cols = [v.column(c, (k + row) % c.num, row * br.K64, br.K64) for k in range(c.num)]
                if None not in cols and len(js) and c.parity == 2 and len(js) == 1:
                    n["bad_parity"] += 1 if self.parity_bad(c, cols, js, row) else 0
        for p in columns:
            P("raid.bad_columns." + p, columns[p])
            P("raid.bad_units." + p, units[p])
        n["no_whole_copy"] = not good
        gone = {d for d, (u, _, _) in v.items_dev.items() if v.device(d, u) is None}
        miss, held = collections.Counter(), self.held() if gone else {}
        for it in v.chunk_items if gone else ():
            c = br.Chunk(it.key[2], it.data)
            js = [j for j, s in enumerate(c.stripes) if s[0] in gone]
            if not js:
                continue
            p = br.PROFILES[c.profile]
            miss[p] = max(miss[p], len(js))
            allow = {"dup": 0, "raid1": 1, "raid1c3": 2, "raid1c4": 3, "raid5": 1, "raid6": 2}.get(p, 0)
            if p == "raid10":
                pairs = collections.Counter(j // 2 for j in js)
                n["missing_pairs"] = max(n["missing_pairs"], len(pairs))
                n["lost"] += max(pairs.values()) > 1
            else:
                n["lost"] += len(js) > allow or p == "dup"
            if c.parity:
                for row, cols in held.get(c.start, {}).items():
                    roles = [(j - row) % c.num for j in js]
                    n["missing_data"] = max(n["missing_data"], sum(r in cols for r in roles))
                    n["missing_p"] |= c.data in roles
                    n["missing_q"] |= c.data + 1 in roles
        for p, k in miss.items():
            P("raid.missing." + p, k)
        self.some(self.vol, "raid.", {k: int(x) for k, x in n.items()})

    def held(self):
        """{chunk start: {row: data columns}} that files' extents and tree blocks lie in, of the chunks with parity."""
        v, out = self.v, collections.defaultdict(lambda: collections.defaultdict(set))
        for lg, size in [(k.lg, v.ns) for k in v.blocks.values()] + [k[:2] for k in self.c.extents]:
            try:
                for c, off, _ in v.split(lg, size):
                    if c.parity:
                        row, col, _ = c.place(off)
                        out[c.start][row].add(col)
            except Bad:
                pass
        return out

    @staticmethod
    def parity_bad(c, cols, js, row):
        """Of a RAID6 row with one bad data column: P is bad too, for the data that Q gives back."""
        n = (next(iter(js)) - row) % c.num
        if n >= c.data:
            return False
        s = br.xor(cols[c.data + 1], *[br.gmul(br._EXP[i], cols[i]) for i in range(c.data) if i != n]) if c.data > 1 else cols[c.data + 1]
        d = br.gmul(br.ginv(br._EXP[n]), s)
        return br.xor(d, *[cols[i] for i in range(c.data) if i != n]) != cols[c.data] if c.data > 1 else d != cols[c.data]

    def trees(self, P):
        v, n = self.v, collections.Counter()
        w = br.CSUMS[v.csum_type][1]
        for name, t in (("fs", v.tree(5)), ("extent", v.tree(2)), ("csum", v.tree(7))):
            P("tree.levels." + name, t.blocks[0].level if t and t.blocks else None)
        P("tree.levels.root", v.sb.root_level)
        P("tree.count", len(v.roots))
        gens = set()
        n["unknown_type"] += sum(k.key(i)[1] not in br.KNOWN_TYPES for k in v.root_blocks for i in range(k.n) if k.level == 0)
        for t in [t for t in v.trees.values() if t]:
            for k in t.blocks:
                n["csum_tail"] += any(k.b[w:32])
                n["unaligned"] += k.lg % v.ns != 0
                if k.level == 0 and k.n:
                    n["stale_space"] += any(k.b[101 + 25 * k.n:min(k.item(i)[0] for i in range(k.n))])
                n["unknown_type"] += sum(k.key(i)[1] not in br.KNOWN_TYPES for i in range(k.n)) if k.level == 0 else 0
                if is_file_tree(t.id):
                    gens.add(k.gen)
                    n["reloc_flag"] += k.flags >> 1 & 1
                if k.level:
                    n["old_child"] += sum(k.ptr(i)[1] < k.gen for i in range(k.n))
        ids = [k[0] for k in v.roots]
        n["high_ids"] = sum(i > 1 << 63 for i in ids) if any(256 <= i < 1 << 63 for i in ids) else 0
        n["generations"] = len(gens)
        self.some(self.vol, "tree.", n)
        t = v.tree(7)
        its = [it for it in t.items if it.key[1] == br.CSUM] if t else []
        P("csum.items", len(its))
        P("csum.leaves", len({it.leaf.lg for it in its}) or None)
        P("csum.touching", sum(a.key[2] + len(a.data) // w * v.ss == b.key[2] for a, b in zip(its, its[1:])) or None)
        t = v.tree(9)
        ids = set(ids)
        n = collections.Counter()
        for it in t.items if t else ():
            if it.key[1] in (br.UUIDSUB, br.UUIDRECV):
                n["items" if it.key[1] == br.UUIDSUB else "received"] += 1
                n["many"] += len(it.data) > 8
                uid = it.key[0].to_bytes(8, "little") + it.key[2].to_bytes(8, "little")
                for i in range(0, len(it.data) // 8 * 8, 8):
                    r = v.root(le(it.data, i))
                    n["stale"] += r is None or uid != (r.uuid if it.key[1] == br.UUIDSUB else r.received_uuid)
        self.some(self.vol, "uuid.", n)

    def space(self, P):
        v, n = self.v, collections.Counter()
        t = v.tree(2)
        for it in t.items if t else ():
            typ, b = it.key[1], it.data
            n["extent_items"] += typ == br.EXTITEM
            n["metadata_items"] += typ == br.METAITEM
            n["keyed_refs"] += typ in (172, 176, 178, 180, 182, 184)
            if typ in (br.EXTITEM, br.METAITEM):
                at = 24 + (18 if typ == br.EXTITEM and le(b, 16) & 2 else 0)
                while at < len(b):
                    k = b[at]
                    n["shared_refs"] += k in (182, 184)
                    n["owner_refs"] += k == 172
                    at += {176: 9, 182: 9, 178: 29, 184: 13, 172: 9}.get(k, 1 << 20)
        n["group_tree"] = v.tree(11) is not None
        t = v.tree(10)
        for it in t.items if t else ():
            n["free_extents"] += it.key[1] == br.FSEXTENT
            n["free_bitmaps"] += it.key[1] == br.FSBITMAP
        n["v1"] = sum(it.key[:2] == (br.FREESPACE, 0) for it in v.root_items)
        n["v1_valid"] = n["v1"] and v.sb.cache_generation == v.sb.generation
        t = v.tree(8)
        for it in t.items if t else ():
            if it.key[1] == br.QSTATUS:
                f = le(it.data, 16)
                P("space.quota", [m for i, m in enumerate(("on", "rescan", "inconsistent", "simple")) if f >> i & 1])
            n["qgroups"] += it.key[1] == br.QINFO
            n["qrelations"] += it.key[1] == br.QRELATION
            n["qlimits"] += it.key[1] == br.QLIMIT and le(it.data, 0) != 0
        n["balance"] = sum(it.key[0] == br.BALANCE for it in v.root_items)
        n["reloc_trees"] = sum(k[0] == br.RELOC for k in v.roots)
        self.some(self.vol, "space.", {k: int(x) for k, x in n.items()})

    def roots(self, P):
        v, n = self.v, collections.Counter()
        for (i, _), r in v.roots.items():
            sub = 256 <= i <= br.RESERVED_LAST
            n["subvolumes"] += sub
            n["internal"] += not sub and i != 5
            n["deleted"] += sub and not r.refs
            n["drop_progress"] += sub and not r.refs and r.drop_progress != (0, 0, 0)
        n["orphans"] = sum(it.key[0] == br.ORPHANS for it in v.root_items)
        d = [r[1][0] for it in v.root_items if it.key[:2] == (6, br.DIRITEM) for r in dir_records(it.data)[0] if r[4] == b"default"]
        n["no_default"] = not d
        if d and d[0] != 5:
            P("roots.default", d[0])
            r = v.root(d[0])
            n["default_snapshot"] = r is not None and any(r.parent_uuid)
        self.some(self.vol, "roots.", {k: int(x) for k, x in n.items()})

    # ---- the paths
    def paths(self, P):
        v = w = self.v
        self.old = None
        n = collections.Counter()
        if v.sb.log_root:
            x = Vol([d.path for d in v.devs], strict=False)
            try:
                x.open()
                self.old, w = v, x
                self.logs(P)
            except Refused as e:
                P("vol.refused", f"the log: {e}")
        self.w = w
        ids = collections.Counter(i for t in self.c.files() for i in t.obj if 256 < i < 1 << 63)
        self.ids = ids
        for t in self.c.files():
            for it in t.items:
                if it.key[0] == br.ORPHANS:
                    k = t.inode(it.key[2])
                    n["orphans"] += 1
                    n["orphan_inodes"] += bool(k and not k.nlink)
                n["free_ino"] += it.key[:2] == (br.FREEINO, br.INODE)
        self.received = collections.Counter(r.received_uuid for r in v.roots.values() if any(r.received_uuid))
        self.uuids = {r.uuid for r in v.roots.values() if any(r.uuid)}
        self.subfacts, self.raw_paths, types = {}, {}, {}
        stack = [(b"/", 5, 256, None, 0, 0, frozenset())]
        targets = []
        while stack:
            path, tid, ino, entry, depth, up, above = stack.pop()
            if len(self.objects) >= MOST_OBJECTS:
                n["not_shown"] += 1
                continue
            o = {"path": text(path)}
            self.raw_paths[o["path"]] = path
            self.objects.append(o)
            t = w.tree(tid)
            k = t.inode(ino) if t else None
            if entry:
                self.name(o, *entry)
            if k is None or (tid, ino) in above:               # a folder that lies in itself: Linux gives an error for the name
                continue
            types[path] = k.kind
            self.inode(o, t, ino, k)
            self.put(o, "link.depth", depth)
            if ino == w.root(tid).dirid:
                self.sub(o, tid, up, entry)
            if self.old:
                self.log(o, tid, t, ino, k, entry)
            if k.kind == "symlink" and "btrfs:sym.bytes" in o:
                targets.append((path, o))
            if k.kind != "dir":
                continue
            above = above | {(tid, ino)}
            names = [(r[4], r[1], r[3], it.key[2]) for it in t.of(ino, br.DIRINDEX) if it.key[2] >= 2 for r in dir_records(it.data)[0][:1]]
            self.folder(o, t, ino, names)
            low = collections.Counter(text(a).casefold() for a, *_ in names)
            norm = collections.Counter(unicodedata.normalize("NFC", text(a)) for a, *_ in names)
            shown = {a: n for n, (a, *_) in reversed(list(enumerate(names)))}   # a name that comes twice opens the first
            for n_, (a, loc, kind, x) in reversed(list(enumerate(names))):
                if shown[a] != n_:
                    continue
                p = path.rstrip(b"/") + b"/" + a
                e = (t, ino, a, kind, x, low[text(a).casefold()] > 1, norm[unicodedata.normalize("NFC", text(a))] > 1)
                if loc[1] == br.INODE:
                    stack.append((p, tid, loc[0], e, depth + 1, up, above))
                    continue
                r, ref = w.root(loc[0]), w.root_ref(tid, loc[0])
                if r is None or ref is None or ref[0] != ino or ref[2] != a or not r.refs:
                    s = {"path": text(p), "btrfs:inode.type": "dir", "btrfs:stub.id": loc[0], "btrfs:stub.why": "no-root" if r is None or not r.refs else "no-ref" if ref is None else "other-name"}
                    self.name(s, *e)
                    self.objects.append(s)
                elif up < 60:
                    stack.append((p, loc[0], r.dirid, e, 0, up + 1, above))
        for path, o in targets:
            self.symlink(o, path, types)
        P("vol.objects", len(self.objects))
        self.some(self.vol, "vol.", n)

    def name(self, o, t, parent, a, kind, x, case, norm):
        s = t.at.get((parent, br.DIRITEM, name_hash(a)))
        k = len(dir_records(s.data)[0]) if s else 0
        self.put(o, "name.bytes", len(a))
        self.put(o, "name.index", x)
        self.some(o, "name.", {"non_utf8": not utf8(a), "control": any(c < 32 or c == 127 for c in a), "special": b"\\" in a or b":" in a or a.endswith(b"."), "dots": a in (b".", b".."), "case_twin": case, "norm_twin": norm,
                               "shared_item": k if k > 1 else 0, "encrypted": kind >> 7})

    def inode(self, o, t, ino, k):
        P = lambda n, x: self.put(o, n, x)  # noqa: E731
        v = self.w
        P("inode.type", k.kind)
        P("inode.tree", t.id)
        P("inode.id", ino)
        P("inode.perm", f"{k.mode & 0o7777:04o}")
        for n in ("uid", "gid", "size", "nlink", "nbytes", "generation"):
            P("inode." + n, getattr(k, n))
        P("inode.nbytes_is", "less" if k.nbytes < k.size else "more" if k.nbytes > k.size else "equal")
        P("inode.flags", [FLAGS[i] for i in range(12) if k.flags >> i & 1])
        P("inode.flags_upper", hex(k.flags >> 32) if k.flags >> 32 else None)
        P("inode.twin_id", self.ids[ino] > 1)
        if k.kind in ("char", "block"):
            P("inode.major", k.rdev >> 20)
            P("inode.minor", k.rdev & 0xFFFFF)
        ts = [k.atime, k.mtime, k.ctime, k.otime]
        for n, x in zip(("atime", "mtime", "ctime", "otime"), ts):
            P("time." + n, x[0])
        self.some(o, "time.", {"differ": len(set(ts)) == 4, "before_1970": sum(x[0] < 0 for x in ts), "after_2038": sum(1 << 31 <= x[0] < 1 << 36 for x in ts), "after_2106": sum(1 << 32 <= x[0] < 1 << 36 for x in ts),
                               "wrapped": sum(x[0] >= 1 << 36 for x in ts), "nsec_over": sum(x[1] >= 10**9 for x in ts)})
        n, ext = collections.Counter(), []
        for it in t.of(ino, br.REF):
            n["parents"] += 1
            n["per_item"] = max(n["per_item"], len(ref_records(it.data)[0]))
        plain = {it.key[2] for it in t.of(ino, br.REF)}
        for it in t.of(ino, br.EXTREF):
            rs = ref_records(it.data, True)[0]
            n["ext"] += len(rs)
            n["ext_shared"] = max(n["ext_shared"], len(rs) if len(rs) > 1 else 0)
            n["ext_parents"] = max(n["ext_parents"], len({r[1] for r in rs}) if len(rs) > 1 else 0)
            n["ext_only"] |= any(r[1] not in plain for r in rs)
        self.some(o, "link.", {a: int(b) for a, b in n.items()})
        ext = [Extent(it.key[2], it.data) for it in t.of(ino, br.EXTENT) if len(it.data) >= 21]
        if k.kind == "symlink":
            P("sym.bytes", k.size)
            if ext and ext[0].type == 0:
                e = ext[0]
                b = b"".join(x for _, x in self.safe(t, ino))
                self.some(o, "sym.", {"nul": e.ram > k.size, "compressed": bool(e.comp), "non_utf8": not utf8(b), "multibyte": any(c > 127 for c in b)})
                o["_target"] = b
        elif k.kind == "file":
            self.extents(o, t, ino, k, ext)
        its = [it for it in t.of(ino, br.XATTR)]
        if its:
            rs = [(r[4], r[5]) for it in its for r in dir_records(it.data)[0]]
            P("xattr.count", len(rs))
            P("xattr.names", [text(a) for a, _ in rs[:20]])
            P("xattr.longest", max(len(b) for _, b in rs))
            P("xattr.name_bytes", max(len(a) for a, _ in rs))
            acl = {a: b for a, b in rs if a.startswith(b"system.posix_acl_")}
            tags = {le(b, i, 2) for b in acl.values() for i in range(4, len(b), 8)}
            most = max(len(dir_records(it.data)[0]) for it in its)
            self.some(o, "xattr.", {"leaves": len({it.leaf.lg for it in its if it.leaf}), "shared": most if most > 1 else 0, "empty": sum(not b for _, b in rs), "nul": sum(b"\0" in b for _, b in rs),
                                    "full_item": max(len(it.data) for it in its) >= v.ns - 101 - 25, "non_utf8": sum(not utf8(a) for a, _ in rs), "multibyte": sum(any(c > 127 for c in a) for a, _ in rs),
                                    "acl": b"system.posix_acl_access" in acl, "default_acl": b"system.posix_acl_default" in acl, "acl_named": bool(tags & {2, 8}) and 16 in tags, "acl_unknown_tag": acl_unknown_tags(acl.values()), "empty_acl": sum(not b for b in acl.values())})
        ver = sum(it.key[1] in (br.VDESC, br.VMERKLE) for it in t.obj.get(ino, ()))
        self.some(o, "verity.", {"items": ver, "flag": k.flags >> 32 & 1, "orphan": ver and (br.ORPHANS, br.ORPHAN, ino) in t.at})

    @staticmethod
    def safe(t, ino):
        try:
            return list(t.read(ino))
        except Bad:
            return []

    def extents(self, o, t, ino, k, ext):
        v, n, m, s, ss = self.w, collections.Counter(), collections.Counter(), collections.Counter(), self.w.ss
        P = lambda a, x: self.put(o, a, x)  # noqa: E731
        end, last, types, kinds = 0, None, collections.defaultdict(set), []
        up = lambda x: (x + ss - 1) // ss * ss  # noqa: E731
        for e in ext:
            size = up(e.ram) if e.type == 0 else e.len
            if e.off > end and end < k.size:
                n["gaps"] += 1
                n["gap_first"] |= end == 0
            end = max(end, e.off + size)
            n["past_size"] += e.off >= up(k.size)
            if e.other:
                P("ext.other_encoding", e.other)
            if e.comp in COMP:
                kinds.append(COMP[e.comp])
            if e.type == 0:
                n["inline"] += 1
                P("ext.inline_ram", e.ram)
                n["inline_short"], n["inline_over"] = max(k.size - e.ram, 0), max(e.ram - k.size, 0)
                if e.comp:
                    P("comp.inline", COMP.get(e.comp))
                    m["no_flag"] = not v.sb.incompat_flags >> {2: 3, 3: 4}.get(e.comp, 0) & 1 and e.comp > 1
                continue
            n[("regular" if e.disk else "holes") if e.type == 1 else "prealloc"] += 1
            if not e.disk:
                n["hole_offset"] += e.offset != 0
                continue
            types[e.disk].add(e.type)
            n["stale"] += e.type == 2 and self.old_bytes(e)
            n["identity"] += e.disk == e.off
            n["moved"] += e.disk != e.off
            if not e.comp:
                n["part"] += e.offset > 0
                n["less"] += e.len < e.disk_len
                n["ram_less"] += e.ram < e.disk_len
            if last and not last.comp and not e.comp:
                n["_down"] += e.disk < last.disk
                n["_apart"] += e.disk + e.offset != last.disk + last.offset + last.len
            if e.comp and e.type == 1:
                m["part"] += e.offset > 0 or e.len < up(e.ram)
                m["unordered"] += bool(last and last.disk == e.disk and last.offset > e.offset)
                m["no_saving"] += e.disk_len == e.ram
                m["longer"] += e.disk_len > e.ram
                m[COMP.get(e.comp, "other")] += 1
                self.stream(m, e)
            last = e
            if e.type == 1 and not k.flags & br.NODATASUM:
                a, z = (e.disk, e.disk + e.disk_len) if e.comp else (e.disk + e.offset, e.disk + e.offset + e.len)
                own, w = [], br.CSUMS[v.csum_type][1]
                v.sums(a, 1)
                for i in range(max(br.bisect_right(v._sum_at, a) - 1, 0), len(v._sums)):
                    x, c, _ = v._sums[i]
                    if x >= z:
                        break
                    if x + c * ss > a:
                        own.append((x, c))
                s["none"] += not own
                s["at_start"] += any(x == a and c > 1 for x, c in own)
                s["before"] += any(x < a for x, _ in own)
                s["split"] = max(s["split"], len(own) if len(own) > 1 else 0)
                if len(own) > 1 and v.tree(7):
                    s["split_leaves"] |= len({it.leaf.lg for it in v.tree(7).items if it.key[1] == br.CSUM and any(it.key[2] == x for x, _ in own)}) > 1
            elif e.type == 1:
                s["none"] += v.sums(e.disk, 1) == [None]
        if end < up(k.size):
            n["gap_last"] = 1
            n["gaps"] += 1
        n["none"] = not ext and k.size > 0
        n["scattered"] = n.pop("_down", 0) > 0 and n.pop("_apart", 0) > 0
        n.pop("_apart", 0)
        n["part_written"] = sum(len(x) > 1 for x in types.values())
        n["end_inside"], n["far_over"] = bool(ext and ext[-1].type and k.size < end < k.size + ss), bool(ext and ext[-1].type == 1 and end >= k.size + ss)
        its = t.of(ino, br.EXTENT)
        lv = [it.leaf for it in its if it.leaf]
        n["leaves"] = len({x.lg for x in lv})
        n["next_leaf"] = sum(bool(a.leaf and b.leaf) and a.leaf is not b.leaf and a.slot == a.leaf.n - 1 and b.slot == 0 for a, b in zip(its, its[1:]))
        self.some(o, "ext.", {a: int(b) for a, b in n.items()})
        P("comp.kinds", once(kinds))
        m["extents"] = len({e.disk for e in ext if e.type and e.comp and e.disk})
        self.some(o, "comp.", {a: int(b) for a, b in m.items()})
        self.some(o, "sum.", {a: int(b) for a, b in s.items()})
        P("inode.compress_differs", bool(k.flags >> 11 & 1 and any(e.disk and not e.comp for e in ext if e.type == 1) or k.flags >> 3 & 1 and kinds))
        self.where(o, [e for e in ext if e.type == 1 and e.disk])

    def stream(self, m, e):
        v = self.w
        try:
            b = v.candidates(e.disk, e.disk_len)[0][1]
        except (Bad, IndexError):
            return
        try:
            if e.comp == 1:
                d = zlib.decompressobj()
                got = len(d.decompress(b))
                m["tail"] = max(m["tail"], len(d.unused_data))
            elif e.comp == 2:
                got, total, at, ss = len(br.inflate(2, b, 131072, v.ss)), le(b, 0, 4), 4, v.ss
                m["tail"] = max(m["tail"], len(b) - total)
                while at + 4 <= total:
                    seg = le(b, at, 4)
                    m["lzo_long"] = max(m["lzo_long"], seg if seg > ss else 0)
                    m["lzo_crossing"] += (at + 4) // ss != (at + 3 + seg) // ss
                    at += 4 + seg
                    if (left := ss - at % ss) < 4:
                        at += left
                        m["lzo_padded"] += 1
                        m["lzo_pad_last"] |= at == total
            else:
                import zstandard
                d = zstandard.ZstdDecompressor().decompressobj()
                got = len(d.decompress(b))
                m["tail"] = max(m["tail"], len(d.unused_data))
        except Exception:  # noqa: BLE001  a damaged stream: check.broken says it
            return
        m["short"] += got < e.ram or got < e.offset + e.len and e.offset + e.len <= e.ram

    def old_bytes(self, e):
        """Whether the first MiB of a preallocated item holds anything but zeros on the disk."""
        v = self.v
        try:
            return any(any(v.ways(c, off, m)[0][1] or b"") for c, off, m in v.split(e.disk + e.offset, min(e.len, 1 << 20)))
        except Bad:
            return False

    def where(self, o, ext):
        v = self.w
        layouts, profs, devs, stripes, rows, cols, high, moved = set(), set(), set(), set(), set(), set(), False, False
        size = max((d.size for d in v.devs), default=0)
        for e in ext[:2000]:
            try:
                for c, off, _ in v.split(e.disk + (0 if e.comp else e.offset), e.disk_len if e.comp else e.len)[:4000]:
                    row, col, _ = c.place(off)
                    profs.add(br.PROFILES[c.profile])
                    stripes.add(c.num)
                    layouts.add(f"{br.PROFILES[c.profile]}x{c.num}")
                    rows.add((c.start, row))
                    cols.add(col)
                    devs |= {c.stripes[j][0] for j, _ in c.copies(off) if j < len(c.stripes)}
                    high |= c.start >= size
                    moved |= any(c.stripes[j][1] + at != c.start + off for j, at in c.copies(off) if j < len(c.stripes))
            except (Bad, KeyError):
                pass
        P = lambda a, x: self.put(o, "on." + a, x)  # noqa: E731
        P("profile", sorted(profs))
        P("stripes", sorted(stripes))
        P("layout", sorted(layouts))
        P("devices", sorted(devs))
        self.some(o, "on.", {"rows": len(rows), "columns": len(cols), "logical_high": high, "moved": moved})

    def folder(self, o, t, ino, names):
        P = lambda a, x: self.put(o, "dir." + a, x)  # noqa: E731
        P("entries", len(names))
        order = [a for a, *_ in names]
        idx = [x for *_, x in names]
        lv = {it.leaf.lg for it in t.obj[ino] if it.leaf}
        nodes = {k.lg for k in t.blocks if k.level == 1 and lv & {k.ptr(i)[0] for i in range(k.n)}}
        self.some(o, "dir.", {"subdirs": sum(k & 127 == 2 for _, _, k, _ in names), "gaps": max(idx) - 1 - len(idx) if idx else 0,
                              "unordered": order not in (sorted(order), sorted(order, key=name_hash)), "leaves": len(lv), "nodes": len(nodes)})

    def symlink(self, o, path, types):
        import posixpath
        b, at, seen = o.pop("_target", None), path, 0
        first = None
        while b and seen < 41:
            to = posixpath.normpath(posixpath.join(posixpath.dirname(at), b))
            first = first or types.get(to)
            seen += 1
            if to not in self.target_of:
                break
            at, b = to, self.target_of.get(to)
        P = lambda a, x: self.put(o, "sym." + a, x)  # noqa: E731
        P("to", first)
        P("chain", seen if seen < 41 else None)
        P("loop", seen >= 41)

    @property
    def target_of(self):
        if not hasattr(self, "_targets"):
            self._targets = {}
            for x in self.objects:
                if x.get("btrfs:inode.type") == "symlink":
                    t = self.w.tree(x["btrfs:inode.tree"])
                    self._targets[self.raw_paths[x["path"]]] = b"".join(b for _, b in self.safe(t, x["btrfs:inode.id"]))
        return self._targets

    def sub(self, o, tid, up, entry):
        v, r = self.w, self.w.root(tid)
        self.put(o, "inode.top", True)
        self.put(o, "sub.id", tid)
        self.put(o, "sub.depth", up)
        t, k = v.tree(tid), v.tree(tid).inode(r.dirid)
        if entry:
            self.put(o, "sub.parent", entry[0].id)
            self.put(o, "sub.in_folder", entry[1] != v.root(entry[0].id).dirid)
        i, got = r.inode, any(r.received_uuid)
        init = i.flags >> 31 & 1
        self.some(o, "sub.", {"readonly": r.flags & 1, "dead_flag": r.flags >> 48 & 1 and r.refs, "snapshot": any(r.parent_uuid), "source_gone": any(r.parent_uuid) and r.parent_uuid not in self.uuids,
                              "received": got, "no_stime": got and r.times[2] == (0, 0), "shared_received": got and self.received[r.received_uuid] > 1, "foreign_blocks": sum(b.owner != tid for b in t.blocks),
                              "no_init": not init, "no_init_flags": not init and r.flags != 0, "short": len(r.b) == 239, "stale_v2": r.generation_v2 is not None and r.generation_v2 != r.generation,
                              "template": (i.size, i.mode, i.mtime) != (k.size, k.mode, k.mtime), "uuid": any(r.uuid)})

    # ---- the log
    def logs(self, P):
        v, n, log = self.v, collections.Counter(), self.v.log
        if log is None:
            return
        P("logs.level", v.sb.log_root_level)
        P("logs.trees", len(log.logs))
        P("logs.tree_level", max((t.blocks[0].level for t in log.logs.values() if t.blocks), default=0))
        ids = collections.Counter(i for t in log.logs.values() for i in t.obj if t.get(i, br.INODE, 0))
        n["shared_ids"] = sum(k > 1 for k in ids.values())
        for sub, t in log.logs.items():
            r, c = v.root(sub), None
            if r is None or not r.refs:
                n["dead"] += 1
                continue
            c = v.tree(sub)
            for it in t.items:
                if it.key[1] == br.DIRINDEX:
                    loc = dir_records(it.data)[0][0][1]
                    n["missing_child"] += loc[1] == br.INODE and not t.inode(loc[0]) and not c.inode(loc[0])
                n["old_types"] += it.key[1] in (br.DIRITEM, br.DLOG)
                if it.key[1] == br.INODE:
                    i = br.Inode(it.data)
                    n["unlinked"] += i.nlink == 0
                    n["new_dirs"] += i.kind == "dir" and i.generation == 0 and not c.inode(it.key[0]) and not t.of(it.key[0], br.DIRINDEX)
        self.some(self.vol, "logs.", n)

    def log(self, o, tid, t, ino, k, entry):
        lt, c, n, ss = self.v.log.logs.get(tid) if self.v.log else None, self.old.tree(tid), collections.Counter(), self.v.ss
        if lt is None or c is None:
            return
        new, li = c.inode(ino), lt.inode(ino)
        n["new"] = new is None
        if entry:
            p, a = entry[1], entry[2]
            hit = c.lookup(p, a)
            n["name_taken"] = bool(hit and hit[0][0] != ino)
            li_p = lt.inode(p)
            n["parent_gen0"] = bool(li_p and not li_p.generation and not c.inode(p))
            if new:
                was = {(q, m) for q, _, m, _ in self.v.log.names_of(c, ino)}
                now = {(q, m) for q, _, m, _ in self.v.log.names_of(t, ino)}
                n["linked"], n["unlinked"] = len(now - was), len(was - now)
                if (p, a) not in was and was - now:
                    n["renamed" if any(q == p for q, _ in was - now) else "moved"] = 1
        if li:
            n["inode"], n["gen0"] = 1, li.generation == 0
            n["count_differs"] = li.nlink != k.nlink
            if new and li.generation:
                n["meta"] = (new.mode, new.uid, new.gid, new.flags) != (li.mode, li.uid, li.gid, li.flags) or new.mtime != li.mtime and new.size == li.size
                n["shrunk"] = li.size < new.size and k.kind == "file"
                n["size_inside"] = n["shrunk"] and li.size % ss
            if k.kind == "dir":
                its = lt.of(ino, br.DLOGINDEX)
                n["ranges"], n["names"] = len(its), len(lt.of(ino, br.DIRINDEX))
                n["size_ignored"] = li.size != k.size
                if its:
                    have = {it.key[2] for it in lt.of(ino, br.DIRINDEX)}
                    n["outside"] = sum(it.key[2] not in have and not any(x.key[2] <= it.key[2] <= le(x.data, 0) for x in its) for it in c.of(ino, br.DIRINDEX))
            if new:
                a, b = c.xattrs(ino), lt.xattrs(ino)
                n["xattr_new"] = sum(a.get(x) != y for x, y in b.items())
                n["xattr_shared"] = sum(len(dir_records(it.data)[0]) > 1 and c.get(*it.key) != it.data for it in lt.of(ino, br.XATTR))
                n["xattr_gone"], n["xattr_none"] = len(a.keys() - b.keys()), bool(a) and not b
        le_, ce = lt.extents(ino), c.extents(ino) if new else []
        n["extents"] = len(le_)
        logged = self.v.log.sums
        for e in le_:
            z = lambda x: x.off + ((x.ram + ss - 1) // ss * ss if x.type == 0 else x.len)  # noqa: E731
            cut = [x for x in ce if x.off < z(e) and e.off < z(x) and x.b != e.b]
            if e.type == 0:
                n["inline"] += 1
                n["inline_over"] += any(x.type == 0 for x in cut)
                continue
            n["hole"] += not e.disk and any(x.type and x.disk or x.type == 0 for x in cut)
            n["overlap"] += any(x.off < e.off or z(x) > z(e) for x in cut)
            if e.disk and e.type == 1:
                hit = any(x <= e.disk + (0 if e.comp else e.offset) < x + m * ss for x, m, _ in logged)
                n["sums"] += hit
                n["old_sums"] += not hit and self.old.sums(e.disk, 1) != [None]
        self.some(o, "log.", {a: int(b) for a, b in n.items()})


def facts(disk, others=()):
    w = Walk([str(disk), *[str(x[0] if isinstance(x, (tuple, list)) else x) for x in others]])
    out = w.all()
    for o in out["objects"]:
        o.pop("_target", None)
    return out


def own_paths(cid, objects):
    """What the build made for the case: its folder and all below it."""
    top = f"/cases/{cid}"
    return {o["path"] for o in objects if o["path"] == top or o["path"].startswith(top + "/")}


def facts_md():
    """catalog/btrfs/facts.md, generated from VOCABULARY (tally.py facts-md)."""
    rows = ["# Btrfs facts", "",
            "Generated by `tools/corpus/common/tally.py facts-md --fs btrfs` from `VOCABULARY` in `tools/corpus/common/tally_btrfs.py`; do not edit by hand.", "",
            "Every fact of a Btrfs tally (fixture.md section 8) is `btrfs:<structure>.<field>`. The case rules (`tally-rules.tsv`) are expressions over these facts. A name ending in `.` is a "
            "family: any name with that prefix. Scope `volume`: a fact of the volume; `object`: a fact of one path of the tree that a mount with subvolid=5 shows, after the replay of a log. "
            "Source `read`: a field of the disk; `computed`: the tally derives it from fields. A fact that does not hold is left out.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    rows += [f"| `{n}` | {scope} | {src} | {meaning.replace('|', '/')} |" for n, scope, src, meaning in VOCABULARY]
    return "\n".join(rows) + "\n"
