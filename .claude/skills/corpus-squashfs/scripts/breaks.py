#!/usr/bin/env python3
"""The designs of the broken images: for each broken case of catalog/squashfs/cases.jsonl the tree, the writer's options, the edits, and the
reader that leaves the check out. Each tree is made so that the spoiled value leads that reader to other data of the volume, never to
zeros or to the data the unbroken volume shows. `make-designs.py breaks` tries them and writes designs, break-shows.tsv and break-plan.tsv.

A line: case -> dict
  source   the steps that make the tree ($OPS and the allow-listed tools)
  format   the writer's options after `mksquashfs $SRC $IMG` (RAW: metadata and data as they are, so that every field can be named)
  edits    the arguments of $SQFSEDIT $IMG, one list a step; the last (`last`: how many) is the break, those before it put the markers there.
           Or a function of the unbroken volume (Volume) that gives them: the design holds the numbers that come out
  reader   the wrong reader (wrongreaders.py) that leaves the check out; "" when none gives other data: `shows` says why
  word     what the driver says, where that is not one of the record's words
  dump_lost, dump_more   why the dump's parser gives no record of a path that Linux lists, or more names than Linux
  gives    what that reader gives, when it is not other data
  shows    what it gives its user
  check    where the driver stops (file: function)
  note     how the edit differs from the record's, where it does
"""
import struct
import zlib

RAW = ["-noI", "-noD", "-noF", "-noX", "-noId"]
MARK = "4d61726b"                                              # "Mark": what lies behind bytes_used
HIGH = 1 << 32                                                 # what a reader with positions or references of 32 bits loses
PLANT = 3300                                                   # bytes of the attribute that takes planted structures


def data(name, size, at=17):
    """A file of the generator's stream 2, of a name of its own: its lines name the file and the offset"""
    return ["$OPS", "data", f"$SRC/{name}", str(size), f"0=2:{at}:{size}:{name}"]


def planted(*more):
    """The options of a volume whose file p has an attribute with room for a structure that something wrong then leads to"""
    return [*RAW, *more, "-p", "p x user.plant=" + "p" * PLANT]


def files(*names, size=100):
    return [data(n, size + 40 * k) for k, n in enumerate(names)]


def u32(*v):
    return struct.pack(f"<{len(v)}I", *v)


class Volume:
    """The unbroken volume, for edits that hold positions of it"""
    def __init__(self, path):
        import sqfsedit
        self.ed = sqfsedit.Editor(str(path))
        self.img = self.ed.img
        self.used = self.img.sb.bytes_used

    def __call__(self, text):
        return self.ed.value(text, 0)

    def raw(self, pos, n):
        with open(self.ed.path, "rb") as f:
            f.seek(pos)
            return f.read(n)

    def inode(self, path):
        """The bytes of an inode without what follows its fixed part"""
        r = self.ed.place("inode:" + path)
        return r.raw(0, {1: 32, 2: 32, 3: 24}[r.inode_type])

    def room(self):
        """Where the bytes of p's attribute begin"""
        a = self.ed.place("xattr:/p:0")
        return (a.ool_val if a.ool else a.val).byte_pos(4)

    def plant(self, payload, at=0, block=True):
        """(edit, position): the bytes put into p's attribute, as a stored metadata block"""
        b = (struct.pack("<H", 0x8000 | len(payload)) if block else b"") + payload
        assert at + len(b) <= PLANT, len(b)
        return ["bytes", f"raw:{self.room() + at}", b.hex()], self.room() + at

    def behind(self, payload, at=8, block=True):
        """The same behind bytes_used, in what pads the image"""
        b = (struct.pack("<H", 0x8000 | len(payload)) if block else b"") + payload
        assert self.used + at + len(b) <= self.img.size, (self.used, self.img.size)
        return ["bytes", f"raw:{self.used + at}", b.hex()], self.used + at

    def ref(self, path):
        return self("ref:inode:" + path)

    def listing(self, *pairs):
        """A listing of these (name, path of the inode it leads to), whose inodes are in one block"""
        refs = [self.ref(p) for _, p in pairs]
        num = [self.ed.place("inode:" + p).inode_number for _, p in pairs]
        kind = [(self.ed.place("inode:" + p).inode_type - 1) % 7 + 1 for _, p in pairs]
        assert len({r >> 16 for r in refs}) == 1
        out = u32(len(pairs) - 1, refs[0] >> 16, num[0])
        for (name, _), r, n, k in zip(pairs, refs, num, kind):
            out += struct.pack("<HhHH", r & 0xFFFF, n - num[0], k, len(name) - 1) + name.encode()
        return out

    def table(self, name):
        """The first block of a metadata table"""
        pos = self(f"pos:meta:{name}:0")
        return self.raw(pos + 2, struct.unpack("<H", self.raw(pos, 2))[0] & 0x7FFF)


def edits(f):
    """Of a function that yields the edits"""
    return lambda v: [[str(x) for x in e] for e in f(v)]


def wrong_sum(v):
    """The first block of f with 1000 other bytes, packed again, and the checksum of what it held"""
    n = struct.unpack("<I", v.ed.place("inode:/f").raw(32, 4))[0]
    assert not n >> 24, hex(n)
    held = zlib.decompress(v.raw(v("pos:block:/f:0"), n))
    new = zlib.compress(held[:1000] + b"X" * 1000 + held[2000:], 9)[:-4] + struct.pack(">I", zlib.adler32(held))
    assert len(new) <= n, (len(new), n)
    return [["bytes", "block:/f:0", new.hex()], ["set", "inode:/f", f"block_list[0]={len(new)}"]]


FG = [data("f", 100), data("g", 180), data("p", 60), data("q", 220)]


def other_ids(v):
    return u32(*range(7001, 7001 + v.img.sb.no_ids))


def secret(v, n=1):
    """A fragment entry that names the data of the file s"""
    return struct.pack("<QII", v("pos:block:/s:0"), 0x1000000 | 4096, 0) * n


def names(first, count, folder="d"):
    return [["$OPS", "folders", f"$SRC/{folder}"], ["$OPS", "numbered", f"$SRC/{folder}", str(first), str(count), "n{n}-of-the-long-list", "@20+3"]]


OWNED = [["$OPS", "numbered", "$SRC", "0001", "1100", "f{n}", ""], ["$OPS", "owners", "$SRC", "0001", "1100", "f{n}", "1001", "3001"]]
X = ["-p", "f x user.a=first", "-p", "g x user.b=second"]

BREAKS = {
    # ---- data
    "SQUASHFS-GRD-FILE-018": dict(
        source=[data("f", 12288), data("g", 8192)], format=[*RAW, "-b", "4096"], edits=[["set", "inode:/f", "block_list[0]=0x01002000"]],
        reader="block-any-length", shows="takes the 8192 stored bytes of the first block: the second and third block are read 4096 bytes too far, the end from g",
        check="block.c: squashfs_read_data", note="block size 4096, the word says 8192"),
    "SQUASHFS-GRD-FILE-019": dict(
        source=[data("f", 4096), data("g", 4096)], format=[*RAW, "-b", "4096"],
        edits=edits(lambda v: [["grow", 20480, MARK], ["pad", MARK], ["set", "inode:/f", "start_block=16384"]]),
        reader="used-ignored", shows="reads the block that lies behind bytes_used: marks from behind the volume for the file's data",
        check="block.c: squashfs_read_data", note="the block is behind bytes_used and inside the image"),
    "SQUASHFS-GRD-FILE-021": dict(
        source=[data("f", 8192), data("g", 4096)], format=[*RAW, "-b", "4096"], edits=[["set", "inode:/f", "block_list[0]=0x01000200"]],
        reader="short-block-padded", shows="fills the short block up with zeros and reads the second block 3584 bytes too early",
        check="file.c: squashfs_readpage_block", note=""),
    "SQUASHFS-GRD-FILE-022": dict(
        source=[data("a", 300), data("b", 500), data("s", 4096), data("z", 28672),
                ["$OPS", "owners", "$SRC", "0", "1", "a", "1001", "1002"], ["$OPS", "owners", "$SRC", "0", "1", "b", "1003", "1004"],
                ["$OPS", "owners", "$SRC", "0", "1", "s", "1005", "1006"], ["$OPS", "owners", "$SRC", "0", "1", "z", "1007", "1008"]],
        format=[*RAW, "-b", "4096", "-no-exports"],
        edits=edits(lambda v: [["bytes", "id:2", secret(v).hex()], ["set", "inode:/a", "fragment=2"]]),
        reader="carries-on-anywhere", shows="reads on behind the fragment table: four owner numbers are taken for an entry, and a holds the data of s",
        check="fragment.c: squashfs_frag_lookup", note="fragment 2 of 1"),
    "SQUASHFS-GRD-FILE-023": dict(
        source=[data("a", 300), data("b", 4000)], format=[*RAW, "-b", "4096"],
        edits=[["set", "inode:/a", "offset=200"]],
        reader="tail-past-fragment", shows="reads on behind the fragment block: the end of a is the beginning of b",
        check="file.c: squashfs_readpage_fragment", note=""),
    "SQUASHFS-GRD-FILE-025": dict(
        source=[data("f", 5000), ["$OPS", "links", "$SRC/f", "$SRC/f2"], data("g", 300)], format=[*RAW, "-b", "4096", "-always-use-fragments"],
        edits=[["set", "inode:/f", "file_size=0x8000000000000064"]],
        reader="file-size-32", shows="takes the low 32 bits, 100: the file is the beginning of its tail",
        check="inode.c: squashfs_read_inode", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note="the low half is 100, not 0"),
    # ---- folders
    "SQUASHFS-GRD-DIR-018": dict(
        source=[*names(100, 30), *names(200, 280, "e")], format=RAW, word="warn-continue", edits=[["set", "dirhdr:/d:0", "count=256"]],
        reader="run-any-count", shows="reads 257 entries where 30 are: what follows is taken apart as names of d",
        check="dir.c: squashfs_readdir", note=""),
    "SQUASHFS-GRD-DIR-019": dict(
        source=names(100, 30), format=RAW, word="warn-continue", edits=[["set", "dirent:/d/n100-of-the-long-list", "size=256"]],
        reader="name-any-length", shows="gives a name of 257 bytes: its own and the entries behind it, which are lost",
        check="dir.c: squashfs_readdir", dump_more="the dump's parser takes a name of any length", note=""),
    "SQUASHFS-GRD-DIR-020": dict(
        source=[["$OPS", "numbered", "$SRC", "00", "20", "n{n}", "@3000+40"], data("z", 100)], format=[*RAW, "-b", "4096"], edits=[["set", "dirent:/z", "size=255"]],
        reader="walks-the-listing", shows="gives z under a name of 256 bytes, of which 255 are the tables behind the listing",
        check="namei.c: squashfs_lookup", dump_lost="the dump gives the name as its bytes, the view up to the first 0", note=""),
    "SQUASHFS-GRD-DIR-021": dict(
        source=[*names(100, 12), *names(200, 300, "dd"), *names(600, 12, "e")], format=RAW,
        edits=edits(lambda v: [["set", "inode:/d", f"offset={8192 + v.img.lookup('/e').offset}"]]) ,
        reader="offset-carries-on", shows="takes the table for one run of bytes: d has the names of e",
        check="cache.c: squashfs_read_metadata", dump_more="the dump's parser takes the table for one run of bytes and finds names where Linux gives an error", note=""),
    "SQUASHFS-GRD-DIR-022": dict(
        source=files("a", "b", "c"), format=RAW, edits=[["set", "inode:/", "file_size=400"]],
        reader="listing-all-or-none", shows="gives no names at all, where Linux gives those that are there",
        check="dir.c: squashfs_readdir", note=""),
    "SQUASHFS-GRD-DIR-024": dict(
        source=[["$OPS", "folders", "$SRC/d"], ["$OPS", "named", "$SRC/d", "40+9", "-etc", "one", "two"]], format=RAW,
        edits=[["set", "dirent:/d/-etc", "+8:1=0x2f"]],
        reader="name-joined", shows="joins the stored name to the folder as a path of its own: a file /etc in the root",
        check="fs/readdir.c: verify_dirent_name", dump_more="the dump's parser takes a slash in a name for any other byte", note="the name becomes /etc"),
    "SQUASHFS-GRD-DIR-026": dict(
        source=names(100, 20) + names(200, 400, "e"), format=RAW,
        edits=edits(lambda v: [["set", "dirhdr:/d:0", f"start_block={65536 + 8194}"]]),
        reader="references-32", shows="keeps 16 bits of the block: the names of d are files of e",
        check="cache.c: squashfs_read_metadata", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note="65536 is added to the place of the second block, so that no block is there"),
    "SQUASHFS-GRD-DIR-027": dict(
        source=[["$OPS", "numbered", "$SRC", "1000", "900", "n{n}-of-the-long-list", "@20+3"]], format=RAW, edits=[["set", "inode:/", "i_count=+1"]],
        reader="failed-names-left-out", shows="leaves out the 84 names that cannot be opened, and gives no error",
        check="dir.c: get_dir_index_using_name", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note=""),
    # ---- inodes
    "SQUASHFS-GRD-INODE-015": dict(
        source=[data("f", 300), data("z", 32600), ["chown", "-h", "1000:1000", "$SRC/z"]], format=[*RAW, "-b", "4096", "-p", "z x user.marker=seen"],
        edits=edits(lambda v: [["set", "inode:/f", f"uid={v.img.sb.no_ids + 3}"]]),
        reader="carries-on-anywhere", shows="reads on behind the id table: the owner of f is a number made of an attribute's name",
        check="id.c: squashfs_get_id", note="the index is a few above the count, not 65535"),
    "SQUASHFS-CHK-INODE-016": dict(
        source=[["$OPS", "folders", "$SRC/d"], ["$OPS", "numbered", "$SRC", "00", "90", "n{n}", ""], data("x", 3000), data("y", 3100), data("z", 3200)],
        format=[*RAW, "-b", "4096"], edits=[["set", "inode:/d", "inode_type=15"]],
        reader="unknown-is-file", shows="takes the folder d for a file, with a part of another file's data",
        check="inode.c: squashfs_read_inode", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note="the inode is that of a folder, whose fields name a fragment when read as a file's"),
    "SQUASHFS-GRD-INODE-017": dict(
        source=[*names(100, 5), data("f", 100)], format=RAW,
        edits=edits(lambda v: at_root(v, v.behind(v.inode("/d")))),
        reader="used-ignored", shows="reads a root inode from behind the volume: the root has the names of d",
        check="block.c: squashfs_read_data", note="the reference names a block behind bytes_used"),
    "SQUASHFS-GRD-INODE-018": dict(
        source=[["ln", "-s", "-n", "first", "$SRC/a"], ["ln", "-s", "-n", "second", "$SRC/b"], data("f", 100)], format=RAW,
        edits=[["set", "inode:/a", "symlink_size=4096"]],
        reader="short-reads-fine", shows="gives what there is up to the first 0: the target and a byte of the next inode",
        check="symlink.c: squashfs_symlink_read_folio", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note=""),
    # ---- blocks
    "SQUASHFS-GRD-OWNER-009": dict(
        source=[data("f", 100), data("g", 140), ["chown", "-h", "1000:1001", "$SRC/f"]], format=RAW,
        edits=edits(lambda v: (lambda e, at: [e, ["set", "word:id:0", f"word={at}"]])(*v.behind(other_ids(v)))),
        reader="used-ignored", shows="reads the owners from behind the volume",
        check="cache.c: squashfs_read_metadata", note="the header is that of the id table's block, whose place is behind bytes_used"),
    "SQUASHFS-GRD-FRAG-010": dict(
        source=[data("a", 60), data("b", 3000)], format=[*RAW, "-b", "4096"], last=2,
        edits=edits(lambda v: (lambda z: [["bytes", f"raw:{v('old:frag:0.start_block')}", z.hex()], ["set", "frag:0", f"size={0x2000000 | len(z)}"]])(
            zlib.compress(v.raw(v("old:frag:0.start_block"), v("old:frag:0.size") & 0xFFFFFF)))),
        reader="raw-by-high-byte", shows="takes the block for one that is stored as it is: a holds the beginning of the compressed bytes",
        check="squashfs_fs_i.h: squashfs_block_size", note="the block is compressed, so that the bit changes what is read"),
    "SQUASHFS-GRD-FRAG-011": dict(
        source=[data("a", 1000), data("b", 500)], format=RAW,
        edits=[["pad", MARK], ["set", "frag:0", "start_block=pos:meta:id:0"]],
        reader="used-ignored", shows="reads the fragment block that ends behind bytes_used: tables and markers for the files' data",
        check="block.c: squashfs_read_data", note="the block begins inside the volume and ends outside"),
    "SQUASHFS-CHK-COMPRESS-011": dict(
        source=[data("f", 8192), data("g", 8192)], format=["-noI", "-b", "8192", "-no-fragments"], edits=edits(lambda v: wrong_sum(v)), last=2,
        reader="stream-sum-ignored", shows="does not hold the data against the checksum at the end of the stream: 1000 wrong bytes in f",
        check="zlib_wrapper.c: zlib_uncompress", note="the stream is whole and of the right length: only its data and the Adler-32 behind it do not agree"),
    "SQUASHFS-GRD-FRAG-014": dict(
        source=[data("f", 5000), data("g", 4096)], format=[*RAW, "-b", "4096", "-always-use-fragments"], edits=[["set", "sb", "fragment_table_start=0xffffffffffffffff"]],
        reader="sentinel-is-no-fragments", shows="takes the value for `no fragment table`: f lacks its tail",
        check="fragment.c: squashfs_read_fragment_index_table", note="the value that says `no table` in the other fields; the number of fragments stays 1"),
    "SQUASHFS-GRD-FRAG-016": dict(
        source=FG, format=RAW, edits=[["set", "sb", "fragments=400"]],
        reader="fragments-all-read", gives="refuses", shows="reads all 400 entries before it uses one: every file with a fragment fails",
        check="none", note=""),
    "SQUASHFS-GRD-COMPRESS-012": dict(
        source=[data("a", 300), data("b", 3000)], format=[*RAW, "-b", "4096"], last=2,
        edits=edits(lambda v: (lambda z: [["bytes", f"raw:{v('old:frag:0.start_block')}", z.hex()], ["set", "frag:0", f"size={len(z)}"]])(
            zlib.compress(b"This fragment holds more than one block of 4096 bytes. " * 90))),
        reader="block-any-length", shows="takes all that the stream gives: a and b hold what is in it",
        check="zlib_wrapper.c: zlib_uncompress", note="a stream of 4950 bytes in a block of 4096, not a stored size"),
    "SQUASHFS-GRD-META-009": dict(
        source=[["$OPS", "series", "$SRC/pf", "000", "200", "l{n} s 777 0 0 the-target-of-link-{n}-which-is-as-long-as-this"]], format=[*RAW, "-pf", "$SRC/pf", "-e", "pf"],
        edits=[["set", "meta:inode:0", "header=0x9ffe"]],
        reader="raw-blocks-are-full", shows="goes to the block's real end, two bytes on: what lies across the border lacks two bytes",
        check="cache.c: squashfs_read_metadata", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note=""),
    # ---- the superblock and the tables
    "SQUASHFS-GRD-OWNER-010": dict(
        source=[*FG, ["chown", "-h", "1000:1001", "$SRC/f"]], format=planted(),
        edits=edits(lambda v: at_word(v, other_ids(v), "id_table_start", HIGH)),
        reader="positions-32", shows="keeps 32 bits of the position: the files have other owners",
        check="id.c: squashfs_read_id_index_table", note="the low half names another index word"),
    "SQUASHFS-GRD-OWNER-011": dict(
        source=[*FG, ["chown", "-h", "1000:1001", "$SRC/f"]], format=RAW, edits=[["set", "sb", "no_ids=0"]],
        reader="none-is-none", shows="gives all files to root",
        check="id.c: squashfs_read_id_index_table", note=""),
    "SQUASHFS-GRD-SUPER-013": dict(
        source=[["$OPS", "data", "$SRC/f", "3145728", "1048576=2:1048576:4096:f", "2097152=2:2097152:4096:f"]], format=["-b", "1048576", "-noI"],
        edits=[["set", "sb", "block_size=2097152", "block_log=21"]],
        reader="block-size-any", shows="counts in blocks of 2 MiB: the second block's data is where the third's should be, which is lost",
        check="super.c: squashfs_fill_super", note=""),
    "SQUASHFS-GRD-OWNER-015": dict(
        source=OWNED, format=RAW, edits=[["set", "inode:/", "uid=2047", "guid=5"], ["set", "meta:id:0", "header=0x9ffc"]],
        reader="tables-concatenated", shows="puts the blocks one after the other: the numbers from 2047 on are each the next one",
        check="id.c: squashfs_get_id", note="of the first of two blocks, 4 bytes shorter; the root's owner is the number that is gone"),
    # ---- attributes
    "SQUASHFS-GRD-XATTR-027": dict(
        source=FG, format=[*RAW, *X], edits=edits(lambda v: [["set", f"xid:{v('old:inode:/f.xattr')}", "count=1000"]]),
        reader="attributes-until-error", shows="takes what it can read: f has the attribute of g too",
        check="xattr.c: squashfs_listxattr", note=""),
    "SQUASHFS-GRD-XATTR-028": dict(
        source=FG, format=[*RAW, *X], edits=[["set", "xattr:/f:0", "size=65535"]],
        reader="short-reads-fine", shows="gives a name that is all of the table behind it",
        check="xattr.c: squashfs_listxattr", note=""),
    "SQUASHFS-GRD-XATTR-029": dict(
        source=FG, format=[*RAW, *X], edits=[["set", "xval:/f:0", "vsize=0x40000000"]],
        reader="short-reads-fine", shows="gives a value that is all of the table behind it",
        check="xattr.c: squashfs_xattr_get", note=""),
    "SQUASHFS-GRD-XATTR-033": dict(
        source=FG, format=[*RAW, *X],
        edits=edits(lambda v: [["set", f"xid:{v('old:inode:/f.xattr')}", f"xattr={HIGH + v('ref:xattr:/g:0')}"]]),
        reader="references-32", shows="keeps 32 bits of the reference: f has the attribute of g",
        check="cache.c: squashfs_read_metadata", note="the low half names the list of g"),
    "SQUASHFS-GRD-XATTR-035": dict(
        source=[data("f", 100), data("z", 32600)], format=[*RAW, "-b", "4096", "-p", "f x user.a=first", "-p", "z x user.other=seen"],
        edits=edits(lambda v: [["bytes", f"raw:{v.used + 8}", struct.pack("<QII", 14, 1, 15).hex()],   # entry 4: the list of /z
                                ["set", "inode:/f", f"xattr={v('old:xhdr.xattr_ids') + 2}"]]),
        reader="carries-on-anywhere", shows="reads the planted entry past the xattr id table and shows user.other=seen, the attribute of /z, on /f",
        check="xattr_id.c: squashfs_xattr_lookup", note="the planted entry stands in the padding, where entry 4 would be"),
}


def at_word(v, payload, field, high):
    """An index word in p's attribute, and behind it the block that it names; the superblock's field names the word"""
    e, at = v.plant(payload, 8)
    return [e, v.plant(struct.pack("<Q", at), 0, block=False)[0], ["set", "sb", f"{field}={high + v.room()}"]]


def at_root(v, planted_):
    e, at = planted_
    return [e, ["set", "sb", f"root_inode={at - v.img.sb.inode_table_start << 16}"]]


def not_checked(case, form, edit, reader, shows, check):
    """A mark that is wrong, before structures that are sound: who does not look at it opens a volume that has to be refused"""
    BREAKS[case] = dict(source=FG, format=form, edits=edit, reader=reader, shows=shows, check=check, note="")


not_checked("SQUASHFS-CHK-COMPRESS-010", ["-comp", "lz4"], [["bytes", "raw:98", "02"]], "options-version-ignored",
            "does not look at the version of the lz4 options: opens the volume", "lz4_wrapper.c: lz4_comp_opts")
not_checked("SQUASHFS-CHK-SUPER-010", RAW, [["bytes", "raw:0", "00000000"]], "magic-ignored", "does not look at the magic: opens the volume", "super.c: squashfs_fill_super")
not_checked("SQUASHFS-CHK-SUPER-011", RAW, [["set", "sb", "s_major=5"]], "version-ignored", "does not look at the version: opens the volume", "super.c: squashfs_fill_super")
BREAKS["SQUASHFS-CHK-SUPER-016"] = dict(
    source=FG, format=[], edits=[["set", "sb", "compression=7"]], reader="",
    shows="a reader that does not test the compression id guesses gzip and lists f, g, p and q instead of refusing the volume",
    check="decompressor.c: squashfs_lookup_decompressor", note="")
BREAKS["SQUASHFS-DMG-SUPER-015"] = dict(
    source=[data("big", 200000), data("f", 100)], format=["-noD"], edits=[["cut", "65536"]], reader="",
    shows="a reader that does not compare bytes_used with the length of the image takes the missing tables for zeros and shows an empty or garbled root without an error",
    check="super.c: squashfs_fill_super", note="the image ends inside the first data block of /big")

