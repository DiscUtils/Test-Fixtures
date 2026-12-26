#!/usr/bin/env python3
"""XFS calls no program of a build step makes: `$OPS` in a design. Runs in the VM, on the mounted volume.

  $OPS attr-set PATH --ns user|root|secure (--name TEXT | --name-hex HEX | --name-len N) (--value-len N | --value-hex HEX) [--count N [--digits 5] [--between FILE]]
      set an attribute through XFS_IOC_ATTRMULTI_BY_HANDLE: the name goes to the disk as given, without a prefix and up to 255 bytes
      (setxattr(2) counts the prefix, so it stops at 250 for user.); --name-len N is N times the letter n, --value-len N bytes of v;
      --count N sets N attributes, the name followed by 00000, 00001 and so on: one start of this program, not N; --between FILE writes
      4096 zeros to the end of FILE after each: the next attribute block cannot lie behind the last one
  $OPS last-inode FOLDER FILE --group G --group-blocks N [--block 4096]
      make FILE with the last inode number that group G can have, on a volume of 512-byte inodes without finobt, sparse chunks and
      rmapbt; the new folder FOLDER, for the work, is gone afterwards, with the file that filled the group
  $OPS single-blocks FILE --count N [--block 4096]
      fill the volume with FILE and free N blocks of it, so that no two free blocks lie side by side (set resblks to 0 first)
  $OPS acl-many PATH --entries N       an access list of N entries
  $OPS symlink-hex PATH HEX
      make a symbolic link whose target is these bytes (a step's words are text)
  $OPS format-zoned DEV RTDEV --zone-size MIB --zone-capacity MIB -- MKFS-OPTION...
      format DEV, not mounted, with its realtime device on a null_blk of RTDEV's size whose zones hold less than their size, then copy
      that to RTDEV, an ordinary disk: the one way to a volume with zone gaps
  $OPS hold-writeback
      between umount and mount: nothing is written back or freed because time passes: the driver's write-back of logged metadata (every
      30 s), the kernel's of file data (5 s) and the trimming of preallocated blocks (300 s) wait two hours or more
  $OPS write-direct FILE --seed S --identity ID --ranges OFF:LEN,... [--stream N]
      content.py's bytes with direct I/O, one range after the other (multiples of the block size). Buffered ranges are allocated at the
      sync while the I/O of the earlier ones completes, so the order of a dirty log's block map and reverse map changes varies
  $OPS punch-half FILE --count N [--block BYTES] [--at OFFSET]
      make FILE (new or empty) 2 N blocks of 4 KiB, preallocated, and punch out every other one: N free extents of one block in its allocation group,
      also on a kernel whose xfsprogs has no xfs_io here (Linux 3.10). --block: another block size; --at: FILE is preallocated there, only punch
  $OPS punch-runs FILE --from BYTE --to BYTE
      punch 7 blocks of 4 KiB of every 8 out of FILE, in every 64 blocks four such runs, then three that start 4 blocks further on: free space with no 8 blocks in a row, whose runs hold half a
      chunk of inodes at either half of its place
  $OPS fill-space FILE [--block 4096]
      preallocate FILE over all free space, in one piece after the other, each half the size of the last when no more fit
  $OPS log-to-end DEV MOUNT FILE [--left N]
      DEV is not mounted: mount it with wsync, change the mode of FILE some times, unmount, until the clean log has been round once and its head is N blocks
      of 512 bytes before the end of the log (0: the unmount record ends at the last block). The number of changes comes from the log as read after each unmount
  $OPS socket PATH...
      make a socket inode (mknod(1) has no type for one)
  $OPS whiteout OLD NEW
      renameat2(2) with RENAME_WHITEOUT: OLD gets the name NEW, and a whiteout, a character device 0, 0 with mode 0, stands at its old name
"""
import argparse
import ctypes
import errno
import fcntl
import mmap
import os
import stat
import struct
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 4, "tools", "corpus", "common"))   # content.py

# xfs_fs.h: xfs_fsop_handlereq (56 bytes), xfs_attr_multiop (32), xfs_fsop_attrmulti_handlereq (72)
HANDLEREQ, MULTIOP, MULTIREQ = "@IPIPIPP", "@IiPPII", "@IP"
FD_TO_HANDLE = 0xC0000000 | struct.calcsize(HANDLEREQ) << 16 | ord("X") << 8 | 106
ATTRMULTI = 0x40000000 | (struct.calcsize(HANDLEREQ) + struct.calcsize(MULTIREQ)) << 16 | ord("X") << 8 | 123
OP_SET = 2
NAMESPACES = {"user": 0, "root": 0x0002, "secure": 0x0008}


def attr_set(path, ns, name, value):
    if not 0 < len(name) < 256 or 0 in name:
        raise ValueError("a name has 1 to 255 bytes and no NUL")
    fd, folder = os.open(path, os.O_RDONLY), os.open(os.path.dirname(path) or ".", os.O_RDONLY | os.O_DIRECTORY)
    try:
        handle, size = ctypes.create_string_buffer(64), ctypes.c_uint32(64)
        fcntl.ioctl(fd, FD_TO_HANDLE, struct.pack(HANDLEREQ, fd, 0, 0, 0, 0, ctypes.addressof(handle), ctypes.addressof(size)))
        cname, cvalue = ctypes.create_string_buffer(name), ctypes.create_string_buffer(value, max(len(value), 1))
        ops = ctypes.create_string_buffer(struct.pack(MULTIOP, OP_SET, 0, ctypes.addressof(cname), ctypes.addressof(cvalue),
                                                      len(value), NAMESPACES[ns]))
        fcntl.ioctl(folder, ATTRMULTI, struct.pack(HANDLEREQ, 0, 0, 0, ctypes.addressof(handle), size.value, 0, 0)
                    + struct.pack(MULTIREQ, 1, ctypes.addressof(ops)))
        error = struct.unpack_from(MULTIOP, ops.raw)[1]
        if error:
            raise OSError(-error, os.strerror(-error), path)
    finally:
        os.close(fd)
        os.close(folder)


def acl_many(path, entries, first):
    """An access list of this many entries: one named user each, from `first` on, beside the four that every list with names has."""
    users = [(2, 4, first + n) for n in range(entries - 4)]
    none = 0xFFFFFFFF
    rows = [(1, 6, none), *users, (4, 4, none), (16, 4, none), (32, 4, none)]
    os.setxattr(path, "system.posix_acl_access", struct.pack("<I", 2) + b"".join(struct.pack("<HHI", *r) for r in rows))


def write_direct(path, data, ranges):
    import content
    fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_DIRECT, 0o644)
    for off, n in content.parse_ranges(ranges):
        with mmap.mmap(-1, n) as buf:   # page-aligned, as direct I/O asks
            buf[:] = data(off, n)
            if os.pwrite(fd, buf, off) != n:
                raise OSError(f"{path}: a short write at {off}")
    os.close(fd)


def punch_half(path, count, block, at):
    libc = ctypes.CDLL(None, use_errno=True)
    libc.fallocate.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int64, ctypes.c_int64]
    fd = os.open(path, os.O_CREAT | os.O_WRONLY, 0o644)
    for mode, off, n in ([(0, 0, 2 * block * count)] if at is None else []) + [(3, (at or 0) + 2 * block * k, block) for k in range(count)]:   # 3: PUNCH_HOLE and KEEP_SIZE
        if libc.fallocate(fd, mode, off, n):
            raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()), path)
    os.fsync(fd)
    os.close(fd)


def punch_runs(path, first, last):
    libc = ctypes.CDLL(None, use_errno=True)
    libc.fallocate.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int64, ctypes.c_int64]
    fd, k = os.open(path, os.O_WRONLY), 0
    while (off := first + (k // 7 * 64 + k % 7 * 8 + 4 * (k % 7 > 3)) * 4096) + 28672 <= last:
        if libc.fallocate(fd, 3, off, 28672):
            raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()), path)
        k += 1
    os.fsync(fd)
    os.close(fd)


def fill_space(path, block):
    libc = ctypes.CDLL(None, use_errno=True)
    libc.fallocate.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int64, ctypes.c_int64]
    fd, at, step = os.open(path, os.O_CREAT | os.O_WRONLY, 0o644), 0, 1 << 40
    while step >= block:
        if not libc.fallocate(fd, 0, at, step):
            at += step
        elif ctypes.get_errno() in (errno.ENOSPC, errno.EFBIG):
            step //= 2
        else:
            raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()), path)
    os.fsync(fd)
    os.close(fd)


def log_to_end(dev, mnt, path, want):
    import xfs_disk

    def look():
        log = xfs_disk.Log(xfs_disk.Volume(dev))
        if log.state != "clean":
            raise ValueError(f"the log is {log.state} after an unmount")
        return log.head or (log.blocks if log.head_cycle > 1 else 0), log.head_cycle, log.blocks

    def turn(n):
        before = look()
        subprocess.run(["mount", "-t", "xfs", "-o", "wsync", dev, mnt], check=True)
        for k in range(n):
            os.chmod(path, 0o600 if (n - k) % 2 == 0 else 0o640)
        subprocess.run(["umount", mnt], check=True)
        after = look()
        return (after[0] - before[0]) % after[2]
    rest, few, many = turn(0), turn(4), turn(20)
    each = (many - few) / 16
    for _ in range(200):
        head, cycle, blocks = look()
        need = blocks - head - want
        if need == 0 and cycle > 1:
            print(f"log-to-end: head {head} of {blocks}, cycle {cycle}")
            return
        if need < 0 or cycle == 1:
            need += blocks
        fits = [k for k in range(1, 4000) if round(few + (k - 4) * each) == need]
        short = [k for k in range(1, 4000) if round(few + (k - 4) * each) < need - 3 * many]
        turn(fits[0] if fits and need < 40 * many else min(short[-1], 1500) if short else 1)
    raise ValueError(f"200 mounts did not bring the head to {want} blocks before the end (an unmount writes {rest}, 4 changes {few}, 20 {many})")


def free_extents(fd, lo, hi):
    """[(start, length)] in bytes of the free space of the data device between two offsets (FS_IOC_GETFSMAP; linux/fsmap.h struct
    fsmap_head, 192 bytes, and struct fsmap, 64 each)."""
    n = 4096
    dev = os.fstat(fd).st_dev
    dev = os.minor(dev) & 0xFF | os.major(dev) << 8 | (os.minor(dev) & ~0xFF) << 12
    req = bytearray(struct.pack("=4I6Q", 0, 0, n, 0, *[0] * 6) + struct.pack("=2I7Q", dev, 0, lo, *[0] * 6)
                    + struct.pack("=2I7Q", dev, 0xFFFFFFFF, hi - 1, 2**64 - 1, 2**64 - 1, *[0] * 4) + bytes(64 * n))
    fcntl.ioctl(fd, 0xC0C0583B, req)
    got = struct.unpack_from("=I", req, 12)[0]
    if got == n:
        raise OSError("more extents than the map has room for")
    rows = [struct.unpack_from("=2I4Q", req, 192 + 64 * k) for k in range(got)]
    return [(start, length) for d, flags, start, owner, _, length in rows if d == dev and flags & 0x10 and owner == 1]   # FMR_OF_SPECIAL_OWNER, FMR_OWN_FREE


def single_blocks(path, count, block):
    """Fill the volume with one file, then free `count` blocks of it with a used one behind each, and take every longer run that is left:
    no two free blocks lie side by side then."""
    libc = ctypes.CDLL(None, use_errno=True)
    libc.fallocate.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int64, ctypes.c_int64]
    fd = os.open(path, os.O_CREAT | os.O_WRONLY, 0o644)
    at, step = 0, 1 << 40

    def allocate(off, n, mode=0):
        if not libc.fallocate(fd, mode, off, n):
            return True
        if ctypes.get_errno() not in (errno.ENOSPC, errno.EFBIG):
            raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()), path)
        return False
    while step >= block:
        if allocate(at, step):
            at += step
        else:
            step //= 2
    for k in range(count):   # half of them at its start and half at its end: each group needs free blocks before it gives any
        off = 2 * k * block if k < count // 2 else at - 2 * (k - count // 2 + 1) * block
        if not allocate(off, block, 3):   # PUNCH_HOLE and KEEP_SIZE
            raise OSError(f"{path}: no hole at {off}")
    size = os.statvfs(path)
    size = size.f_blocks * size.f_frsize + (1 << 30)   # the device is a little larger than its data blocks
    for _ in range(100):
        os.sync()
        runs = [n for _, n in free_extents(fd, 0, size) if n > block]
        if not runs:
            break
        if not allocate(at, max(runs)):
            raise OSError(f"no room for the free run of {max(runs)} bytes")
        at += max(runs)
    else:
        raise OSError("longer runs stay free")
    os.close(fd)
    print(f"ops: {count} single blocks are free, and no longer run")


def last_inode(top, dest, group, group_blocks, block):
    """Give a file the last inode number of a group and move it to `dest`. The work is done in a folder of that group. All of the group but its
    last two inode chunks is taken by one file. The first new chunk goes there. The second follows the first, once there is again a
    free extent as long as the allocator asks of a group (xfs_dialloc_good_ag); no chunk fits into a hole of 24 blocks."""
    chunk, per = 64 * 512 // block, block // 512
    bits = (group_blocks - 1).bit_length() + (per - 1).bit_length()
    os.mkdir(top)
    for k in range(64):   # each new folder goes to the next group
        folder = os.path.join(top, str(k))
        os.mkdir(folder)
        if os.stat(folder).st_ino >> bits == group:
            break
    else:
        raise OSError(f"no new folder is in group {group}")
    last = (group << bits) + group_blocks * per - 1
    lo, hi = group * group_blocks * block, (group + 1) * group_blocks * block
    libc = ctypes.CDLL(None, use_errno=True)
    libc.fallocate.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int64, ctypes.c_int64]
    fill = os.path.join(folder, "fill")
    fd = os.open(fill, os.O_CREAT | os.O_WRONLY, 0o644)

    def allocate(mode, off, n):
        if libc.fallocate(fd, mode, off, n):
            raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()), fill)
        os.syncfs(fd) if hasattr(os, "syncfs") else os.sync()
    os.sync()
    start, length = max(free_extents(fd, lo, hi), key=lambda x: x[1])
    if start + length != hi:
        raise OSError(f"the largest free extent of group {group} does not reach its end")
    allocate(1, 0, length - 2 * chunk * block)   # KEEP_SIZE
    allocate(3, 0, 24 * block)   # PUNCH_HOLE too: for the folder's blocks
    left = max(free_extents(fd, lo, hi), key=lambda x: x[1])
    if left != (hi - 2 * chunk * block, 2 * chunk * block):
        raise OSError(f"group {group} has {left} left, not its last two chunks")
    names, held = [], False
    while len(names) < 400:
        names.append(os.path.join(folder, "%03d" % len(names)))
        os.close(os.open(names[-1], os.O_CREAT | os.O_WRONLY, 0o644))
        ino = os.stat(names[-1]).st_ino
        if ino == last:
            break
        if ino > last - 128 and not held:
            allocate(3, 1 << 30, 3 * chunk // 2 * block)
            held = True
    else:
        raise OSError(f"no file got the inode {last}, the last one of group {group}")
    os.rename(names.pop(), dest)
    os.close(fd)
    for name in [*names, fill]:
        os.unlink(name)
    for n in range(k + 1):
        os.rmdir(os.path.join(top, str(n)))
    os.rmdir(top)
    print(f"ops: {dest} has the inode {last}")


def written(fd, zones):
    """[(start, length)] in bytes of the part of each zone below its write pointer (BLKREPORTZONE; linux/blkzoned.h struct
    blk_zone_report, 16 bytes, and struct blk_zone, 64 each)."""
    req = bytearray(struct.pack("=QII", 0, zones, 0) + bytes(64 * zones))
    fcntl.ioctl(fd, 0xC0101282, req)
    if struct.unpack_from("=I", req, 8)[0] != zones:
        raise OSError(f"the device reports {struct.unpack_from('=I', req, 8)[0]} zones, not {zones}")
    out = []
    for n in range(zones):
        start, _, wp, _, cond, capacity = struct.unpack_from("=QQQBB6xQ", req, 16 + 64 * n)
        if cond not in (1, 2, 3, 4, 14):   # empty, implicitly open, explicitly open, closed, full
            raise OSError(f"zone {n}: condition {cond}")
        n_bytes = (capacity if cond == 14 else 0 if cond == 1 else wp - start) << 9
        if n_bytes:
            out.append((start << 9, n_bytes))
    return out


def format_zoned(dev, rtdev, zone_size, zone_capacity, options):
    config, node = "/sys/kernel/config", "/sys/kernel/config/nullb/zoned0"
    if not os.path.isdir(config + "/nullb"):
        subprocess.run(["mount", "-t", "configfs", "none", config], check=True)
    with open(rtdev, "rb") as f:
        size = f.seek(0, os.SEEK_END)
    if size % (zone_size << 20):
        raise ValueError(f"{rtdev}: {size} bytes are no whole number of zones")
    os.mkdir(node)
    try:
        for key, value in (("blocksize", 4096), ("size", size >> 20), ("memory_backed", 1), ("zoned", 1), ("zone_size", zone_size),
                           ("zone_capacity", zone_capacity), ("zone_nr_conv", 0), ("power", 1)):
            with open(f"{node}/{key}", "w") as f:
                f.write(str(value))
        with open(node + "/index") as f:
            zoned = next(p for p in ("/dev/zoned0", "/dev/nullb" + f.read().strip()) if os.path.exists(p))
        subprocess.run(["mkfs.xfs", "-f", *options, "-r", "rtdev=" + zoned, dev], check=True)
        with open(zoned, "rb") as src, open(rtdev, "r+b") as dst:
            used = written(src.fileno(), size // (zone_size << 20))
            for at in range(0, size, 1 << 20):   # an unwritten part of a zone reads as 0xff: it is zeros here
                data = bytearray(1 << 20)
                for start, length in used:
                    lo, hi = max(at, start), min(at + (1 << 20), start + length)
                    if lo < hi:
                        data[lo - at:hi - at] = os.pread(src.fileno(), hi - lo, lo)
                if len(data) != 1 << 20:
                    raise OSError(f"{zoned}: a short read at {at}")
                if os.pread(dst.fileno(), 1 << 20, at) != data and os.pwrite(dst.fileno(), data, at) != 1 << 20:   # it stays sparse
                    raise OSError(f"{rtdev}: a short write at {at}")
            os.fsync(dst.fileno())
        print(f"format-zoned: {sum(n for _, n in used)} bytes written in {len(used)} zone(s)")
    finally:
        with open(node + "/power", "w") as f:
            f.write("0")
        os.rmdir(node)


def whiteout(old, new):
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renameat2(-100, os.fsencode(old), -100, os.fsencode(new), 4):   # AT_FDCWD, RENAME_WHITEOUT
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e), old)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("attr-set")
    a.add_argument("path")
    a.add_argument("--ns", choices=sorted(NAMESPACES), default="user")
    n = a.add_mutually_exclusive_group(required=True)
    n.add_argument("--name", type=os.fsencode)
    n.add_argument("--name-hex", dest="name", type=bytes.fromhex)
    n.add_argument("--name-len", dest="name", type=lambda s: b"n" * int(s))
    v = a.add_mutually_exclusive_group(required=True)
    v.add_argument("--value-len", dest="value", type=lambda s: b"v" * int(s))
    v.add_argument("--value-hex", dest="value", type=bytes.fromhex)
    a.add_argument("--count", type=int)
    a.add_argument("--digits", type=int, default=5)
    a.add_argument("--between")
    m = sub.add_parser("acl-many")
    m.add_argument("path")
    m.add_argument("--entries", type=int, required=True)
    m.add_argument("--first", type=int, default=1001)
    y = sub.add_parser("symlink-hex")
    y.add_argument("path")
    y.add_argument("target", type=bytes.fromhex)
    z = sub.add_parser("format-zoned")
    z.add_argument("dev")
    z.add_argument("rtdev")
    z.add_argument("--zone-size", type=int, required=True)
    z.add_argument("--zone-capacity", type=int, required=True)
    sub.add_parser("hold-writeback")
    w = sub.add_parser("write-direct")
    w.add_argument("path")
    for name in ("--seed", "--identity", "--ranges"):
        w.add_argument(name, required=True)
    w.add_argument("--stream", type=int, default=1)
    h = sub.add_parser("punch-half")
    h.add_argument("path")
    h.add_argument("--count", type=int, required=True)
    h.add_argument("--block", type=int, default=4096)
    h.add_argument("--at", type=int)
    r = sub.add_parser("punch-runs")
    r.add_argument("path")
    r.add_argument("--from", type=int, required=True, dest="first")
    r.add_argument("--to", type=int, required=True)
    i = sub.add_parser("last-inode")
    i.add_argument("folder")
    i.add_argument("dest")
    i.add_argument("--group", type=int, required=True)
    i.add_argument("--group-blocks", type=int, required=True)
    i.add_argument("--block", type=int, default=4096)
    b = sub.add_parser("single-blocks")
    b.add_argument("path")
    b.add_argument("--count", type=int, required=True)
    b.add_argument("--block", type=int, default=4096)
    f = sub.add_parser("fill-space")
    f.add_argument("path")
    f.add_argument("--block", type=int, default=4096)
    e = sub.add_parser("log-to-end")
    e.add_argument("dev")
    e.add_argument("mount")
    e.add_argument("path")
    e.add_argument("--left", type=int, default=0)
    s = sub.add_parser("socket")
    s.add_argument("paths", nargs="+")
    t = sub.add_parser("whiteout")
    t.add_argument("old")
    t.add_argument("new")
    argv = sys.argv[1:]
    cut = argv.index("--") if "--" in argv else len(argv)   # what follows is another program's
    o = ap.parse_args(argv[:cut])
    if o.cmd == "attr-set":
        for name in [o.name] if o.count is None else [o.name + b"%0*d" % (o.digits, k) for k in range(o.count)]:
            attr_set(o.path, o.ns, name, o.value)
            if o.between:
                write_direct(o.between, lambda off, n: bytes(n), f"{os.path.getsize(o.between)}:4096")   # buffered, it would take blocks in advance
    elif o.cmd == "acl-many":
        acl_many(o.path, o.entries, o.first)
    elif o.cmd == "symlink-hex":
        os.symlink(o.target, os.fsencode(o.path))
    elif o.cmd == "hold-writeback":
        for name, value in (("fs/xfs/xfssyncd_centisecs", 720000), ("fs/xfs/speculative_prealloc_lifetime", 86400),
                            ("vm/dirty_writeback_centisecs", 0), ("vm/dirty_expire_centisecs", 720000)):
            with open(f"/proc/sys/{name}", "w") as f:
                f.write(str(value))
    elif o.cmd == "write-direct":
        import content
        write_direct(o.path, lambda off, n: content.stream(o.seed, o.identity, off, n, o.stream), o.ranges)
    elif o.cmd == "punch-half":
        punch_half(o.path, o.count, o.block, o.at)
    elif o.cmd == "punch-runs":
        punch_runs(o.path, o.first, o.to)
    elif o.cmd == "fill-space":
        fill_space(o.path, o.block)
    elif o.cmd == "log-to-end":
        log_to_end(o.dev, o.mount, o.path, o.left)
    elif o.cmd == "last-inode":
        last_inode(o.folder, o.dest, o.group, o.group_blocks, o.block)
    elif o.cmd == "single-blocks":
        single_blocks(o.path, o.count, o.block)
    elif o.cmd == "format-zoned":
        format_zoned(o.dev, o.rtdev, o.zone_size, o.zone_capacity, argv[cut + 1:])
    elif o.cmd == "whiteout":
        whiteout(o.old, o.new)
    else:
        for path in o.paths:
            os.mknod(path, stat.S_IFSOCK | 0o644)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        sys.exit(f"ops: {e}")
