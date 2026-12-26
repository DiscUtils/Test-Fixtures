"""FAT-LABEL, FAT-STATE, FAT-FSINFO, and the FAT-ROOT, FAT-TABLE, FAT-BPB and FAT-BOOT cases that need a volume of their own (designlib.py).

FAT12 and FAT16 have one boot sector layout and one root region, so a label or a state that both can have is built on FAT12 and FAT32, unless FAT16 is
the one that has it."""
from designlib import IMAGES, forms, skip, used, vol

COMMON = "the common form: every reader of FAT has to get it"
UNREAD = "no reader needs the field: one that takes something from it, or refuses the volume for it, is wrong"
NOT_LISTED = "a label is no file and no name of one: a reader that lists it, or shows other bytes for it, is wrong"
W = {12: (43, 37), 16: (43, 37), 32: (71, 65)}          # where the label and the state byte lie


def both(im, off, data):
    """Bytes of the boot sector, on FAT32 also of its backup, so that the two stay the same."""
    im.ed("put", off, data)
    if im.base == "32":
        im.ed("put", f"bkboot+{off}", data)


def text(s):
    return s.encode("latin-1").ljust(11).hex()


def root_label(im, hexname, attr=8, start=0, size=0):
    """A label entry in the first slot that is free: that of the deleted /GONE.DAT."""
    im.ed("entry", "/:5", "hex:" + hexname, attr, start, size)


def label(slug, cid, rule, mistakes, name=None, boot=None, root=None, widths=(12, 32), purpose="", shows="", edit=None, more=(), tag="", held=None, first=False):
    """name: the format command's label; boot, root: hex bytes put over it. One image per width."""
    for b in widths:
        im = vol(f"fat-{b}-{slug}", b, *(["-n", name] if name else []), variant=(None if b == widths[0] and not tag else f"{tag}{b}"), purpose=f"FAT{b}: {purpose}")
        with im.case(cid, rule, mistakes, shows, root=True, held=held):
            if boot:
                both(im, W[b][0], boot)
            if root:
                im.ed("put", "dir:/:0+0", root)
            if edit:
                edit(im)
        for row in more:
            with im.case(*row[:4], root=True, held="the volume of another case has it too"):
                pass


label("label", "LABEL-002", "label.is_boot & label.text=MYDISK & label.attr=8", "label-shown", "MYDISK", widths=(12, 16, 32), purpose="a label in the boot sector and in the root, the same in both.",
      held="the format command makes the form")
label("label-in-root-only", "LABEL-003", "boot.label=NO NAME & label.count=1 & !label.is_boot & label.text=MYDISK", "label-boot-only", "MYDISK", boot=text("NO NAME"), purpose="a label in the root, and NO NAME in the boot sector.")
label("label-in-boot-only", "LABEL-004", "label.count=0 & boot.label=MYDISK", "label-from-boot", boot=text("MYDISK"), purpose="a label in the boot sector and none in the root.")
label("labels-differ", "LABEL-005", "label.count=1 & !label.is_boot & boot.label=OLDLABEL", "label-boot-only", "OLDLABEL", root=text("NEWLABEL"), purpose="one label in the boot sector and another in the root: the root's is the label.")
label("label-11-long", "LABEL-006", "label.text=ABCDEFGHIJK | label.text=A", "label-as-name", "ABCDEFGHIJK", widths=(12, 32), purpose="a label of 11 characters.", shows=NOT_LISTED, held="the format command makes the form")
label("label-1-long", "LABEL-006", None, "label-spaces-kept", "A", widths=(16,), tag="one-", purpose="a label of one character, padded with ten spaces.")
label("label-lower-case", "LABEL-007", "label.hex=4d79206469736b20312020 & label.is_boot", "label-as-name", "MY DISK 1", boot=text("My disk 1"), root=text("My disk 1"), purpose="a label with lower case letters and spaces inside.", shows=NOT_LISTED)
label("label-first-byte-05", "LABEL-008", "label.hex=054449534b202020202020 & boot.label_hex=e54449534b202020202020", "label-05-kept", "ADISK", boot="e5", root="05", purpose="a label that begins with 0xE5: the root holds 0x05 for it.")
label("label-of-spaces-in-boot", "LABEL-009", "label.count=0 & boot.label_hex=" + "20" * 11 + " | label.count=0 & boot.label_hex=" + "00" * 11, "blank-is-a-name", boot="20" * 11, widths=(12,), purpose="the boot sector's label is blank.")
label("label-of-zeros-in-boot", "LABEL-009", None, "-", boot="00" * 11, widths=(32,), tag="zeros-", purpose="the boot sector's label is eleven zeros.", shows="zeros are no label: a reader that shows them is wrong")
label("label-attribute-28-used", "LABEL-012", "label.attr=0x28 & label.start>=1 & label.size>=1", "label-attr-08-only", "TESTLABEL", widths=(12, 32), purpose="a label entry with the archive bit, a first cluster and a size.",
      edit=lambda im: (im.ed("set", "dir:/:0+attr", "0x28"), im.ed("set", "dir:/:0+start", 15), im.ed("set", "dir:/:0+size", 1234)))
for a in ("09", "0a", "0c", "0e"):
    label(f"label-attribute-{a}", "LABEL-013", " | ".join(f"label.attr=0x{x} & label.count=1" for x in ("09", "0A", "0C", "0E")), "label-attr-08-only", "TESTLABEL", widths=(12,), tag="" if a == "09" else a + "-",
          purpose=f"a label entry with attribute 0x{a.upper()}.", edit=lambda im, a=a: im.ed("put", "dir:/:0+11", a))
label("label-deleted-and-new", "LABEL-014", "label.deleted>=1 & label.count=1 & label.text=LIVELABEL", "label-deleted-counts", "LIVELABEL", widths=(12,), purpose="a deleted label entry in the first slot, the live one behind it.",
      edit=lambda im: (root_label(im, text("LIVELABEL")), im.ed("put", "dir:/:0+0", "e5" + text("OLDLABEL")[2:])))
for sig in ("28", "00"):
    label(f"label-with-signature-{sig}", "LABEL-017", "label.text=MYDISK & boot.label=MYDISK & boot.bootsig=0x28 | label.text=MYDISK & boot.label=MYDISK & boot.bootsig=0", "bootsig-needed", "MYDISK", widths=(12,) if sig == "28" else (32,),
          tag="" if sig == "28" else "00-", purpose=f"a label and a serial number behind the extended boot signature 0x{sig}.", edit=lambda im, sig=sig: both(im, W[int(im.base)][1] + 1, sig))
label("label-taken-away", "LABEL-018", "label.deleted_attr0 & label.count=0 & boot.label=NO NAME", "deleted-shown", "MYDISK", widths=(12, 32), purpose="a label that fatlabel --reset took away: its entry is deleted, with attribute 0.", edit=lambda im: im.host("fatlabel", "--reset", "$IMG"))
label("label-in-a-middle-slot", "LABEL-019", "label.slot>=1 & label.is_boot & !label.last_slot & label.text=MIDLABEL", "label-first-slot", purpose="a label that fatlabel put into a free slot between the files.", edit=lambda im: im.host("fatlabel", "$IMG", "MIDLABEL"))
label("label-above-7f", "LABEL-020", "label.hex=c4bf524745522020202020 & label.is_boot", "label-ascii-only", "AARGER", boot="c4bf524745522020202020", root="c4bf524745522020202020",
      purpose="a label with bytes above 0x7F; nothing on the disk says which code page they are of.", shows=NOT_LISTED)
label("label-no-name-in-root", "LABEL-021", "label.text=NO NAME & label.is_boot & label.count=1", "no-name-root-is-none", "XX", boot=text("NO NAME"), root=text("NO NAME"), purpose="a label entry that says NO NAME.")
label("label-in-root-boot-blank", "LABEL-022", "label.text=LABEL1 & boot.label_hex=" + "20" * 11, "label-boot-only", "LABEL1", boot="20" * 11, purpose="a label in the root, and spaces in the boot sector.")
label("label-deleted-boot-kept", "LABEL-023", "label.deleted>=1 & label.count=0 & boot.label=LABEL1", "label-from-boot", "LABEL1", root="e5", purpose="a deleted label entry, while the boot sector still has the name.")
label("two-labels", "LABEL-024", "label.count=2 & label.text=FIRSTLABEL", "label-last-wins", "FIRSTLABEL", purpose="two label entries in the root: the first counts.", edit=lambda im: root_label(im, text("OTHERLABEL")))
label("label-with-slot-before", "LABEL-027", "label.lfn_before=1", "label-from-slot", purpose="a label that mlabel wrote: a long-name slot with the text as typed stands before it.", edit=lambda im: im.host("mlabel", "-i", "$IMG", "::MY.DISK"))
label("label-write-time-only", "LABEL-028", "label.date>=1 & label.cdate=0 & label.adate=0 & label.ctime=0", "-", "TESTLABEL", widths=(12,), purpose="a label entry with a write time only, as FreeDOS makes it.", shows=NOT_LISTED,
      edit=lambda im: (im.ed("put", "dir:/:0+13", "0000000000" + "0000"),))
label("label-blank-in-both", "LABEL-029", "label.hex=" + "20" * 11 + " & boot.label_hex=" + "20" * 11, "label-spaces-kept", "XX", boot="20" * 11, root="20" * 11, purpose="a label of eleven spaces in both places, as an older fatlabel left it.", shows=NOT_LISTED)
label("label-space-first", "LABEL-030", "label.hex=20544553544c4142454c20 & label.is_boot", "label-as-name", "XX", boot="20544553544c4142454c20", root="20544553544c4142454c20", purpose="a label that begins with a space, as mlabel takes it.",
      shows="the space is part of the label: a reader that cuts it off shows another name")
label("label-semicolon", "LABEL-031", "label.text=A;B & label.is_boot", "label-as-name", "AXB", boot=text("A;B"), root=text("A;B"), purpose="a label with a semicolon, as mlabel takes it.", shows=NOT_LISTED)
im = vol("fat-12-label-behind-long-name", 12, tree=False, purpose="A label right behind an entry with a long name.")
with im.case("LABEL-025", "label.set_before & label.text=TESTVOL & label.is_boot", "label-from-slot", root=True):
    im.w("/LongFileName.txt", 700)
    im.host("fatlabel", "$IMG", "TESTVOL")
for v in ("folder", "file"):
    im = vol(f"fat-12-label-and-{v}-of-one-name", 12, *(["-n", "DATA"] if v == "folder" else []), tree=False, variant=None if v == "folder" else v, purpose=f"A label and a {v} with the same 11 bytes, the {'label' if v == 'folder' else 'file'} first.")
    with im.case("LABEL-026", "label.like_entry & label.text=DATA", "label-shown", root=True):
        if v == "folder":
            im.mk("/DATA")
            im.w("/DATA/F.TXT", 700)
        else:
            im.w("/DATA", 700)
            im.host("fatlabel", "$IMG", "DATA")
im = vol("fat-16-label-over-info-field", 16, "-n", "LABELME", purpose="FAT16: at the bytes where FAT32 names the FSInfo sector stands the text of the label.")
forms(im, ("FSINFO-014", "layout.fat_bits=16 & boot.label=LABELME", "info-on-16"))

# ---- roots
for b, n in ((12, 224), (16, 512)):
    im = vol(f"fat-{b}-root-full", b, tree=False, variant=None if b == 12 else "16", purpose=f"A root whose {n} slots are all live, without an end marker.")
    im.names(None, 1, n - 3)                                    # the folder /cases has two slots
    im.w("/TOLABEL.TMP", 0)
    with im.case("ROOT-005", "layout.root_sectors>=1 & dir.entries>=220 & !dir.end & dir.deleted=0", "root-last-slot-lost root-size-one-sector-more", at="/", root=True, held="the files fill the root"):
        pass
    im = vol(f"fat-{b}-label-in-last-slot", b, tree=False, variant=None if b == 12 else "16", purpose=f"A root whose {n} slots are all live, with the label in the last one.")
    im.names(None, 1, n - 3)
    im.w("/TOLABEL.TMP", 0)
    with im.case("LABEL-011", "layout.root_sectors>=1 & label.last_slot & label.is_boot", "label-first-slot", root=True):
        im.ed("text", f"dir:/:{n - 1}+0", 11, "LASTSLOT")
        im.ed("put", f"dir:/:{n - 1}+11", "08")
        both(im, W[b][0], text("LASTSLOT"))
im = vol("fat-32-root-chain", 32, tree=False, purpose="A FAT32 root of two clusters that are not neighbours; the label lies in the second.")
im.w("/FIRST.TXT", 700)
im.names(None, 1, 20)
im.w("/LAST.TXT", 700)
with im.case("CHAIN-026", "layout.fat_bits=32 & entry.type=dir & chain.clusters>=2 & chain.runs>=2 & dir.level=0 | layout.fat_bits=32 & chain.runs>=2 & chain.clusters>=2 & dir.entries>=20", "contiguous", at="/", root=True, held="the first folder lies between the two clusters, and the edit moves the second further away"):
    im.ed("move", "/", 1, "free:9")
with im.case("ROOT-008", "layout.fat_bits=32 & chain.clusters>=2 & dir.entries>=20", "no-chain-behind-first", at="/", root=True, held="the first files make the form"):
    pass
with im.case("LABEL-010", "label.behind_first_cluster & label.text=SECONDCL", "no-chain-behind-first", root=True):
    im.host("fatlabel", "$IMG", "SECONDCL")
im = vol("fat-32-root-of-32-clusters", 32, tree=False, readonly=True, purpose="An empty FAT32 root of 32 clusters, as FreeDOS makes it.")
with im.case("ROOT-016", "layout.fat_bits=32 & dir.empty_clusters>=31 & dir.entries=0 | layout.fat_bits=32 & dir.empty_clusters>=30 & dir.entries=1", "-", "an empty folder of 16 KiB: a reader that shows an entry, or an error, is wrong", at="/", root=True):
    im.ed("grow", "/", 31)
    im.ed("count")
im = vol("fat-32-root-of-32-clusters-used", 32, tree=False, readonly=True, variant="used", purpose="A FAT32 root of 32 clusters, as FreeDOS makes it, after use: the first cluster holds deleted entries only, a file stands in the second.")
with im.case("ROOT-016", None, "no-chain-behind-first", at="/", root=True):
    im.ed("grow", "/", 31)
    im.ed("rows", "/:0", 1, 16, "OLD%02d.TXT")
    im.ed("erase", "/:0", 16)
    im.ed("file", "/:16", "README  TXT", 1500, "/README.TXT", "$SEED")
    im.ed("count")
for n, cid in ((3, "BPB-033"), (70000, "ROOT-007"), (5, "ROOT-014")):
    im = vol(f"fat-32-root-at-{n}", 32, tree=False, variant=str(n), purpose=f"A FAT32 root that begins in cluster {n}.")
    with im.case(cid, {3: "bpb.root_cluster=3 & layout.fat_bits=32", 70000: "bpb.root_cluster>=3 & layout.fat_bits=32", 5: "bpb.root_cluster=5 & vol.dirs>=1"}[n], "root-is-2 root-low-16" if n > 65535 else "root-is-2", root=True):
        if n == 3:
            im.ed("move", "/cases", 0, "free:3")
        im.ed("move", "/", 0, n)
    if n == 3:
        with im.case("ROOT-007", None, "root-is-2", root=True, held="the same edit makes both cases"):
            pass
    used(im)
for b, args, size, v in ((12, ["-f", "1440"], "1440K", None), (16, ["-T", 32768, "-h", 8, "-s", 32], "16M", "16")):
    im = vol(f"fat-{b}-mformat", b, size=size, variant=v, purpose=f"A FAT{b} volume that mformat made.")
    im.format = ["mformat", "-i", "$IMG", "-N", "1234abcd", *map(str, args), "::"]
    rows = [("ROOT-011", "boot.oem=MTOO4050 & bpb.root_entries=224 | boot.oem=MTOO4050 & bpb.root_entries=512", "root-512" if b == 12 else "root-224")]
    if b == 12:
        rows.append(("BOOT-033", "boot.oem=MTOO4050 & boot.code>=1 & boot.sig55", "mbr-first"))
    forms(im, *rows)
im = vol("fat-32-mformat", 32, size="40M", purpose="A FAT32 volume that mformat made: a backup boot sector, and no copy of FSInfo behind it.")
im.format = ["mformat", "-i", "$IMG", "-F", "-N", "1234abcd", "-T", "81920", "-h", "8", "-s", "32", "::"]
forms(im, ("FSINFO-013", "info.valid & info.trail & backup.same & !backup.info", "-", UNREAD))
im = vol("fat-12-mformat-2m", 12, tree=False, readonly=True, purpose="A disk that mformat -2 made: the boot sector of the 2M format, and one FAT written of two.")
im.format = ["mformat", "-i", "$IMG", "-f", "1440", "-N", "1234abcd", "-2", "18", "::"]
im.ed("file", "/:0", "README  TXT", 1500, "/README.TXT", "$SEED")
with im.case("BOOT-023", "boot.oem=2M-STV04 & bpb.fats=2", "second-fat", root=True, held="the format command makes the form"):
    im.ed("fill", "sector:10+0", 9 * 512, "0")

forms(IMAGES["fat-32-label"], ("ROOT-012", None, "label-shown"))

# ---- the largest folders: most slots are deleted entries, with live ones at the beginning, about the middle and at the end
for cid, n in (("DIR-010", 65536), ("DIR-030", 65552)):
    for b in (16, 32):
        im = vol(f"fat-{b}-folder-of-{n}", b, "-s", 1, tree=False, variant=None if b == 16 else "32", purpose=f"A folder of {n} slots on FAT{b}, {n // 16} clusters of 512 bytes.")
        im.mk("/BIG")
        with im.case(cid, f"entry.type=dir & dir.slots={n} & chain.clusters={n // 16}", "dir-slots-16-bits", at="/BIG", root=True):
            im.ed("grow", "/BIG", n // 16 - 1)
            im.ed("rows", "/BIG:2", 2, 65535 if n == 65536 else 65536, "F%07d.TXT")
            im.ed("erase", "/BIG:20", 32750)
            im.ed("erase", "/BIG:32775", 65525 - 32775)
            if b == 32:
                im.ed("count")

# ---- the FATs
im = vol("fat-12-360k-one-sector-clusters", 12, "-s", 1, size="360K", purpose="A 360 KB floppy with clusters of one sector: each FAT is three sectors.")
forms(im, ("TABLE-010", "layout.fat_bits=12 & bpb.sec_per_clus=1 & bpb.sectors16=720 & bpb.fat_length16<=3", "-", COMMON))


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


im = vol("fat-16-second-fat-stale", 16, purpose="The second FAT has an older chain for a file.")
with im.case("TABLE-004", "!table.copies_same & layout.fat_bits=16", "second-fat", root=True):
    fork(im)
for v, cid, rule, how in (("0x0080", "TABLE-023", "bpb.mirror_off & bpb.active=0 & !table.copies_same", "second-fat"), ("0x0081", "TABLE-024", "bpb.mirror_off & bpb.active=1 & !table.copies_same", "active-fat-by-flags second-fat"),
                          ("0x0001", "TABLE-031", "!bpb.mirror_off & bpb.active=1 & !table.copies_same", "active-fat-number-only")):
    im = vol(f"fat-32-flags-{v[2:]}", 32, purpose=f"FAT32 with the flags {v} and FATs that differ: Linux reads the first, whatever the flags say.")
    with im.case(cid, rule, how, root=True):
        fork(im)
        flags(im, v)
im = vol("fat-16-first-fat-damaged", 16, tree=True, purpose="A file whose chain is gone in the first FAT and whole in the second.")
with im.case("TABLE-027", "layout.fat_bits=16 & chain.end=free & entry.type=file", "second-fat free-link-is-end", at="/A.BIN", root=True):
    im.w("/A.BIN", 4096)
    im.ed("fat", "clus:/A.BIN:1", 0, "--copy", 0)
    im.ed("fat", "clus:/A.BIN:0", 0, "--copy", 0)
for cid, slug, how, fill in (("TABLE-006", "fat-16-fat-larger", "free-over-fat", None), ("TABLE-030", "fat-16-fat-larger-and-used", "used-over-fat", "0xFFF7")):
    im = vol(slug, 16, tree=False, purpose="FATs with room for more clusters than there are" + ("; the entries behind the last cluster say bad." if fill else "."))
    with im.case(cid, "layout.fat_spare_sectors>=1 & layout.fat_bits=16" if not fill else "layout.fat_spare_sectors>=1 & table.spare_used>=2000", how, "" if how != "-" else "the entries belong to no cluster: a reader that counts them has another number of bad or used clusters",
                 root=True):
        im.ed("clusters", 4589)
        if fill:
            im.ed("fats", "max", 8192 - 4591, fill)
    used(im)

# ---- the state
STATES = [  # slug, width, state byte, FAT[1], case, rule, mistakes, more cases
    ("dirty", 16, "01", None, "STATE-002", "layout.fat_bits=16 & boot.state=1 & table.clean", "dirty-not-read", [("STATE-012", "boot.dirty & table.clean | !boot.dirty & !table.clean & layout.fat_bits>=16", "dirty-not-read")]),
    ("dirty", 32, "01", None, "STATE-003", "layout.fat_bits=32 & boot.state=1", "dirty-not-read", [("STATE-012", None, "dirty-not-read"), ("STATE-016", "layout.fat_bits=32 & boot.dirty & table.clean", "dirty-not-read")]),
    ("state-02", 16, "02", None, "STATE-004", "layout.fat_bits=16 & boot.state=2", "dirty-any-bit", []),
    ("state-80", 16, "80", None, "STATE-005", "boot.state=0x80", "dirty-any-bit", []),
    ("dirty", 12, "01", None, "STATE-006", "layout.fat_bits=12 & boot.state=1", "dirty-not-read", []),
    ("error-bit-clear", 16, None, "0xBFFF", "STATE-007", "table.entry1=0xBFFF", "dirty-from-fat-error", []),
    ("clean-and-error-bit-clear", 16, None, "0x3FFF", "STATE-008", "table.entry1=0x3FFF", "dirty-from-fat", []),
    ("clean-bit-clear", 32, None, "0x07FFFFFF", "STATE-009", "table.entry1=0x07FFFFFF | table.entry1=0x7FFF", "dirty-from-fat", [("STATE-012", None, "dirty-from-fat")]),
    ("clean-bit-clear", 16, None, "0x7FFF", "STATE-009", None, "dirty-from-fat", [("STATE-012", None, "dirty-from-fat")]),
    ("error-bit-clear", 32, None, "0x0BFFFFFF", "STATE-010", "table.entry1=0x0BFFFFFF", "dirty-from-fat-error", []),
    ("dirty-and-clean-bit-clear", 16, "01", "0x7FFF", "STATE-013", "boot.dirty & !table.clean & layout.fat_bits>=16", "dirty-not-read", []),
    ("dirty-and-clean-bit-clear", 32, "01", "0x07FFFFFF", "STATE-013", None, "dirty-not-read", []),
    *[("dirty-and-surface-test", b, "03", None, "BOOT-022", "boot.state=3", "dirty-not-read", []) for b in (12, 16, 32)]]
for slug, b, state, entry, cid, rule, how, more in STATES:
    im = vol(f"fat-{b}-{slug}", b, variant=str(b), purpose=f"FAT{b}: the state byte is 0x{state or '00'}" + (f", FAT[1] is {entry}." if entry else "."))
    with im.case(cid, rule, how, root=True):
        if state:
            im.ed("put", W[b][1], state)
        if entry:
            im.ed("fat", 1, entry, "--raw")
    for row in more:
        with im.case(*row, root=True, held="the volume of another case has it too"):
            pass
im = vol("fat-32-entry-1-high-bits", 32, purpose="FAT[1] of FAT32 has its high four bits set, as mformat leaves it.")
with im.case("STATE-011", "layout.fat_bits=32 & table.entry1=0xFFFFFFFF", "fat1-unmasked", root=True):
    im.ed("fat", 1, "0xFFFFFFFF", "--raw")
im = vol("fat-32-dirty-in-backup-too", 32, variant="both", purpose="FAT32: the boot sector and its backup both say dirty.")
with im.case("STATE-016", None, "dirty-not-read", root=True):
    both(im, 65, "01")
for b, sig in ((16, "00"), (32, "00")):                         # 0xFF shows the same mistake
    im = vol(f"fat-{b}-signature-{sig}-state-used", b, variant=f"{b}-{sig}", purpose=f"FAT{b} with the extended boot signature 0x{sig.upper()}: other bytes stand where the state and the serial number are read.")
    with im.case("STATE-015", "boot.bootsig=0 & boot.serial=0xEFBEADDE | boot.bootsig=255 & boot.serial=0xEFBEADDE", "serial-needs-28-or-29", root=True):
        both(im, W[b][1], ("fe" if sig == "00" else "bb") + sig + "deadbeef")
for copy in (1, 0):
    im = vol(f"fat-32-active-1-dirty-in-{copy}", 32, variant=f"copy-{copy}", purpose=f"FAT32 whose flags name the second FAT; FAT[1] says not clean in the {'second' if copy else 'first'} only.")
    with im.case("STATE-017", "bpb.mirror_off & bpb.active=1 & !table.copies_same", "dirty-from-fat" if not copy else "-", "" if not copy else "Linux takes the state from the boot sector: a reader that takes it from the active FAT says dirty", root=True):
        flags(im, "0x0081")
        im.ed("fat", 1, "0x07FFFFFF", "--copy", copy)

# ---- FSInfo
def info(slug, cid, rule, how, *edits, shows="", purpose="", variant=None, **k):
    im = vol(slug, 32, *k.pop("args", ()), purpose=purpose, variant=variant, **k)
    with im.case(cid, rule, how, shows, root=True):
        for e in edits:
            im.ed(*e)
    return im


info("fat-32-info-unknown", "FSINFO-002", "info.valid & info.free_unknown & info.next_unknown", "info-count-unchecked", ("put", "fsinfo+free_count", "ff" * 8), purpose="FSInfo knows neither the free count nor a free cluster.")
info("fat-32-info-count-unknown", "FSINFO-017", "info.valid & info.free_unknown & !info.next_unknown", "info-count-unchecked", ("put", "fsinfo+free_count", "ff" * 4), purpose="FSInfo does not know the free count.")
info("fat-32-info-count-wrong", "FSINFO-003", "info.valid & info.free=0 & table.free>=1", "info-count-trusted", ("put", "fsinfo+free_count", "00" * 4), purpose="FSInfo says that no cluster is free, and most are.")
for v, h in (("above", "max"), ("0", "0")):
    info(f"fat-32-info-next-{v}", "FSINFO-004", "info.valid & info.next_outside", "info-hint-checked", ("set", "fsinfo+next_free", h), shows=UNREAD, variant=v, purpose=f"FSInfo's next free cluster is {'one above the last' if v == 'above' else '0'}.")
for n in (2, 8):
    info(f"fat-32-info-in-sector-{n}", "FSINFO-007", "info.sector>=2 & info.valid", "info-1-required", ("copy", "sector:1+0", f"sector:{n}+0", 512), ("fill", "sector:1+0", 512, "0"), ("set", "bpb+info_sector", n), ("set", "bkboot+info_sector", n),
         shows="a reader that looks in sector 1 finds no FSInfo", variant=str(n), purpose=f"FSInfo lies in sector {n}, where the boot sector says, and sector 1 is empty.")
info("fat-32-info-sector-0", "FSINFO-008", "bpb.info_sector=0 & info.valid", "info-zero-refused", ("put", "bpb+info_sector", "0000"), ("put", "bkboot+info_sector", "0000"), shows="0 is no sector for it: a reader that reads the boot sector as FSInfo finds none", purpose="The boot sector names sector 0 for FSInfo, which lies in sector 1.")
for v, args in (("32-reserved", ()),):                          # with 8 reserved sectors the same mistake shows
    info(f"fat-32-info-ffff-{v}", "FSINFO-009", "bpb.info_sector=0xFFFF & !info.missing & !info.valid", "info-signatures-required", ("put", "bpb+info_sector", "ffff" + ("ffff" if args else "")), *([("put", "bkboot+info_sector", "ffff")] if not args else []),
         args=args, variant=v, purpose="The boot sector says 0xFFFF for FSInfo, none; the disk has a sector of that number.", kernel_warnings_expected=True)
info("fat-32-backup-is-info", "FSINFO-019", "bpb.backup_sector=1 & bpb.info_sector=1 & info.valid", "backup-boot-read", ("set", "bkboot+backup_sector", 1), ("set", "bpb+backup_sector", 1), purpose="The boot sector names one sector for its backup and for FSInfo.")
info("fat-32-boot-copy-for-info", "BPB-057", "bpb.reserved=2 & bpb.backup_sector=1 & info.is_boot", "info-signatures-required", ("set", "bpb+backup_sector", 1), ("copy", "0", "sector:1+0", 512), args=("-R", 2), purpose="Two reserved sectors: the second is the backup boot sector and named as FSInfo too.",
     kernel_warnings_expected=True)
im = vol("fat-32-info-next-in-use", 32, purpose="FSInfo's next free cluster is one in use, as Linux leaves it.")
forms(im, ("FSINFO-005", "info.valid & !info.next_free & !info.next_outside & !info.next_unknown", "-", UNREAD))
skip("BOOT-024", "the case is the sector size of the device below, 4096 bytes: the image is the plain FAT16 volume, and the view's device has 512")
