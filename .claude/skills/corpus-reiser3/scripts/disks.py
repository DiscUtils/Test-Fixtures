"""The ReiserFS images that the build machine writes with Linux 6.12 (2.6.20 where said), as designlib.py's tables. The ones of older and foreign machines: closed.py."""
from designlib import Image

# ---- sound volumes of 3.6, as written ---------------------------------------------------------------------------------------------

d = Image("val-36-std", size="64M", log=None, purpose="A 3.6 volume with the standard log: a folder of 400 files, a file with a tail and one of many blocks.")
with d.state("SUPER-001", "DIR-008"):
    d.w("first-file-written", 1000)
    d.sync()
    d.mkdir("folder-with-many-files")
    d.files("folder-with-many-files", "file-number-%03d-of-four-hundred", 400, 33)
    d.w("file-of-five-thousand-bytes", 5000)
    d.w("file-of-three-hundred-thousand", 300000)

d = Image("val-files", size="40M", purpose="How files lie on a 3.6 volume with a short log: blocks, tails, holes, offsets past 4 GiB.", mount=["tails=on"])
with d.state("SUPER-003"):
    d.w("file-of-one-thousand-bytes", 1000)
with d.case("FILE-004"):
    d.w("empty-file", 0)
    d.w("neighbour-file", 25)
with d.case("FILE-005"):
    d.w("sparse-file", ranges="0:4096,12288:4096")
    d.w("sparse-long-file", ranges="0:4096,12582912:4096")
    d.w("sparse-tail-file", ranges="0:4096,12288:100")
with d.case("FILE-009"):
    d.w("over-four-gib-file", ranges="0:4096,1073741824:4096,5368709120:4096")
with d.case("TAIL-001"):
    d.w("small-direct-file", 100)
    d.files("@", "long-direct-file-%d", 6, 3900, first=1)     # the balancing cuts some of them
with d.case("TAIL-002"):
    d.w("head-and-tail-file", 5000)
with d.case("TAIL-004"):
    d.w("padded-item-file", 16)
    d.sync()
    d.vm("truncate", "-s", "9", "@/padded-item-file")
    d.w("sound-file", 100)
with d.case("TREE-005"):
    d.mkdir("names-folder")
    d.files("names-folder", "name-number-%03d", 600, 16)
    d.w("sparse-file.bin", ranges="0:4096,1048576:4096,4299161600:4096,5368705024:4096")
d.sync()
d.remount("notail")
with d.case("TAIL-006"):
    d.w("one-block-pointer-file", 100)
with d.case("FILE-005"):
    d.ed("block 0 @0 fill:ee:4096")

d = Image("val-split", size="48M", purpose="Items that the driver cut when it balanced the tree: bodies, tails, link targets and runs of one hash value over several leaves.")
with d.case("SYMLINK-006"):
    d.mkdir("links")
    d.ops("links", "links", "l%03d", 0, 300, 700, 1700)
with d.case("FILE-003"):
    d.mkdir("big")
    d.ops("turns", "big", 12, 12, 173)
with d.case("NAME-012"):
    d.mkdir("coll")
    d.ops("collide", "coll", "c", 90, 7, 128)
with d.case("TAIL-003"):
    d.mkdir("tails")
    d.files("tails", "split-tail-%03d", 600, "100-3900")
    d.ops("remove", "tails", "split-tail-%03d", 0, 600, "--step", "3")
    d.files("tails", "split-tail-%03d", 600, "100-3900", "--step", "3", "--version", "2")
with d.state("TREE-011"):
    d.w("last-file", 100)

d = Image("val-special", purpose="Devices, pipes, sockets, wide owners, times past 2038, attribute and mode bits.")
d.ops("churn", "$MOUNT", 20)
with d.case("SPECIAL-001"):
    d.vm("mknod", "@/block-device-259-70000", "b", 259, 70000)
    d.vm("mknod", "@/char-device-4-300", "c", 4, 300)
    d.vm("mknod", "@/char-device-5-1", "c", 5, 1)
with d.case("SPECIAL-003"):
    d.vm("mkfifo", "@/fifo-entry")
    d.ops("socket", "socket-entry")
    d.w("regular-file", 100)
    d.vm("mknod", "@/char-device-5-1", "c", 5, 1)
with d.case("SPECIAL-004"):
    d.mkdir("mixed-types")
    d.w("mixed-types/regular-file", 20)
    d.ops("socket", "mixed-types/socket-entry")
    d.vm("mkfifo", "@/mixed-types/fifo-entry")
    d.vm("mknod", "@/mixed-types/char-device-5-1", "c", 5, 1)
    d.vm("mknod", "@/mixed-types/block-device-8-1", "b", 8, 1)
    d.vm("ln", "-s", "regular-file", "@/mixed-types/symbolic-link")
with d.case("STAT-002"):
    d.w("file-of-wide-owner", 100)
    d.mkdir("folder-of-wide-owner")
    d.w("file-of-root-owner", 100)
    d.vm("chown", "100000:200000", "@/file-of-wide-owner", "@/folder-of-wide-owner")
with d.case("STAT-004"):
    for y in (2040, 2000):
        d.w(f"file-dated-{y}", 20)
        d.vm("touch", "-d", f"{y}-01-01 00:00:00 UTC", f"@/file-dated-{y}")
with d.case("STAT-006"):
    for n, f in (("immutable", "i"), ("append-only", "a"), ("sync", "S"), ("noatime", "A"), ("nodump", "d"), ("notail", "t"), ("none", "")):
        if n == "notail":                                      # chattr of 6.12 never returns from +t on a file with bytes (reiserfs_unpack takes the lock that the caller holds)
            d.w("attr-notail", 0)
            d.vm("chattr", "+t", "@/attr-notail")
        d.w(f"attr-{n}", 20)
        if f and f != "t":
            d.vm("chattr", "+" + f, f"@/attr-{n}")
with d.case("STAT-012"):
    d.w("set-user-id-file", 20)
    d.w("set-group-id-file", 20)
    d.mkdir("sticky-folder")
    for m, n in ((4755, "set-user-id-file"), (2755, "set-group-id-file"), (1777, "sticky-folder")):
        d.vm("chmod", m, "@/" + n)

T130 = "lnk/" + "d/" * 60 + "target"
d = Image("val-symlinks", mount=["tails=on"], purpose="Symbolic links and the forms of their targets.")
with d.case("SYMLINK-001"):
    d.w("file-with-tail-of-700-bytes", 700)
    d.w("file-with-tail-of-5000-bytes", 5000)
    d.vm("ln", "-s", "file-with-tail-of-700-bytes", "@/link-to-tail-file")
    d.vm("ln", "-s", "/etc/hostname", "@/link-to-absolute")
with d.case("SYMLINK-003"):
    d.vm("ln", "-s", "/etc/hostname", "@/link-of-13-bytes")
    d.vm("ln", "-s", "../other/file-017", "@/link-of-17-bytes")
with d.case("SYMLINK-004"):
    d.vm("ln", "-s", "0123456789abcdef", "@/link-of-16-bytes")
    d.vm("ln", "-s", "0123456789abcdef" * 4, "@/link-of-64-bytes")
with d.case("SYMLINK-005"):
    d.w("plain-file-with-tail", 700)
    d.vm("ln", "-s", "plain-file-with-tail", "@/link-to-file")
with d.case("SYMLINK-007"):
    d.vm("ln", "-s", "".join(f"{i:04d}/" for i in range(795)) + "z", "@/link-with-longest-target")
with d.case("SYMLINK-008"):
    d.w("ordinary-file", 100)
    for a, b in (("link-to-itself", "link-to-itself"), ("first-of-pair", "second-of-pair"), ("second-of-pair", "first-of-pair"), ("link-to-file", "ordinary-file")):
        d.vm("ln", "-s", b, "@/" + a)
with d.case("DIR-018"):
    d.w("target-file", 24)
    d.mkdir("sub", "sub/deeper")
    d.vm("ln", "-s", "../../target-file", "@/sub/deeper/up")

RAW = "content of /cases/REISERFS-VAL-NAME-006/"
d = Image("val-names", accepted=[{"text": RAW, "reason": "The names are not UTF-8, so the paths do not tell the files apart and their bytes are in no content map; the sizes and hashes are compared with the files as written "
                                                         "by the outside readers."}], purpose="Names, their hashes and their places in folders of a 3.6 volume with the r5 hash.")
with d.case("NAME-001"):
    for n in ("abcdefgh", "quarterly-report", "m" * 240 + "-tail248"):
        d.w(n, 20)
with d.case("NAME-002"):
    for n in ("a", "bravo", "charlie-9", "delta-fifteen-x"):
        d.w(n, 20)
with d.case("NAME-004"):
    d.w("a" * 250 + "z.end", 27)
    d.w("short-neighbour", 20)
with d.case("NAME-006"):
    for n, h in (("latin-e-acute", "636166e92e747874"), ("latin-e-grave", "636166e82e747874"), ("koi8", "d0d2c9d7c5d4"), ("shift-jis", "93fa967b")):
        d.w(n, 20)
        d.ops("rawname", n, h)
with d.case("NAME-007"):
    d.mkdir("high")
    d.files("high", "résumé-%03d", 300, 20)
with d.case("NAME-010"):
    for n in ("zero-2i3kbaa", "zero-ibtwiaa", "plain"):
        d.w(n, 20)
with d.case("NAME-011"):
    for n in ("blbl", "blca", "cabl", "caca"):
        d.w("twin-" + n, 20)
with d.case("NAME-013"):
    d.mkdir("gap")
    for n in ("blblbl", "blblca", "blcabl", "blcaca", "cablbl"):
        d.w("gap/gap-" + n, 20)
    d.vm("rm", "@/gap/gap-blblbl", "@/gap/gap-blcabl")
with d.case("NAME-015"):
    d.w("Report-File", 10)
    d.w("report-file", 20)
with d.case("NAME-016"):
    for n in ("back\\slash-name", "colon:stream-name", "space-at-end ", "line\nfeed-name", "control-\x01-name"):
        d.w(n, 20)
with d.case("DIR-003"):
    for n in ("zulu", "a-considerably-longer-name-kept-here", "b", "middle-length-name", "x-y", "seventeen-chars-x"):
        d.w(n, 20)
with d.case("DIR-006"):
    d.mkdir("a", "b")
    d.w("a/moved-file", 22)
    d.w("a/linked-file", 24)
    d.mkdir("a/moved-folder")
    d.w("a/moved-folder/inside-file", 25)
    d.vm("mv", "@/a/moved-file", "@/b/moved-file")
    d.vm("ln", "@/a/linked-file", "@/b/linked-file")
    d.vm("mv", "@/a/moved-folder", "@/b/moved-folder")
with d.case("DIR-007"):
    d.mkdir("first", "second")
    d.w("first/name-one", 22)
    d.vm("ln", "@/first/name-one", "@/first/name-two")
    d.vm("ln", "@/first/name-one", "@/second/name-three")
d = Image("val-tea", options=["-h", "tea", "-l", "sixteen-letters-"], purpose="The tea hash over names of all lengths, and a label that fills its field.")
with d.case("NAME-008"):
    d.mkdir("tea")
    for n in (1, 2, 3, 4, 5, 7, 8, 11, 12, 13, 15, 16, 17, 20, 23, 24, 28, 31, 32, 47, 255):
        d.w("tea/" + "k" * n, 20)
    for n in (3, 7, 11, 15, 19, 31, 47):
        d.w("tea/" + "k" * (n - 2) + "é", 20)
    d.files("tea", "filler-%03d", 200, 20)
with d.state("SUPER-024"):
    d.w("a.txt", 100)

d = Image("val-rupasov", options=["-h", "rupasov"], purpose="The rupasov hash over names of 1 to 255 bytes.")
with d.case("NAME-009"):
    d.mkdir("rupasov")
    for n in (1, 2, 5, 11, 12, 39, 40, 41, 60, 255):
        d.w("rupasov/" + "7" * n, 20)
    d.w("rupasov/café", 20)
    d.files("rupasov", "filler-%03d", 200, 20)

# ---- attributes and access lists

d = Image("val-xattr", purpose="Attributes of all kinds of objects and access lists, in the hidden folder of the root.")
with d.state("XATTR-014", "XATTR-008"):
    d.ops("churn", "$MOUNT", 26)
    d.files("$MOUNT", "filler-file-%02d", 16, 100)
    d.w("file-with-attribute", 100)
    d.setx("file-with-attribute", "user.summed", "0123456789abcdef" * 8)
with d.case("XATTR-001"):
    d.w("file-with-attributes", 100)
    d.setx("file-with-attributes", "user.first", "first value")
    d.setx("file-with-attributes", "user.second", "second value")
with d.case("XATTR-002"):
    d.mkdir("devices")
    d.vm("mknod", "@/devices/character-device-5-1", "c", 5, 1)
    d.vm("mknod", "@/devices/block-device-259-70000", "b", 259, 70000)
with d.case("XATTR-004"):
    d.vm("ln", "-s", "nowhere", "@/symbolic-link-object")
    d.vm("mkfifo", "@/fifo-object")
    d.ops("socket", "socket-object")
    d.vm("mknod", "@/character-device-object", "c", 5, 1)
with d.state("XATTR-003"):
    d.setx("$MOUNT", "user.volume-comment", "set on the root folder")
    d.setx("$MOUNT", "trusted.volume-label", "root label")
with d.case("XATTR-005"):
    d.w("file-with-attribute", 100)
    d.setx("file-with-attribute", "user.comment", "the value starts here")
with d.case("XATTR-006"):
    d.w("file-with-attributes", 100)
    d.setx("file-with-attributes", "user.empty", "")
    d.setx("file-with-attributes", "user.full", "not empty")
with d.case("XATTR-007"):
    d.w("file-with-large-attribute", 100)
    d.setx("file-with-large-attribute", "user.large", "".join(f"{i:07d}\n" for i in range(2500)))
with d.case("XATTR-015"):
    d.mkdir("own-folder", "own-folder/.reiserfs_priv", "xattrs")
    d.w("own-folder/.reiserfs_priv/file-inside-own-folder", 100)
    d.w("own-folder/xattrs", 50)
    d.w("xattrs/file-inside-xattrs", 60)
with d.case("XATTR-017"):
    d.w("labelled-file", 20)
    for n, v in (("user", "for the user"), ("trusted", "for the admin"), ("security", "for the system")):
        d.setx("labelled-file", n + ".note", v)
with d.case("ACL-001"):
    d.w("acl-named", 6)
    d.vm("chmod", 640, "@/acl-named")
    d.vm("setfacl", "-m", "u:1000:rwx,u:100000:r--,g:2000:r-x", "@/acl-named")
with d.case("ACL-002"):
    d.mkdir("dflt3")
    d.vm("chmod", 750, "@/dflt3")
    d.vm("setfacl", "-d", "-m", "u::rwx,g::r-x,o::-", "@/dflt3")
with d.case("ACL-003"):
    d.mkdir("proj")
    d.vm("chmod", 750, "@/proj")
    d.vm("setfacl", "-m", "u:1001:r-x", "@/proj")
    d.vm("setfacl", "-d", "-m", "u:1000:rwx,g:2000:r-x", "@/proj")
    d.w("proj/child-file", 6)
    d.mkdir("proj/child-dir")
with d.case("ACL-007"):
    d.w("chmodded", 9)
    d.vm("chmod", 640, "@/chmodded")
    d.vm("setfacl", "-m", "u:1000:rwx", "@/chmodded")
d.again()                                                      # an attribute set on a device right after mknod goes to another folder and is not found later
with d.case("XATTR-002"):
    d.setx("devices/character-device-5-1", "trusted.device-label", "character device label")
    d.setx("devices/block-device-259-70000", "trusted.device-label", "block device label")
with d.case("XATTR-004"):
    for n, t in (("symbolic-link-object", "link"), ("fifo-object", "fifo"), ("socket-object", "socket"), ("character-device-object", "device")):
        d.setx(n, "trusted.label", "label of the " + t)
d.close()
d.vm("mount", "-t", "reiserfs", "-o", "noatime", "$DEV", "$MOUNT")
with d.case("ACL-007"):
    d.vm("chmod", 404, "@/chmodded")
# ---- small blocks, deep trees

d = Image("val-1k", size="24M", options=["-b", "1024"], purpose="Blocks of 1024 bytes: a tree of four levels, a folder of 3000 entries over several internal nodes.")
with d.case("DIR-001", "DIR-002", "TREE-002"):
    d.mkdir("mail")
    d.files("mail", "mail-%05d-of-inbox", 3000, 21)
    for i in range(40):
        d.setx("mail/mail-00000-of-inbox", f"user.label-{i:02d}", f"value {i:02d}")
with d.case("TREE-004"):
    d.mkdir("many")
    d.files("many", "file-number-%04d", 900, "100-900")
    d.ops("links", "many", "link-number-%04d", 0, 100, 200, 800)
    d.w("big-file.bin", 3145728)
with d.case("FILE-002"):
    d.w("several-items", 1000000)
with d.state("SUPER-012"):
    d.w("file-of-hundred-thousand", 100000)

d = Image("val-512", size="4M", options=["-b", "512"], purpose="Blocks of 512 bytes.")
with d.state("SUPER-013"):
    d.w("a.txt", 100)
    d.w("big.bin", 700001)
    d.vm("ln", "-s", "big.bin", "@/link")
    d.mkdir("d")
    d.files("d", "f%02d", 60, "0-2200")

d = Image("val-8gib", size="8G", log=None, mount=["alloc=dirid_groups"], purpose="A volume of 8 GiB with file blocks beyond the first 4 GiB.")
with d.state("SUPER-017"):
    for i in range(40):
        d.mkdir(f"d{i:02d}")
        d.w(f"d{i:02d}/f.bin", 65536)

d = Image("val-root-leaf", one_boot=True, purpose="A volume of a few files, whose tree is one leaf.")
with d.state("TREE-001"):
    d.w("hello-file.txt", 13)
    d.w("second-file.txt", 600)
    d.mkdir("folder-one")
    d.w("folder-one/inner-file.txt", 20)

d = Image("val-delim-stat", purpose="Files whose stat data begins a leaf, so that a delimiting key is equal to it.")
with d.state("TREE-003"):
    d.files("$MOUNT", "set-file-%03d", 300, 500)

d = Image("val-badblocks", source=[{"argv": ["$OPS", "numbers", "$SRC/badblocks.txt", "2000", "2001", "2500"], "case": ["REISER3-VAL-TREE-009"]}], options=["-B", "$SRC/badblocks.txt"], purpose="A list of bad blocks in the tree, which no name leads to.")
with d.state("TREE-009"):
    d.w("first-file.txt", 100)
    d.mkdir("folder-one")
    d.w("folder-one/inner-file.txt", 5000)

d = Image("val-many-subfolders", size="96M", purpose="A folder whose link count says 1, since it once had more subfolders than the count can hold.")
with d.case("STAT-005"):
    d.mkdir("many-subfolders")
    d.ops("subfolders", "many-subfolders", "subfolder-%05d", 64533, 3)

# ---- safe links: what a deleted file leaves that was open

d = Image("val-safe-link", purpose="The safe link of a file that was deleted while it was open.")
with d.state("TREE-010"):
    d.w("keep-file.txt", 100)
    d.vm("$FSOP", "hold-unlinked", "$MOUNT", "--count", 1, "--size", 9000, "--prefix", "open-but-deleted-", "--seed", "$SEED", "--identity-root", "/", "--fsync")
    d.fsync("$MOUNT")
    d.as_cut()

d = Image("val-safe-links", purpose="Safe links of 400 files that were deleted while they were open, over several leaves at the end of the tree.")
with d.state("TREE-020"):
    d.mkdir("kept-files", "open-files")
    d.files("kept-files", "keep-file-%03d", 200, 20)
    d.vm("$FSOP", "hold-unlinked", "$MOUNT/open-files", "--count", 400, "--size", 10, "--seed", "$SEED", "--identity-root", "/open-files", "--fsync")
    d.mkdir("later-files")                                     # their keys stand between those of the open files and the safe links
    d.files("later-files", "later-file-%03d", 120, 20)
    d.fsync("$MOUNT/open-files", "$MOUNT/kept-files", "$MOUNT/later-files", "$MOUNT", "$MOUNT/open-files", "$MOUNT")
    d.as_cut()

# ---- edited forms that no current writer makes


def gone(*paths):
    """For a design's "content": files that the steps make and that the volume does not hold at the end."""
    return {p: None for p in paths}


CA = "/cases/REISERFS-VAL-"
d = Image("val-edited", content={CA + "DIR-004/h4": [{"offset": 0, "length": 20, "kind": "content", "identity": CA + "DIR-004/h2", "at": 0}], **gone(CA + "DIR-004/h2")}, mount=["tails=on"],
          purpose="Forms that older drivers, tools or a write that got lost leave, and that the driver reads: a hidden entry, link targets in the forms of a file, two files with one object id.")
with d.case("DIR-004"):
    for n in ("h1", "h2", "h3"):
        d.w(n, 20)
    d.vm("ln", "@/h2", "@/h4")
with d.case("SYMLINK-002"):
    d.ops("text", "target-in-a-direct-item", T130)
    d.vm("ln", "-s", T130, "@/ordinary-link")
d.remount("notail")
with d.case("SYMLINK-002"):
    d.ops("text", "target-in-a-block", T130)
d.remount("tails=on")
with d.case("TREE-008"):
    d.mkdir("a", "b")
    d.w("a/one", 9000)
    d.close()                                                  # an old map of object ids, as a lost write leaves it: the driver gives the id of one again
    d.vm("$OPS", "edit", "$DEV", "--", "oidmap", "second", "id:/cases/REISERFS-VAL-TREE-008/a/one")
    d.open()
    d.w("b/natural", 6000)
    d.close()
    d.vm("$OPS", "edit", "$DEV", "--", "oidmap", "second", "free")
    d.open()
P = "/cases/REISERFS-VAL-"
with d.case("DIR-004"):
    d.ed("stat @/h4 nlink 1", f"entry {P}DIR-004 4 deh_state 0", f"stat {P}DIR-004 size 120")      # as rename leaves it where the old name could not be cut out
with d.case("SYMLINK-002"):
    d.ed("stat @/target-in-a-block mode 41471", "stat @/target-in-a-direct-item mode 41471")
# ---- states of the superblock

def small(slug, cases, edits, purpose, size="64M", log=None, options=(), **extra):
    d = Image(slug, size=size, log=log, options=options, purpose=purpose, **extra)
    with d.state(*cases):
        d.w("a.txt", 100)
        d.mkdir("d")
        d.w("d/b.bin", 20000)
        if edits:
            d.ed(*edits)
    return d


small("val-version-0", ["SUPER-006"], ["super s_version 0"], "A standard magic with version 0 beside it.")
d = Image("val-power-cut", content={CA + "FILE-008/bytes-past-size": [{"offset": 0, "length": 5000, "kind": "content", "identity": CA + "FILE-008/bytes-past-size", "at": 0}]}, mount=["notail", "data=writeback"],
          purpose="A volume that lost its power and was mounted once read-only since: it says that it was not unmounted, and a file cut short just before still has its old bytes behind the end.")
with d.case("FILE-008"):
    d.w("bytes-past-size", 8192)
    d.w("neighbour-file", 100)
    d.sync()
    d.vm("truncate", "-s", 5000, "@/bytes-past-size")
    d.w("later-file", 100)
    d.fsync("later-file", "@/")
with d.state("SUPER-020"):
    d.w("a.txt", 100)
    d.fsync("a.txt", "$MOUNT")
    d.as_cut()
d = Image("val-attrs-no-flag", accepted=[{"text": "super-6518", "reason": "The driver says that it shows no attributes without the flag; that is the case."}], purpose="Attribute bits in stat data, and no flag in the superblock that says they were cleared.")
with d.state("STAT-007"):
    for n, f in (("immutable", "i"), ("append-only", "a"), ("sync", "S"), ("noatime", "A"), ("nodump", "d"), ("notail", "t"), ("none", "")):
        if n == "notail":                                      # chattr of 6.12 never returns from +t on a file with bytes (reiserfs_unpack takes the lock that the caller holds)
            d.w("attr-notail", 0)
            d.vm("chattr", "+t", "@/attr-notail")
        d.w(f"attr-{n}", 20)
        if f and f != "t":
            d.vm("chattr", "+" + f, f"@/attr-{n}")
    d.ed("super s_flags 0")

# ---- logs with transactions to replay -------------------------------------------------------------------------------------------

JOURNALS = {}


def docs(d, filler=False):
    """Session 1, clean; session 2, a rename, a longer file, a removed and a new one, each in the log by fsync; then the power goes."""
    d.mkdir("docs")
    for n, s in (("draft.txt", 200), ("grow.txt", 100), ("gone.txt", 100)):
        d.w("docs/" + n, s)
    if filler:
        d.w("filler.bin", 41943040)


def docs2(d):
    d.vm("mv", "$MOUNT/docs/draft.txt", "$MOUNT/docs/final.txt")
    d.w("docs/grow.txt", ranges="100:4900")
    d.vm("rm", "$MOUNT/docs/gone.txt")
    d.w("docs/added.txt", 3000)
    d.fsync("docs/grow.txt", "docs/added.txt", "docs", "$MOUNT")


def crashed(slug, case, purpose, **how):
    filler = how.pop("filler", False)
    d = Image(slug, purpose=purpose, **{"size": "64M", "log": None, **how})
    with d.state(case):
        docs(d, filler)
        d.again()
        docs2(d)
        d.crash()
    return d


crashed("val-log", "JOURNAL-011", "A volume that lost its power: a rename, a longer file, a removed and a new file are in the log only.")
crashed("val-log-1k", "JOURNAL-001", "Blocks of 1024 bytes and a log whose length is no power of two, with transactions to replay.", size="32M", options=["-b", "1024"])
crashed("val-log-4096", "JOURNAL-002", "A log of 4096 blocks with transactions to replay, and file data where a standard log would end.", log="4097", filler=True)


def steps(slug, cases, purpose, clean=4, dirty=8, second=(), **how):
    """A log of small transactions, as the steps of ops.py: `clean` ones in a first session that ends with an unmount (none: the volume's first session is the only one), `dirty` ones in
    the session that the power ends."""
    d = Image(slug, purpose=purpose, **{"size": "64M", "log": None, **how})
    with d.state(*cases):
        d.mkdir("$MOUNT/steps")
        d.w("keep", 7000)
        if clean:
            d.ops("steps", "$MOUNT", "t", 1, clean, 20, "-")
            d.again(*second)
        d.ops("steps", "$MOUNT", "u", 1, dirty, 20 if not second else 40000, f"marker-t{clean:03d}" if clean else "-")
        d.crash()
    return d


def marker(of):
    """The content of a marker file, which is that of the first name it had."""
    return [{"offset": 0, "length": 7, "kind": "content", "identity": f"/marker-{of}", "at": 0}]


steps("val-log-repeated", ["JOURNAL-016", "JOURNAL-021"], "Eight transactions wait in the log, each with the same folder and superblock blocks again, while the superblock at its place says cleanly unmounted.")
d = steps("val-log-no-commit", ["JOURNAL-015"], "A transaction without its commit block among those that wait, as a torn write leaves it.",
          content={"/marker-u004": marker("t001"), **gone("/marker-u008", *(f"/steps/u{n:03d}" for n in range(5, 9)))})
d.ed("commit 5 @0 zero:4096")
steps("val-log-first-session", ["JOURNAL-022"], "A volume that lost its power in its first session, so that the journal header says that nothing was ever written home.", clean=0)
d = Image("val-log-at-10000", size="128M", log=None, options=["-o", "10000"], purpose="A log that begins at block 10000, with transactions to replay.")
with d.state("JOURNAL-003"):                                 # not as docs(): with the log here 6.12 panics at the fsync of a file that grew
    d.w("marker-before", 20)
    d.again()
    for i in range(1, 9):
        d.mkdir(f"d{i}")
        d.w(f"d{i}/f", 20)
        d.fsync(f"d{i}/f", f"d{i}")
    d.vm("mv", "$MOUNT/marker-before", "$MOUNT/marker-after")
    d.fsync("$MOUNT")
    d.crash()

d = Image("val-log-superblock", size="64M", log=None, purpose="The newest superblock is in the log, with another root block and a higher tree than the one at its place.")
with d.state("JOURNAL-012"):
    d.mkdir("old")
    d.w("old/kept", 20)
    d.again()
    d.mkdir("new")
    d.files("new", "file-made-in-second-mount-no-%04d", 400, 20)
    d.fsync("new/file-made-in-second-mount-no-0399", "new", "$MOUNT")
    d.crash()

d = Image("val-log-done", size="6M", purpose="A cleanly unmounted volume whose log is full of old transactions, some of them for blocks that hold file data now.")
with d.state("JOURNAL-013"):
    d.ops("sync-churn", "$MOUNT", 60)                         # once round the log
    d.mkdir("trash")
    for i in range(0, 300, 30):
        d.files("trash", "trash-%03d", 30, 20, first=i)
        d.sync()
    d.ops("sync-churn", "$MOUNT", 6)
    d.ops("remove", "trash", "trash-%03d", 0, 300)
    d.vm("rmdir", "$MOUNT/trash")
    d.sync()
    d.w("keep.txt", 20)
    d.w("fill.bin", 3900000)

d = Image("val-log-left-over", content={"/marker-new002": marker("old001"), **gone("/marker-old010", *(f"/steps/old{n:03d}" for n in range(6, 11)))}, size="64M", log=None, purpose="Behind the waiting transactions of the second mount lie sound ones of the first mount with higher numbers.")
with d.state("JOURNAL-014"):
    d.mkdir("$MOUNT/steps")
    d.ops("steps", "$MOUNT", "old", 1, 10, 20, "-")
    d.power()
    d.vm("$OPS", "edit", "$DEV", "--", "commit", 6, "@0", "zero:4096")
    d.open()
    d.ops("steps", "$MOUNT", "new", 1, 2, 20, "marker-old005")
    d.crash()

d = Image("val-log-wraps", size="64M", purpose="A waiting transaction begins at the end of the log and ends at its start.")
with d.state("JOURNAL-017"):
    d.mkdir("$MOUNT/steps")
    d.w("keep", 7000)
    d.ops("spin", "$MOUNT", 201)
    d.crash()

d = Image("val-log-data", size="64M", log=None, mount=["data=journal"], purpose="File data that is in the log only: a file written again in its place, and a new one.")
with d.state("JOURNAL-019"):
    d.mkdir("$MOUNT/data")
    d.w("data/rewritten-file", 20480)
    d.again()
    d.w("data/rewritten-file", 20480, version=2)
    d.w("data/new-file", 12288)
    d.fsync("data/rewritten-file", "data/new-file", "data", "$MOUNT")
    d.crash()

d = Image("val-log-in-log", content=gone("/marker-a008", *(f"/steps/a{n:03d}" for n in range(1, 9))), size="64M", log=None, mount=["data=journal"], purpose="File data in the log that is itself a stored log of another volume.",
          accepted=[{"text": "content of /stored-log", "reason": "The file is a copy of the log of a volume that the build makes first; it is compared with the blocks as read by the outside readers."}])
with d.state("JOURNAL-020"):
    d.mkdir("$MOUNT/steps")
    d.ops("steps", "$MOUNT", "a", 1, 8, 20, "-")
    d.vm("$OPS", "save", "$DEV", 18, 45, 4096, "stored-log")
    d.close()
    d.vm("mkreiserfs", "-f", "-f", "-q", "--format", "3.6", "-u", "4a524e4c-0000-4000-8000-000000000040", "$DEV")
    d.open()
    d.mkdir("$MOUNT/steps")
    d.w("keep", 7000)
    d.ops("steps", "$MOUNT", "t", 1, 1, 20, "-")
    d.vm("$OPS", "put", "stored-log", "$MOUNT/stored-log")
    d.fsync("stored-log")
    d.ops("steps", "$MOUNT", "t", 2, 2, 20, "marker-t001")
    d.crash()

d = Image("val-log-outside", size="64M", log=None, others=[("log", "40M")], mount=["jdev=/dev/vdb"], tool=["mkreiserfs", "-f", "-f", "-q", "--format", "3.6", "-u", "7a0b0000-0000-4000-8000-000000000004", "-j", "@LOOP@", "-s", "1000", "-o", "10", "$IMG"],
          purpose="The log is on a second disk, with transactions to replay.")
with d.state("JOURNAL-004"):
    docs(d)
    d.again()
    docs2(d)
    d.crash()

# ---- a truncate that was under way

BIG = 4194272256
d = Image("val-truncate-under-way", content={"/cases/REISERFS-VAL-FILE-001/big": [{"offset": 0, "length": 1500, "kind": "content", "identity": "/cases/REISERFS-VAL-FILE-001/big", "at": 0}]}, size="96M", options=["-b", "1024"], log=None, purpose="A file that was being cut to 1500 bytes when the power went: thousands of its items are still in the tree.")
with d.case("FILE-001"):
    d.w("big", ranges=",".join(f"{o}:1024" for o in [0, 1024, *range(64 << 20, BIG - 1024, 64 << 20), BIG - 1024]))
    d.again()
    d.ops("truncate-under-way", "big", 1500, 8)
    d.crash()
