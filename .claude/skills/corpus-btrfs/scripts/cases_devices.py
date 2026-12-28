"""Images whose cases are which disks belong to a volume: sizes, stale, copied and left-over members, seeds, replaced devices. The view opens disk 0, so that one is always a member.
Imported by make-designs.py."""
from cases_volumes import simple_files
from designlib import Image

RAID1 = ["-m", "raid1", "-d", "raid1"]


def sizes():
    im = Image("btrfs-device-sizes", RAID1, size="512M", others=["256M"], purpose="two devices of unequal size, the first shrunk below its disk")
    with im.case("DEV-003", "Takes the disk's length, or one device's size for all: a wrong size of the volume, or a refusal. Right: 384 MiB and 256 MiB, 640 MiB together; every file."):
        simple_files(im)
        im.vm("btrfs", "filesystem", "resize", "1:-128m", "$MOUNT")


def stale():
    im = Image("btrfs-stale-member", RAID1, others=["256M"], purpose="RAID1 whose first device was away while the second was written, and is back with its older super block and tree blocks", breaks=("CSUM-001",), kernel_warnings_expected=True)
    with im.case("DEV-004", "Takes the first disk's super block, or its copy of a tree block, which is sound but of an older generation: `later` is missing and `big` is old. Right: the state of the second disk."):
        simple_files(im)
        for k in range(6):
            im.vm("touch", "-d", f"@{1600000000 + k}", "@/inline.txt")
            im.sync()
        im.swap("$DEV1")
        im.open("degraded")
        im.w("/later", 1 << 20, stream=1)
        im.w("/big", 1 << 20, version=2)
        im.sync()
        for k in range(STALE_COMMITS):
            im.vm("touch", "-d", f"@{1700000000 + k}", "@/inline.txt")
            im.sync()
        im.swap("$DEV1")
        im.open("ro", scan=["$DEV1"])


STALE_COMMITS = 6


def duplicate():
    im = Image("btrfs-duplicate-member", RAID1, others=["256M"], spare=["256M"], purpose="RAID1 with two disks for its second device: the current one and an older copy")
    with im.case("DEV-005", "Takes the disk that comes last, or any: `later` is missing or `big` is old where the older copy is read. Right: of two disks with one device number and UUID the one of the higher generation."):
        simple_files(im)
        im.close()
        im.vm("$OPS", "clone-disk", "$DEV1", "$DEV2")
        im.open(scan=["$DEV1"])
        im.w("/later", 1 << 20, stream=1)
        im.w("/big", 1 << 20, version=2)


def clones():
    im = Image("btrfs-clone-two", spare=["256M"], purpose="a volume and its copy on a second disk, each written to since", content={"/cases/BTRFS-DEV-006/second": None})
    with im.case("DEV-006", "Joins disks of one fsid into one volume: `second` is shown with `first`, or files are mixed. Right: two volumes of one device each; the first disk's has `first`."):
        simple_files(im)
        im.close()
        im.vm("$OPS", "clone-disk", "$DEV", "$DEV1")
        im.open()
        im.w("/second", 8192, stream=2)
        im.swap("$DEV1")
        im.open()
        im.w("/first", 8192, stream=1)


def stray():
    im = Image("btrfs-stray-device", RAID1, others=["256M", "256M"], order=[1, 2, 0], purpose="RAID1 of two devices, and beside them the disk of a device that was removed while it was away", kernel_warnings_expected=True)
    with im.case("DEV-007", "Takes the older super block of the disk that belongs no longer, or counts it as a member: old trees or a refusal. Right: devices 2 and 3."):
        simple_files(im)
        im.close()
        im.open("degraded", scan=["$DEV2"])
        im.vm("btrfs", "device", "remove", "missing", "$MOUNT")
        im.w("/later", 1 << 20, stream=1)


def reused():
    im = Image("btrfs-reused-devid", RAID1, others=["256M", "256M"], spare=["256M"], purpose="a device number given again: the disk of the removed third device lies beside the new third", kernel_warnings_expected=True)
    with im.case("DEV-019", "Finds members by their number alone and reads the disk that belongs no longer: `big` with its old bytes, or an error. Right: number and UUID together.", forms=["on.devices~3 & on.profile~single & inode.type=file"]):
        simple_files(im)
        im.close()
        im.open("degraded", scan=["$DEV1"])
        im.vm("btrfs", "device", "remove", "missing", "$MOUNT")
        im.vm("btrfs", "device", "add", "$DEV3", "$MOUNT")
        im.w("/big", 1 << 20, version=2)
        im.sync()
        im.vm("btrfs", "balance", "start", "-dconvert=single", "$MOUNT")


def other_ids():
    im = Image("btrfs-changed-fsid", RAID1, others=["256M"], purpose="a volume of two devices whose fsid was changed: its tree blocks and device items keep the old one")
    with im.case("DEV-008", "Compares the fsid of the device items or tree blocks with the new one and refuses them, or looks for seeds. Right: they hold metadata_uuid."):
        simple_files(im)
        im.close()
        im.vm("btrfstune", "-M", "6b1d2f4a-9c3e-4d7b-8a15-0e2c4f6a8b9d", "$DEV")
        im.open(scan=["$DEV1"])

    im = Image("btrfs-fsid-change-stopped", RAID1, others=["256M"], purpose="a change of the fsid that stopped halfway, marked so in every super block", refuses=True)
    with im.case("DEV-009", "Ignores the flag and joins the disks of a half changed volume: files where an error is due. Right: a refusal."):
        simple_files(im)
        im.ed(*[w for d in (1, 2) for c in ("", " copy 1") for w in (f"super{c} of device {d}", "flags@60", "10")])


def seeds():
    im = Image("btrfs-seed-device", purpose="a seed: the super block says that nothing may be written")
    with im.case("DEV-010", "Refuses the volume for the super flag that it does not know. Right: every file, read only."):
        simple_files(im)
        im.host("btrfstune", "-S", "1", "$IMG")

    im = Image("btrfs-sprout-added", spare=["256M"], purpose="a volume that grew on a seed: the first disk is the new device, the second the seed", kernel_warnings_expected=True)
    with im.case("DEV-011", "Asks for the volume's own fsid in every device item, disk and tree block: the seed is not found, and `big` with it. Right: the old files from the seed, `new` from the first disk.", forms=["on.devices~1 & inode.type=file", "on.devices~2 & inode.type=file"]):
        simple_files(im)
        im.close()
        im.vm("btrfstune", "-S", "1", "$DEV")
        im.open()
        im.vm("btrfs", "device", "add", "$DEV1", "$MOUNT")
        im.vm("mount", "-o", "remount,rw", "$MOUNT")
        im.w("/new", 1 << 20, stream=1)
        im.swap("$DEV1")
        im.open(scan=["$DEV1"])

    im = Image("btrfs-sprout-chain", ["-m", "single", "-d", "raid0"], others=["256M"] * 3, order=[0, 2], purpose="a volume on a seed that itself grew on a seed of two devices; the first disk is the newest device", kernel_warnings_expected=True)
    im.case("DEV-012", "Looks for seeds one level deep: the oldest seed's device items have no disk, and `big` fails. Right: files of all three levels.", root=True)
    with im.case("DEV-013", "Takes one disk for the whole seed: every second 64 KiB of `big` fails. Right: both disks of the seed's fsid."):
        simple_files(im)
        im.close()
        im.vm("btrfstune", "-S", "1", "$DEV")
        im.open(scan=["$DEV2"])
        im.vm("btrfs", "device", "add", "$DEV3", "$MOUNT")
        im.vm("mount", "-o", "remount,rw", "$MOUNT")
        im.w("/second", 1 << 20, stream=1)
        im.swap("$DEV3")
        im.vm("btrfstune", "-S", "1", "$DEV")
        im.open(scan=["$DEV2", "$DEV3"])
        im.vm("btrfs", "device", "add", "$DEV1", "$MOUNT")
        im.vm("mount", "-o", "remount,rw", "$MOUNT")
        im.w("/third", 1 << 20, stream=2)
        im.swap("$DEV1")
        im.open(scan=["$DEV1", "$DEV2", "$DEV3"])


def replaced():
    im = Image("btrfs-replaced-device", spare=["256M"], purpose="a device that another replaced: both disks have its number and UUID, the old one without the magic")
    with im.case("DEV-015", "Takes the replaced disk, whose super block lacks only its magic, or refuses the finished replace item: old bytes of `big`, no `later`. Right: the first disk alone."):
        simple_files(im)
        im.vm("btrfs", "replace", "start", "-B", "1", "$DEV1", "$MOUNT")
        im.w("/big", 1 << 20, version=2)
        im.w("/later", 1 << 20, stream=1)
        im.swap("$DEV1")
        im.open()

    im = Image("btrfs-replacing-stopped", ["-m", "raid1", "-d", "raid0"], others=["256M"], spare=["256M"], purpose="a replace of the first device that a crash stopped: the third disk is its half written target, device 0")
    with im.case("DEV-016", "Refuses device number 0, or a disk more than num_devices, or reads from the target what was not copied yet; or counts the target in the volume's size. Right: devices 1 and 2, 512 MiB."):
        simple_files(im)
        im.w("/long", 16 << 20, stream=1)
        im.sync()
        im.vm("$OPS", "throttle", 1, 1 << 18)     # slow enough that a busy host does not finish it
        im.vm("btrfs", "replace", "start", "1", "$DEV2", "$MOUNT")
        im.vm("sleep", "3")
        im.vm("btrfs", "filesystem", "sync", "$MOUNT")
        im.crash("DEV-016")


sizes()
stale()
duplicate()
clones()
stray()
reused()
other_ids()
seeds()
replaced()
