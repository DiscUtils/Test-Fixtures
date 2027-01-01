#!/usr/bin/env python3
"""Prepare (corpus-build section 2): build a fixture's empty volume in the pinned environment, every step logged.

Usage (in WSL as root):
    python3 tools/corpus/phase2/prepare.py <slug> [--packing FILE] [--work /root/corpus-build]

The format is the slug's first part (formats.py: its plug-in). --packing is the fixture's design file (default
catalog/<fs>/designs/<slug>.json) or a packing file with an entry for the slug (pack.py). Into <work>/<slug>/:

  source tree  a design's top-level "source" (steps like the VM's, run on the host: `$SRC/...` for `$MOUNT/...`) makes the folder
               `source` a format command reads (mksquashfs $SRC $IMG, mkfs -d $SRC, a tar pipe).
  image        <slug>-img0.dd: `truncate -s` to its size, then the configuration's "format" command (the pinned tools, or the
               design's older "writers"). Size `auto` is the smallest that keeps the configuration: from the format's START_SIZE,
               doubling up to 4 GiB while the command refuses, or the image lacks a choice (the format's `geometry`: features, block
               size) a 1 GiB reference format has, each retry a note in the record. An explicit size is the start, above 4 GiB the
               only one tried (sparse throughout). Size `none`: the command makes the file itself, once, with no truncate. An empty
               "format" leaves the disks blank for the VM steps (LVM's pvcreate).
  other disks  <slug>-img1.dd, -img2.dd, ... of the configuration's "devices": [{"role", "size", "format" (optional)}] (the
               format's `devices` hook), each sized with `truncate --size` after the image's own truncate, where replay starts, and
               formatted. A format argument names them `$IMG1`, ...; `@LOOP@` in one runs the command through loopdev.py with the
               first of them on a loop device. Every VM boot has them as /dev/vdb, ... (envlib.vm_job), so mount options name those.
               Their roles go in a note (`devices: ...`, fixturelib.device_roles). A device with "missing": true is formatted and
               written as the others, and the observation leaves it out.
  the volume   in the build VM: mounted with the configuration's "mount" options, /cases created, synced, unmounted. Not for a
               format or design that is read-only, one without a "format", or one that is not mounted (a `mount:` note then holds the
               configuration's options and type, for observe).

More configuration keys: "sector_size": 512 (the default) or 4096, of the VM's drives, the loop devices and the disks themselves, said in
a `sector size:` note that observe takes it from; "kernel_words": "gpt" (words at the end of the kernel command line of every boot
of the fixture, said in a `kernel words:` note); "exact_size": true (format once at the explicit size, no reference); "format_env": {"NAME": "value"}
(variables of the format command, of the format's FORMAT_ENV_NAMES, logged with it); "mount_type" (another type than the format's); "read_only": true;
"one_boot": true (no boot of prepare's own: the design's first VM steps begin with the mkdir of /cases, build.py; for a driver that
cannot open the volume a second time).
Every command goes through fixture-log.py into images/<fs>/<slug>.build.json (made by new-fixture.py), the VM's entries merged in,
paths as the placeholders of fixture.md section 11. Fills the record's dependencies: the packages, and the driver and QEMU once a VM
booted. The fixture's content seed is its slug, or the design's "seed" (build.py, shared bases).

Prints one line. Exit 0 when the volume is built, 1 when a step failed, 2 when it could not run.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casebook  # noqa: E402
import contents  # noqa: E402
import envlib as el  # noqa: E402
import fixturelib as fl  # noqa: E402
import formats  # noqa: E402
import oldkernel  # noqa: E402

ENV_NAME = re.compile(r"^[A-Z_][A-Z0-9_]*$")   # a variable name of a design, nothing that is a path


def default_packing(slug):
    """The design file of the slug, else the catalog's packing file."""
    design = el.CATALOG / "designs" / f"{slug}.json"
    return design if design.is_file() else el.CATALOG / "packing.json"


def fixture_entry(packing, slug):
    """The fixture's entry: from a packing file ({"fixtures": [...]}) or a design file of one fixture ({"slug", "configuration",
    "source", "steps"}; its cases are the IDs its steps are tagged with)."""
    data = json.loads(Path(packing).read_text(encoding="utf-8"))
    if data.get("slug") == slug:
        fx = dict(data)
        fx.setdefault("cases", sorted({c for k in ("source", "steps") for s in fx.get(k) or [] for c in s.get("case") or []}))
        return contents.with_stream(fx)
    for fx in data.get("fixtures", []):
        if fx.get("slug") == slug:
            return contents.with_stream(fx)
    raise el.Fatal(f"{slug} is not in {packing}")


def read_only(fx):
    return el.FMT.READ_ONLY or bool(fx["configuration"].get("read_only"))


def format_env(cfg):
    """The variables a design sets for its format command; el.Fatal for one the format does not name."""
    given = cfg.get("format_env") or {}
    if not isinstance(given, dict) or set(given) - set(el.FMT.FORMAT_ENV_NAMES):
        raise el.Fatal(f"configuration.format_env: {{name: value}} of {', '.join(el.FMT.FORMAT_ENV_NAMES) or 'no name'} "
                       f"(the plug-in's FORMAT_ENV_NAMES): {json.dumps(given)[:120]}")
    return {k: str(v) for k, v in given.items()}


def one_boot(fx):
    """True when /cases is made in the boot of the design's first VM steps."""
    if not fx["configuration"].get("one_boot"):
        return False
    steps = fx.get("steps") or []
    if read_only(fx) or el.FMT.NO_MOUNT or not steps or steps[0].get("where", "vm") != "vm":
        raise el.Fatal('configuration.one_boot: the design\'s first step is a VM step on a volume that is mounted read-write')
    return True


def check_folder_names(fx):
    """el.Fatal when two of the case folders that the design's steps name, or two of its cases when they name none, get one name (the plug-in's
    case_folder; case ignored, as FAT does)."""
    folders = {}
    argvs = [s.get("argv") or [] for k in ("source", "steps") for s in fx.get(k) or []]
    for c in sorted({c for argv in argvs for a in argv for c in formats.CASE_PATH.findall(str(a))}) or fx["cases"]:
        folders.setdefault(el.FMT.case_folder(c, fx["configuration"].get("mount_type") or el.FMT.MOUNT_TYPE).lower(), []).append(c)
    if any(len(x) > 1 for x in folders.values()):
        raise el.Fatal("one folder name for several cases (the plug-in's case_folder): "
                       + "; ".join(f"{k} {', '.join(v)}" for k, v in folders.items() if len(v) > 1))


def format_cases(fx, recs, tool):
    """The fixture's cases with a requirement on the format tool: the format step makes them possible, so it carries their IDs."""
    return [c for c in fx["cases"]
            if any(str(r.get("option", "")).startswith(tool + ":") for r in recs.get(c, {}).get("requires", []))]


def format_tools(fx):
    """The programs that format the design's disks: the image's and the other disks'."""
    cfg = fx.get("configuration") or {}
    return [a[0] for a in (cfg.get("format"), *(d.get("format") for d in el.FMT.devices(cfg))) if a]


def fill_record(record, fx, uname=None, kernel_row=None):
    """Write the build record's dependencies: the format's packages, the TOOL_ROWS rows whose programs formatted the design's disks,
    and with `uname` (a VM booted) the driver and QEMU. kernel_row: the `linux@<version>` row of the kernel that booted, when it is
    a step group's own."""
    rec = json.loads(Path(record).read_text(encoding="utf-8"))
    deps = [{"name": p, "version": el.FMT.tool_version(el, p), "pin": el.writer_pin(p), "role": "format-tool"}
            for p in el.FMT.PACKAGES]
    deps += [{"name": p, "version": el.row(p)[0], "pin": el.tool_row_pin(p), "role": "format-tool"}
             for p in dict.fromkeys(map(el.tool_row, format_tools(fx))) if p]
    if uname:
        qemu = subprocess.run(["qemu-system-x86_64", "--version"], capture_output=True, text=True).stdout.splitlines()
        qemu_v = qemu[0].split("version", 1)[1].split()[0] if qemu and "version" in qemu[0] else "unknown"
        deps += [{"name": "linux", "version": uname, "pin": el.other_kernel_pin(kernel_row) if kernel_row else el.writer_pin("linux"), "role": "driver"},
                 {"name": "qemu", "version": qemu_v, "role": "vm"}]
    rec["dependencies"] = deps
    fl.atomic_write_text(record, json.dumps(rec, indent=2, ensure_ascii=False) + "\n")


def loopdev(disk):
    """The command that runs a tool with `disk` on a loop device, which has the fixture's sector size."""
    return ["python3", str(el.COMMON / "loopdev.py"), *(["--sector-size", str(fl.SECTOR)] if fl.SECTOR != 512 else []), str(disk)]


def fill(argv, img, disks, src):
    """`argv` with $SRC, $IMG<N> and $IMG replaced by the real paths, and the whole run through loopdev.py with the first other
    disk on a loop device when an argument says @LOOP@."""
    names = {"$SRC": src, **{f"$IMG{n}": d for n, d in reversed(list(enumerate(disks, 1)))}, "$IMG": img}   # longest first: $IMG1 is a prefix of $IMG10
    out = []
    for a in map(str, argv):
        for k, v in names.items():
            a = a.replace(k, str(v))
        out.append(a)
    if disks and any("@LOOP@" in a for a in out):
        out = [*loopdev(disks[0]), "--", *out]
    return out


def source_argv(argv, src, slug, mtype=None):
    """A source step's command: `$SRC` and `$SEED` filled, a leading $CONTENT, $FSOP or $OPS expanded, else a program of the VM
    steps' allow-list that names a path in the tree; el.Fatal otherwise."""
    shown = " ".join(map(str, argv))[:120]
    if not any(str(a).startswith("$SRC") for a in argv[1:]):
        raise el.Fatal(f"source step names no path in $SRC: {shown}")
    out = [a.replace("$SRC", str(src)).replace("$SEED", slug) for a in formats.case_steps(el.FMT, argv, mtype)]
    word = out[0] in formats.WORDS
    if not word and (out[0] not in formats.STEP_TOOLS or out[0] in ("mount", "umount", "sleep")):
        raise el.Fatal(f"source step not on the allow-list: {shown}")
    # the steps run as root on the build host: every path stays in the tree. Free text is a symlink's target and the word scripts'
    # content identity
    free, operands = set(), [n for n, a in enumerate(out) if n and not a.startswith("-")]
    if out[0] == "ln":
        if any(not re.fullmatch(r"-[sfnT]+", a) for a in out[1:] if a.startswith("-")):   # -t DIR would hide the folder
            raise el.Fatal(f"source step ln: the flags -s, -f, -n and -T only: {shown}")
        if any("s" in a for a in out[1:] if a.startswith("-")):
            free = {operands[0]}
    elif word:
        free = {n + 1 for n, a in enumerate(out) if a.startswith("--identity") and "=" not in a}
    if out[0] in ("mv", "rm", "rmdir", "mkdir", "ln") and any(not out[n].startswith(f"{src}/") for n in operands
                                                             if n not in free and out[n - 1] not in ("-m", "--mode")):
        raise el.Fatal(f"source step names a path outside $SRC: {shown}")
    for n, a in enumerate(out[1:], 1):
        if n in free or (word and a.startswith("--identity")):
            continue
        for part in re.split(r"[=:,]", a):   # --target-directory=/etc
            if ".." in part.split("/") or (part.startswith("/") and part != str(src) and not part.startswith(f"{src}/")):
                raise el.Fatal(f"source step names a path outside $SRC: {shown}")
    return ["python3", str(formats.word_script(out[0], el.FS))] + out[1:] if word else out


def stays_in(argv, src):
    """el.Fatal when a path of `argv` in the tree leads out of it through a symlink an earlier step made. The last part may be a
    symlink itself only where the command does not follow it: rm, -h, and what mv and ln take (not where they put it)."""
    root = os.path.realpath(src)
    argv = [str(a) for a in argv]
    tool = os.path.basename(argv[0])
    for n, a in enumerate(argv):
        for p in [x for x in re.split(r"[=:,]", a) if x == str(src) or x.startswith(f"{src}/")]:
            keep = tool == "rm" or "-h" in argv or (tool in ("mv", "ln") and n < len(argv) - 1)
            real = os.path.realpath(os.path.dirname(p) if keep and p != str(src) else p)
            if real != root and not real.startswith(root + "/"):
                raise el.Fatal(f"a path leads out of $SRC through a symlink: {' '.join(argv)[:120]}")


def make_source(fx, record, src, slug):
    """The source tree of a design: $WORK/source, made by its "source" steps; replay takes it from the `mkdir` of the folder on."""
    if not fx.get("source"):
        return
    argvs = [source_argv(s["argv"], src, slug, fx["configuration"].get("mount_type")) for s in fx["source"]]   # every step checked before the first runs
    el.log(record, "mkdir", src)
    for s, argv in zip(fx["source"], argvs):
        stays_in(argv, src)
        el.log(record, *argv, case=s.get("case") or [], output=True)


def prepare(slug, packing, work, start=None, fx=None, record=None):
    """Build the empty volume at the smallest size that keeps the configuration (from `start` bytes when given); returns (image
    path, record path, fixture entry, size in bytes). `fx` and `record`: a shared base's (build.py), which has no fixture."""
    fmt = el.FMT
    fx = fx or fixture_entry(packing, slug)
    seed = fx.get("seed", slug)
    el.use_writers(fx)
    cfg = fx["configuration"]
    devices = fmt.devices(cfg)
    if not isinstance(devices, list) or any(not isinstance(d, dict) or not d.get("role") or not d.get("size") for d in devices):
        raise el.Fatal('configuration.devices: [{"role": "log", "size": "8M", "format": [tool, args...] (optional), "missing": true (optional)}, ...]')
    gone = [d.get("missing", False) for d in devices]
    if any(type(x) is not bool for x in gone) or gone != sorted(gone):
        raise el.Fatal('configuration.devices: "missing" is true or false, and the missing devices are the last of the list: the others '
                       'keep their names (/dev/vdb, ...)')
    bad = [d["role"] for d in devices if d["role"] == "image" or not re.fullmatch(r"[a-z][a-z0-9-]*", str(d["role"]))]
    if bad:
        raise el.Fatal(f"configuration.devices: role {bad[0]!r}: lowercase letters, digits and hyphens, not `image`")
    record = record or el.REPO / "images" / el.FS / f"{slug}.build.json"
    if not record.exists():
        raise el.Fatal(f"{record} does not exist: run new-fixture.py {el.FS} {slug} first")
    check_folder_names(fx)
    ranged = el.FMT.CONTENT_STREAM == 2
    if ranged:
        contents.check_design(fx, seed)
    recs = casebook.cases(el.CATALOG)
    wdir = Path(work) / slug
    if wdir.exists():
        shutil.rmtree(wdir)
    wdir.mkdir(parents=True)
    el.WORK = wdir
    img, src = wdir / f"{slug}-img0.dd", wdir / "source"
    disks = [wdir / f"{slug}-img{n}.dd" for n in range(1, len(devices) + 1)]
    tool, *args = cfg.get("format") or [None]
    asked = str(cfg.get("size", "auto"))
    # "exact_size": true (with an explicit size): format once at that size, no reference. For a configuration whose 1 GiB
    # reference differs by design (ext4 -g 1024: mkfs takes meta_bg for that many groups, the small image keeps resize_inode)
    exact = asked == "none" or (bool(cfg.get("exact_size")) and asked != "auto")
    # "format_env": {"MKE2FS_FIRST_META_BG": "1"}: variables the format runs with (logged in its `env ...` prefix, so replay has them)
    fenv = format_env(cfg)
    wenv = el.writer_env()

    def image_argv(to, others):
        return fill(fmt.format_argv(el.tool(tool), args), to, others, src)

    def device_argv(d, to):
        dtool, *dargs = d["format"]
        return [str(a) for a in fmt.device_format_argv(el.tool(dtool), dargs, to, str(d["size"]))]

    def with_env(pairs, argv):
        return ["env", *(f"{k}={v}" for k, v in pairs), *argv] if pairs else argv

    if asked == "none" and not (tool and fx.get("source")):   # replay starts at the truncate or at the source tree
        raise el.Fatal('configuration.size "none" is for a format command that makes the image from the design\'s "source" tree')
    make_source(fx, record, src, seed)
    want = None
    if tool and not exact:   # the configuration at a large size: a small image must keep its choices
        ref = wdir / "reference.dd"
        refs = [wdir / f"reference-{n}.dd" for n in range(1, len(devices) + 1)]
        subprocess.run(["truncate", "-s", str(el.REFERENCE_SIZE), str(ref)], check=True)
        renv = {**el.tool_env(), **wenv, **fenv}
        for d, p in zip(devices, refs):   # the reference's own other disks
            subprocess.run(["truncate", "--size", str(d["size"]), str(p)], check=True)
            if d.get("format"):
                subprocess.run(device_argv(d, p), env=renv, check=True, capture_output=True)
        try:
            subprocess.run(image_argv(ref, refs), env=renv, check=True, capture_output=True)
        except subprocess.CalledProcessError as e:
            raise el.Fatal(f"the format command fails at the reference size {el.size_text(el.REFERENCE_SIZE)} (exit "
                           f"{e.returncode}): {e.stderr.decode('utf-8', 'replace').strip()[-300:]}")
        want = fmt.geometry(el, ref)
        for p in [ref] + refs:
            p.unlink()
    size = 0 if asked == "none" else start or (fmt.START_SIZE if asked == "auto" else el.parse_size(asked))
    # the size doubles up to MAX_SIZE; an explicit size above it (any apparent size: the image stays sparse, its real data small)
    # is tried at that size only
    limit = max(el.MAX_SIZE, size)
    while True:
        if size > limit:
            raise el.Fatal(f"no size up to {el.size_text(limit)} formats the configuration")
        for p in [img] + disks:   # nothing of a smaller try stays in the free space: the log replays the last try alone
            p.unlink(missing_ok=True)
        if asked != "none":
            el.log(record, "truncate", "-s", el.size_text(size), img)
        for d, p in zip(devices, disks):   # after the image's truncate, where replay starts. The file is sized first (`--size`,
            # which is not the `-s` replay looks for): mke2fs does not extend a file it does not write to the end
            # (-E lazy_journal_init), and the kernel would see a device of a few blocks
            el.log(record, "truncate", "--size", str(d["size"]), p)
            if d.get("format"):
                el.log(record, *with_env([*fmt.FORMAT_ENV.items(), *wenv.items()], device_argv(d, p)),
                       case=sorted(set(format_cases(fx, recs, d["format"][0])) | set(format_cases(fx, recs, tool or ""))))
        if not tool:
            break
        rc, out = el.log(record, *with_env([*fmt.FORMAT_ENV.items(), *wenv.items(), *fenv.items()], image_argv(img, disks)),
                         case=format_cases(fx, recs, tool), check=False, output=True)
        got = fmt.geometry(el, img) if rc == 0 and not exact else None
        if rc == 0 and (exact or got == want):
            break
        if exact:
            raise el.Fatal(f"{tool if asked == 'none' else 'mkfs'} exit {rc}"
                           + (f" at the design's exact size {el.size_text(size)}" if size else "") + f": {' '.join(out)[-200:]}")
        why = f"mkfs exit {rc}: {' '.join(out)[-200:]}" if rc else "; ".join(
            f"{k} {got.get(k)!r} where the reference has {v!r}" for k, v in want.items() if got.get(k) != v)
        el.log_note(record, f"size {el.size_text(size)} too small ({why}); retrying at {el.size_text(size * 2)}")
        size *= 2
    if img.stat().st_size % fl.SECTOR:   # a disk is whole sectors; the format command made the file (size `none`)
        el.log(record, "truncate", "--size", f"%{fl.SECTOR}", img)
    if fl.SECTOR != 512:
        el.log_note(record, f"{fl.SECTOR_NOTE} {fl.SECTOR}")
    if fl.KERNEL_WORDS:
        el.log_note(record, f"{fl.KERNEL_WORDS_NOTE} {fl.KERNEL_WORDS}")
    if cfg.get("devices"):
        el.log_note(record, "devices: " + ", ".join(f"{p.name} {d['role']}{' missing' if d.get('missing') else ''}" for d, p in zip(devices, disks)))
    if ranged:
        el.log_note(record, f"{contents.MARK}{contents.stream_of(fx)}: every byte of a file is accounted for by the view's content.ranges")
    uname = None
    mounts = bool(tool) and not read_only(fx) and not fmt.NO_MOUNT
    boots = mounts and not one_boot(fx)
    opts = (["ro"] if cfg.get("read_only") and "ro" not in (cfg.get("mount") or []) else []) + (cfg.get("mount") or [])
    if not mounts and (opts or cfg.get("mount_type")):   # no mount in the log to read them from (fixturelib.log_mount)
        el.log_note(record, "mount:" + (f" -t {cfg['mount_type']}" if cfg.get("mount_type") else "")
                    + (f" -o {','.join(opts)}" if opts else ""))
    if boots:
        if oldkernel.needed(el.kernel()):
            res = oldkernel.boot(img, oldkernel.steps_of([{"argv": ["mkdir", "$MOUNT/cases"]}], cfg.get("mount") or [], cfg.get("mount_type"), seed),
                                 el.kernel(), wdir, "vm-prepare", record)
        else:
            res = el.vm_job(img, ["prepare", *mount_args(cfg)], record=record, work=wdir, label="vm-prepare")
        uname = res["uname"]
        problems = el.kernel_problems(res["dmesg"])
        el.log_note(record, f"prepare VM{el.vm_word()}: linux {uname}; {len(problems)} {el.FS} warning or error line(s) in its kernel log")
        if problems and not fx.get("kernel_warnings_expected"):   # as build.py: a design whose format makes the driver warn
            raise el.Fatal(f"kernel log: {problems[0]}")         # (mkfs.ext4 -l bad blocks in a group's free count) says so
    fill_record(record, fx, uname)
    return img, record, fx, size


def mount_args(cfg):
    """vmjob.py's mount arguments of a configuration."""
    return ["--opts", ",".join(cfg.get("mount") or [])] + (["--type", cfg["mount_type"]] if cfg.get("mount_type") else [])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    ap.add_argument("--packing")
    ap.add_argument("--work", default="/root/corpus-build")
    a = ap.parse_args()
    try:
        el.use(formats.fs_of(a.slug))
        img, _, _, _ = prepare(a.slug, a.packing or default_packing(a.slug), a.work)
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
