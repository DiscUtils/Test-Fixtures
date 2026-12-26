#!/usr/bin/env python3
"""SquashFS's own steps of a source tree (`$OPS` in a design), run on the host before the writer reads the tree.

Usage: ops.py socket PATH                     an AF_UNIX socket: a socket inode, which no allow-listed tool makes
       ops.py bytes FILE HEX [HEX...]         FILE holds these bytes; HEX may be HEX*COUNT
       ops.py copy FROM TO [OFFSET LENGTH]    TO holds FROM's bytes (or that part of them): the content tool gives no two files the same data
       ops.py append FROM TO                  FROM's bytes at the end of TO
       ops.py many FOLDER PATTERN FIRST LAST [HEX]   one file per number of FIRST..LAST, named PATTERN % number, empty or with these bytes
       ops.py name FOLDER HEX [HEX]           a file whose name is these bytes, empty or with the second as its data
       ops.py files FOLDER HEX NAME...        a file of these bytes ('' for none) per NAME
       ops.py numbered FOLDER FIRST COUNT NAME HEX
                                              COUNT files; {n} in NAME is the number that counts up from FIRST at its width, in HEX its decimal digits
                                              or HEX is @SIZE, @SIZE+STEP: the bytes of `named`
       ops.py named FOLDER SIZE[+STEP] NAME...  a file per NAME that says which one it is: file K (from 0) has SIZE + STEP * (K mod 8) bytes, those from
                                              offset 17 on of the content generator's stream 2 for the file's path: a hash and the path
       ops.py owners FOLDER FIRST COUNT NAME UID GID
                                              owner and group of the files NAME names in the same way, each one higher than the last
       ops.py nodes FOLDER KIND MODE NAME...  a fifo or socket per NAME; or KIND char:MAJOR:MINOR, block:MAJOR:MINOR
       ops.py links TO NAME...                a hard link to TO per NAME
       ops.py text FILE LINE...               a text file of these lines (a pack file, a sort file, a pseudo-file list)
       ops.py data FILE SIZE [OFFSET=PART...] a file of SIZE bytes, a hole where no part is. PART: HEX[*COUNT], or STREAM:AT:LENGTH:PATH, bytes
                                              of the content generator (common/content.py) for the identity /PATH, from offset AT on
       ops.py times FOLDER SECONDS            this modification time on everything in the folder, and on it
       ops.py folders FOLDER...
                                               in `files`, `named`, `nodes`, `links` and `folders` the name f{000..499} is the names f000 to f499
       ops.py series FILE FIRST COUNT LINE... COUNT lines at FILE's end, the LINEs in turn, {n} the number that counts up from FIRST at its width,
                                              {n+D} the one that is D higher, without zeros before it
       ops.py tar FILE SPEC                   FILE is a pax tar of the members of the JSON list SPEC: {"name", "type" (file, dir, symlink, hardlink, char,
                                              block, fifo), "hex" or "from" (a file whose bytes it holds), "link", "mode", "uid", "gid", "mtime", "major",
                                              "minor", "xattrs" {name: hex}, "parts" [PART] in place of "hex"}; for what no source file system holds (names of 256 bytes, an empty link)
"""
import io
import json
import os
import re
import socket
import sys
import stat
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools" / "corpus" / "common"))
import content  # noqa: E402

KINDS = {"file": tarfile.REGTYPE, "dir": tarfile.DIRTYPE, "symlink": tarfile.SYMTYPE, "hardlink": tarfile.LNKTYPE, "char": tarfile.CHRTYPE,
         "block": tarfile.BLKTYPE, "fifo": tarfile.FIFOTYPE}
SEED = "squashfs"                                              # of the generator's bytes in `data` and `tar`; the designs' "seed" is the same word
NAMED_AT = 17
MEMBER = {"name", "type", "hex", "from", "link", "mode", "uid", "gid", "mtime", "major", "minor", "xattrs", "parts"}


def data_of(words):
    out = b""
    for w in words:
        text, _, times = w.partition("*")
        out += bytes.fromhex(text) * int(times or 1)
    return out


def part(text):
    m = re.fullmatch(r"([12]):(\d+):(\d+):(.*)", text, re.S)
    return content.stream(SEED, "/" + m[4], int(m[2]), int(m[3]), int(m[1])) if m else data_of([text])


def make_tar(path, spec):
    with tarfile.open(path, "w", format=tarfile.PAX_FORMAT, encoding="utf-8", errors="surrogateescape") as t:
        for m in json.loads(spec):
            if set(m) - MEMBER:
                raise SystemExit(f"ops.py tar: unknown keys {sorted(set(m) - MEMBER)}")
            i = tarfile.TarInfo(m["name"])
            i.type, i.mode, i.mtime = KINDS[m.get("type", "file")], int(str(m.get("mode", "0644")), 8), m.get("mtime", 1700000000)
            i.uid, i.gid, i.linkname = m.get("uid", 0), m.get("gid", 0), m.get("link", "")
            i.devmajor, i.devminor = m.get("major", 0), m.get("minor", 0)
            data = b""
            if "from" in m:
                with open(m["from"], "rb") as f:
                    data = f.read()
            elif "parts" in m:
                data = b"".join(map(part, m["parts"]))
            elif "hex" in m:
                data = data_of([m["hex"]])
            i.size = len(data)
            for k, v in (m.get("xattrs") or {}).items():
                i.pax_headers["SCHILY.xattr." + k] = bytes.fromhex(v).decode("utf-8", "surrogateescape")
            t.addfile(i, io.BytesIO(data))


def named_size(text, k):
    size, _, step = text.partition("+")
    return int(size) + int(step or 0) * (k % 8)


def write_named(source, path, size):
    """`source`: the top of the tree, of which the file's path in the volume is counted"""
    with open(path, "xb") as f:
        f.write(content.stream(SEED, "/" + os.path.relpath(path, source), NAMED_AT, size, 2) if size else b"")


def names(items):
    """The names an argument list stands for: `f{000..499}` is f000 to f499"""
    for x in items:
        m = re.fullmatch(r"(.*)\{(\d+)\.\.(\d+)\}(.*)", x, re.S)
        if m:
            yield from (m[1] + str(n).zfill(len(m[2])) + m[4] for n in range(int(m[2]), int(m[3]) + 1))
        else:
            yield x


def top_of(folder):
    """The source tree that a folder is in: the engine and make-designs.py both call it `source`"""
    p = Path(folder).resolve()
    return next(str(x) for x in (p, *p.parents) if x.name == "source")


def main(argv):
    cmd, a = argv[0] if argv else None, argv[1:]
    if cmd == "socket" and len(a) == 1:
        os.chdir(os.path.dirname(a[0]))                        # sun_path holds 108 bytes
        s = socket.socket(socket.AF_UNIX)
        s.bind(os.path.basename(a[0]))
        s.close()
    elif cmd == "bytes" and len(a) >= 2:
        with open(a[0], "wb") as f:
            f.write(data_of(a[1:]))
    elif cmd == "copy" and len(a) in (2, 4):
        with open(a[0], "rb") as f:
            f.seek(int(a[2], 0) if len(a) == 4 else 0)
            data = f.read(int(a[3], 0) if len(a) == 4 else -1)
        if len(a) == 4 and len(data) != int(a[3], 0):
            raise SystemExit(f"ops.py copy: {a[0]} has only {len(data)} bytes there")
        with open(a[1], "xb") as f:
            f.write(data)
    elif cmd == "append" and len(a) == 2:
        with open(a[0], "rb") as f, open(a[1], "ab") as g:
            g.write(f.read())
    elif cmd == "many" and len(a) in (4, 5):
        data = data_of(a[4:])
        for n in range(int(a[2]), int(a[3]) + 1):
            with open(os.path.join(a[0], a[1] % n), "xb") as f:
                f.write(data)
    elif cmd == "name" and len(a) in (2, 3):
        with open(os.path.join(os.fsencode(a[0]), bytes.fromhex(a[1])), "xb") as f:
            f.write(data_of(a[2:]))
    elif cmd == "files" and len(a) >= 3:
        for n in names(a[2:]):
            with open(os.path.join(a[0], n), "xb") as f:
                f.write(data_of([a[1]] if a[1] else []))
    elif cmd == "named" and len(a) >= 3:
        for k, n in enumerate(names(a[2:])):
            write_named(top_of(a[0]), os.path.join(a[0], n), named_size(a[1], k))
    elif cmd == "numbered" and len(a) == 5 and a[4][:1] == "@":
        for k in range(int(a[2])):
            write_named(top_of(a[0]), os.path.join(a[0], a[3].replace("{n}", str(int(a[1]) + k).zfill(len(a[1])))), named_size(a[4][1:], k))
    elif cmd == "numbered" and len(a) == 5:
        for k in range(int(a[2])):
            with open(os.path.join(a[0], a[3].replace("{n}", str(int(a[1]) + k).zfill(len(a[1])))), "xb") as f:
                f.write(str(int(a[1]) + k).encode().join(map(bytes.fromhex, a[4].split("{n}"))))
    elif cmd == "owners" and len(a) == 6:
        for k in range(int(a[2])):
            os.lchown(os.path.join(a[0], a[3].replace("{n}", str(int(a[1]) + k).zfill(len(a[1])))), int(a[4]) + k, int(a[5]) + k)
    elif cmd == "folders" and len(a) >= 1:
        for n in names(a):
            os.mkdir(n)
    elif cmd == "nodes" and len(a) >= 4:
        kind, *dev = a[1].split(":")
        t = {"fifo": stat.S_IFIFO, "socket": stat.S_IFSOCK, "char": stat.S_IFCHR, "block": stat.S_IFBLK}[kind]
        for n in names(a[3:]):
            os.mknod(os.path.join(a[0], n), t | int(a[2], 8), os.makedev(*map(int, dev)) if dev else 0)
    elif cmd == "links" and len(a) >= 2:
        for n in names(a[1:]):
            os.link(a[0], n, follow_symlinks=False)
    elif cmd == "text" and len(a) >= 1:
        with open(a[0], "ab") as f:
            f.write(b"".join(os.fsencode(x) + b"\n" for x in a[1:]))
    elif cmd == "series" and len(a) >= 4:
        with open(a[0], "ab") as f:
            for k in range(int(a[2])):
                f.write(os.fsencode(re.sub(r"\{n([+-]\d+)?\}", lambda m: str(int(a[1]) + k + int(m[1])) if m[1] else str(int(a[1]) + k).zfill(len(a[1])),
                                           a[3 + k % (len(a) - 3)])) + b"\n")
    elif cmd == "data" and len(a) >= 2:
        with open(a[0], "xb") as f:
            f.truncate(int(a[1]))
            for x in a[2:]:
                off, _, text = x.partition("=")
                f.seek(int(off))
                f.write(part(text))
            if f.seek(0, 2) != int(a[1]):
                raise SystemExit("ops.py data: a part goes past the size")
    elif cmd == "times" and len(a) == 2:
        ns = int(a[1]) * 10 ** 9
        for top, dirs, files in os.walk(os.fsencode(a[0]), topdown=False):
            for n in [*files, *dirs, b"."]:
                os.utime(os.path.join(top, n), ns=(ns, ns), follow_symlinks=False)
    elif cmd == "tar" and len(a) >= 2:
        make_tar(a[0], "".join(a[1:]))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
