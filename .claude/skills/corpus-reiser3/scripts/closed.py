"""The ReiserFS images that older and foreign Linux versions write: each from the job of its name in ../jobs (`bash jobs/<name>.sh` makes $W/<name>.img and the log), imported as it is.
Old 3.5 and converted volumes get their view from Linux 5.10, since 5.11 and later refuse folders with short names."""
import designlib as dl

W = "/opt/corpus/work-reiser3/closed"
OLD = ("linux", "2.2.19 with reiserfs 3.5.34")


class Closed:
    def __init__(self, name, cases, purpose, writer, reader="5.10", slug=None, **extra):
        self.slug, self.reader, self.purpose, self.extra, self.writer = "reiser3-" + (slug or name), reader, purpose, extra, writer
        self.name, self.cases = name, {dl.full(c): None for c in cases}
        for c in self.cases:
            dl.RECORDS[c]
        dl.IMAGES[self.slug] = self

    def design(self):
        job = f".claude/skills/corpus-reiser3/jobs/{self.name}.sh"
        return {"slug": self.slug, "purpose": self.purpose, "cases": sorted(self.cases), "shows": {c: dl.RECORDS[c]["mistake"] for c in self.cases},
                "closed": {"writer": self.writer[0], "build": self.writer[1], "job": job, "log": f"{W}/{self.name}.log", "image": f"{W}/{self.name}.img"}, **self.extra}


Closed("val-35-old", ["SUPER-002", "STAT-001", "STAT-011", "TAIL-005", "SPECIAL-002", "FILE-006", "DIR-009", "DIR-010"], "A 3.5 volume as the 3.5 driver of 2001 writes it.", OLD)
Closed("val-35-many-ids", ["SUPER-023", "STAT-008"], "A 3.5 volume with owners and link counts above 32767, and object numbers where a 3.6 volume has its label.", OLD)
Closed("val-35-long-names", ["NAME-005"], "A 3.5 volume with names of 300 and 2000 bytes.", OLD,
       accepted=[{"text": f'"path": "/{c * 20}', "reason": "Linux after 2.2 leaves out names above 255 bytes and says nothing; Linux 2.2.19, which wrote them, reads them back, and its listing is the answer in expect.tsv"} for c in "mn"])
Closed("val-35-odd-log", ["SUPER-004"], "A 3.5 volume whose log is not of the standard length, which gives it the magic of a 3.6 volume with version 0.", ("linux", "2.6.20"))
Closed("val-35-ten-byte-magic", ["SUPER-007"], "A 3.5 volume with a letter left behind its magic by reiserfstune.", ("linux", "2.6.20, then reiserfstune 3.6.27"))
Closed("val-35-old-layout", ["SUPER-009"], "The layout of before 3.5.12: the superblock at byte 8192 and the log behind it.", OLD)
Closed("val-35-old-layout-log", ["SUPER-010"], "The old layout with an older copy of the superblock in the log at byte 65536, where newer volumes have theirs.", OLD)
Closed("val-converted", ["TREE-006", "STAT-003", "DIR-011"], "A volume made as 3.5 that was converted to 3.6 and then used.", ("linux", "2.2.19 with reiserfs 3.5.34, then 2.4.37.11 with conv"))
Closed("val-converted-padded", ["DIR-012"], "A converted volume with an old folder in which some names are padded and some are not.", ("linux", "2.2.19 with reiserfs 3.5.34, then 2.4.37.11 with conv"))


def unread(*cases, why, says=None):
    """What the design accepts of an image that the kernel of the listing cannot read, and a right one does (other-kernel.py gives its listing)."""
    return {"refuses": True, "accepted": [*({"text": f"reader word of {dl.full(c)}: refuses", "reason": why} for c in cases), *([{"text": says, "reason": why}] if says else [])]}


class ByKernel:
    """Steps that an older kernel runs (corpus-host-setup, "Kernel steps on a 2.6 kernel")."""
    slug, reader, cases = "reiser3-val-log-zero-place", "2.6.20", {dl.full("JOURNAL-006"): None}
    purpose = "A log on a second disk, whose place in the superblock is device 0 and block 0, as mkreiserfs writes it for plain files."

    def design(self):
        c = [*self.cases]
        step = lambda *a: {"kernel": "2.6.20", "case": c, "argv": [str(x) for x in a]}  # noqa: E731
        d = "$MOUNT/docs/"
        steps = [step("mkdir", "$MOUNT/docs"), step("fill", d + "draft.txt", 200, "a"), step("fill", d + "grow.txt", 100, "g"), step("fill", d + "gone.txt", 100, "x"), step("umount", "$MOUNT"),
                 step("mount", "-t", "reiserfs", "-o", "jdev=/dev/log", "$DEV", "$MOUNT"), step("rename", d + "draft.txt", d + "final.txt"), step("append", d + "grow.txt", 4900, "h"),
                 step("rm", d + "gone.txt"), step("fill", d + "added.txt", 3000, "b"), step("fsync", d + "grow.txt"), step("fsync", "$MOUNT/docs"), step("fsync", "$MOUNT"), {"crash": "poweroff", "kernel": "2.6.20", "case": c}]
        fmt = ["mkreiserfs", "-f", "-f", "-q", "--format", "3.6", "-u", "7a0b0000-0000-4000-8000-000000000006", "-j", "$IMG1", "-s", "1000", "$IMG"]
        return {"slug": self.slug, "purpose": self.purpose, "seed": dl.SEED, "configuration": {"size": "64M", "exact_size": True, "format": fmt, "mount": ["jdev=/dev/log"], "one_boot": True, "devices": [{"role": "log", "size": "8M"}]},
                "steps": steps, "shows": {x: dl.RECORDS[x]["mistake"] for x in self.cases}, **unread("JOURNAL-006", why="Linux after 2.6.20 looks for the log on the volume itself where its device number is 0; 2.6.20 reads the volume")}


dl.IMAGES[ByKernel.slug] = ByKernel()
Closed("val-log-params-zero", ["JOURNAL-008"], "A log without parameters, as mkreiserfs 3.x.0j made them, with transactions to replay.", ("linux", "6.12 on a volume of mkreiserfs 3.x.0j"), reader="6.12")
Closed("val-xattr-stale", ["XATTR-013"], "A new file with the number of a deleted one that had an attribute.", ("linux", "6.12, then 2.4.37.11"), reader="6.12")
Closed("val-no-xattr-folder", ["XATTR-016"], "A 3.6 volume without the hidden folder for attributes.", ("linux", "2.4.37.11"), reader="6.12")
Closed("val-hash-code-0", ["SUPER-021"], "Names with the tea hash under hash code 0.", ("linux", "2.4.37.11"), reader="2.4", **unread("SUPER-021", why="only the driver of Linux 2.4 takes hash code 0 with names that fit one function; later ones refuse the volume"))
Closed("val-8k", ["SUPER-014"], "Blocks of 8192 bytes.", ("linux", "6.12 for arm64 with 64 KiB pages"), reader="arm64", **unread("SUPER-014", why="the kernel of the build host has pages of 4 KiB; the same version for ARM with pages of 64 KiB reads the volume"))
Closed("val-xattr-folded", ["XATTR-009"], "An attribute whose sum is folded to 16 bits, as Linux for ARM writes it.", ("linux", "6.12 for arm64 with 64 KiB pages"), reader="6.12",
       accepted=[{"text": t, "reason": "the driver compares the sum as its own machine computes it, so x86 refuses what ARM wrote; Linux for ARM reads the value back"}
                 for t in ("reader word of REISER3-VAL-XATTR-009: error-on-access", "jdm-20002")])
Closed("grd-file-010", ["GRD-FILE-010"], "An item of a 3.5 file that reaches past the largest 32-bit offset.", OLD, kernel_warnings_expected=True)
