"""FAT-BPB, FAT-BOOT, FAT-ROOT, FAT-LABEL and FAT-STATE: the boot sector, the layout it gives, the root and the label (designlib.py)."""
from designlib import SERIAL, Image, forms, used, vol

COMMON = "the common form: every reader of FAT has to get it, and one that does not reads nothing here"
UNREAD = "no reader needs the field: one that takes something from it, or refuses the volume for it, is wrong"

# ---- the plain volumes
im = vol("fat-12-plain", 12, purpose="A 1.44 MB floppy in use, as mkfs.fat and Linux make it.")
im.names(None, 1, 12)
forms(im, ("BPB-001", "bpb.sector_size=512", "-", COMMON), ("BPB-004", "bpb.reserved=1 & layout.fat_bits=12 | bpb.reserved=1 & layout.fat_bits=16", "-", COMMON),
      ("BPB-009", "bpb.sectors16>=1 & bpb.sectors32=0", "total-32-only"), ("BPB-013", "bpb.media=0xF0", "media-f8-only"),
      ("BPB-015", "bpb.fat_length16>=1 & layout.fat_bits=12 | bpb.fat_length16>=1 & layout.fat_bits=16", "fatlen-32-first"),
      ("BOOT-001", "boot.jump_form=eb & layout.fat_bits=12 | boot.jump_form=eb & layout.fat_bits=16", "-", COMMON),
      ("BOOT-005", "boot.oem=mkfs.fat | boot.oem=MTOO4050", "-", UNREAD), ("BOOT-007", "boot.sig55 & bpb.sector_size=512", "-", COMMON),
      ("BOOT-009", "boot.code>=40", "-", UNREAD), ("BOOT-013", "boot.bootsig=0x29 & layout.fat_bits=12 | boot.bootsig=0x29 & layout.fat_bits=16", "-", COMMON),
      ("BOOT-020", "boot.fstype_fits", "-", UNREAD), ("TABLE-001", "bpb.fats=2 & table.copies_same", "fats-is-1"),
      ("TABLE-009", "bpb.reserved=1 & layout.fat_bits=12 | bpb.reserved=1 & layout.fat_bits=16", "-", COMMON),
      ("TABLE-012", "layout.fat_bits=12 & table.used>=3", "fat12-odd-even-swapped"), ("TABLE-018", "table.media=0xF0 & table.media_fits & layout.fat_bits=12", "media-f8-only"),
      ("TABLE-026", "layout.fat_bits=12 & boot.serial>=65536 | layout.fat_bits=16 & boot.serial>=65536", "flags-on-16"),
      ("CHAIN-010", "table.free>=1 & table.used>=1", "-", "the free clusters hold the text of nobody: a reader that comes to one shows it"),
      ("LABEL-001", "boot.label=NO NAME & label.count=0", "no-name-is-a-name"), ("BOOT-025", "boot.label=NO NAME & label.count=0 | boot.label=TESTLBL & label.is_boot", "no-name-is-a-name"),
      ("ROOT-009", "layout.root_sectors>=1 & vol.dirs>=1", "root-region-as-cluster"), ("ROOT-010", "layout.root_sectors>=1 & bpb.fats=1 | layout.root_sectors>=1 & bpb.fats=2", "fats-is-1"),
      ("STATE-001", "boot.state=0 & boot.bootsig=0x29", "-", COMMON))
im = vol("fat-12-entry-1-of-7ff", 12, purpose="FAT[1] of a FAT12 volume is 0x7FF: the bit that says dirty on FAT16 means nothing here.")
with im.case("STATE-014", "layout.fat_bits=12 & table.entry1=0x7FF", "dirty-from-fat12", root=True):
    im.ed("fats", 1, 1, "0x7FF")
im = vol("fat-16-plain", 16, purpose="A FAT16 volume of 16 MiB in use, as mkfs.fat and Linux make it.")
forms(im, ("BPB-012", "bpb.media=0xF8", "-", COMMON), ("LABEL-001", "boot.label=NO NAME & label.count=0", "no-name-is-a-name"), ("ROOT-001", "bpb.root_entries=512", "root-224"), ("TABLE-005", "layout.fat_spare_sectors=0 & layout.fat_bits<=16 & !layout.fat_too_short", "-", COMMON),
      ("TABLE-014", "layout.fat_bits=16 & table.used>=1", "-", COMMON), ("TABLE-017", "table.entry0_ones & table.media=0xF8 & table.media_fits", "-", UNREAD),
      ("TABLE-020", "table.entry1=0xFFFF | table.entry1=0x0FFFFFFF | table.entry1=0xFFF", "-", UNREAD), ("CHAIN-024", "table.entry0_ones & table.clean", "-", UNREAD),
      ("BPB-042", " | ".join(f"bpb.root_entries={n}" for n in (64, 112, 224, 240, 512)), "root-224"),
      ("CHAIN-007", "bpb.sectors16>=1 & layout.fat_bits=16 | bpb.sectors16=0 & bpb.sectors32<=65535 & layout.fat_bits=16", "total-32-only"))
im = vol("fat-32-plain", 32, purpose="A FAT32 volume of 40 MiB in use, as mkfs.fat and Linux make it.")
forms(im, ("BPB-010", "bpb.sectors16=0 & bpb.sectors32>=65536", "total-16-only"), ("BPB-016", "bpb.fat_length16=0 & bpb.fat_length32>=1", "fatlen-16-only"),
      ("LABEL-001", "boot.label=NO NAME & label.count=0", "no-name-is-a-name"), ("ROOT-012", "layout.fat_bits=32 & label.slot=0 | layout.fat_bits=32 & label.count=0", "no-name-is-a-name"), ("BPB-030", "bpb.flags=0 & layout.fat_bits=32", "-", COMMON),
      ("BPB-034", "bpb.backup_sector=6 & backup.same", "-", UNREAD), ("ROOT-006", "bpb.root_cluster=2 & bpb.root_entries=0", "-", COMMON),
      ("TABLE-007", "bpb.fat_length16=0 & bpb.fat_length32>=1 & bpb.reserved>=2", "reserved-is-1"), ("TABLE-008", "layout.fat_bits=32 & layout.fat_spare>=1", "free-over-fat"),
      ("TABLE-015", "layout.fat_bits=32 & table.high=0 & table.used>=1", "-", COMMON), ("TABLE-021", "layout.fat_bits=32 & table.ends~fffffff", "end-is-ff-only"),
      ("TABLE-022", "bpb.flags=0 & layout.fat_bits=32", "-", COMMON), ("BOOT-003", "boot.jump=eb5890", "jump-3c-only"), ("BOOT-014", "boot.bootsig=0x29 & layout.fat_bits=32", "label-at-43"),
      ("BOOT-017", "boot.serial=0x1234ABCD & boot.bootsig=0x29", "serial-at-39"), ("FSINFO-001", "info.valid & info.trail & info.free_right & !info.next_outside", "-", UNREAD),
      ("FSINFO-010", "backup.info & !backup.info_same", "info-backup-trusted"), ("CHAIN-022", "info.free_right & vol.objects>=1", "-", "the count in FSInfo is that of the FAT: a reader may take either"))

im = vol("fat-32-info-copy-same", 32, purpose="The copy of FSInfo behind the backup boot sector is byte for byte the FSInfo in use: it was copied after the last unmount, for Linux keeps only the first up to date.")
with im.case("FSINFO-011", "backup.info & backup.info_same", "-", "no reader needs the copy: one that refuses the volume because a second FSInfo is there shows nothing of it. Both hold the same numbers, so one that takes them from the copy is right here (FAT-FSINFO-010 shows it)", root=True):
    im.ed("copy", "sector:1+0", "sector:7+0", 512)

# ---- floppies: media byte, root and clusters by size
OLD = {160: ["-g", "1/8", "-M", "0xfe", "-r", 64, "-s", 1], 180: ["-g", "1/9", "-M", "0xfc", "-r", 64, "-s", 1], 320: ["-g", "2/8", "-M", "0xff", "-r", 112, "-s", 2]}      # mkfs.fat has no table row for these
SIZES = {160: "fe", 180: "fc", 320: "ff", 360: "fd", 720: "f9", 1200: "f9", 2880: "f0"}
FLOPPY_RULE = " | ".join(f"layout.fat_bits=12 & bpb.sectors16={2 * k} & layout.disk_tail=0" for k in (*SIZES, 1440))
MEDIA_RULE = " | ".join(f"bpb.media=0x{m} & layout.fat_bits=12" for m in ("F9", "FA", "FB", "FC", "FD", "FE", "FF"))
for k, media in SIZES.items():
    im = vol(f"fat-12-floppy-{k}k", 12, *OLD.get(k, []), size=f"{k}K", clusters=512, variant=None if k == 360 else f"{k}k", purpose=f"A floppy of {k} KB, with the media byte, root and cluster size that mkfs.fat gives it.")
    forms(im, ("BPB-024", FLOPPY_RULE, "media-f8-only"), ("ROOT-002", "layout.root_sectors=14 | layout.root_sectors=7 | layout.root_sectors=4", "root-512"),
          ("BPB-007", "bpb.root_entries=64 | bpb.root_entries=112 | bpb.root_entries=224 | bpb.root_entries=512", "root-512"))
    if media != "f0":
        forms(im, ("BPB-014", MEDIA_RULE, "media-f8-only"), ("TABLE-019", MEDIA_RULE.replace("bpb.media", "table.media"), "media-f8-only"))
for media in ("fa", "fb"):
    im = vol(f"fat-12-media-{media}", 12, "-M", "0x" + media, variant=media, purpose=f"A 1.44 MB volume with media byte 0x{media.upper()}.")
    forms(im, ("BPB-014", MEDIA_RULE, "media-f8-only"), ("TABLE-019", None, "media-f8-only"))
im = vol("fat-12-root-64", 12, "-r", 64, variant="64", purpose="A floppy whose root has 64 entries.")
forms(im, ("BPB-042", None, "root-224"), ("BPB-007", None, "root-512"))
im = vol("fat-12-root-240", 12, "-r", 240, variant="240", purpose="A floppy whose root has 240 entries, 15 sectors.")
forms(im, ("BPB-042", None, "root-224"), ("ROOT-003", "bpb.root_entries=240", "root-512"))
im = vol("fat-12-root-16", 12, "-r", 16, tree=False, purpose="A root of one sector: 16 entries.")
with im.case("ROOT-013", "bpb.root_entries=16 & layout.root_sectors=1", "root-224 root-512", root=True):
    im.w("/README.TXT", 1500)
    im.w("/Long name.txt", 700)
for n in (1024, 2048):
    im = vol(f"fat-16-root-{n}", 16, "-r", n, variant=None if n == 1024 else str(n), purpose=f"A root of {n} entries.")
    forms(im, ("BPB-008", "bpb.root_entries>=1024 & layout.fat_bits=16", "root-512"))
im = vol("fat-16-root-65520", 16, tree=False, purpose="The largest root that whole sectors can give: 65520 entries, 2 MiB.")
with im.case("ROOT-004", "bpb.root_entries=65520", "root-512", root=True):                 # mkfs.fat -r takes no such number; the data begins behind the root
    im.ed("fill", "data:/cases:0+0", {"16": 2048, "32": 512}[im.base], "0")
    im.ed("delete", "/cases")
    im.ed("set", "bpb+root_entries", 65520)
used(im)


def short_root(slug, cid, rule, mistakes, entries, args, purpose, variant=None, size=None):
    """A root whose entries end inside a sector: written with the entries of whole sectors, which gives the same layout, then the field is set."""
    im = vol(slug, 12, *args, size=size, readonly=True, variant=variant, refuses=True, purpose=purpose)
    im.src("README.TXT", 1500)
    im.src("A long name.txt", 700)
    im.host("mcopy", "-i", "$IMG", "$SRC/README.TXT", "$SRC/A long name.txt", "::")
    with im.case(cid, rule, mistakes, root=True):
        im.ed("set", "bpb+root_entries", entries)


for n in (17,):                                                 # 511 shows the same mistake
    short_root(f"fat-12-root-{n}", "ROOT-015", "bpb.root_entries=17 | bpb.root_entries=511", "root-entries-rounded-up", n, ["-r", -(-n // 16) * 16],
               f"A root of {n} entries, as mkfs.fat -r makes it: they end inside a sector, and Linux refuses the volume.", None if n == 17 else str(n))
for ss, kb, n in ((1024, 360, 112),):                           # 2048 and 4096 show the same mistake
    short_root(f"fat-12-sector-{ss}-root", "ROOT-017", "bpb.sector_size>=1024 & bpb.root_entries=224 & layout.fat_bits=12 | bpb.sector_size>=1024 & bpb.root_entries=112 & layout.fat_bits=12",
               "root-entries-rounded-up", n, ["-S", ss, "-r", -(-n * 32 // ss) * ss // 32], f"A floppy that mkfs.fat -S {ss} makes: the usual {n} entries of its root end inside a sector, and Linux refuses the volume.",
               None if ss == 2048 else str(ss), f"{kb}K")

# ---- clusters, sectors, copies, reserved sectors
FILE21 = "layout.cluster_bytes=512 & entry.size=768 | layout.cluster_bytes=32768 & entry.size=49152 | layout.cluster_bytes=65536 & entry.size=98304"
for s in (1, 2, 8, 16, 32, 64, 128):
    im = vol(f"fat-16-cluster-{s}", 16, "-s", s, size=f"{max(3, 5 * s // 2) if s > 1 else 3}M", clusters=2048 if s > 4 else 512 * s, variant=f"s{s}", purpose=f"FAT16 with {s} sector{'s' * (s > 1)} to a cluster.")
    rows = [("BPB-003", " | ".join(f"bpb.sec_per_clus={1 << i}" for i in range(8)), "cluster-signed" if s == 128 else "-", "" if s == 128 else COMMON)]
    rows += [("CHAIN-008", " | ".join(f"bpb.sec_per_clus={1 << i} & layout.fat_bits=16" for i in range(7)), "-", COMMON)] if s < 128 else [("CHAIN-009", "layout.cluster_bytes=65536", "cluster-signed")]
    forms(im, *rows)
    if s in (1, 64, 128):
        with im.case("FILE-021", FILE21, "size-from-chain"):
            for n, z in (("A", 512 * s), ("B", 512 * s + 1), ("C", 768 * s)):
                im.w(f"{n}.DAT", z)
for ss in (1024, 2048, 4096):
    im = vol(f"fat-16-cluster-{ss // 8}k", 16, "-S", ss, "-s", 128, size=f"{5 * ss // 8}M", clusters=4096, variant=None if ss == 1024 else str(ss), purpose=f"Clusters of {ss // 8} KiB: 128 sectors of {ss} bytes.")
    with im.case("BPB-059", "layout.cluster_bytes>=131072", "cluster-signed sector-512", root=True):
        im.w("/PATTERN.BIN", 600000)
for ss in (1024, 2048, 4096):
    im = vol(f"fat-32-sector-{ss}", 32, "-S", ss, size=f"{40 * ss // 512}M", clusters=ss, variant=None if ss == 1024 else str(ss), purpose=f"FAT32 with sectors of {ss} bytes: FSInfo and the backup are counted in them.")
    forms(im, ("FSINFO-018", "bpb.sector_size>=1024 & info.valid & info.trail", "sector-512"), ("BOOT-008", "bpb.sector_size>=1024 & boot.sig55 & !boot.sig55_end", "needs-55aa-at-sector-end"),
          ("BPB-002", "bpb.sector_size=1024 | bpb.sector_size=2048 | bpb.sector_size=4096", "sector-512"), ("BPB-037", "bpb.sector_size=1024 | bpb.sector_size=2048 | bpb.sector_size=4096", "sector-512"))
for b in (12, 16, 32):
    im = vol(f"fat-{b}-one-fat", b, "-f", 1, variant=None if b == 12 else str(b), purpose=f"FAT{b} with a single FAT.")
    forms(im, ("BPB-006", "bpb.fats=1 | bpb.fats=2", "fats-is-2"), ("TABLE-002", "bpb.fats=1", "fats-is-2 two-fats-only"), *([("ROOT-010", None, "fats-is-2")] if b < 32 else []))
for n in (3, 4):
    im = vol(f"fat-16-{n}-fats", 16, "-f", n, variant=None if n == 3 else str(n), purpose=f"FAT16 with {n} FATs.")
    forms(im, ("TABLE-003", "bpb.fats>=3", "fats-is-2 two-fats-only"))
for n in (2, 3, 65535):
    im = vol(f"fat-16-reserved-{n}", 16, "-a", "-R", n, size=None if n < 9 else "48M", variant=None if n == 2 else str(n), purpose=f"FAT16 whose first FAT lies behind {n} reserved sectors.")
    forms(im, ("BPB-005", "bpb.reserved>=2", "reserved-is-1 reserved-1-on-16"))
for n in (2, 3, 4, 5, 6, 7):
    im = vol(f"fat-32-reserved-{n}", 32, "-R", n, variant=str(n), purpose=f"FAT32 with {n} reserved sectors instead of 32.")
    rows = []
    if n in (3, 4, 5, 6):
        rows.append(("BPB-047", "bpb.reserved>=3 & bpb.reserved<=6 & backup.same", "reserved-is-32 reserved-32-on-32"))
    if n < 7:
        rows.append(("FSINFO-015", "layout.fat_bits=32 & bpb.reserved<=6", "reserved-is-32"))
    if n == 2:
        rows.append(("BPB-048", "bpb.backup_sector=0 & bpb.reserved=2 & info.valid", "reserved-is-32"))
    if n == 7:
        rows.append(("BPB-053", "bpb.backup_sector=6 & bpb.reserved=7 & !backup.info", "reserved-is-32"))
    forms(im, *rows)
for n in (2, 12):
    im = vol(f"fat-32-backup-at-{n}", 32, "-b", n, variant=None if n == 12 else str(n), purpose=f"The backup boot sector in sector {n}.")
    forms(im, ("BPB-035", " | ".join(f"bpb.backup_sector={x} & backup.same" for x in (2, 3, 8, 12, 31)), "backup-6-only"))
im = vol("fat-32-no-backup", 32, "-b", 0, purpose="FAT32 with 32 reserved sectors and no backup boot sector.")
forms(im, ("BPB-036", "bpb.backup_sector=0 & bpb.reserved=32", "-", UNREAD))
im = vol("fat-16-above-65535-sectors", 16, size="40M", purpose="FAT16 of more than 65535 sectors: the 32-bit count.")
forms(im, ("BPB-029", "layout.fat_bits=16 & bpb.sectors16=0 & bpb.sectors32>=65536", "total-16-only"))
for v in ("0",):                                                # 65535 shows no mistake that can be named
    im = vol(f"fat-16-geometry-{v}", 16, variant=None if v == "0" else v, purpose=f"A volume whose sectors per track and heads are {v}.")
    with im.case("BPB-017", "bpb.secs_track=0 & bpb.heads=0 | bpb.secs_track=65535 & bpb.heads=65535", "chs-needed" if v == "0" else "-", "" if v == "0" else UNREAD, root=True):
        im.ed("put", "bpb+secs_track", "00000000" if v == "0" else "ffffffff")
im = vol("fat-16-hidden-sectors", 16, "-h", 2048, "-D", 255, purpose="A volume that says it begins at sector 2048 of its disk, and an odd drive number.")
forms(im, ("BPB-018", "bpb.hidden=2048 | bpb.hidden=4294967295", "hidden-added"), ("BOOT-021", "boot.drive=255 | boot.drive=0", "-", UNREAD))
im = vol("fat-16-tail-behind", 16, purpose="A volume that ends before its disk does; the sectors behind it hold text.")
with im.case("BPB-039", "layout.disk_tail>=1", "total-from-disk", root=True):
    im.ed("sectors", 40000)
im = vol("fat-12-larger-than-disk", 12, purpose="A volume that is larger than its disk; what is in use lies on the disk.")
with im.case("BPB-060", "layout.disk_tail<=-1", "total-within-disk", root=True):
    im.ed("set", "bpb+sectors16", 2976)
im = vol("fat-12-part-cluster", 12, "-s", 2, purpose="A volume whose last sector is no whole cluster.")
forms(im, ("BPB-011", "layout.lost_sectors>=1 & layout.fat_bits=12", "clusters-rounded-up"))
im = vol("fat-16-part-cluster", 16, "-a", purpose="FAT16 with three sectors behind its last whole cluster.")
forms(im, ("CHAIN-006", "layout.lost_sectors>=1 & layout.fat_bits=16", "clusters-rounded-up"))
for v, name in (("equal", "BPB-044"), ("differ", "BPB-055")):
    im = vol(f"fat-12-both-counts-{v}", 12, purpose="Both sector counts are given, " + ("and agree." if v == "equal" else "and the 32-bit one is another."))
    with im.case(name, "bpb.sectors16=2880 & bpb.sectors32=2880" if v == "equal" else "bpb.sectors16=2880 & bpb.sectors32=2000", "-" if v == "equal" else "total-32-first",
                 "both say the same: a reader may take either" if v == "equal" else "", root=True):
        im.ed("set", "bpb+sectors32", 2880 if v == "equal" else 2000)
im = vol("fat-16-only-32-bit-count", 16, variant="32-bit", purpose="FAT16 below 65536 sectors whose count is in the 32-bit field.")
with im.case("CHAIN-007", None, "total-16-only", root=True, held="the plain volume has the 16-bit count, this one the 32-bit one: both are the case"):
    im.ed("set", "bpb+sectors32", 32768)
    im.ed("set", "bpb+sectors16", 0)
im = vol("fat-32-root-entries", 32, tree=False, purpose="FAT32 whose boot sector names 32 root entries too: the data begins behind them.")
with im.case("BPB-043", "layout.fat_bits=32 & bpb.root_entries=32", "root-on-32-ignored", root=True):
    im.ed("fill", "data:/cases:0+0", {"16": 2048, "32": 512}[im.base], "0")
    im.ed("delete", "/cases")                                  # the data moves by the two sectors of the root region: nothing may be there yet
    im.ed("set", "bpb+root_entries", 32)
    im.ed("copy", "0", "bkboot+0", 512)
used(im)

# ---- the type by the count
im = vol("fat-12-4084-clusters", 12, "-s", 1, "-r", 512, "-a", size=str(4141 * 512), purpose="The most clusters that FAT12 can have, 4084; a file ends in the last one.")
im.ed("move", "/README.TXT", 2, 4085)
forms(im, ("BPB-019", "layout.clusters=4084 & layout.fat_bits=12", "fat12-below-4078 last-cluster-outside"), ("CHAIN-001", "layout.clusters=4084 & layout.fat_bits=12", "fat12-below-4078"))
with im.case("FILE-020", "chain.last_cluster & entry.type=file", "last-cluster-outside", root=True, at="/README.TXT"):
    pass
im = vol("fat-16-4085-clusters", 16, "-s", 1, size="3M", purpose="The fewest clusters that make a volume FAT16, 4085.")
with im.case("CHAIN-003", "layout.clusters=4085 & layout.fat_bits=16", "fat12-up-to-4086 last-cluster-outside", root=True):
    im.ed("clusters", 4085)
    im.ed("move", "/README.TXT", 2, 4086)
for spc in (1, 64, 128):
    im = vol("fat-16-65524-clusters" + (f"-s{spc}" if spc > 1 else ""), 16, "-s", spc, "-a", size=str((1 + 512 + 32 + 65524 * spc) * 512), clusters=2048 if spc > 1 else 512, variant="128" if spc == 128 else None,
             purpose="The most clusters that FAT16 can have, 65524; a file ends in the last one." if spc == 1 else f"FAT16 at its largest: 65524 clusters of {spc // 2} KiB.")
    im.ed("move", "/README.TXT", 2 if spc == 1 else 0, 65525)
    if spc == 1:
        forms(im, ("BPB-020", "layout.clusters=65524 & layout.fat_bits=16", "last-cluster-outside"), ("CHAIN-004", "layout.clusters=65524 & layout.fat_bits=16", "last-cluster-outside"))
    else:
        forms(im, ("BPB-038", "layout.clusters=65524 & layout.fat_bits=16 & layout.cluster_bytes>=32768", "last-cluster-outside total-16-only"))
im = vol("fat-32-65525-clusters", 32, purpose="FAT32 with 65525 clusters, the fewest that the specification gives it.")
with im.case("CHAIN-005", "layout.clusters=65525 & layout.fat_bits=32", "fat16-up-to-65526", root=True):
    im.ed("clusters", 65525)
    im.ed("count")
im = vol("fat-32-few-clusters", 32, size="8M", purpose="FAT32 by its fields with the clusters of a FAT16 volume.")
forms(im, ("BPB-021", "layout.fat_bits=32 & layout.clusters<=65524", "fat32-by-count"))
im = vol("fat-12-one-cluster", 12, readonly=True, purpose="A volume of one single cluster, which a file fills.")
with im.case("BPB-023", "layout.clusters=1", "last-cluster-outside", root=True):
    im.src("ONLY.TXT", 512)
    im.host("mcopy", "-i", "$IMG", "$SRC/ONLY.TXT", "::")
    im.ed("clusters", 1)
with im.case("CHAIN-002", "layout.clusters=1 & layout.fat_bits=12", "last-cluster-outside", root=True, held="the volume is the case, and the edits of the other case made it"):
    im.ed("set", "bpb+hidden", 0)
im = vol("fat-32-most-clusters-usable", 32, "-s", 1, "-a", "-R", 33, size="136314891K", purpose="FAT32 with 268435445 clusters: the last one has the highest number below the bad mark, and a file ends in it.")
im.ed("move", "/README.TXT", 2, 0x0FFFFFF6)
forms(im, ("BPB-022", "layout.clusters=268435445 & layout.fat_bits=32", "last-cluster-outside"))
im = vol("fat-32-most-clusters", 32, "-s", 1, "-a", "-R", 32, size="136314891K", purpose="FAT32 with 268435446 clusters, the most there are: the last one has the number of the bad mark.")
with im.case("BPB-058", "layout.clusters=268435446 & layout.fat_bits=32 & chain.last_cluster", "last-cluster-outside"):
    im.w("LAST.TXT", 400)
    im.ed("move", "@/LAST.TXT", 0, 0x0FFFFFF7)
im = vol("fat-32-chain-to-bad-number", 32, "-s", 1, "-a", "-R", 32, size="136314891K", purpose="FAT32 with 268435446 clusters: a chain leads to the last one, whose number is the bad mark.")
with im.case("CHAIN-033", "layout.clusters=268435446 & chain.short", "end-from-f8"):
    im.w("CHAIN.BIN", 1024)
    im.ed("move", "@/CHAIN.BIN", 1, 0x0FFFFFF7)
im = vol("fat-32-sectors-above-2g", 32, "-s", 128, size="1200G", clusters=2048, purpose="FAT32 of more than 2^31 sectors.")
with im.case("BPB-061", "bpb.sectors32>=2147483648", "total-signed sector-number-signed fat-first-64m", held="the format command makes the volume; the edits place a file in it"):
    im.w("HIGH.BIN", 150000)
    for k, n in enumerate((19658390, 19658399, 19658395)):     # behind sector 2^31, the last cluster among them; their FAT entries lie behind 64 MiB
        im.ed("move", "@/HIGH.BIN", k, n)
im = vol("fat-16-type-text-only", 16, "-s", 4, size="4M", tool="mkdosfs", purpose="A volume that calls itself FAT16 but has the clusters of FAT12, as mkdosfs 3.0.17 made it.")
forms(im, ("BPB-045", "layout.fat_bits=12 & boot.fstype=FAT16", "type-by-text"))

# ---- the FAT32 fields
for v in ("0x0100", "0x0001"):
    im = vol(f"fat-32-version-{v[2:]}", 32, variant=None if v == "0x0100" else "0001", purpose=f"FAT32 of version {int(v[2:4])}.{int(v[4:])}, which no writer makes.")
    for cid in ("BPB-032", "BPB-046"):
        with im.case(cid, "bpb.version>=1", "version-checked", root=True, held="one edit makes both cases"):
            im.ed("set", "bpb+version", v)
            im.ed("set", "bkboot+version", v)
im = vol("fat-32-active-fat-2-of-2", 32, purpose="The FAT32 flags name an active FAT that the volume does not have.")
with im.case("BPB-031", "bpb.mirror_off", "active-fat-by-flags", root=True):
    im.ed("set", "bpb+flags", "0x0082")
    im.ed("set", "bkboot+flags", "0x0082")
im = vol("fat-32-backup-ffff", 32, purpose="FAT32 whose field for the backup boot sector says 0xFFFF, none.")
with im.case("BPB-049", "bpb.backup_sector=0xFFFF", "backup-6-only", root=True):
    im.ed("put", "bpb+backup_sector", "ffff")
for v, field, val in (("serial", "serial", "0xDEADBEEF"), ("oem", None, "4652444f53352e31")):
    im = vol(f"fat-32-backup-other-{v}", 32, variant=None if v == "serial" else "oem", purpose=f"The backup boot sector has another {'serial number' if field else 'OEM name'} than the boot sector.")
    with im.case("BPB-050", "backup.is_boot & !backup.same", "backup-boot-read" if field else "-", "" if field else UNREAD, root=True):
        im.ed(*(("set", f"bpb+{field}", val) if field else ("put", "bpb+3", val)))
im = vol("fat-32-unread-fields", 32, purpose="Bytes of the boot sector, FSInfo and the reserved sectors that no reader has a use for, all filled.")
for cid, rule, edits in (("BPB-051", "boot.reserved52", [("put", "bpb+52", "aa" * 12), ("put", "bkboot+52", "aa" * 12)]),
                         ("BOOT-029", "backup.sector=6 & boot.sig55 & info.valid", [("put", "sector:2+510", "55aa"), ("put", "sector:8+510", "55aa")]),
                         ("BOOT-032", "backup.sector=6 & boot.sig55 & info.valid", [("fill", "sector:12+0", 510, "0x66"), ("put", "sector:12+510", "55aa")]),
                         ("BOOT-031", "boot.code>=40", [("text", "bpb+497", 11, "KERNEL  SYS"), ("text", "bkboot+497", 11, "KERNEL  SYS")]),
                         ("TABLE-025", "bpb.flags>=16 & !bpb.mirror_off", [("set", "bpb+flags", "0xFF70"), ("set", "bkboot+flags", "0xFF70")]),
                         ("FSINFO-006", "info.reserved & info.valid", [("fill", "fsinfo+4", 480, "0xA5"), ("fill", "fsinfo+496", 12, "0xA5")]),
                         ("FSINFO-012", "info.next_unknown & info.free_right", [("put", "fsinfo+next_free", "ffffffff")])):
    k = {} if cid not in ("BOOT-029", "BOOT-032", "BOOT-031") else {"held": "the tally has no fact for the bytes of these sectors: the edit is the case", "note": "partial: no fact says what the filled bytes are"}
    with im.case(cid, rule, "-", UNREAD, root=True, **k):
        for e in edits:
            im.ed(*e)

# ---- the older forms of the boot sector
for n, at, slug, b, extra in ((26, 24, "dos-2", 12, []), (27, 30, "dos-3", 12, ["-h", 63]), (28, 36, "dos-331", 16, ["-h", 63])):
    im = vol(f"fat-{b}-bpb-of-{slug}", b, *extra, size="40M" if b == 16 else None, purpose=f"A boot sector as {'DOS 2.0' if n == 26 else 'DOS 3.0' if n == 27 else 'DOS 3.31'} wrote it: its fields end at byte {at}, boot code follows.")
    with im.case(f"BPB-{n:03}", {26: "bpb.secs_track=0x9090 & bpb.sectors32=0x90909090", 27: "bpb.secs_track=32 & bpb.sectors32=0x90909090 | bpb.secs_track=18 & bpb.sectors32=0x90909090",
                                 28: "boot.bootsig=0x90 & bpb.sectors16=0 & layout.fat_bits=16"}[n], "total-32-first" if n < 28 else "bootsig-needed", root=True):
        im.ed("fill", at, 62 - at, "0x90")
im = vol("fat-12-no-extended-fields", 12, purpose="A boot sector without a serial number, label and type text: boot code stands there.")
with im.case("BOOT-019", "boot.bootsig=0x90 & boot.serial=0x90909090 & layout.fat_bits=12", "bootsig-needed type-text-needed", root=True):
    im.ed("fill", 36, 26, "0x90")
DOS1 = [{"text": '"fact": "volume_id"', "reason": "the driver takes the layout from its own table and no serial number: it gives 0; the dump reads the bytes of a boot sector that has no such field"},
        {"text": "reader word of FAT-BPB-025: warn-continue", "reason": "the driver says `This looks like a DOS 1.x volume; assuming default BPB values` and goes on"}]
for k, jump in ((160, "eb3c90"), (180, "eb3c90"), (320, "eb3c90"), (360, "eb3c90"), (360, "e93b00")):
    v = f"{k}k" + ("-e9" if jump[0] == "e" and jump[1] == "9" else "")
    fl = {160: (1, 64, "0xfe"), 180: (1, 64, "0xfc"), 320: (2, 112, "0xff"), 360: (2, 112, "0xfd")}[k]      # sectors to a cluster, root entries, FAT ID
    im = vol(f"fat-12-no-bpb-{v}", 12, "-s", fl[0], "-r", fl[1], "-a", "-M", fl[2], size=f"{k}K", clusters=512, mount=["dos1xfloppy"], kernel_warnings_expected=True, accepted=DOS1, variant=None if v == "360k" else v, purpose=f"A DOS 1 floppy of {k} KB: no BPB, the layout follows from the size.")
    with im.case("BPB-025", "boot.no_bpb", "no-bpb-refused", root=True):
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


edited("fat-12-jump-e9", 12, "BOOT-002", "boot.jump_form=e9", "jump-eb-only", ("put", 0, "e93b00"), purpose="A boot sector that begins with the long jump E9.")
for v, h in (("000000", "000000"), ("eb3c00", "eb3c00"), ("text", "4a4b4c")):
    edited(f"fat-16-jump-{v}", 16, "BOOT-027", "boot.jump_form=other | boot.jump_form=eb-other", "jump-known-only", ("put", 0, h), purpose="A boot sector that begins with no jump.", variant=None if v == "000000" else v)
for v, h in (("msdos5.0", b"MSDOS5.0"), ("mswin4.1", b"MSWIN4.1"), ("ibm-3.3", b"IBM  3.3")):
    edited(f"fat-12-oem-{v.replace('.', '-')}", 12, "BOOT-004", "boot.oem=MSDOS5.0 | boot.oem=MSWIN4.1 | boot.oem=IBM  3.3", "oem-known-only" if v == "ibm-3.3" else "-", ("put", 3, h.hex()), shows="" if v == "ibm-3.3" else UNREAD,
           purpose=f"The OEM name {h.decode()}.", variant=None if v == "msdos5.0" else v)
for v in ("00", "20", "ff"):
    edited(f"fat-12-oem-{v.replace('.', '-')}", 12, "BOOT-006", " | ".join(f"boot.oem_hex={x * 8}" for x in ("00", "20", "ff")), "oem-known-only", ("put", 3, v * 8), purpose=f"The OEM name is eight bytes 0x{v.upper()}.", variant=None if v == "00" else v)
edited("fat-16-no-boot-code", 16, "BOOT-010", "boot.code=0", "-", ("fill", 62, 448, "0"), shows=UNREAD, purpose="A boot sector without boot code.")
for b in (16, 32):
    im = vol(f"fat-{b}-partition-table", b, "--mbr=y", purpose=f"FAT{b} whose boot sector is a partition table too, with one entry for the volume itself.")
    forms(im, ("BOOT-011" if b == 16 else "BOOT-012", f"boot.sig55 & boot.code>=40 & layout.fat_bits={b}", "mbr-first"))
for b, cid, off in ((16, "BOOT-015", 38), (32, "BOOT-016", 66)):
    edited(f"fat-{b}-signature-28", b, cid, f"boot.bootsig=0x28 & layout.fat_bits={b}", "serial-needs-29 bootsig-needed", ("put", off, "28"), ("fill", off + 5, 19, "0"),
           *([("copy", "0", "bkboot+0", 512)] if b == 32 else []), purpose="The older extended boot signature 0x28: a serial number, but no label and no type text.")
for v in ("0", "ffffffff"):
    im = Image(f"fat-16-serial-{v}", None, ["mkfs.fat", "--invariant", "-i", v, "-F", "16", "-s", "4", "$IMG"], "16M", variant=None if v == "0" else v, purpose=f"The serial number 0x{int(v, 16):08X}.")
    im.base = "16"
    used(im)
    forms(im, ("BOOT-018", "boot.serial=0 | boot.serial=0xFFFFFFFF", *((("serial-0-is-none",) if v == "0" else ("-", "a serial number like any other: a reader that takes it for none is wrong")))),
          ("LABEL-016", "boot.serial=0 & boot.bootsig=0x29 | boot.serial=0x1234ABCD & boot.bootsig=0x29 | boot.serial=0xFFFFFFFF & boot.bootsig=0x29", *((("serial-0-is-none",) if v == "0" else ("-", "a serial number like any other: a reader that takes it for none is wrong")))))
for b, t, h in ((12, "FAT16", "4641543136202020"), (16, "FAT12", "4641543132202020"), (16, "FAT", "4641542020202020"), (16, "spaces", "20" * 8), (16, "zeros", "00" * 8)):
    edited(f"fat-{b}-type-text-{t.lower()}", b, "BOOT-026", "boot.sig55 & !boot.fstype_fits", "type-by-text" if t in ("FAT16", "FAT12") else "type-text-is-type", ("put", 54, h), purpose=f"FAT{b} whose type text says something else: {t}.",
           variant=None if b == 12 else t.lower())
for b in (12, 32):
    edited(f"fat-{b}-no-55aa", b, "BOOT-028", "!boot.sig55 & bpb.sector_size=512", "needs-55aa", ("put", 510, "0000"), *([("put", "bkboot+510", "0000")] if b == 32 else []), purpose="A boot sector without 55 AA at its end.",
           variant=None if b == 12 else "32")
im = vol("fat-12-mkdosfs-3-0-17", 12, "-n", "OLDLABEL", tool="mkdosfs", purpose="A volume from before mkfs.fat had its name: OEM name mkdosfs.")
forms(im, ("BOOT-030", "boot.oem_hex=6d6b646f73667300", "oem-known-only"))
edited("fat-32-media-in-fat-differs", 32, "TABLE-028", "!table.media_fits & table.entry0_ones", "media-matches-fat0", ("fat", 0, "0x0FFFFFF7"),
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


for v in ("f1",):                                               # F7 shows the same mistake
    refused(f"fat-12-media-{v}", 12, "BPB-040", "bpb.media>=0xF1 & bpb.media<=0xF7", "media-any", ("put", 21, v), ("put", 512, v), ("put", 512 + 9 * 512, v), purpose=f"The media byte 0x{v.upper()}, which no disk has.", variant=None if v == "f1" else v)
for v, code in ((128, 0),):                            # mformat's own geometry for them: FAT, root and files lie where such sectors put them
    im = vol(f"fat-12-sector-{v}", 12, size=f"{4004 * v}", readonly=True, refuses=True, variant=None if v == 256 else str(v), purpose=f"A disk of {v} bytes per sector, as mformat -S {code} makes it: old DOS disks had them, Linux refuses it.")
    im.format = ["mformat", "-i", "$IMG", "-S", str(code), "-t", "77", "-h", "2", "-s", "26", "-N", "1234abcd", "::"]
    with im.case("BPB-041", "bpb.sector_size=256 | bpb.sector_size=128", "sector-any", root=True, held="the format command's sector size is the case"):
        im.src("README.TXT", 1500)
        im.src("A long name.txt", 700)
        im.host("mcopy", "-i", "$IMG", "$SRC/README.TXT", "$SRC/A long name.txt", "::")
for ss in (8192,):                                              # 16384 and 32768 show the same mistake
    im = vol(f"fat-16-sector-{ss}", 16, "-S", ss, "-s", 1, "-r", 512 if ss < 32768 else 1024, size=f"{ss * 5000 // (1 << 20) + 1}M", readonly=True, variant=None if ss == 8192 else str(ss), refuses=True, purpose=f"Sectors of {ss} bytes: mkfs.fat makes them, Linux refuses them.")
    im.ed("file", "/:0", "README  TXT", 1500, "/README.TXT", "$SEED")
    im.ed("file", "/:1", "BIG     BIN", 2 * ss + 700, "/BIG.BIN", "$SEED")
    with im.case("BPB-054", "bpb.sector_size>=8192", "sector-any", root=True, held="the format command's sector size is the case"):
        pass
im = vol("fat-12-cluster-of-256", 12, "-s", 128, "-a", size="16M", readonly=True, refuses=True, purpose="No sectors per cluster, FreeDOS's way to say 256: two files lie in clusters of 128 KiB.")
with im.case("BPB-056", "bpb.sec_per_clus=0", "cluster-any", root=True):
    im.ed("file", "/:0", "README  TXT", 1500, "/README.TXT", "$SEED")                # in cluster 2, which begins at the same place in both sizes
    im.ed("file", "/:1", "BIG     BIN", 140000, "/BIG.BIN", "$SEED")                # clusters 3 to 5 of 64 KiB
    for k, n in ((2, 6), (1, 5), (0, 4)):                                           # 4 to 6 of 64 KiB are 3 and the first half of 4 of 128 KiB
        im.ed("move", "/BIG.BIN", k, n)
    im.ed("start", "/BIG.BIN", 3)
    for n, x in ((3, 4), (4, "0xFFF"), (5, 0), (6, 0)):
        im.ed("fat", n, x)
    im.ed("put", 13, "00")
im = refused("fat-32-format-stopped", 32, "BPB-052", "table.entry0=0 & info.empty & backup.sector=6", "free-link-is-end", ("fill", "sector:1+0", 512, "0"), ("fill", "sector:6+0", 1024, "0"),
             ("fill", "sector:32+0", 2 * 630 * 512, "0"), purpose="A format that stopped behind the boot sector: no FAT, no FSInfo, no backup.")
refused("fat-32-root-marked-ff0", 32, "ROOT-018", "layout.fat_bits=32 & table.reserved>=1", "end-ffffff0-too", ("fat", 2, "0x0FFFFFF0"), purpose="The root's FAT entry holds 0x0FFFFFF0, FreeDOS's bad mark.")
refused("fat-32-info-ffff-off-disk", 32, "FSINFO-016", "bpb.info_sector=0xFFFF & info.missing", "info-optional info-ffff-is-none", ("put", "bpb+info_sector", "ffff"), ("put", "bkboot+48", "ffff"), size="16M", purpose="FSInfo in sector 0xFFFF, none, on a disk that ends before that sector. A disk so small has 32232 clusters: by fatgen's count of clusters that is FAT16, by the 16-bit FAT size of 0, which mkfs.fat and Linux go by, FAT32.")
im = refused("fat-32-mlabel-over-fat", 32, "TABLE-029", "bpb.reserved=7 & table.entry0=0x41615252", "second-fat", args=("-R", 7), purpose="The first FAT begins with a copy of FSInfo and of the sectors behind it, which mlabel wrote one sector too far.")
with im.case("TABLE-029", root=True):
    im.host("mlabel", "-i", "$IMG", "::TESTLABEL")
