"""The broken volumes: FAT-INV-BOOT, -BPB, -FSINFO, -LABEL, -ROOT, -STATE, -TABLE (designlib.py). An image holds one break; what the broken field leads
a reader to is laid out so that it shows: another folder, an old file's data, lines that say where they are."""
from designlib import DOT, brk, old_folder, skip

HUGE = ["-s", 1, "-a", "-R", 33]                               # with 136314891 KiB: 268435445 clusters, FATs of 2097152 sectors, the data from sector 4194337 on
OUT = "outside the volume"


def beyond(im, sectors, more=16):
    """The disk goes on behind the volume, with lines that say so."""
    im.ed("sectors", sectors + more)
    im.ed("lines", f"sector:{sectors}", more * 512, OUT)


# ---- boot sector
with brk("BOOT-001", 0, 16, "label-any-bootsig", "FAT16: the extended boot signature is 0, so the bytes behind it are no serial number and no label.", root=True) as im:
    im.ed("text", "bpb+label", 11, "OLD TEXT")
    im.ed("put", "bpb+bootsig", "00")
with brk("BOOT-001", 1, 32, "label-any-bootsig", "FAT32: the extended boot signature is 0x80, in both boot sectors.", root=True) as im:
    for s in ("bpb", "bkboot"):
        im.ed("text", f"{s}+label", 11, "OLD TEXT")
        im.ed("put", f"{s}+bootsig", "80")

# ---- the layout
with brk("BPB-001", 0, 16, "sector-any", "The sector size is 1000: no power of two.", root=True) as im:
    im.ed("set", "bpb+sector_size", 1000)
with brk("BPB-001", 1, 16, "sector-any", "The sector size is 0.", root=True) as im:
    im.ed("set", "bpb+sector_size", 0)
with brk("BPB-002", 0, 16, "cluster-any", "A cluster has 3 sectors: no power of two.", root=True) as im:
    im.ed("set", "bpb+sec_per_clus", 3)
with brk("BPB-003", 0, 16, "reserved-any", "There are 0 reserved sectors: the FAT would begin with the boot sector.", root=True) as im:
    im.ed("set", "bpb+reserved", 0)
with brk("BPB-004", 0, 16, "fats-any", "The volume says that it has no FAT.", root=True) as im:
    im.ed("set", "bpb+fats", 0)
with brk("BPB-004", 1, 16, "fats-is-2", "The volume says that it has three FATs and holds two: the root is looked for in the data area, where an old folder lies.", root=True) as im:
    old_folder(im, "cluster:2", dots=False)                    # one FAT is as long as the root here: the root moves to the first data cluster
    im.ed("set", "bpb+fats", 3)
with brk("BPB-005", 0, 16, "root-512 fat32-by-root-entries", "FAT16 with 0 root entries: a root that holds nothing.", root=True) as im:
    im.ed("set", "bpb+root_entries", 0)
with brk("BPB-005", 1, 16, "root-entries-any", "511 root entries: they do not fill their last sector.", root=True) as im:
    im.ed("set", "bpb+root_entries", 511)
with brk("BPB-006", 0, 12, "clusters-below-zero", "The volume ends one sector before its data area begins.", root=True) as im:
    im.ed("set", "bpb+sectors16", 32)
with brk("BPB-006", 1, 12, "cluster-number-unchecked", "The volume ends where its data area begins: it has no cluster, and what lies behind it is not its own.", root=True,
         accepted=[{"text": "fat_get_cluster: invalid start cluster", "reason": "no cluster of any file is inside the volume, so each view has this error for each file; fsck.fat gives up and changes nothing, so the checked volume has it too"}]) as im:
    im.ed("lines", "cluster:2", 100 * 512, OUT)
    im.ed("set", "bpb+sectors16", 33)
with brk("BPB-006", 2, 32, "data-sector-32-bits", "The FAT32 size is 2^31 too large: in 32 bits the data begins 1000 sectors behind its old place, where an old folder lies.", root=True) as im:
    old_folder(im, "cluster:1002", dots=False)                 # before the edit: an address is worked out from the boot sector as it is
    im.ed("stream", "cluster:1015", 500, "$SEED", "/OLDFILE.TXT")
    im.ed("set", "bkboot+fat_length32", "0x8000046A")
    im.ed("set", "bpb+fat_length32", "0x8000046A")
with brk("BPB-007", 0, 12, "disk-end-zeros", "The volume is two sectors longer than its disk, and a file lies in the last cluster.") as im:
    im.w("FAR.TXT", 400)
    im.w("NEAR.TXT", 400)
    im.ed("set", "bpb+sectors16", 2882)
    im.ed("fat", 2849, "eoc")
    im.ed("fat", "clus:@/FAR.TXT:0", 0)
    im.ed("start", "@/FAR.TXT", 2849)
skip("INV-BPB-007-b1", "a disk shorter than one sector: the VM and the VHDX container round a disk up to whole sectors, so the driver would see zeros behind the 256 bytes and not a failed read")
with brk("BPB-007", 2, 12, "total-within-disk disk-end-zeros", "The disk ends inside the volume, between the two clusters of a folder and before the data of a file.") as im:
    im.mk("D1")
    im.names("D1", 1, 13, "F%02d.TXT")
    im.w("D1/F14.TXT", 100)
    im.w("D1/F15.TXT", 100)
    im.w("FAR.TXT", 400)
    im.ed("move", "@/D1", 1, 2000)
    im.ed("move", "@/FAR.TXT", 0, 2100)
    im.ed("sectors", 1500)
skip("INV-BPB-008-b0", "retired: the driver refuses it, and everything behind the refusal is right, so a reader that doesn't look shows nothing wrong")
with brk("BPB-009", 0, 32, "fatlen-any", "FAT32 with a FAT of 0 sectors.", root=True) as im:
    for s in ("bkboot", "bpb"):
        im.ed("set", f"{s}+fat_length32", 0)
with brk("BPB-010", 0, 32, "fatlen-16-first", "FAT32 with a 16-bit FAT size that is not 0, in both boot sectors: a FAT16 volume with too many clusters.", root=True) as im:
    for s in ("bkboot", "bpb"):
        im.ed("set", f"{s}+fat_length16", 630)
with brk("BPB-010", 1, 32, "fat32-by-root-entries", "A small FAT32 volume with a 16-bit FAT size that is not 0, in both boot sectors: a FAT16 volume without a root.", size="32M", root=True) as im:
    for s in ("bkboot", "bpb"):
        im.ed("set", f"{s}+fat_length16", 504)
with brk("BPB-011", 0, 16, "fat32-by-count", "A volume with a 16-bit FAT size and 65525 clusters, one more than FAT16 can have.", "-s", 1, "-a", "-r", 496, size="33034K", clusters=512, root=True) as im:
    im.ed("set", "bpb+sectors32", 66069)
    im.ed("sectors", 66069)
with brk("BPB-012", 0, 32, "root-zero-is-2", "The FAT32 root is cluster 0: a root that holds nothing.", root=True) as im:
    im.ed("set", "bpb+root_cluster", 0)
with brk("BPB-012", 1, 32, "cluster-number-unchecked", "The FAT32 root is cluster 1, a number that no cluster has.", root=True) as im:
    im.ed("set", "bpb+root_cluster", 1)
with brk("BPB-012", 2, 32, "cluster-number-unchecked", "The FAT32 root is the first cluster behind the volume, where an old folder lies.", root=True) as im:
    beyond(im, 81920)
    im.ed("fats", "max", 1, "0x0FFFFFFF")
    old_folder(im, "sector:81920", dots=False)
    im.ed("set", "bpb+root_cluster", "max")
with brk("BPB-012", 3, 32, "free-link-is-end", "The FAT32 root is a free cluster, where an old folder lies.", root=True) as im:
    old_folder(im, "cluster:1000", dots=False)
    im.ed("set", "bpb+root_cluster", 1000)
with brk("BPB-013", 0, 32, "backup-boot-read", "The backup boot sector gives the volume another size than the first one does.", root=True) as im:
    im.ed("set", "bkboot+sectors32", 81919)
with brk("BPB-014", 0, 16, "fat32-by-root-entries", "FAT16 with a FAT size of 0: the serial number and the label stand where FAT32 has its own.", root=True) as im:
    im.ed("set", "bpb+fat_length16", 0)
with brk("BPB-015", 0, 32, "info-unchecked", "FSInfo is looked for in the first sector of the FAT. The mount trusts its free count.", mount=["usefree"], root=True) as im:
    im.ed("set", "bpb+info_sector", 32)
with brk("BPB-015", 1, 32, "no-chain-behind-first", "One reserved sector is left: FSInfo and the backup lie in what is now the FAT.", root=True) as im:
    im.ed("set", "bpb+reserved", 1)
with brk("BPB-016", 0, 12, "dos1x-any-size", "A disk of 400 KB without a BPB: no DOS 1 floppy has this size.", "-s", 2, "-r", 112, "-M", "0xff", size="320K", clusters=512, mount=["dos1xfloppy"], root=True) as im:
    im.ed("fill", 11, 17, 0)
    im.ed("sectors", 800)

# ---- FSInfo
WRONG = 12345                                                  # a free count that is not right
with brk("FSINFO-001", 0, 32, "info-struct-only", "The first signature of FSInfo is wrong, and so is its free count. The mount trusts the count.", mount=["usefree"], root=True) as im:
    im.ed("set", "fsinfo+free_count", WRONG)
    im.ed("set", "fsinfo+lead_sig", "0x41615253")
with brk("FSINFO-002", 0, 32, "info-unchecked", "The FSInfo sector is all zeros. The mount trusts its free count.", mount=["usefree"], root=True) as im:
    im.ed("fill", "fsinfo+0", 512, 0)
with brk("FSINFO-003", 0, 32, "info-count-unchecked", "FSInfo counts more free clusters than the volume has. The mount trusts the count.", mount=["usefree"], root=True) as im:
    im.ed("set", "fsinfo+free_count", "max-1")

# ---- label, root, state
with brk("LABEL-001", 0, 12, "zero-is-free", "The only live label entry of the root lies behind the end marker.", "-n", "TESTLABEL", root=True) as im:
    im.ed("put", "dir:/:0+0", "e5")
    im.ed("entry", "/:20", "OTHERNAME  ", "0x08", 0, 0)
with brk("ROOT-001", 0, 32, "loop-unchecked", "The only cluster of the FAT32 root is linked to itself. It is full, so no end marker stops a reader there.", root=True) as im:
    im.names(None, 1, 3)
    im.ed("fat", 2, 2)
with brk("ROOT-001", 1, 32, "cluster-number-unchecked", "The only cluster of the FAT32 root is linked to the first number behind the volume, where an old folder lies. It is full, so no end marker stops a reader there.",
         root=True) as im:
    im.names(None, 1, 3)
    beyond(im, 81920)
    im.ed("fats", "max", 1, "0x0FFFFFFF")
    old_folder(im, "sector:81920", dots=False)
    im.ed("fat", 2, "max")
with brk("STATE-001", 0, 32, "dirty-from-fat", "FAT[1] has the clean bit cleared in the first FAT copy and set in the second.", root=True) as im:
    im.ed("fat", 1, "0x07FFFFFF", "--copy", 0, "--raw")

# ---- the FAT
with brk("TABLE-001", 0, 16, "fat-room-unchecked fat-room-needed", "The volume has more clusters than its FAT has entries.", root=True) as im:
    im.ed("set", "bpb+sectors16", 33300)
    im.ed("sectors", 33300)
with brk("TABLE-001", 1, 16, "fat-room-needed", "The FAT size is halved: the root is looked for in the second FAT copy.", root=True) as im:
    im.ed("set", "bpb+fat_length16", 16)
with brk("TABLE-002", 0, 16, "fat0-checked", "FAT[0] holds the media byte with zeros above it.", root=True) as im:
    im.ed("fat", 0, "0x00F8")
with brk("TABLE-004", 0, 16, "whole-chain-needed", "The last FAT entry of a file holds the reserved value 0xFFF0.") as im:
    im.w("C.TXT", 8000)
    im.ed("fat", "clus:@/C.TXT:-1", "0xFFF0")
with brk("CHAIN-001", 0, 32, "count-any", "FAT32 with 268435447 clusters, one more than the numbers below the marks can name. A file runs through the last one, whose number is an end mark.", *HUGE, size="136314891K",
         shows="CHAIN.BIN, 1500 bytes, ends after its first cluster: 512 bytes, or an error, since 0x0FFFFFF8 is an end mark too") as im:
    im.w("CHAIN.BIN", 1500)
    im.ed("sectors", 272629784)
    im.ed("set", "bpb+sectors32", 272629784)
    im.ed("move", "@/CHAIN.BIN", 1, 0x0FFFFFF8)
with brk("TABLE-003", 0, 32, "fat-bytes-32-bit", "The FAT has 2^32 entries: a count of 32 bits is 0. An old folder lies where the root is looked for.", *HUGE, size="136314891K", root=True) as im:
    old_folder(im, "sector:67108897", dots=False)
    im.ed("set", "bpb+fat_length32", 1 << 25)
with brk("TABLE-003", 1, 32, "fat-bytes-32-bit", "The FAT has 2^32 + 128 entries: a count of 32 bits is 128. The data were copied to where the volume says they are.", *HUGE, size="136314891K", root=True,
         accepted=[{"text": '"path": "/", "fact": "clusters"', "reason": "the case itself: the driver counts the entries of the FAT with 32 bits, so it knows 126 clusters; the dump counts them all"},
                   {"text": '"path": "/", "fact": "free"', "reason": "as for the clusters: the driver looks for free ones among its 126"}]) as im:
    im.w("/BIG.TXT", 70000)
    im.ed("copy", "sector:4194337", "sector:67108899", 400 * 512)
    im.ed("set", "bpb+fat_length32", (1 << 25) + 1)
