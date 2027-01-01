#!/usr/bin/env python3
"""Tests for the image store's two forms (fixturelib.kept and what reads through it, seekzstd.py, store-pack.py, publish.py's use of a
packed file, verify-manifest.py). Run: python tools/corpus/common/tests/fixture/test_store.py   (exit 1 on a failed expectation; the parts
that need a zstd package or qemu-img are skipped, and said, without it)"""
import hashlib
import importlib.util
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import fixturelib as fl  # noqa: E402
import publish  # noqa: E402
import seekzstd  # noqa: E402

checks = failures = 0


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}" + (f": {detail}" if detail != "" else ""))


def fails(fn, *a):
    try:
        fn(*a)
    except (fl.Fatal, ValueError) as e:
        return str(e)
    return ""


def tool(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), COMMON / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sp = tool("store-pack")
try:
    seekzstd.decompressor()
except ValueError as e:
    print(f"test_store: skipped: {e}")
    sys.exit(0)

rnd = random.Random(7)
DATA = b"vhdxfile" + bytes(3 << 20) + rnd.randbytes(5 << 20) + bytes(2 << 20) + b"end"   # three frames


def manifest(folder, slug, data=DATA, **more):
    e = {"file": f"{slug}-img0.vhdx", "role": "image", "container": "vhdx", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), **more}
    (folder / f"{slug}.manifest.json").write_text(json.dumps({"fixture": slug, "images": [e]}), encoding="utf-8")
    return e


def run(*argv):
    r = subprocess.run([sys.executable, str(COMMON / "store-pack.py"), "tst", *map(str, argv)], capture_output=True, text=True)
    return r.returncode, r.stdout.strip().splitlines(), r.stderr


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    store, mans, out = tmp / "store" / "tst", tmp / "m", tmp / "out"
    for d in (store, mans, out):
        d.mkdir(parents=True)
    where = ("--store", store, "--manifests", mans)

    def image(slug, data=DATA, age=7200):
        p = store / f"{slug}-img0.vhdx"
        p.write_bytes(data)
        os.utime(p, (time.time() - age,) * 2)
        return p

    # ---- pack
    a = image("tst-a")
    entry = manifest(mans, "tst-a")
    manifest(mans, "tst-young")
    image("tst-young", age=60)
    image("tst-nobody")
    manifest(mans, "tst-other", DATA)
    other = image("tst-other", DATA[:-1] + b"X")
    manifest(mans, "tst-short", DATA)
    image("tst-short", DATA[:-1])
    (mans / "tst-new.manifest.json").write_text(json.dumps({"images": [{"file": "tst-new-img0.vhdx", "bytes": "<fill: x>", "sha256": "<fill: x>"}]}))
    image("tst-new")
    before = sorted((p.name, p.stat().st_mtime_ns) for p in store.iterdir())
    code, said, err = run(*where, "--dry-run")
    check("a dry run changes nothing", sorted((p.name, p.stat().st_mtime_ns) for p in store.iterdir()) == before)
    check("a dry run counts", code == 1 and said[-1].startswith("store-pack tst: 2 to pack") and "left: manifest 2, differs 1, young 1" in said[-1], (code, said, err))
    code, said, err = run(*where)
    check("packs what its manifest describes, nothing else", sorted(p.name for p in store.iterdir()) ==
          ["tst-a-img0.vhdx.zst", "tst-new-img0.vhdx", "tst-nobody-img0.vhdx", "tst-other-img0.vhdx", "tst-short-img0.vhdx", "tst-young-img0.vhdx"], sorted(p.name for p in store.iterdir()))
    check("says so in one line, and names what differs", code == 1 and len(said) == 3 and said[-1].startswith("store-pack tst: 1 packed") and "manifest 2, differs 2, young 1" in said[-1], (code, said, err))
    check("a file of another hash is not touched", other.read_bytes() == DATA[:-1] + b"X")
    code, said, _ = run(*where, "--slug", "tst-young")
    check("--slug packs a new image", code == 0 and not (store / "tst-young-img0.vhdx").exists() and said[-1].startswith("store-pack tst: 1 packed"), said)
    code, said, _ = run(*where, "--slug", "tst-a")
    check("a second run finds nothing to do", code == 0 and said[-1].startswith("store-pack tst: 0 packed"), said)

    # ---- both forms read the same
    zst = store / "tst-a-img0.vhdx.zst"
    check("kept: the packed file, by the plain name", fl.kept(a) == zst and fl.is_kept(a) and not fl.is_kept(store / "x.vhdx"))
    check("size and hash are the plain file's", (fl.kept_bytes(a), fl.sha256_file(a)) == (entry["bytes"], entry["sha256"]))
    check("the bytes too", b"".join(fl.kept_content(a)) == DATA)
    check("kept_files: plain names, each once", [p.name for p in fl.kept_files(store, "tst-a-img*")] == [a.name] and len(fl.kept_files(store, "*.vhdx")) == 6)
    verify = lambda: fl.verify_manifest(mans / "tst-a.manifest.json", store)  # noqa: E731
    check("verify-manifest reads it", verify() == [], verify())
    if shutil.which("zstd"):
        check("plain zstd -d gives the file", subprocess.run(["zstd", "-dcq", str(zst)], capture_output=True).stdout == DATA)

    # ---- stopped and started again
    a.write_bytes(DATA)
    os.utime(a, (time.time() - 7200,) * 2)
    stamp = zst.stat().st_mtime_ns
    (store / "tst-gone-img0.vhdx.packed").write_bytes(b"x")
    run(*where, "--slug", "tst-a")
    check("a plain file whose .zst is right is only deleted", not a.exists() and zst.stat().st_mtime_ns == stamp)
    gone = store / "tst-gone-img0.vhdx"
    check("a file set aside is a plain file again", gone.is_file() and not gone.with_name(gone.name + ".packed").exists())
    gone.unlink()
    a.write_bytes(DATA)
    good = zst.read_bytes()
    for name, packed in (("wrong", good[:-1000]), ("right", good)):   # stopped between setting aside and deleting
        os.replace(a, a.with_name(a.name + ".packed"))
        zst.write_bytes(packed)
        run(*where, "--slug", "tst-a")
        check(f"one set aside beside a {name} .zst goes only after a right one was compared", not a.exists() and not a.with_name(a.name + ".packed").exists()
              and fl.sha256_file(a) == entry["sha256"], [p.name for p in store.iterdir()])
        a.write_bytes(DATA)
    a.unlink()
    (tmp / "finished").write_text("tst-listed\n\n")
    for s in ("tst-listed", "tst-not"):
        (store / f"{s}-img0.vhdx").write_bytes(DATA)
        manifest(mans, s)
        os.utime(store / f"{s}-img0.vhdx", (1, 1))
    code, said, _ = run(*where, "--list", tmp / "finished", "--verbose")
    check("--list packs only what the file names, with a line each", code == 0 and said[0] == "packed tst-listed-img0.vhdx" and (store / "tst-not-img0.vhdx").is_file()
          and not (store / "tst-listed-img0.vhdx").exists(), said)
    check("again: one that is packed is no error", run(*where, "--list", tmp / "finished")[0] == 0)
    (tmp / "finished").write_text("tst-listed\ntst-none\n")
    code, said, err = run(*where, "--list", tmp / "finished")
    check("a fixture in the list without an image is said, and nothing is packed", code == 2 and "tst-none" in err and not said, (said, err))
    (store / "tst-not-img0.vhdx").unlink()
    (store / "tst-listed-img0.vhdx.zst").unlink()
    for s in ("tst-listed", "tst-not"):
        (mans / f"{s}.manifest.json").unlink()
    os.replace(zst, store / "keep")
    a.write_bytes(DATA)
    zst.write_bytes((store / "keep").read_bytes()[:-1000])
    code, said, _ = run(*where, "--slug", "tst-a")
    check("a damaged .zst beside the plain file is made again", code == 0 and not a.exists() and fl.sha256_file(a) == entry["sha256"], said)
    with open(image("tst-a"), "rb"):
        code, said, _ = run(*where, "--slug", "tst-a")
        check("a file that a program has open stays", a.exists() and "open 1" in said[-1], said)
    run(*where, "--slug", "tst-a")
    check("and goes at the next run", not a.exists() and fl.is_kept(a))
    check("two manifests that differ describe nothing", sp.described([mans])["tst-a-img0.vhdx"] == (entry["bytes"], entry["sha256"]))
    (mans / "tst-b.manifest.json").write_text(json.dumps({"images": [dict(entry, sha256="0" * 64)]}))
    check("two manifests that differ: left", sp.described([mans])["tst-a-img0.vhdx"] is None and sp.pack(a, None, 1)[0] == "manifest")
    (mans / "tst-b.manifest.json").unlink()

    # ---- damage is said
    good = zst.read_bytes()
    for what, bad in (("cut off", good[:-5000]), ("cut off in the table", good[:-3]), ("a changed byte", good[:4 << 20] + bytes([good[4 << 20] ^ 1]) + good[(4 << 20) + 1:]), ("empty", b"")):
        zst.write_bytes(bad)
        check(f"{what}: reading fails and says that it is damaged", "damaged" in fails(fl.sha256_file, a), fails(fl.sha256_file, a))
        check(f"{what}: verify-manifest names it", [c for c, _ in verify()] and set(c for c, _ in verify()) <= {"zst-read", "image-bytes", "image-sha256"}, verify())
        check(f"{what}: unpack_image fails and leaves nothing", "damaged" in fails(fl.unpack_image, a, tmp / "u" / "x.dd") and not list((tmp / "u").iterdir()))
    seekzstd.compress(str(other), str(zst), 8, 4 << 20, 2)
    check("a sound .zst of another image: the wrong hash is said", [c for c, _ in verify()] == ["image-sha256"], verify())
    zst.write_bytes(good)

    # ---- the release asset is the packed file, and a new image replaces both forms
    state, pub, why = publish.prepare(entry, "tst-1", [store], out, 2, False)
    check("publish takes the packed file as it is", state == "kept" and why is None and (out / zst.name).read_bytes() == good and pub["bytes"] == len(good), (state, why))
    fl.drop_kept(a)
    check("drop_kept takes either form", not fl.is_kept(a))
    fl.write_sparse(iter([DATA[:1000], DATA[1000:]]), tmp / "s")
    check("write_sparse keeps the bytes", (tmp / "s").read_bytes() == DATA)
    # ---- the sector size that a stored VHDX says (the logical sector size metadata item), for a log without the note
    def vhdx_head(sector, log=False):
        """The first bytes of a VHDX: file identifier, two headers, the region table (BAT, metadata) and the metadata table, [MS-VHDX] 2.2."""
        b = bytearray(0x110000)
        b[0:8] = b"vhdxfile"
        for h in (0x10000, 0x20000):
            b[h:h + 4] = b"head"
            if log:
                b[h + 48:h + 64] = bytes(range(1, 17))
        b[0x30000:0x30004], b[0x30008:0x3000c] = b"regi", (2).to_bytes(4, "little")
        for i, (g, off) in enumerate((("2dc27766-f623-4200-9d64-115e9bfd4a08", 0x100000), ("8b7ca206-4790-4b9a-b8fe-575f050f886e", 0x40000))):
            e = 0x30000 + 16 + 32 * i
            b[e:e + 16], b[e + 16:e + 24] = fl._guid(g), off.to_bytes(8, "little")
        b[0x40000:0x40008], b[0x4000a:0x4000c] = b"metadata", (1).to_bytes(2, "little")
        b[0x40020:0x40030], b[0x40030:0x40034] = fl._guid(fl.VHDX_LOGICAL_SECTOR), (0x10000).to_bytes(4, "little")
        b[0x50000:0x50004] = sector.to_bytes(4, "little")
        return bytes(b)
    v4k = store / "tst-s-img0.vhdx"
    v4k.write_bytes(vhdx_head(4096))
    check("a stored VHDX says its logical sector size", fl.stored_sector_size(v4k) == 4096, fl.stored_sector_size(v4k))
    noted = {"log": [{"kind": "note", "text": f"{fl.SECTOR_NOTE} 512"}]}
    check("a log without the note takes the stored image's size; the note wins over it; no image: 512",
          (fl.sector_size({}, v4k), fl.sector_size(noted, v4k), fl.sector_size({}), fl.sector_size({}, None)) == (4096, 512, 512, 512),
          (fl.sector_size({}, v4k), fl.sector_size(noted, v4k)))
    fl.use_drives({}, v4k)
    check("use_drives sets SECTOR from the stored image", fl.SECTOR == 4096, fl.SECTOR)
    fl.use_drives({})
    check("and back to 512 without one", fl.SECTOR == 512, fl.SECTOR)
    (store / "tst-t-img0.vhdx").write_bytes(vhdx_head(1000))
    (store / "tst-u-img0.vhdx").write_bytes(b"not a vhdx" + bytes(0x40000))
    check("another size, no VHDX, a file not in the store: None (and 512 for sector_size)",
          [fl.stored_sector_size(store / n) for n in ("tst-t-img0.vhdx", "tst-u-img0.vhdx", "tst-none-img0.vhdx")] == [None] * 3
          and fl.sector_size({}, store / "tst-u-img0.vhdx") == 512)
    (store / "tst-l-img0.vhdx").write_bytes(vhdx_head(4096, log=True))
    check("a VHDX with a log to replay still says its sector size", fl.stored_sector_size(store / "tst-l-img0.vhdx") == 4096)
    seekzstd.compress(str(v4k), str(v4k) + ".zst", 3, 1 << 18, 1)
    v4k.unlink()
    check("a store file kept as .zst says it too", fl.stored_sector_size(v4k) == 4096 and fl.sector_size({}, v4k) == 4096)
    Path(str(v4k) + ".zst").rename(v4k)
    for n in ("tst-s", "tst-t", "tst-u", "tst-l"):
        (store / f"{n}-img0.vhdx").unlink()
    if shutil.which("qemu-img"):
        raw = tmp / "tst-q-img0.dd"
        raw.write_bytes(bytes(1 << 20) + DATA + bytes((20 << 20) - len(DATA)))
        q = store / "tst-q-img0.vhdx"
        q.with_name(q.name + ".zst").write_bytes(b"of an older image")
        fl.store_image(raw, q)
        check("a stored image takes the older one's .zst away", [p.name for p in store.glob("tst-q*")] == [q.name])
        check("qemu-img's VHDX says 512-byte sectors", fl.stored_sector_size(q) == 512, fl.stored_sector_size(q))
        fl.unpack_image(q, tmp / "p1" / "d.dd")
        check("the unpacker of large disks gives the same disk, and leaves a small one to qemu-img",
              fl.unpack_large(q, tmp / "large.dd", 0) and (tmp / "large.dd").read_bytes() == raw.read_bytes() and not fl.unpack_large(q, tmp / "none.dd") and not (tmp / "none.dd").exists())
        manifest(mans, "tst-q", q.read_bytes())
        run(*where, "--slug", "tst-q")
        fl.unpack_image(q, tmp / "p2" / "d.dd")
        check("the disk is the same from both forms", not q.exists() and (tmp / "p1/d.dd").read_bytes() == (tmp / "p2/d.dd").read_bytes() == raw.read_bytes())
        check("the unpacked container does not stay", [p.name for p in (tmp / "p2").iterdir()] == ["d.dd"])
    else:
        print("test_store: no qemu-img: the parts with a real container are skipped")

print(f"{checks} checks, {failures} failure(s)")
sys.exit(1 if failures else 0)
