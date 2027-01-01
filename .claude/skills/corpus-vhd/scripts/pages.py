"""Files as 4 KiB pages that are not zero, and the package that vhdlab.exe packs and unpacks (one deflate stream; format in vhdlab/Program.cs)."""
import os, struct, zlib
PAGE = 4096
FULL = bytes(PAGE)


class Image:
    """A file in memory without its zero pages; it may be larger than the machine's memory."""

    def __init__(self, length=0, data=b""):
        self.pages, self.length = {}, length
        if data:
            self.put(0, data)

    def get(self, at, n):
        out = bytearray()
        end = min(at + n, self.length)
        while at < end:
            p, o = divmod(at, PAGE); k = min(PAGE - o, end - at)
            out += self.pages.get(p, FULL)[o:o + k]; at += k
        return bytes(out)

    def put(self, at, data):
        data = memoryview(bytes(data)); i = 0
        while i < len(data):
            p, o = divmod(at + i, PAGE); k = min(PAGE - o, len(data) - i); part = data[i:i + k]
            if k == PAGE and not any(part[:16]) and part == FULL:
                self.pages.pop(p, None)
            else:
                self.pages.setdefault(p, bytearray(PAGE))[o:o + k] = part
            i += k
        self.length = max(self.length, at + len(data))

    def fill(self, at, n):
        """n zero bytes"""
        while n:
            p, o = divmod(at, PAGE); k = min(PAGE - o, n)
            if k == PAGE: self.pages.pop(p, None)
            elif p in self.pages: self.pages[p][o:o + k] = bytes(k)
            at += k; n -= k
            if k == PAGE and n > 1 << 24:                    # a long run: drop pages by key
                a, b = at // PAGE, (at + n) // PAGE
                for q in [q for q in self.pages if a <= q < b]: del self.pages[q]
                at, n = b * PAGE, at + n - b * PAGE
        self.length = max(self.length, at)

    def cut(self, length):
        for p in [p for p in self.pages if p * PAGE >= length]: del self.pages[p]
        p, o = divmod(length, PAGE)
        if o and p in self.pages: self.pages[p][o:] = bytes(PAGE - o)
        self.length = length

    def move(self, at, n, to):
        data = self.get(at, n); self.fill(at, n); self.put(to, data)

    def copy(self):
        i = Image(self.length); i.pages = {p: bytearray(b) for p, b in self.pages.items()}; return i

    def clean(self):
        for p in [p for p, b in self.pages.items() if b == FULL]: del self.pages[p]
        return self

    @classmethod
    def load(cls, path):
        i = cls(os.path.getsize(path))
        with open(path, "rb") as f:
            p = 0
            while b := f.read(1 << 20):
                if b.count(0) != len(b):
                    for o in range(0, len(b), PAGE):
                        s = b[o:o + PAGE]
                        if s.count(0) != len(s): i.pages[p + o // PAGE] = bytearray(s.ljust(PAGE, b"\0"))
                p += (1 << 20) // PAGE
        return i

    def save(self, path):
        self.clean()
        with open(path, "wb") as f:
            if self.length > 1 << 28 and os.name == "nt":     # a sparse file on this host
                import ctypes, msvcrt
                n = ctypes.c_ulong(); ctypes.windll.kernel32.DeviceIoControl(ctypes.c_void_p(msvcrt.get_osfhandle(f.fileno())), 0x900C4, None, 0, None, 0, ctypes.byref(n), None)
            f.truncate(self.length)
            for p in sorted(self.pages):
                f.seek(p * PAGE); f.write(self.pages[p][:min(PAGE, self.length - p * PAGE)])


def pack(out, files):
    """files: {relative name: Image}"""
    z = zlib.compressobj(6, zlib.DEFLATED, -15)
    with open(out, "wb") as f:
        def w(b): f.write(z.compress(b))
        for name, i in sorted(files.items()):
            n = name.encode(); w(struct.pack("<i", len(n)) + n + struct.pack("<q", i.length))
            for p in sorted(i.clean().pages): w(struct.pack("<q", p * PAGE) + bytes(i.pages[p]))
            w(struct.pack("<q", -1))
        w(struct.pack("<i", -1)); f.write(z.flush())


def unpack(path):
    data = memoryview(zlib.decompress(open(path, "rb").read(), -15)); at = 0; out = {}
    while (n := struct.unpack_from("<i", data, at)[0]) >= 0:
        name = bytes(data[at + 4:at + 4 + n]).decode(); at += 4 + n; i = Image(struct.unpack_from("<q", data, at)[0]); at += 8
        while (p := struct.unpack_from("<q", data, at)[0]) >= 0:
            i.pages[p // PAGE] = bytearray(data[at + 8:at + 8 + PAGE]); at += 8 + PAGE
        at += 8; out[name] = i
    return out
