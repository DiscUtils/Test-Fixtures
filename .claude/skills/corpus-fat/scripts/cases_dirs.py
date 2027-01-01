"""DIR: folders, their entries and chains, and the root of each type (designlib.py)."""
from designlib import SERIAL, Image

g = Image("fat-val-12-folders", "12", purpose="Folders of one and of several clusters, full, with deleted entries, in pieces and deep, on FAT12 with 512-byte clusters.")
with g.case("FAT-VAL-DIR-002", "dir.slots=16 & !dir.end", "end-marker-needed", "the folder ends with its chain and no reader needs an end marker; one that asks for it must not fail"):
    g.mk("D1")
    g.names("D1", 1, 14, "F%02d.TXT")
with g.case("FAT-VAL-DIR-003", "dir.deleted=2 & dir.files=1 & dir.deleted_first", "deleted-is-end deleted-shown"):
    for x in "ABC":
        g.w(f"{x}.TXT", 500 + ord(x))
    g.vm("sync")
    g.rm("A.TXT", "C.TXT")
with g.case("FAT-VAL-DIR-004", "dir.level=3 & dir.dot & dir.dotdot_right & dir.dotdot_start>=2", "dots-shown"):
    g.mk("D1", "D1/SUB")
    g.w("D1/SUB/INSIDE.TXT", 505)
with g.case("FAT-VAL-DIR-005", "dir.dot & !dir.dots_like_entry & dir.dot_date=0x5021", "dir-time-from-dot"):
    g.mk("D1")
    g.w("D1/INSIDE.TXT", 507)
    for a in ("0", "1"):
        for f, v in (("date", 0x5021), ("time", 0x6000), ("adate", 0x5021)):
            g.ed("set", f"dir:@/D1:{a}+{f}", hex(v))
with g.left("FAT-DIR-008"):
    g.mk("D1")
    g.w("D1/INSIDE.TXT", 508)
with g.case("FAT-VAL-DIR-006", "chain.clusters=2 & dir.files=15", "no-chain-behind-first"):
    g.mk("D1")
    g.names("D1", 1, 15, "F%02d.TXT")
with g.left("FAT-DIR-012"):
    g.mk("A", "A/B")
    g.w("A/B/INSIDE.TXT", 512)
with g.left("FAT-DIR-016"):
    g.mk("D")
    g.names("D", 1, 13, "F%02d.TXT")
    g.w("D/LongFileName.txt", 516)
with g.left("FAT-DIR-018"):
    g.mk("A", "B", "C", "D", "A/S")
    g.w("X.TXT", 518)
    g.vm("rmdir", "@/D")
with g.case("FAT-VAL-DIR-009", "entry.type=dir & chain.clusters=2 & chain.runs=2", "contiguous no-chain-behind-first"):
    g.mk("D1")
    g.w("X.BIN", 522)
    g.names("D1", 1, 15, "F%02d.TXT")
with g.left("FAT-DIR-023"):
    p = "D01"
    g.mk(p)
    for i in range(2, 21):
        p += f"/D{i:02}"
        g.mk(p)
    g.w(p + "/DEEPEST.TXT", 523)
with g.left("FAT-DIR-024"):
    for i, x in enumerate(("ZETA", "ALPHA", "MIKE")):
        g.w(x, 524 + i)
with g.left("FAT-DIR-025"):
    for x in "ABC":
        g.w(f"{x}.TXT", 525 + ord(x))
    g.vm("sync")
    g.rm("A.TXT", "B.TXT", "C.TXT")
with g.case("FAT-VAL-DIR-010", "dir.live_behind_end=1 & dir.used=15 & chain.clusters=2", "zero-is-free"):
    g.mk("D1")
    g.names("D1", 1, 15, "F%02d.TXT")
    g.ed("fill", "dir:@/D1:15", 32, "0")

im = Image("fat-val-dir-001", "12", purpose="A live entry in the root behind an entry that begins with 0x00.")
with im.case("FAT-VAL-DIR-001", "dir.live_behind_end>=1 & dir.level=0", "zero-is-free", root=True):
    im.w("REAL.TXT", 501)
    im.w("SPARE.TXT", 0)
    im.w("GHOST.TXT", 0)
    im.ed("fill", "entry:/SPARE.TXT", 32, "0")




im = Image("fat-dmg-dir-012", "32", purpose="A folder of the root whose .. entry holds the root's cluster 2 where 0 belongs.")
with im.case("FAT-DMG-DIR-012", "dir.level=1 & dir.dotdot_start=2", "dotdot-checked", "Linux does not read the .. of a folder it lists; a reader that takes only 0 for the root fails there", root=True):
    im.mk("D1")
    im.w("D1/INSIDE.TXT", 531)
    im.ed("set", "dir:/D1:1+start", "2")



im = Image("fat-val-32-clusters-above-64k", None, ["mkfs.fat", *SERIAL, "-F", "32", "-s", "1", "$IMG"], "48M", purpose="Files and folders whose clusters lie above 65535: the high word of the first cluster counts.")
im.base = "32"
with im.case("FAT-VAL-DIR-008", "chain.over_64k & entry.type=file & entry.starthi=1", "start-low-16 fat32-low-16"):
    im.w("LOW.TXT", 2000)
    im.w("F.TXT", 1514)
    for k, n in enumerate((0x10002, 0x10003, 0x10006)):
        im.ed("copy", f"data:@/F.TXT:{k}", f"cluster:{n}", 512)
    for k in (2, 1, 0):
        im.ed("fat", f"clus:@/F.TXT:{k}", "0")
    for a, b in ((0x10002, 0x10003), (0x10003, 0x10006), (0x10006, "eoc")):
        im.ed("fat", a, b)
    im.ed("start", "@/F.TXT", 0x10002)
with im.left("FAT-DIR-028"):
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
with im.left("FAT-FILE-013"):
    im.w("SPLIT.BIN", 512)
    im.ed("copy", "data:@/SPLIT.BIN:0", "cluster:0x10005", 512)
    im.ed("fat", "clus:@/SPLIT.BIN:0", "0")
    im.ed("fat", 65541, "eoc")
    im.ed("start", "@/SPLIT.BIN", 65541)
with im.case("FAT-VAL-FILE-005", "entry.starthi=1 & entry.startlo=0 & entry.type=file", "start-low-16"):
    im.w("HIGHONLY.BIN", 512)
    im.ed("copy", "data:@/HIGHONLY.BIN:0", "cluster:65536", 512)
    im.ed("fat", "clus:@/HIGHONLY.BIN:0", "0")
    im.ed("fat", 65536, "eoc")
    im.ed("start", "@/HIGHONLY.BIN", 65536)
