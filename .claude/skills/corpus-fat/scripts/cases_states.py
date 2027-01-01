"""LABEL, FSINFO, and the DIR, CHAIN and BOOT cases that need a volume of their own (designlib.py).

FAT12 and FAT16 have one boot sector layout and one root region, so a label or a state that both can have is built on FAT12 and FAT32, unless FAT16 is
the one that has it."""
from designlib import used, vol

NOT_LISTED = "a label is no file and no name of one: a reader that lists it, or shows other bytes for it, is wrong"
W = {12: (43, 37), 16: (43, 37), 32: (71, 65)}          # where the label and the state byte lie


def both(im, off, data):
    """Bytes of the boot sector, on FAT32 also of its backup, so that the two stay the same."""
    im.ed("put", off, data)
    if im.base == "32":
        im.ed("put", f"bkboot+{off}", data)


def text(s):
    return s.encode("latin-1").ljust(11).hex()


def root_label(im, hexname, attr=8, start=0, size=0, slot=5):
    """A label entry in the first slot that is free: that of the deleted /GONE.DAT."""
    im.ed("entry", f"/:{slot}", "hex:" + hexname, attr, start, size)


def label(slug, b, cid, rule, mistakes, name=None, boot=None, root=None, purpose="", shows="", edit=None, tag="", held=None):
    """name: the format command's label; boot, root: hex bytes put over it."""
    im = vol(slug, b, *(["-n", name] if name else []), variant=(f"{tag}{b}" if tag else None), purpose=f"FAT{b}: {purpose}")
    with im.case(cid, rule, mistakes, shows, root=True, held=held):
        if boot:
            both(im, W[b][0], boot)
        if root:
            im.ed("put", "dir:/:0+0", root)
        if edit:
            edit(im)


label("fat-val-label-002", 12, "FAT-VAL-LABEL-002", "label.is_boot & label.text=MYDISK & label.attr=8", "label-shown", "MYDISK", purpose="a label in the boot sector and in the root, the same in both.",
      held="the format command makes the form")
label("fat-val-label-003", 12, "FAT-VAL-LABEL-003", "label.count=1 & !label.is_boot & boot.label=OLDLABEL", "label-boot-only", "OLDLABEL", root=text("NEWLABEL"), purpose="one label in the boot sector and another in the root: the root's is the label.")
label("fat-val-12-label-11-long", 12, "FAT-VAL-LABEL-004", "label.text=ABCDEFGHIJK | label.text=A", "label-as-name", "ABCDEFGHIJK", purpose="a label of 11 characters.", shows=NOT_LISTED, held="the format command makes the form")
label("fat-val-16-label-1-long", 16, "FAT-VAL-LABEL-004", None, "label-spaces-kept", "A", tag="one-", purpose="a label of one character, padded with ten spaces.")
label("fat-val-label-018", 12, "FAT-VAL-LABEL-018", "label.deleted>=1 & label.count=1 & label.text=LIVELABEL", "label-deleted-counts", "LIVELABEL", purpose="a deleted label entry in the first slot, the live one behind it.",
      edit=lambda im: (root_label(im, text("LIVELABEL"), slot=15), im.ed("put", "dir:/:0+0", "e5" + text("OLDLABEL")[2:])))
label("fat-val-label-019", 32, "FAT-VAL-LABEL-019", "label.text=MYDISK & boot.bootsig=0", "bootsig-needed", "MYDISK", tag="00-",
      purpose="a label and a serial number behind the extended boot signature 0x00.", edit=lambda im: (both(im, W[32][1] + 1, "00"), both(im, W[32][0], text("NOT A LABEL"))))
label("fat-val-label-011", 12, "FAT-VAL-LABEL-011", "label.hex=c4bf524745522020202020 & label.is_boot", "label-ascii-only", "AARGER", boot="c4bf524745522020202020", root="c4bf524745522020202020",
      purpose="a label with bytes above 0x7F; nothing on the disk says which code page they are of.", shows=NOT_LISTED)
label("fat-val-label-012", 12, "FAT-VAL-LABEL-012", "label.text=NO NAME & label.is_boot & label.count=1", "no-name-root-is-none", "XX", boot=text("NO NAME"), root=text("NO NAME"), purpose="a label entry that says NO NAME.")
label("fat-val-label-020", 12, "FAT-VAL-LABEL-020", "label.count=2 & label.text=FIRSTLABEL", "label-last-wins", "FIRSTLABEL", purpose="two label entries in the root: the first counts.", edit=lambda im: root_label(im, text("OTHERLABEL"), slot=15))
label("fat-val-label-016", 12, "FAT-VAL-LABEL-016", "label.hex=20544553544c4142454c20 & label.is_boot", "label-as-name", "XX", boot="20544553544c4142454c20", root="20544553544c4142454c20", purpose="a label that begins with a space, as mlabel takes it.",
      shows="the space is part of the label: a reader that cuts it off shows another name")
im = vol("fat-val-label-014", 12, tree=False, purpose="A label right behind an entry with a long name.")
with im.case("FAT-VAL-LABEL-014", "label.set_before & label.text=TESTVOL & label.is_boot", "label-from-slot", root=True):
    im.w("/LongFileName.txt", 700)
    im.host("fatlabel", "$IMG", "TESTVOL")
im = vol("fat-val-label-015", 12, "-n", "DATA", tree=False, purpose="A label and a folder with the same 11 bytes, the label first.")
with im.case("FAT-VAL-LABEL-015", "label.like_entry & label.text=DATA", "label-shown", root=True):
    im.mk("/DATA")
    im.w("/DATA/F.TXT", 700)

# ---- roots
im = vol("fat-val-dir-014", 12, tree=False, purpose="A root whose 224 slots are all live, without an end marker.")
im.names(None, 1, 221)                                          # the folder /cases has two slots
im.w("/TOLABEL.TMP", 0)
with im.case("FAT-VAL-DIR-014", "layout.root_sectors>=1 & dir.entries>=220 & !dir.end & dir.deleted=0", "root-last-slot-lost root-size-one-sector-more", at="/", root=True, held="the files fill the root"):
    pass
im = vol("fat-val-label-007", 12, tree=False, purpose="A root whose 224 slots are all live, with the label in the last one.")
im.names(None, 1, 221)
im.w("/TOLABEL.TMP", 0)
with im.case("FAT-VAL-LABEL-007", "layout.root_sectors>=1 & label.last_slot & label.is_boot", "label-first-slot", root=True):
    im.ed("text", "dir:/:223+0", 11, "LASTSLOT")
    im.ed("put", "dir:/:223+11", "08")
    both(im, W[12][0], text("LASTSLOT"))
im = vol("fat-val-32-root-chain", 32, tree=False, purpose="A FAT32 root of two clusters that are not neighbours; the label lies in the second.")
im.w("/FIRST.TXT", 700)
im.names(None, 1, 20)
im.w("/LAST.TXT", 700)
with im.case("FAT-VAL-DIR-017", "layout.fat_bits=32 & chain.clusters>=2 & dir.entries>=20", "no-chain-behind-first contiguous", at="/", root=True, held="the first files make the form, and the edit moves the second cluster further away"):
    im.ed("move", "/", 1, "free:9")
with im.case("FAT-VAL-LABEL-006", "label.behind_first_cluster & label.text=SECONDCL", "no-chain-behind-first", root=True):
    im.host("fatlabel", "$IMG", "SECONDCL")
for n, slug, cid in ((3, "fat-val-32-root-at-3", "FAT-VAL-DIR-016"), (70000, "fat-val-32-root-at-70000", "FAT-VAL-DIR-016")):
    im = vol(slug, 32, tree=False, variant=str(n), purpose=f"A FAT32 root that begins in cluster {n}.")
    with im.case(cid, {3: "bpb.root_cluster>=3 & layout.fat_bits=32", 70000: None}[n], "root-is-2 root-low-16" if n > 65535 else "root-is-2", root=True):
        if n == 3:
            im.ed("move", "/cases", 0, "free:3")
        im.ed("move", "/", 0, n)
    used(im)
im = vol("fat-val-boot-010", 12, tree=False, readonly=True, purpose="A disk that mformat -2 made: the boot sector of the 2M format, and one FAT written of two.")
im.format = ["mformat", "-i", "$IMG", "-f", "1440", "-N", "1234abcd", "-2", "18", "::"]
im.ed("file", "/:0", "README  TXT", 1500, "/README.TXT", "$SEED")
with im.case("FAT-VAL-BOOT-010", "boot.oem=2M-STV04 & bpb.fats=2", "second-fat", root=True, held="the format command makes the form"):
    im.ed("fill", "sector:10+0", 9 * 512, "0")

# ---- the largest folders: most slots are deleted entries, with live ones at the beginning, about the middle and at the end
for slug, cid, n in (("fat-val-dir-007", "FAT-VAL-DIR-007", 65536), ("fat-dmg-dir-011", "FAT-DMG-DIR-011", 65552)):
    im = vol(slug, 16, "-s", 1, tree=False, purpose=f"A folder of {n} slots on FAT16, {n // 16} clusters of 512 bytes.")
    im.mk("/BIG")
    with im.case(cid, f"entry.type=dir & dir.slots={n} & chain.clusters={n // 16}", "dir-slots-16-bits", at="/BIG", root=True):
        im.ed("grow", "/BIG", n // 16 - 1)
        im.ed("rows", "/BIG:2", 2, 65535 if n == 65536 else 65536, "F%07d.TXT")
        im.ed("erase", "/BIG:20", 32750)
        im.ed("erase", "/BIG:32775", 65525 - 32775)


# ---- the FATs
def fork(im, name="/FORK.BIN"):
    """A file whose second cluster is one in the first FAT copy and another in the second."""
    c = {"12": 512, "16": 2048, "32": 512}[im.base]
    im.w(name, 2 * c)
    im.ed("fat", "free:7", "eoc", "--copy", 1)
    im.ed("fat", f"clus:{name}:0", "free:7", "--copy", 1)
    im.ed("fat", f"clus:{name}:1", 0, "--copy", 1)
    im.ed("mark")


def flags(im, v):
    im.ed("set", "bpb+flags", v)
    im.ed("set", "bkboot+flags", v)


for v, slug, cid, rule, how in (("0x0081", "fat-val-chain-021", "FAT-VAL-CHAIN-021", "bpb.mirror_off & bpb.active=1 & !table.copies_same", "active-fat-by-flags second-fat"),
                                ("0x0001", "fat-dmg-chain-025", "FAT-DMG-CHAIN-025", "!bpb.mirror_off & bpb.active=1 & !table.copies_same", "active-fat-number-only")):
    im = vol(slug, 32, purpose=f"FAT32 with the flags {v} and FATs that differ: Linux reads the first, whatever the flags say.")
    with im.case(cid, rule, how, root=True):
        fork(im)
        flags(im, v)

# ---- the state
for slug, b, cid, rule, how, state, entry in (("fat-val-boot-044", 16, "FAT-VAL-BOOT-044", "layout.fat_bits=16 & boot.state=1 & table.clean", "dirty-refused", "01", None),
                                              ("fat-val-boot-045", 16, "FAT-VAL-BOOT-045", "table.entry1=0x07FFFFFF | table.entry1=0x7FFF", "unclean-refused", None, "0x7FFF")):
    im = vol(slug, b, variant=str(b), purpose=f"FAT{b}: the state byte is 0x{state or '00'}" + (f", FAT[1] is {entry}." if entry else "."))
    with im.case(cid, rule, how, root=True):
        if state:
            im.ed("put", W[b][1], state)
        if entry:
            im.ed("fat", 1, entry, "--raw")


# ---- FSInfo
def info(slug, cid, rule, how, *edits, shows="", purpose="", variant=None, **k):
    im = vol(slug, 32, *k.pop("args", ()), purpose=purpose, variant=variant, **k)
    with im.case(cid, rule, how, shows, root=True):
        for e in edits:
            im.ed(*e)
    return im


info("fat-val-fsinfo-002", "FAT-VAL-FSINFO-002", "bpb.info_sector=0xFFFF & !info.missing & !info.valid | bpb.backup_sector=0xFFFF", "info-signatures-required", ("put", "bpb+info_sector", "ffff"), ("put", "bkboot+info_sector", "ffff"),
     variant="32-reserved", purpose="The boot sector says 0xFFFF for FSInfo, none; the disk has a sector of that number.", kernel_warnings_expected=True)
info("fat-val-boot-039", "FAT-VAL-BOOT-039", "bpb.reserved=2 & bpb.backup_sector=1 & info.is_boot", "info-signatures-required", ("set", "bpb+backup_sector", 1), ("copy", "0", "sector:1+0", 512), args=("-R", 2),
     purpose="Two reserved sectors: the second is the backup boot sector and named as FSInfo too.", kernel_warnings_expected=True)
