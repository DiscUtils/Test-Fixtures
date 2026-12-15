#!/usr/bin/env python3
"""Replay a fixture's log (plan A3): rebuild the image from the `run` entries of images/<fs>/<slug>.build.json on a fresh image,
then tally the rebuild and compare the cases it holds with the original's tally (images/<fs>/<slug>.tally.json). A step of the
build flow (fixture.md section 5): it shows the log is complete, since the log holds no image hashes.

The recipe is the log from the last `truncate` of the image on (the size prepare settled on), to its last entry (the last step that
changes the image). The log writes paths with placeholders (fixture.md "Placeholders"); replay puts real ones back: $REPO is this
checkout, $WORK the replay's folder under --work (so the image is made there), $TOOLS the pinned tools' root, and in the VM $MOUNT
the VM's mount point. Host entries run on the host; the entries a build VM logged (`on` build-vm) run in one VM boot per logged
vm-run.sh call, as logged (vmjob.py replay, with MNT, SEED and CONTENT set as the build had them; a boot whose entries include `fsop.py crash` is run with
vm-run.sh --crash, as the build ran it: it ends with the volume mounted; a boot logged with another --kernel than the pinned one,
an older-writer build, boots that kernel again). Nothing is written to the fixture
or the image store; the rebuild and its tally stay under --work.

Usage (ext4: in WSL as root):
    replay.py SLUG [--fs ext4] [--work /root/corpus-replay] [--scripts DIR]
    replay.py SLUG --recipe        print the recipe (one line per step) and stop

--scripts is the format skill's scripts folder (default .claude/skills/corpus-<fs>/scripts; a staged copy works too).
Prints one line. Exit 0 when the rebuild tallies the same cases as the original, 1 when they differ (naming the case IDs) or a
step failed, 2 when it could not run. Python 3.9+, standard library only.
"""
import argparse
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
import fixturelib as fl  # noqa: E402
import tally as tl  # noqa: E402

VM_RUN = re.compile(r"(^|/)vm-run\.sh$")


class Fatal(Exception):
    pass


class VMGroup(list):
    """The entries of one logged vm-run.sh call, with the kernel version that call booted (`--kernel V`; None when not logged).
    `dead`: the call failed, so its entries are not replayed; `mounted`: its boot's first entry (the mount) has been seen;
    `gdb`: the gdb script of a call run through gdbcut.py (a crash step {"crash": "gdb"}), else None."""
    def __init__(self, kernel=None, dead=False, gdb=None):
        super().__init__()
        self.kernel = kernel
        self.gdb = gdb
        self.dead = dead
        self.mounted = False


def gdb_wrapped(argv):
    """(the gdb script, the vm-run.sh argv) of a call logged as `python3 .../gdbcut.py SCRIPT VMLINUX -- vm-run.sh ...`, else
    (None, argv)."""
    if len(argv) > 5 and os.path.basename(argv[1]) == "gdbcut.py" and argv[4] == "--":
        return argv[2], argv[5:]
    return None, argv


def logged_kernel(argv):
    """The value of a vm-run.sh call's --kernel, or None."""
    return next((argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--kernel"), None)


def recipe(build):
    """(image file name, [("host", entry) | ("vm", [entries])]) from the build record's log, from the last truncate of the image
    on."""
    log = [e for e in build.get("log", []) if isinstance(e, dict) and e.get("kind") == "run"]
    log.sort(key=lambda e: e.get("timestamp", ""))
    starts = [i for i, e in enumerate(log) if e.get("on") != "build-vm" and e["argv"][:2] == ["truncate", "-s"]]
    if not starts:
        raise Fatal("the log has no truncate of the image")
    steps, image = [], Path(log[starts[-1]]["argv"][-1].replace("\\", "/")).name
    for e in log[starts[-1]:]:
        gdb, vm_argv = gdb_wrapped(e["argv"])
        is_vm_run = e.get("on") != "build-vm" and any(VM_RUN.search(a) for a in vm_argv[:1])
        if is_vm_run:
            # a failed vm-run.sh call changed nothing the build kept: its boot's entries are taken in and dropped
            steps.append(("vm", VMGroup(logged_kernel(vm_argv), dead=e.get("exit") not in (0, None), gdb=gdb)))
            continue
        if e.get("on") != "build-vm":
            # a host step that exited nonzero may have changed the image (e2fsck exits 1 after fixing, with may_fail), so it is
            # replayed and must exit as logged
            steps.append(("host", e))
            continue
        # The VM's clock can run ahead of the host's, so a boot's last entries may sort after the host steps that followed it,
        # even after the next vm-run.sh call's start. Every boot starts with its mount: until the last call's mount is seen, a
        # VM entry belongs to the boot before it (dropped when that one failed or lies before the recipe's truncate: a build
        # restarted after ENOSPC).
        groups = [s[1] for s in steps if s[0] == "vm"]
        if groups and not groups[-1].mounted and e["argv"][:1] == ["mount"]:
            groups[-1].mounted = True
        owner = groups[-1] if groups and groups[-1].mounted else (groups[-2] if len(groups) > 1 else None)
        if owner is not None and e.get("exit") in (0, None):   # a failed VM step changed nothing the build kept
            owner.append(e)
    return image, [s for s in steps if s[0] == "host" or not s[1].dead]


def real_paths(text, values):
    """`text` with each placeholder ($NAME followed by / or the end) replaced by its value."""
    for name, value in values.items():
        text = re.sub(re.escape("$" + name) + r"(?=[/\\]|$|[^\w])", lambda m, v=str(value): v, text)
    return text


def replay(fs, slug, work, scripts):
    sys.path.insert(0, str(scripts))
    import envlib as el  # the format's VM call and tool environment
    folder = REPO / "images" / fs
    build = json.loads((folder / f"{slug}.build.json").read_text(encoding="utf-8"))
    orig_tally = folder / f"{slug}.tally.json"
    if not orig_tally.is_file():
        raise Fatal(f"{orig_tally.name} is missing: run tally.py fixture {slug} first")
    image, steps = recipe(build)
    wdir = Path(work) / slug
    if wdir.exists():
        shutil.rmtree(wdir)
    wdir.mkdir(parents=True)
    img = wdir / image
    values = {"REPO": REPO, "WORK": wdir, "TOOLS": el.TOOLS}
    env = el.tool_env()
    env.update({"IMG": str(img), "SEED": slug})
    for n, (where, s) in enumerate(steps):
        if where == "host":
            argv = [real_paths(a, values) for a in s["argv"]]
            r = subprocess.run(argv, env=env, capture_output=True, text=True)
            if r.returncode != (s.get("exit") or 0):
                raise Fatal(f"host step {n} exit {r.returncode}: {' '.join(argv)[:100]}: {(r.stdout + r.stderr).strip()[-160:]}")
        else:
            f = wdir / f"replay-{n}.jsonl"   # vmjob.py replay puts $MOUNT, $REPO and $TOOLS back in the VM
            f.write_text("".join(json.dumps({"case": e.get("cases_introduced") or [], "argv": e["argv"]}) + "\n" for e in s),
                         encoding="utf-8")
            crash = any(len(e["argv"]) > 2 and os.path.basename(e["argv"][1]) == "fsop.py" and e["argv"][2] == "crash" for e in s)
            kw = {"crash": True} if crash else {}   # envlib before the crash step takes no `crash`
            if s.kernel and s.kernel != el.kernel():   # an older-writer build booted another kernel (envlib kernel_version)
                kw["kernel_version"] = s.kernel
            if s.gdb:   # the boot ran under the kernel debugger (gdbcut.py): the same script cuts it again
                kw["gdb"] = s.gdb
            try:   # a logged crash step (fsop.py crash) ends its boot without an unmount: vm-run.sh --crash accepts that end
                el.vm_job(img, ["replay", "--seed", slug, "--file", f], work=wdir, label=f"vm-replay-{n}", **kw)
            except el.Fatal as e:
                raise Fatal(f"VM step group {n}: {e}")
    mod = tl.plugin(fs)
    rules = tl.load_rules(fs)
    tally = json.loads(orig_tally.read_text(encoding="utf-8"))
    # every file the original tally walked (a multi-file fixture: the external journal device too), rebuilt as the raw work disk
    # of the same name beside the image (the store's <slug>-img1.vhdx is the rebuild's <slug>-img1.dd); the image first, so a
    # case keeps the first file that holds it
    walked = [img.name] + [fl.work_name(e["file"]) for e in tally.get("images") or []
                           if isinstance(e, dict) and e.get("tallied") and e.get("role") != "image" and e.get("file")]
    forms = {}
    for name in walked:
        f = wdir / name
        if not f.is_file():
            raise Fatal(f"the rebuild has no {f.name} (the original tally walked {name})")
        for cid, where in tl.match(mod.facts(f), rules, mod.VOLUME_PREFIXES).items():
            forms.setdefault(cid, where)
    (wdir / f"{slug}.replay.forms.json").write_text(json.dumps({"slug": slug, "forms": forms}, indent=1, sort_keys=True) + "\n",
                                                    encoding="utf-8")
    orig = tl.held(tally["cases"])
    only_o, only_r = sorted(set(orig) - set(forms)), sorted(set(forms) - set(orig))
    return len(steps), forms, only_o, only_r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    ap.add_argument("--fs", default="ext4")
    ap.add_argument("--work", default="/root/corpus-replay")
    ap.add_argument("--scripts")
    ap.add_argument("--recipe", action="store_true")
    a = ap.parse_args()
    scripts = Path(a.scripts) if a.scripts else REPO / ".claude" / "skills" / f"corpus-{a.fs}" / "scripts"
    try:
        if a.recipe:
            build = json.loads((REPO / "images" / a.fs / f"{a.slug}.build.json").read_text(encoding="utf-8"))
            _, steps = recipe(build)
            for where, s in steps:
                print(f"host: {' '.join(s['argv'])}" if where == "host" else
                      "vm:   " + " ; ".join(" ".join(e["argv"]) for e in s))
            return 0
        if os.name == "posix" and os.geteuid() != 0:
            print("error: run as root (KVM and the build VM)", file=sys.stderr)
            return 2
        n, forms, only_o, only_r = replay(a.fs, a.slug, a.work, scripts)
        if only_o or only_r:
            print(f"replay {a.slug}: {n} steps; tally differs: only in the original {', '.join(only_o) or '-'}; "
                  f"only in the rebuild {', '.join(only_r) or '-'}")
            return 1
        print(f"replay {a.slug}: {n} steps replayed; the rebuild tallies the same {len(forms)} cases as the original")
        return 0
    except Fatal as e:
        print(f"replay {a.slug}: {e}")
        return 1
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
