"""Fast-commit area reader: tags and tail crc by the rule of v7.3 ext4_fc_replay_scan (crc32c raw, seed 0, over every tag from
the one after the previous TAIL up to and including the TAIL's fc_tid). usage: fc.py DISK.raw [--jdev JOURNALDEV.raw] [--tags]"""
import struct, subprocess, sys

E2 = "/opt/corpus/e2fsprogs-1.47.4"
NAMES = {1: "ADD_RANGE", 2: "DEL_RANGE", 3: "CREAT", 4: "LINK", 5: "UNLINK", 6: "INODE", 7: "PAD", 8: "TAIL", 9: "HEAD"}

T = []
for i in range(256):
    c = i
    for _ in range(8):
        c = (c >> 1) ^ 0x82F63B78 if c & 1 else c >> 1
    T.append(c)


def crc32c(c, data):
    for b in data:
        c = T[(c ^ b) & 0xFF] ^ (c >> 8)
    return c


def debugfs():
    import shutil, os
    for p in (E2 + "/sbin/debugfs", E2 + "/debugfs/debugfs", E2 + "/bin/debugfs"):
        if os.path.exists(p):
            return p
    return shutil.which("debugfs")


class Area:
    def __init__(self, img, jdev=None):
        self.path = jdev or img
        data = open(self.path, "rb")
        if jdev:
            data.seek(1024 + 24)
            self.bs = 1024 << struct.unpack("<I", data.read(4))[0]
            start = (1024 // self.bs) + 1
            self.phys = lambda n: start if n == 0 else n   # external journal: log block numbers are device blocks
        else:
            data.seek(1024 + 24)
            self.bs = 1024 << struct.unpack("<I", data.read(4))[0]

            def phys(n):
                r = subprocess.run([debugfs(), "-n", "-R", f"bmap <8> {n}", img], capture_output=True, text=True)
                return int(r.stdout.split()[-1])
            self.phys = phys
        self.f = data
        jsb = self.read_phys(self.phys(0))
        assert jsb[:4] == bytes.fromhex("c03b3998"), jsb[:4].hex()
        self.maxlen = struct.unpack(">I", jsb[0x10:0x14])[0]
        n = struct.unpack(">I", jsb[0x54:0x58])[0] or 256
        self.first = self.maxlen - n + 1
        self.n = n
        self.map = {b: self.phys(b) for b in range(self.first, self.maxlen + 1)}

    def read_phys(self, p):
        self.f.seek(p * self.bs)
        return self.f.read(self.bs)

    def block(self, b):
        return bytearray(self.read_phys(self.map[b]))

    def walk(self, edits=None):
        """Yields (block, offset, tag, len, value bytes, crc_so_far_for_a_tail_else_None, stored_crc, tid). edits: [(block, off, bytes)]."""
        crc = 0
        expect = None
        for b in range(self.first, self.maxlen + 1):
            d = self.block(b)
            for eb, eo, ev in edits or []:
                if eb == b:
                    d[eo:eo + len(ev)] = ev
            if expect is None:
                if struct.unpack_from("<H", d, 0)[0] != 9:
                    return
            cur = 0
            while cur <= self.bs - 4:
                tag, ln = struct.unpack_from("<HH", d, cur)
                if tag not in NAMES or ln > self.bs - cur - 4:
                    return
                val = bytes(d[cur + 4:cur + 4 + ln])
                if tag == 9:
                    tid = struct.unpack_from("<I", val, 4)[0]
                    if expect is None:
                        expect = tid
                    elif tid != expect:
                        return
                if tag == 8:
                    crc = crc32c(crc, d[cur:cur + 8])
                    tid, stored = struct.unpack_from("<II", val, 0)
                    yield b, cur, tag, ln, val, crc, stored, tid
                    if tid != expect:
                        return
                    crc = 0
                else:
                    crc = crc32c(crc, d[cur:cur + 4 + ln])
                    yield b, cur, tag, ln, val, None, None, None
                cur += 4 + ln


def describe(tag, val):
    if tag in (3, 4, 5):
        p, i = struct.unpack_from("<II", val, 0)
        return f"parent {p} ino {i} name {val[8:]!r}"
    if tag in (1, 2, 6):
        return f"ino {struct.unpack_from('<I', val, 0)[0]}"
    if tag == 9:
        return f"tid {struct.unpack_from('<I', val, 4)[0]}"
    return ""


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    jdev = None
    if "--jdev" in sys.argv:
        jdev = args.pop()
    a = Area(args[0], jdev)
    print(f"area blocks {a.first}-{a.maxlen} ({a.n}), bs {a.bs}")
    good = bad = 0
    for b, off, tag, ln, val, crc, stored, tid in a.walk():
        if "--tags" in sys.argv:
            print(f"  {b}+{off} {NAMES[tag]} len {ln} {describe(tag, val)}")
        if tag == 8:
            ok = crc == stored
            good += ok
            bad += not ok
            print(f"TAIL block {b} tl offset {off} crc field at {off + 8} tid {tid} stored 0x{stored:08x} rule 0x{crc:08x} {'ok' if ok else 'WRONG'}")
    print(f"tails ok {good}, wrong {bad}")


if __name__ == "__main__":
    main()
