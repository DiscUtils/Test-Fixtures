"""BOOT, and the DIR, CHAIN and LABEL forms that any volume has: the boot sector, the layout it gives, the root and the label (designlib.py)."""
from designlib import Image, forms, used, vol

COMMON = "the common form: every reader of FAT has to get it, and one that does not reads nothing here"
UNREAD = "no reader needs the field: one that takes something from it, or refuses the volume for it, is wrong"
NO_NAME = ("FAT-VAL-LABEL-001", "boot.label=NO NAME & label.count=0", "no-name-is-a-name")

# ---- the plain volumes
im = vol("fat-val-12-plain", 12, purpose="A 1.44 MB floppy in use, as mkfs.fat and Linux make it.")
im.names(None, 1, 12)
forms(im, ("FAT-VAL-BOOT-005", "boot.bootsig=0x29 & layout.fat_bits=12 | boot.bootsig=0x29 & layout.fat_bits=16", "-", COMMON),
      ("FAT-VAL-CHAIN-012", "bpb.fats=2 & table.copies_same", "fats-is-1"),
      ("FAT-VAL-CHAIN-015", "layout.fat_bits=12 & table.used>=3", "fat12-odd-even-swapped"), ("FAT-VAL-CHAIN-019", "table.media=0xF0 & table.media_fits & layout.fat_bits=12", "media-f8-only"),
      ("FAT-VAL-CHAIN-022", "layout.fat_bits=12 & boot.serial>=65536 | layout.fat_bits=16 & boot.serial>=65536", "flags-on-16"), NO_NAME)
im = vol("fat-val-16-plain", 16, purpose="A FAT16 volume of 16 MiB in use, as mkfs.fat and Linux make it.")
forms(im, NO_NAME,
      ("FAT-VAL-CHAIN-017", "layout.fat_bits=16 & table.used>=1", "-", COMMON), ("FAT-VAL-CHAIN-008", "table.entry0_ones & table.clean", "-", UNREAD),
      ("FAT-VAL-CHAIN-003", "bpb.sectors16>=1 & layout.fat_bits=16 | bpb.sectors16=0 & bpb.sectors32<=65535 & layout.fat_bits=16", "total-32-only"))
im = vol("fat-val-32-plain", 32, purpose="A FAT32 volume of 40 MiB in use, as mkfs.fat and Linux make it.")
forms(im, ("FAT-VAL-BOOT-021", "bpb.fat_length16=0 & bpb.fat_length32>=1", "fatlen-16-only"), NO_NAME,
      ("FAT-VAL-DIR-015", "bpb.root_cluster=2 & bpb.root_entries=0", "-", COMMON),
      ("FAT-VAL-CHAIN-018", "layout.fat_bits=32 & table.high=0 & table.used>=1", "-", COMMON), ("FAT-VAL-BOOT-006", "boot.bootsig=0x29 & layout.fat_bits=32", "label-at-43"),
      ("FAT-VAL-FSINFO-001", "info.valid & info.trail & info.free_right & !info.next_outside", "-", UNREAD))

# ---- floppies: media byte, root and clusters by size
OLD = {160: ["-g", "1/8", "-M", "0xfe", "-r", 64, "-s", 1], 180: ["-g", "1/9", "-M", "0xfc", "-r", 64, "-s", 1], 320: ["-g", "2/8", "-M", "0xff", "-r", 112, "-s", 2]}      # mkfs.fat has no table row for these
MEDIA_RULE = " | ".join(f"bpb.media=0x{m} & layout.fat_bits=12" for m in ("F9", "FA", "FB", "FC", "FD", "FE", "FF"))
for k in (160, 180, 320, 360, 720, 1200):
    im = vol(f"fat-val-12-floppy-{k}k", 12, *OLD.get(k, []), size=f"{k}K", clusters=512, variant=None if k == 360 else f"{k}k", purpose=f"A floppy of {k} KB, with the media byte, root and cluster size that mkfs.fat gives it.")
    forms(im, ("FAT-VAL-BOOT-018", "bpb.root_entries=64 | bpb.root_entries=112 | bpb.root_entries=224 | bpb.root_entries=512", "root-512"),
          ("FAT-VAL-BOOT-020", MEDIA_RULE, "media-f8-only"))
im = vol("fat-val-dir-013", 16, tree=False, purpose="The largest root that whole sectors can give: 65520 entries, 2 MiB.")
with im.case("FAT-VAL-DIR-013", "bpb.root_entries=65520", "root-512", root=True):          # mkfs.fat -r takes no such number; the data begins behind the root
    im.ed("fill", "data:/cases:0+0", 2048, "0")
    im.ed("delete", "/cases")
    im.ed("set", "bpb+root_entries", 65520)
used(im)


def short_root(slug, cid, rule, mistakes, entries, args, purpose):
    """A root whose entries end inside a sector: written with the entries of whole sectors, which gives the same layout, then the field is set."""
    im = vol(slug, 12, *args, readonly=True, refuses=True, purpose=purpose)
    im.src("README.TXT", 1500)
    im.src("A long name.txt", 700)
    im.host("mcopy", "-i", "$IMG", "$SRC/README.TXT", "$SRC/A long name.txt", "::")
    with im.case(cid, rule, mistakes, root=True):
        im.ed("set", "bpb+root_entries", entries)


short_root("fat-val-dir-019", "FAT-VAL-DIR-019", "bpb.root_entries=17 | bpb.root_entries=511", "root-entries-rounded-up", 17, ["-r", 32],
           "A root of 17 entries, as mkfs.fat -r makes it: they end inside a sector, and Linux refuses the volume.")

# ---- clusters, sectors, copies, reserved sectors
im = vol("fat-val-boot-015", 16, "-s", 128, size="320M", clusters=2048, variant="s128", purpose="FAT16 with 128 sectors to a cluster.")
forms(im, ("FAT-VAL-BOOT-015", " | ".join(f"bpb.sec_per_clus={1 << i}" for i in range(8)), "cluster-signed", ""))
with im.left("FAT-FILE-021"):
    for n, z in (("A", 512 * 128), ("B", 512 * 128 + 1), ("C", 768 * 128)):
        im.w(f"{n}.DAT", z)
im = vol("fat-val-boot-041", 16, "-S", 4096, "-s", 128, size="2560M", clusters=4096, variant="4096", purpose="Clusters of 512 KiB: 128 sectors of 4096 bytes.")
with im.case("FAT-VAL-BOOT-041", "layout.cluster_bytes>=131072", "cluster-signed sector-512", root=True):
    im.w("/PATTERN.BIN", 600000)
im = vol("fat-val-boot-014", 32, "-S", 4096, size="320M", clusters=4096, variant="4096", purpose="FAT32 with sectors of 4096 bytes: FSInfo and the backup are counted in them.")
forms(im, ("FAT-VAL-BOOT-014", "bpb.sector_size=1024 | bpb.sector_size=2048 | bpb.sector_size=4096", "sector-512"))
im = vol("fat-val-boot-017", 12, "-f", 1, purpose="FAT12 with a single FAT.")
forms(im, ("FAT-VAL-BOOT-017", "bpb.fats=1 | bpb.fats=2", "fats-is-2"))
im = vol("fat-val-chain-013", 16, "-f", 3, purpose="FAT16 with 3 FATs.")
forms(im, ("FAT-VAL-CHAIN-013", "bpb.fats>=3", "fats-is-2 two-fats-only"))
for n, size in ((2, None), (65535, "48M")):
    im = vol(f"fat-val-16-reserved-{n}", 16, "-a", "-R", n, size=size, variant=None if n == 2 else str(n), purpose=f"FAT16 whose first FAT lies behind {n} reserved sectors.")
    forms(im, ("FAT-VAL-BOOT-016", "bpb.reserved>=2", "reserved-is-1 reserved-1-on-16"))
im = vol("fat-val-boot-022", 16, purpose="A volume whose sectors per track and heads are 0.")
with im.case("FAT-VAL-BOOT-022", "bpb.secs_track=0 & bpb.heads=0 | bpb.secs_track=65535 & bpb.heads=65535", "chs-needed", root=True):
    im.ed("put", "bpb+secs_track", "00000000")
im = vol("fat-val-16-hidden-sectors", 16, "-h", 2048, "-D", 255, purpose="A volume that says it begins at sector 2048 of its disk, and an odd drive number.")
forms(im, ("FAT-VAL-BOOT-023", "bpb.hidden=2048 | bpb.hidden=4294967295", "hidden-added"))
im = vol("fat-val-boot-034", 16, purpose="A volume that ends before its disk does; the sectors behind it hold text.")
with im.case("FAT-VAL-BOOT-034", "layout.disk_tail>=1", "total-from-disk", root=True):
    im.ed("sectors", 40000)
im = vol("fat-val-boot-042", 12, purpose="A volume that is larger than its disk; what is in use lies on the disk.")
with im.case("FAT-VAL-BOOT-042", "layout.disk_tail<=-1", "total-within-disk", root=True):
    im.ed("set", "bpb+sectors16", 2976)
im = vol("fat-val-boot-019", 12, "-s", 2, purpose="A volume whose last sector is no whole cluster.")
forms(im, ("FAT-VAL-BOOT-019", "layout.lost_sectors>=1 & layout.fat_bits=12", "clusters-rounded-up"))
im = vol("fat-val-boot-057", 12, purpose="Both sector counts are given, and the 32-bit one is another.")
with im.case("FAT-VAL-BOOT-057", "bpb.sectors16>=1 & bpb.sectors32>=1", "total-32-first", root=True):
    im.ed("set", "bpb+sectors32", 2000)
im = vol("fat-val-16-only-32-bit-count", 16, variant="32-bit", purpose="FAT16 below 65536 sectors whose count is in the 32-bit field.")
with im.case("FAT-VAL-CHAIN-003", None, "total-16-only", root=True, held="the plain volume has the 16-bit count, this one the 32-bit one: both are the case"):
    im.ed("set", "bpb+sectors32", 32768)
    im.ed("set", "bpb+sectors16", 0)

# ---- the type by the count
im = vol("fat-val-12-4084-clusters", 12, "-s", 1, "-r", 512, "-a", size=str(4141 * 512), purpose="The most clusters that FAT12 can have, 4084; a file ends in the last one.")
im.ed("move", "/README.TXT", 2, 4085)
forms(im, ("FAT-VAL-BOOT-024", "layout.clusters=4084 & layout.fat_bits=12", "fat12-below-4078 last-cluster-outside"))
with im.case("FAT-VAL-FILE-008", "chain.last_cluster & entry.type=file", "last-cluster-outside", root=True, at="/README.TXT"):
    pass
im = vol("fat-val-chain-001", 16, "-s", 1, size="3M", purpose="The fewest clusters that make a volume FAT16, 4085.")
with im.case("FAT-VAL-CHAIN-001", "layout.clusters=4085 & layout.fat_bits=16", "fat12-up-to-4086 last-cluster-outside", root=True):
    im.ed("clusters", 4085)
    im.ed("move", "/README.TXT", 2, 4086)
im = vol("fat-val-boot-025", 16, "-s", 1, "-a", size=str((1 + 512 + 32 + 65524) * 512), clusters=512, purpose="The most clusters that FAT16 can have, 65524; a file ends in the last one.")
im.ed("move", "/README.TXT", 2, 65525)
forms(im, ("FAT-VAL-BOOT-025", "layout.clusters=65524 & layout.fat_bits=16", "last-cluster-outside"))
im = vol("fat-val-chain-002", 32, purpose="FAT32 with 65525 clusters, the fewest that the specification gives it.")
with im.case("FAT-VAL-CHAIN-002", "layout.clusters=65525 & layout.fat_bits=32", "fat16-up-to-65526", root=True):
    im.ed("clusters", 65525)
    im.ed("count")
im = vol("fat-val-boot-026", 32, size="8M", purpose="FAT32 by its fields with the clusters of a FAT16 volume.")
forms(im, ("FAT-VAL-BOOT-026", "layout.fat_bits=32 & layout.clusters<=65524", "fat32-by-count"))
im = vol("fat-val-boot-028", 12, readonly=True, purpose="A volume of one single cluster, which a file fills.")
with im.case("FAT-VAL-BOOT-028", "layout.clusters=1", "last-cluster-outside", root=True):
    im.src("ONLY.TXT", 512)
    im.host("mcopy", "-i", "$IMG", "$SRC/ONLY.TXT", "::")
    im.ed("clusters", 1)
with im.left("FAT-CHAIN-002", root=True):
    im.ed("set", "bpb+hidden", 0)
im = vol("fat-val-boot-027", 32, "-s", 1, "-a", "-R", 33, size="136314891K", purpose="FAT32 with 268435445 clusters: the last one has the highest number below the bad mark, and a file ends in it.")
im.ed("move", "/README.TXT", 2, 0x0FFFFFF6)
forms(im, ("FAT-VAL-BOOT-027", "layout.clusters=268435445 & layout.fat_bits=32", "last-cluster-outside"))
im = vol("fat-val-boot-040", 32, "-s", 1, "-a", "-R", 32, size="136314891K", purpose="FAT32 with 268435446 clusters, the most there are: the last one has the number of the bad mark.")
with im.case("FAT-VAL-BOOT-040", "layout.clusters=268435446 & layout.fat_bits=32 & chain.last_cluster", "last-cluster-outside"):
    im.w("LAST.TXT", 400)
    im.ed("move", "@/LAST.TXT", 0, 0x0FFFFFF7)
im = vol("fat-val-chain-010", 32, "-s", 1, "-a", "-R", 32, size="136314891K", purpose="FAT32 with 268435446 clusters: a chain leads to the last one, whose number is the bad mark.")
with im.case("FAT-VAL-CHAIN-010", "layout.clusters=268435446 & chain.short", "short-chain-is-end"):
    im.w("CHAIN.BIN", 1024)
    im.ed("move", "@/CHAIN.BIN", 1, 0x0FFFFFF7)
im = vol("fat-val-boot-043", 32, "-s", 128, size="1200G", clusters=2048, purpose="FAT32 of more than 2^31 sectors.")
with im.case("FAT-VAL-BOOT-043", "bpb.sectors32>=2147483648", "total-signed sector-number-signed fat-first-64m", held="the format command makes the volume; the edits place a file in it"):
    im.w("HIGH.BIN", 150000)
    for k, n in enumerate((19658390, 19658399, 19658395)):     # behind sector 2^31, the last cluster among them; their FAT entries lie behind 64 MiB
        im.ed("move", "@/HIGH.BIN", k, n)

# ---- the FAT32 fields
im = vol("fat-chk-boot-033", 32, variant="0001", purpose="FAT32 of version 0.1, which no writer makes.")
with im.case("FAT-CHK-BOOT-033", "bpb.version>=1", "version-checked", root=True):
    im.ed("set", "bpb+version", "0x0001")
    im.ed("set", "bkboot+version", "0x0001")
with im.left("FAT-BPB-046", root=True):                         # the same two edits a second time
    im.ed("set", "bpb+version", "0x0001")
    im.ed("set", "bkboot+version", "0x0001")
im = vol("fat-val-boot-032", 32, purpose="The FAT32 flags name an active FAT that the volume does not have.")
with im.case("FAT-VAL-BOOT-032", "bpb.mirror_off", "active-fat-by-flags", root=True):
    im.ed("set", "bpb+flags", "0x0082")
    im.ed("set", "bkboot+flags", "0x0082")
im = vol("fat-val-boot-036", 32, variant="oem", purpose="The backup boot sector has another OEM name than the boot sector.")
with im.case("FAT-VAL-BOOT-036", "backup.is_boot & !backup.same", "-", UNREAD, root=True):
    im.ed("put", "bpb+3", "4652444f53352e31")

# ---- the older forms of the boot sector
for n, cid, at, slug, b, extra, rule, mistakes in (
        (26, "FAT-VAL-BOOT-030", 24, "fat-val-boot-030", 12, [], "bpb.secs_track=0x9090 & bpb.sectors32=0x90909090", "total-32-first"),
        (28, "FAT-VAL-BOOT-031", 36, "fat-val-boot-031", 16, ["-h", 63], "boot.bootsig=0x90 & bpb.sectors16=0 & layout.fat_bits=16", "bootsig-needed")):
    im = vol(slug, b, *extra, size="40M" if b == 16 else None, purpose=f"A boot sector as {'DOS 2.0' if n == 26 else 'DOS 3.31'} wrote it: its fields end at byte {at}, boot code follows.")
    with im.case(cid, rule, mistakes, root=True):
        im.ed("fill", at, 62 - at, "0x90")
DOS1 = [{"text": '"fact": "volume_id"', "reason": "the driver takes the layout from its own table and no serial number: it gives 0; the dump reads the bytes of a boot sector that has no such field"},
        {"text": "reader word of FAT-VAL-BOOT-029: warn-continue", "reason": "the driver says `This looks like a DOS 1.x volume; assuming default BPB values` and goes on"}]
for k, jump in ((160, "eb3c90"), (360, "eb3c90"), (360, "e93b00")):
    v = f"{k}k" + ("-e9" if jump[0] == "e" and jump[1] == "9" else "")
    fl = {160: (1, 64, "0xfe"), 360: (2, 112, "0xfd")}[k]      # sectors to a cluster, root entries, FAT ID
    im = vol(f"fat-val-12-no-bpb-{v}", 12, "-s", fl[0], "-r", fl[1], "-a", "-M", fl[2], size=f"{k}K", clusters=512, mount=["dos1xfloppy"], kernel_warnings_expected=True, accepted=DOS1, variant=None if v == "360k" else v, purpose=f"A DOS 1 floppy of {k} KB: no BPB, the layout follows from the size.")
    with im.case("FAT-VAL-BOOT-029", "boot.no_bpb", "no-bpb-refused", root=True):
        im.ed("fill", 11, 25, "0")
        im.ed("put", 0, jump)


# ---- boot sector bytes
def edited(slug, b, cid, rule, mistakes, *edits, shows="", purpose="", variant=None, **k):
    held = k.pop("held", None)
    im = vol(slug, b, *k.pop("args", ()), purpose=purpose, variant=variant, **k)
    with im.case(cid, rule, mistakes, shows, root=True, held=held):
        for e in edits:
            im.ed(*e)
    return im


edited("fat-val-boot-001", 12, "FAT-VAL-BOOT-001", "boot.jump_form=e9", "jump-eb-only", ("put", 0, "e93b00"), purpose="A boot sector that begins with the long jump E9.")
im = vol("fat-val-boot-004", 16, "--mbr=y", purpose="FAT16 whose boot sector is a partition table too, with one entry for the volume itself.")
forms(im, ("FAT-VAL-BOOT-004", "boot.sig55 & boot.code>=40 & layout.fat_bits=16", "mbr-first"))
edited("fat-val-boot-007", 16, "FAT-VAL-BOOT-007", "boot.bootsig=0x28 & layout.fat_bits=16", "serial-needs-29 bootsig-needed", ("put", 38, "28"), ("fill", 43, 19, "0"),
       purpose="The older extended boot signature 0x28: a serial number, but no label and no type text.")
im = Image("fat-val-boot-008", None, ["mkfs.fat", "--invariant", "-i", "0", "-F", "16", "-s", "4", "$IMG"], "16M", purpose="The serial number 0x00000000.")
im.base = "16"
used(im)
forms(im, ("FAT-VAL-BOOT-008", "boot.serial=0 | boot.serial=0xFFFFFFFF", "serial-0-is-none"))
for slug, b, t, h, mistakes, variant in (("fat-val-12-type-text-fat16", 12, "FAT16", "4641543136202020", "type-by-text", None),
                                         ("fat-val-16-type-text-zeros", 16, "zeros", "00" * 8, "type-text-is-type", "zeros")):
    edited(slug, b, "FAT-VAL-BOOT-011", "boot.sig55 & !boot.fstype_fits", mistakes, ("put", 54, h), purpose=f"FAT{b} whose type text says something else: {t}.", variant=variant)
im = vol("fat-chk-boot-059", 16, tree=False, purpose="A boot sector without 55 AA at its end.")
used(im, 512)
with im.case("FAT-CHK-BOOT-059", "!boot.sig55 & bpb.sector_size=512 & layout.fat_bits=16", "needs-55aa", root=True):
    im.ed("put", 510, "0000")
edited("fat-dmg-chain-023", 32, "FAT-DMG-CHAIN-023", "!table.media_fits & table.entry0_ones", "media-matches-fat0", ("fat", 0, "0x0FFFFFF7"),
       purpose="FAT[0] does not repeat the media byte, as mkfs.fat before 4.0 left it.")


# ---- refused by Linux
def refused(slug, b, cid, rule, mistakes, *edits, purpose="", variant=None, args=(), size=None, **k):
    im = vol(slug, b, *args, size=size, readonly=True, purpose=purpose, variant=variant, refuses=True, **k)
    with im.case(cid, rule, mistakes, root=True):
        im.src("README.TXT", 1500)
        im.src("A long name.txt", 700)
        im.host("mcopy", "-i", "$IMG", "$SRC/README.TXT", "$SRC/A long name.txt", "::")
        for e in edits:
            im.ed(*e)
    return im


refused("fat-chk-boot-035", 12, "FAT-CHK-BOOT-035", "bpb.media>=0xF1 & bpb.media<=0xF7", "media-any", ("put", 21, "f1"), ("put", 512, "f1"), ("put", 512 + 9 * 512, "f1"), purpose="The media byte 0xF1, which no disk has.")
im = vol("fat-dmg-boot-038", 12, "-s", 128, "-a", size="16M", readonly=True, refuses=True, purpose="No sectors per cluster, FreeDOS's way to say 256: two files lie in clusters of 128 KiB.")
with im.case("FAT-DMG-BOOT-038", "bpb.sec_per_clus=0", "cluster-any", root=True):
    im.ed("file", "/:0", "README  TXT", 1500, "/README.TXT", "$SEED")                # in cluster 2, which begins at the same place in both sizes
    im.ed("file", "/:1", "BIG     BIN", 140000, "/BIG.BIN", "$SEED")                # clusters 3 to 5 of 64 KiB
    for k, n in ((2, 6), (1, 5), (0, 4)):                                           # 4 to 6 of 64 KiB are 3 and the first half of 4 of 128 KiB
        im.ed("move", "/BIG.BIN", k, n)
    im.ed("start", "/BIG.BIN", 3)
    for n, x in ((3, 4), (4, "0xFFF"), (5, 0), (6, 0)):
        im.ed("fat", n, x)
    im.ed("put", 13, "00")
refused("fat-dmg-boot-037", 32, "FAT-DMG-BOOT-037", "table.entry0=0 & info.empty & backup.sector=6", "free-link-is-end", ("fill", "sector:1+0", 512, "0"), ("fill", "sector:6+0", 1024, "0"),
        ("fill", "sector:32+0", 2 * 630 * 512, "0"), purpose="A format that stopped behind the boot sector: no FAT, no FSInfo, no backup.")
im = refused("fat-dmg-chain-024", 32, "FAT-DMG-CHAIN-024", "bpb.reserved=7 & table.entry0=0x41615252", "second-fat", args=("-R", 7), purpose="The first FAT begins with a copy of FSInfo and of the sectors behind it, which mlabel wrote one sector too far.")
with im.case("FAT-DMG-CHAIN-024", root=True):
    im.host("mlabel", "-i", "$IMG", "::TESTLABEL")
