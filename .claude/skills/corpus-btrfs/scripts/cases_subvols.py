"""Images whose cases are subvolumes and snapshots: their entries, roots, items and UUIDs. Imported by make-designs.py."""
from designlib import Image

SUB = ("btrfs", "subvolume")


def nested():
    im = Image("btrfs-subvolumes-nested", mount=["subvolid=5"], purpose="subvolumes and snapshots: nested, moved, deleted, received twice, one the default")
    create = lambda *names: [im.vm(*SUB, "create", "@" + n) for n in names]  # noqa: E731
    snap = lambda a, b, *o: im.vm(*SUB, "snapshot", *o, "@" + a, "@" + b)  # noqa: E731
    with im.case("SUBVOL-002", "Takes the entry's id for an inode number of its own tree and finds another folder, or looks for a root item with the entry's offset and finds none; or gives the snapshot its source's file. Right: `s/f` new, `snap/f` old.", forms=["sub.id=256", "sub.id=257 & sub.snapshot"]):
        im.w("/a", 10)
        create("/s")
        im.w("/s/f", 5000)
        snap("/s", "/snap")
        im.w("/s/f", 5000, version=2)
    with im.case("SUBVOL-003", "Knows inodes by their number alone: one file's bytes and mode for both. Right: inode 257 twice, 3000 bytes of mode 0600 and 9000 of 0644."):
        create("/s1", "/s2")
        im.w("/s1/f", 3000)
        im.vm("chmod", "0600", "@/s1/f")
        im.w("/s2/f", 9000)
        im.vm("chmod", "0644", "@/s2/f")
    with im.case("SUBVOL-004", "Answers from the inode inside the root item: mode 0755, size 3, owner 0. Right: mode 0700, size 8, owner 1000, the times of 2001."):
        create("/s")
        im.w("/s/data", 10)
        im.vm("chmod", "0700", "@/s")
        im.vm("chown", "1000:1000", "@/s")
        im.vm("touch", "-d", "2001-02-03 04:05:06 UTC", "@/s")
    with im.case("SUBVOL-005", "Places a subvolume by the name in its reference alone, or looks for the folder in the top tree: a wrong path. Right: a/s1/b/s2/f."):
        im.vm("mkdir", "@/a")
        create("/a/s1")
        im.vm("mkdir", "@/a/s1/b")
        create("/a/s1/b/s2")
        im.w("/a/s1/b/s2/f", 100)
    with im.case("SUBVOL-006", "Takes the parent from the top folder's own reference, which names itself. Right: the parent of `d/s` is `d`."):
        im.vm("mkdir", "@/d")
        create("/d/s")
        im.w("/d/marker", 100)
        im.w("/d/s/f", 100)
    with im.case("SUBVOL-007", "Asks every tree block for the id of the subvolume that it reads, and fails in the snapshot. Right: 500 files in both."):
        create("/s")
        im.vm("$FSOP", "fill", "@/s", "--count", 500, "--size", 20, "--seed", "$SEED", "--identity-root", "/s")
        im.sync()
        snap("/s", "/snap")
    with im.case("SUBVOL-008", "Follows the copied entry to the subvolume and shows `child` twice, or fails at the root that is gone. Right: two empty folders in `snap`."):
        create("/p", "/p/child", "/p/gone")
        im.w("/p/child/f", 100)
        im.w("/p/gone/g", 100)
        snap("/p", "/snap")
        im.vm(*SUB, "delete", "@/p/gone")
    with im.case("SUBVOL-009", "Compares the parent and the id only, or also the name but not the folder: `child` or `other` is shown twice. Right: snap/moved and snap/d/other with their files, two empty folders."):
        create("/p", "/p/child", "/p/other")
        im.w("/p/child/f", 100)
        im.w("/p/other/g", 100)
        snap("/p", "/snap")
        im.vm("mv", "@/p/child", "@/snap/moved")
        im.vm("mkdir", "@/snap/d")
        im.vm("mv", "@/p/other", "@/snap/d/other")
    with im.case("SUBVOL-010", "Shows a read-only subvolume as writable, or a subvolume inside it as read-only. Right: `ro` and `p` read-only, `s` and `p/inner` not."):
        create("/s")
        im.w("/s/f", 100)
        snap("/s", "/ro", "-r")
        create("/p")
        im.w("/p/f", 100)
        create("/p/inner")
        im.vm("btrfs", "property", "set", "-ts", "@/p", "ro", "true")
    with im.case("SUBVOL-014", "Takes parent_uuid for the subvolume that it lies in, or fails on an origin that is gone. Right: snap from s, snap2 from snap, `orphan` from a deleted one."):
        create("/s")
        im.w("/s/f", 100)
        snap("/s", "/snap")
        snap("/snap", "/snap2")
        create("/src")
        snap("/src", "/orphan")
        im.vm(*SUB, "delete", "@/src")
    with im.case("SUBVOL-015", "Asks for a set stime, or keys subvolumes by the received UUID and loses all but one. Right: r1/s.ro, r2/s.ro and `keep` share it, `changed` has none."):
        create("/s")
        im.w("/s/f", 5000)
        snap("/s", "/s.ro", "-r")
        im.vm("mkdir", "@/r1", "@/r2")
        im.vm("$OPS", "resend", "@/s.ro", "@/r1")
        im.vm("$OPS", "resend", "@/s.ro", "@/r2")
        snap("/r1/s.ro", "/keep", "-r")
        snap("/r1/s.ro", "/changed")
    im.case("SUBVOL-019", "Lists the subvolumes from the UUID tree, or reads one id of an item: subvolumes are missing. Right: by root items and references.", root=True)
    im.case("TREE-004", "Compares the ids as signed numbers or as bytes in their order on the disk: subvolumes or internal roots are not found. Right: unsigned, -9 last.", root=True)
    with im.case("XATTR-007", "Looks for attributes on regular files only. Right: on a folder, a subvolume, a link, a pipe and a device."):
        im.vm("mkdir", "@/d")
        create("/sub")
        im.vm("ln", "-s", "d", "@/ln")
        im.vm("mkfifo", "@/fifo")
        im.vm("mknod", "@/chr", "c", "1", "3")
        for p, n, v in (("d", "user.on", "dir"), ("sub", "user.on", "subvol"), ("ln", "trusted.on", "symlink"), ("ln", "security.test", "symlink-sec"), ("fifo", "trusted.on", "fifo"), ("chr", "trusted.on", "chardev")):
            im.vm("setfattr", "-h", "-n", n, "-v", v, "@/" + p)
    with im.case("SUBVOL-016", "Refuses the feature bit, or begins its listing at the default subvolume: all other files are missing. Right: from subvolume 5."):
        im.w("/top.txt", 100)
        create("/sub")
        im.w("/sub/inside.txt", 100)
        snap("/sub", "/snap")
        im.vm(*SUB, "set-default", "@/snap")
    im.sync()
    im.vm("sleep", "2")                                        # the cleaner drops the deleted ones
    im.reopen()
    im.vm("sleep", "2")


def edited():
    im = Image("btrfs-subvolumes-edited", purpose="root items as older kernels wrote them, no default entry, and a subvolume and a file that were deleted while open when the machine stopped")
    create = lambda *names: [im.vm(*SUB, "create", "@" + n) for n in names]  # noqa: E731
    with im.case("SUBVOL-011", "Takes the flags as they are stored: the subvolume read-only, with a limit. Right: without the bit in the inode flags both count as 0."):
        create("/s")                                           # 256, and on in this order
        im.w("/s/f", 100)
    with im.case("SUBVOL-012", "Asks for 439 bytes and does not open the subvolumes, or takes the bytes behind the item for UUIDs. Right: both files, no UUID, no times."):
        create("/s", "/t")
        im.w("/s/f", 100)
        im.w("/t/f", 5000)
    with im.case("SUBVOL-013", "Shows UUIDs and times that an older kernel left behind. Right: none of them counts, as generation_v2 is not the generation."):
        create("/s")
        im.w("/s/f", 100)
        im.vm(*SUB, "snapshot", "@/s", "@/snap")
    im.case("SUBVOL-017", "Does not open a volume without the entry `default`. Right: 5 is the default.", root=True)
    with im.case("SUBVOL-018", "Lists `gone` from its root item, or takes the flag DEAD for deleted and hides `kept`. Right: `kept` with its file, no `gone`."):
        create("/kept", "/gone")
        im.w("/kept/k", 100)
        im.vm("$FSOP", "hold-unlinked", "@/gone", "--count", 1, "--size", 9000, "--seed", "$SEED", "--identity-root", "/gone")
        im.vm(*SUB, "delete", "@/gone")
    with im.case("INODE-014", "Finds files by their inode items and shows one that was deleted, or refuses the orphan item. Right: `here` alone."):
        im.w("/here", 100)
        im.vm("$FSOP", "hold-unlinked", "$MOUNT/cases/BTRFS-INODE-014", "--count", 1, "--size", 9000, "--seed", "$SEED", "--identity-root", "/")
    im.sync()
    im.crash("SUBVOL-018")
    with im.case("SUBVOL-011", root=True):
        im.ed("root item of tree 256", "inode.flags@64", "u64 0", "root item of tree 256", "byte_limit@184", "u64 4096", "root item of tree 256", "flags@208", "u64 1")
    with im.case("SUBVOL-013", root=True):
        im.ed("root item of tree 260", "generation_v2@239", "u64 1")
    with im.case("SUBVOL-018", root=True):
        im.ed("root item of tree 261", "flags@208", "u64 281474976710656")
    with im.case("SUBVOL-017", root=True):
        im.ed("header of (6, 84, *) of the root tree", "key.offset@9", "u64 3237743874", "data of (6, 84, *) of the root tree", "name byte 6@36", "78")
    with im.case("SUBVOL-012", root=True):
        for t in (257, 258):
            im.ed(f"replace ({t}, 132, 0) of the root tree", f"from root item of tree {t} @0:239")


nested()
edited()
