"""FAT-DIR and FAT-ROOT: folders, their entries and chains, and the root of each type (designlib.py)."""
from designlib import SERIAL, Image, used

g = Image("fat-12-folders", "12", purpose="Folders of one and of several clusters, full, with deleted entries, in pieces and deep, on FAT12 with 512-byte clusters.")
with g.case("DIR-002", "dir.slots=16 & !dir.end", "end-marker-needed", "the folder ends with its chain and no reader needs an end marker; one that asks for it must not fail"):
    g.mk("D1")
    g.names("D1", 1, 14, "F%02d.TXT")
with g.case("DIR-003", "dir.deleted=2 & dir.files=1 & dir.deleted_first", "deleted-is-end deleted-shown"):
    for x in "ABC":
        g.w(f"{x}.TXT", 500 + ord(x))
    g.vm("sync")
    g.rm("A.TXT", "C.TXT")
with g.case("DIR-005", "dir.level=3 & dir.dot & dir.dotdot_right & dir.dotdot_start>=2", "dots-shown"):
    g.mk("D1", "D1/SUB")
    g.w("D1/SUB/INSIDE.TXT", 505)
with g.case("DIR-007", "dir.dot & !dir.dots_like_entry & dir.dot_date=0x5021", "dir-time-from-dot"):
    g.mk("D1")
    g.w("D1/INSIDE.TXT", 507)
    for a in ("0", "1"):
        for f, v in (("date", 0x5021), ("time", 0x6000), ("adate", 0x5021)):
            g.ed("set", f"dir:@/D1:{a}+{f}", hex(v))
with g.case("DIR-008", "entry.type=dir & chain.clusters=1 & entry.size=0", "dir-size-field"):
    g.mk("D1")
    g.w("D1/INSIDE.TXT", 508)
with g.case("DIR-009", "chain.clusters=2 & dir.files=15", "no-chain-behind-first"):
    g.mk("D1")
    g.names("D1", 1, 15, "F%02d.TXT")
with g.case("DIR-012", "dir.level=3 & dir.dotdot_start>=2", "dots-shown"):
    g.mk("A", "A/B")
    g.w("A/B/INSIDE.TXT", 512)
with g.case("DIR-016", "lfn.over_clusters=2 & lfn.valid", "long-set-in-cluster"):
    g.mk("D")
    g.names("D", 1, 13, "F%02d.TXT")
    g.w("D/LongFileName.txt", 516)
with g.case("DIR-018", "dir.dirs=3 & dir.files=1 & dir.deleted=1", "deleted-shown"):
    g.mk("A", "B", "C", "D", "A/S")
    g.w("X.TXT", 518)
    g.vm("rmdir", "@/D")
with g.case("DIR-022", "entry.type=dir & chain.clusters=2 & chain.runs=2", "contiguous no-chain-behind-first"):
    g.mk("D1")
    g.w("X.BIN", 522)
    g.names("D1", 1, 15, "F%02d.TXT")
with g.case("DIR-023", "dir.level=22 & dir.dotdot_right", "path-64-most", "a reader with a limit to its depth, or a path of a fixed length, stops before the last folder"):
    p = "D01"
    g.mk(p)
    for i in range(2, 21):
        p += f"/D{i:02}"
        g.mk(p)
    g.w(p + "/DEEPEST.TXT", 523)
with g.case("DIR-024", "dir.files=3 & dir.plain=3 & !dir.deleted_live", "-", "the order of the listing is that of the slots: ZETA, ALPHA, MIKE"):
    for i, x in enumerate(("ZETA", "ALPHA", "MIKE")):
        g.w(x, 524 + i)
with g.case("DIR-025", "dir.entries=0 & dir.deleted=3", "deleted-shown"):
    for x in "ABC":
        g.w(f"{x}.TXT", 525 + ord(x))
    g.vm("sync")
    g.rm("A.TXT", "B.TXT", "C.TXT")
with g.case("DIR-029", "dir.live_behind_end=1 & dir.used=15 & chain.clusters=2", "zero-is-free"):
    g.mk("D1")
    g.names("D1", 1, 15, "F%02d.TXT")
    g.ed("fill", "dir:@/D1:15", 32, "0")

im = Image("fat-12-root-end-marker", "12", purpose="A live entry in the root behind an entry that begins with 0x00.")
with im.case("DIR-001", "dir.live_behind_end>=1 & dir.level=0", "zero-is-free", root=True):
    im.w("REAL.TXT", 501)
    im.w("SPARE.TXT", 0)
    im.w("GHOST.TXT", 0)
    im.ed("fill", "entry:/SPARE.TXT", 32, "0")

im = Image("fat-12-root-reused-slot", "12", purpose="A root whose first slot was used again: the stored order is not that of creation.")
with im.case("DIR-026", "dir.level=0 & dir.files=3 & dir.deleted=0", "-", "the order of the listing is that of the slots: D.TXT before B.TXT and C.TXT", root=True):
    for x in "ABC":
        im.w(f"{x}.TXT", 526 + ord(x))
    im.vm("sync")
    im.rm("A.TXT")
    im.w("D.TXT", 530)

im = Image("fat-12-root-all-deleted", "12", readonly=True, purpose="A root whose every slot is deleted: no end marker anywhere, and nothing in it.")
with im.case("DIR-027", "dir.level=0 & dir.deleted=224 & !dir.end", "deleted-shown", root=True):
    im.src("OLD.TXT", 500)
    im.host("mcopy", "-i", "$IMG", "$SRC/OLD.TXT", "::OLD.TXT")
    im.ed("fat", "clus:/OLD.TXT:0", "0")
    n = 1
    while n < 224:
        im.ed("copy", "root+0", f"root+{32 * n}", 32 * min(n, 224 - n))
        n *= 2
    im.ed("erase", "/:0", 224)

im = Image("fat-12-folder-deleted-kept", "12", purpose="A deleted folder whose entry and clusters are as they were: only the first byte of its name is gone.")
with im.case("DIR-004", "dir.deleted=1 & dir.level=2", "deleted-shown"):
    im.mk("D1")
    im.w("D1/INSIDE.TXT", 504)
    im.w("STAYS.TXT", 505)
    im.ed("delete", "@/D1", "--keep")

g = Image("fat-32-folders", "32", purpose="Folders on FAT32: the root is a chain too, and the . and .. entries have a high word.")
with g.case("DIR-006", "dir.level=1 & dir.dotdot_start=0 & dir.dotdot_right", "dotdot-root-cluster", "a reader that follows .. must take 0 for the root's chain", root=True):
    g.mk("D1")
    g.w("D1/INSIDE.TXT", 506)
with g.case("DIR-015", "entry.size=0 & entry.start=0 & entry.type=file | entry.size=0 & entry.start>=1 & entry.type=file", "start-0-is-error", "an empty file: no reader reads a cluster for it"):
    g.w("E.TXT", 0)
with g.case("DIR-017", "dir.dots_like_entry & entry.times_same & entry.date=0x5821", "-", "the times of . and .. are those of the folder's own entry: nothing differs"):
    g.mk("D")
    g.w("D/INSIDE.TXT", 517)
    for f, v in (("date", "0x5821"), ("time", "0x6000"), ("cdate", "0x5821"), ("adate", "0x5821")):       # not the clock's: whether they fall together is chance
        g.ed("set", f"entry:@/D+{f}", v)
        for n in range(2 if f in ("date", "time") else 0):
            g.ed("set", f"dir:@/D:{n}+{f}", v)
with g.case("DIR-021", "entry.ctime_cs=0 & entry.adate=0 & !lfn.valid & entry.cdate>=1", "access-0-is-written"):
    g.w("F.TXT", 521)
    g.ed("set", "entry:@/F.TXT+ctime_cs", "0")
    g.ed("set", "entry:@/F.TXT+adate", "0")

im = Image("fat-32-root-deleted-then-end", "32", readonly=True, purpose="A root whose first entry is deleted and whose second is the end marker, before live entries and slots.")
with im.case("DIR-019", "dir.level=0 & dir.deleted=1 & dir.used=1 & dir.live_behind_end>=2", "zero-is-free", root=True):
    for i, x in enumerate(("X.TXT", "Y.TXT", "Long file name.txt")):
        im.src(x, 0)
        im.host("mcopy", "-i", "$IMG", f"$SRC/{x}", "::")
    im.ed("put", "root+0", "e5")
    im.ed("put", "root+32", "00")

im = Image("fat-32-dotdot-names-root", "32", purpose="A folder of the root whose .. entry holds the root's cluster 2 where 0 belongs.")
with im.case("DIR-031", "dir.level=1 & dir.dotdot_start=2", "dotdot-checked", "Linux does not read the .. of a folder it lists; a reader that takes only 0 for the root fails there", root=True):
    im.mk("D1")
    im.w("D1/INSIDE.TXT", 531)
    im.ed("set", "dir:/D1:1+start", "2")

for ss in (512, 1024, 2048, 4096):
    im = Image(f"fat-16-sector-{ss}", None, ["mkfs.fat", *SERIAL, "-F", "16", "-S", str(ss), "-s", "1", "$IMG"], f"{max(8, 8 * ss // 512)}M", variant=None if ss == 512 else str(ss),
               purpose=f"Folders and files on FAT16 with sectors of {ss} bytes, one to a cluster.")
    im.base = "16"
    used(im, ss)
    with im.case("DIR-011", " | ".join(f"dir.slots={s // 16} & entry.type=dir" for s in (512 * 1, 1024, 2048, 4096)).replace("dir.slots=32", "dir.slots=32"), "sector-512" if ss > 512 else "no-chain-behind-first"):
        im.mk("D")
        im.names("D", 1, ss // 32 + 3)
    if ss > 512:
        with im.case("FILE-023", "bpb.sector_size>=1024 & entry.size>=1025", "sector-512"):
            im.w("F.DAT", ss + 100)

im = Image("fat-16-ea-handle", "16", purpose="The high word of a first cluster set on FAT16, as OS/2 leaves its extended attributes' handle there.")
with im.case("DIR-013", "entry.starthi=0x1234 & entry.start>=2 & entry.type=file", "start-high-always"):
    im.w("F.TXT", 513)
    im.ed("set", "entry:@/F.TXT+starthi", "0x1234")

im = Image("fat-16-hidden-with-dot", "16", mtype="msdos", mount=["dotsOK=yes"], purpose="A hidden file on a mount as msdos with dotsOK=yes: its name gets a dot in front.")
with im.case("DIR-020", "entry.attr.hidden & entry.name_hex=4620202020202020545854", "hidden-skipped"):
    im.w("F.TXT", 520)
    im.w("SEEN.TXT", 521)
    im.ed("set", "dir:@:2+attr", "0x22")

im = Image("fat-32-clusters-above-64k", None, ["mkfs.fat", *SERIAL, "-F", "32", "-s", "1", "$IMG"], "48M", purpose="Files and folders whose clusters lie above 65535: the high word of the first cluster counts.")
im.base = "32"
with im.case("DIR-014", "chain.over_64k & entry.type=file & entry.starthi=1", "start-low-16 fat32-low-16"):
    im.w("LOW.TXT", 2000)
    im.w("F.TXT", 1514)
    for k, n in enumerate((0x10002, 0x10003, 0x10006)):
        im.ed("copy", f"data:@/F.TXT:{k}", f"cluster:{n}", 512)
    for k in (2, 1, 0):
        im.ed("fat", f"clus:@/F.TXT:{k}", "0")
    for a, b in ((0x10002, 0x10003), (0x10003, 0x10006), (0x10006, "eoc")):
        im.ed("fat", a, b)
    im.ed("start", "@/F.TXT", 0x10002)
with im.case("DIR-028", "chain.over_64k & dir.dot & entry.type=dir", "start-low-16"):
    im.mk("D", "D/E")
    im.w("D/E/INSIDE.TXT", 528)
    im.w("D/BESIDE.TXT", 529)
    for path, n in (("D/E", 0x10101), ("D", 0x10100)):
        im.ed("copy", f"dir:@/{path}:0", f"cluster:{n}", 512)
        im.ed("fat", f"clus:@/{path}:0", "0")
        im.ed("fat", n, "eoc")
        im.ed("start", f"@/{path}", n)
        im.ed("set", f"dir:@/{path}:0+start", n & 0xFFFF)
        im.ed("set", f"dir:@/{path}:0+starthi", 1)
    im.ed("set", "dir:@/D/E:1+start", 0x100)
    im.ed("set", "dir:@/D/E:1+starthi", 1)
with im.case("FILE-013", "entry.starthi=1 & entry.startlo>=1 & entry.type=file", "start-low-16"):
    im.w("SPLIT.BIN", 512)
    im.ed("copy", "data:@/SPLIT.BIN:0", "cluster:0x10005", 512)
    im.ed("fat", "clus:@/SPLIT.BIN:0", "0")
    im.ed("fat", 65541, "eoc")
    im.ed("start", "@/SPLIT.BIN", 65541)
with im.case("FILE-014", "entry.starthi=1 & entry.startlo=0 & entry.type=file", "start-low-16"):
    im.w("HIGHONLY.BIN", 512)
    im.ed("copy", "data:@/HIGHONLY.BIN:0", "cluster:65536", 512)
    im.ed("fat", "clus:@/HIGHONLY.BIN:0", "0")
    im.ed("fat", 65536, "eoc")
    im.ed("start", "@/HIGHONLY.BIN", 65536)
