"""The broken files, folders, chains and names: FAT-INV-ATTR, -CHAIN, -DIR, -FILE, -LFN, -SFN (designlib.py)."""
from breaks_volume import OUT, beyond
from designlib import DOT, DOTDOT, brk, old_folder, skip

END = {12: 2880, 16: 32768, 32: 81920}                         # the sectors of the plain volumes

FOLDER_LOOP = [{"text": t, "reason": "the folder has the cluster of a folder above it, so the driver shows that one's entries here again, one level deep, until it refuses the next round; mdir prints them once, "
                "under the first name"} for t in ("/D1/SUB", "/D01/D02/D03")]
ZERO_START = {"text": "corrupted directory (invalid entries)", "reason": "fsck.fat sets the folder's first cluster to 0, and the driver refuses a folder without clusters: its error, in the boot that reads the checked volume"}
with brk("ATTR-001", 0, 12, "label-shown", "A folder of the root has the label bit too.", root=True) as im:
    im.mk("/SUBDIR")
    im.w("/SUBDIR/IN.TXT", 700)
    im.ed("set", "entry:/SUBDIR+attr", "0x18")
with brk("ATTR-002", 0, 12, "label-shown", "A file of the root has attribute 0x2F: all four bits of a long-name slot and one more.", root=True) as im:
    im.w("/HELLO.TXT", 700)
    im.ed("set", "entry:/HELLO.TXT+attr", "0x2f")

# ---- chains
with brk("CHAIN-002", 0, 16, "cluster-number-unchecked bad-link-is-end", "The second cluster of a file is linked to the first number behind the volume.") as im:
    im.w("HELLO.TXT", 4 * 2048)
    beyond(im, END[16])
    im.ed("fat", "max", "max+1")                               # the driver reads the first cluster outside, not its entry
    im.ed("fat", "max+1", "eoc")
    im.ed("fat", "clus:@/HELLO.TXT:1", "max")
with brk("CHAIN-003", 0, 16, "loop-is-end whole-chain-needed", "The third cluster of a file of four is linked to the first.") as im:
    im.w("HELLO.TXT", 4 * 2048)
    im.ed("fat", "clus:@/HELLO.TXT:3", 0)
    im.ed("fat", "clus:@/HELLO.TXT:2", "clus:@/HELLO.TXT:0")
with brk("CHAIN-003", 1, 16, "whole-chain-needed", "The last cluster of a file is linked to its second.") as im:
    im.w("HELLO.TXT", 4 * 2048)
    im.ed("fat", "clus:@/HELLO.TXT:3", "clus:@/HELLO.TXT:1")
with brk("CHAIN-004", 0, 16, "shared-refused", "The second cluster of a file is linked to the third of another: they share the end of their chains.") as im:
    im.w("HELLO.TXT", 4 * 2048)
    im.w("OTHER.TXT", 4 * 2048)
    im.ed("fats", "clus:@/OTHER.TXT:2", 2, 0)
    im.ed("fat", "clus:@/OTHER.TXT:1", "clus:@/HELLO.TXT:2")
with brk("CHAIN-004", 1, 16, "folder-once", "Two folders have the same cluster.",
         accepted=[ZERO_START, {"text": "/DB/A.TXT", "reason": "mdir prints the entries of the second folder once more under the name of the first, whose cluster it has, and none under its own name"}]) as im:
    im.mk("DA", "DB")
    im.w("DA/A.TXT", 700)
    im.w("DB/B.TXT", 800)
    im.ed("fat", "clus:@/DB/B.TXT:0", 0)
    im.ed("fat", "clus:@/DB:0", 0)
    im.ed("start", "@/DB", "clus:@/DA:0")
with brk("CHAIN-005", 0, 16, "free-from-chains", "Two clusters are linked and belong to no file.", root=True) as im:
    im.ed("fat", 100, 101)
    im.ed("fat", 101, "eoc")
    im.ed("stream", "cluster:100", 4096, "$SEED", "/LOST.DAT")
with brk("CHAIN-006", 0, 16, "bad-link-is-end", "The second cluster of a file is linked to number 1, which no cluster has.") as im:
    im.w("C.TXT", 4 * 2048)
    im.ed("fat", "clus:@/C.TXT:3", 0)
    im.ed("fat", "clus:@/C.TXT:2", 0)
    im.ed("fat", "clus:@/C.TXT:1", 1)
with brk("CHAIN-007", 0, 16, "short-chain-is-end", "The first cluster of a file is marked bad.") as im:
    im.w("C.TXT", 8000)
    im.ed("fat", "clus:@/C.TXT:0", "bad")
with brk("CHAIN-007", 1, 32, "end-from-f8", "The first cluster of the FAT32 root is marked bad: the driver ends the root there.", root=True) as im:
    im.names(None, 1, 20)
    im.ed("fat", 2, "bad")
with brk("CHAIN-007", 2, 16, "bad-end-is-error", "The last cluster of a file is marked bad.") as im:
    im.w("C.TXT", 8000)
    im.ed("fat", "clus:@/C.TXT:-1", "bad")
with brk("CHAIN-008", 0, 16, "free-link-is-end", "The second cluster of a file is a free one.") as im:
    im.w("C.TXT", 8000)
    im.ed("fat", "clus:@/C.TXT:1", 0)
with brk("CHAIN-008", 1, 16, "whole-chain-needed", "The last cluster of a file is linked to a free one.") as im:
    im.w("C.TXT", 8000)
    im.ed("fat", "clus:@/C.TXT:-1", "0x400")

# ---- folders
with brk("DIR-001", 0, 12, "dots-by-place", "The root holds an entry with the name of . in it.", root=True) as im:
    im.w("/MARK.TXT", 0)
    im.ed("name", "/MARK.TXT", DOT)
with brk("DIR-002", 1, 16, "dots-by-place", "The first two slots of a folder hold files, the next two .. and . in this order.") as im:
    im.mk("D1", "D1/SUB")
    im.w("D1/IN.TXT", 700)
    own, up = "clus:@/D1/SUB:0", "clus:@/D1:0"
    im.ed("entry", "@/D1/SUB:2", DOTDOT, "0x10", up, 0)
    im.ed("entry", "@/D1/SUB:3", DOT, "0x10", own, 0)
    im.ed("entry", "@/D1/SUB:0", "ONE     TXT", "0x20", 0, 0)
    im.ed("entry", "@/D1/SUB:1", "TWO     TXT", "0x20", 0, 0)
with brk("DIR-003", 0, 16, "dotdot-checked", "The .. of a folder says that it lies in the root, and it does not.") as im:
    im.mk("D1", "D1/SUB")
    im.w("D1/SUB/SOME.TXT", 700)
    im.ed("set", "dir:@/D1/SUB:1+start", 0)
with brk("DIR-004", 0, 16, "dir-size-is-end", "A folder of two clusters has the size of one in its entry.") as im:
    im.mk("D1")
    im.names("D1", 1, 100)
    im.ed("set", "entry:@/D1+size", 2048)
with brk("DIR-005", 0, 16, "loop-unchecked", "The last cluster of a folder is linked to its first.") as im:
    im.mk("D1")
    im.names("D1", 1, 100)
    im.ed("fat", "clus:@/D1:-1", "clus:@/D1:0")
with brk("DIR-006", 0, 16, "dir-start-unchecked", "The first cluster of a folder is 0, which names the root.") as im:
    im.mk("D1")
    im.w("D1/IN.TXT", 700)
    im.ed("fat", "clus:@/D1:0", 0)
    im.ed("start", "@/D1", 0)
with brk("DIR-006", 1, 32, "dir-start-unchecked", "The first cluster of a folder is that of the FAT32 root, in which it lies.", root=True) as im:
    im.mk("/D1")
    im.w("/D1/IN.TXT", 700)
    im.ed("fat", "clus:/D1:0", 0)
    im.ed("start", "/D1", "root")
with brk("DIR-007", 0, 12, "cluster-number-unchecked", "The first cluster of a folder is 1, which no cluster has; where it would lie, an old folder does.",
         accepted=[ZERO_START]) as im:
    im.mk("D1")
    im.w("D1/IN.TXT", 700)
    old_folder(im, "cluster:1", own=1)
    im.ed("start", "@/D1", 1)
with brk("DIR-007", 1, 12, "cluster-number-unchecked", "The first cluster of a folder is the first number behind the volume, where an old folder lies.", accepted=[ZERO_START]) as im:
    im.mk("D1")
    im.w("D1/IN.TXT", 700)
    beyond(im, END[12])
    im.ed("fats", "max", 1, "0xFFF")
    old_folder(im, f"sector:{END[12]}")
    im.ed("start", "@/D1", "max")
skip("INV-DIR-007-b2", "bits 28 to 31 of a folder's first cluster are set: a reader that drops them opens the folder that the entry means, one that keeps them finds nothing; none shows a wrong result")
with brk("DIR-008", 0, 16, "free-link-is-end", "The first cluster of a folder is linked to a free one, where the end of an old folder lies.") as im:
    im.mk("D1")
    im.names("D1", 1, 100)
    old_folder(im, "cluster:1000", dots=False)
    im.ed("fat", "clus:@/D1:0", 1000)
with brk("DIR-009", 0, 16, "dots-by-attr", "The . entry of a folder has attribute 0: it is no folder.") as im:
    im.mk("D1", "D1/SUB")
    im.w("D1/SUB/SOME.TXT", 700)
    im.ed("set", "dir:@/D1/SUB:0+attr", 0)

# ---- files
with brk("FILE-001", 0, 16, "start-0-is-empty", "A file with a size and no first cluster: the driver gives zeros.") as im:
    im.w("HELLO.TXT", 700)
    im.ed("fat", "clus:@/HELLO.TXT:0", 0)
    im.ed("start", "@/HELLO.TXT", 0)
with brk("FILE-002", 0, 16, "cluster-number-unchecked", "The first cluster of a file is 1, which no cluster has; where it would lie are the last slots of the root.") as im:
    im.w("HELLO.TXT", 700)
    im.ed("fat", "clus:@/HELLO.TXT:0", 0)
    im.ed("stream", "cluster:1", 1024, "$SEED", "/GONE.DAT")
    im.ed("start", "@/HELLO.TXT", 1)
with brk("FILE-002", 1, 16, "cluster-number-unchecked", "The first cluster of a file is the first number behind the volume.") as im:
    im.w("HELLO.TXT", 700)
    beyond(im, END[16])
    im.ed("fat", "clus:@/HELLO.TXT:0", 0)
    im.ed("start", "@/HELLO.TXT", "max")
with brk("FILE-002", 2, 16, "start-end-is-empty", "The first cluster of a file is 0xFFFF, an end mark.") as im:
    im.w("HELLO.TXT", 700)
    im.ed("fat", "clus:@/HELLO.TXT:0", 0)
    im.ed("start", "@/HELLO.TXT", "0xFFFF")
with brk("FILE-003", 0, 16, "short-chain-is-end", "A file is larger than its chain of one cluster.") as im:
    im.w("HELLO.TXT", 700)
    im.ed("set", "entry:@/HELLO.TXT+size", 4096)
with brk("FILE-003", 1, 16, "size-signed short-chain-is-end", "A file of one cluster has the size 0xFFFFFFFF.") as im:
    im.w("HELLO.TXT", 700)
    im.ed("set", "entry:@/HELLO.TXT+size", "0xFFFFFFFF")
with brk("FILE-004", 0, 12, "short-chain-is-end", "The second cluster of a file is marked bad.") as im:
    im.w("HELLO.TXT", 1500)
    im.ed("fat", "clus:@/HELLO.TXT:1", "bad")
with brk("FILE-005", 0, 16, "folder-loop-unchecked", "The first cluster of a folder is that of the folder it lies in.", accepted=FOLDER_LOOP[0:1]) as im:
    im.mk("D1", "D1/SUB")
    im.w("D1/IN.TXT", 700)
    im.ed("fat", "clus:@/D1/SUB:0", 0)
    im.ed("start", "@/D1/SUB", "clus:@/D1:0")
with brk("FILE-005", 1, 16, "folder-loop-unchecked", "The first cluster of a folder is that of the folder two levels up.", accepted=FOLDER_LOOP[1:2]) as im:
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
with brk("LFN-001", 0, 12, "long-any-order", "The first slot of a long name of 20 slots says 21.") as im:
    name = "abcdefghij" * 25 + "vwxyz"
    im.w("b" + name[1:], 700)
    im.w(name, 900)
    im.ed("put", "dir:@:21+1", "61")                           # the two long names are one now, and the first is broken
    im.ed("put", "dir:@:2+0", "55")
with brk("LFN-001", 1, 12, "name-255-bytes", "A long name of 260 characters: the last slot is full.") as im:
    im.w("abcdefghij" * 25 + "vwxyz", 700)
    at = "slot:@/" + "abcdefghij" * 25 + "vwxyz:20"
    im.ed("put", at + "+20", "580058005800")
    im.ed("put", "dir:@:2+28", "58005800")
with brk("LFN-002", 0, 12, "long-any-order", "The first slot of a long name says 0 slots.") as im:
    three(im)
    im.ed("put", f"slot:{NAME}:2+0", "40")
with brk("LFN-002", 1, 12, "long-ordinal-5-bits", "The first slot of a long name has bit 0x20 in its number; behind it another file has the same long name.") as im:
    twin(im)
    im.ed("put", "dir:@:3+0", "62")
with brk("LFN-003", 0, 12, "zero-is-free", "The first slot of a long name begins with 0: the folder ends there.") as im:
    three(im)
    im.ed("put", f"slot:{NAME}:2+0", "00")
with brk("LFN-004", 0, 12, "zero-is-free orphan-set-shown", "The short entry behind a long name begins with 0: the folder ends there.") as im:
    three(im)
    im.ed("put", f"entry:{NAME}+0", "00")
with brk("LFN-005", 0, 12, "long-set-over-set", "A long name has no short entry: another long name follows it at once.") as im:
    im.w("BEFORE.TXT", 300)
    im.w("LongFileName14", 400)
    im.w("SECOND.TXT", 700)
    im.w("AFTER.TXT", 400)
    im.ed("fat", f"clus:{NAME}:0", 0)
    im.ed("slots", "@:5", "Second.Txt", "SECOND  TXT")
with brk("LFN-006", 0, 12, "long-over-deleted", "A deleted entry lies between a long name and its short entry; behind them another file has the same long name.") as im:
    twin(im, spare="SPARE.TXT")
    im.ed("copy", "dir:@:5+0", "dir:@:6+0", 32)
    im.ed("put", "dir:@:5+0", "e5")
with brk("LFN-006", 1, 12, "long-sum-ignored", "The entry of another file lies between a long name and its short entry.") as im:
    im.w("BEFORE.TXT", 300)
    im.w("LongFileName14", 700)
    im.ed("copy", "dir:@:5+0", "dir:@:6+0", 32)
    im.ed("file", "@:5", "OTHER   TXT", 400, "/OTHER.TXT", "$SEED")
with brk("LFN-007", 0, 12, "long-type-checked", "Byte 12 of a long-name slot is 1.") as im:
    three(im, "LongFileName.txt")
    im.ed("put", "slot:@/LongFileName.txt:1+12", "01")
with brk("LFN-008", 0, 12, "slot-by-low-bits", "Both slots of a long name of the root have attribute 0x2F.", root=True, tree=False) as im:
    twin(im, "/LongFileName.txt")
    im.ed("put", "dir:/:3+11", "2f")
    im.ed("put", "dir:/:4+11", "2f")
with brk("LFN-009", 0, 12, "long-any-order", "The slot of a second long name lies between the two slots of the first.") as im:
    im.w("LongFileName.txt", 300)
    im.w("Second.txt", 700)
    im.w("AFTER.TXT", 400)
    for a, b in ((5, 12), (4, 5), (3, 4), (12, 3)):
        im.ed("copy", f"dir:@:{a}+0", f"dir:@:{b}+0", 32)
    im.ed("fill", "dir:@:12+0", 32, 0)
for r, text, at, data in (("LFN-010", "The first character of a long name is 0.", 1, "0000"), ("LFN-011", "The second character of a long name is a slash.", 3, "2f00")):
    with brk(r, 0, 12, "name-any-character", text, shows="an entry with an empty name, under which the file is not found; a reader that falls back to the short name reads the file, which is as good" if r == "LFN-010" else "") as im:
        im.w("Hello.txt", 700)
        im.w("AFTER.TXT", 400)
        im.ed("put", f"slot:@/Hello.txt:1+{at}", data)
with brk("LFN-011", 1, 12, "path-split-at-backslash", "A long name has a backslash in it, where a folder and a file in it are named by what stands before and behind.") as im:
    im.mk("Sub")
    im.w("Sub/File.txt", 300)
    im.w("Sub_File.txt", 700)
    im.ed("put", "slot:@/Sub_File.txt:1+7", "5c00")


# ---- short names
def short(r, k, m, text, at, data, more="", **kw):
    with brk(r, k, 12, m, text, **kw) as im:
        im.w("ABCDEFGH.TXT", 300)
        im.w("LATER.TXT", 700)
        im.ed("put", f"entry:@/ABCDEFGH.TXT+{at}", data)


short("SFN-001", 0, "short-stops-at-space", "A short name begins with a space.", 0, "20")
short("SFN-002", 0, "short-bad-hidden", "A short name has an asterisk in it.", 3, "2a")
short("SFN-002", 1, "short-bad-hidden", "A short name has the control character 1 in it.", 3, "01")
short("SFN-002", 2, "short-zero-skipped short-zero-kept", "A short name has a zero byte in its first part.", 3, "00")
skip("INV-SFN-002-b3", "retired: a zero byte in the extension shows the mistake that one in the first part shows (break 2)")
short("SFN-002", 4, "name-any-character", "A short name has a slash in it.", 3, "2f")
short("SFN-003", 0, "name-any-character", "A short name is all spaces.", 0, "20" * 11)
with brk("SFN-004", 0, 12, "last-of-a-name", "Two files of a folder have the same short name.") as im:
    im.w("ABCDEFGH.TXT", 300)
    im.w("SECOND.TXT", 700)
    im.ed("name", "@/SECOND.TXT", "ABCDEFGHTXT")
with brk("SFN-005", 0, 12, "lookup-is-listing", "The short name of a file is the long name of another.",
         accepted=[{"text": "/HELLO.TXT", "reason": "mdir lists two files, the driver opens the first of them by either name (it compares without case): both names show its size and times"},
                   {"text": "/Hello.txt", "reason": "as for HELLO.TXT: the dump's entry of this name is the other file's"}]) as im:
    im.w("Hello.txt", 300)
    im.w("TWO.TXT", 700)
    im.ed("name", "@/Hello.txt", "HELLO2  TXT")
    im.ed("name", "@/TWO.TXT", "HELLO   TXT")

with brk("DIR-002", 2, 16, "dots-unchecked", "The cluster of a folder holds the text of an old file: no . and .., no end marker, no folder among its slots.",
         accepted=[{"text": '"path": "/", "fact": "free"', "reason": "the driver frees the cluster of the folder that it refuses: it counts no subfolder in it, so it drops the inode as one without links (inode.c fat_fill_inode, fat_evict_inode); its free count is then one more than the FAT on the disk says"},
                   {"text": "fat_get_cluster: invalid cluster chain", "reason": "the driver frees the cluster of the folder that it refuses: it counts no subfolder in it, so it drops the inode as one without links (inode.c fat_fill_inode, fat_evict_inode); a later walk of the folder meets the freed entry"},
                   {"text": "checker word of FAT-INV-DIR-002: fix-discards-data", "reason": "fsck.fat takes the text in the folder's cluster for entries, renames 62 of them and truncates them, so the old text is written over; the folder does not open before or after"}]) as im:
    im.mk("D1", "D1/SUB")
    im.w("D1/IN.TXT", 700)
    im.ed("put", "data:@/D1/SUB:0", b"".join(b"row %06d %s\n" % (i, b"b" * 20) for i in range(1, 65)).hex())
skip("INV-DIR-002-b0", "retired: the driver refuses it, and everything behind the refusal is right, so a reader that doesn't look shows nothing wrong")
