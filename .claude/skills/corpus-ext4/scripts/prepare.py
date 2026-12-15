#!/usr/bin/env python3
"""ext4 prepare (corpus-build section 3, step 2): build a fixture's base in the pinned environment and log every step.

Usage (in WSL as root):
    python3 .claude/skills/corpus-ext4/scripts/prepare.py <slug> [--packing catalog/ext4/packing.json] [--work /root/corpus-build]

Reads the fixture's entry in the packing file (pack.py: {"slug", "configuration": {"size", "format": [tool, args...], "mount": [...]},
"cases", "variants"}), then into <work>/<slug>/<slug>-img0.dd: truncate and format with the configuration's command (the pinned
e2fsprogs and its mke2fs.conf, on the host, E2FSPROGS_FAKE_TIME pinning the format time) at the smallest size that keeps the
configuration: from 1 MiB (configuration size `auto`; an explicit size is the start), doubling up to 4 GiB while mkfs refuses or
the image lacks a feature, block size or inode size a 1 GiB reference format has, each retry a note in the record (an explicit
size above 4 GiB is formatted at that size only: any apparent size, sparse throughout); then in the build VM (the pinned kernel, .claude/skills/corpus-ext4/scripts/vm/vm-run.sh)
A design's top-level "writers" ({"e2fsprogs": "1.43.3", "linux": "3.6"}) replaces the pinned e2fsprogs or kernel with that older
release for every build step (envlib.use_writers; the dependencies name it); observe stays on the pinned ones.
mount with the configuration's options, create /cases, sync, unmount.
A configuration "journal_device": {"format": ["mke2fs", "-O", "journal_dev", "-b", "4096", ...], "size": "8M"} makes an external
journal device <slug>-img1.dd after each truncate of the image (`truncate --size` to the device's size, then mke2fs); a format argument
`-J device=@LOOP@` then runs through tools/corpus/common/loopdev.py with that file on a loop device. Every VM boot has the device
as /dev/vdb (envlib.vm_job), so the mount options name it: `journal_path=/dev/vdb`. Every command goes through fixture-log.py into
images/ext4/<slug>.build.json (created by new-fixture.py), each entry with its machine role (`on`: linux-host, build-vm); the VM's
own entries are merged in. Paths are logged with the placeholders of fixture.md (envlib.log_env: $REPO, $WORK for <work>/<slug>,
$TOOLS). Fills the record's dependencies (from `mkfs.ext4 -V`, `uname -r` in the VM and `qemu-system-x86_64 --version`); the log
is the recipe, and the cases the build aims at are its entries' `cases_introduced`. No machine names and no timestamps outside the
log. The fixture's content seed is its slug.

Prints one line. Exit 0 when the base is built, 1 when a step failed, 2 when it could not run.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import envlib as el  # noqa: E402

DEFAULT_PACKING = el.REPO / "catalog" / "ext4" / "packing.json"
MAX_SIZE = el.MAX_SIZE


def fixture_entry(packing, slug):
    """The fixture's entry: from a packing file ({"fixtures": [...]}) or a design file of one fixture (catalog/ext4/designs/
    <slug>.json: {"slug", "configuration", "steps"}; its cases are the IDs its steps are tagged with)."""
    data = json.loads(Path(packing).read_text(encoding="utf-8"))
    if data.get("slug") == slug:
        fx = dict(data)
        fx.setdefault("cases", sorted({c for s in fx.get("steps", []) for c in s.get("case") or []}))
        return fx
    for fx in data.get("fixtures", []):
        if fx.get("slug") == slug:
            return fx
    raise el.Fatal(f"{slug} is not in {packing}")


def format_cases(fx, recs, tool):
    """The fixture's cases with a requirement on the format tool: the format step makes them possible, so it carries their IDs."""
    return [c for c in fx["cases"]
            if any(str(r.get("option", "")).startswith(tool + ":") for r in recs.get(c, {}).get("requires", []))]


def fill_record(record, uname):
    rec = json.loads(Path(record).read_text(encoding="utf-8"))
    mkfs_v = el.tool_version("mkfs.ext4").split()
    qemu = subprocess.run(["qemu-system-x86_64", "--version"], capture_output=True, text=True).stdout.splitlines()
    qemu_v = qemu[0].split("version", 1)[1].split()[0] if qemu and "version" in qemu[0] else "unknown"
    rec["dependencies"] = [
        {"name": "e2fsprogs", "version": mkfs_v[1] if len(mkfs_v) > 1 else "unknown", "pin": el.writer_pin("e2fsprogs"),
         "role": "format-tool"},
        {"name": "linux", "version": uname, "pin": el.writer_pin("linux"), "role": "driver"},
        {"name": "qemu", "version": qemu_v, "role": "vm"},
    ]
    Path(record).write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def journal_argv(argv, journal):
    """`argv` run through tools/corpus/common/loopdev.py with `journal` on a loop device when an argument names it as @LOOP@
    (`-J device=@LOOP@`: e2fsprogs attaches an external journal only from a block device); else `argv` as it is."""
    if journal is None or not any("@LOOP@" in str(a) for a in argv):
        return argv
    return ["python3", str(el.COMMON / "loopdev.py"), str(journal), "--", *map(str, argv)]


def geometry(img):
    """The format choices a too-small size silently changes: features, block and inode size."""
    out = subprocess.run([el.e2fs("dumpe2fs"), "-h", str(img)], env=el.tool_env(), capture_output=True, text=True).stdout
    keys = ("Filesystem features", "Block size", "Inode size")
    return {k: v.strip() for k, _, v in (x.partition(":") for x in out.splitlines()) if k in keys}


def prepare(slug, packing, work, start=None):
    """Build the base at the smallest size that keeps the configuration (from `start` bytes when given); returns (image path,
    record path, fixture entry, size in bytes)."""
    fx = fixture_entry(packing, slug)
    el.use_writers(fx)   # the design's older writers, if it names any (envlib.WRITERS)
    cfg = fx["configuration"]
    jd = cfg.get("journal_device")
    if jd is not None and (not isinstance(jd, dict) or not jd.get("format") or not jd.get("size")):
        raise el.Fatal('configuration.journal_device: {"format": [mke2fs, "-O", "journal_dev", ...], "size": "8M"}')
    record = el.REPO / "images" / "ext4" / f"{slug}.build.json"
    if not record.exists():
        raise el.Fatal(f"{record} does not exist: run new-fixture.py ext4 {slug} first")
    recs = el.load_cases(el.REPO / "catalog" / "ext4")
    wdir = Path(work) / slug
    if wdir.exists():
        shutil.rmtree(wdir)
    wdir.mkdir(parents=True)
    el.WORK = wdir
    img = wdir / f"{slug}-img0.dd"
    tool, *args = cfg["format"]
    size = start or (el.START_SIZE if str(cfg.get("size", "auto")) == "auto" else el.parse_size(cfg["size"]))
    # "exact_size": true (with an explicit size): format once at that size, no reference. For a configuration whose 1 GiB
    # reference differs by design (-g 1024: mkfs takes meta_bg for that many groups, the small image keeps resize_inode)
    exact = bool(cfg.get("exact_size")) and str(cfg.get("size", "auto")) != "auto"
    ref = wdir / "reference.dd"   # the configuration at a large size: a small image must keep its features and sizes
    subprocess.run(["truncate", "-s", str(el.REFERENCE_SIZE), str(ref)], check=True)
    # "format_env": {"MKE2FS_FIRST_META_BG": "1"}: variables the format runs with (logged in its `env ...` prefix, so replay has them)
    fenv = {str(k): str(v) for k, v in (cfg.get("format_env") or {}).items()}
    if any(not re.fullmatch(r"[A-Z_][A-Z0-9_]*", k) for k in fenv):
        raise el.Fatal(f"configuration.format_env: variable names (A-Z, 0-9, _): {sorted(fenv)}")
    renv = {**el.tool_env(), **el.writer_env(), **fenv}
    if exact:
        pass
    elif jd:   # the reference's own journal device, so -J device=@LOOP@ formats it as it will the image
        jref = wdir / "reference-journal.dd"
        subprocess.run(["truncate", "--size", str(jd["size"]), str(jref)], check=True)
        subprocess.run([el.e2fs(jd["format"][0]), "-q", "-F", *jd["format"][1:], str(jref), str(jd["size"])], env=renv,
                       check=True, capture_output=True)
        subprocess.run(journal_argv([el.e2fs(tool), "-q", "-F", *args, str(ref)], jref), env=renv, check=True,
                       capture_output=True)
        jref.unlink()
    else:
        subprocess.run([el.e2fs(tool), "-q", "-F", *args, str(ref)], env=renv, check=True, capture_output=True)
    want = None if exact else geometry(ref)
    ref.unlink()
    # the size doubles up to MAX_SIZE; an explicit size above it (any apparent size: the image stays sparse, its real data small)
    # is tried at that size only
    limit = max(MAX_SIZE, size)
    while True:
        if size > limit:
            raise el.Fatal(f"no size up to {el.size_text(limit)} formats the configuration")
        el.log(record, "truncate", "-s", el.size_text(size), img)
        if jd:   # the external journal device <slug>-img1.dd, made by mke2fs; after the truncate, so replay has it. The file is
            # sized first (`truncate --size`, which is not the image's `-s` truncate where replay starts): mke2fs does not extend
            # a file it does not write to the end (-E lazy_journal_init), and the kernel would see a device of a few blocks
            jtool = jd["format"][0]
            el.log(record, "truncate", "--size", str(jd["size"]), wdir / f"{slug}-img1.dd")
            el.log(record, "env", f"E2FSPROGS_FAKE_TIME={el.FORMAT_TIME}", *(f"{k}={v}" for k, v in el.writer_env().items()),
                   el.e2fs(jtool), "-q", "-F", *jd["format"][1:], wdir / f"{slug}-img1.dd", str(jd["size"]),
                   case=sorted(set(format_cases(fx, recs, jtool)) | set(format_cases(fx, recs, "mkfs.ext4"))))
        rc, out = el.log(record, "env", f"E2FSPROGS_FAKE_TIME={el.FORMAT_TIME}",
                         *(f"{k}={v}" for k, v in el.writer_env().items()), *(f"{k}={v}" for k, v in fenv.items()),
                         *journal_argv([el.e2fs(tool), "-q", "-F", *args, img], wdir / f"{slug}-img1.dd" if jd else None),
                         case=format_cases(fx, recs, tool), check=False, output=True)
        got = geometry(img) if rc == 0 else None
        if got == want or (exact and rc == 0):
            break
        if exact:
            raise el.Fatal(f"mkfs exit {rc} at the design's exact size {el.size_text(size)}: {' '.join(out)[-200:]}")
        why = f"mkfs exit {rc}: {' '.join(out)[-200:]}" if rc else "; ".join(
            f"{k} {got.get(k)!r} where the reference has {v!r}" for k, v in want.items() if got.get(k) != v)
        el.log_note(record, f"size {el.size_text(size)} too small ({why}); retrying at {el.size_text(size * 2)}")
        size *= 2
    res = el.vm_job(img, ["prepare", "--opts", ",".join(cfg.get("mount", []))], record=record, work=wdir, label="vm-prepare")
    problems = el.kernel_problems(res["dmesg"])
    el.log_note(record, f"prepare VM: linux {res['uname']}; {len(problems)} ext4 warning or error line(s) in its kernel log")
    if problems and not fx.get("kernel_warnings_expected"):   # as build.py: a design whose format makes the driver warn
        raise el.Fatal(f"kernel log: {problems[0]}")         # (mkfs -l bad blocks in a group's free count) says so
    fill_record(record, res["uname"])
    return img, record, fx, size


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    ap.add_argument("--packing", default=str(DEFAULT_PACKING))
    ap.add_argument("--work", default="/root/corpus-build")
    a = ap.parse_args()
    try:
        img, _, _, _ = prepare(a.slug, a.packing, a.work)
        print(f"prepare {a.slug}: base built in {img}")
        return 0
    except el.Fatal as e:
        print(f"prepare {a.slug}: {e}")
        return 1
    except (OSError, ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
