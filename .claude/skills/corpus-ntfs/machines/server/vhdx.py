"""VHDX files without attaching them: the volume out of one that Hyper-V wrote, and a volume or disk into a new one.

  vhdx.py extract DISK.vhdx VOLUME.img      the only partition (MBR), all its sectors; prints its place and SHA-256
  vhdx.py disk DISK.vhdx DISK.raw           the whole disk
  vhdx.py cut DISK.raw VOLUME.img [SECTOR]  the only partition of a raw disk
  vhdx.py copy SOURCE DEST                  a raw file, its zeros left as holes
  vhdx.py wrap VOLUME.img DISK.vhdx [SECTOR] [bare]   a disk with one partition at 1 MiB that holds the volume; bare: the volume is the disk

The layout of the written file follows SparseVhdx.cs of tools/lab (Lasse D., Olof Lagerkvist), with the sector size as a parameter.
"""
import hashlib, os, struct, subprocess, sys, uuid
M = 1 << 20
BAT, META = "2DC27766-F623-4200-9D64-115E9BFD4A08", "8B7CA206-4790-4B9A-B8FE-575F050F886E"
ITEMS = [("CAA16737-FA36-4D43-B3B6-33F0AA44E76B", 8, 4), ("2FA54224-CD1B-4876-B211-5DBED83BF4B8", 8, 6), ("8141BF1D-A96F-4709-BA47-F233A8FAAB5F", 4, 6),
         ("CDA348C7-445D-4471-9CC9-E9885251C556", 4, 6), ("BECA12AB-B2E6-4523-93EF-C309E000C746", 16, 6)]
TABLE = []
for i in range(256):
    for _ in range(8): i = i >> 1 ^ (0x82F63B78 if i & 1 else 0)
    TABLE.append(i)


def crc(b):
    c = 0xFFFFFFFF
    for x in b: c = TABLE[(c ^ x) & 255] ^ c >> 8
    return ~c & 0xFFFFFFFF


def sealed(b): return b[:4] + struct.pack("<I", crc(b[:4] + bytes(4) + b[8:])) + b[8:]


class Disk:
    """A dynamic or fixed VHDX with no parent and an empty log, as a raw disk."""
    def __init__(self, path):
        self.f = open(path, "rb"); heads = []
        for at in (64 << 10, 128 << 10):
            h = self.read_file(at, 4096)
            if h[:4] == b"head" and struct.unpack_from("<I", h, 4)[0] == crc(h[:4] + bytes(4) + h[8:]): heads.append((struct.unpack_from("<Q", h, 8)[0], h))
        if not heads: raise SystemExit(path + ": no valid header")
        if max(heads)[1][48:64] != bytes(16): raise SystemExit(path + ": its log is not empty; it was not closed")
        r = self.read_file(192 << 10, 64 << 10); region = {}
        for k in range(struct.unpack_from("<I", r, 8)[0]):
            g, o, l = struct.unpack_from("<16sQI", r, 16 + 32 * k); region[str(uuid.UUID(bytes_le=g)).upper()] = (o, l)
        o, l = region[META]; m = self.read_file(o, l); v = []
        for k in range(struct.unpack_from("<H", m, 10)[0]):
            g, a, n, _ = struct.unpack_from("<16sIII", m, 32 + 32 * k); v.append((str(uuid.UUID(bytes_le=g)).upper(), m[a:a + n]))
        v = dict(v); num = lambda k: int.from_bytes(v[ITEMS[k][0]], "little")
        self.block, flags = struct.unpack("<II", v[ITEMS[0][0]]); self.size, self.sector = num(1), num(2)
        if flags & 2: raise SystemExit(path + ": it has a parent")
        self.ratio = (self.sector << 23) // self.block; o, l = region[BAT]; b = self.read_file(o, l); self.bat = struct.unpack("<%dQ" % (l // 8), b)

    def read_file(self, o, n): self.f.seek(o); return self.f.read(n)

    def read(self, o, n):
        out = bytearray()
        while n:
            k, at = divmod(o, self.block); c = min(n, self.block - at); e = self.bat[k + k // self.ratio]
            out += self.read_file((e >> 20 << 20) + at, c) if e & 7 == 6 else bytes(c); o += c; n -= c
        return bytes(out)

    def partition(self):
        t = self.read(0, 512); p = [struct.unpack_from("<II", t, 446 + 16 * k + 8) for k in range(4) if t[446 + 16 * k + 4]]
        if t[510:] != b"\x55\xaa" or len(p) != 1: raise SystemExit("not one MBR partition but %d" % len(p))
        return p[0][0] * self.sector, p[0][1] * self.sector


class Raw(Disk):
    def __init__(self, path, sector): self.f, self.size, self.sector = open(path, "rb"), os.path.getsize(path), sector
    def read(self, o, n): return self.read_file(o, n)


def write(path, size, sector, parts, block=M):
    """parts: (offset, file or bytes)"""
    count = (size + block - 1) // block; ratio = (sector << 23) // block; batlen = -(-8 * (count + (count - 1) // ratio) // M) * M
    head = bytearray(M); head[:8] = b"vhdxfile"; head[8:8 + 22] = "corpus-ntfs".encode("utf-16-le"); fw, dw = uuid.uuid4().bytes_le, uuid.uuid4().bytes_le
    for c in (1, 2): head[c << 16:(c << 16) + 4096] = sealed((b"head" + bytes(4) + struct.pack("<Q", c) + fw + dw + bytes(16) + struct.pack("<HHIQ", 0, 1, M, M)).ljust(4096, b"\0"))
    reg = b"regi" + bytes(4) + struct.pack("<II", 2, 0) + b"".join(uuid.UUID(g).bytes_le + struct.pack("<QII", o, l, 1) for g, o, l in ((BAT, 3 * M, batlen), (META, 2 * M, M)))
    for o in (192 << 10, 256 << 10): head[o:o + (64 << 10)] = sealed(reg.ljust(64 << 10, b"\0"))
    vals = [struct.pack("<II", block, 0), struct.pack("<Q", size), struct.pack("<I", sector), struct.pack("<I", sector), uuid.uuid4().bytes_le]
    meta = bytearray(M); meta[:12] = b"metadata" + struct.pack("<HH", 0, 5); at = 0x10000
    for k, (g, n, fl) in enumerate(ITEMS): meta[32 + 32 * k:64 + 32 * k] = uuid.UUID(g).bytes_le + struct.pack("<IIII", at, n, fl, 0); meta[at:at + n] = vals[k]; at += n
    raw = bytearray(size)
    for o, p in parts: d = p if isinstance(p, (bytes, bytearray)) else open(p, "rb").read(); raw[o:o + len(d)] = d
    assert len(raw) == size
    bat, body = [0] * (batlen // 8), bytearray(); start = 3 * M + batlen
    for k in range(count):
        b = raw[k * block:(k + 1) * block]
        if any(b): bat[k + k // ratio] = start + len(body) | 6; body += b.ljust(block, b"\0")
    with open(path, "xb") as f: f.write(bytes(head) + bytes(M) + bytes(meta) + struct.pack("<%dQ" % len(bat), *bat) + bytes(body))


def sparse(path, chunks):
    """A new file of the chunks in turn that leaves those of zeros out as holes."""
    with open(path, "xb") as f:
        if os.name == "nt": subprocess.run(["fsutil", "sparse", "setflag", os.path.abspath(path)], check=True, stdout=subprocess.DEVNULL)
        for b in chunks:
            if b.count(0) == len(b): f.seek(len(b), 1)
            else: f.write(b)
        f.truncate(f.tell())


def main(a):
    if a[0] == "copy":
        if os.path.exists(a[2]): os.remove(a[2])
        with open(a[1], "rb") as f: return sparse(a[2], iter(lambda: f.read(M), b""))
    if a[0] in ("extract", "disk", "cut"):
        d = Raw(a[1], int(a[3]) if len(a) > 3 else 512) if a[0] == "cut" else Disk(a[1]); o, n = d.partition() if a[0] != "disk" else (0, d.size); h = hashlib.sha256()
        def chunks():
            for k in range(0, n, M): b = d.read(o + k, min(M, n - k)); h.update(b); yield b
        sparse(a[2], chunks())
        print("offset %d bytes %d sector %d sha256 %s" % (o, n, d.sector, h.hexdigest()))
    elif a[0] == "wrap":
        sector = int(a[3]) if len(a) > 3 and a[3] != "bare" else 512; n = os.path.getsize(a[1])
        if n % sector: raise SystemExit("the volume is no whole number of sectors")
        if "bare" in a: return write(a[2], n, sector, [(0, a[1])])
        mbr = bytearray(512); mbr[440:444] = os.urandom(4); mbr[446:462] = struct.pack("<B3sB3sII", 0, b"\xfe\xff\xff", 7, b"\xfe\xff\xff", M // sector, n // sector); mbr[510:] = b"\x55\xaa"
        write(a[2], -(-(M + n) // M) * M + M, sector, [(0, mbr), (M, a[1])])
    else: raise SystemExit(__doc__)


if __name__ == "__main__": main(sys.argv[1:])
