"""The broken ReiserFS volumes, one image for each case (designlib.py): a volume that Linux 6.12 wrote, and the edit of the record."""
from designlib import RECORDS, Image, full


def broken(case, edits, write, purpose="", root=False, broke="", **how):
    """root: the case is a state of the volume, with its files in the root."""
    cid = full(case)
    how.setdefault("kernel_warnings_expected", True)
    d = Image(case.lower(), purpose=purpose or (f"Break of {cid}: {broke}" if broke else RECORDS[cid]["scenario"] + "."), **how)
    with d.case(case, root="refuses" in how or root):
        write(d)
        if edits:
            d.ed(*edits)
    return d


def few(d):
    d.w("a.txt", 100)
    d.mkdir("d")
    d.w("d/b.bin", 20000)


def two_acls(name):
    def write(d):
        for n in (name, "sound"):
            d.w(n, 8)
            d.vm("chmod", 640, "@/" + n)
            d.vm("setfacl", "-m", "u:1000:rwx", "@/" + n)
        d.w("plain", 8)
    return write


def two_values(d):
    d.w("subject-file", 100)
    d.w("other-file", 100)
    d.setx("subject-file", "user.damaged", "the value as it was written")
    d.setx("subject-file", "user.sound", "a sound value")
    d.setx("other-file", "user.sound", "another sound value")


def two_folders(d):
    d.mkdir("sound")
    d.files("sound", "sound-file-%02d", 30, 700)
    d.mkdir("broken")
    d.files("broken", "filler-file-%02d", 20, 700)
    d.w("broken/target.bin", 8192)
    d.files("broken", "filler-file-%02d", 20, 700, first=20)


def refused(text):
    return {"refuses": True, "break_steps": 1, "refusal": text}


X = "system.posix_acl_access"
broken("CHK-ACL-005", [f"value @/v2 {X} @8 hex:02000000", f"value @/v2 {X} h_hash +1"], two_acls("v2"))
broken("CHK-ACL-006", [f"value @/tag {X} @16 hex:4000", f"value @/tag {X} h_hash +62"], two_acls("tag"))


def one_bad_mode(d):
    d.w("file-of-unknown-type", 5000)
    d.w("neighbour-file", 100)


broken("CHK-STAT-010", ["stat @/file-of-unknown-type mode 12708"], one_bad_mode)
broken("CHK-SUPER-005", ["super s_version 1"], few, **refused("unknown format"))
broken("CHK-SUPER-008", ["super s_magic zero:10"], few, size="64M", log=None, **refused("find super block"))


def tea_names(d):
    d.files("@", "name-tea-%d", 8, 20)


broken("CHK-SUPER-022", ["super s_hash_function_code 4"], tea_names, options=["-h", "tea"], **refused("hash"))
broken("CHK-TREE-012", ["head @/broken/target.bin indirect 1 @15 hex:50"], two_folders)
broken("CHK-XATTR-010", ["value @/subject-file user.damaged h_hash 1"], two_values)
broken("DMG-SUPER-011", ["super @0 zero:512"], few, size="64M", log=None, **refused("find super block"))


def cut(d):
    d.w("before.bin", 65536)
    d.sync()
    d.w("cut.bin", 2097152)


broken("DMG-SUPER-016", ["cut /cut.bin 1048576"], cut, size="64M", log=None, **refused("device"))
broken("DMG-SUPER-018", ["super s_free_blocks count+0", "super s_root_block 0", "super s_fs_state 2", "super s_tree_height 65535"], few, size="64M", log=None, **refused("root"))
broken("DMG-TREE-019", ["leaf @/broken/target.bin @0 zero:4096"], two_folders)
broken("GRD-TREE-014", ["lastchild @0 copy:root"], two_folders)
broken("GRD-XATTR-011", ["vstat @/subject-file user.damaged size 4"], two_values)


def slash(d):
    d.w("escaped", 40)
    d.w("keep", 20)
    d.mkdir("unpack")
    d.w("unpack/xx-escaped", 50)


broken("GRD-NAME-014", ["name @/unpack 3 @0 hex:2e2e2f65736361706564", "entry @/unpack 3 deh_offset 1221097344"], slash, content={"/cases/REISERFS-GRD-NAME-014/unpack/xx-escaped": None})


def outside(d):
    """As val-log-outside of disks.py."""
    from disks import docs, docs2
    docs(d)
    d.again()
    docs2(d)
    d.crash()


LOG_DISK = ["mkreiserfs", "-f", "-f", "-q", "--format", "3.6", "-u", "7a0b0000-0000-4000-8000-000000000004", "-j", "@LOOP@", "-s", "1000", "-o", "10", "$IMG"]
broken("DMG-JOURNAL-005", [], outside, broke="the disk with the log is left out.", size="64M", log=None, others=[("log", "40M")], missing=1, mount=["jdev=/dev/vdb"], tool=LOG_DISK, refuses=True)


def foreign(d):
    """A pair of disks is made and used, and its volume disk is put away; then a second pair on the same two disks, whose session the power ends. The image has the first volume disk and the
    second log disk."""
    for i in (1, 2, 3):
        d.w(f"mine-{i}", 20)
    d.close()
    d.vm("$OPS", "freeze", "$DEV", "mine")
    d.vm("mkreiserfs", "-f", "-f", "-q", "--format", "3.6", "-j", "/dev/vdb", "-s", "1000", "-o", "10", "-u", "7a0b0000-0000-4000-8000-000000000017", "$DEV")
    d.open()
    d.w("theirs-1", 20)
    d.again()
    d.w("theirs-2", 20)
    d.w("theirs-3", 20)
    d.fsync("theirs-2", "theirs-3", "$MOUNT")
    d.vm("$OPS", "freeze", "/dev/vdb", "log")
    d.close()
    d.vm("$OPS", "thaw", "log", "/dev/vdb")
    d.vm("$OPS", "thaw", "mine", "$DEV")


broken("DMG-JOURNAL-007", [], foreign, broke="in place of the log disk lies that of another volume.", size="64M", log=None, others=[("log", "40M")], mount=["jdev=/dev/vdb"], tool=LOG_DISK, refuses=True)


def round_once(d):
    d.mkdir("$MOUNT/steps")
    d.w("keep", 7000)
    d.ops("steps", "$MOUNT", "t", 1, 95, 400000, "-")
    d.crash()


broken("DMG-JOURNAL-023", ["loghead @0 zero:44"], round_once, root=True, size="128M", log=None, mount=["data=journal"])
