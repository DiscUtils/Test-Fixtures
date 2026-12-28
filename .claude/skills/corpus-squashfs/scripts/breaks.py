#!/usr/bin/env python3
"""The designs of the broken images: for each break of catalog/squashfs/invariants.jsonl the tree, the writer's options, the edits, and the
reader that leaves the check out. Each tree is made so that the spoiled value leads that reader to other data of the volume, never to
zeros or to the data the unbroken volume shows. `make-designs.py breaks` tries them and writes designs, break-shows.tsv and break-plan.tsv.

A line: (rule, number in the record's `break`) -> dict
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

# breaks whose disk was made for a case and keeps its name: no line below, the design stands as it is
OLD_NAMES = {("DIRECTORY-018", 0): "squashfs-dir-040"}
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


def stream_of(n):
    """A zlib stream of exactly n bytes, its data stored as it is: 2 bytes of header, 5 of the block, 4 of the sum"""
    out = zlib.compress((b"this block holds fewer bytes than the file wants of it.\n" * (n // 56 + 1))[:n - 11], 0)
    assert len(out) == n < 8192, (len(out), n)
    return out


def edits(f):
    """Of a function that yields the edits"""
    return lambda v: [[str(x) for x in e] for e in f(v)]


def low_lists(v):
    """The attributes of f and g once more, that of f with another value, in the data of p; and the header of the attributes leads there"""
    lists, at = v.table("kv").replace(b"first", b"other"), v("old:frag:0.start_block") + v("old:inode:/p.offset")
    assert len(lists) + 2 < 60 and b"other" in lists
    return [["bytes", f"raw:{at}", (struct.pack("<H", 0x8000 | len(lists)) + lists).hex()], ["set", "xhdr", f"xattr_table_start={at}"]]


def wrong_sum(v):
    """The first block of f with 1000 other bytes, packed again, and the checksum of what it held"""
    n = struct.unpack("<I", v.ed.place("inode:/f").raw(32, 4))[0]
    assert not n >> 24, hex(n)
    held = zlib.decompress(v.raw(v("pos:block:/f:0"), n))
    new = zlib.compress(held[:1000] + b"X" * 1000 + held[2000:], 9)[:-4] + struct.pack(">I", zlib.adler32(held))
    assert len(new) <= n, (len(new), n)
    return [["bytes", "block:/f:0", new.hex()], ["set", "inode:/f", f"block_list[0]={len(new)}"]]


def exchange(b, x, y, n):
    """Bytes with two parts of them exchanged"""
    b = bytearray(b)
    b[x:x + n], b[y:y + n] = b[y:y + n], b[x:x + n]
    return bytes(b)


FG = [data("f", 100), data("g", 180), data("p", 60), data("q", 220)]


def swapped_inodes(v):
    """The inode table's first block with the bodies of f and g exchanged"""
    return exchange(v.table("inode"), v("off:inode:/f") + 16, v("off:inode:/g") + 16, 16)


def swapped_listing(v):
    """The root's listing, at its place in a block, with the inodes of f and g exchanged"""
    return bytes(v("old:inode:/.offset")) + v.listing(("f", "/g"), ("g", "/f"), ("p", "/p"), ("q", "/q"))


def other_ids(v):
    return u32(*range(7001, 7001 + v.img.sb.no_ids))


def secret(v, n=1):
    """A fragment entry that names the data of the file s"""
    return struct.pack("<QII", v("pos:block:/s:0"), 0x1000000 | 4096, 0) * n


def other_list(v):
    """The attribute table's first block, with another value in f's list"""
    b, at = v.table("kv")[:PLANT - 700], v("off:xval:/f:0") + 4
    return b[:at] + b"other" + b[at + 5:]


def folder_index(v, n=-1):
    """(number, record) of an index entry of /d"""
    x = v.img.lookup("/d").index
    return n % len(x), x[n]


def into_e(v, least=None):
    """The listing byte of /d that, counted in the block of its last index entry, is the first header of /e behind it"""
    d, e = v.img.lookup("/d"), v.img.lookup("/e")
    assert e.start_block == d.index[-1].start_block, (e.start_block, d.index[-1].start_block)
    n = (e.offset - d.offset) % 8192
    while n < d.file_size:
        n += 8192
    return n


def names(first, count, folder="d"):
    return [["$OPS", "folders", f"$SRC/{folder}"], ["$OPS", "numbered", f"$SRC/{folder}", str(first), str(count), "n{n}-of-the-long-list", "@20+3"]]


TWO = [*names(100, 3, "c"), *names(1000, 900), *names(1300, 40, "e")]              # /d with an index of three entries, /e with some of its names right behind it
OWNED = [["$OPS", "numbered", "$SRC", "0001", "1100", "f{n}", ""], ["$OPS", "owners", "$SRC", "0001", "1100", "f{n}", "1001", "3001"]]
LISTS = [["$OPS", "numbered", "$SRC", "001", "520", "f{n}", ""], ["$OPS", "series", "$SRC/pf", "001", "520", "f{n} x user.id={n}"]]
LISTED = [*RAW, "-pf", "$SRC/pf", "-e", "pf"]
X = ["-p", "f x user.a=first", "-p", "g x user.b=second"]
NOTHING = "no reader is named: "
JUDGED = "judged: " + NOTHING      # kept for a mistake that is plausible and is not proved: what it gives is no other data

BREAKS = {
    # ---- data
    ("DATA-001", 0): dict(
        source=[data("f", 4096), data("g", 4096)], format=[*RAW, "-b", "4096"],
        edits=[["grow", "16384", MARK], ["pad", MARK], ["set", "inode:/f", "start_block=pos:meta:inode:0"]],
        reader="used-ignored", shows="reads the block that ends behind bytes_used: the tables and what lies behind the volume for the file's data",
        check="block.c: squashfs_read_data", note="start_block is changed, not the size word: a larger size alone would break the block's length too"),
    ("DATA-001", 1): dict(
        source=[data("f", 12288), data("g", 8192)], format=[*RAW, "-b", "4096"], edits=[["set", "inode:/f", "block_list[0]=0x01002000"]],
        reader="block-any-length", shows="takes the 8192 stored bytes of the first block: the second and third block are read 4096 bytes too far, the end from g",
        check="block.c: squashfs_read_data", note="block size 4096, the word says 8192"),
    ("DATA-001", 2): dict(
        source=[data("f", 4096), data("g", 4096)], format=[*RAW, "-b", "4096"],
        edits=edits(lambda v: [["grow", 20480, MARK], ["pad", MARK], ["set", "inode:/f", "start_block=16384"]]),
        reader="used-ignored", shows="reads the block that lies behind bytes_used: marks from behind the volume for the file's data",
        check="block.c: squashfs_read_data", note="the block is behind bytes_used and inside the file, not at 0x10000000"),
    ("DATA-001", 3): dict(
        source=[data("f", 4096), ["$OPS", "links", "$SRC/f", "$SRC/f2"], data("g", 4096)], format=[*RAW, "-b", "4096"],
        edits=edits(lambda v: [["set", "inode:/f", f"start_block={HIGH + v('pos:block:/g:0')}"]]),
        reader="start-32", shows="keeps 32 bits of where the data begins: f holds the data of g",
        check="block.c: squashfs_read_data", note="a file with two names, whose inode has 64 bits for the place; the low half names the block of g"),
    ("DATA-002", 0): dict(
        source=[data("f", 8192), data("g", 4096)], format=[*RAW, "-b", "4096"], edits=[["set", "inode:/f", "block_list[0]=0x01000200"]],
        reader="short-block-padded", shows="fills the short block up with zeros and reads the second block 3584 bytes too early",
        check="file.c: squashfs_readpage_block", note=""),
    ("DATA-002", 1): dict(
        source=[data("f", 5000), data("g", 3000)], format=[*RAW, "-b", "8192", "-no-fragments"], word="warn-continue", edits=[["set", "inode:/f", "file_size=4500"]],
        reader="whole-last-block", shows="gives all 5000 bytes of the block, 500 more than the file has",
        check="file.c: squashfs_readpage_block", note="a file of 5000 bytes, cut to 4500: both take two pages"),
    ("DATA-003", 0): dict(
        source=[data("a", 300), data("b", 500), data("s", 4096), data("z", 28672),
                ["$OPS", "owners", "$SRC", "0", "1", "a", "1001", "1002"], ["$OPS", "owners", "$SRC", "0", "1", "b", "1003", "1004"],
                ["$OPS", "owners", "$SRC", "0", "1", "s", "1005", "1006"], ["$OPS", "owners", "$SRC", "0", "1", "z", "1007", "1008"]],
        format=[*RAW, "-b", "4096", "-no-exports"],
        edits=edits(lambda v: [["bytes", "id:2", secret(v).hex()], ["set", "inode:/a", "fragment=2"]]),
        reader="carries-on-anywhere", shows="reads on behind the fragment table: four owner numbers are taken for an entry, and a holds the data of s",
        check="fragment.c: squashfs_frag_lookup", note="fragment 2 of 1"),
    ("DATA-004", 0): dict(
        source=[data("f", 5000), data("g", 300)], format=[*RAW, "-b", "4096", "-always-use-fragments"], edits=[["set", "inode:/f", "file_size=4096"]],
        reader="tail-any-size", shows="gives the first block as the whole file: its tail is lost",
        check="inode.c: squashfs_read_inode", note=""),
    ("DATA-005", 0): dict(
        source=[data("a", 300), data("b", 4000)], format=[*RAW, "-b", "4096"],
        edits=[["set", "inode:/a", "offset=200"]],
        reader="tail-past-fragment", shows="reads on behind the fragment block: the end of a is the beginning of b",
        check="file.c: squashfs_readpage_fragment", note=""),
    ("DATA-006", 0): dict(
        source=[data("f", 8192), data("g", 4096)], format=[*RAW, "-b", "4096"], edits=[["set", "inode:/f", "block_list[0]=0x01000000"]],
        reader="size-zero-is-hole", shows="takes the first block for a hole, and reads its data as the second block",
        check="block.c: squashfs_read_data", note=""),
    ("DATA-007", 0): dict(
        source=[data("f", 5000), ["$OPS", "links", "$SRC/f", "$SRC/f2"], data("g", 300)], format=[*RAW, "-b", "4096", "-always-use-fragments"],
        edits=[["set", "inode:/f", "file_size=0x8000000000000064"]],
        reader="file-size-32", shows="takes the low 32 bits, 100: the file is the beginning of its tail",
        check="inode.c: squashfs_read_inode", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note="the low half is 100, not 0"),
    ("DATA-008", 0): dict(
        source=[data("f", 5000), data("g", 3000), ["chmod", "0400", "$SRC/g"]], format=[*RAW, "-b", "4096", "-always-use-fragments"], edits=[["set", "inode:/f", "file_size=9096"]],
        reader="short-block-padded", shows="takes the type and mode of the next inode for a block word: 2 bytes of another file, zeros, and then the tail",
        check="file.c: read_blocklist", note="g has the mode 0400: type and mode read as the word 0x01000002"),
    ("DATA-008", 1): dict(
        source=[data("f", 8192), ["$OPS", "links", "$SRC/f", "$SRC/f2"], data("g", 300), ["chmod", "0400", "$SRC/g"]], format=[*RAW, "-b", "4096"],
        edits=[["set", "inode:/f", "file_size=0x7fffffffffffffff"]],
        reader="", shows=JUDGED + "who works the number of blocks out with signed numbers gets a negative one, and an empty file; Linux gives an error and none of the data",
        check="file.c: read_blocklist", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note="the largest size that is no negative number"),
    ("DATA-009", 0): dict(
        source=[data("f", 8192), data("g", 4096)], format=[*RAW, "-b", "4096"], edits=[["set", "inode:/f", "block_list[0]=0x02000000"]],
        reader="size-zero-is-hole", shows="takes the first block for a hole, and reads its data as the second block",
        check="squashfs_fs_i.h: squashfs_block_size", note="the size bits are 0, so that leaving bit 25 out changes what is read"),
    # ---- folders
    ("DIRECTORY-001", 0): dict(
        source=[*names(100, 30), *names(200, 280, "e")], format=RAW, word="warn-continue", edits=[["set", "dirhdr:/d:0", "count=256"]],
        reader="run-any-count", shows="reads 257 entries where 30 are: what follows is taken apart as names of d",
        check="dir.c: squashfs_readdir", note=""),
    ("DIRECTORY-002", 0): dict(
        source=names(100, 30), format=RAW, word="warn-continue", edits=[["set", "dirent:/d/n100-of-the-long-list", "size=256"]],
        reader="name-any-length", shows="gives a name of 257 bytes: its own and the entries behind it, which are lost",
        check="dir.c: squashfs_readdir", dump_more="the dump's parser takes a name of any length", note=""),
    ("DIRECTORY-003", 0): dict(
        source=[["$OPS", "numbered", "$SRC", "00", "20", "n{n}", "@3000+40"], data("z", 100)], format=[*RAW, "-b", "4096"], edits=[["set", "dirent:/z", "size=255"]],
        reader="walks-the-listing", shows="gives z under a name of 256 bytes, of which 255 are the tables behind the listing",
        check="namei.c: squashfs_lookup", dump_lost="the dump gives the name as its bytes, the view up to the first 0", note=""),
    ("DIRECTORY-004", 0): dict(
        source=[*names(100, 12), *names(200, 300, "dd"), *names(600, 12, "e")], format=RAW,
        edits=edits(lambda v: [["set", "inode:/d", f"offset={8192 + v.img.lookup('/e').offset}"]]) ,
        reader="offset-carries-on", shows="takes the table for one run of bytes: d has the names of e",
        check="cache.c: squashfs_read_metadata", dump_more="the dump's parser takes the table for one run of bytes and finds names where Linux gives an error", note=""),
    ("DIRECTORY-005", 0): dict(
        source=names(100, 30), format=RAW, edits=[["set", "inode:/d", "file_size=500"]],
        reader="size-ends-run", shows="ends where file_size says, inside the run: half of the names are missing",
        check="none", note=""),
    ("DIRECTORY-005", 1): dict(
        source=files("a", "b", "c"), format=RAW, edits=[["set", "inode:/", "file_size=400"]],
        reader="listing-all-or-none", shows="gives no names at all, where Linux gives those that are there",
        check="dir.c: squashfs_readdir", note=""),
    ("DIRECTORY-006", 0): dict(
        source=names(100, 30), format=RAW, word="warn-continue", edits=[["set", "dirhdr:/d:0", "count=-1"]],
        reader="", shows=JUDGED + "one that gives no names at all, and Linux gives only a part of them without an error: both lose names in silence",
        check="dir.c: squashfs_readdir", note=""),
    ("DIRECTORY-007", 0): dict(
        source=files("a", "b", "c", "e"), format=RAW, edits=[["set", "dirent:/a", "+8:1=0x63"]],
        reader="last-match", shows="opens the last of the two names c, which is another file than the first",
        check="namei.c: squashfs_lookup", note="a becomes c: b is no longer found behind it, and c is there twice, not side by side"),
    ("DIRECTORY-008", 0): dict(
        source=[["$OPS", "folders", "$SRC/d"], ["$OPS", "named", "$SRC/d", "40+9", "-etc", "one", "two"]], format=RAW,
        edits=[["set", "dirent:/d/-etc", "+8:1=0x2f"]],
        reader="walks-the-listing", shows="gives a file with the name /etc",
        check="fs/readdir.c: verify_dirent_name", dump_more="the dump's parser takes a slash in a name for any other byte", note="the name becomes /etc"),
    ("DIRECTORY-009", 0): dict(
        source=[["$OPS", "numbered", "$SRC", "000", "300", "n{n}", "@20+3"]], format=RAW,
        edits=[["set", "dirent:/n000", "offset=8192"]],
        reader="offset-carries-on", shows="takes the table for one run of bytes: n000 is the inode at the start of the next metadata block, another file",
        check="cache.c: squashfs_read_metadata", note=""),
    ("DIRECTORY-010", 0): dict(
        source=files("a", "b", "c"), format=RAW, edits=[["set", "dirent:/b", "inode_number=0x4000"]],
        reader="number-from-entry", shows="gives b an inode number that no inode has",
        check="none", note=""),
    ("DIRECTORY-011", 0): dict(
        source=files("a", "b", "c"), format=RAW, edits=[["set", "dirent:/b", "type=6"]],
        reader="entry-type-trusted", shows="gives b as a pipe, and no data",
        check="none", note="the type is that of a fifo"),
    ("DIRECTORY-012", 0): dict(
        source=names(100, 20) + names(200, 400, "e"), format=RAW,
        edits=edits(lambda v: [["set", "dirhdr:/d:0", f"start_block={65536 + 8194}"]]),
        reader="references-32", shows="keeps 16 bits of the block: the names of d are files of e",
        check="cache.c: squashfs_read_metadata", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note="65536 is added to the place of the second block, so that no block is there"),
    ("DIRECTORY-014", 0): dict(
        source=[["$OPS", "numbered", "$SRC", "1000", "900", "n{n}-of-the-long-list", "@20+3"]], format=RAW, edits=[["set", "inode:/", "i_count=+1"]],
        reader="", shows=JUDGED + "one that leaves out the names that cannot be opened, which hides an error that Linux gives, and shows no wrong data",
        check="dir.c: get_dir_index_using_name", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note=""),
    ("DIRECTORY-015", 0): dict(
        source=[*names(100, 3, "c"), *names(1000, 900), data("p", 60)], format=planted(),
        edits=edits(lambda v: planted_index(v)),
        reader="references-32", shows="keeps 16 bits of the block and gets to another listing: a name of d is a file of c",
        check="cache.c: squashfs_read_metadata", note="65536 is added to the place of another listing, so that no block is there"),
    ("DIRECTORY-016", 0): dict(
        source=TWO, format=RAW,
        edits=edits(lambda v: [["set", "diridx:/d:0", f"index={into_e(v)}", f"start_block={v.img.lookup('/d').index[-1].start_block}"]]),
        reader="lookup-past-size", shows="does not stop at the listing's end: names of d are the files of e with the same names",
        check="namei.c: squashfs_lookup", note="the first entry gets the higher value, and the block that it lies in"),
    ("DIRECTORY-016", 1): dict(
        source=[*names(100, 3, "c"), *names(1000, 900), *names(1850, 40, "e")], format=RAW,
        edits=edits(lambda v: [["set", f"diridx:/d:{folder_index(v)[0]}", f"index={into_e(v)}"]]),
        reader="lookup-past-size", shows="does not stop at the listing's end: names of d are the files of e with the same names",
        check="namei.c: squashfs_lookup", note=""),
    ("DIRECTORY-017", 0): dict(
        source=[*names(100, 3, "c"), *names(1000, 900), *names(1750, 120, "e")], format=RAW,
        edits=edits(lambda v: [["set", f"diridx:/d:{folder_index(v)[0]}", "+12:4=hex:" + (b"n%03d" % (int(folder_index(v)[1].name[1:4]) - 1)).hex()]]),
        reader="lookup-past-size", shows="does not stop at the listing's end: names that lie before the entry's block are the files of e with the same names",
        check="namei.c: squashfs_lookup", note="the name is ten lower than the first one behind the header"),
    # ---- inodes
    ("INODE-001", 0): dict(
        source=files("f", "g"), format=RAW, edits=[["set", "inode:/f", "inode_number=0"]],
        reader="number-any", shows="gives f the inode number 0, which stands for no file",
        check="inode.c: squashfs_new_inode", note=""),
    ("INODE-002", 0): dict(
        source=files("f", "g"), format=RAW, edits=[["set", "inode:/f", "mode=|0x1000"]],
        reader="type-from-mode", shows="takes f for a pipe",
        check="inode.c: squashfs_new_inode", note="the type bits are those of a fifo"),
    ("INODE-003", 0): dict(
        source=[data("f", 300), data("z", 32600), ["chown", "-h", "1000:1000", "$SRC/z"]], format=[*RAW, "-b", "4096", "-p", "z x user.marker=seen"],
        edits=edits(lambda v: [["set", "inode:/f", f"uid={v.img.sb.no_ids + 3}"]]),
        reader="carries-on-anywhere", shows="reads on behind the id table: the owner of f is a number made of an attribute's name",
        check="id.c: squashfs_get_id", note="the index is a few above the count, not 65535"),
    ("INODE-004", 0): dict(
        source=[data("f", 300), data("z", 32600), ["chown", "-h", "1000:1000", "$SRC/z"]], format=[*RAW, "-b", "4096", "-p", "z x user.marker=seen"],
        edits=edits(lambda v: [["set", "inode:/f", f"guid={v.img.sb.no_ids + 2}"]]),
        reader="carries-on-anywhere", shows="reads on behind the id table: the group of f is a number made of an attribute's record",
        check="id.c: squashfs_get_id", note="the index is a few above the count, not 65535"),
    ("INODE-005", 0): dict(
        source=[["$OPS", "folders", "$SRC/d"], ["$OPS", "numbered", "$SRC", "00", "90", "n{n}", ""], data("x", 3000), data("y", 3100), data("z", 3200)],
        format=[*RAW, "-b", "4096"], edits=[["set", "inode:/d", "inode_type=15"]],
        reader="unknown-is-file", shows="takes the folder d for a file, with a part of another file's data",
        check="inode.c: squashfs_read_inode", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note="the inode is that of a folder, whose fields name a fragment when read as a file's"),
    ("INODE-006", 0): dict(
        source=[*names(100, 5), data("f", 100)], format=RAW,
        edits=edits(lambda v: at_root(v, v.behind(v.inode("/d")))),
        reader="used-ignored", shows="reads a root inode from behind the volume: the root has the names of d",
        check="block.c: squashfs_read_data", note="the reference names a block behind bytes_used"),
    ("INODE-007", 0): dict(
        source=[["ln", "-s", "-n", "first", "$SRC/a"], ["ln", "-s", "-n", "/".join(["b" * 200] * 20), "$SRC/b"], ["ln", "-s", "-n", "/".join(["c" * 200] * 10), "$SRC/c"]],
        format=RAW, edits=[["set", "inode:/a", "symlink_size=4097"]],
        reader="link-any-length", shows="gives a target of more than 4096 bytes: its own and the inodes behind it",
        check="inode.c: squashfs_read_inode", note=""),
    ("INODE-008", 0): dict(
        source=[["ln", "-s", "-n", "first", "$SRC/a"], ["ln", "-s", "-n", "second", "$SRC/b"], data("f", 100)], format=RAW,
        edits=[["set", "inode:/a", "symlink_size=4096"]],
        reader="short-reads-fine", shows="gives what there is up to the first 0: the target and a byte of the next inode",
        check="symlink.c: squashfs_symlink_read_folio", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note=""),
    ("INODE-009", 0): dict(
        source=[["ln", "-s", "-n", "abcdef", "$SRC/l"], data("f", 100)], format=[*RAW, "-p", "l x trusted.a=value"],
        edits=[["set", "inode:/l", "symlink_size=3"]],
        reader="xattr-missing-is-none", shows="gives the target abc, and no attributes",
        check="xattr_id.c: squashfs_xattr_lookup", note=""),
    ("INODE-010", 0): dict(
        source=[*names(100, 5), data("f", 100)], format=RAW,
        edits=edits(lambda v: [["set", "sb", f"root_inode={HIGH + v.ref('/d')}"]]),
        reader="references-32", shows="keeps 32 bits of the reference: the root has the names of d",
        check="cache.c: squashfs_read_metadata", note="the low half names the inode of d"),
    # ---- blocks
    ("PACKING-008", 0): dict(
        source=[data("f", 100), data("g", 140), ["chown", "-h", "1000:1001", "$SRC/f"]], format=RAW,
        edits=edits(lambda v: (lambda e, at: [e, ["set", "word:id:0", f"word={at}"]])(*v.behind(other_ids(v)))),
        reader="used-ignored", shows="reads the owners from behind the volume",
        check="cache.c: squashfs_read_metadata", note="the header is that of the id table's block, whose place is behind bytes_used"),
    ("PACKING-010", 0): dict(
        source=[data("a", 60), data("b", 3000)], format=[*RAW, "-b", "4096"], last=2,
        edits=edits(lambda v: (lambda z: [["bytes", f"raw:{v('old:frag:0.start_block')}", z.hex()], ["set", "frag:0", f"size={0x2000000 | len(z)}"]])(
            zlib.compress(v.raw(v("old:frag:0.start_block"), v("old:frag:0.size") & 0xFFFFFF)))),
        reader="raw-by-high-byte", shows="takes the block for one that is stored as it is: a holds the beginning of the compressed bytes",
        check="squashfs_fs_i.h: squashfs_block_size", note="the block is compressed, so that the bit changes what is read"),
    ("PACKING-011", 0): dict(
        source=[data("a", 1000), data("b", 500)], format=RAW,
        edits=[["pad", MARK], ["set", "frag:0", "start_block=pos:meta:id:0"]],
        reader="used-ignored", shows="reads the fragment block that ends behind bytes_used: tables and markers for the files' data",
        check="block.c: squashfs_read_data", note="the block begins inside the volume and ends outside, where the record puts it past 4 GiB"),
    ("PACKING-011", 1): dict(
        source=[data("a", 3000), data("s", 3000)], format=[*RAW, "-b", "4096"],
        edits=edits(lambda v: [["set", f"frag:{v('old:inode:/a.fragment')}", f"start_block={HIGH + v('old:frag:%d.start_block' % v('old:inode:/s.fragment'))}"]]),
        reader="fragment-32", shows="keeps 32 bits of the fragment block's place: a holds the data of s",
        check="block.c: squashfs_read_data", note="the low half names the other fragment block"),
    ("PACKING-012", 0): dict(
        source=[data("f", 16384), data("g", 300)], format=["-b", "16384"], edits=[["bytes", "block:/f:0", "ffff"]],
        reader="raw-when-broken", shows="gives the compressed bytes as the file's data",
        check="zlib_wrapper.c: zlib_uncompress", note=""),
    ("PACKING-012", 1): dict(
        source=[data("f", 8192), data("g", 8192)], format=["-noI", "-b", "8192", "-no-fragments"], edits=edits(lambda v: wrong_sum(v)), last=2,
        reader="stream-sum-ignored", shows="does not hold the data against the checksum at the end of the stream: 1000 wrong bytes in f",
        check="zlib_wrapper.c: zlib_uncompress", note="the stream is whole and of the right length: only its data and the Adler-32 behind it do not agree"),
    ("PACKING-013", 0): dict(
        source=[data("f", 16384), data("g", 300)], format=["-b", "8192"],
        edits=edits(lambda v: [["bytes", "block:/f:0", stream_of(struct.unpack("<I", v.ed.place("inode:/f").raw(32, 4))[0] & 0xFFFFFF).hex()]]),
        reader="short-block-padded", shows="gives the few hundred bytes that the block's stream holds, and zeros up to the next block",
        check="file.c: squashfs_readpage_block", note="the stream takes all of the stored bytes and holds a few hundred, not none"),
    ("PACKING-014", 0): dict(
        source=[*names(100, 5), ["$OPS", "numbered", "$SRC", "000", "300", "k{n}", "@20+3"], *names(200, 5, "z")], format=RAW,
        edits=edits(lambda v: (lambda blk, off: [["set", "dirent:/d", f"offset={8192 + off}"]])(*v.img.lookup("/z").stream.ref(v.img.lookup("/z").soff))),
        reader="offset-carries-on", shows="takes the table for one run of bytes: the folder d is the folder z",
        check="cache.c: squashfs_read_metadata", dump_more="the dump's parser takes the table for one run of bytes and finds names where Linux gives an error", note="the reference of a folder's entry, not of the root's listing"),
    ("PACKING-015", 0): dict(
        source=[*FG, data("s", 4096)], format=planted("-b", "4096"),
        edits=edits(lambda v: at_word(v, secret(v), "fragment_table_start", HIGH)),
        reader="positions-32", shows="keeps 32 bits of the position: the files hold the data of s",
        check="super.c: squashfs_fill_super", note="the low half names another index word"),
    ("PACKING-015", 1): dict(
        source=[data("f", 5000), data("g", 4096)], format=[*RAW, "-b", "4096", "-always-use-fragments"], edits=[["set", "sb", "fragment_table_start=0xffffffffffffffff"]],
        reader="sentinel-is-no-fragments", shows="takes the value for `no fragment table`: f lacks its tail",
        check="fragment.c: squashfs_read_fragment_index_table", note="the value that says `no table` in the other fields; the number of fragments stays 1"),
    ("PACKING-017", 0): dict(
        source=[*FG, data("s", 4096)], format=planted("-b", "4096"),
        edits=edits(lambda v: (lambda e, at: [e, ["set", "word:frag:0", f"word={at}"]])(*v.plant(secret(v)))),
        reader="index-unordered", shows="follows the word behind the table: the files hold the data of s",
        check="fragment.c: squashfs_read_fragment_index_table", note="the word names another entry, further on"),
    ("PACKING-018", 0): dict(
        source=FG, format=RAW, edits=[["set", "sb", "fragments=400"]],
        reader="fragments-bound", gives="refuses", shows="refuses the volume, which Linux reads: the count is above the number of inodes",
        check="none", note=""),
    ("PACKING-020", 0): dict(
        source=[data("a", 300), data("b", 3000)], format=[*RAW, "-b", "4096"], last=2,
        edits=edits(lambda v: (lambda z: [["bytes", f"raw:{v('old:frag:0.start_block')}", z.hex()], ["set", "frag:0", f"size={len(z)}"]])(
            zlib.compress(b"This fragment holds more than one block of 4096 bytes. " * 90))),
        reader="block-any-length", shows="takes all that the stream gives: a and b hold what is in it",
        check="zlib_wrapper.c: zlib_uncompress", note="a stream of 4950 bytes in a block of 4096, not a stored size"),
    ("PACKING-021", 0): dict(
        source=[["$OPS", "numbered", "$SRC", "00", "12", "n{n}", "@3000+40"], data("s", 4096)], format=[*RAW, "-b", "4096"], last=2,
        edits=edits(lambda v: (lambda z: [["bytes", f"raw:{v('pos:meta:frag:0') + 2}", z.hex()], ["set", "meta:frag:0", f"header={len(z)}"]])(
            zlib.compress(secret(v, 520), 9))),
        reader="metadata-any-length", shows="takes all that the stream gives: every file holds the data of s",
        check="zlib_wrapper.c: zlib_uncompress", note="a stream of 8320 bytes, not a stored length"),
    ("PACKING-022", 0): dict(
        source=[["$OPS", "series", "$SRC/pf", "000", "200", "l{n} s 777 0 0 the-target-of-link-{n}-which-is-as-long-as-this"]], format=[*RAW, "-pf", "$SRC/pf", "-e", "pf"],
        edits=[["set", "meta:inode:0", "header=0x9ffe"]],
        reader="raw-blocks-are-full", shows="goes to the block's real end, two bytes on: what lies across the border lacks two bytes",
        check="cache.c: squashfs_read_metadata", dump_lost="the dump's parser gives no record of an inode that the break makes unreadable", note=""),
    ("PACKING-023", 0): dict(
        source=files("a", "b", "c", size=900), format=[], edits=[["set", "sb", "flags=|0x9"]],
        reader="raw-when-flagged", gives="refuses", shows="takes the compressed inode table as it is stored, and refuses the volume, which Linux reads",
        check="none", note=""),
    ("PACKING-025", 0): dict(
        source=[["$OPS", "numbered", "$SRC", "000", "515", "n{n}", "@2100+8"]], format=["-noI", "-noD", "-noF", "-b", "4096"],
        edits=[["set", "meta:frag:0", "header=0x9ff0"]],
        reader="tables-concatenated", shows="puts the blocks one after the other: fragment 511 is the entry of 512, and a file holds the data of another",
        check="cache.c: squashfs_read_metadata", note=""),
    # ---- the superblock and the tables
    ("VOLUME-005", 0): dict(
        source=FG, format=planted(),
        edits=edits(lambda v: (lambda e, at: [e, ["set", "sb", f"directory_table_start={at}"]])(*v.plant(swapped_listing(v)))),
        reader="index-unordered", shows="reads the listing behind the other tables: f is g, and g is f",
        check="super.c: squashfs_fill_super", note="another listing is at the place that is named"),
    ("VOLUME-006", 0): dict(
        source=FG, format=planted(),
        edits=edits(lambda v: (lambda e, at: [e, ["set", "sb", f"inode_table_start={at}"]])(*v.plant(swapped_inodes(v)))),
        reader="index-unordered", shows="reads the inodes behind the other tables: f has the data of g, and g that of f",
        check="super.c: squashfs_fill_super", note="another inode table is at the place that is named"),
    ("VOLUME-007", 0): dict(
        source=FG, format=planted(*X),
        edits=edits(lambda v: (lambda e, at: [e, (lambda f, to: f)(*v.behind(struct.pack("<QIIQ", at, v("old:xhdr.xattr_ids"), 0, v("old:word:xattr:0.word")), block=False)),
                                               ["set", "sb", f"xattr_id_table_start={v.used + 8}"]])(*v.plant(other_list(v)))),
        reader="used-ignored", shows="reads the attributes' header from behind the volume: f has another value",
        check="block.c: squashfs_read_table", note="another header is at the place that is named"),
    ("VOLUME-008", 0): dict(
        source=[*FG, ["chown", "-h", "1000:1001", "$SRC/f"]], format=planted(),
        edits=edits(lambda v: at_word(v, other_ids(v), "id_table_start", HIGH)),
        reader="positions-32", shows="keeps 32 bits of the position: the files have other owners",
        check="id.c: squashfs_read_id_index_table", note="the low half names another index word"),
    ("VOLUME-008", 1): dict(
        source=[*FG, ["chown", "-h", "1000:1001", "$SRC/f"]], format=planted(),
        edits=edits(lambda v: at_word_behind(v, other_ids(v), "id_table_start")),
        reader="table-ends-any", shows="does not look at where the index ends: the files have other owners",
        check="id.c: squashfs_read_id_index_table", note="the place is inside bytes_used, and the block that the index names lies below it, as it should: only the index's end, which is not where the next table begins, says that it is wrong"),
    ("VOLUME-008", 2): dict(
        source=FG, format=[*RAW, *X], edits=edits(lambda v: low_lists(v)),
        reader="table-ends-any", shows="does not look at where the index of the owners ends: f has another value",
        check="id.c: squashfs_read_id_index_table", note="xattr_table_start leads into the data of p, where a list for f and g lies: inside the volume and below the index, which is all that is asked of it there; the index of the owners, which should end where the attributes begin, tells"),
    ("VOLUME-010", 0): dict(
        source=[*FG, ["chown", "-h", "1000:1001", "$SRC/f"]], format=RAW, edits=[["set", "sb", "no_ids=0"]],
        reader="none-is-none", shows="gives all files to root",
        check="id.c: squashfs_read_id_index_table", note=""),
    ("VOLUME-011", 0): dict(
        source=[["$OPS", "numbered", "$SRC", "0001", "2060", "f{n}", ""], ["$OPS", "owners", "$SRC", "0001", "2060", "f{n}", "1001", "1001"]],
        format=[], edits=[["set", "word:id:1", "word=pos:meta:id:0"]],
        reader="index-unordered", shows="follows the second word to the first block again: the last files belong to the first owners",
        check="id.c: squashfs_read_id_index_table", note="the word is the first one again, not 0: a position that holds ids"),
    ("VOLUME-012", 0): dict(
        source=[*FG, ["chown", "-h", "1000:1001", "$SRC/f"]], format=planted(),
        edits=edits(lambda v: (lambda e, at: [e, ["set", "word:id:0", f"word={at}"]])(*v.plant(other_ids(v)))),
        reader="index-unordered", shows="follows the word behind the table: the files have other owners",
        check="id.c: squashfs_read_id_index_table", note="the word names other numbers, further on"),
    ("VOLUME-013", 0): dict(
        source=[*FG, ["chown", "-h", "1000:1001", "$SRC/f"]], format=[*planted("-no-exports"), "-p", "q x user.long=" + "q" * 9000],
        edits=[["set", "id:0", "id=0x7a1"], ["set", "word:id:0", "word=+1"]],
        reader="metadata-any-length", shows="reads the block from its second byte on: every owner is made of bytes of two",
        check="block.c: squashfs_read_data", note="the first number is 0x7a1, so that the two bytes read as a stored block of 8576"),
    ("VOLUME-014", 0): dict(
        source=[data("f", 300), data("z", 32600), ["chown", "-h", "1000:1000", "$SRC/z"]], format=[*RAW, "-b", "4096", "-p", "z x user.marker=seen"],
        edits=edits(lambda v: [["set", "inode:/", f"uid={v.img.sb.no_ids + 3}"]]),
        reader="carries-on-anywhere", shows="reads on behind the id table: the root's owner is a number made of an attribute's name",
        check="id.c: squashfs_get_id", note="the index is a few above the count"),
    ("VOLUME-015", 0): dict(
        source=FG, format=planted(),
        edits=edits(lambda v: at_word(v, handles(v), "lookup_table_start", 0)),
        reader="index-unordered", shows="opens g by the handle of f, and f by that of g",
        check="export.c: squashfs_read_inode_lookup_table", note="another index word is at the place that is named"),
    ("VOLUME-016", 0): dict(
        source=[["$OPS", "numbered", "$SRC", "0001", "1100", "f{n}", ""]], format=RAW, edits=[["set", "word:export:1", "word=pos:meta:export:0"]],
        reader="index-unordered", shows="follows the second word to the first block again: the handles from 1025 on open the first files",
        check="export.c: squashfs_read_inode_lookup_table", note="the word is the first one again, not 0"),
    ("VOLUME-016", 1): dict(
        source=[["$OPS", "numbered", "$SRC", "0001", "1100", "f{n}", "@20+3"]], format=RAW, edits=[["set", "word:export:0", "word=pos:meta:inode:0"]],
        reader="index-unordered", shows="follows the first word to the inode table: some handles open the first file",
        check="export.c: squashfs_read_inode_lookup_table", note="the word names the inode table, much more than 8194 bytes before the second"),
    ("VOLUME-017", 0): dict(
        source=FG, format=planted(),
        edits=edits(lambda v: (lambda e, at: [e, ["set", "word:export:0", f"word={at}"]])(*v.plant(handles(v)))),
        reader="index-unordered", shows="follows the word behind the table: opens g by the handle of f, and f by that of g",
        check="export.c: squashfs_read_inode_lookup_table", note="the word names another table, further on"),
    ("VOLUME-018", 0): dict(
        source=[["$OPS", "data", "$SRC/f", "3145728", "1048576=2:1048576:4096:f", "2097152=2:2097152:4096:f"]], format=["-b", "1048576", "-noI"],
        edits=[["set", "sb", "block_size=2097152", "block_log=21"]],
        reader="block-size-any", shows="counts in blocks of 2 MiB: the second block's data is where the third's should be, which is lost",
        check="super.c: squashfs_fill_super", note=""),
    ("VOLUME-019", 0): dict(
        source=[["$OPS", "data", "$SRC/f", "12288", "4096=2:4096:4096:f", "8192=2:8192:4096:f"], data("g", 300)], format=["-b", "4096", "-noI"],
        edits=[["set", "sb", "block_log=13"]],
        reader="block-size-from-log", shows="counts in blocks of 8192 bytes: the second block's data is where the third's should be, which is lost",
        check="super.c: squashfs_fill_super", note="the logarithm is one higher, not lower"),
    ("VOLUME-019", 1): dict(
        source=[["$OPS", "data", "$SRC/f", "12288", "4096=2:4096:4096:f", "8192=2:8192:4096:f"], data("g", 300)], format=["-b", "4096", "-noI"],
        edits=[["set", "sb", "block_size=8192"]],
        reader="block-size-any", shows="counts in blocks of 8192 bytes: the second block's data is where the third's should be, which is lost",
        check="super.c: squashfs_fill_super", note="the size is doubled, not 98304"),
    ("VOLUME-020", 0): dict(
        source=FG, format=RAW, edits=[["set", "sb", "inodes=0"]],
        reader="", shows=JUDGED + "a table of inodes with the superblock's count as its size has no room (unsquashfs, behind its own test): a crash or a write outside, which the model of a reader cannot show",
        check="export.c: squashfs_read_inode_lookup_table", note=""),
    ("VOLUME-021", 0): dict(
        source=FG, format=RAW, edits=[["set", "sb", "flags=|4"]],
        reader="unknown-flags-refused", gives="refuses", shows="refuses the volume, which Linux reads: the bit has no use any more",
        check="none", note=""),
    ("VOLUME-022", 0): dict(
        source=FG, format=[*RAW, "-no-exports"], edits=[["set", "sb", "flags=|0x80"]],
        reader="export-by-flag", gives="refuses", shows="looks for a table that is not there and refuses the volume, which Linux reads",
        check="none", note=""),
    ("VOLUME-023", 0): dict(
        source=FG, format=planted(),
        edits=edits(lambda v: (lambda e, at: [e, ["set", "sb", f"directory_table_start={HIGH + at}"]])(*v.plant(swapped_listing(v)))),
        reader="positions-32", shows="keeps 32 bits of the position: f is g, and g is f",
        check="super.c: squashfs_fill_super", note="the start is above 4 GiB, not that of the inode table; the low half names another listing"),
    ("VOLUME-023", 1): dict(
        source=[*FG, data("s", 4096)], format=planted("-b", "4096"),
        edits=edits(lambda v: at_word(v, secret(v), "fragment_table_start", 0)),
        reader="index-unordered", shows="reads the index behind the other tables: the files hold the data of s",
        check="super.c: squashfs_fill_super", note="another index word is at the place that is named"),
    ("VOLUME-023", 2): dict(
        source=[*FG, ["chown", "-h", "1000:1001", "$SRC/f"]], format=planted(),
        edits=edits(lambda v: (lambda e, at: [e, v.behind(struct.pack("<Q", at), block=False)[0], ["set", "sb", f"id_table_start={v.used + 8}"]])(*v.plant(other_ids(v)))),
        reader="used-ignored", shows="reads the index from behind the volume: the files have other owners",
        check="block.c: squashfs_read_table", note="another index word is at the place that is named"),
    ("VOLUME-024", 0): dict(
        source=OWNED, format=RAW, edits=[["set", "inode:/", "uid=2047", "guid=5"], ["set", "meta:id:0", "header=0x9ffc"]],
        reader="tables-concatenated", shows="puts the blocks one after the other: the numbers from 2047 on are each the next one",
        check="id.c: squashfs_get_id", note="of the first of two blocks, 4 bytes shorter; the root's owner is the number that is gone"),
    ("VOLUME-025", 0): dict(
        source=FG, format=RAW, edits=[["set", "export:1", "ref=ref:inode:/"]],
        reader="export-asked", shows="gives an error for the handle whose entry names another inode, where Linux opens that one",
        check="none", note=""),
    ("VOLUME-026", 0): dict(
        source=[["mkdir", "$SRC/d"], ["ln", "-s", "-n", "up", "$SRC/d/north"], ["ln", "-s", "-n", "down", "$SRC/d/south"], data("a", 41), data("t", 100)],
        format=RAW, edits=[["set", "sb", "root_inode=ref:inode:/t"]],
        reader="root-any-type", shows="takes the file's inode for a folder's: the root holds the names of d",
        check="super.c: squashfs_fill_super", note="the inode is that of a file whose fields, read as a folder's, are the listing of d"),
    ("VOLUME-027", 0): dict(
        source=[["$OPS", "numbered", "$SRC", "000", "300", "k{n}", "@20+3"], *names(200, 5, "z")], format=RAW,
        edits=edits(lambda v: [["set", "sb", f"root_inode={8192 + v('off:inode:/z')}"]]),
        reader="offset-carries-on", shows="takes the table for one run of bytes: the root has the names of z",
        check="super.c: squashfs_fill_super", note="the offset is that of the inode of z, counted from the block before"),
    # ---- attributes
    ("XATTR-001", 0): dict(
        source=FG, format=[*RAW, *X], edits=[["set", "xhdr", "xattr_ids=0"]],
        reader="none-is-none", shows="gives the files without their attributes",
        check="xattr_id.c: squashfs_read_xattr_id_table", note=""),
    ("XATTR-002", 0): dict(
        source=LISTS, format=LISTED, edits=[["set", "xhdr", "xattr_ids=512"]],
        reader="xattr-missing-is-none", shows="gives the files whose lists are not counted without their attributes",
        check="xattr_id.c: squashfs_read_xattr_id_table", note="of 520 lists 512 are counted, one index word less than there is"),
    ("XATTR-003", 0): dict(
        source=LISTS, format=LISTED, edits=[["set", "word:xattr:1", "word=pos:meta:xattr:0"]],
        reader="index-unordered", shows="follows the second word to the first block again: the last files have the attributes of the first",
        check="xattr_id.c: squashfs_read_xattr_id_table", note="the word is the first one again, not 0"),
    ("XATTR-004", 0): dict(
        source=FG, format=planted(*X), edits=edits(lambda v: (lambda e, at: [e, ["set", "word:xattr:0", f"word={HIGH + at}"]])(*v.plant(other_lists(v)))),
        reader="positions-32", shows="keeps 32 bits of the position: f has the attribute of g, and g that of f",
        check="xattr_id.c: squashfs_read_xattr_id_table", note="the low half names another table"),
    ("XATTR-005", 0): dict(
        source=FG, format=planted(*X), edits=edits(lambda v: (lambda e, at: [e, ["set", "xhdr", f"xattr_table_start={HIGH + at}"]])(*v.plant(other_list(v)))),
        reader="positions-32", shows="keeps 32 bits of the position: f has another value",
        check="xattr_id.c: squashfs_read_xattr_id_table", note="the low half names other lists"),
    ("XATTR-006", 0): dict(
        source=FG, format=planted(*X), edits=edits(lambda v: planted_header(v)),
        reader="positions-32", shows="keeps 32 bits of the position: f has the attribute of g, and g that of f",
        check="block.c: squashfs_read_table", note="the low half names another header"),
    ("XATTR-007", 0): dict(
        source=[data("f", 100), data("z", 32600)], format=[*RAW, "-b", "4096", "-p", "f x user.a=first", "-p", "z x user.other=seen"],
        edits=edits(lambda v: [["bytes", f"raw:{v.used}", struct.pack("<HII", 0, 1, 16).hex()],
                                ["set", "inode:/f", f"xattr={v('old:xhdr.xattr_ids') + 1}"]]),
        reader="carries-on-anywhere", shows="reads on behind the table of lists: f has the first list of the volume, another file's",
        check="xattr_id.c: squashfs_xattr_lookup", note="the index is one above the count; what pads the image completes the entry"),
    ("XATTR-008", 0): dict(
        source=FG, format=[*RAW, "-p", "f x user.a=" + "".join("%04d" % n for n in range(5000))], edits=[["set", "meta:kv:0", "header=0x9fff"]],
        reader="raw-blocks-are-full", shows="goes to the block's real end, one byte on: the value lacks a byte",
        check="cache.c: squashfs_read_metadata", note=""),
    ("XATTR-009", 0): dict(
        source=FG, format=[*RAW, *X], edits=edits(lambda v: [["set", f"xid:{v('old:inode:/f.xattr')}", "count=1000"]]),
        reader="attributes-until-error", shows="takes what it can read: f has the attribute of g too",
        check="xattr.c: squashfs_listxattr", note=""),
    ("XATTR-010", 0): dict(
        source=FG, format=[*RAW, *X], edits=[["set", "xattr:/f:0", "size=65535"]],
        reader="short-reads-fine", shows="gives a name that is all of the table behind it",
        check="xattr.c: squashfs_listxattr", note=""),
    ("XATTR-011", 0): dict(
        source=FG, format=[*RAW, *X], edits=[["set", "xval:/f:0", "vsize=0x40000000"]],
        reader="short-reads-fine", shows="gives a value that is all of the table behind it",
        check="xattr.c: squashfs_xattr_get", note=""),
    ("XATTR-011", 1): dict(
        source=FG, format=[*RAW, "-p", "f x user.a=" + "a" * 200, "-p", "g x user.b=second"], edits=[["set", "xool:/f:0", "vsize=0x40000000"]],
        reader="ool-size-any", shows="gives a value that is all of the table behind it",
        check="xattr.c: squashfs_xattr_get", note="the size of a value that is stored out of line"),
    ("XATTR-012", 0): dict(
        source=FG, format=[*RAW, *X], edits=[["set", "xval:/f:0", "vsize=0x80000010"]],
        reader="value-size-16", shows="keeps 16 bits of the size: the value of f goes on into the next record",
        check="xattr.c: squashfs_xattr_get", note="the low half is 16, not 0"),
    ("XATTR-013", 0): dict(
        source=FG, format=[*RAW, "-p", "f x user.a=0123456789ab", "-p", "g x user.b=second"],
        edits=edits(lambda v: [["bytes", f"raw:{v.ed.place('xval:/f:0').byte_pos(4)}", (struct.pack("<I", v("ref:xval:/g:0")) + b"4567").hex()], ["set", "xattr:/f:0", "type=|0x100"]]),
        reader="references-32", shows="keeps 32 bits of what it takes for a reference: f has the value of g",
        check="cache.c: squashfs_read_metadata", note="the value's first four bytes are the place of the value of g"),
    ("XATTR-014", 0): dict(
        source=[data("f", 100)],
        format=[*RAW, "-p", "f x user.d=" + "d" * 300, "-p", "f x user.c=" + "c" * 1000, "-p", "f x user.b=" + "b" * 4000, "-p", "f x user.a=" + "a" * 4000],
        edits=[["set", "xval:/f:0", "ref=9012"]],
        reader="offset-carries-on", shows="takes the table for one run of bytes: user.a has the value of user.d",
        check="cache.c: squashfs_read_metadata", note=""),
    ("XATTR-014", 1): dict(
        source=FG, format=[*RAW, "-p", "f x user.a=" + "a" * 300, "-p", "g x user.b=" + "b" * 310, "-p", "p x user.a=" + "a" * 300, "-p", "q x user.b=" + "b" * 310],
        edits=edits(lambda v: other_value(v)),
        reader="references-32", shows="keeps 32 bits of the reference: a file has the value of another",
        check="cache.c: squashfs_read_metadata", note="the low half names another value"),
    ("XATTR-015", 0): dict(
        source=FG, format=[*RAW, "-p", "f x user.a=ab", "-p", "g x user.b=second"],
        edits=edits(lambda v: [["set", f"xid:{v('old:inode:/f.xattr')}", f"xattr={v('ref:xval:/f:0')}"]]),
        reader="short-reads-fine", shows="takes the value's size for a type: f has an attribute security. that is all of the table behind it",
        check="xattr.c: squashfs_listxattr", note="the reference names the value's record in the entry"),
    ("XATTR-015", 1): dict(
        source=FG, format=[*RAW, *X],
        edits=edits(lambda v: [["set", f"xid:{v('old:inode:/f.xattr')}", f"xattr={HIGH + v('ref:xattr:/g:0')}"]]),
        reader="references-32", shows="keeps 32 bits of the reference: f has the attribute of g",
        check="cache.c: squashfs_read_metadata", note="the low half names the list of g"),
    ("XATTR-016", 0): dict(
        source=LISTS, format=LISTED, edits=[["set", "meta:xattr:0", "header=0x9ff0"]],
        reader="tables-concatenated", shows="puts the blocks one after the other: the lists from 511 on are each the next one",
        check="xattr_id.c: squashfs_xattr_lookup", accept=[{"text": '"path": "/f520"', "reason": "the dump's parser puts the table's blocks one after the other, and finds no entry for the last list"}], note=""),
}


def at_word(v, payload, field, high):
    """An index word in p's attribute, and behind it the block that it names; the superblock's field names the word"""
    e, at = v.plant(payload, 8)
    return [e, v.plant(struct.pack("<Q", at), 0, block=False)[0], ["set", "sb", f"{field}={high + v.room()}"]]


def at_word_behind(v, payload, field):
    """The same with the block first, as an index has it: the word leads to what lies below it"""
    e, at = v.plant(payload)
    word, place = v.plant(struct.pack("<Q", at), 2 + len(payload), block=False)
    return [e, word, ["set", "sb", f"{field}={place}"]]


def at_root(v, planted_):
    e, at = planted_
    return [e, ["set", "sb", f"root_inode={at - v.img.sb.inode_table_start << 16}"]]


def handles(v):
    """The export table with the entries of f and g exchanged"""
    b, n = v.table("export"), [v("old:inode:/%s.inode_number" % x) - 1 for x in "fg"]
    return exchange(b, n[0] * 8, n[1] * 8, 8)


def other_lists(v):
    """The table of attribute lists with those of f and g exchanged"""
    b, n = v.table("xattr"), [v("old:inode:/%s.xattr" % x) for x in "fg"]
    return exchange(b, n[0] * 16, n[1] * 16, 16)


def planted_header(v):
    e, at = v.plant(other_lists(v), 24)
    head = struct.pack("<QIIQ", v("old:xhdr.xattr_table_start"), v("old:xhdr.xattr_ids"), 0, at)
    return [e, v.plant(head, 0, block=False)[0], ["set", "sb", f"xattr_id_table_start={HIGH + v.room()}"]]


def planted_index(v):
    """The last index entry of /d leads to a listing in p's attribute that has the entry's name for a file of c"""
    n, x = folder_index(v)
    name = x.name.decode()
    off = (x.index + v.img.lookup("/d").offset) % 8192
    first = v.listing((name, "/c/n100-of-the-long-list"))
    assert off + len(first) < PLANT - 2, off
    e, at = v.plant(bytes(off) + first)
    return [e, ["set", f"diridx:/d:{n}", f"start_block={65536 + at - v.img.sb.directory_table_start}"]]


def other_value(v):
    """An out-of-line value's reference, with the place of another out-of-line value and 4 GiB more"""
    ool = [(p, e) for p in "fgpq" for e in v.img.xattr_list(v.img.lookup("/" + p)) if e.ool]
    p, e = ool[0]
    other = next(x for x in "fgpq" if v.img.xattr_list(v.img.lookup("/" + x))[0].name != e.name)
    o = v.img.xattr_list(v.img.lookup("/" + other))[0]
    return [["set", f"xval:/{p}:0", f"ref={HIGH + (o.val.ref if o.ool else v(f'ref:xval:/{other}:0'))}"]]


def right_data(rule, n, form, edit, why, check, source=None, note=""):
    BREAKS[rule, n] = dict(source=source or FG, format=form, edits=edit, reader="", shows=NOTHING + why, check=check, note=note)


OPTS = "decompressor.c: squashfs_comp_opts"
right_data("PACKING-001", 0, [], [["set", "sb", "compression=7"]], "who does not know the number tries the usual compressor, and gives the right data",
           "super.c: supported_squashfs_filesystem")
right_data("PACKING-007", 0, ["-comp", "lz4"], [["bytes", "raw:98", "02"]], "there is only one form of lz4 blocks: who passes over the version gives the right data",
           "lz4_wrapper.c: lz4_comp_opts")
right_data("VOLUME-001", 0, RAW, [["bytes", "raw:0", "00000000"]], "who does not look at the magic gives the right data", "super.c: squashfs_fill_super")
right_data("VOLUME-001", 1, RAW, [["bytes", "raw:0", "73717368"]], "who takes the big-endian magic for the old format reads nothing sensible, who passes over it gives the right data",
           "super.c: squashfs_fill_super")
for n_, field_ in enumerate(("s_major=5", "s_minor=1", "s_major=3")):
    right_data("VOLUME-002", n_, RAW, [["set", "sb", field_]], "the layout is that of 4.0: who does not look at the version gives the right data",
               "super.c: squashfs_fill_super")
