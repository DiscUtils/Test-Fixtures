"""FAT-FILE and FAT-CHAIN: the files' sizes against their chains, and the forms a chain can have (designlib.py)."""
from designlib import forms, vol

NAMES = {12: "FAT12", 16: "FAT16", 32: "FAT32"}
CS = {12: 512, 16: 2048, 32: 512}


def any_cs(text):
    """A rule over the sizes of the three volumes: {n} is n times the cluster size plus what follows."""
    return " | ".join(f"layout.fat_bits={b} & " + text(c) for b, c in CS.items())


# ---- files, by size
for b, c in CS.items():
    im = vol(f"fat-{b}-files", b, tree=False, defer=True, variant=None if b == 12 else str(b), purpose=f"Files of every size against a cluster on {NAMES[b]}; what lies behind a file's end in its last cluster is text.")
    im.w("/GAP.TMP", 6 * c)
    with im.case("FILE-001", "entry.type=file & entry.size=0 & entry.start=0", "start-0-is-error"):
        im.w("EMPTY.TXT", 0)
    for cid, n, rule, how in (                                  # without a rule: what a case that was taken away left
            ("FILE-002", 1, None, ""),
            ("FILE-003", 100, any_cs(lambda c: "entry.size=100 & chain.clusters=1"), "size-from-chain"),
            ("FILE-004", c, None, ""),
            ("FILE-005", c + 1, None, ""),
            ("FILE-006", 3 * c, any_cs(lambda c: f"entry.size={3 * c} & chain.clusters=3"), "cluster-one-more"),
            ("FILE-007", 2 * c + 276, None, ""),
            ("FILE-008", 12 * c + 30, None, ""),
            ("FILE-024", 3 * c - 1, None, "")):
        with im.case(cid, rule, how) if rule else im.left(cid):
            im.w("FILE.BIN", n)
    with im.left("FILE-018"):
        im.vm("truncate", "-s", c + 200, "@/ZEROS.BIN")
    with im.left("FILE-019"):
        im.w("ZEROTAIL.BIN", 3000)
    with im.left("FILE-028"):
        im.w("LONGER.BIN", 128)
        im.vm("truncate", "-s", 3 * c + 464, "@/LONGER.BIN")
    with im.left("FILE-027"):
        im.mk("ONE", "MANY")
        im.w("ONE/A.TXT", 40)
        im.names("MANY", 1, 40 if c == 512 else 90)
    if b < 32:
        with im.case("FILE-015", "entry.type=file & entry.starthi>=1 & layout.fat_bits<=16", "start-high-always"):
            im.w("EA.DAT", c + 9)
            im.ed("set", "entry:@/EA.DAT+starthi", "0x1234")
    if b == 16:
        with im.left("FILE-025"):
            im.w("FIRST.BIN", 2148)
            im.w("LATER.BIN", 3548)
    with im.left("FILE-009"):
        im.pieces(4, c, "A.BIN", "B.BIN")
    with im.left("CHAIN-017"):
        im.w("A.TXT", 100)
    with im.left("CHAIN-018"):
        im.w("C.BIN", 8000)
    with im.left("FILE-011"):
        im.w("LAST.TXT", c - 3)
        im.rm("$MOUNT/GAP.TMP")
        im.ed("move", "@/LAST.TXT", 0, "max-1")
    if b < 32:
        with im.case("FILE-012", "layout.fat_bits<=16 & entry.type=file & entry.start=2 | layout.fat_bits=16 & chain.first_cluster & entry.start>=3 & entry.type=file", "cluster-2-outside"):
            im.w("SECOND.TXT", c - 5)
            im.ed("move", "@/SECOND.TXT", 0, 2)
    with im.case("CHAIN-020", "chain.last_cluster & chain.clusters=1 & entry.type=file | chain.last_cluster & chain.clusters=2 & entry.type=file", "last-cluster-outside", at="/cases/FAT-FILE-011/LAST.TXT", root=True,
                 held="its file is made by the steps before it"):
        pass
    with im.left("FILE-010"):
        im.w("BACK.BIN", 4 * c)
        for k in (3, 2, 1):
            im.ed("move", "@/BACK.BIN", k, "free:0")
    im.ed("mark", "--keep", "/cases/FAT-FILE-019/ZEROTAIL.BIN")

# ---- chains
MARKS = {12: ("ff8", "ffe", "fff"), 16: ("fff8", "fffe", "ffff"), 32: ("ffffff8", "ffffffe", "fffffff")}
for b, c in CS.items():
    im = vol(f"fat-{b}-chains", b, tree=False, defer=True, variant=None if b == 12 else str(b), purpose=f"The values that a FAT entry can hold on {NAMES[b]}: links forward and back, to the first and the last cluster, every end mark, a bad cluster.")
    with im.case("CHAIN-019", "entry.type=file & chain.runs>=3 & chain.backward & chain.clusters=4", "contiguous"):
        im.w("GAP.TMP", 4 * c)
        im.w("PIECES.BIN", 4 * c - 20)
        im.rm("GAP.TMP")
        im.ed("move", "@/PIECES.BIN", 1, "free:3")
        im.ed("move", "@/PIECES.BIN", 2, "free:1")
    with im.left("CHAIN-013"):
        im.w("CHAIN.BIN", 2 * c - 88)
        im.ed("move", "@/CHAIN.BIN", 1, "max-1")
    with im.case("CHAIN-020", None, "last-cluster-outside", at="/cases/FAT-CHAIN-013/CHAIN.BIN", root=True):
        pass
    with im.left("CHAIN-014", root=True):
        im.ed("fat", "free:20", "bad")
    with im.case("CHAIN-016", " | ".join(f"layout.fat_bits={w} & chain.mark={m}" for w, ms in MARKS.items() for m in ms[:2]), "end-is-ff-only"):
        for m in MARKS[b]:
            im.w(f"END{m[-2:].upper()}.BIN", 2 * c)
            im.ed("fat", f"clus:@/END{m[-2:].upper()}.BIN:-1", "0x" + m)
            im.mk(f"DIR{m[-2:].upper()}")                      # a folder's chain is walked to its end mark, a file's only to its size
            im.w(f"DIR{m[-2:].upper()}/A.TXT", 40)
            im.ed("fat", f"clus:@/DIR{m[-2:].upper()}:-1", "0x" + m)
    if b == 12:
        with im.left("CHAIN-025"):
            im.w("FF8.TXT", 512)
            im.w("FFF.TXT", 512)
            im.ed("fat", "clus:@/FF8.TXT:0", "0xff8")
        with im.case("CHAIN-021", "layout.fat_bits=12 & chain.sector_pair & chain.clusters>=300", "fat12-within-sector"):
            im.w("S.BIN", 174080)
    if b == 16:
        with im.case("FILE-012", None, "cluster-2-outside", folder="CHAIN-012"):
            im.w("CHAIN2.BIN", 2 * c - 11)
            im.ed("move", "@/CHAIN2.BIN", 1, 2)
        with im.left("CHAIN-027"):
            im.w("KEPT.TXT", 300)
            im.w("DEL.TXT", 5000)
            im.boot()
            im.rm("DEL.TXT")
    if b == 32:
        with im.case("CHAIN-029", "layout.fat_bits=32 & chain.high & chain.mark=fffffff8", "fat32-end-unmasked"):
            im.w("A.TXT", 512)
            im.w("NEXT.TXT", 512)
            im.mk("DIR")
            im.w("DIR/B.TXT", 40)
            im.ed("fat", "clus:@/A.TXT:-1", "0xFFFFFFF8", "--raw")
            im.ed("fat", "clus:@/DIR:-1", "0xFFFFFFF8", "--raw")
        with im.case("TABLE-016", "layout.fat_bits=32 & chain.high & chain.clusters=3", "fat32-all-32-bits"):
            im.w("RSVD32.BIN", 1500)
            im.ed("fat", "clus:@/RSVD32.BIN:0", "clus:@/RSVD32.BIN:1+805306368", "--raw")
            im.ed("fat", "clus:@/RSVD32.BIN:1", "clus:@/RSVD32.BIN:2+4026531840", "--raw")
        with im.left("CHAIN-011", root=True):
            im.ed("fat", "free:30", "0xF0000000", "--raw")
        with im.left("CHAIN-015", root=True):
            im.ed("fat", "free:22", "0x3FFFFFF7", "--raw")
            im.ed("fat", "free:24", "0xFFFFFFF7", "--raw")
        with im.left("FILE-022"):
            im.w("ACROSS.BIN", 70000)
    with im.left("CHAIN-030"):
        im.w("SHORTER.BIN", 6 * c)
        im.boot()
        im.vm("truncate", "-s", 2 * c, "@/SHORTER.BIN")
    with im.left("CHAIN-032"):
        im.mk("D")
        im.w("F.TXT", 3 * c)
        im.boot()
        im.vm("mv", "@/F.TXT", "@/D/F.TXT")
    if b == 32:
        im.ed("count")
    im.ed("mark")

im = vol("fat-12-last-entries", 12, "-s", 1, "-r", 224, "-a", size="1764352", tree=False, purpose="A chain through the last three clusters of a FAT12 of 3413 entries: the last one has no second entry beside it.")
with im.case("TABLE-013", "layout.fat_bits=12 & chain.last_cluster & chain.clusters=3", "last-cluster-outside fat12-entries-per-sector fat12-pairs-only"):
    im.w("TAIL.BIN", 1500)
    for k, n in enumerate((3, 1, 2)):                          # the last entry is in the middle of the chain: it is read
        im.ed("move", "@/TAIL.BIN", k, f"max-{n}")
for ss, n in ((1024, 682), (2048, 1365), (4096, 2730)):
    im = vol(f"fat-12-entry-over-sectors-{ss}", 12, "-S", ss, "-s", 1, "-r", 512, size=f"{3000 * ss // 1024}K", clusters=ss, variant=None if ss == 1024 else str(ss), purpose=f"A FAT12 entry of which one half lies in the next sector of {ss} bytes.")
    with im.case("TABLE-011", "layout.fat_bits=12 & bpb.sector_size>=1024 & chain.sector_pair", "fat12-within-sector", at="/STRADDLE.BIN", root=True):
        im.w("/STRADDLE.BIN", 3 * ss - 100)
        im.ed("move", "/STRADDLE.BIN", 2, n + 5)
        im.ed("move", "/STRADDLE.BIN", 1, n)
im = vol("fat-16-full", 16, "-s", 1, "-a", size=str((1 + 2 * 16 + 512 // 16 + 4090) * 512), tree=False, purpose="A volume without a free cluster: one file has them all.")
with im.left("CHAIN-023"):
    im.w("FULL.BIN", 4088 * 512)

# ---- states that fsck.fat mends, each on a volume of its own
for b, c in CS.items():
    v = None if b == 12 else str(b)
    im = vol(f"fat-{b}-clusters-past-the-size", b, variant=v, purpose=f"{NAMES[b]}: a file with clusters behind its size, as fallocate leaves them.")
    if b == 16:
        with im.case("DIR-015", None, "size-0-from-chain"):
            im.w("EMPTIED.TXT", 700)
            im.ed("set", "entry:@/EMPTIED.TXT+size", 0)
    with im.case("FILE-029", "entry.type=file & chain.extra>=1", "size-from-chain", at="/README.TXT", root=True):
        im.ed("grow", "/README.TXT", 2)
        if b == 32:
            im.ed("count")
        im.ed("mark")
    if b == 16:
        im = vol("fat-16-rename-stopped", b, variant=v, purpose=f"{NAMES[b]}: a rename that stopped half way: the old and the new entry name one chain.")
        with im.left("CHAIN-034"):
            im.w("OLD.TXT", 4 * c - 9)
            im.w("NEW.TXT", 0)
            im.ed("start", "@/NEW.TXT", "clus:@/OLD.TXT:0")
            im.ed("set", "entry:@/NEW.TXT+size", 4 * c - 9)
        with im.case("CHAIN-035", "entry.type=file & chain.shared", "keyed-by-first-cluster", "two entries of one chain with their own size, attributes and time: a reader that keeps one record for a first cluster shows one of them twice"):
            im.w("ONE.TXT", 1500)
            im.w("TWO.TXT", 0)
            im.ed("start", "@/TWO.TXT", "clus:@/ONE.TXT:0")
            for name, size, attr, time in (("ONE", 1500, "0x20", "0x6000"), ("TWO", 700, "0x21", "0x5000")):
                for field, value in (("size", size), ("attr", attr), ("date", "0x5821"), ("time", time)):
                    im.ed("set", f"entry:@/{name}.TXT+{field}", value)

# ---- sizes at the ends of 32 bits: the clusters are all in the chain, data stands at the beginning, around 2 GiB and at the end
im = vol("fat-32-file-of-4g", 32, "-s", 64, size="4300M", clusters=4096, tree=False, purpose="A file of 4294967295 bytes.")
with im.case("FILE-016", "entry.size=4294967295", "size-signed", root=True):
    im.ed("big", "/:2", "BIG     BIN", 0xFFFFFFFF, "/BIG.BIN", "$SEED", "0:65536", "0x7FFF0000:0x20000", "4294901760:65535")
im.ed("count")
