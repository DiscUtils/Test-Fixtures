"""Images whose cases are where the bytes lie: the profiles of the block groups, their stripes and copies, and damage in them. Imported by make-designs.py."""
from btrfscheck import DATA_SUMS
from cases_volumes import simple_files
from cases_files import half
from designlib import Image

FILES = "Right: 1000 bytes in the leaf, 1 MiB and 100 KiB, each line with its own offset."


def layout(slug, meta, data, count, purpose, cases, size="256M"):
    """One volume of `count` equal devices and the three simple files, under the first case."""
    im = Image(slug, ["-m", meta, "-d", data], size=size, others=[size] * (count - 1), purpose=purpose)
    for c, shows in cases[1:]:
        im.case(c, shows, root=True)
    with im.case(*cases[0]):
        simple_files(im)
    return im


def raid0_one():
    layout("btrfs-val-raid0-one", "single", "raid0", 1, "RAID0 of one stripe, and a system chunk whose sub_stripes is 0", [
        ("BTRFS-VAL-RAID-004", "Asks for two stripes at least and refuses the volume. " + FILES),
        ("BTRFS-VAL-CHUNK-008", "Divides by the sub_stripes of a chunk item, or refuses 0: the chunk that holds the chunk tree has it, so the volume does not open. Right: the field counts for RAID10 only.")])


def raid0():
    im = Image("btrfs-val-raid0-files", ["-m", "raid0", "-d", "raid0"], others=["256M"] * 4, purpose="RAID0 over five devices, with chunks that begin at no multiple of a full stripe")
    im.case("BTRFS-VAL-DEVICE-001", "Takes the first device for every stripe, at the offset that the stripe names, and finds no sound tree block: the volume does not open. Right: five device items, each found by its number and UUID.", root=True)
    im.case("BTRFS-VAL-CHUNK-009", "Takes the stripe from the logical address and not from the offset in the chunk: another device, for tree blocks too. Right: every chunk begins 64 KiB behind a multiple of the full stripe of 320 KiB.", root=True)
    with im.case("BTRFS-VAL-RAID-003", "Reads an extent on from its first stripe, or maps only the start of a compressed one: wrong bytes behind the first 64 KiB. " + FILES[:-1] + "; and `comp`, whose extents of 68 KiB cross a stripe.",
                 forms=["comp.zlib>=1 & on.columns>=2"]):
        simple_files(im)
        im.sync()
        im.remount("compress-force=zlib")
        half(im, "/comp", 1 << 20)
        im.sync()


def single_two():
    im = Image("btrfs-val-raid-001", ["-m", "single", "-d", "single"], others=["256M"], purpose="single chunks that lie on two devices")
    with im.case("BTRFS-VAL-RAID-001", "Reads every chunk from one device: `big` or `sub` is wrong. Right: each from the device that its chunk's stripe names.", forms=["on.devices~1 & inode.type=file", "on.devices~2 & inode.type=file"]):
        im.w("/inline.txt", 1000)
        im.w("/sub", 8192)
        im.sync()
        im.vm("fallocate", "-l", "64M", "@/fill")              # the first data chunk is full: the next lies on the emptier device
        im.sync()
        im.w("/big", 1 << 20)
        im.sync()
        im.vm("rm", "@/fill")


def raid1_three():
    im = Image("btrfs-val-raid-006", ["-m", "raid1", "-d", "raid1"], others=["256M"] * 2, purpose="RAID1 over three devices, whose chunks lie on different pairs")
    with im.case("BTRFS-VAL-RAID-006", "Takes stripe n for device n: another device, wrong bytes. Right: each chunk names its own two devices.", forms=["on.devices~1 & inode.type=file", "on.devices~2 & on.devices~3 & inode.type=file"]):
        im.w("/inline.txt", 1000)
        im.w("/sub", 8192)
        im.sync()
        im.vm("fallocate", "-l", "80M", "@/fill")
        im.sync()
        im.w("/big", 1 << 20)
        im.sync()
        im.vm("rm", "@/fill")


def uneven():
    im = Image("btrfs-val-raid-011", ["-m", "raid1", "-d", "raid5"], size="512M", others=["512M", "512M", "192M"], purpose="RAID5 chunks of four stripes, and of three where the smallest device was full")
    with im.case("BTRFS-VAL-RAID-011", "Takes the stripe count from the number of devices, or from the first chunk: `later` is wrong. Right: each chunk has its own.", forms=["on.layout~raid5x4 & inode.type=file", "on.layout~raid5x3 & inode.type=file"]):
        im.w("/first", 1 << 20)
        im.sync()
        for n in "123":                                        # until the smallest device has no room for a stripe
            im.vm("fallocate", "-l", "97M", "@/fill" + n)
            im.sync()
        im.w("/later", 1048576)                                 # the driver keeps small extents in a chunk of their own
        im.sync()
        im.vm("rm", "@/fill1", "@/fill2", "@/fill3")


def converting():
    im = Image("btrfs-val-chunk-007", ["-m", "raid1", "-d", "single"], size="512M", others=["512M"], purpose="data chunks of two profiles at once, as a conversion leaves them that was stopped after one chunk")
    with im.case("BTRFS-VAL-CHUNK-007", "Takes one profile for all data chunks: `b` is read as single and is wrong behind its first 64 KiB. Right: each chunk by its own type.", forms=["on.profile~raid0 & inode.type=file", "on.profile~single & inode.type=file"]):
        im.w("/a", 1 << 20)
        im.sync()
        im.w("/b", 131072)                                     # a small extent, so in the next chunk
        im.sync()
        im.vm("btrfs", "balance", "start", "-dconvert=raid0,limit=1", "$MOUNT")


def damaged():
    """The data and tree blocks that the edits spoil are written as the last ones, so that they lie where `bytes at` says."""
    bad = "a5 x "

    def tree(im, copies, *trees):
        """32 bytes of the items of each tree's root block, in some copies; the checksums stay."""
        words = []
        for t in trees:
            for c in copies:
                words += [f"root block of {t} copy {c}", "items@101", bad + "32"]
            words += ["--stale", f"root block of {t}"]
        return words

    for slug, cid, meta, n, first, text in (("btrfs-dmg-raid-012", "BTRFS-DMG-RAID-012", "raid1", 2, (1,), "the first sector of `big` in copy 1 and the second in copy 2"),
                                            ("btrfs-dmg-raid-013", "BTRFS-DMG-RAID-013", "raid1c3", 3, (1, 2), "the first sector of `big` in copies 1 and 2 and the second in copy 3")):
        im = Image(slug, ["-m", meta, "-d", meta], others=["256M"] * (n - 1), purpose=f"damaged copies: {text}, and the root blocks of the file tree and of the chunk tree",
                   breaks=(*DATA_SUMS, "BTRFS-CHK-CSUM-012"), kernel_warnings_expected=True)
        with im.case(cid, ("Reads one copy only, or changes to another for a whole extent and finds none that is good throughout. " if n == 2 else
                                  "Tries two copies and gives up, though the third is good. ") + "Right: every file, sector by sector from a good copy."):
            simple_files(im)
            edits = [w for c in first for w in (f"bytes at 0 of path /cases/BTRFS-RAID-015/big copy {c}", "data@0", bad + "4096")]
            im.ed(*edits, f"bytes at 4096 of path /cases/BTRFS-RAID-015/big copy {n}", "data@0", bad + "4096", *tree(im, first, "tree 5", "the chunk tree"))

    for slug, prof, cid, shows, at in (
            ("btrfs-dmg-raid-014", "raid5", "BTRFS-DMG-RAID-014", "Never tries the parity of a device that is there, or rebuilds a whole 64 KiB unit from units that have a bad sector of their own: an error or wrong bytes. Right: every file, each sector rebuilt alone.", (0, 65536 + 4096)),
            ("btrfs-dmg-raid-015", "raid6", "BTRFS-DMG-RAID-015", "Rebuilds with P alone, which two bad columns of one row defeat. Right: `big` rebuilt with P and Q.", (0, 65536))):
        im = Image(slug, ["-m", prof, "-d", prof], others=["256M"] * 3, purpose=f"{prof.upper()} on four devices with bad sectors in two data columns of one full stripe" + ("" if cid == "BTRFS-DMG-RAID-015" else ", and a bad tree block"),
                   breaks=DATA_SUMS if cid == "BTRFS-DMG-RAID-015" else (*DATA_SUMS, "BTRFS-CHK-CSUM-012"), kernel_warnings_expected=True)
        with im.case(cid, shows):
            big = f"bytes at %d of path /cases/{im.now.folder}/big"
            im.w("/big", 1 << 20)                              # its extent begins with a full stripe
            im.sync()
            simple_files_but_big(im)
            im.ed(*[w for a in at for w in (big % a, "data@0", bad + "4096")], *(tree(im, (1,), "tree 5") if cid == "BTRFS-DMG-RAID-014" else []))


def simple_files_but_big(im):
    im.w("/inline.txt", 1000)
    im.vm("mkdir", "@/d")
    im.w("/d/nested", 100 << 10)


raid0_one()
raid0()
single_two()
raid1_three()
layout("btrfs-val-raid-007", "raid1c4", "raid1c3", 4, "RAID1C3 for data and RAID1C4 for metadata on four devices",
       [("BTRFS-VAL-RAID-007", "Does not know the two profile bits: the chunks are refused, or read as single from a wrong place. " + FILES)])
layout("btrfs-val-raid-008", "raid10", "raid10", 4, "RAID10 on four devices: two pairs",
       [("BTRFS-VAL-RAID-008", "Goes over all four stripes in turn, or pairs stripe 0 with 2: wrong bytes behind the first 64 KiB. " + FILES)])
layout("btrfs-val-raid-010", "raid6", "raid6", 4, "RAID6 on four devices", [("BTRFS-VAL-RAID-010", "Turns the data as with one parity: wrong bytes from the second row on. " + FILES)])
uneven()
converting()
damaged()
