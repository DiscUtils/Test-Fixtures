"""FAT-FILE and FAT-CHAIN: the files' sizes against their chains, and the forms a chain can have (designlib.py)."""
from designlib import forms, vol

COMMON = "the common form: every reader of FAT has to get it"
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
    for cid, n, rule, how, shows in (
            ("FILE-002", 1, any_cs(lambda c: "entry.size=1 & chain.clusters=1"), "size-from-chain", ""),
            ("FILE-003", 100, any_cs(lambda c: "entry.size=100 & chain.clusters=1"), "size-from-chain", ""),
            ("FILE-004", c, any_cs(lambda c: f"entry.size={c} & chain.clusters=1"), "cluster-one-more", ""),
            ("FILE-005", c + 1, any_cs(lambda c: f"entry.size={c + 1} & chain.clusters=2"), "size-from-chain", ""),
            ("FILE-006", 3 * c, any_cs(lambda c: f"entry.size={3 * c} & chain.clusters=3"), "cluster-one-more", ""),
            ("FILE-007", 2 * c + 276, any_cs(lambda c: f"entry.size={2 * c + 276} & chain.clusters=3"), "size-from-chain", ""),
            ("FILE-008", 12 * c + 30, any_cs(lambda c: f"entry.size={12 * c + 30} & chain.runs=1"), "-", COMMON),
            ("FILE-024", 3 * c - 1, any_cs(lambda c: f"entry.size={3 * c - 1} & chain.clusters=3"), "size-from-chain", "")):
        with im.case(cid, rule, how, shows):
            im.w("FILE.BIN", n)
    with im.case("FILE-018", any_cs(lambda c: f"entry.size={c + 200} & chain.clusters=2"), "-", "a reader that takes zeros for a hole, or for the end, gives another size or an error",
                 note="partial: no fact says that the data is zeros"):
        im.vm("truncate", "-s", c + 200, "@/ZEROS.BIN")
    with im.case("FILE-019", any_cs(lambda c: "entry.size=3000 & chain.clusters=" + str(-(-3000 // c))), "size-from-chain", note="partial: no fact says that the slack is zeros"):
        im.w("ZEROTAIL.BIN", 3000)
    with im.case("FILE-028", any_cs(lambda c: f"entry.size={3 * c + 464} & chain.clusters=4"), "-", "a reader that takes the zeros behind the old end for a hole, or for the end, gives another size or an error",
                 note="partial: no fact says that the file was made longer"):
        im.w("LONGER.BIN", 128)
        im.vm("truncate", "-s", 3 * c + 464, "@/LONGER.BIN")
    with im.case("FILE-027", "entry.type=dir & entry.size=0 & chain.clusters>=2", "dir-size-field no-chain-behind-first"):
        im.mk("ONE", "MANY")
        im.w("ONE/A.TXT", 40)
        im.names("MANY", 1, 40 if c == 512 else 90)
    if b < 32:
        with im.case("FILE-015", "entry.type=file & entry.starthi>=1 & layout.fat_bits<=16", "start-high-always"):
            im.w("EA.DAT", c + 9)
            im.ed("set", "entry:@/EA.DAT+starthi", "0x1234")
    if b == 16:
        with im.case("FILE-025", "layout.fat_bits=16 & entry.size=2148 | layout.fat_bits=16 & entry.size=3548", "size-from-chain"):
            im.w("FIRST.BIN", 2148)
            im.w("LATER.BIN", 3548)
    with im.case("FILE-009", "entry.type=file & chain.runs>=3", "contiguous"):
        im.pieces(4, c, "A.BIN", "B.BIN")
    with im.case("CHAIN-017", any_cs(lambda c: "entry.size=100 & chain.clusters=1"), "size-from-chain"):
        im.w("A.TXT", 100)
    with im.case("CHAIN-018", any_cs(lambda c: f"entry.size=8000 & chain.runs=1 & chain.clusters={-(-8000 // c)}"), "-", COMMON):
        im.w("C.BIN", 8000)
    with im.case("FILE-011", "chain.last_cluster & chain.clusters=1 & entry.type=file", "last-cluster-outside"):
        im.w("LAST.TXT", c - 3)
        im.rm("$MOUNT/GAP.TMP")
        im.ed("move", "@/LAST.TXT", 0, "max-1")
    if b < 32:
        with im.case("FILE-012", "layout.fat_bits<=16 & entry.type=file & entry.start=2", "cluster-2-outside"):
            im.w("SECOND.TXT", c - 5)
            im.ed("move", "@/SECOND.TXT", 0, 2)
    with im.case("CHAIN-020", "chain.last_cluster & chain.clusters=1 & entry.type=file | chain.last_cluster & chain.clusters=2 & entry.type=file", "last-cluster-outside", at="/cases/FAT-FILE-011/LAST.TXT", root=True,
                 held="the same file is the case of FAT-FILE-011"):
        pass
    with im.case("FILE-010", "entry.type=file & chain.clusters=4 & chain.backward & chain.runs=4", "contiguous"):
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
    with im.case("CHAIN-013", "entry.type=file & chain.last_cluster & chain.clusters=2", "last-cluster-outside"):
        im.w("CHAIN.BIN", 2 * c - 88)
        im.ed("move", "@/CHAIN.BIN", 1, "max-1")
    with im.case("CHAIN-020", None, "last-cluster-outside", at="/cases/FAT-CHAIN-013/CHAIN.BIN", root=True):
        pass
    with im.case("CHAIN-014", "table.bad>=1", "bad-is-free", root=True):
        im.ed("fat", "free:20", "bad")
    with im.case("CHAIN-016", " | ".join(f"layout.fat_bits={w} & chain.mark={m}" for w, ms in MARKS.items() for m in ms[:2]), "end-is-ff-only"):
        for m in MARKS[b]:
            im.w(f"END{m[-2:].upper()}.BIN", 2 * c)
            im.ed("fat", f"clus:@/END{m[-2:].upper()}.BIN:-1", "0x" + m)
            im.mk(f"DIR{m[-2:].upper()}")                      # a folder's chain is walked to its end mark, a file's only to its size
            im.w(f"DIR{m[-2:].upper()}/A.TXT", 40)
            im.ed("fat", f"clus:@/DIR{m[-2:].upper()}:-1", "0x" + m)
    if b == 12:
        with im.case("CHAIN-025", "layout.fat_bits=12 & chain.clusters=1 & chain.mark=ff8", "end-ff-only-whole", "a reader that knows one end mark only, and walks the chain to it, gives an error for one of the two"):
            im.w("FF8.TXT", 512)
            im.w("FFF.TXT", 512)
            im.ed("fat", "clus:@/FF8.TXT:0", "0xff8")
        with im.case("CHAIN-021", "layout.fat_bits=12 & chain.sector_pair & chain.clusters>=300", "fat12-within-sector"):
            im.w("S.BIN", 174080)
    if b == 16:
        with im.case("CHAIN-012", "layout.fat_bits=16 & chain.first_cluster & entry.start>=3 & entry.type=file", "cluster-2-outside"):
            im.w("CHAIN2.BIN", 2 * c - 11)
            im.ed("move", "@/CHAIN2.BIN", 1, 2)
        with im.case("CHAIN-027", "layout.fat_bits=16 & dir.deleted>=1", "deleted-shown"):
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
        with im.case("CHAIN-011", "table.high_free>=1", "fat32-all-32-bits", root=True):
            im.ed("fat", "free:30", "0xF0000000", "--raw")
        with im.case("CHAIN-015", "table.bad>=2 & table.high>=3", "fat32-all-32-bits", root=True):
            im.ed("fat", "free:22", "0x3FFFFFF7", "--raw")
            im.ed("fat", "free:24", "0xFFFFFFF7", "--raw")
        with im.case("FILE-022", "layout.fat_bits=32 & entry.type=file & chain.fat_sectors>=2", "fat-sector-lost"):
            im.w("ACROSS.BIN", 70000)
    with im.case("CHAIN-030", any_cs(lambda c: f"entry.size={2 * c} & chain.clusters=2"), "-", "the clusters behind the new end still hold the old bytes: a reader that goes on in them shows these",
                 note="partial: no fact says that the file was longer"):
        im.w("SHORTER.BIN", 6 * c)
        im.boot()
        im.vm("truncate", "-s", 2 * c, "@/SHORTER.BIN")
    with im.case("CHAIN-032", "entry.type=dir & dir.deleted>=1 & dir.entries>=1", "deleted-shown"):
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
with im.case("CHAIN-023", "layout.fat_bits=16 & table.full", "last-cluster-outside", "a reader that has no answer to a volume without free clusters shows an error"):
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
    im = vol(f"fat-{b}-rename-stopped", b, variant=v, purpose=f"{NAMES[b]}: a rename that stopped half way: the old and the new entry name one chain.")
    with im.case("CHAIN-034", "entry.type=file & chain.shared", "shared-refused", "both names give the same bytes: a reader that takes the second for damage shows less"):
        im.w("OLD.TXT", 4 * c - 9)
        im.w("NEW.TXT", 0)
        im.ed("start", "@/NEW.TXT", "clus:@/OLD.TXT:0")
        im.ed("set", "entry:@/NEW.TXT+size", 4 * c - 9)
    if b == 16:
        with im.case("CHAIN-035", "entry.type=file & chain.shared", "keyed-by-first-cluster", "two entries of one chain with their own size, attributes and time: a reader that keeps one record for a first cluster shows one of them twice"):
            im.w("ONE.TXT", 1500)
            im.w("TWO.TXT", 0)
            im.ed("start", "@/TWO.TXT", "clus:@/ONE.TXT:0")
            for name, size, attr, time in (("ONE", 1500, "0x20", "0x6000"), ("TWO", 700, "0x21", "0x5000")):
                for field, value in (("size", size), ("attr", attr), ("date", "0x5821"), ("time", time)):
                    im.ed("set", f"entry:@/{name}.TXT+{field}", value)
im = vol("fat-16-lost-chain", 16, purpose="Two clusters in use that no entry names, as a stopped write leaves them.")
with im.case("CHAIN-028", "layout.fat_bits=16 & table.lost>=2 & table.lost_chains=1", "free-from-chains", "no name leads there: a reader sees it in the free count only", root=True):
    im.ed("fat", "free:0", "free:1")
    im.ed("fat", "free:0", "0xFFFF")
im = vol("fat-32-bad-mark-ff0", 32, purpose="The bad mark 0x0FFFFFF0 that FreeDOS writes, on a cluster of no file.")
with im.case("CHAIN-031", "layout.fat_bits=32 & table.reserved>=1", "free-from-chains", "no name leads there: a reader sees it in the free count only", root=True):
    im.ed("fat", "free:20", "0x0FFFFFF0")
    im.ed("count")

# ---- sizes at the ends of 32 bits: the clusters are all in the chain, data stands at the beginning, around 2 GiB and at the end
for slug, b, args, size, files in (("fat-32-file-of-4g", 32, ["-s", 64], "4300M", [("FILE-016", "entry.size=4294967295", 0xFFFFFFFF, "BIG     BIN")]),
                                   ("fat-32-file-of-4g-less-2", 32, ["-s", 64], "4300M", [("FILE-026", "entry.size=4294967294", 0xFFFFFFFE, "BIG     BIN")]),
                                   ("fat-16-file-of-2g", 16, ["-s", 128], "2100M", [("FILE-017", "entry.size=2147483647 | entry.size=2147483648", 0x80000000, "TWOGIB  BIN")]),
                                   ("fat-32-file-of-2g", 32, ["-s", 64], "4300M", [("FILE-017", None, 0x80000000, "TWOGIB  BIN"), ("FILE-017", None, 0x7FFFFFFF, "LESS    BIN")])):
    im = vol(slug, b, *args, size=size, clusters=4096, tree=False, variant="32" if slug == "fat-32-file-of-2g" else None, purpose=f"A file of {' and one of '.join(str(f[2]) for f in files)} bytes.")
    for k, (cid, rule, n, name) in enumerate(files):
        with im.case(cid, rule, "size-signed" if n >> 31 else "-", "" if n >> 31 else COMMON, root=True):
            ranges = [r for r in ("0:65536", "0x7FFF0000:0x20000" if n > 0x80010000 else None, f"{(n & ~0xFFFF) - (0 if n & 0xFFFF else 0x10000)}:{n & 0xFFFF or 0x10000}") if r]
            im.ed("big", f"/:{2 + k}", name, n, "/" + name[:8].strip() + ".BIN", "$SEED", *ranges)
    if b == 32:
        im.ed("count")
