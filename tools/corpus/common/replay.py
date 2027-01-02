#!/usr/bin/env python3
"""Replay a fixture's log (plan A3): rebuild the image from the `run` entries of images/<fs>/<slug>.build.json on a fresh image,
then tally the rebuild and compare the cases it holds with the original's tally (images/<fs>/<slug>.tally.json). A step of the
build flow (fixture.md section 5): it shows the log is complete, since the log holds no image hashes.

The recipe is the log from the last `truncate -s` of the image on (the size prepare settled on), to its last entry (the last step
that changes the image), after the steps that made the source tree, when it has one (from the last `mkdir $WORK/source` on: the steps
that name no disk). A log with no such truncate (the format command makes the file itself, mksquashfs) is replayed from its source
tree on. The log writes paths with placeholders (fixture.md "Placeholders"); replay puts real ones back: $REPO is this
checkout, $WORK the replay's folder under --work (so the image is made there), $TOOLS the pinned tools' root, and in the VM $MOUNT
the VM's mount point. Host entries run on the host; the entries a build VM logged (`on` build-vm) run in one VM boot per logged
vm-run.sh call, as logged (vmjob.py replay, with MNT, SEED and CONTENT set as the build had them; a boot whose entries include `fsop.py crash` is run with
vm-run.sh --crash, as the build ran it: it ends with the volume mounted; a boot logged with another --kernel than the pinned one,
an older-writer build, boots that kernel again). Nothing is written to the fixture
or the image store; the rebuild and its tally stay under --work. The part of a log above its `base:` note (build.py, shared bases) is
replayed once per base; the disks it gives are kept beside the bases ($CORPUS_BASES) and copied for the other fixtures on it.

Usage (in WSL as root):
    replay.py SLUG [--fs FS] [--work /root/corpus-replay]
    replay.py SLUG --recipe        print the recipe (one line per step) and stop

A closed build (fromstore.py) is not rebuilt: the stored image's disk is compared with the record's hash, and the line says so.
A build on a stored base (the record's `base_fixture`) starts from that fixture's stored images, checked against the record.

--fs is the catalog, by default the slug's first part; the VM and the tools are the Phase 2 engine's (tools/corpus/phase2).
Prints one line. Exit 0 when the rebuild tallies the same cases as the original, 1 when they differ (naming the case IDs) or a
step failed, 2 when it could not run. Python 3.9+, standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = next((p for p in HERE.parents if (p / "catalog").is_dir() and (p / "tools").is_dir()), HERE.parents[2])
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "phase2"))
import fixturelib as fl  # noqa: E402
import tally as tl  # noqa: E402
import envlib as el  # noqa: E402
import oldkernel  # noqa: E402
import fromstore  # noqa: E402

VM_RUN = re.compile(r"(^|/)vm-run\.sh$")
OLD_VM = re.compile(r"(^|/)old-vm\.sh$")   # a boot of a 2.6 kernel (tools/corpus/phase2/oldkernel.py), logged as `sh .../old-vm.sh`
DISK = re.compile(r"(^|[^\w])\$WORK/[^/]+-img[0-9]+\.dd")   # a work disk, not a source file of such a name


class Fatal(Exception):
    pass


class VMGroup(list):
    """The entries of one logged vm-run.sh call, with the kernel version that call booted (`--kernel V`; None when not logged).
    `dead`: the call failed, so its entries are not replayed; `opened`: its boot's first entry (the open mark) has been seen;
    `old`: a call of old-vm.sh, whose job is made from the entries again; `gdb`: the gdb script of a call run through gdbcut.py (a crash step {"crash": "gdb"}), else None."""
    def __init__(self, kernel=None, dead=False, gdb=None, old=False):
        super().__init__()
        self.kernel = kernel
        self.gdb = gdb
        self.old = old
        self.dead = dead
        self.opened = False


def gdb_wrapped(argv):
    """(the gdb script, the vm-run.sh argv) of a call logged as `python3 .../gdbcut.py SCRIPT VMLINUX -- vm-run.sh ...`, else
    (None, argv)."""
    if len(argv) > 5 and os.path.basename(argv[1]) == "gdbcut.py" and argv[4] == "--":
        return argv[2], argv[5:]
    return None, argv


def logged_kernel(argv):
    """The value of a vm-run.sh call's --kernel, or None."""
    return next((argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--kernel"), None)


def renamed(argv, old, new):
    """A logged command of a fixture whose catalog was named `old` at the build, with the places that carry the catalog's name today (`new`): the skill's
    scripts, the environment file, --fs. What the command puts on the disk, or calls a file of $WORK, stays."""
    out = [re.sub(rf"(/skills/corpus-|^\$TOOLS/env-){old}(?=[/.-])", lambda m: m[1] + new, a) for a in argv]
    return [new if a == old and out[i - 1:i] == ["--fs"] else a for i, a in enumerate(out)]


def recipe(build):
    """(image file name, [("host", entry) | ("vm", [entries])]) from the build record's log (the module's
    docstring says from where). A boot starts at its open mark, the note vmjob.py logs before it opens the volume; in a log
    without marks (ext4's before them) at its first `mount`."""
    mark = lambda e: e.get("kind") == "note" and e.get("on") == "build-vm" and str(e.get("text", "")).startswith(fl.OPEN_MARK)  # noqa: E731
    log = [e for e in build.get("log", []) if isinstance(e, dict) and (e.get("kind") == "run" or mark(e))]
    marked = any(map(mark, log))
    log.sort(key=lambda e: e.get("timestamp", ""))
    old, new = fl.log_slug(build).split("-")[0] if build.get("built_as") else None, build.get("catalog")
    if old and new and old != new:
        log = [{**e, "argv": renamed(e["argv"], old, new)} if e.get("argv") else e for e in log]
    if build.get("base_fixture"):   # the disks are the stored base's; the recipe is the host steps on them
        return f"{fl.log_slug(build)}-img0.dd", [("host", e) for e in log if e.get("kind") == "run"]
    starts = [i for i, e in enumerate(log) if fl.sizes_image(e)]
    trees = [i for i, e in enumerate(log) if e.get("on") != "build-vm" and e["argv"] == ["mkdir", "$WORK/source"]]
    if not starts and not trees:
        raise Fatal("the log has no truncate of the image and no source tree")
    image = Path(log[starts[-1]]["argv"][-1].replace("\\", "/")).name if starts else f"{fl.log_slug(build)}-img0.dd"
    first = max(starts[-1:] + trees[-1:]) if not starts else starts[-1]
    # the source tree's steps, without the sizes prepare tried and left between them and the recipe's truncate
    tree = [e for e in log[trees[-1]:first] if e.get("on") != "build-vm" and not any(DISK.search(str(a)) for a in e["argv"])] \
        if trees else []
    steps = [("host", e) for e in tree]
    for e in log[first:]:
        if mark(e):
            groups = [s[1] for s in steps if s[0] == "vm"]
            if groups:
                groups[-1].opened = True
            continue
        gdb, vm_argv = gdb_wrapped(e["argv"])
        old = vm_argv[:1] == ["sh"] and any(OLD_VM.search(a) for a in vm_argv[1:2])
        is_vm_run = e.get("on") != "build-vm" and (old or any(VM_RUN.search(a) for a in vm_argv[:1]))
        if is_vm_run:
            # a failed vm-run.sh call changed nothing the build kept: its boot's entries are taken in and dropped
            steps.append(("vm", VMGroup(logged_kernel(vm_argv), dead=e.get("exit") not in (0, None), gdb=gdb, old=old)))
            continue
        if e.get("on") != "build-vm":
            # a host step that exited nonzero may have changed the image (e2fsck exits 1 after fixing, with may_fail), so it is
            # replayed and must exit as logged
            steps.append(("host", e))
            continue
        # The VM's clock can run ahead of the host's, so a boot's last entries may sort after the host steps that followed it,
        # even after the next vm-run.sh call's start. Every boot starts by opening the volume: until the last call's mark is seen, a
        # VM entry belongs to the boot before it (dropped when that one failed or lies before the recipe's truncate: a build
        # restarted after ENOSPC).
        groups = [s[1] for s in steps if s[0] == "vm"]
        if groups and not marked and e["argv"][:1] == ["mount"]:
            groups[-1].opened = True
        owner = groups[-1] if groups and groups[-1].opened else (groups[-2] if len(groups) > 1 else None)
        if owner is not None and e.get("exit") in (0, None):   # a failed VM step changed nothing the build kept
            owner.append(e)
    return image, [s for s in steps if s[0] == "host" or not s[1].dead]


def real_paths(text, values):
    """`text` with each placeholder ($NAME followed by / or the end) replaced by its value."""
    for name, value in values.items():
        text = re.sub(re.escape("$" + name) + r"(?=[/\\]|$|[^\w])", lambda m, v=str(value): v, text)
    return text


def base_steps(build, steps):
    """(how many of the recipe's `steps` lie above the log's `base:` note, the folder their disks are kept in), or (0, None). The base's last
    boot may have more entries than the part above the note shows: the VM's clock can run ahead, so its last ones sort behind the note."""
    note = None if build.get("base_fixture") else fl.base_note(build)
    if not note:
        return 0, None
    log = build["log"]
    at = max(n for n, e in enumerate(log) if e.get("kind") == "note" and str(e.get("text", "")).startswith("base:"))
    argvs = lambda some: [[e["argv"] for e in (s if w == "vm" else [s])] for w, s in some]  # noqa: E731
    above = recipe({**build, "log": log[:at]})[1]
    own, whole = argvs(above), argvs(steps[:len(above)])
    boot = max((n for n, (w, _) in enumerate(above) if w == "vm"), default=None)
    if len(whole) < len(own) or any(b != (w[:len(b)] if n == boot else w) for n, (b, w) in enumerate(zip(own, whole))):
        raise Fatal("the log's steps on the shared base come before the base's own")
    said = json.dumps(whole).replace(fl.log_slug(build), "base")
    return len(own), el.bases_root() / el.FS / f"{note[0]}-replay-{hashlib.sha256(said.encode()).hexdigest()[:12]}"


def run(steps, first, img, wdir, values, env, seed):
    """The recipe's `steps`, the first of them number `first`, on the disks in `wdir`."""
    for n, (where, s) in enumerate(steps, first):
        if where == "host":
            argv = [real_paths(a, values) for a in fl.entry_argv(s)]   # an argument's bytes that are not UTF-8 as they ran (argv_raw)
            r = subprocess.run(argv, env=env, capture_output=True, text=True, errors="replace")   # a tool may print bytes that are no text
            if r.returncode != (s.get("exit") or 0):
                raise Fatal(f"host step {n} exit {r.returncode}: {' '.join(argv)[:100]}: {(r.stdout + r.stderr).strip()[-160:]}")
        elif s.old:
            try:
                oldkernel.boot(img, s, s.kernel, wdir, f"vm-replay-{n}")
            except el.Fatal as e:
                raise Fatal(f"VM step group {n}: {e}")
        else:
            f = wdir / f"replay-{n}.jsonl"   # vmjob.py replay puts $MOUNT, $REPO and $TOOLS back in the VM
            f.write_text("".join(json.dumps({"case": e.get("cases_introduced") or [], "argv": fl.entry_argv(e)}) + "\n" for e in s),
                         encoding="utf-8")
            crash = any(len(e["argv"]) > 2 and os.path.basename(e["argv"][1]) == "fsop.py" and e["argv"][2] == "crash" for e in s)
            kw = {"crash": True} if crash else {}
            if s.kernel and s.kernel != el.kernel():   # an older-writer build booted another kernel (envlib kernel_version)
                kw["kernel_version"] = s.kernel
            if s.gdb:   # the boot ran under the kernel debugger (gdbcut.py): the same script cuts it again
                kw["gdb"] = s.gdb
            try:   # a logged crash step (fsop.py crash) ends its boot without an unmount: vm-run.sh --crash accepts that end
                el.vm_job(img, ["replay", "--seed", seed, "--file", f], work=wdir, label=f"vm-replay-{n}", **kw)
            except el.Fatal as e:
                raise Fatal(f"VM step group {n}: {e}")


def rebuild(build, wdir, steps, end):
    """Make the disks that the first `end` of the recipe's steps leave, in the empty folder `wdir`, under the names that the log has for them."""
    slug = fl.log_slug(build)
    seed = fl.content_seed(build, slug)
    img = wdir / recipe(build)[0]
    values = {"REPO": REPO, "WORK": wdir, "TOOLS": el.TOOLS}
    env = el.tool_env()
    env.update({"IMG": str(img), "SEED": seed})
    if build.get("base_fixture"):
        fromstore.unpack_base(el.FS, slug, build["base_fixture"]["images"], wdir)
    done, kept = base_steps(build, steps)
    if done > end:   # the base's kept disks are those after all of its steps
        done = 0
    if done:
        with el.made_once(kept) as tmp:
            if tmp:
                run(steps[:done], 0, img, wdir, values, env, seed)
            for p in sorted(wdir.glob(f"{slug}-img*.dd") if tmp else kept.glob("base-img*.dd")):
                el.copy_sparse(p, tmp / p.name.replace(slug, "base") if tmp else wdir / p.name.replace("base", slug, 1))
            source = (wdir if tmp else kept) / "source"
            if source.is_dir():
                el.copy_sparse(source, (tmp or wdir) / "source")
    run(steps[done:end], done, img, wdir, values, env, seed)


def replay(fs, slug, work):
    folder = REPO / "images" / fs
    build = json.loads((folder / f"{slug}.build.json").read_text(encoding="utf-8"))
    orig_tally = folder / f"{slug}.tally.json"
    if not orig_tally.is_file():
        raise Fatal(f"{orig_tally.name} is missing: run tally.py fixture {slug} first")
    el.use(fs)
    build["log"] = [{**e, "argv": fl.entry_argv(e)} if e.get("argv_raw") else e for e in build["log"]]
    fl.use_drives(build)
    image, steps = recipe(build)
    wdir = Path(work) / slug
    if wdir.exists():
        shutil.rmtree(wdir)
    wdir.mkdir(parents=True)
    img = wdir / image
    rebuild(build, wdir, steps, len(steps))
    mod = tl.plugin(fs)
    rules = tl.load_rules(fs)
    tally = json.loads(orig_tally.read_text(encoding="utf-8"))
    # every file the original tally walked (a multi-file fixture: the external journal device too), rebuilt as the raw work disk
    # beside the image, under the log's name for it (the store's <slug>-img1.vhdx is the rebuild's <log_slug>-img1.dd); the image first, so a
    # case keeps the first file that holds it
    logged = lambda name: fl.log_slug(build) + name[len(slug):] if name.startswith(f"{slug}-img") else name  # noqa: E731
    files = [(logged(fl.work_name(e["file"])), e.get("role"), e.get("tallied")) for e in tally.get("images") or []
             if isinstance(e, dict) and e.get("role") != "image" and e.get("file")]
    walked = [img.name] + [name for name, _, tallied in files if tallied]
    disks = [(img, "image")] + [(wdir / name, role) for name, role, _ in files if (wdir / name).is_file()]
    forms = {}
    for name in walked:
        f = wdir / name
        if not f.is_file():
            raise Fatal(f"the rebuild has no {f.name} (the original tally walked {name})")
        facts = tl.file_facts(mod, f, [d for d in disks if d[0] != f])
        for cid, where in tl.match(facts, rules, mod.VOLUME_PREFIXES).items():
            forms.setdefault(cid, where)
    (wdir / f"{slug}.replay.forms.json").write_text(json.dumps({"slug": slug, "forms": forms}, indent=1, sort_keys=True) + "\n",
                                                    encoding="utf-8")
    orig = tl.held(tally["cases"])
    only_o, only_r = sorted(set(orig) - set(forms)), sorted(set(forms) - set(orig))
    return len(steps), forms, only_o, only_r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    ap.add_argument("--fs")
    ap.add_argument("--work", default="/root/corpus-replay")
    ap.add_argument("--recipe", action="store_true")
    a = ap.parse_args()
    a.fs = a.fs or el.formats.fs_of(a.slug)
    try:
        record = REPO / "images" / a.fs / f"{a.slug}.build.json"
        build = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else {}
        if build.get("kind") == "closed":
            wrong = fromstore.check_closed(a.fs, a.slug, build, a.work)
            print(f"replay {a.slug}: " + (wrong or "a closed build, not rebuilt; the stored image's disk has the record's SHA-256"))
            return 1 if wrong else 0
        if a.recipe:
            build = json.loads(record.read_text(encoding="utf-8"))
            _, steps = recipe(build)
            for where, s in steps:
                print(f"host: {' '.join(s['argv'])}" if where == "host" else
                      "vm:   " + " ; ".join(" ".join(e["argv"]) for e in s))
            return 0
        if os.name == "posix" and os.geteuid() != 0:
            print("error: run as root (KVM and the build VM)", file=sys.stderr)
            return 2
        n, forms, only_o, only_r = replay(a.fs, a.slug, a.work)
        if only_o or only_r:
            print(f"replay {a.slug}: {n} steps; tally differs: only in the original {', '.join(only_o) or '-'}; "
                  f"only in the rebuild {', '.join(only_r) or '-'}")
            return 1
        print(f"replay {a.slug}: {n} steps replayed; the rebuild tallies the same {len(forms)} cases as the original")
        return 0
    except (Fatal, el.Fatal, tl.Fatal) as e:
        print(f"replay {a.slug}: {e}")
        return 1
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
