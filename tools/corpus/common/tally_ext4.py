"""ext4's part of the image tally (tally.py): walk an image with dumpe2fs and debugfs and return its facts. The only code that turns
ext4 dump output into facts: observe.py takes every dump value it needs (its second oracle) from these facts.

Facts are a volume dict and one dict per inode in use, each mapping a fact name to True (a tag), a number, a text, a list or an
object. Every name is `ext4:<structure>.<field>` (ext4:sb.block_size, ext4:inode.flag.extents); VOCABULARY below lists them with
their meaning and whether the dump tools show the value (`read`) or this module derives it (`computed`), and catalog/ext4/facts.md
is generated from it (tally.py facts-md). A computed fact exists only because a case rule (catalog/ext4/case-rules.tsv) uses it.
Runs where the pinned e2fsprogs is (WSL, /opt/corpus/env.tsv; or the tools on PATH). Python 3.9+, standard library. Not run by
itself.
"""
import datetime
import os
import re
import subprocess
import tempfile
from pathlib import Path

import fixturelib as fl

ENV_TSV = Path(os.environ.get("CORPUS_ENV", "/opt/corpus/env.tsv"))
CATALOG = "ext4"

# linux fs/ext4/ext4.h EXT4_*_FL, the names vmjob.py and the view use
INODE_FLAGS = [
    (0x1, "secrm"), (0x2, "unrm"), (0x4, "compr"), (0x8, "sync"), (0x10, "immutable"), (0x20, "append"), (0x40, "nodump"),
    (0x80, "noatime"), (0x100, "dirty"), (0x200, "comprblk"), (0x400, "nocompr"), (0x800, "encrypt"), (0x1000, "index"),
    (0x2000, "imagic"), (0x4000, "journal_data"), (0x8000, "notail"), (0x10000, "dirsync"), (0x20000, "topdir"),
    (0x40000, "huge_file"), (0x80000, "extents"), (0x100000, "verity"), (0x200000, "ea_inode"), (0x400000, "eofblocks"),
    (0x1000000, "snapfile"), (0x2000000, "dax"), (0x4000000, "snapfile_deleted"), (0x8000000, "snapfile_shrunk"),
    (0x10000000, "inline_data"), (0x20000000, "projinherit"), (0x40000000, "casefold"), (0x80000000, "reserved")]
# debugfs `Type:` -> the view's type names
TYPES = {"regular": "file", "directory": "dir", "symlink": "symlink", "character special": "chardev",
         "block special": "blockdev", "FIFO": "fifo", "socket": "socket", "bad type": "other"}
TIMES = ("ctime", "atime", "mtime", "crtime", "dtime")
# ext4 ACL tags (fs/ext4/acl.h, include/uapi/linux/posix_acl.h): short entries 4 bytes, the named ones 8
ACL_SHORT = {0x01: "user_obj", 0x04: "group_obj", 0x10: "mask", 0x20: "other"}
ACL_LONG = {0x02: "named_user", 0x08: "named_group"}

# dumpe2fs header lines that are lists of words: each word is a tag of the family
WORD_FAMILIES = {"Filesystem features": "ext4:sb.feature.", "Filesystem flags": "ext4:sb.flag.",
                 "Default mount options": "ext4:sb.default_mount_option.", "Journal features": "ext4:jsb.feature."}
# journal feature bits e2fsprogs 1.47.4 has no name for (lib/e2p/feature.c jrnl_feature_list): dumpe2fs prints FEATURE_<c><bit>;
# the tag is written under the raw word and under the kernel's name (JBD2_FEATURE_INCOMPAT_FAST_COMMIT 0x20, include/linux/jbd2.h)
JSB_FEATURE_NAMES = {"FEATURE_I5": "journal_fast_commit"}
# dumpe2fs header lines read by a rule of their own; any other line is a number, a 0x number, a time or a text
SB_LINES = {"Filesystem volume name": "text", "Last mounted on": "text", "Filesystem magic number": "hex",
            "Filesystem revision #": "first_int", "Errors behavior": "lower", "Check interval": "first_int",
            "Reserved blocks uid": "first_int", "Reserved blocks gid": "first_int", "Lifetime writes": "kbytes",
            "Total journal size": "kbytes", "Journal device": "hex"}
# the lines of the journal superblock section (ext4:jsb.*); the others are the superblock's (ext4:sb.*)
JSB = ("Journal features", "Total journal size", "Total journal blocks", "Max transaction length", "Fast commit length",
       "Journal sequence", "Journal start", "Journal checksum type", "Journal checksum", "Journal number of users",
       "Journal users", "Journal errno", "Journal superblock magic number")
NONE_WORDS = ("", "n/a", "<none>", "(none)", "<not available>")

# The fact names: (name, scope, source, meaning). A name ending in '.' is a family: any name with that prefix. `read`: the dump
# tools show the value (one dump line or field, parsed); `computed`: derived here from read values, kept because a case rule uses it.
VOCABULARY = [
    # the superblock (dumpe2fs header)
    ("ext4:sb.feature.", "volume", "read", "a feature of `Filesystem features` (ext4:sb.feature.bigalloc)"),
    ("ext4:sb.flag.", "volume", "read", "a flag of `Filesystem flags` (ext4:sb.flag.signed_directory_hash)"),
    ("ext4:sb.default_mount_option.", "volume", "read", "an option of `Default mount options` (ext4:sb.default_mount_option.acl)"),
    ("ext4:sb.state.", "volume", "read", "`Filesystem state` as tags: clean, not_clean, errors"),
    ("ext4:sb.", "volume", "read", "every other dumpe2fs header line `<Label>: value` as ext4:sb.<label in snake case>: a number "
     "(a leading number before a parenthesis, a 0x number), a time as ISO 8601 UTC, a lowercase word (errors_behavior), KiB "
     "(lifetime_writes), else the text; null for <none>, n/a, (none), <not available>"),
    ("ext4:sb.raw_log_groups_per_flex", "volume", "computed", "s_log_groups_per_flex from the superblock bytes (dumpe2fs omits it at 0)"),
    ("ext4:sb.raw_volume_name", "volume", "read", "s_volume_name's bytes in hex, only when it is not valid UTF-8 (superblock bytes)"),
    ("ext4:sb.raw_journal_inum", "volume", "computed", "s_journal_inum from the superblock bytes"),
    ("ext4:sb.raw_jnl_blocks_zero", "volume", "computed", "s_jnl_blocks are all zero (superblock bytes)"),
    ("ext4:sb.raw_state_orphan_fs", "volume", "computed", "s_state has EXT4_ORPHAN_FS (superblock bytes; dumpe2fs does not print it)"),
    ("ext4:sb.raw_desc_size", "volume", "read", "s_desc_size from the superblock bytes when it is not 0 and 64bit is clear "
     "(dumpe2fs prints `Group descriptor size` only with 64bit)"),
    ("ext4:sb.raw_encoding", "volume", "computed", "s_encoding from the superblock bytes when it is not 0 and casefold is clear "
     "(dumpe2fs prints `Character encoding` only with casefold)"),
    ("ext4:sb.encoding_flags", "volume", "computed", "s_encoding_flags (u16 at superblock byte 638) when it is not 0 and casefold "
     "is set (1 = EXT4_ENC_STRICT_MODE_FL; dumpe2fs 1.47.4 prints no flags)"),
    # the journal superblock (dumpe2fs, the journal section)
    ("ext4:jsb.feature.", "volume", "read", "a feature of `Journal features` (ext4:jsb.feature.journal_64bit)"),
    ("ext4:jsb.raw_num_fc_blks", "volume", "read", "s_num_fc_blks from the journal superblock's bytes (`block_dump -f <journal inode> 0`): "
     "dumpe2fs' `Fast commit length` shows 256 when the field is 0 on a fast_commit volume (lib/e2p/ljs.c get_num_fc_blks)"),
    ("ext4:jsb.", "volume", "read", "every other line of dumpe2fs' journal section as ext4:jsb.<label in snake case>, parsed as ext4:sb.*"),
    # the group descriptors (dumpe2fs, one block per group)
    ("ext4:bg.descriptors", "volume", "read", "one object per group: group, blocks [first, last], csum, flags (lowercase), "
     "superblock {kind, block}, gdt, reserved_gdt, block_bitmap, block_bitmap_rel, block_bitmap_csum, inode_bitmap, "
     "inode_bitmap_rel, inode_bitmap_csum, inode_table, inode_table_rel, free_blocks, free_inodes, directories, unused_inodes, "
     "free_block_ranges, free_inode_ranges, other (lines not parsed)"),
    ("ext4:bg.flag.", "volume", "computed", "some group has this flag (lowercase: ext4:bg.flag.block_uninit); without group "
     "checksums dumpe2fs prints no flags, and they come from the descriptor bytes (bg_flags)"),
    ("ext4:bg.backup_sb", "volume", "computed", "the number of groups with a backup superblock"),
    ("ext4:bg.reserved_gdt", "volume", "computed", "the number of groups with reserved GDT blocks"),
    ("ext4:bg.meta_bg_desc", "volume", "computed", "with meta_bg: the number of groups after group 0 that hold group descriptors"),
    # derived volume shapes
    ("ext4:vol.groups", "volume", "computed", "the number of groups"),
    ("ext4:vol.orphans", "volume", "computed", "the number of ordinary inodes in use with links 0"),
    ("ext4:vol.error", "volume", "computed", "dumpe2fs could not read the volume"),
    ("ext4:vol.backup_layout", "volume", "computed", "where the backup superblocks are: all, sparse (1 and powers of 3, 5, 7), sparse2 (at most two), other"),
    ("ext4:vol.last_group_short", "volume", "computed", "the last group has fewer blocks than blocks_per_group"),
    ("ext4:vol.ibitmap_tail", "volume", "computed", "inodes_per_group is below 8 x block_size (the inode bitmap has padding bits)"),
    ("ext4:vol.free_counts_match", "volume", "computed", "the superblock's free block and inode counts are the groups' sums"),
    ("ext4:vol.dir_counts_match", "volume", "computed", "each group's directory count is the directories among its inodes"),
    # the journal's content (debugfs logdump, when the journal needs recovery)
    ("ext4:journal.needs_recovery", "volume", "computed", "the journal start is not 0, or the needs_recovery feature is set"),
    ("ext4:journal.external", "volume", "computed", "the journal is on another device (a journal device or UUID, no journal inode)"),
    ("ext4:journal.descriptors", "volume", "computed", "logdump's descriptor blocks, counted"),
    ("ext4:journal.revokes", "volume", "computed", "logdump's revoke blocks, counted"),
    ("ext4:journal.commits", "volume", "computed", "logdump's commit blocks, counted"),
    ("ext4:journal.fc_blocks", "volume", "computed", "logdump's fast commit blocks, counted"),
    # the MMP block (debugfs dump_mmp)
    ("ext4:mmp.", "volume", "read", "every dump_mmp line as ext4:mmp.<label in snake case>: a number, else the text"),
    # the inode (debugfs stat)
    ("ext4:inode.number", "object", "read", "the inode number (`Inode:`)"),
    ("ext4:inode.type", "object", "read", "`Type:` as file, dir, symlink, chardev, blockdev, fifo, socket, other"),
    ("ext4:inode.mode", "object", "read", "`Mode:`, the permission bits with setuid, setgid and sticky, as a number"),
    ("ext4:inode.flag.", "object", "read", "a bit of `Flags:` by its EXT4_*_FL name (ext4:inode.flag.extents); unknown_0x<bit> for a bit without one"),
    ("ext4:inode.generation", "object", "read", "i_generation (`Generation:`)"),
    ("ext4:inode.version", "object", "read", "i_version (`Version:`, hi x 2^32 + lo)"),
    ("ext4:inode.uid", "object", "read", "`User:`"),
    ("ext4:inode.gid", "object", "read", "`Group:`"),
    ("ext4:inode.projid", "object", "read", "`Project:` (absent on a 128-byte inode)"),
    ("ext4:inode.raw_projid", "object", "read", "i_projid from the inode's bytes (debugfs `id`, offset 156) when it is not 0, on a "
     "project volume with inodes of 160 bytes or more, for an inode whose i_extra_isize is 0 (debugfs stat then prints no "
     "`Project:`; a Hurd-creator volume, EXT4-HURD-012)"),
    ("ext4:inode.size", "object", "read", "i_size (`Size:`)"),
    ("ext4:inode.file_acl", "object", "read", "i_file_acl, the external xattr block (`File ACL:`)"),
    ("ext4:inode.links", "object", "read", "i_links_count (`Links:`)"),
    ("ext4:inode.blockcount", "object", "read", "i_blocks (`Blockcount:`; on a Hurd-creator huge_file volume plus the high word "
     "in osd2 bytes 0-1, which debugfs prints there as the fragment number and size)"),
    ("ext4:inode.fragment_address", "object", "read", "the obsolete fragment address"),
    ("ext4:inode.fragment_number", "object", "read", "the obsolete fragment number"),
    ("ext4:inode.fragment_size", "object", "read", "the obsolete fragment size"),
    ("ext4:inode.ctime", "object", "read", "i_ctime in seconds since the epoch: the signed 32-bit base plus the extra word's epoch bits x 2^32 (linux ext4_decode_extra_time)"),
    ("ext4:inode.atime", "object", "read", "i_atime, as ext4:inode.ctime"),
    ("ext4:inode.mtime", "object", "read", "i_mtime, as ext4:inode.ctime"),
    ("ext4:inode.crtime", "object", "read", "i_crtime, as ext4:inode.ctime (absent on a 128-byte inode)"),
    ("ext4:inode.dtime", "object", "read", "i_dtime, as ext4:inode.ctime"),
    ("ext4:inode.ctime_extra", "object", "read", "the _extra word of ctime (epoch bits and nanoseconds << 2); absent without one"),
    ("ext4:inode.atime_extra", "object", "read", "the _extra word of atime"),
    ("ext4:inode.mtime_extra", "object", "read", "the _extra word of mtime"),
    ("ext4:inode.crtime_extra", "object", "read", "the _extra word of crtime"),
    ("ext4:inode.dtime_extra", "object", "read", "the _extra word of dtime"),
    ("ext4:inode.extra_isize", "object", "read", "i_extra_isize (`Size of extra inode fields:`; absent on a 128-byte inode)"),
    ("ext4:inode.checksum", "object", "read", "i_checksum (`Inode checksum:`; absent without metadata_csum)"),
    ("ext4:inode.xattrs", "object", "read", "the attributes `Extended attributes:` lists: {name: {bytes, shown}}, the value length and debugfs' rendering"),
    ("ext4:inode.map_kind", "object", "read", "the block map debugfs prints: extents or blocks"),
    ("ext4:inode.map", "object", "read", "the block map's tokens as printed (`(0-8):32768-32776`, `(IND):2`)"),
    ("ext4:inode.fast_link_dest", "object", "read", "the target of a symlink stored in the inode (`Fast link dest:`)"),
    ("ext4:inode.fast_link_dest_raw", "object", "read", "that target's bytes in hex, only when it is not valid UTF-8"),
    ("ext4:inode.device_major", "object", "read", "a device node's major number (`Device major/minor number:`)"),
    ("ext4:inode.device_minor", "object", "read", "a device node's minor number"),
    ("ext4:inode.device_encoding", "object", "read", "how the device number is stored: new (`(New-style)`, or a number above 255), else old"),
    ("ext4:inode.inline_size", "object", "read", "`Size of inline data:`"),
    ("ext4:inode.unparsed", "object", "read", "the debugfs stat lines this module does not parse"),
    ("ext4:inode.setuid", "object", "computed", "the mode has the setuid bit"),
    ("ext4:inode.setgid", "object", "computed", "the mode has the setgid bit"),
    ("ext4:inode.sticky", "object", "computed", "the mode has the sticky bit"),
    ("ext4:inode.special", "object", "computed", "a reserved inode (below first_inode, not the root)"),
    ("ext4:inode.times.extra", "object", "computed", "some time has an _extra word"),
    ("ext4:inode.times.epoch_bits", "object", "computed", "some time has epoch bits set"),
    ("ext4:inode.times.nsec", "object", "computed", "some time has nanoseconds"),
    ("ext4:inode.times.pre1970", "object", "computed", "some time other than dtime is before 1970"),
    ("ext4:inode.times.post2038", "object", "computed", "some time other than dtime is after 2038-01-19"),
    # the extent tree (debugfs ex)
    ("ext4:extent.tree", "object", "read", "one object per `ex` line: level, depth, entry, entries, logical [first, last], physical [first, last] (last null on an index line), length, flags"),
    ("ext4:extent.depth", "object", "read", "eh_depth of the extent root (0 for an inode with the extents flag and no extent)"),
    ("ext4:extent.leaves", "object", "computed", "the number of leaf extents"),
    ("ext4:extent.unwritten", "object", "computed", "a leaf extent is unwritten"),
    ("ext4:extent.beyond_eof", "object", "computed", "a leaf extent maps blocks past the end of the file"),
    ("ext4:extent.hole", "object", "computed", "a block before the end of the file is not mapped"),
    # the block map (debugfs stat BLOCKS)
    ("ext4:blockmap.ind", "object", "computed", "the block map has an indirect block"),
    ("ext4:blockmap.dind", "object", "computed", "the block map has a double indirect block"),
    ("ext4:blockmap.tind", "object", "computed", "the block map has a triple indirect block"),
    ("ext4:blockmap.hole", "object", "computed", "the block map leaves a block before the end of the file unmapped"),
    ("ext4:blockmap.repeats", "object", "computed", "the block map names a map block that is already one of its own ancestors (a loop): [{level: ind or dind, block, chain: the ancestor map blocks}]; the listing is cut there (debugfs would walk the loop without end)"),
    # the symlink
    ("ext4:symlink.kind", "object", "computed", "where a symlink's target is: fast (in i_block), inline (inline data), slow (a data block)"),
    ("ext4:symlink.target_len", "object", "computed", "the length in bytes of a fast symlink's target"),
    # the extended attributes (from ext4:inode.xattrs; debugfs idump -x, block_dump -x)
    ("ext4:xattr.count", "object", "computed", "the number of attributes"),
    ("ext4:xattr.max_value", "object", "computed", "the largest value length"),
    ("ext4:xattr.name_len_max", "object", "computed", "the longest name"),
    ("ext4:xattr.ns.", "object", "computed", "an attribute of this namespace (user, trusted, security, gnu); a system.* name or one without a "
     "namespace by its full name (ext4:xattr.ns.system.data, ext4:xattr.ns.c)"),
    ("ext4:xattr.ibody", "object", "read", "attributes in the inode body (`idump -x` shows an entry)"),
    ("ext4:xattr.block", "object", "read", "an external attribute block (`block_dump -x` shows its header)"),
    ("ext4:xattr.shared", "object", "read", "the external block's refcount is above 1"),
    ("ext4:xattr.ea_inode", "object", "read", "a value is stored in an EA inode (value_inum not 0)"),
    # POSIX ACLs (decoded from the system.posix_acl_* value debugfs prints)
    ("ext4:acl.access", "object", "read", "an access ACL"),
    ("ext4:acl.default", "object", "read", "a default ACL"),
    ("ext4:acl.user_obj", "object", "read", "an ACL entry of this tag; also group_obj, mask, other, named_user, named_group, unknown_tag"),
    ("ext4:acl.group_obj", "object", "read", "as ext4:acl.user_obj"),
    ("ext4:acl.mask", "object", "read", "as ext4:acl.user_obj"),
    ("ext4:acl.other", "object", "read", "as ext4:acl.user_obj"),
    ("ext4:acl.named_user", "object", "read", "as ext4:acl.user_obj"),
    ("ext4:acl.named_group", "object", "read", "as ext4:acl.user_obj"),
    ("ext4:acl.unknown_tag", "object", "read", "an ACL entry with a tag ext4 does not define"),
    ("ext4:acl.entries", "object", "computed", "the number of entries of the larger ACL"),
    # the directory (debugfs ls -p, htree_dump)
    ("ext4:dir.entries", "object", "computed", "the directory's entries other than . and .. (`ls -p`)"),
    ("ext4:dir.name_len_max", "object", "computed", "the longest entry name, in bytes (an encrypted directory: from the entries' name_len bytes, since `ls -p` stops a ciphertext name at a NUL byte)"),
    ("ext4:dir.name_len_min", "object", "computed", "the shortest entry name, in bytes"),
    ("ext4:dir.name.", "object", "computed", "an entry name of this kind: dotlike, invalid_utf8, non_ascii, control_char, case_variants (two names that fold to one)"),
    ("ext4:dir.htree", "object", "read", "htree_dump shows a root node"),
    ("ext4:dir.htree_levels", "object", "read", "the htree's indirect levels"),
    ("ext4:dir.htree_hash", "object", "read", "the htree's hash version"),
    ("ext4:dir.blocks", "object", "computed", "i_size / block_size"),
]
FAMILIES = tuple(n for n, *_ in VOCABULARY if n.endswith("."))
TALLY_ROLES = ("image", "journal")    # an external journal device is an ext4 superblock of its own
# The roles of a fixture's other files by number, <slug>-img1.dd, -img2.dd (before observe writes the manifest, and for observe):
# the external journal device, then a second filesystem on that journal device (two users of one journal, not walked).
SIBLING_ROLES = ("journal", "volume")
# a rule's atom whose name starts with one of these is a volume atom; any other ext4: name is an object atom (tally.py)
VOLUME_PREFIXES = ("ext4:sb.", "ext4:jsb.", "ext4:bg.", "ext4:vol.", "ext4:journal.", "ext4:mmp.")
SELF_INCONSISTENT_CAUSE = ("e2fsprogs lib/ext2fs/ext2fs.h __decode_extra_sec: the 32-bit base is not sign-extended before the "
                           "epoch bits are added (debugfs renders 1901..1969 as 2038..2106)")


def tool_env():
    e = dict(os.environ)
    try:
        for line in ENV_TSV.read_text().splitlines():
            parts = line.split("\t")
            if parts[0] == "e2fsprogs" and len(parts) > 2:
                base = Path(parts[2])
                e["PATH"] = f"{base / 'sbin'}:{base / 'bin'}:" + e.get("PATH", "")
    except OSError:
        pass
    e["TZ"] = "UTC"
    return e


def snake(label):
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")


def ranges(text):
    """'37-2048, 2050' -> [[37, 2048], [2050, 2050]]"""
    out = []
    for part in text.split(","):
        a, _, b = part.strip().partition("-")
        try:
            out.append([int(a), int(b or a)])
        except ValueError:
            pass
    return out


def render_time(s):
    """dumpe2fs/debugfs ctime() rendering (TZ=UTC) to ISO 8601, or None."""
    try:
        t = datetime.datetime.strptime(s.strip(), "%a %b %d %H:%M:%S %Y").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None
    return t.strftime("%Y-%m-%dT%H:%M:%S.000000000Z")


def iso_ns(ns):
    return fl.iso_time(*divmod(ns, 10 ** 9))


# ---- dumpe2fs --------------------------------------------------------------------------------------------------------------------

def header_value(label, raw):
    how, v = SB_LINES.get(label), raw.strip()
    if v in NONE_WORDS:
        return None
    if how == "text":
        return v
    if how == "lower":
        return v.lower().replace(" ", "_")
    if how == "hex":
        return int(v, 16) if re.fullmatch(r"0[xX][0-9a-fA-F]+", v) else int(v) if re.fullmatch(r"-?\d+", v) else v
    if how == "first_int":
        return int(v.split()[0]) if re.match(r"^-?\d+", v) else v
    if how == "kbytes":
        m = re.match(r"^(\d+)([kKMGT])B?$", v.replace(" ", ""))
        return int(m.group(1)) * {"k": 1, "K": 1, "M": 1024, "G": 1024 ** 2, "T": 1024 ** 3}[m.group(2)] if m else v
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    m = re.fullmatch(r"(-?\d+) \(.*\)", v)
    if m:
        return int(m.group(1))
    if re.fullmatch(r"0[xX][0-9a-fA-F]+", v):
        return int(v, 16)
    return render_time(v) or v


def parse_header(lines, vol):
    for line in lines:
        m = re.match(r"^([A-Za-z][^:]*?):\s*(.*)$", line)
        if not m or line.startswith("dumpe2fs "):
            continue
        label, raw = m.group(1).strip(), m.group(2)
        if label in WORD_FAMILIES:
            for w in raw.split():
                if w != "(none)":
                    vol[WORD_FAMILIES[label] + w] = True
                    if label == "Journal features" and w in JSB_FEATURE_NAMES:
                        vol[WORD_FAMILIES[label] + JSB_FEATURE_NAMES[w]] = True
        elif label == "Filesystem state":
            s = raw.strip()
            vol["ext4:sb.state.not_clean" if s.startswith("not clean") else "ext4:sb.state.clean"] = True
            if "with errors" in s:
                vol["ext4:sb.state.errors"] = True
        else:
            vol[("ext4:jsb." if label in JSB else "ext4:sb.") + snake(label)] = header_value(label, raw)


def parse_groups(lines):
    groups, g = [], None
    for line in lines:
        m = re.match(r"^Group (\d+): \(Blocks (\d+)-(\d+)\)(?: csum 0x([0-9a-f]+))?(?: \[(.*)\])?", line)
        if m:
            g = {"group": int(m.group(1)), "blocks": [int(m.group(2)), int(m.group(3))],
                 "csum": int(m.group(4), 16) if m.group(4) else None,
                 "flags": [x.strip().lower() for x in (m.group(5) or "").split(",") if x.strip()], "other": []}
            groups.append(g)
            continue
        if g is None or not line.strip():
            continue
        s = line.strip()
        # meta_bg prints a group's one descriptor block on the superblock's line as `Group descriptor at N` (singular)
        if m := re.match(r"^(Primary|Backup) superblock at (\d+)(?:, Group descriptors? at ([\d-]+))?", s):
            g["superblock"] = {"kind": m.group(1).lower(), "block": int(m.group(2))}
            if m.group(3):
                g["gdt"] = ranges(m.group(3))[0]
        elif m := re.match(r"^Group descriptors? at ([\d-]+)", s):
            g["gdt"] = ranges(m.group(1))[0]
        elif m := re.match(r"^Reserved GDT blocks at ([\d-]+)", s):
            g["reserved_gdt"] = ranges(m.group(1))[0]
        elif m := re.match(r"^(Block|Inode) bitmap at (\d+) \(([^)]*)\)(?:, csum 0x([0-9a-f]+))?", s):
            k = m.group(1).lower() + "_bitmap"
            g[k], g[k + "_rel"] = int(m.group(2)), m.group(3)
            g[k + "_csum"] = int(m.group(4), 16) if m.group(4) else None
        elif m := re.match(r"^Inode table at ([\d-]+) \(([^)]*)\)", s):
            g["inode_table"], g["inode_table_rel"] = ranges(m.group(1))[0], m.group(2)
        elif m := re.match(r"^(\d+) free (?:blocks|clusters), (\d+) free inodes, (\d+) directories(?:, (\d+) unused inodes)?", s):
            g["free_blocks"], g["free_inodes"], g["directories"] = int(m.group(1)), int(m.group(2)), int(m.group(3))
            g["unused_inodes"] = int(m.group(4)) if m.group(4) else None
        elif m := re.match(r"^Free (blocks|inodes): ?(.*)$", s):
            g[f"free_{m.group(1)[:-1]}_ranges"] = ranges(m.group(2))
        else:
            g["other"].append(s)
    for g in groups:
        g["other"] = g["other"] or None
    return groups


def parse_dumpe2fs(text, vol):
    """Fill `vol` from dumpe2fs output; return the group descriptors."""
    lines = re.split(r"\r?\n", text)   # not splitlines: a label may hold U+0085
    i = next((n for n, x in enumerate(lines) if re.match(r"^Group \d+:", x)), len(lines))
    parse_header(lines[:i], vol)
    groups = parse_groups(lines[i:])
    vol["ext4:bg.descriptors"] = groups
    derived_groups(vol, groups)
    return groups


def powers_357(n):
    out = {1}
    for b in (3, 5, 7):
        x = b
        while x < n:
            out.add(x)
            x *= b
    return {x for x in out if x < n}


def derived_groups(vol, groups):
    """The computed group facts: flags, backups, reserved GDT and meta_bg descriptor counts, the backup layout, the short last
    group, the inode bitmap's tail padding, and whether the superblock's free counts are the groups' sums."""
    n = len(groups)
    vol["ext4:vol.groups"] = n
    for g in groups:
        for f in g["flags"]:
            vol["ext4:bg.flag." + f] = True
    backups = {g["group"] for g in groups if g.get("superblock", {}).get("kind") == "backup"}
    if backups:
        vol["ext4:bg.backup_sb"] = len(backups)
    if any("reserved_gdt" in g for g in groups):
        vol["ext4:bg.reserved_gdt"] = sum("reserved_gdt" in g for g in groups)
    if "ext4:sb.feature.meta_bg" in vol and any(g["group"] > 0 and "gdt" in g for g in groups):
        vol["ext4:bg.meta_bg_desc"] = sum(g["group"] > 0 and "gdt" in g for g in groups)
    if n > 1:
        vol["ext4:vol.backup_layout"] = ("all" if backups == set(range(1, n)) else "sparse" if backups == powers_357(n)
                                         else "sparse2" if len(backups) <= 2 else "other")
    count, first, bpg = (vol.get("ext4:sb." + k) for k in ("block_count", "first_block", "blocks_per_group"))
    if all(isinstance(x, int) for x in (count, first, bpg)) and bpg and (count - first) % bpg:
        vol["ext4:vol.last_group_short"] = True
    ipg, bs = vol.get("ext4:sb.inodes_per_group"), vol.get("ext4:sb.block_size")
    if isinstance(ipg, int) and isinstance(bs, int) and ipg < 8 * bs:
        vol["ext4:vol.ibitmap_tail"] = True
    if groups and all("free_blocks" in g for g in groups):
        fb, fi = sum(g["free_blocks"] for g in groups), sum(g["free_inodes"] for g in groups)
        if fb == vol.get("ext4:sb.free_blocks") and fi == vol.get("ext4:sb.free_inodes"):
            vol["ext4:vol.free_counts_match"] = True


def raw_superblock(img, vol):
    """The superblock fields dumpe2fs leaves out in some states, from the bytes."""
    try:
        with open(img, "rb") as f:
            f.seek(1024)
            sb = f.read(1024)
    except OSError:
        return
    if len(sb) < 1024 or sb[56:58] != b"\x53\xef":
        return
    vol["ext4:sb.raw_log_groups_per_flex"] = sb[372]
    name = sb[120:136].split(b"\0")[0]
    if name.decode("utf-8", "replace").encode("utf-8") != name:   # dumpe2fs' text cannot show it exactly
        vol["ext4:sb.raw_volume_name"] = name.hex()
    vol["ext4:sb.raw_journal_inum"] = int.from_bytes(sb[224:228], "little")
    if int.from_bytes(sb[58:60], "little") & 0x4:   # s_state EXT4_ORPHAN_FS: dumpe2fs prints the clean and error bits only
        vol["ext4:sb.raw_state_orphan_fs"] = True
    if not any(sb[268:268 + 17 * 4]):
        vol["ext4:sb.raw_jnl_blocks_zero"] = True
    desc_size = int.from_bytes(sb[254:256], "little")
    if desc_size and not int.from_bytes(sb[96:100], "little") & 0x80:   # INCOMPAT_64BIT clear: dumpe2fs prints no descriptor size
        vol["ext4:sb.raw_desc_size"] = desc_size
    encoding = int.from_bytes(sb[636:638], "little")
    if encoding and not int.from_bytes(sb[96:100], "little") & 0x20000:   # INCOMPAT_CASEFOLD clear
        vol["ext4:sb.raw_encoding"] = encoding
    if "ext4:sb.reserved_gdt_blocks" not in vol:   # dumpe2fs prints the line only when s_reserved_gdt_blocks is not 0
        vol["ext4:sb.reserved_gdt_blocks"] = int.from_bytes(sb[206:208], "little")
    if "ext4:sb.directory_hash_seed" not in vol and not any(sb[236:252]):   # s_hash_seed all zero: dumpe2fs prints no line
        vol["ext4:sb.directory_hash_seed"] = "00000000-0000-0000-0000-000000000000"
    encoding_flags = int.from_bytes(sb[638:640], "little")
    if encoding_flags and int.from_bytes(sb[96:100], "little") & 0x20000:   # casefold set: dumpe2fs 1.47.4 prints no flags
        vol["ext4:sb.encoding_flags"] = encoding_flags
    raw_group_flags(img, sb, vol)


BG_FLAGS = ((0x1, "inode_uninit"), (0x2, "block_uninit"), (0x4, "itable_zeroed"))   # ext4.h EXT4_BG_*, as dumpe2fs names them


def raw_group_flags(img, sb, vol):
    """bg_flags from the descriptor bytes when the volume has no group checksums: dumpe2fs prints a group's flags only with
    uninit_bg or metadata_csum (misc/dumpe2fs.c print_bg_opts), yet mke2fs still writes ITABLE_ZEROED. The descriptors follow the
    superblock's block (s_first_data_block + 1); with meta_bg they are elsewhere and are not read."""
    ro_compat, incompat = int.from_bytes(sb[100:104], "little"), int.from_bytes(sb[96:100], "little")
    if ro_compat & (0x10 | 0x400) or incompat & 0x10:   # GDT_CSUM, METADATA_CSUM; META_BG
        return
    bs = 1024 << int.from_bytes(sb[24:28], "little")
    first, bpg = int.from_bytes(sb[20:24], "little"), int.from_bytes(sb[32:36], "little")
    count = int.from_bytes(sb[4:8], "little") | ((int.from_bytes(sb[336:340], "little") << 32) if incompat & 0x80 else 0)
    dsize = int.from_bytes(sb[254:256], "little") if incompat & 0x80 else 32
    if not bpg or bs > 65536 or dsize < 32:
        return
    groups = (count - first + bpg - 1) // bpg
    try:
        with open(img, "rb") as f:
            f.seek((first + 1) * bs)
            table = f.read(groups * dsize)
    except OSError:
        return
    for g in range(len(table) // dsize):
        word = int.from_bytes(table[g * dsize + 18:g * dsize + 20], "little")
        for bit, name in BG_FLAGS:
            if word & bit:
                vol["ext4:bg.flag." + name] = True


# ---- debugfs -----------------------------------------------------------------------------------------------------------------------

MAP_TOKEN = re.compile(rb"\((IND|DIND|TIND)\):(\d+)")
READ_CHUNK = 1 << 20


class MapChain:
    """The map blocks along the chain of one `stat` BLOCKS listing, which debugfs prints parent first (block_iterate_ind: the
    indirect block, then what it maps; i_block[12] IND, then the i_block[13] DIND tree, then the i_block[14] TIND tree). A map
    block that is already one of its own ancestors repeats: debugfs would walk that loop without end (a self-referencing
    triple-indirect table maps 2^30 blocks, EXT4-INV-BLOCKMAP-003)."""
    def __init__(self):
        self.tind = self.dind = None

    def see(self, level, block):
        """A `repeats` marker {level, block, chain} when `block` (a map block at `level`) repeats an ancestor, else None."""
        if level == "TIND":
            self.tind, self.dind = block, None
            return None
        chain = [b for b in ((self.tind,) if level == "DIND" else (self.tind, self.dind)) if b is not None]
        if level == "DIND":
            self.dind = block
        if block in chain:
            return {"level": level.lower(), "block": block, "chain": chain}
        return None


def debugfs_text(img, cmds, env, cwd=None):
    """Run debugfs -f on a command list, reading its output as it comes: (stdout bytes, stderr bytes, exit code, {command index:
    repeats marker}). A `stat` whose block map repeats a map block along its chain (MapChain) is cut at that token: debugfs is
    stopped, the listing ends with the repeated token, and debugfs runs again from the next command. Nothing waits for the whole
    output of a loop."""
    outs, errs, repeats, start, rc = [], [], {}, 0, 0
    while start < len(cmds):
        with tempfile.NamedTemporaryFile("w", suffix=".cmds", delete=False, encoding="utf-8") as f:
            f.write("".join(c + "\n" for c in cmds[start:]))
            name = f.name
        err = tempfile.TemporaryFile()
        try:
            p = subprocess.Popen(["debugfs", "-f", name, str(img)], env=env, cwd=cwd, stdout=subprocess.PIPE, stderr=err)
            cut = scan_debugfs(p.stdout, outs, start, repeats)
            if cut is not None:
                p.kill()
            p.stdout.close()
            rc = p.wait()
            err.seek(0)
            errs.append(err.read())
        finally:
            err.close()
            os.unlink(name)
        if cut is None:
            break
        rc = 0   # killed on purpose; the rest runs anew
        start = cut + 1
    return b"".join(outs), b"".join(errs), rc, repeats


def scan_debugfs(stream, outs, start, repeats):
    """Copy debugfs's stdout into `outs` line by line, following each BLOCKS listing's map chain; at a repeat, record the marker
    under the command's index (counting from `start`), keep the listing up to the repeated token and return that index. None
    when the output ended."""
    idx, buf, in_blocks, chain, pos = start - 1, b"", False, None, 0
    while True:
        chunk = stream.read(READ_CHUNK)
        if not chunk:
            if buf:
                outs.append(buf)
            return None
        buf += chunk
        while True:
            nl = buf.find(b"\n")
            if in_blocks:   # the token line may be gigabytes: scan its complete tokens as they arrive
                end = nl if nl >= 0 else len(buf)
                for m in MAP_TOKEN.finditer(buf, pos, end):
                    if nl < 0 and m.end() == end:
                        break   # the number may go on in the next chunk
                    hit = chain.see(m.group(1).decode(), int(m.group(2)))
                    if hit:
                        repeats[idx] = hit
                        outs.append(buf[:m.end()] + b"\n")
                        return idx
                    pos = m.end()
                if nl < 0:
                    if len(buf) > READ_CHUNK and pos:   # keep memory flat: what is scanned goes out now
                        outs.append(buf[:pos])
                        buf, pos = buf[pos:], 0
                    break
            if nl < 0:
                break
            line, buf, pos = buf[:nl + 1], buf[nl + 1:], 0
            outs.append(line)
            if line.startswith(b"debugfs: "):
                idx += 1
            in_blocks = line.rstrip(b"\n") == b"BLOCKS:"
            if in_blocks:
                chain = MapChain()


def debugfs(img, cmds, env, repeats=None):
    """Run debugfs -f on a command list; return {command: [output lines]}. `repeats` (a dict) receives {command: marker} for each
    `stat` cut at a repeating map block (debugfs_text)."""
    stdout, _, _, cut = debugfs_text(img, cmds, env)
    if repeats is not None:
        repeats.update({cmds[i]: m for i, m in cut.items()})
    out, cur = {}, None
    # "\n" only: str.splitlines also splits at \v, \f, \r and \x1c-\x1e, bytes a raw (encrypted) name printed by ls can hold
    for raw in stdout.decode("utf-8", "surrogateescape").split("\n"):
        if raw.startswith("debugfs: "):
            cur = raw[len("debugfs: "):]
            out[cur] = []
        elif cur is not None:
            out[cur].append(raw)
    return out


def flag_names(v):
    names = [n for bit, n in INODE_FLAGS if v & bit]
    rest = v & ~sum(bit for bit, _ in INODE_FLAGS)
    return names + [f"unknown_0x{1 << i:x}" for i in range(32) if rest & (1 << i)]


def decode_time(base, extra):
    """Seconds since the epoch (linux fs/ext4/ext4.h ext4_decode_extra_time): the signed 32-bit base plus the epoch bits << 32."""
    sec = base - (1 << 32) if base & 0x80000000 else base
    return sec + ((extra & 3) << 32 if extra is not None else 0)


STAT_LINES = [
    (r"^Generation: (\d+)\s+Version: 0x([0-9a-f]+)(?::([0-9a-f]+))?",
     lambda m: {"generation": int(m.group(1)),
                "version": (int(m.group(2), 16) << 32 | int(m.group(3), 16)) if m.group(3) else int(m.group(2), 16)}),
    # debugfs prints the ids with %d (debugfs.c internal_dump_inode): an id of 2^31 or more shows negative (4294967295 as -1)
    (r"^User:\s+(-?\d+)\s+Group:\s+(-?\d+)(?:\s+Project:\s+(-?\d+))?\s+Size: (\d+)",
     lambda m: {"uid": int(m.group(1)) & 0xFFFFFFFF, "gid": int(m.group(2)) & 0xFFFFFFFF, "size": int(m.group(4)),
                **({"projid": int(m.group(3)) & 0xFFFFFFFF} if m.group(3) else {})}),
    (r"^File ACL: (\d+)", lambda m: {"file_acl": int(m.group(1))}),
    (r"^Links: (\d+)\s+Blockcount: (\d+)", lambda m: {"links": int(m.group(1)), "blockcount": int(m.group(2))}),
    (r"^Fragment:\s+Address: (\d+)\s+Number: (\d+)\s+Size: (\d+)",
     lambda m: {"fragment_address": int(m.group(1)), "fragment_number": int(m.group(2)), "fragment_size": int(m.group(3))}),
    (r"^Size of extra inode fields: (\d+)", lambda m: {"extra_isize": int(m.group(1))}),
    (r"^Inode checksum: 0x([0-9a-f]+)", lambda m: {"checksum": int(m.group(1), 16)}),
    (r"^Size of inline data: (\d+)", lambda m: {"inline_size": int(m.group(1))}),
]


def parse_stat(lines, bs):
    """(facts of one `debugfs stat` output, the times whose rendering contradicts the raw field), or (None, []) without an Inode
    line."""
    text = "\n".join(lines)
    m = re.search(r"^Inode: (\d+)\s+Type: (.+?)\s+Mode:\s+(\d+)\s+Flags: 0x([0-9a-f]+)", text, re.M)
    if not m:
        return None, []
    f = {"number": int(m.group(1)), "type": TYPES.get(m.group(2).strip(), "other"), "mode": int(m.group(3), 8)}
    o = {"ext4:inode.flag." + n: True for n in flag_names(int(m.group(4), 16))}
    selfinc, unparsed, i = [], [], 0
    while i < len(lines):
        line = lines[i]
        if i == 0 or line.startswith("debugfs ") or line.startswith("TOTAL: ") or not line.strip() or line.startswith("Inode: "):
            pass
        elif line.startswith("Extended attributes:"):
            xa = {}
            while i + 1 < len(lines) and lines[i + 1].startswith("  "):
                i += 1
                mm = re.match(r"^  (.+?) \((\d+)\)(?: = (.*))?$", lines[i])
                if mm:
                    xa[mm.group(1)] = {"bytes": int(mm.group(2)), "shown": mm.group(3)}
                else:
                    unparsed.append(lines[i])
            f["xattrs"] = xa
        elif line in ("EXTENTS:", "BLOCKS:"):
            f["map_kind"] = line[:-1].lower()
            toks = []
            while i + 1 < len(lines) and lines[i + 1].strip() and not re.match(r"^[A-Z][A-Za-z ]+:", lines[i + 1]):
                i += 1
                toks += [t.strip() for t in lines[i].split(",") if t.strip()]
            f["map"] = toks
        elif mt := re.match(r"^\s*(ctime|atime|mtime|crtime|dtime): 0x([0-9a-f]+)(?::([0-9a-f]+))? -- (.*)$", line):
            t, base = mt.group(1), int(mt.group(2), 16)
            extra = int(mt.group(3), 16) if mt.group(3) else None
            f[t] = decode_time(base, extra)
            if extra is not None:
                f[t + "_extra"] = extra
            shown = render_time(mt.group(4))
            if shown and shown[:19] != iso_ns(f[t] * 10 ** 9)[:19]:
                selfinc.append({"fact": t, "raw": f"0x{base:08x}" + (f":{extra:08x}" if extra is not None else ""),
                                "rendered": mt.group(4).strip(), "decoded": iso_ns(f[t] * 10 ** 9 + ((extra or 0) >> 2)),
                                "cause": SELF_INCONSISTENT_CAUSE})
        elif mf := re.match(r'^Fast link dest: "(.*)"$', line):
            raw = mf.group(1).encode("utf-8", "surrogateescape")
            f["fast_link_dest"] = raw.decode("utf-8", "replace")
            if f["fast_link_dest"].encode("utf-8") != raw:
                f["fast_link_dest_raw"] = raw.hex()
        elif md := re.match(r"^(\(New-style\) )?Device major/minor number: (\d+):(\d+)", line):   # decimal, then `(hex ..:..)`
            f["device_major"], f["device_minor"] = int(md.group(2)), int(md.group(3))
            f["device_encoding"] = "new" if md.group(1) or f["device_major"] > 255 or f["device_minor"] > 255 else "old"
        else:
            for pat, fn in STAT_LINES:
                mm = re.match(pat, line)
                if mm:
                    f.update(fn(mm))
                    break
            else:
                unparsed.append(line)
        i += 1
    if unparsed:
        f["unparsed"] = unparsed
    o.update({"ext4:inode." + k: v for k, v in f.items()})
    derived_inode(o, f, bs)
    return o, selfinc


def derived_inode(o, f, bs):
    """The computed facts of one inode from its read fields."""
    for bit, name in ((0o4000, "setuid"), (0o2000, "setgid"), (0o1000, "sticky")):
        if f["mode"] & bit:
            o["ext4:inode." + name] = True
    for t in TIMES:
        extra = f.get(t + "_extra")
        if extra is not None:
            o["ext4:inode.times.extra"] = True
            if extra & 3:
                o["ext4:inode.times.epoch_bits"] = True
            if extra >> 2:
                o["ext4:inode.times.nsec"] = True
        if t != "dtime" and t in f:
            if f[t] < 0:
                o["ext4:inode.times.pre1970"] = True
            if f[t] > 0x7FFFFFFF:
                o["ext4:inode.times.post2038"] = True
    xattrs = f.get("xattrs") or {}
    if not xattrs and f.get("file_acl"):
        o["ext4:xattr.count"] = 0   # an xattr block kept with no attribute left in it (EXT4-XATTR-029)
    if xattrs:
        o["ext4:xattr.count"] = len(xattrs)
        o["ext4:xattr.max_value"] = max(v["bytes"] for v in xattrs.values())
        o["ext4:xattr.name_len_max"] = max(len(n) for n in xattrs)
        for name, v in xattrs.items():
            o["ext4:xattr.ns." + (name if name.startswith("system.") or "." not in name else name.split(".", 1)[0])] = True
            if name.startswith("system.posix_acl_") and v["shown"]:
                acl(o, name[len("system.posix_acl_"):], v["shown"])
    inline = "ext4:inode.flag.inline_data" in o
    if f.get("map_kind") == "blocks" and not inline:
        tokens = f.get("map") or []
        for tag in ("IND", "DIND", "TIND"):
            if any(t.startswith(f"({tag})") for t in tokens):
                o["ext4:blockmap." + tag.lower()] = True
        covered = 0
        for t in tokens:
            mm = re.match(r"^\((\d+)(?:-(\d+))?\):", t)
            if mm:
                covered += int(mm.group(2) or mm.group(1)) - int(mm.group(1)) + 1
        if f.get("size") and bs and covered * bs < f["size"] and f["type"] in ("file", "dir"):
            o["ext4:blockmap.hole"] = True
    if f["type"] == "symlink":
        o["ext4:symlink.kind"] = "inline" if inline else "fast" if "fast_link_dest" in f else "slow"
        if o["ext4:symlink.kind"] == "fast":
            o["ext4:symlink.target_len"] = len(f["fast_link_dest_raw"]) // 2 if "fast_link_dest_raw" in f else len(f["fast_link_dest"].encode("utf-8"))


def acl(o, kind, value):
    """Decode the ext4 ACL bytes debugfs prints (`01 00 00 00 01 00 07 00 ...`)."""
    try:
        b = bytes(int(x, 16) for x in value.split())
    except ValueError:
        return
    o["ext4:acl." + kind] = True
    pos, n = 4, 0
    while pos + 4 <= len(b):
        tag = int.from_bytes(b[pos:pos + 2], "little")
        if tag in ACL_LONG:
            o["ext4:acl." + ACL_LONG[tag]] = True
            pos += 8
        elif tag in ACL_SHORT:
            o["ext4:acl." + ACL_SHORT[tag]] = True
            pos += 4
        else:
            o["ext4:acl.unknown_tag"] = True
            break
        n += 1
    o["ext4:acl.entries"] = max(o.get("ext4:acl.entries", 0), n)


def posix_acl(o, kind, lines):
    """`ea_get -x` of an ACL: debugfs converts it to the POSIX xattr form (version 2, 8-byte entries); used when `stat` printed
    no value (a large value)."""
    m = re.search(r"\(\d+\) = ((?:[0-9a-f]{2} ?)+)", " ".join(lines))
    if not m:
        return
    b = bytes(int(x, 16) for x in m.group(1).split())
    o["ext4:acl." + kind] = True
    n = 0
    for pos in range(4, len(b) - 7, 8):
        tag = int.from_bytes(b[pos:pos + 2], "little")
        o["ext4:acl." + (ACL_LONG.get(tag) or ACL_SHORT.get(tag) or "unknown_tag")] = True
        n += 1
    o["ext4:acl.entries"] = max(o.get("ext4:acl.entries", 0), n)


EX_RE = re.compile(r"^\s*(\d+)/\s*(\d+)\s+(\d+)/\s*(\d+)\s+(\d+)\s*-\s*(\d+)\s+(\d+)(?:\s*-\s*(\d+))?\s+(\d+)\s*(.*)$")


def parse_ex(lines, o, bs):
    """`ex` output: the tree, its depth, and the leaves' shape."""
    rows = []
    for line in lines:
        m = EX_RE.match(line)
        if m:
            rows.append({"level": int(m.group(1)), "depth": int(m.group(2)), "entry": int(m.group(3)), "entries": int(m.group(4)),
                         "logical": [int(m.group(5)), int(m.group(6))],
                         "physical": [int(m.group(7)), int(m.group(8)) if m.group(8) else None], "length": int(m.group(9)),
                         "flags": [w.lower() for w in m.group(10).split()]})
    o["ext4:extent.tree"] = rows
    o["ext4:extent.depth"] = rows[0]["depth"] if rows else 0
    leaves = [(r["logical"][0], r["logical"][1], r["flags"]) for r in rows if r["level"] == r["depth"]]
    o["ext4:extent.leaves"] = len(leaves)
    if any("uninit" in fl for _, _, fl in leaves):
        o["ext4:extent.unwritten"] = True
    size_blocks = (o.get("ext4:inode.size", 0) + bs - 1) // bs if bs else 0
    if leaves and bs:
        if max(b for _, b, _ in leaves) + 1 > size_blocks:
            o["ext4:extent.beyond_eof"] = True
        prev = -1
        for a, b, _ in sorted(leaves):
            if a > prev + 1 and prev + 1 < size_blocks:  # a gap past EOF (verity metadata, preallocation) is no hole
                o["ext4:extent.hole"] = True
            prev = max(prev, b)
        if prev + 1 < size_blocks:
            o["ext4:extent.hole"] = True
    elif bs and o.get("ext4:inode.size", 0) > 0 and o.get("ext4:inode.type") == "file" \
            and "ext4:inode.flag.inline_data" not in o:
        o["ext4:extent.hole"] = True


def parse_idump(lines, o):
    if any(re.match(r"^offset = \d+", x) for x in lines):
        o["ext4:xattr.ibody"] = True
    if any(re.search(r"value_inum = [1-9]", x) for x in lines):
        o["ext4:xattr.ea_inode"] = True


def parse_block(lines, o):
    if not any(x.startswith("magic = ") for x in lines):
        return
    o["ext4:xattr.block"] = True
    for x in lines:
        m = re.match(r"^refcount = (\d+)", x)
        if m and int(m.group(1)) > 1:
            o["ext4:xattr.shared"] = True
        if re.search(r"value_inum = [1-9]", x):
            o["ext4:xattr.ea_inode"] = True


def hexdump_bytes(lines):
    """The bytes of a debugfs `block_dump` (`0000  c03b 3998 ...  text`; a `*` line repeats the line before it up to the next
    offset)."""
    out, prev, pending = bytearray(), b"", False
    for x in lines:
        if x.strip() == "*":
            pending = True
            continue
        m = re.match(r"^([0-9a-f]{4,})\s{2}((?:[0-9a-f]{2,4} ?)+)", x)
        if not m:
            continue
        off = int(m.group(1), 8)   # debugfs do_byte_hexdump prints the offset in octal ("%04o")
        if pending and prev:
            while len(out) < off:
                out += prev
            pending = False
        del out[off:]
        prev = bytes.fromhex(m.group(2).replace(" ", ""))
        out += prev
    return bytes(out)


def parse_ls(lines):
    """`ls -p`: [(ino, name)] without . and ..; a name holding a newline byte (an encrypted name's raw bytes) continues on the
    next output lines, which are joined back until the next entry's `/ino/mode/uid/gid/` start."""
    start = re.compile(r"^/\d+/\d+/\d+/\d+/")
    lines, entries = list(lines), []
    while lines and not lines[-1]:
        lines.pop()
    for x in lines:
        if entries and not start.match(x):
            entries[-1] += "\n" + x
        else:
            entries.append(x)
    out = []
    for x in entries:
        m = re.match(r"^/(\d+)/(\d+)/(\d+)/(\d+)/(.*)/(\d*)/$", x, re.S)
        if m and m.group(5) not in (".", "..") and int(m.group(1)) != 0:   # inode 0: a free slot (an empty inline dir has one)
            out.append((int(m.group(1)), m.group(5)))
    return out


def dirent_name_lengths(block, bs):
    """The name_len byte of every live entry (inode not 0, not . or ..) of one linear directory block, in order. An htree
    root or node block and the checksum tail are entries with inode 0, so they are skipped; rec_len 0 or 65535 is the whole
    64 KiB block (ext4_rec_len_from_disk)."""
    out, pos = [], 0
    while pos + 8 <= len(block):
        ino = int.from_bytes(block[pos:pos + 4], "little")
        rec = int.from_bytes(block[pos + 4:pos + 6], "little")
        if rec in (0, 65535) and bs >= 65536:
            rec = bs
        n = block[pos + 6]
        if rec < 8 or pos + rec > len(block):
            break
        if ino and block[pos + 8:pos + 8 + n] not in (b".", b".."):
            out.append(long_name_length(block, pos, rec, n))
        pos += rec
    return out


def long_name_length(block, pos, rec, n):
    """The length of the name of the entry at `pos`: name_len holds the length modulo 256 for a name of 256 bytes or more
    (EXT4-DIR-018), so the bytes after the n-byte name are the rest of it, ended by the zero padding or the entry end; that
    longer length is taken only when the excess is a multiple of 256, else n."""
    name = block[pos + 8:pos + rec]
    z = name.find(b"\0", n)
    length = len(name) if z < 0 else z
    return length if length > n and (length - n) % 256 == 0 else n


def raw_name_lengths(img, o, bs):
    """An encrypted directory's name lengths from its entries' bytes: debugfs `ls -p` prints a name with %.*s, which stops at a
    NUL byte of the ciphertext, so a ciphertext name holding a zero byte reads short there. Extent-mapped directories only (the
    leaves of ext4:extent.tree); None when there is nothing to read."""
    leaves = [r for r in o.get("ext4:extent.tree") or [] if r["level"] == r["depth"] and "uninit" not in r["flags"]]
    if not leaves or not bs:
        return None
    lens = []
    try:
        with open(img, "rb") as f:
            for r in leaves:
                for blk in range(r["physical"][0], r["physical"][0] + r["length"]):
                    f.seek(blk * bs)
                    lens += dirent_name_lengths(f.read(bs), bs)
    except OSError:
        return None
    return lens or None


def names(o, entries, raw_lens=None):
    o["ext4:dir.entries"] = len(entries)
    if not entries:
        return
    lens = [len(n.encode("utf-8", "surrogateescape")) for _, n in entries]
    if raw_lens and len(raw_lens) == len(entries):   # the entries' own lengths (an encrypted or a long name)
        lens = raw_lens
    o["ext4:dir.name_len_max"] = max(lens)
    o["ext4:dir.name_len_min"] = min(lens)
    for _, n in entries:
        if n.startswith(".") and n not in (".", ".."):
            o["ext4:dir.name.dotlike"] = True
        if any(0xDC80 <= ord(ch) <= 0xDCFF for ch in n):
            o["ext4:dir.name.invalid_utf8"] = True
        elif any(ord(ch) > 127 for ch in n):
            o["ext4:dir.name.non_ascii"] = True
        if any(ord(ch) < 32 for ch in n):
            o["ext4:dir.name.control_char"] = True
    folded = {}
    for _, n in entries:
        folded.setdefault(n.casefold(), set()).add(n)
    if any(len(v) > 1 for v in folded.values()):
        o["ext4:dir.name.case_variants"] = True


def parse_htree(lines, o):
    if not any("Root node dump" in x for x in lines):
        return
    o["ext4:dir.htree"] = True
    for x in lines:
        m = re.search(r"Indirect levels: (\d+)", x)
        if m:
            o["ext4:dir.htree_levels"] = int(m.group(1))
        m = re.search(r"Hash Version: (\d+)", x)
        if m:
            o["ext4:dir.htree_hash"] = int(m.group(1))


LOGDUMP_CAP = 64 << 20   # bytes of `debugfs logdump`; a log whose every block is a revoke block has no end (EXT4-INV-JOURNAL-036)


def logdump(img, env, argv=None, cap=LOGDUMP_CAP):
    """The lines of `debugfs -R logdump`, or None when it says more than `cap` bytes: debugfs, like jbd2, walks a log until a
    block is not the expected one, so it is stopped and the volume gets no journal counts."""
    p = subprocess.Popen(argv or ["debugfs", "-R", "logdump", str(img)], env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    with p:
        out = p.stdout.read(cap + 1)
        if len(out) > cap:
            p.kill()
            return None
    return out.decode("utf-8", "replace").splitlines()


def parse_logdump(lines, vol):
    text = "\n".join(lines)
    vol["ext4:journal.descriptors"] = len(re.findall(r"descriptor block", text))
    vol["ext4:journal.revokes"] = len(re.findall(r"[Rr]evoke table", text))
    vol["ext4:journal.commits"] = len(re.findall(r"commit block", text))
    vol["ext4:journal.fc_blocks"] = len(re.findall(r"[Ff]ast commit", text))


# ---- the walk ----------------------------------------------------------------------------------------------------------------------

def facts(img):
    """{"volume": {...}, "objects": [{..., "path"}], "errors": [...], "self_inconsistent": [...]} for an ext4 image.
    `self_inconsistent` lists the times whose debugfs rendering contradicts the raw field ({path, fact, raw, rendered, decoded,
    cause}); it is not a fact, and observe records it in the observation."""
    env = tool_env()
    vol, errors = {}, []
    r = subprocess.run(["dumpe2fs", str(img)], env=env, capture_output=True)
    text = r.stdout.decode("utf-8", "replace")
    if r.returncode != 0 and not re.search(r"^Filesystem magic number:", text, re.M):   # no superblock read (a banner may print)
        vol["ext4:vol.error"] = True
        errors.append("dumpe2fs: " + r.stderr.decode("utf-8", "replace").strip()[-200:])
        return {"volume": vol, "objects": [], "errors": errors, "self_inconsistent": []}
    if r.returncode != 0:
        errors.append("dumpe2fs exit %d" % r.returncode)
    groups = parse_dumpe2fs(text, vol)
    raw_superblock(img, vol)
    if not vol.get("ext4:jsb.journal_start") in (None, 0) or "ext4:sb.feature.needs_recovery" in vol:
        vol["ext4:journal.needs_recovery"] = True
    if "ext4:sb.journal_device" in vol or "ext4:sb.journal_uuid" in vol and "ext4:sb.feature.has_journal" in vol \
            and "ext4:sb.journal_inode" not in vol:
        vol["ext4:journal.external"] = True
    ipg = vol.get("ext4:sb.inodes_per_group") if isinstance(vol.get("ext4:sb.inodes_per_group"), int) else 0
    used = []
    for g in groups:
        first, last = g["group"] * ipg + 1, (g["group"] + 1) * ipg
        free = set()
        for a, b in g.get("free_inode_ranges") or []:
            free.update(range(max(a, first), min(b, last) + 1))
        used += [x for x in range(first, last + 1) if x not in free]
    bs = vol.get("ext4:sb.block_size") if isinstance(vol.get("ext4:sb.block_size"), int) else 0
    repeats = {}
    st = debugfs(img, [f"stat <{i}>" for i in used], env, repeats)
    objs, selfinc = {}, {}
    for i in used:
        o, si = parse_stat(st.get(f"stat <{i}>", []), bs)
        if o is not None and f"stat <{i}>" in repeats:   # the listing stops at the map block that repeats its chain
            o["ext4:blockmap.repeats"] = [repeats[f"stat <{i}>"]]
        # an inode the bitmap marks used whose mode is 0 and links 0 is a free slot (an uninitialised group's table), not an object
        if o is not None and not (o["ext4:inode.type"] == "other" and o["ext4:inode.mode"] & 0o777 == 0
                                  and not o.get("ext4:inode.links") and i >= 11):
            objs[i] = o
            selfinc[i] = si
    if vol.get("ext4:sb.filesystem_os_type") == "Hurd" and "ext4:sb.feature.huge_file" in vol:
        # i_blocks_high is osd2 bytes 0-1, which debugfs stat prints on a Hurd volume as the fragment number (byte 116) and size
        # (byte 117) and leaves out of Blockcount; the driver reads them as the high word whatever the creator OS
        # (ext4_inode_blocks, EXT4-HURD-009)
        for o in objs.values():
            hi = o.get("ext4:inode.fragment_number", 0) | o.get("ext4:inode.fragment_size", 0) << 8
            if hi and isinstance(o.get("ext4:inode.blockcount"), int):
                o["ext4:inode.blockcount"] += hi << 32
    cmds = []
    for i, o in objs.items():
        if "ext4:inode.flag.extents" in o:
            cmds.append(f"ex <{i}>")
        if "ext4:inode.xattrs" in o or "ext4:inode.flag.inline_data" in o:
            cmds.append(f"idump -x <{i}>")
        if o.get("ext4:inode.file_acl"):
            cmds.append(f"block_dump -x {o['ext4:inode.file_acl']}")
        for kind in ("access", "default"):
            if f"ext4:xattr.ns.system.posix_acl_{kind}" in o and f"ext4:acl.{kind}" not in o:
                cmds.append(f"ea_get -x <{i}> system.posix_acl_{kind}")
        if o["ext4:inode.type"] == "dir":
            cmds += [f"ls -p <{i}>", f"htree_dump <{i}>"]
    isz = vol.get("ext4:sb.inode_size") if isinstance(vol.get("ext4:sb.inode_size"), int) else 0
    raw_proj = [i for i, o in objs.items() if "ext4:sb.feature.project" in vol and isz >= 160 and o.get("ext4:inode.extra_isize") == 0]
    cmds += [f"id <{i}>" for i in raw_proj]   # i_projid past an i_extra_isize of 0, which debugfs stat does not print
    if "ext4:sb.feature.mmp" in vol:
        cmds.append("dump_mmp")
    jino = vol.get("ext4:sb.journal_inode")
    if isinstance(jino, int) and jino:
        cmds.append(f"block_dump -f <{jino}> 0")
    out = debugfs(img, cmds, env) if cmds else {}
    jsb = hexdump_bytes(out.get(f"block_dump -f <{jino}> 0", []))
    if len(jsb) >= 0x58 and jsb[:4] == b"\xc0\x3b\x39\x98":   # s_num_fc_blks, __be32 at 0x54 (include/linux/jbd2.h)
        vol["ext4:jsb.raw_num_fc_blks"] = int.from_bytes(jsb[0x54:0x58], "big")
    for i in raw_proj:
        raw = hexdump_bytes(out.get(f"id <{i}>", []))
        if len(raw) >= 160 and int.from_bytes(raw[156:160], "little"):
            objs[i]["ext4:inode.raw_projid"] = int.from_bytes(raw[156:160], "little")
    children = {}
    for i, o in objs.items():
        if "ext4:inode.flag.extents" in o:
            parse_ex(out.get(f"ex <{i}>", []), o, bs)
        if f"idump -x <{i}>" in out:
            parse_idump(out[f"idump -x <{i}>"], o)
        for kind in ("access", "default"):
            if f"ea_get -x <{i}> system.posix_acl_{kind}" in out:
                posix_acl(o, kind, out[f"ea_get -x <{i}> system.posix_acl_{kind}"])
        if o.get("ext4:inode.file_acl"):
            parse_block(out.get(f"block_dump -x {o['ext4:inode.file_acl']}", []), o)
        if o["ext4:inode.type"] == "dir":
            ents = parse_ls(out.get(f"ls -p <{i}>", []))
            children[i] = ents
            # the entries' own name_len bytes (and a name past 255 bytes, long_name_length) for every extent-mapped directory
            # up to 1 MiB: debugfs `ls -p` prints name_len & 0xff bytes and stops at a NUL of a ciphertext name
            names(o, ents, raw_name_lengths(img, o, bs) if o.get("ext4:inode.size", 0) <= 1 << 20 else None)
            parse_htree(out.get(f"htree_dump <{i}>", []), o)
            if bs and o.get("ext4:inode.size"):
                o["ext4:dir.blocks"] = o["ext4:inode.size"] // bs
    if vol.get("ext4:journal.needs_recovery") and "ext4:sb.journal_inode" in vol:
        said = logdump(img, env)
        if said is not None:
            parse_logdump(said, vol)
    if "dump_mmp" in out:
        for x in out["dump_mmp"]:
            k, sep, v = x.partition(":")
            if sep and k.strip():
                v = v.strip()
                vol["ext4:mmp." + snake(k)] = int(v) if re.fullmatch(r"-?\d+", v) else v
    # paths: breadth first from the root; an inode no directory names keeps <ino>
    path = {2: "/"}
    queue = [2]
    while queue:
        d = queue.pop(0)
        for ino, nm in children.get(d, []):
            if ino in path or ino not in objs:
                continue
            # bytes that are not UTF-8 are written as \xNN, so the facts stay valid JSON text
            path[ino] = path[d].rstrip("/") + "/" + nm.encode("utf-8", "surrogateescape").decode("utf-8", "backslashreplace")
            if ino in children:
                queue.append(ino)
    # two names debugfs prints alike (a ciphertext name it cuts at a NUL): the highest number keeps the path, the others are <ino>
    keeps = {p: i for i, p in sorted(path.items())}
    path = {i: p for i, p in path.items() if keeps[p] == i}
    if ipg:
        dirs = {g["group"]: g.get("directories") for g in groups}
        if all(v is not None for v in dirs.values()):
            counted = {}
            for i, o in objs.items():
                if o["ext4:inode.type"] == "dir":
                    counted[(i - 1) // ipg] = counted.get((i - 1) // ipg, 0) + 1
            if all(counted.get(g, 0) == d for g, d in dirs.items()):
                vol["ext4:vol.dir_counts_match"] = True
    first_ino = vol.get("ext4:sb.first_inode") if isinstance(vol.get("ext4:sb.first_inode"), int) else 11
    out_objs, inconsistent = [], []
    for i in sorted(objs):
        o = objs[i]
        if i < first_ino and i != 2:
            o["ext4:inode.special"] = True
        o["path"] = path.get(i, f"<{i}>")
        if o.get("ext4:inode.links") == 0 and o["ext4:inode.type"] != "other" and not o.get("ext4:inode.special"):
            vol["ext4:vol.orphans"] = vol.get("ext4:vol.orphans", 0) + 1
        inconsistent += [dict(x, path=o["path"]) for x in selfinc[i]]
        out_objs.append(o)
    return {"volume": vol, "objects": out_objs, "errors": errors, "self_inconsistent": inconsistent}


def readme_facts(vol):
    """The ext4 part of a readme's generated facts paragraph, from the volume facts."""
    def size(n):
        return f"{n >> 10} KiB" if isinstance(n, int) and n >= 1024 and n % 1024 == 0 else f"{n} bytes"
    bs, cs, isz = (vol.get("ext4:sb." + k) for k in ("block_size", "cluster_size", "inode_size"))
    out = "ext4" + (f" with {size(bs)} blocks" if isinstance(bs, int) else "")
    if "ext4:sb.feature.bigalloc" in vol and isinstance(cs, int):
        out += f", {size(cs)} clusters"
    if isinstance(isz, int):
        out += f", {isz}-byte inodes"
    feats = sorted(k[len("ext4:sb.feature."):] for k in vol if k.startswith("ext4:sb.feature."))
    out += "; features " + (", ".join(feats) if feats else "none")
    if "ext4:journal.external" in vol:
        out += "; an external journal"
    elif "ext4:sb.feature.has_journal" in vol:
        n = vol.get("ext4:jsb.total_journal_blocks")
        out += f"; a journal of {n} blocks" if isinstance(n, int) else "; a journal"
    else:
        out += "; no journal"
    return out


def facts_md():
    """catalog/ext4/facts.md, generated from VOCABULARY (tally.py facts-md)."""
    rows = ["# ext4 facts", "",
            "Generated by `tools/corpus/common/tally.py facts-md --fs ext4` from `VOCABULARY` in "
            "`tools/corpus/common/tally_ext4.py`; do not edit by hand.", "",
            "Every fact of an ext4 tally (fixture.md section 8) is `ext4:<structure>.<field>`. The case rules "
            "(`case-rules.tsv`) are expressions over these facts. A name ending in `.` is a family: any name with that prefix. "
            "Scope `volume`: a fact of the volume; `object`: a fact of one inode in use. Source `read`: the dump tools "
            "(dumpe2fs, debugfs) show the value; `computed`: the tally derives it from read values, and it exists because a "
            "rule uses it.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    rows += [f"| `{n}` | {scope} | {src} | {meaning.replace('|', '/')} |" for n, scope, src, meaning in VOCABULARY]
    return "\n".join(rows) + "\n"
