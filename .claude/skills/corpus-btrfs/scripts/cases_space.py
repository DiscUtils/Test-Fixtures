"""Images whose cases are how the space is kept: chunk addresses, back references, free space, quotas, a balance. A reader needs little of it and must not trip over the rest. Imported by make-designs.py."""
from cases_volumes import simple_files
from designlib import Image


def high():
    im = Image("btrfs-val-balanced-high", size="192M", purpose="a volume balanced until every chunk has an address above the disk's length")
    im.case("BTRFS-VAL-CHUNK-001", "Reads the chunk tree's root at its address as if that were a place on the disk. Right: the one entry of the array maps it.", root=True)
    with im.case("BTRFS-VAL-CHUNK-004", "Compares an address with the disk's length and refuses it, or expects chunks without gaps. Right: every file."):
        simple_files(im)
    with im.case("BTRFS-VAL-TREE-008", "Compares the whole flags word with 1 and refuses tree blocks that a balance moved. Right: 500 empty files."):
        im.vm("mkdir", "@/e")
        im.vm("$FSOP", "fill", "@/e", "--count", 500, "--name-len", 100, "--seed", "$SEED", "--identity-root", "/e")
        im.sync()
        for _ in range(4):
            im.vm("btrfs", "balance", "start", "--full-balance", "$MOUNT")
        im.vm("btrfs", "balance", "start", "-f", "-m", "$MOUNT")   # these leave a gap behind them

    im = Image("btrfs-val-chunk-010", size="1T", purpose="chunks at addresses above 16 TiB, and on the disk above 4 GiB")
    with im.case("BTRFS-VAL-CHUNK-010", "Keeps an address, a place on the disk or the number of a 4 KiB block in 32 bits: other bytes, or an address in no chunk. Right: `big` and `d/nested`."):
        im.w("/inline.txt", 1000)
        for k in range(ROUNDS):                                # a chunk's address follows the highest one: the last of each round stays
            im.vm("fallocate", "-l", "960G", f"@/p{k}")
            im.sync()
            im.vm("fallocate", "-p", "-o", 0, "-l", (960 << 30) - (1 << 20), f"@/p{k}")
            if k:
                im.vm("rm", f"@/p{k - 1}")
            im.sync()
            im.vm("btrfs", "balance", "start", "-dusage=0", "$MOUNT")
        im.vm("fallocate", "-l", "6G", "@/fill")
        im.sync()
        im.w("/big", 1 << 20)
        im.vm("mkdir", "@/d")
        im.w("/d/nested", 100 << 10)
        im.sync()
        im.vm("rm", "@/fill", f"@/p{ROUNDS - 1}")


ROUNDS = 19


def shared():
    im = Image("btrfs-val-shared-extents", purpose="many references to one extent, tree blocks that a snapshot shares, and a data block group whose free space is kept as a bitmap")
    im.vm("mkdir", "@/cases/BTRFS-SPACE-001")
    im.vm("btrfs", "subvolume", "create", "@/cases/BTRFS-SPACE-001/s")
    im.w("/cases/BTRFS-SPACE-001/s/a", 65536, stream=1)                          # a reference that has room in the extent's own item
    im.w("/cases/BTRFS-SPACE-001/s/f", 65536)
    im.sync()
    for k in range(100):
        im.ops("clone", "/cases/BTRFS-SPACE-001/s/f", f"$MOUNT/cases/BTRFS-SPACE-001/s/c{k:03}", 0, 0, 65536)
    im.sync()
    im.vm("btrfs", "subvolume", "snapshot", "@/cases/BTRFS-SPACE-001/s", "@/cases/BTRFS-SPACE-001/snap")
    im.sync()
    im.vm("touch", *[f"@/cases/BTRFS-SPACE-001/s/c{k:03}" for k in range(0, 100, 5)])
    im.w("/cases/BTRFS-SPACE-001/s/c050", 65536, version=2)
    im.sync()
    with im.case("BTRFS-VAL-SPACE-002", "Takes the items of the free space tree for data of another layout, or stops at the tree that it does not know. Right: 50 files of 8 KiB."):
        for k in range(100):
            im.w(f"/f{k:03}", 8192)
        im.sync()
        im.vm("rm", *[f"@/f{k:03}" for k in range(0, 100, 2)])
        im.sync()


def old_cache():
    im = Image("btrfs-val-space-003", ["-O", "^block-group-tree,^free-space-tree,^skinny-metadata"], size="1G", purpose="the free space cache of older kernels, in nameless files of the root tree", kernel_warnings_expected=True)
    with im.case("BTRFS-VAL-SPACE-003", "Refuses an item of type 0 or an inode in the root tree, or shows the cache's files. Right: the files alone."):
        im.vm("fallocate", "-l", "8M", "@/fill")
        im.sync()
        for k in range(8):
            im.w(f"/f{k}", 131072)
        im.sync()
        im.vm("rm", *[f"@/f{k}" for k in range(0, 8, 2)], "@/fill")
        im.sync()
        im.w("/last", 131072)
        im.sync()


def quotas():
    im = Image("btrfs-val-space-004", purpose="quotas with groups of two levels, a limit that is reached")
    with im.case("BTRFS-VAL-SPACE-004", "Refuses the volume for the quota tree, or shows the limit or the use as the size of a volume. Right: every file; 256 MiB."):
        im.vm("btrfs", "subvolume", "create", "@/s1")
        im.vm("btrfs", "subvolume", "create", "@/s2")
        im.w("/s1/a", 1 << 20)
        im.sync()
        im.vm("btrfs", "subvolume", "snapshot", "@/s1", "@/s1snap")
        im.vm("btrfs", "quota", "enable", "$MOUNT")
        im.vm("btrfs", "quota", "rescan", "-w", "$MOUNT")
        im.vm("btrfs", "qgroup", "create", "1/100", "$MOUNT")
        im.vm("btrfs", "qgroup", "assign", "0/257", "1/100", "$MOUNT")
        im.w("/s2/b", (1 << 20) - 16384)                       # with its tree block just the limit
        im.sync()
        im.vm("btrfs", "qgroup", "limit", "1M", "0/257", "$MOUNT")


def stopped():
    im = Image("btrfs-val-space-005", size="512M", purpose="a balance that a crash stopped while it moved tree blocks: its relocation trees are still there")
    with im.case("BTRFS-VAL-SPACE-005", "Lists the relocation trees as subvolumes, or reads one of them for its subvolume: older or doubled files. Right: `changed` of 100 bytes, no `gone`, an empty `new`."):
        im.vm("btrfs", "subvolume", "create", "@/s")
        im.vm("$FSOP", "fill", "@/s", "--count", 15000, "--size", 200, "--seed", "$SEED", "--identity-root", "/s")
        im.w("/s/changed", 200)
        im.w("/s/gone", 200)
        im.sync()
        im.vm("$OPS", "relocate", "$MOUNT")
        im.vm("truncate", "-s", 100, "@/s/changed")
        im.vm("rm", "@/s/gone")
        im.vm("touch", "@/s/new")
        im.vm("btrfs", "filesystem", "sync", "$MOUNT")
        im.crash("BTRFS-VAL-SPACE-005")


high()
shared()
old_cache()
quotas()
stopped()
