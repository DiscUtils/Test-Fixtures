"""Images whose cases are log trees: what fsync wrote before the machine stopped. A reader has to apply them or to say that it does not. Imported by make-designs.py."""
from designlib import Image

SUB = ("btrfs", "subvolume")


def names():
    im = Image("btrfs-log-names", purpose="folders, renames, links and removals that are in the log alone",
               content={"/cases/BTRFS-LOG-005/d/f1": [], "/cases/BTRFS-LOG-007/n/k": None, "/cases/BTRFS-LOG-019/t2": [{"offset": 0, "length": 4096, "kind": "content", "identity": "/cases/BTRFS-LOG-019/t"}]})
    new = lambda *a: im.vm("touch", *["@" + n for n in a])  # noqa: E731
    mk = lambda *a: im.vm("mkdir", *["@" + n for n in a])  # noqa: E731
    c = {"LOG-005": "Shows the committed folder, or names that open nothing for want of the hashed entry. Right: `f1`, empty, and the folder `s`.",
         "LOG-007": "Applies the logged inode whole: mode 0600; or skips it whole: `h` keeps 8192 bytes. Right: mode 0644; `f` 8192 bytes, `h` 5000; two links each; no `n`.",
         "LOG-015": "Adds the new name and keeps the old one, or shows the old one alone. Right: d/b and e/f, each once.",
         "LOG-016": "Shows the old file under the name, or the name twice. Right: `x` and `p` with the new bytes, `x2` with the old ones and one link.",
         "LOG-017": "Takes the logged entries for the whole folder, `g` alone. Right: seven of the old names and `g`.",
         "LOG-018": "Takes the folder's size from the log, 4, or leaves the committed one, 8. Right: 20.",
         "LOG-019": "Takes the link count of the committed or of the logged inode, or keeps a removed name. Right: as many as there are names: f 2, s 2, r 1, t 2, u 1, k 1, m/big 71.",
         "LOG-021": "Looks for a parent in the committed tree alone: a/b/c/f is missing. Right: every folder of the chain, and n/o2."}
    # what is committed
    with im.case("LOG-005", c["LOG-005"]):
        mk("/d")
    with im.case("LOG-007", c["LOG-007"]):
        im.w("/f", 8192)
        im.w("/h", 8192)
        im.vm("chmod", "0644", "@/f", "@/h")
        mk("/d")
    with im.case("LOG-015", c["LOG-015"]):
        mk("/d", "/e")
        im.w("/d/a", 4096)
        im.w("/d/c", 4096)
    with im.case("LOG-016", c["LOG-016"]):
        im.w("/x", 8192)
        im.vm("ln", "@/x", "@/x2")
        im.w("/p", 8192)
    with im.case("LOG-017", c["LOG-017"]):
        mk("/d")
        new(*[f"/d/f{k:02}" for k in range(1, 10)])
    with im.case("LOG-018", c["LOG-018"]):
        mk("/d")
        new("/d/a1", "/d/a2")
    with im.case("LOG-019", c["LOG-019"]):
        mk("/d", "/e", "/m")
        for n in ("/f", "/s", "/r", "/d/n", "/m/big"):
            im.w(n, 4096)
        im.vm("ln", "@/r", "@/r2")
        im.vm("$FSOP", "link-many", "@/m/big", "@/m", "--count", 70, "--name-len", 255)
        for n in "tu":
            im.w("/" + n, 4096)
            im.vm("ln", "@/" + n, f"@/{n}2")
        mk("/d/s")
        im.w("/d/s/x", 4096)
        im.vm("ln", "@/d/s/x", "@/k")
    with im.case("LOG-021", c["LOG-021"]):
        mk("/p")
        im.w("/p/o", 4096)
    im.sync()
    im.reopen()
    # what the log holds
    with im.case("LOG-005", ""):
        im.w("/d/f1", 4096)
        mk("/d/s")
        im.fsync("/d")
    with im.case("LOG-007", ""):
        im.vm("chmod", "0600", "@/f", "@/h")
        im.vm("truncate", "-s", 5000, "@/h")
        im.vm("ln", "@/f", "@/d/g")
        im.vm("ln", "@/h", "@/d/i")
        mk("/n")
        im.vm("ln", "@/f", "@/n/k")
        im.fsync("/d")
    with im.case("LOG-015", ""):
        im.vm("mv", "@/d/a", "@/d/b")
        im.fsync("/d/b")
        im.vm("chmod", "0600", "@/d/c")
        im.fsync("/d/c")
        im.vm("mv", "@/d/c", "@/e/f")
        im.fsync("/e/f")
    with im.case("LOG-016", ""):
        im.w("/z", 8192, stream=1)
        im.vm("mv", "@/z", "@/x")
        im.fsync("/x")
        im.vm("rm", "@/p")
        im.w("/p", 8192, stream=1, version=2)
        im.fsync("/p")
    with im.case("LOG-017", ""):
        im.vm("rm", "@/d/f03", "@/d/f07")
        new("/d/g")
        im.fsync("/d")
    with im.case("LOG-018", ""):
        im.vm("rm", "@/d/a1")
        im.fsync("/d")
        im.w("/d/hhhhhhhh", 4096)
        im.fsync("/d/hhhhhhhh")
    with im.case("LOG-019", ""):
        im.vm("rm", "@/r2")
        im.fsync("/r")
        im.vm("ln", "@/f", "@/e/g")
        im.fsync("/f")
        im.vm("ln", "@/s", "@/s2")
        im.fsync("/s")
        im.vm("rm", "@/t2")
        im.fsync("/t")
        im.vm("rm", "@/u2")
        im.vm("setfattr", "-n", "user.t", "-v", "1", "@/u")
        im.fsync("/u")
        im.vm("rm", "-r", "@/d/n", "@/d/s")
        im.fsync("/d")
        im.vm("setfattr", "-n", "user.t", "-v", "1", "@/m/big")
        im.fsync("/m/big")
    with im.case("LOG-021", ""):
        mk("/a", "/a/b", "/a/b/c")
        im.w("/a/b/c/f", 65536)
        im.fsync("/a/b/c/f")
        mk("/n")
        im.vm("ln", "@/p/o", "@/n/o2")
        im.fsync("/p/o")
    im.crash(*c)


def large():
    # in a small volume the replaced log blocks fill the metadata chunk, and the driver commits in the middle
    im = Image("btrfs-log-large", size="4G", purpose="logs of many subvolumes, and one of many files: the log root tree and a log tree have two levels")
    with im.case("LOG-002", "Reads a log's root block as a leaf, or its first leaf alone: files are missing. Right: 40 files s*/f and 100 files m/f*."):
        for k in range(1, 41):
            im.vm(*SUB, "create", f"@/s{k:02}")
        im.vm("mkdir", "@/m")
    with im.case("LOG-003", "Applies the first log alone, or one subvolume's items to another. Right: a/f and b/f, both inode 257, each with its own bytes."):
        im.vm(*SUB, "create", "@/a")
        im.vm(*SUB, "create", "@/b")
    im.sync()
    with im.case("LOG-003", ""):
        im.w("/a/f", 8192)
        im.w("/b/f", 8192, stream=1)
        im.fsync("/a/f", "/b/f")
    with im.case("LOG-002", ""):
        for k in range(1, 41):
            im.w(f"/s{k:02}/f", 4096)
        im.fsync(*[f"/s{k:02}/f" for k in range(1, 41)])
        im.vm("$FSOP", "fill", "@/m", "--count", 100, "--size", 4096, "--seed", "$SEED", "--identity-root", "/m")
        im.fsync(*[f"/m/f{k:02}" for k in range(100)])
    im.crash("LOG-002", "LOG-003")


def edited():
    im = Image("btrfs-log-edited", purpose="logs that a reader has to pass over in part: of a subvolume that is gone, a name without an inode, an unlinked inode",
               content={"/cases/BTRFS-LOG-004/b/f": None, "/cases/BTRFS-LOG-006/d/f1": [], "/cases/BTRFS-LOG-008/f": [{"offset": 0, "length": 65536, "kind": "content", "identity": "/cases/BTRFS-LOG-008/f"}]})
    with im.case("LOG-006", "Adds the name: it opens nothing, or the committed `k1` is gone. Right: `k1` as committed, `f1` empty, the folder `s`."):
        im.vm("mkdir", "@/d")
        im.w("/d/k1", 4096)
    with im.case("LOG-008", "Applies the items of an inode without links: other bytes behind 4 KiB. Right: `f` as it was committed, 64 KiB."):
        im.w("/f", 65536)
    with im.case("LOG-004", "Refuses the volume, or shows files of a subvolume that is not there. Right: a/f, and `b` empty."):
        im.vm(*SUB, "create", "@/a")
        im.vm(*SUB, "create", "@/b")
    im.sync()
    im.reopen()
    with im.case("LOG-006", ""):
        im.w("/d/f1", 4096)
        im.vm("mkdir", "@/d/s")
        im.fsync("/d")
    with im.case("LOG-008", ""):
        im.w("/f", ranges="4096:4096", version=2)
        im.fsync("/f")
    with im.case("LOG-004", ""):
        im.w("/a/f", 8192)
        im.w("/b/f", 8192, stream=1)
        im.fsync("/a/f", "/b/f")
    im.crash("LOG-006", "LOG-008", "LOG-004")
    with im.case("LOG-006"):
        im.ed("data of (259, 96, 3) of the log of 5", "location.objectid@0", "u64 9999", "data of (259, 96, 3) of the log of 5", "name@30", "6b 31")
    with im.case("LOG-008"):
        im.ed("data of (262, 1, 0) of the log of 5", "nlink@40", "u32 0")
    with im.case("LOG-004"):
        im.ed("header of (-6, 132, 257) of the log root", "key.offset@9", "u64 300")


names()
large()
edited()
