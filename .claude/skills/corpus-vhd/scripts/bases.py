"""The disks as their writers make them, before any edit: steps for vhdlab.exe (Windows Server 2025, virtdisk) and for qemu-img and vhd-util.
A step's seed is the name of the fixture. bases.py OUT writes steps.jsonl and holds/*.jsonl for the machine."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../../tools/corpus/common"))
K, M, G, T = 1 << 10, 1 << 20, 1 << 30, 1 << 40
KB2 = 2 * M
WIN, HOLD, OPEN = {}, {}, {}


def win(name, *steps): WIN[name] = steps
def w(file, at, n, who="/image"): return ["write", file, at, n, None, who]
def every(file, at, step, size, count, who="/image"): return ["every", file, at, step, size, count, None, who]
def vhd(file, size, block=KB2, fixed=0): return ["create", file, size, 0 if fixed else block, 512, 0, fixed]
def vhdx(file, size, block=M, sector=512, physical=4096): return ["create", file, size, block, sector, physical, 0]
def child(file, parent, block=0, physical=0): return ["child", file, parent, block, physical]


# ---- VHD
win("vhd-val-first-write-order", vhd("disk.vhd", 12 * M), w("disk.vhd", 10 * M, M), w("disk.vhd", 2 * M, 2 * M), w("disk.vhd", 6 * M, 64 * K))
win("vhd-val-child-unwritten", vhd("parent.vhd", 8 * M), w("parent.vhd", 0, M, "/parent"), w("parent.vhd", 6 * M, 2 * M, "/parent"), child("disk.vhd", "parent.vhd"))
win("vhd-val-bat-009", vhd("disk.vhd", 8 * M - 512), w("disk.vhd", 0, 64 * K), w("disk.vhd", 6 * M, 2 * M - 512))
win("vhd-val-bat-015", vhd("disk.vhd", 4 * M, 512 * K), w("disk.vhd", 0, 512 * K), w("disk.vhd", M, 256 * K), w("disk.vhd", 3584 * K, 512 * K))
win("vhd-dmg-bat-024", vhd("disk.vhd", 96 * M, 512 * K), w("disk.vhd", 0, 512 * K), w("disk.vhd", 65 * M, 512 * K))
win("vhd-val-bat-025", vhd("parent.vhd", 4 * M), w("parent.vhd", 0, 4 * M, "/parent"), child("disk.vhd", "parent.vhd", 512 * K), w("disk.vhd", M, 64 * K), w("disk.vhd", 3 * M, 512 * K))
win("vhd-dmg-bat-029", vhd("disk.vhd", 128 * M, 512 * K), w("disk.vhd", 0, M))
win("vhd-val-child-sectors", vhd("parent.vhd", 4 * M), w("parent.vhd", 0, 4 * M, "/parent"), child("disk.vhd", "parent.vhd"),
    every("disk.vhd", 0, 4096, 1024, 256), every("disk.vhd", 1536, 4096, 512, 256), ["zero", "disk.vhd", 2 * M, 64 * K])
win("vhd-val-bitmap-006", vhd("disk.vhd", 4 * M, 512 * K), w("disk.vhd", 0, 512 * K))
win("vhd-chk-footer-007", vhd("disk.vhd", 4 * M, fixed=1), w("disk.vhd", 0, 4 * M))
win("vhd-val-footer-019", vhd("disk.vhd", 4 * M, fixed=1), w("disk.vhd", 0, M), w("disk.vhd", 3 * M, M))
win("vhd-val-parent-001", ["mkdir", "old"], vhd("old/parent.vhd", 8 * M), w("old/parent.vhd", 0, 2 * M, "/parent"), child("old/disk.vhd", "old/parent.vhd"), w("old/disk.vhd", 4 * M, 64 * K),
    ["move", "old/parent.vhd", "parent.vhd"], ["move", "old/disk.vhd", "disk.vhd"])
win("vhd-val-parent-003", ["mkdir", "base"], ["mkdir", "child"], vhd("base/parent.vhd", 8 * M), w("base/parent.vhd", 0, 2 * M, "/parent"), child("child/disk.vhd", "base/parent.vhd"), w("child/disk.vhd", 4 * M, 64 * K))
win("vhd-val-parent-005", vhd("grund-\u00e9\u00e0\u00fc-\u0416\u03a9.vhd", 8 * M), w("grund-\u00e9\u00e0\u00fc-\u0416\u03a9.vhd", 0, 2 * M, "/parent"), child("disk.vhd", "grund-\u00e9\u00e0\u00fc-\u0416\u03a9.vhd"), w("disk.vhd", 4 * M, 64 * K))
for n in ("vhd-chk-parent-009", "vhd-val-parent-010", "vhd-val-parent-025"):
    win(n, vhd("parent.vhd", 8 * M), w("parent.vhd", 0, 2 * M, "/parent"), child("disk.vhd", "parent.vhd"), w("disk.vhd", 4 * M, 64 * K))
win("vhd-val-parent-014", vhd("base.vhd", 4 * M), w("base.vhd", 0, 2 * M, "/base"), child("middle.vhd", "base.vhd"), w("middle.vhd", 256 * K, 512 * K, "/middle"), child("disk.vhd", "middle.vhd"),
    w("disk.vhd", 512 * K, 512 * K))
win("vhd-val-parent-016", vhd("parent.vhd", 4 * M, fixed=1), w("parent.vhd", 0, 4 * M, "/parent"), child("disk.vhd", "parent.vhd"), w("disk.vhd", M, 64 * K))
win("vhd-val-size-001", vhd("disk.vhd", 160 * G), w("disk.vhd", 0, 64 * K), w("disk.vhd", 160 * G - M, M))
win("vhd-val-size-004", vhd("disk.vhd", 8 * M), w("disk.vhd", 6 * M, 2 * M), ["resize", "disk.vhd", 16 * M, 0], w("disk.vhd", 14 * M, 2 * M))
win("vhd-val-size-009", vhd("disk.vhd", 5 * G), w("disk.vhd", 0, 64 * K), w("disk.vhd", G, 64 * K), w("disk.vhd", 5 * G - M, M))

win("vhd-dmg-bat-022", vhd("disk.vhd", 8 * M), w("disk.vhd", 0, 2 * M), w("disk.vhd", 4 * M, 2 * M))

# ---- open writers: {file: (size, runs of content, target options)} for qemu-img, and lines of shell for vhd-util
def qemu(name, size, *runs, fmt="vpc", options="subformat=dynamic,force_size=on"): OPEN[name] = {"size": size, "runs": runs, "fmt": fmt, "options": options}
three = [(0, 2 * M), (2 * M, M), (6 * M, 2 * M)]
for n in "vhd-val-bat-001 vhd-val-bat-006 vhd-chk-footer-006 vhd-dmg-footer-008 vhd-dmg-footer-009 vhd-dmg-footer-018 vhd-chk-header-001 vhd-chk-header-002".split(): qemu(n, 8 * M, *three)
qemu("vhd-grd-bat-023", 8 * M, (0, 2 * M), (2 * M, M))
qemu("vhd-dmg-bat-028", 8 * M, (0, 6 * M))
qemu("vhd-dmg-footer-010", 7 * M, (0, 2 * M), (6 * M, M))
fixed = "subformat=fixed,force_size=on"
qemu("vhd-chk-footer-001", 4 * M, (0, 4 * M), options=fixed); qemu("vhd-val-footer-014", 4 * M, (0, 4 * M), options=fixed); qemu("vhd-val-footer-015", 4 * M, (0, 4 * M), options=fixed)
qemu("vhdx-val-region-009", 16 * M, (0, M), (9 * M, M), fmt="vhdx", options="subformat=dynamic,block_size=1M")
for n in ("vhd-val-parent-008", "vhd-dmg-parent-019", "vhd-grd-parent-015"): qemu(n, 8 * M, (0, 2 * M, "/parent"))
SHELL = """
cd "$WORK/vhd-val-bat-008"; $VHDUTIL create -n disk.vhd -s 8 -S 32
cd "$WORK/vhd-dmg-bitmap-009"; $VHDUTIL create -n disk.vhd -s 8; $VHDUTIL fill -n disk.vhd; $VHDUTIL set -n disk.vhd -f marker -v 1
cd "$WORK/vhd-val-parent-008"; mv disk.vhd parent.vhd; $VHDUTIL snapshot -n disk.vhd -p parent.vhd
cd "$WORK/vhd-dmg-parent-019"; mv disk.vhd parent.vhd; $VHDUTIL snapshot -n disk.vhd -p parent.vhd
$QEMU convert -f raw -O vpc -o subformat=dynamic,force_size=on another.raw second.vhd; rm another.raw
cd "$WORK/vhd-chk-parent-009"; cp ../vhd-dmg-parent-019/second.vhd other.vhd
cd "$WORK/vhd-grd-parent-015"; mv disk.vhd base.vhd; $VHDUTIL snapshot -n other.vhd -p base.vhd; $VHDUTIL snapshot -e -n disk.vhd -p other.vhd; $VHDUTIL modify -n other.vhd -p disk.vhd; echo "loop: $?"; rm base.vhd
"""

# ---- VHDX, one disk
two = lambda n, size=8 * M: win(n, vhdx("disk.vhdx", size), w("disk.vhdx", 0, M), w("disk.vhdx", 2 * M, M))
win("vhdx-val-block-1m", vhdx("disk.vhdx", 16 * M), w("disk.vhdx", 0, M), w("disk.vhdx", 3 * M, M), w("disk.vhdx", 7 * M, 64 * K), w("disk.vhdx", 15 * M, M))
for n in ("vhdx-val-bat-002 vhdx-val-bat-015 vhdx-val-bat-031 vhdx-chk-bat-020 vhdx-dmg-bat-017 vhdx-val-header-002 vhdx-dmg-header-003 vhdx-chk-header-005 vhdx-val-ident-002 vhdx-dmg-ident-005 "
          "vhdx-chk-metadata-006 vhdx-val-metadata-007 vhdx-val-metadata-012 vhdx-dmg-metadata-015 vhdx-dmg-metadata-024 vhdx-val-metadata-029 vhdx-val-metadata-030 vhdx-val-metadata-008 vhdx-val-metadata-025 vhdx-dmg-region-001 "
          "vhdx-chk-region-003 vhdx-val-region-007 vhdx-chk-region-008 vhdx-val-region-010 vhdx-dmg-region-012").split():
    two(n)
win("vhdx-val-bat-008", vhdx("disk.vhdx", 4112 * M), w("disk.vhdx", 4095 * M, 3 * M))
win("vhdx-val-bat-009", vhdx("disk.vhdx", 4112 * M, sector=4096), w("disk.vhdx", 4095 * M, 3 * M))
win("vhdx-val-bat-010", vhdx("parent.vhdx", 4160 * M), w("parent.vhdx", 4097 * M, M, "/parent"), child("disk.vhdx", "parent.vhdx", M), w("disk.vhdx", 4097 * M, 4096))
win("vhdx-val-bat-012", vhdx("disk.vhdx", 8 * M - 512), w("disk.vhdx", 0, M), w("disk.vhdx", 7 * M, M - 512))
win("vhdx-val-bat-013", vhdx("disk.vhdx", 4 * M), *[w("disk.vhdx", b * M, M) for b in (2, 0, 3, 1)])
win("vhdx-val-bat-026", vhdx("disk.vhdx", 4033 * 64 * 64 * M + 0, 64 * M), w("disk.vhdx", 4033 * 64 * 64 * M - 64 * K, 64 * K))
win("vhdx-val-bat-030", vhdx("disk.vhdx", 16 * M), w("disk.vhdx", 0, M), w("disk.vhdx", 3 * M, M), w("disk.vhdx", 12 * M, M), ["resize", "disk.vhdx", 8 * M, 1])
win("vhdx-val-ident-006", vhdx("disk.vhdx", 8 * M), w("disk.vhdx", 0, M), ["bytes", "disk.vhdx", 7 * M, "C:/corpus/inner-1m.vhd"])
win("vhdx-val-metadata-003", vhdx("disk.vhdx", 8 * M), w("disk.vhdx", 0, M), ["resize", "disk.vhdx", 16 * M, 0], w("disk.vhdx", 15 * M, M))
win("vhdx-val-metadata-020", vhdx("disk.vhdx", 64 * T, 32 * M), w("disk.vhdx", 0, 64 * K), w("disk.vhdx", 5 * G, 64 * K), w("disk.vhdx", 3 * T, 64 * K), w("disk.vhdx", 64 * T - 64 * K, 64 * K))
win("vhdx-val-metadata-021", vhdx("disk.vhdx", 8 * M, sector=4096), w("disk.vhdx", 0, M), w("disk.vhdx", 3 * M, 4096), w("disk.vhdx", 7 * M, M))

# ---- VHDX chains
pair = lambda n, *more: win(n, vhdx("parent.vhdx", 8 * M), w("parent.vhdx", 0, M, "/parent"), w("parent.vhdx", 3 * M, M, "/parent"), child("disk.vhdx", "parent.vhdx", M), *more)
pair("vhdx-val-bat-004")
for n in "vhdx-chk-parent-001 vhdx-val-parent-004 vhdx-val-parent-008 vhdx-val-parent-018 vhdx-val-parent-019".split(): pair(n, w("disk.vhdx", 5 * M, 64 * K))
pair("vhdx-val-parent-017", w("disk.vhdx", 5 * M, M))
pair("vhdx-dmg-parent-006", w("disk.vhdx", 5 * M, 64 * K), w("parent.vhdx", 6 * M, M, "/parent, written later"))
win("vhdx-val-child-sectors", vhdx("parent.vhdx", 8 * M, physical=512), w("parent.vhdx", 0, 6 * M, "/parent"), child("disk.vhdx", "parent.vhdx", M, 512),
    every("disk.vhdx", M, 4096, 1536, 256), every("disk.vhdx", 3 * M + 2560, 4096, 1536, 256), w("disk.vhdx", 5 * M, M))
win("vhdx-val-bat-005", vhdx("parent.vhdx", 8 * M), w("parent.vhdx", 0, 2 * M, "/parent"), child("disk.vhdx", "parent.vhdx", M), w("disk.vhdx", M, 64 * K))
win("vhdx-val-bat-006", vhdx("parent.vhdx", 8 * M), w("parent.vhdx", 0, 4 * M, "/parent"), child("disk.vhdx", "parent.vhdx", M), w("disk.vhdx", 2 * M, M), w("disk.vhdx", 3 * M, 64 * K))
win("vhdx-dmg-bat-021", vhdx("parent.vhdx", 8 * M), w("parent.vhdx", 0, 4 * M, "/parent"), child("disk.vhdx", "parent.vhdx", 2 * M), w("disk.vhdx", 0, 64 * K))
win("vhdx-val-bitmap-003", vhdx("parent.vhdx", 8 * M, sector=4096), w("parent.vhdx", 0, 2 * M, "/parent"), child("disk.vhdx", "parent.vhdx", M), every("disk.vhdx", 0, 32 * K, 12 * K, 32))
win("vhdx-val-bitmap-004", vhdx("parent.vhdx", 32 * M, 32 * M, physical=512), w("parent.vhdx", 0, 32 * M, "/parent"), child("disk.vhdx", "parent.vhdx", 32 * M, 512), every("disk.vhdx", 0, 1024, 512, 32 * K))
U = "grund-\u00e9\u00e0-\u0416\u03a9-\U0001d11e.vhdx"
win("vhdx-val-parent-005", vhdx(U, 8 * M), w(U, 0, M, "/parent"), child("disk.vhdx", U, M), w("disk.vhdx", 5 * M, 64 * K))
win("vhdx-val-parent-009", ["mkdir", "base"], ["mkdir", "child"], vhdx("base/parent.vhdx", 8 * M), w("base/parent.vhdx", 0, M, "/parent"), child("child/disk.vhdx", "base/parent.vhdx", M), w("child/disk.vhdx", 5 * M, 64 * K),
    vhdx("child/parent.vhdx", 8 * M), w("child/parent.vhdx", 0, M, "/another disk"))
win("vhdx-val-parent-012", vhdx("base.vhdx", 8 * M), w("base.vhdx", 0, 3 * M, "/base"), child("middle.vhdx", "base.vhdx", M), w("middle.vhdx", M, 512 * K, "/middle"), w("middle.vhdx", 4 * M, M, "/middle"),
    child("disk.vhdx", "middle.vhdx", M), w("disk.vhdx", M + 256 * K, 512 * K), w("disk.vhdx", 6 * M, M))
win("vhdx-val-parent-014", vhdx("parent.vhdx", 64 * M, 32 * M), w("parent.vhdx", 0, 2 * M, "/parent"), w("parent.vhdx", 40 * M, 2 * M, "/parent"), child("disk.vhdx", "parent.vhdx", M), w("disk.vhdx", 41 * M, 64 * K), w("disk.vhdx", 60 * M, M))
win("vhdx-val-parent-015", vhdx("parent.vhdx", 16 * M), w("parent.vhdx", 0, M, "/parent"), w("parent.vhdx", 7 * M, 2 * M, "/parent"), child("disk.vhdx", "parent.vhdx", M), w("disk.vhdx", 3 * M, M), w("disk.vhdx", 7 * M + 512 * K, 4096),
    w("disk.vhdx", 12 * M, 64 * K), ["resize", "disk.vhdx", 8 * M - 256 * K, 1])
win("vhdx-val-parent-020", vhdx("parent.vhdx", 8 * M), w("parent.vhdx", 0, M, "/parent"), w("parent.vhdx", 7 * M, M, "/parent"), child("disk.vhdx", "parent.vhdx", M), ["resize", "disk.vhdx", 10 * M, 0], w("disk.vhdx", 5 * M, 64 * K))

# ---- a parent on another drive: Windows then writes the full path and no relative one. machine.ps1 gives the machine a drive X: for it
import importlib.util
spec = importlib.util.spec_from_file_location("lay_out", os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../../tools/corpus/common/lay-out.py")); lay_out = importlib.util.module_from_spec(spec); spec.loader.exec_module(lay_out)
FULL = {f"{cat}-val-parent-{n}": lay_out.filled("X:\\corpus-full-path", f"base/parent.{cat}", 400, "utf-16-le", "")[1] for cat, n in (("vhd", "002"), ("vhdx", "010"))}
def far(name, ext, make, *writes):
    p = FULL[name]; win(name, ["mkdir", p.rpartition("\\")[0]], make(p, 8 * M), *(w(p, at, n, "/parent") for at, n in writes), child(f"disk.{ext}", p, M if ext == "vhdx" else 0), w(f"disk.{ext}", 4 * M, 64 * K), ["mkdir", "base"], ["copy", p, f"base/parent.{ext}"])
far("vhd-val-parent-002", "vhd", vhd, (0, 2 * M)); far("vhdx-val-parent-010", "vhdx", vhdx, (0, M), (3 * M, M))

# ---- the base of the log cases, and disks whose log Windows itself leaves pending when the machine loses its power
win("vhdx-log-base", vhdx("disk.vhdx", 8 * M), w("disk.vhdx", 0, M), w("disk.vhdx", M, M), w("disk.vhdx", 2 * M, M), w("disk.vhdx", 7 * M, M))
def hold(name, size, *blocks): win(name, vhdx("disk.vhdx", size)); HOLD[name] = [["write", b * M, n, None, "/image"] for b, n in blocks]
hold("vhdx-val-log-001", 8 * M, (0, M))
hold("vhdx-val-log-002", 1024 * M, (600, M), (0, M), (1, M))
hold("vhdx-val-log-007", 512 * M, *[(b, 4096) for b in range(128)])
hold("vhdx-val-log-014", 1024 * M, (0, M), (511, M))
hold("vhdx-val-log-035", 512 * M, *[(b, 4096) for b in range(200)])

def inner_disks():
    """(a small dynamic disk of another size, to lie at the start of a fixed disk; a fixed disk of 1 MiB with its footer, to lie at the end of a VHDX's disk)"""
    import struct
    import content, forms as f
    ft = bytearray(f.fixed_footer(M, "inner dynamic")); struct.pack_into(">Q", ft, 16, 512); struct.pack_into(">I", ft, 60, 3); struct.pack_into(">I", ft, 64, f.vhdsum(ft, 64))
    h = bytearray(1024); h[:8] = b"cxsparse"; struct.pack_into(">QQIII", h, 8, 2**64 - 1, 1536, 0x10000, 1, 2 * M); struct.pack_into(">I", h, 36, f.vhdsum(h, 36))
    b = content.stream("vhdx-val-ident-006", "/inner disk", 0, M - 512, 2)
    return bytes(ft) + bytes(h) + b"\xff" * 512 + bytes(ft), b + f.fixed_footer(len(b), "inner")


def open_writers(out, only=()):
    """raw files with the content, then qemu-img and vhd-util in WSL; only: these disks, the others stay"""
    import subprocess
    import content
    import shutil
    for old in os.listdir(out):
        if os.path.isdir(f"{out}/{old}") and (not only or old in only): shutil.rmtree(f"{out}/{old}")
    lines = []; extra = {"vhd-val-bat-008": {}, "vhd-dmg-bitmap-009": {}, "vhd-chk-parent-009": {}}
    for name, d in {**OPEN, **extra}.items():
        if only and name not in only: continue
        os.makedirs(f"{out}/{name}", exist_ok=True)
        if not d: continue
        parts = [(at, content.stream(name, who[0] if who else "/image", at, n, 2)) for at, n, *who in d["runs"]]
        if name == "vhd-val-footer-014": parts.append((0, open(f"{out}/inner.vhd", "rb").read()))
        if name == "vhd-val-footer-015": parts.append((0, b"vhdxfile"))
        def raw(file, parts):
            with open(f"{out}/{name}/{file}", "wb") as f:
                f.truncate(d["size"])
                for at, b in parts: f.seek(at); f.write(b)
        raw("disk.raw", parts)
        if name == "vhd-dmg-parent-019": raw("another.raw", [(0, content.stream(name, "/another disk", 0, 2 * M, 2))])
        ext = "vhd" if d["fmt"] == "vpc" else "vhdx"
        lines.append(f'cd "$WORK/{name}"; $QEMU convert -f raw -O {d["fmt"]} -o {d["options"]} disk.raw disk.{ext}; rm disk.raw')
    full = os.path.abspath(out).replace("\\", "/"); wsl = "/mnt/" + full[0].lower() + full[2:]
    sh = f'set -e\nexport WORK={wsl}\nQEMU=/opt/corpus/tools/qemu-11.2.0/bin/qemu-img\nVHDUTIL=/home/$USER/corpus-vhd/tools/blktap-v4.0.8/bin/vhd-util\n' + "\n".join(lines) + "\n" + "\ncd ".join(["", *(p for p in SHELL.split("\ncd ")[1:] if not only or p.split('"')[1].split("/")[1] in only)])
    open(out + "/open.sh", "w", newline="\n").write(sh)
    r = subprocess.run(["wsl.exe", "-d", "Ubuntu", "--", "bash", wsl + "/open.sh"], capture_output=True, text=True, creationflags=0x08000000); print(r.stdout[-600:], r.stderr[-600:], "exit", r.returncode)


if __name__ == "__main__":
    out = sys.argv[1]
    if len(sys.argv) > 3: open_writers(sys.argv[2], sys.argv[3:]); sys.exit()      # bases.py OUT OPEN NAME ...: only these disks of the open writers
    os.makedirs(out + "/holds", exist_ok=True)
    def fix(s, name): return [name if x is None else x for x in s]
    with open(out + "/steps.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for name, steps in WIN.items():
            f.write(json.dumps(["dir", name]) + "\n"); f.writelines(json.dumps(fix(s, name)) + "\n" for s in steps)
    for name, steps in HOLD.items():
        open(f"{out}/holds/{name}.jsonl", "w", newline="\n").writelines(json.dumps(fix(s, name)) + "\n" for s in steps)
    first, last = inner_disks(); open(out + "/inner-1m.vhd", "wb").write(last)
    if len(sys.argv) > 2: os.makedirs(sys.argv[2], exist_ok=True); open(sys.argv[2] + "/inner.vhd", "wb").write(first); open_writers(sys.argv[2])
    print(len(WIN), "disks or chains,", len(HOLD), "held")
