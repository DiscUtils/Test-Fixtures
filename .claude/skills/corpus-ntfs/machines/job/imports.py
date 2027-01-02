"""What a program asks of Windows, and whether given DLLs offer it.

  imports.py job.exe                         subsystem version and imports
  imports.py job.exe KERNEL32.DLL ADVAPI32.DLL   also: every import must be exported by the DLL of that name

Exit code 1: a wrong subsystem version, an import from another DLL, or an import that is not exported.
"""
import os, struct, sys


class Pe:
    def __init__(self, path):
        self.d = d = open(path, "rb").read()
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        assert d[:2] == b"MZ" and d[pe:pe + 4] == b"PE\0\0", path + ": not a PE file"
        self.machine, n = struct.unpack_from("<HH", d, pe + 4)
        size = struct.unpack_from("<H", d, pe + 20)[0]
        o = pe + 24
        assert struct.unpack_from("<H", d, o)[0] == 0x10B, path + ": not 32-bit"
        self.os = struct.unpack_from("<HH", d, o + 40)
        self.subsystem = struct.unpack_from("<HH", d, o + 48)
        self.kind = struct.unpack_from("<H", d, o + 68)[0]
        self.dirs = [struct.unpack_from("<II", d, o + 96 + 8 * i) for i in range(2)]
        self.sections = [struct.unpack_from("<IIII", d, o + size + 40 * i + 8) for i in range(n)]

    def off(self, rva):
        for vsize, va, rsize, raw in self.sections:
            if va <= rva < va + max(vsize, rsize):
                return rva - va + raw
        raise ValueError(hex(rva))

    def text(self, rva):
        o = self.off(rva)
        return self.d[o:self.d.index(b"\0", o)].decode("ascii")

    def imports(self):
        out, o = {}, self.off(self.dirs[1][0])
        while True:
            look, _, _, name, first = struct.unpack_from("<IIIII", self.d, o)
            if not name:
                return out
            t, names = self.off(look or first), []
            while (v := struct.unpack_from("<I", self.d, t)[0]):
                names.append("#%d" % (v & 0xFFFF) if v >> 31 else self.text(v + 2))
                t += 4
            out.setdefault(self.text(name).upper(), []).extend(names)
            o += 20

    def exports(self):
        o = self.off(self.dirs[0][0])
        n, _, names = struct.unpack_from("<III", self.d, o + 24)
        t = self.off(names)
        return {self.text(struct.unpack_from("<I", self.d, t + 4 * i)[0]) for i in range(n)}


exe, bad = Pe(sys.argv[1]), 0
print("machine %04x, OS %d.%d, subsystem %d version %d.%d" % (exe.machine, *exe.os, exe.kind, *exe.subsystem))
if exe.machine != 0x14C or exe.subsystem > (4, 0) or exe.os > (4, 0):
    print("BAD: does not suit NT 4.0"); bad = 1
imports = exe.imports()
for dll, names in sorted(imports.items()):
    print(dll, len(names), " ".join(sorted(names)))
if set(imports) - {"KERNEL32.DLL", "ADVAPI32.DLL"}:
    print("BAD: another DLL"); bad = 1
for path in sys.argv[2:]:
    dll = os.path.basename(path).upper()
    missing = sorted(set(imports.get(dll, [])) - Pe(path).exports())
    print(dll, "lacks: " + " ".join(missing) if missing else "exports all of them")
    bad |= bool(missing)
sys.exit(bad)
