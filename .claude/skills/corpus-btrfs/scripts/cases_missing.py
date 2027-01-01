"""Images of a set that is not whole: devices that are no part of the fixture, always its last disks; the view opens disk 0, so that one is there. And the sets of more disks than letters. Imported by make-designs.py."""
from cases_volumes import simple_files
from designlib import Image

LEFT = "Right: every file."


def short(slug, cid, meta, data, order, missing, purpose, shows, forms=(), **extra):
    """The simple files on len(order) devices, order: the disks' numbers in the order of the devices."""
    im = Image(slug, ["-m", meta, "-d", data], others=["256M"] * (len(order) - 1), order=order, missing=missing, purpose=purpose, kernel_warnings_expected=True, **extra)
    with im.case(cid, shows, forms=forms):
        im.w("/big", 1 << 20)                                  # its extent begins with a full stripe
        im.sync()
        im.w("/inline.txt", 1000)
        im.vm("mkdir", "@/d")
        im.w("/d/nested", 100 << 10)


def raid():
    short("btrfs-val-raid-016", "BTRFS-VAL-RAID-016", "raid1", "raid1", [1, 0], 1, "RAID1 without its first device, which has the first copy of everything",
          "Reads the first copy, which is not there, or asks for all devices. " + LEFT)
    short("btrfs-val-raid-017", "BTRFS-VAL-RAID-017", "raid10", "raid10", [2, 0, 1, 3], 2, "RAID10 without devices 1 and 4: one of each pair",
          "Allows one missing device and refuses the volume, or reads from the missing half. " + LEFT)
    short("btrfs-val-raid-018", "BTRFS-VAL-RAID-018", "raid5", "raid5", [2, 0, 1], 1, "RAID5 of three devices without the first",
          "Returns zeros or an error for what lay on the missing device. Right: every file, rebuilt from the other data and the parity.")
    short("btrfs-val-raid6-missing", "BTRFS-VAL-RAID-019", "raid6", "raid6", [2, 3, 0, 1], 2, "RAID6 of four devices without the first two",
          "Rebuilds one missing column at most: an error or wrong bytes. Right: every file, rebuilt with P and Q; the rows of `big` lack each pair of columns in turn.", forms=["raid.missing_data=2"])
    short("btrfs-val-raid6-three-missing", "BTRFS-VAL-RAID-019", "raid6", "raid6", [1, 2, 0], 2, "RAID6 of three devices with one of them left",
          "Runs its sum over the data columns to an index below 0 where there is one data column: a crash or wrong bytes. " + LEFT)
    short("btrfs-val-raid-021", "BTRFS-VAL-RAID-021", "raid6", "raid6", [3, 0, 1, 2], 1, "RAID6 of four devices without the first",
          "Rebuilds with every column that is left, Q too: wrong bytes. Right: the other data columns and P alone.")
    short("btrfs-dmg-raid-020", "BTRFS-DMG-RAID-020", "raid1", "raid0", [0, 1], 1, "RAID1 for metadata and RAID0 for data, without the second device",
          "Returns zeros for what is lost. Right: the names, `inline.txt`, and an error for every second 64 KiB of `big`.")


def sets():
    im = Image("btrfs-val-device-002", ["-m", "raid1", "-d", "raid1"], others=["256M", "256M"], spare=["256M"], order=[2, 0, 3], missing=2, purpose="a volume of devices 2 and 4")
    with im.case("BTRFS-VAL-DEVICE-002", "Finds a device by its number less 1, or counts from 1 to num_devices: one is not found and the volume does not open. Right: devices 2 and 4."):
        simple_files(im)
        im.vm("btrfs", "device", "remove", "1", "$MOUNT")
        im.vm("btrfs", "device", "add", "$DEV1", "$MOUNT")
        im.vm("btrfs", "device", "remove", "3", "$MOUNT")

    im = Image("btrfs-val-device-020", spare=["256M"], missing=1, purpose="a volume whose second device holds nothing and is not there", kernel_warnings_expected=True)
    with im.case("BTRFS-VAL-DEVICE-020", "Refuses the volume because its profile allows no missing device. Right: every file, as no chunk lies on the missing one."):
        simple_files(im)
        im.sync()
        im.vm("btrfs", "device", "add", "$DEV1", "$MOUNT")

    im = Image("btrfs-dmg-device-014", spare=["256M"], missing=1, purpose="a volume that grew on a seed, without the seed", refuses=True, kernel_warnings_expected=True)
    with im.case("BTRFS-DMG-DEVICE-014", "Shows a volume whose old files are zeros. Right: a refusal that names the missing seed."):
        simple_files(im)
        im.close()
        im.vm("btrfstune", "-S", "1", "$DEV")
        im.open()
        im.vm("btrfs", "device", "add", "$DEV1", "$MOUNT")
        im.vm("mount", "-o", "remount,rw", "$MOUNT")
        im.w("/new", 1 << 20, stream=1)
        im.swap("$DEV1")
        im.open(scan=["$DEV1"])

    im = Image("btrfs-val-chunk-002", ["-m", "raid1", "-d", "raid1"], others=["256M"], missing=1, purpose="the first of two devices, whose super block maps two system chunks of different length", kernel_warnings_expected=True)
    with im.case("BTRFS-VAL-CHUNK-002", "Reads the first entry of the array alone, or takes one length for all: the chunk tree's root is in no chunk. Right: 2 stripes, then 1."):
        simple_files(im)
        im.close()
        im.open("degraded")
        im.vm("btrfs", "scrub", "start", "-B", "$MOUNT")


def replacing():
    """A replace of device 1 that a crash stopped, without its source or without its target."""
    for slug, cid, order, spare, purpose, shows in (
            ("btrfs-dmg-device-017", "BTRFS-DMG-DEVICE-017", [2, 0], 1, "a stopped replace without its source: the disk of the target is written in part", "Reads the source's stripes from the target, which has few of them: wrong bytes. Right: an error for what lay on device 1."),
            ("btrfs-val-device-018", "BTRFS-VAL-DEVICE-018", [0, 1], 2, "a stopped replace without its target", "Refuses the volume for the want of the target, which holds nothing of its own. " + LEFT)):
        im = Image(slug, ["-m", "raid1", "-d", "raid0"], others=["256M"], spare=["256M"], order=order, missing=1, purpose=purpose, kernel_warnings_expected=True,)
        with im.case(cid, shows):
            simple_files(im)
            im.w("/long", 16 << 20, stream=1)
            im.sync()
            im.vm("$OPS", "throttle", 1, 1 << 18)
            im.vm("btrfs", "replace", "start", "1", f"$DEV{spare}", "$MOUNT")
            im.vm("sleep", "2")
            im.crash(cid)


def many():
    im = Image("btrfs-val-chunk-003", ["-n", "4096", "-m", "raid1", "-d", "single"], size="128M", others=["128M"] * 29, purpose="thirty devices: their items and the chunks fill more than one leaf")
    with im.case("BTRFS-VAL-CHUNK-003", "Takes the chunk tree's root for a leaf, or reads one leaf: later chunks are not found. " + LEFT):
        simple_files(im)
    im = Image("btrfs-val-chunk-011", ["-m", "raid0", "-d", "single"], size="128M", others=["128M"] * 57, purpose="fifty-eight devices, and a system chunk with a stripe on each: its entry nearly fills the super block's array")
    with im.case("BTRFS-VAL-CHUNK-011", "Has room for fewer stripes or a shorter entry and does not open the volume. " + LEFT):
        simple_files(im)


raid()
sets()
replacing()
many()


def removed():
    """The state between the two commits of a device's removal: the item is gone, the number not yet lowered."""
    im = Image("btrfs-dmg-device-022", size="128M", purpose="The super block counts two devices and the volume has one: a device was being removed when the power went", kernel_warnings_expected=True)
    with im.case("BTRFS-DMG-DEVICE-022", "Waits for a second device and refuses a volume that is whole. Right: every file."):
        im.w("/inline.txt", 1000)
        im.w("/big", 1048576)
        im.ed("super", "num_devices@136", "u64 2", "super copy 1", "num_devices@136", "u64 2")


removed()
