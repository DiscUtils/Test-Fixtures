#!/usr/bin/env python
"""Extract mount options (linux fs/exfat/super.c, relan exfat -o) and linux exFAT ioctls
into mount-options.tsv and ioctls.tsv.

Run: python mount_ioctls.py --src-root <CORPUS_SRC> --out-dir <lists/recipe> [--at-tag linux=T,exfat=T]
Needs: tool_options.py beside it, git, and the source checkouts. Exit non-zero on a missing input,
a failed parse or a self-check mismatch. The ioctl switch is required from linux v7.3 (the pinned tag);
at another tag without it one "not present" row is written.
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tool_options import PINNED, Src, die, line_of, row, write

SUPER, FILE, LIB, FUSE = "fs/exfat/super.c", "fs/exfat/file.c", "libexfat/mount.c", "fuse/main.c"

MOUNT_NOTES = {
    "uid": "default: uid of the mounting process; fixed on remount",
    "gid": "default: gid of the mounting process; fixed on remount",
    "umask": "octal; sets fmask and dmask; default process umask",
    "dmask": "octal; default process umask",
    "fmask": "octal; default process umask",
    "allow_utime": "octal, masked with 0022; default ~dmask & 0022",
    "iocharset": "NLS name; default CONFIG_EXFAT_DEFAULT_IOCHARSET (utf8); fixed on remount",
    "errors": "continue|panic|remount-ro; default remount-ro",
    "discard": "default off; negatable (nodiscard); turned off if the device cannot discard",
    "keep_last_dots": "default off; keeps trailing dots of names; fixed on remount",
    "sys_tz": "default off; fixed on remount",
    "time_offset": "minutes, -1440..1440; default 0; fixed on remount",
    "zero_size_dir": "negatable (nozero_size_dir); default off",
    "utf8": "deprecated, ignored",
    "debug": "deprecated, ignored",
    "namecase": "deprecated u32, ignored",
    "codepage": "deprecated u32, ignored",
}
FUSE_NOTES = {
    "umask": "octal; default 0; base of dmask and fmask",
    "dmask": "octal; default umask",
    "fmask": "octal; default umask",
    "uid": "decimal; default effective uid",
    "gid": "decimal; default effective gid",
    "noatime": "default off",
    "repair": "0 none (default), 1 ask, 2 yes",
    "ro": "open read-only",
    "ro_fallback": "read-only if read-write open fails; always set by mount.exfat-fuse",
    "nonempty": "passed through to FUSE",
    "automounted": "passed through to FUSE; FreeBSD builds only",
}
IOCTL_NOTES = {
    "FAT_IOCTL_GET_ATTRIBUTES": "_IOR('r', 0x10, __u32); read the attribute bits",
    "FAT_IOCTL_SET_ATTRIBUTES": "_IOW('r', 0x11, __u32); only RO, HIDDEN, SYSTEM, ARCHIVE settable (directory bit kept); SYSTEM needs CAP_LINUX_IMMUTABLE; root directory rejects",
    "EXFAT_IOC_SHUTDOWN": "_IOR('X', 125, __u32); CAP_SYS_ADMIN; flags 0 default, 1 full sync, 2 no sync",
    "FITRIM": "CAP_SYS_ADMIN; needs discard support; minlen raised to discard granularity",
    "FS_IOC_GETFSLABEL": "read the volume label in iocharset",
    "FS_IOC_SETFSLABEL": "CAP_SYS_ADMIN; empty string clears; lossy conversion rejected (EINVAL)",
}


def mount_rows(src):
    rows, checks = [], []
    text = src.required("linux", SUPER, "mount options")
    if text is None:
        rows.append(row("mount", "absent", f"not present at {src.tags['linux']}", f"linux:{SUPER}:0", "table", ""))
    else:
        t = re.search(r"struct fs_parameter_spec exfat_\w+\[\]\s*=\s*\{(.*?)\n\};", text, re.S)
        if not t:
            die("linux: parameter table not found")
        pinned = src.tags["linux"] == PINNED["linux"]
        n = 0
        for e in re.finditer(r'\b(fsparam_\w+|__fsparam)\s*\([^"]*"(\w+)"', t.group(1)):
            kind, name = e.group(1), e.group(2)
            note = [kind] + ([MOUNT_NOTES[name]] if pinned and name in MOUNT_NOTES else [])
            if pinned and name not in MOUNT_NOTES:
                die("linux: no note for new option " + name)
            rows.append(row("mount", "option", name, f"linux:{SUPER}:{line_of(text, t.start(1) + e.start())}",
                            "table", "; ".join(note)))
            n += 1
        # second count: the option identifiers used as table entries
        n2 = len(re.findall(r"\bOpt_\w+", t.group(1)))
        checks.append(("linux", n, n2))

    lib = src.required("exfat", LIB, "relan mount options")
    fuse = src.required("exfat", FUSE, "relan mount options")
    if lib is None or fuse is None:
        rows.append(row("mount.exfat-fuse", "absent", f"not present at {src.tags['exfat']}", f"exfat:{LIB}:0", "table", ""))
        return rows, checks
    pinned = src.tags["exfat"] == PINNED["exfat"]
    found = {}
    for e in re.finditer(r'(?:get_int_option|exfat_match_option)\(options,\s*"(\w+)"', lib):
        found.setdefault(e.group(1), (LIB, line_of(lib, e.start())))
    pl = re.search(r"passthrough_list\[\]\s*=\s*\{(.*?)\};", fuse, re.S)
    if pl:
        for e in re.finditer(r'"(\w+)"', pl.group(1)):
            found.setdefault(e.group(1), (FUSE, line_of(fuse, pl.start(1) + e.start())))
    elif pinned:
        die("relan: passthrough list not found")
    for name, (path, lineno) in found.items():
        if pinned and name not in FUSE_NOTES:
            die("relan: no note for new option " + name)
        rows.append(row("mount.exfat-fuse", "option", name, f"exfat:{path}:{lineno}", "table",
                        FUSE_NOTES.get(name, "") if pinned else ""))
    literals = set(re.findall(r'_option\([^;]*?"(\w+)"', lib)) | set(re.findall(r'"(\w+)"', pl.group(1) if pl else ""))
    checks.append(("relan", len(found), len(literals)))
    return rows, checks


def ioctl_rows(src):
    text = src.read("linux", FILE)
    fn = text and re.search(r"\nlong exfat_ioctl\(.*?\n\}", text, re.S)
    if not fn:
        if src.tags["linux"] == PINNED["linux"]:
            die("linux: exfat_ioctl not found")
        return [row("ioctl", "absent", f"not present at {src.tags['linux']}", f"linux:{FILE}:0", "table", "")], []
    pinned = src.tags["linux"] == PINNED["linux"]
    rows = []
    for e in re.finditer(r"case (\w+):", fn.group(0)):
        name = e.group(1)
        if pinned and name not in IOCTL_NOTES:
            die("linux: no note for new ioctl " + name)
        rows.append(row("ioctl", "ioctl", name, f"linux:{FILE}:{line_of(text, fn.start() + e.start())}", "table",
                        IOCTL_NOTES.get(name, "")))
    second = len(re.findall(r"return exfat_ioctl_\w+\(", fn.group(0)))
    return rows, [("ioctl", len(rows), second)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-root", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--at-tag")
    a = ap.parse_args()
    src = Src(a.src_root, a.at_tag)
    mounts, c1 = mount_rows(src)
    ioctls, c2 = ioctl_rows(src)
    for name, x, y in c1 + c2:
        if x != y or not x:
            die(f"self-check {name}: {x} vs {y}")
    write(os.path.join(a.out_dir, "mount-options.tsv"), mounts)
    write(os.path.join(a.out_dir, "ioctls.tsv"), ioctls)
    print(f"mount-options.tsv: {len(mounts)} rows; ioctls.tsv: {len(ioctls)} rows; self-check "
          + " ".join(f"{n} {x}={y}" for n, x, y in c1 + c2))


if __name__ == "__main__":
    main()
