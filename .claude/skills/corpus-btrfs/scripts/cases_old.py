"""Images that an older btrfs-progs or an older kernel wrote, that btrfs-convert made, or that this host's kernel does not open. Imported by make-designs.py."""
from cases_volumes import simple_files
from designlib import Image


def chunk_at_zero():
    im = Image("btrfs-val-chunk-005", ["-m", "single", "-d", "single"], size="1G", purpose="a volume of btrfs-progs 4.14, whose first chunk lies at byte 0 of the device",
               writers={"btrfs-progs": "4.14"}, kernel_warnings_expected=True)
    with im.case("BTRFS-VAL-CHUNK-005", "Takes a stripe at byte 0, or in the first MiB, for an unused or broken one: the system chunk is not mapped. Right: every file."):
        simple_files(im)


def hashed_log():
    im = Image("btrfs-val-log-020", ["-O", "^block-group-tree"], purpose="a log that names the entries of a folder by their hash too, as kernels before 5.15 wrote it", mount=("commit=300",))
    with im.case("BTRFS-VAL-LOG-020", "Knows the entries by index only, and passes over the hashed ones or stops at them: `b` is still there, `e` is not. Right: `a`, `c` and `e`."):
        n = len(im.steps)
        im.vm("mkdir", "@/d")
        im.vm("touch", "@/d/a", "@/d/b", "@/d/c")
        im.sync()
        im.vm("rm", "@/d/b")
        im.vm("touch", "@/d/e")
        im.fsync("/d")
        im.crash("BTRFS-VAL-LOG-020")
        for s in im.steps[n:]:
            s["kernel"] = "5.10-btrfs"


def old_volume(size):
    """The content of the file that keeps the old volume."""
    return {"/ext2_saved/image": [{"offset": 0, "length": size, "kind": "undefined", "why": "the ext4 volume before the conversion: mkfs.ext4 put the time of the build into it"}]}


def converted():
    im = Image("btrfs-val-extent-013", ["-b", "4096"], size="7G", tool="mkfs.ext4", content=old_volume(7 << 30), purpose="an ext4 volume that btrfs-convert changed: the old volume is one sparse file of its size")
    im.tree()
    with im.case("BTRFS-VAL-EXTENT-013", "Cuts offsets to 32 bits, reads holes as data, or takes the file for a plain copy of the device: a short file, or the new super block at 65536. Right: the old volume, byte for byte.", root=True):
        simple_files(im)
        im.host("btrfs-convert", "$IMG")


def unaligned():
    im = Image("btrfs-val-tree-010", ["-b", "4096", "-m", "0", "-O", "^metadata_csum,^64bit"], size="256M", tool="mkfs.ext4", content=old_volume(256 << 20), writers={"btrfs-progs": "4.1"}, kernel_warnings_expected=True,
               purpose="a volume of btrfs-convert 4.1: tree blocks at addresses that are no multiple of their size")
    im.tree()
    with im.case("BTRFS-VAL-TREE-010", "Wants every tree block at a multiple of the node size and refuses it, or reads the node around it. Right: every file."):
        for k in range(20):                                    # inline, or more than 16 KiB: between the two this converter writes extents that Linux reads wrong
            im.w(f"/f{k:02}", 3000)
        im.w("/large", 100 << 10)
        im.host("btrfs-convert", "-N", 8192, "$IMG")
    im.case("BTRFS-VAL-SUBVOL-019", "Lists the subvolumes from the UUID tree, or reads one id of an item: subvolumes are missing. Right: by root items and references.", root=True)    # a converted volume has no UUID tree


def sectors():
    im = Image("btrfs-val-super-003", ["-s", "65536", "-n", "65536", "--compress", "lzo"], size="1G", refuses=True,
               purpose="sectors of 64 KiB. The build host's kernel has pages of 4 KiB and refuses the volume, so there is no view of it; the arm64 kernel with pages of 64 KiB mounts it and returned the three files as written")
    im.tree()
    with im.case("BTRFS-VAL-SUPER-003", "Takes 4 KiB for the sector: refuses the volume, finds wrong checksums in `g`, a segment header in the wrong place in `f`, or cuts `m` at 4096 bytes. Right: every file."):
        im.zeros("/f", "0:131072")
        im.w("/f", ranges="280:65256", stream=1)                        # its first LZO segment ends less than 4 bytes before the sector does; the zeros are written, for mkfs.btrfs leaves holes out
        im.w("/g", 300 << 10, stream=1)
        im.w("/m", 10000, stream=1)


chunk_at_zero()
hashed_log()
converted()
unaligned()
sectors()
