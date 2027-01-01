"""The broken files, folders, chains and names (designlib.py)."""
from breaks_volume import beyond
from designlib import DOT, DOTDOT, brk, old_folder

END = {12: 2880, 16: 32768, 32: 81920}                         # the sectors of the plain volumes

FOLDER_LOOP = [{"text": t, "reason": "the folder has the cluster of a folder above it, so the driver shows that one's entries here again, one level deep, until it refuses the next round; mdir prints them once, "
                "under the first name"} for t in ("/D01/D02/D03",)]
ZERO_START = {"text": "corrupted directory (invalid entries)", "reason": "fsck.fat sets the folder's first cluster to 0, and the driver refuses a folder without clusters: its error, in the boot that reads the checked volume"}

# ---- chains
with brk("FAT-GRD-CHAIN-026", 16, "cluster-number-unchecked bad-link-is-end", "The second cluster of a file is linked to the first number behind the volume.") as im:
    im.w("HELLO.TXT", 4 * 2048)
    beyond(im, END[16])
    im.ed("fat", "max", "max+1")                               # the driver reads the first cluster outside, not its entry
    im.ed("fat", "max+1", "eoc")
    im.ed("fat", "clus:@/HELLO.TXT:1", "max")
with brk("FAT-GRD-CHAIN-027", 16, "loop-is-end whole-chain-needed", "The third cluster of a file of four is linked to the first.") as im:
    im.w("HELLO.TXT", 4 * 2048)
    im.ed("fat", "clus:@/HELLO.TXT:3", 0)
    im.ed("fat", "clus:@/HELLO.TXT:2", "clus:@/HELLO.TXT:0")

# ---- folders
with brk("FAT-DMG-DIR-022", 16, "dotdot-checked", "The .. of a folder says that it lies in the root, and it does not.") as im:
    im.mk("D1", "D1/SUB")
    im.w("D1/SUB/SOME.TXT", 700)
    im.ed("set", "dir:@/D1/SUB:1+start", 0)
with brk("FAT-GRD-DIR-023", 12, "cluster-number-unchecked", "The first cluster of a folder is 1, which no cluster has; where it would lie, an old folder does.",
         accepted=[ZERO_START]) as im:
    im.mk("D1")
    im.w("D1/IN.TXT", 700)
    old_folder(im, "cluster:1", own=1)
    im.ed("start", "@/D1", 1)
with brk("FAT-GRD-DIR-024", 16, "free-link-is-end", "The first cluster of a folder is linked to a free one, where the end of an old folder lies.") as im:
    im.mk("D1")
    im.names("D1", 1, 100)
    old_folder(im, "cluster:1000", dots=False)
    im.ed("fat", "clus:@/D1:0", 1000)

# ---- files
with brk("FAT-GRD-FILE-010", 16, "cluster-number-unchecked", "The first cluster of a file is the first number behind the volume.") as im:
    im.w("HELLO.TXT", 700)
    beyond(im, END[16])
    im.ed("fat", "clus:@/HELLO.TXT:0", 0)
    im.ed("start", "@/HELLO.TXT", "max")
with brk("FAT-DMG-FILE-011", 16, "short-chain-is-end", "A file is larger than its chain of one cluster.") as im:
    im.w("HELLO.TXT", 700)
    im.ed("set", "entry:@/HELLO.TXT+size", 4096)
with brk("FAT-GRD-FILE-012", 16, "size-signed short-chain-is-end", "A file of one cluster has the size 0xFFFFFFFF.") as im:
    im.w("HELLO.TXT", 700)
    im.ed("set", "entry:@/HELLO.TXT+size", "0xFFFFFFFF")
with brk("FAT-GRD-FILE-013", 16, "folder-loop-unchecked", "The first cluster of a folder is that of the folder two levels up.", accepted=FOLDER_LOOP) as im:
    im.mk("D01", "D01/D02", "D01/D02/D03")
    for d in ("D01", "D01/D02", "D01/D02/D03"):
        im.w(f"{d}/IN{d[-1]}.TXT", 700)
    im.ed("delete", "@/D01/D02/D03/IN3.TXT")
    im.ed("fat", "clus:@/D01/D02/D03:0", 0)
    im.ed("start", "@/D01/D02/D03", "clus:@/D01:0")


# ---- long names
def twin(im, name="LongFileName14", spare=None):
    """Two files whose long names are the same after the last edit: the slots of the first (3 and 4, its short entry 5) are for the break. A
    reader that takes them opens the first file by the name of the second."""
    at, bare = ("/", name[1:]) if name[0] == "/" else ("@", name)
    front = name[:-len(bare)]
    im.w(front + "BEFORE.TXT", 300)
    im.w(front + "M" + bare[1:], 700)
    if spare:
        im.w(spare, 100)
    im.w(name, 900)
    if spare:
        im.vm("rm", "@/" + spare)
    im.ed("put", f"dir:{at}:4+1", "4c")


def three(im, name="LongFileName14"):
    """A file before, the one with the long name in slots 3 to 5 of the folder, one behind it."""
    im.w("BEFORE.TXT", 300)
    im.w(name, 700)
    im.w("AFTER.TXT", 400)


NAME = "@/LongFileName14"
with brk("FAT-GRD-LFN-023", 12, "long-any-order", "The first slot of a long name of 20 slots says 21.") as im:
    name = "abcdefghij" * 25 + "vwxyz"
    im.w("b" + name[1:], 700)
    im.w(name, 900)
    im.ed("put", "dir:@:21+1", "61")                           # the two long names are one now, and the first is broken
    im.ed("put", "dir:@:2+0", "55")
with brk("FAT-GRD-LFN-024", 12, "name-255-bytes", "A long name of 260 characters: the last slot is full.") as im:
    im.w("abcdefghij" * 25 + "vwxyz", 700)
    at = "slot:@/" + "abcdefghij" * 25 + "vwxyz:20"
    im.ed("put", at + "+20", "580058005800")
    im.ed("put", "dir:@:2+28", "58005800")
with brk("FAT-GRD-LFN-025", 12, "long-any-order", "The first slot of a long name says 0 slots.") as im:
    three(im)
    im.ed("put", f"slot:{NAME}:2+0", "40")
with brk("FAT-DMG-LFN-026", 12, "orphan-set-shown", "A create stopped after the long-name slots: the short entry is not there, and the sector holds the slots, then zeros.",
         folder="FAT-DMG-LFN-026") as im:
    im.w("BEFORE.TXT", 300)
    im.w("LongFileName14", 0)
    im.vm("sync")
    im.ed("fill", f"entry:{NAME}", "32", "00")
with brk("FAT-CHK-LFN-027", 12, "long-type-checked", "Byte 12 of a long-name slot is 1.") as im:
    three(im, "LongFileName.txt")
    im.ed("put", "slot:@/LongFileName.txt:1+12", "01")


with brk("FAT-GRD-LFN-028", 12, "name-any-character", "The first character of a long name is 0.",
         shows="an entry with an empty name, under which the file is not found; a reader that falls back to the short name reads the file, which is as good") as im:
    im.w("Hello.txt", 700)
    im.w("AFTER.TXT", 400)
    im.ed("put", "slot:@/Hello.txt:1+1", "0000")


# ---- short names
def short(cid, m, text, at, data, **kw):
    with brk(cid, 12, m, text, **kw) as im:
        im.w("ABCDEFGH.TXT", 300)
        im.w("LATER.TXT", 700)
        im.ed("put", f"entry:@/ABCDEFGH.TXT+{at}", data)


short("FAT-VAL-SFN-020", "short-bad-hidden", "A short name has an asterisk in it.", 3, "2a", slug="fat-val-shared")
short("FAT-VAL-SFN-020", "short-zero-skipped short-zero-kept", "A short name has a zero byte in its first part.", 3, "00", slug="fat-val-shared-2")
short("FAT-GRD-SFN-021", "name-any-character", "A short name has a slash in it.", 3, "2f")
