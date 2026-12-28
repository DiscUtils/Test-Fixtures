#!/usr/bin/env python3
"""ISO 9660's own steps of a source tree (`$OPS` in a design), run on the host before the writer reads the tree.

Usage: ops.py times FOLDER MODIFY ACCESS        these times on everything in the folder, and on it
       ops.py at PATH MODIFY ACCESS             the same for one object, a link itself
       ops.py bytes FILE HEX[*COUNT]...         FILE holds these bytes
       ops.py copy FROM TO                      TO holds FROM's bytes
       ops.py size FILE SIZE                    FILE cut or grown to SIZE bytes, with a hole
       ops.py data FILE SIZE [OFFSET=HEX[*COUNT]...]   a file of SIZE bytes, a hole where nothing is said
       ops.py numbered FOLDER FIRST LAST NAME [HEX]    one file per number; {n} in NAME is the number at FIRST's width
       ops.py folders FOLDER FIRST LAST NAME    the same with directories
       ops.py names FOLDER HEX...               an empty file per name given by its bytes
       ops.py named FOLDER HEX=HEX...           a file per name, both the name and what it holds given by their bytes
       ops.py socket PATH                       an AF_UNIX socket
       ops.py disk FILE SIZE TYPE START COUNT   SIZE bytes, each its offset modulo 251, its first 512 a partition table with one active partition
       ops.py noise FILE SIZE FROM LENGTH       SIZE bytes of text, LENGTH from FROM on that no compressor makes smaller
       ops.py exact FILE                        65536 bytes whose first 32768 zlib packs to just 32768; which, depends on the zlib
       ops.py pax FILE NAME=KEY:VALUE,... ...   a pax archive of files that hold their own names; size, mode, uid, gid or a pax time (mtime, atime, ctime,
                                                LIBARCHIVE.creationtime) by their keys, and no other time
       ops.py pack FILE LOG2 [ALGORITHM]        FILE in the stored form of zisofs version 1, blocks of 2^LOG2 bytes; a block of zeros takes none.
                                                With PZ, XZ, ZD or B2: of version 2, each block compressed on its own by zlib, xz, zstd or bzip2
       ops.py xar FILE BLOCKS AU SIZE [OFFSET=HEX[*COUNT]...]   an extended attribute record of BLOCKS sectors with AU bytes for applications and no dates,
                                                then SIZE bytes of data as the word data makes them
Seconds since the epoch. Exit 0; 2 for a word that is not there. Python 3.10+, standard library only."""
import bz2
import hashlib
import io
import lzma
import os
import shutil
import socket
import struct
import subprocess
import sys
import tarfile
import tempfile
import zlib


def data_of(words):
    out = b""
    for w in words:
        text, _, times = w.partition("*")
        out += bytes.fromhex(text) * int(times or 1)
    return out


def lines(n):
    return b"".join(b"line %08d\n" % k for k in range(n // 14 + 1))[:n]


def noise(seed, n):
    return b"".join(hashlib.sha256(b"%d %d" % (seed, k)).digest() for k in range(n // 32 + 1))[:n]


def exact():
    for seed in range(1, 100):
        r = noise(seed, 32768)
        for k in range(32760, 32500, -1):
            b = r[:k] + lines(32768 - k)
            if len(zlib.compress(b, 9)) == 32768:
                return b + lines(32768)
    raise SystemExit("ops.py exact: none found")


IDS = {"PZ": 1, "XZ": 2, "ZD": 4, "B2": 5}                     # the algorithm numbers of a version 2 header


def squeezed(b, how):
    if how == "XZ":
        return lzma.compress(b, check=lzma.CHECK_CRC32, filters=[{"id": lzma.FILTER_LZMA2, "preset": 9, "dict_size": max(len(b), 4096)}])
    if how == "B2":
        return bz2.compress(b, 9)
    if how == "ZD":                                            # from a file: zstd then knows the size and records it
        with tempfile.NamedTemporaryFile() as f:
            f.write(b)
            f.flush()
            return subprocess.run(["zstd", "-q", "-c", "-19", "--check", "--single-thread", f.name], check=True, capture_output=True).stdout
    return zlib.compress(b, 9)


def main(a):
    a = [x for k, x in enumerate(a) if x != "--stream" and a[k - 1:k] != ["--stream"]]
    cmd, p, a = (a + ["", ""])[0], (a + ["", ""])[1], a[2:]
    if cmd == "times":
        ns = (int(a[1]) * 10 ** 9, int(a[0]) * 10 ** 9)
        for top, dirs, files in os.walk(os.fsencode(p), topdown=False):
            for n in [*files, *dirs, b"."]:
                os.utime(os.path.join(top, n), ns=ns, follow_symlinks=False)
    elif cmd == "at":
        os.utime(p, ns=(int(a[1]) * 10 ** 9, int(a[0]) * 10 ** 9), follow_symlinks=False)
    elif cmd == "bytes":
        with open(p, "xb") as f:
            f.write(data_of(a))
    elif cmd == "copy":
        shutil.copyfile(p, a[0])
    elif cmd == "size":
        os.truncate(p, int(a[0]))
    elif cmd == "data":
        with open(p, "xb") as f:
            f.truncate(int(a[0]))
            for x in a[1:]:
                off, _, text = x.partition("=")
                f.seek(int(off))
                f.write(data_of([text]))
            if f.seek(0, 2) != int(a[0]):
                raise SystemExit("ops.py data: a part goes past the size")
    elif cmd in ("numbered", "folders"):
        for n in range(int(a[0]), int(a[1]) + 1):
            q = os.path.join(p, a[2].replace("{n}", str(n).zfill(len(a[0]))))
            if cmd == "folders":
                os.mkdir(q)
            else:
                with open(q, "xb") as f:
                    f.write(data_of(a[3:]))
    elif cmd == "names":
        for x in a:
            open(os.path.join(os.fsencode(p), bytes.fromhex(x)), "xb").close()
    elif cmd == "named":
        for x in a:
            name, _, held = x.partition("=")
            with open(os.path.join(os.fsencode(p), bytes.fromhex(name)), "xb") as f:
                f.write(bytes.fromhex(held))
    elif cmd == "socket":
        os.chdir(os.path.dirname(p))
        s = socket.socket(socket.AF_UNIX)
        s.bind(os.path.basename(p))
        s.close()
    elif cmd == "noise":
        size, at, ln = map(int, a)
        b = bytearray(lines(size))
        b[at:at + ln] = noise(0, ln)
        with open(p, "xb") as f:
            f.write(b)
    elif cmd == "exact":
        with open(p, "xb") as f:
            f.write(exact())
    elif cmd == "xar":
        blocks, au, size = map(int, a[:3])
        r = bytearray(2048 * blocks)
        r[8:10] = b"\xaa\xaa"
        for k in (10, 27, 44, 61):
            r[k:k + 17] = b"0" * 16 + b"\0"
        r[180] = 1
        r[246:250] = struct.pack("<H", au) + struct.pack(">H", au)
        r[250:250 + au] = b"U" * au
        if len(r) != 2048 * blocks:
            raise SystemExit("ops.py xar: the application's bytes do not fit")
        d = bytearray(size)
        for x in a[3:]:
            off, _, text = x.partition("=")
            b = data_of([text])
            d[int(off):int(off) + len(b)] = b
        if len(d) != size:
            raise SystemExit("ops.py xar: a part goes past the size")
        with open(p, "xb") as f:
            f.write(r + d)
    elif cmd == "pax":
        with tarfile.open(p, "x", format=tarfile.PAX_FORMAT) as f:
            for x in a:
                name, _, keys = x.partition("=")
                i = tarfile.TarInfo(name)
                given = dict(k.split(":") for k in keys.split(",") if k)
                b = os.path.basename(name).encode()
                i.size, i.mode = len(b), int(given.pop("mode", "644"), 8)
                i.uid, i.gid, i.mtime = int(given.pop("uid", 0)), int(given.pop("gid", 0)), int(given.get("mtime", 0))
                i.pax_headers = given
                f.addfile(i, io.BytesIO(b))
    elif cmd == "pack":
        size, n, two = os.path.getsize(p), 1 << int(a[0]), a[1] if len(a) > 1 else None
        with open(p, "rb") as f:                               # block by block: a file may have gigabytes of zeros
            c = [squeezed(b, two or "pz") if b.count(0) < len(b) else b"" for b in iter(lambda: f.read(n), b"")]
        head, wide = (24, "Q") if two else (16, "I")
        at = [head + struct.calcsize(wide) * (len(c) + 1)]
        for b in c:
            at.append(at[-1] + len(b))
        with open(p, "wb") as f:
            f.write(bytes.fromhex("ef2255a1bc1b95a0") + struct.pack("<BBBBQI", 0, 6, IDS[two], int(a[0]), size, 0) if two else
                    bytes.fromhex("37e45396c9dbd607") + struct.pack("<IBBH", size, 4, int(a[0]), 0))
            f.write(struct.pack(f"<{len(at)}{wide}", *at) + b"".join(c))
    elif cmd == "disk":
        size, kind, start, count = int(a[0]), int(a[1]), int(a[2]), int(a[3])
        b = bytearray(k % 251 for k in range(size))
        b[:512] = bytes(512)
        b[446:462] = bytes([0x80, 1, 1, 0, kind, 15, 63, 1]) + struct.pack("<II", start, count)
        b[510:512] = b"\x55\xaa"
        with open(p, "xb") as f:
            f.write(b)
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
