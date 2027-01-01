"""Images whose cases are the state of a volume: its devices, its super blocks, its log. Imported by make-designs.py."""
from designlib import Image


def simple_files(im):
    """The three files that show a layout: an inline one, one of many stripes, one in a folder of its own."""
    im.w("/inline.txt", 1000)
    im.w("/big", 1 << 20)
    im.vm("mkdir", "@/d")
    im.w("/d/nested", 100 << 10)


def raid5():
    im = Image("btrfs-val-raid-009", ["-m", "raid5", "-d", "raid5"], others=["256M"] * 2, purpose="RAID5 for data and metadata on three devices")
    with im.case("BTRFS-VAL-RAID-009", "Counts the parity as data, or does not turn it with the rows: wrong bytes from the second full stripe on. Right: 1 MiB, each line with its own offset."):
        simple_files(im)


def raid1():
    im = Image("btrfs-val-raid1-files", ["-m", "raid1", "-d", "raid1"], others=["256M"], purpose="RAID1 for data and metadata on two devices")
    with im.case("BTRFS-VAL-RAID-005", "Takes the two stripes for striping and reads every other 64 KiB from the wrong place. Right: each is a whole copy."):
        simple_files(im)


def copies_newer():
    im = Image("btrfs-dmg-super-001", purpose="two states of one volume: the primary super block names the older one, its copy at 64 MiB the newer",
               content={"/a.txt": [{"offset": 0, "length": 100, "kind": "content", "identity": "/a.txt"}], "/b.txt": None})
    with im.case("BTRFS-DMG-SUPER-001", "Compares the super blocks and does not open the volume because they differ. Right: the state of the primary, with a.txt, or the newer one of the copy, with b.txt.", root=True):
        im.w("/a.txt", 100)
        im.sync()
        im.vm("rm", "@/a.txt")
        im.w("/b.txt", 100)
        im.sync()
        old = [("generation@72", 8, 8), ("root@80", 0, 8), ("root_level@198", 152, 1), ("bytes_used@120", 104, 8)]
        im.ed(*[w for field, at, n in old for w in ("super", field, f"from backup root -1 @{at}:{n}")])


def cut_image():
    im = Image("btrfs-dmg-device-021", purpose="the image of a disk whose last part is missing, with a file in that part", refuses=True, breaks=["BTRFS-DMG-DEVICE-021"])
    with im.case("BTRFS-DMG-DEVICE-021", "Gives zeros for `late`, whose bytes lay behind the end of the image. Right: refused, or an error for `late` alone.", root=True):
        im.w("/a.txt", 100)
        im.w("/big", 1 << 20)
        im.sync()
        im.vm("fallocate", "-l", "120M", "@/fill")             # the chunks behind it are the last of the disk
        im.sync()
        im.w("/late", 65536)
        im.sync()
        im.vm("rm", "@/fill")
        im.sync()
        im.host("truncate", "--size", "160M", "$IMG")
        im.steps[-1]["cut"] = True


def log():
    im = Image("btrfs-val-log-files", purpose="files of a committed state, then changes that only fsync brought to the disk, and a power cut")
    case = im.case
    parts = {
        "BTRFS-VAL-LOG-001": ("Ignores the log: the synced file is missing. Right: `new` with 64 KiB.", None),
        "BTRFS-VAL-LOG-009": ("Returns the old bytes, or puts the logged extent in place of the whole committed one. Right: only the second sector is new.", lambda: im.w("/f", 65536)),
        "BTRFS-VAL-LOG-010": ("Keeps the committed size or extents. Right: 10000 bytes.", lambda: im.w("/f", 65536)),
        "BTRFS-VAL-LOG-011": ("Lays over only items that carry data, and returns the old bytes for a range that was punched. Right: zeros from 4096 to 12287.", lambda: im.w("/f", 65536)),
        "BTRFS-VAL-LOG-012": ("Returns the committed mode, owner, times or flags. Right: mode 0600, owner 1000:1000, 2001-02-03, noatime.", lambda: im.w("/f", 65536)),
        "BTRFS-VAL-LOG-013": ("Returns an old value, or keeps only one of the names that share an item. Right: four attributes.", lambda: attributes(("/f", "user.@@@@@@@@", "1"), ("/f", "user.XM[HUXA@", "keep"))),
        "BTRFS-VAL-LOG-014": ("Still lists an attribute that the log no longer has. Right: user.b alone on f, none on g.", lambda: attributes(("/f", "user.a", "1"), ("/f", "user.b", "2"), ("/g", "user.x", "3"))),
        "BTRFS-VAL-LOG-022": ("Looks for checksums in the log only and reports an error for a clone of old data. Right: f and g read the same.", lambda: im.w("/f", 65536)),
        "BTRFS-VAL-LOG-023": ("Reads a logged inline item with the layout of a regular one. Right: f has 200 new bytes, n 100.", lambda: im.w("/f", 100)),
    }

    def attributes(*xs):
        for f in dict.fromkeys(f for f, _, _ in xs):
            im.w(f, 4096)
        for f, n, v in xs:
            im.vm("setfattr", "-n", n, "-v", v, im.path(f))
    for c, (shows, before) in parts.items():
        with case(c, shows):
            if before:
                before()
    im.sync()
    im.reopen()
    with case("BTRFS-VAL-LOG-001"):
        im.w("/new", 65536)
        im.fsync("/new")
    with case("BTRFS-VAL-LOG-009"):
        im.w("/f", ranges="4096:4096", version=2)
        im.fsync("/f")
    with case("BTRFS-VAL-LOG-010"):
        im.vm("truncate", "-s", 10000, "@/f")
        im.fsync("/f")
    with case("BTRFS-VAL-LOG-011"):
        im.vm("fallocate", "-p", "-o", 4096, "-l", 8192, "@/f")
        im.fsync("/f")
    with case("BTRFS-VAL-LOG-012"):
        im.vm("chmod", "600", "@/f")
        im.vm("chown", "1000:1000", "@/f")
        im.vm("chattr", "+A", "@/f")
        im.vm("touch", "-m", "-a", "-d", "2001-02-03 04:05:06 UTC", "@/f")
        im.fsync("/f")
    with case("BTRFS-VAL-LOG-013"):
        for n, v in (("user.@@@@@@@@", "22"), ("user.CCGALCJ@", "3"), ("user.b", "new")):
            im.vm("setfattr", "-n", n, "-v", v, "@/f")
        im.fsync("/f")
    with case("BTRFS-VAL-LOG-014"):
        im.vm("setfattr", "-x", "user.a", "@/f")
        im.vm("setfattr", "-x", "user.x", "@/g")
        im.fsync("/f", "/g")
    with case("BTRFS-VAL-LOG-022"):
        im.ops("clone", "/f", im.path("/g"), 0, 0, 65536)
        im.fsync("/g")
    with case("BTRFS-VAL-LOG-023"):
        im.w("/f", 200, version=2)
        im.w("/n", 100)
        im.fsync("/f", "/n")
    im.crash()


raid5()
raid1()
copies_newer()
cut_image()
log()
