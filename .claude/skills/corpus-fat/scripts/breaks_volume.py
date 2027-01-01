"""The broken volumes (designlib.py). An image holds one break; what the broken field leads
a reader to is laid out so that it shows: another folder, an old file's data, lines that say where they are."""
from designlib import brk, old_folder

OUT = "outside the volume"


def beyond(im, sectors, more=16):
    """The disk goes on behind the volume, with lines that say so."""
    im.ed("sectors", sectors + more)
    im.ed("lines", f"sector:{sectors}", more * 512, OUT)



# ---- the layout
with brk("FAT-GRD-BOOT-047", 16, "sector-any", "The sector size is 0.", root=True) as im:
    im.ed("set", "bpb+sector_size", 0)
with brk("FAT-GRD-BOOT-048", 16, "cluster-any", "A cluster has 3 sectors: no power of two.", root=True) as im:
    im.ed("set", "bpb+sec_per_clus", 3)
with brk("FAT-GRD-BOOT-049", 16, "reserved-any", "There are 0 reserved sectors: the FAT would begin with the boot sector.", root=True) as im:
    im.ed("set", "bpb+reserved", 0)
with brk("FAT-GRD-BOOT-051", 12, "clusters-below-zero", "The volume ends one sector before its data area begins.", root=True) as im:
    im.ed("set", "bpb+sectors16", 32)
with brk("FAT-GRD-BOOT-052", 32, "data-sector-32-bits", "The FAT32 size is 2^31 too large: in 32 bits the data begins 1000 sectors behind its old place, where an old folder lies.", root=True) as im:
    old_folder(im, "cluster:1002", dots=False)                 # before the edit: an address is worked out from the boot sector as it is
    im.ed("stream", "cluster:1015", 500, "$SEED", "/OLDFILE.TXT")
    im.ed("set", "bkboot+fat_length32", "0x8000046A")
    im.ed("set", "bpb+fat_length32", "0x8000046A")
with brk("FAT-DMG-BOOT-053", 12, "total-within-disk disk-end-zeros", "The disk ends inside the volume, between the two clusters of a folder and before the data of a file.") as im:
    im.mk("D1")
    im.names("D1", 1, 13, "F%02d.TXT")
    im.w("D1/F14.TXT", 100)
    im.w("D1/F15.TXT", 100)
    im.w("FAR.TXT", 400)
    im.ed("move", "@/D1", 1, 2000)
    im.ed("move", "@/FAR.TXT", 0, 2100)
    im.ed("sectors", 1500)
with brk("FAT-GRD-BOOT-054", 32, "fatlen-any", "FAT32 with a FAT of 0 sectors.", root=True) as im:
    for s in ("bkboot", "bpb"):
        im.ed("set", f"{s}+fat_length32", 0)
with brk("FAT-GRD-BOOT-055", 32, "cluster-number-unchecked", "The FAT32 root is the first cluster behind the volume, where an old folder lies.", root=True) as im:
    beyond(im, 81920)
    im.ed("fats", "max", 1, "0x0FFFFFFF")
    old_folder(im, "sector:81920", dots=False)
    im.ed("set", "bpb+root_cluster", "max")
with brk("FAT-DMG-BOOT-056", 32, "backup-boot-read", "The backup boot sector gives the volume another size than the first one does.", root=True) as im:
    im.ed("set", "bkboot+sectors32", 81919)

with brk("FAT-DMG-FSINFO-003", 32, "info-unchecked", "The FSInfo sector is all zeros. The mount trusts its free count.", mount=["usefree"], root=True) as im:
    im.ed("fill", "fsinfo+0", 512, 0)

# ---- label, root, state
with brk("FAT-VAL-LABEL-017", 12, "zero-is-free", "The only live label entry of the root lies behind the end marker.", "-n", "TESTLABEL", root=True) as im:
    im.ed("put", "dir:/:0+0", "e5")
    im.ed("entry", "/:20", "OTHERNAME  ", "0x08", 0, 0)

# ---- the FAT
with brk("FAT-VAL-CHAIN-030", 16, "fat-room-unchecked fat-room-needed", "The volume has more clusters than its FAT has entries.", root=True) as im:
    im.ed("set", "bpb+sectors16", 33300)
    im.ed("sectors", 33300)

# ---- sector 0
with brk("FAT-DMG-BOOT-058", 32, "dos1x-any-size", "Sector 0 of a FAT32 volume is lost (all zero); the backup boot sector at sector 6 is whole.", root=True) as im:
    im.ed("fill", "sector:0+0", "512", "0")
