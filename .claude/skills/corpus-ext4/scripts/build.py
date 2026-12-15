#!/usr/bin/env python3
"""ext4 build (corpus-build section 3, steps 2 to 4): prepare the base, run each case's trigger on it in the build VM, and put the
image beside the fixture's sidecar files, every action logged.

Usage (in WSL as root):
    python3 .claude/skills/corpus-ext4/scripts/build.py <slug> [--packing catalog/ext4/packing.json] [--work /root/corpus-build]

prepare.py builds the base at the smallest size that keeps the configuration; when a trigger runs out of space (ENOSPC), the
whole build restarts at twice the size, up to 4 GiB (envlib.MAX_SIZE), with a note in the record. Then one VM boot (vm-run.sh, logged with every case's ID) mounts the image with the configuration's
mount options and runs each case's trigger (catalog/ext4/triggers/<CASE-ID>.sh) in the packing's order, each logged inside the
VM with --case, with MNT, SEED (the slug) and CONTENT (the content generator) set; then sync and unmount. The VM's entries are
merged into the record. Then each case's host step after the driver, when it has one (catalog/ext4/triggers/<CASE-ID>.post.sh:
a field edit on the unmounted image, logged, with a note; `# after: mount` in it has the driver mount and unmount the image once
more). The log ends with the last step that changes the image. Then the sparse raw work image is written into the image store
(fixturelib.image_dir("ext4"), never git) as <slug>-img0.vhdx, a dynamic VHDX with 1 MiB blocks (fixturelib.store_image; each
other file of the fixture its own VHDX), without the logger: storing it is not a build step. The log holds no image hashes (the
manifest, which observe writes, is the only place that does): replay.py checks that the log is complete. As its last step the
build validates the build record against its schema (fixturelib.validate_written).

With a design file as --packing (catalog/ext4/designs/<slug>.json; corpus-build "Build from a design") there are no triggers: the
design's steps run instead, consecutive VM steps in one boot (vmjob.py steps), host steps on the unmounted image between boots
(HOST_TOOLS; with a design's older e2fsprogs, its tools by full path), a note on each group (run_steps). A design's "writers" boot
its older kernel for every VM step (envlib.use_writers, called by prepare). A design's last VM step may be a crash step, {"crash":
"poweroff"|"shutdown"|"shutdown-logflush", "case": [...]}: the VM boot ends with the volume mounted (fsop.py crash, then vmjob.py
powers the VM off without sync or unmount; vm-run.sh --crash accepts that end), so the image is left as a power cut or
EXT4_IOC_SHUTDOWN leaves it (journal to replay, orphans of files held open by `fsop.py hold-unlinked`, fast commits). Commit what
must be on the disk before it (`sync -f`, `sync FILE`). {"crash": "gdb", "symlink": [TARGET, LINK], "gdb": "<repo path of a gdb
script>", "case": [...]} cuts inside the operation instead: the boot runs under the host's kernel debugger (gdbcut.py, vm-run.sh
--gdb), the VM makes the symlink after its result line, and the script's breakpoint kills the VM inside it. Only host steps may follow it (field edits of the crashed image: nothing
mounts it again). The build record has the crash step's entry and a note.

A host step may carry "env": {"NAME": "value", ...}: variables the tool runs with (an e2fsprogs debug or test variable that stops it
at a known point, for example). They are logged as part of the command (`env NAME=value tool ...`), so replay.py runs it the same.
A host step may carry "user": N (a non-root uid): it runs under `setpriv --reuid=N --regid=N --clear-groups` keeping only
CAP_DAC_OVERRIDE (logged, so replay runs it the same); as the design's first step, a whole mke2fs format of $IMG as that user
replaces the volume prepare made (mke2fs before v1.42.8 gives the root directory the uid of a non-root user: EXT4-OWNER-006).
A host step `$FUSE2FS -- TOOL ARGS...` runs TOOL (FUSE_TOOLS) on $IMG mounted read-write by fuse2fs (env.tsv `fuse2fs` row) at
@MNT, then unmounts and waits for fuse2fs (tools/corpus/common/fusemount.py): what only fuse2fs writes (EXT4-STATE-008).
A VM step may carry "kernel": "<version>" (an env.tsv `linux@<version>` row: an older kernel, or a variant such as 7.3-qfmtv1):
its boot runs that kernel instead of the design's (consecutive VM steps with the same "kernel" share one boot); the logged
vm-run.sh --kernel names it, so replay.py boots it again, and a note on the group names the kernel and its env.tsv row.
A design whose configuration has a "journal_device" ({"format": [mke2fs, "-O", "journal_dev", ...], "size": "8M"}) gets a second
file <slug>-img1.dd, the external journal device (prepare.py); every VM boot has it as /dev/vdb (envlib.vm_job attaches the
image's -img<N> siblings), and the image store gets every <slug>-img<N>.dd of the build as its own <slug>-img<N>.vhdx. Host steps may name it as $JIMG.
A host step `$POKE $JIMG OFFSET HEX [ELSE_HEX]` writes bytes into the journal device at OFFSET (a sum such as 1024+56), checksums
left stale (tools/corpus/common/poke.py): the invariant breaks of the journal device, which debugfs will not open.

Prints one line. Exit 0 when built, 1 when a step failed, 2 when it could not run.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import envlib as el  # noqa: E402
import prepare as pp  # noqa: E402
sys.path.insert(0, str(el.COMMON))
import fixturelib as fl  # noqa: E402


def post_step(case, img, record, slug, fx):
    """A case's host step after the driver: catalog/ext4/triggers/<ID>.post.sh, when it exists, runs on the host on the unmounted
    image (IMG, SEED, the pinned tools on PATH), logged with --case; what it printed goes into a note that says the build edited the
    image after the driver. A `# after: mount` line in it then has the driver mount the image read-write and unmount it (vmjob.py
    cycle); its ext4 warnings are expected of a state and go into a note, not a failure."""
    post = el.TRIGGERS / f"{case}.post.sh"
    if not post.is_file():
        return
    rel = post.relative_to(el.REPO).as_posix()
    _, out = el.log(record, "bash", post, case=[case], extra_env={"IMG": str(img), "SEED": slug}, output=True)
    el.log_note(record, f"{case}: the build edited the image on the host after the driver ({rel}): " + "; ".join(out), case=[case])
    if re.search(r"^# after: mount\s*$", post.read_text(encoding="utf-8"), re.M):
        opts = ",".join(fx["configuration"].get("mount", []))
        res = el.vm_job(img, ["cycle", "--opts", opts, "--case", case], record=record, case=[case], work=img.parent,
                        label=f"vm-after-{case}")
        problems = el.kernel_problems(res["dmesg"])
        el.log_note(record, f"{case}: driver mount after the host step: linux {res['uname']}; kernel log: "
                    + ("; ".join(problems) if problems else "no ext4 warning or error"), case=[case])


# Host steps of a design's step list (the unmounted image between VM boots: field edits, journal writes by debugfs), allow-listed
# like the VM's steps (vmjob.STEP_TOOLS) so the log stays translatable.
HOST_TOOLS = ("tune2fs", "debugfs", "e2fsck", "resize2fs", "e2label")
# mke2fs as a host step only in its super-only form, `-S` (EXT4-JOURNAL-082: the superblock and group descriptors rewritten on an
# existing image, its inodes and data kept); any other mke2fs run would replace the image the earlier steps made.
SUPER_ONLY_TOOLS = ("mke2fs", "mkfs.ext4")

# What a `$FUSE2FS -- TOOL ...` host step may run on the image mounted by fuse2fs (tools/corpus/common/fusemount.py TOOLS)
FUSE_TOOLS = ("truncate", "touch", "mkdir", "rm", "rmdir", "mv", "ln", "chmod", "chown", "setfattr")

ENV_NAME = re.compile(r"^[A-Z_][A-Z0-9_]*$")   # a host step's "env" names: plain variable names, nothing that is a path

VM_MOUNT = "/run/m"   # where vmjob.py mounts the volume in the build VM ($MOUNT in its log)
CRASH_MODES = ("poweroff", "shutdown", "shutdown-logflush", "gdb")   # fsop.py crash MODE: the design's {"crash": MODE, "case": [...]} step


def phases(steps):
    """Consecutive steps grouped by where they run: [("vm", [steps]), ("host", [steps]), ...]. A VM step's "kernel" (another
    writer kernel for its boot) starts a group of its own when it differs from the step before."""
    out = []
    for s in steps:
        where = s.get("where", "vm")
        if where not in ("vm", "host"):
            raise el.Fatal(f"step with where={where!r}: vm or host")
        if where == "host" and "kernel" in s:
            raise el.Fatal("a host step has no \"kernel\" (it boots nothing)")
        if out and out[-1][0] == where and (where == "host" or out[-1][1][-1].get("kernel") == s.get("kernel")):
            out[-1][1].append(s)
        else:
            out.append((where, [s]))
    return out


def step_kernel(group):
    """The kernel version a VM step group boots: its steps' "kernel" (an env.tsv `linux@<version>` row, e.g. "6.12" or
    "7.3-qfmtv1"), else None (the design's writer kernel, envlib.kernel()). The logged vm-run.sh --kernel names it, so replay.py
    boots it again."""
    k = group[0].get("kernel")
    if k is None:
        return None
    k = str(k)
    if f"linux@{k}" not in el.env() and k != el.env()["linux"][0]:
        raise el.Fatal(f"step kernel {k!r}: {el.ENV_TSV} has no linux@{k} row (corpus-ext4-setup builds other kernels)")
    return k


def check_crash(steps):
    """A crash step is a VM step with a known mode, and every step after it is a host step (it ends the last VM boot; host steps
    may edit the crashed image, nothing mounts it again). Raises Fatal otherwise."""
    for i, s in enumerate(steps):
        if "crash" not in s:
            continue
        if s.get("where", "vm") != "vm" or s["crash"] not in CRASH_MODES \
                or any(t.get("where", "vm") != "host" for t in steps[i + 1:]):
            raise el.Fatal(f"crash step {s['crash']!r}: one of {', '.join(CRASH_MODES)}, a VM step, the design's last VM step "
                           "(only host steps may follow it)")


def crash_argv(s):
    """The VM command of a crash step: `$FSOP crash MODE $MOUNT`; with "during_verity": "$MOUNT/<file>" (and "after_blocks": N)
    the crash lands while FS_IOC_ENABLE_VERITY builds that file's Merkle tree (fsop.py crash --during-verity)."""
    argv = ["$FSOP", "crash", s["crash"], "$MOUNT"]
    if s["crash"] == "gdb":   # the operation the breakpoint cuts, run last in the VM (fsop.py crash gdb --then-symlink)
        if not (isinstance(s.get("symlink"), list) and len(s["symlink"]) == 2 and isinstance(s.get("gdb"), str)):
            raise el.Fatal('crash step "gdb": "symlink": [TARGET, LINK] and "gdb": the repository path of a gdb script')
        argv += ["--then-symlink", *map(str, s["symlink"])]
    if s.get("during_verity"):
        argv += ["--during-verity", s["during_verity"], "--after-blocks", str(int(s.get("after_blocks", 1)))]
    return argv


def user_argv(s):
    """A host step's "user": N (a non-root uid; the gid is the same number) as the logged wrapper that runs the tool with real and
    effective uid and gid N and no supplementary groups, keeping only CAP_DAC_OVERRIDE (ambient) so it can still open the image in
    root's work folder. A tool that records who ran it (mke2fs before v1.42.8 makes the root directory owned by getuid() when
    geteuid() is not 0: EXT4-OWNER-006) then records N. [] without "user"."""
    u = s.get("user")
    if u is None:
        return []
    if not isinstance(u, int) or isinstance(u, bool) or not 0 < u < 0xFFFFFFFF:
        raise el.Fatal(f"host step user: a non-root numeric uid: {u!r}")
    return ["setpriv", f"--reuid={u}", f"--regid={u}", "--clear-groups", "--inh-caps=+dac_override",
            "--ambient-caps=+dac_override"]


def host_argv(s, img, slug, first=False):
    """A design host step's command as it runs and is logged: placeholders filled, the allow-list checked, an older writer's tool
    by full path, and its "env" as a leading `env NAME=value ...` (so the log, and replay, carry it). `first`: the step is the
    design's first step (where a "user" format of $IMG may replace the image prepare made)."""
    names = {"$JIMG": img.parent / img.name.replace("-img0.", "-img1."), "$IMG2": img.parent / img.name.replace("-img0.", "-img2."),
             "$OTHER": img.parent / "other-volume.dd", "$IMG": img}   # longest first: $IMG is a prefix of $IMG2
    argv = []
    for a in s["argv"]:
        a = str(a).replace("$SEED", slug)
        for k, v in names.items():
            a = a.replace(k, str(v))
        argv.append(a)
    loop = []
    if argv[0] == "$LOOPDEV":   # `$LOOPDEV FILE -- TOOL ...`: TOOL runs with FILE on a loop device as @LOOP@ (loopdev.py)
        if len(argv) < 4 or argv[2] != "--":
            raise el.Fatal(f"host step $LOOPDEV: `$LOOPDEV FILE -- TOOL ARGS...`: {' '.join(argv)[:120]}")
        loop, argv = ["python3", str(el.COMMON / "loopdev.py"), argv[1], "--"], argv[3:]
    if argv[0] == "$FUSE2FS":   # `$FUSE2FS -- TOOL ARGS...`: TOOL runs on $IMG mounted by fuse2fs at @MNT (fusemount.py)
        if loop or len(argv) < 3 or argv[1] != "--" or os.path.basename(argv[2]) not in FUSE_TOOLS:
            raise el.Fatal(f"host step $FUSE2FS: `$FUSE2FS -- TOOL ARGS...` with TOOL one of {', '.join(FUSE_TOOLS)} and "
                           f"@MNT for the mount point: {' '.join(argv)[:120]}")
        row = el.env().get("fuse2fs")
        if not row or len(row) < 2:
            raise el.Fatal(f"{el.ENV_TSV} has no fuse2fs row (corpus-ext4-setup setup-wsl-tools.sh builds it)")
        env = s.get("env") or {}
        if not isinstance(env, dict) or any(not ENV_NAME.match(str(k)) for k in env):
            raise el.Fatal(f"host step env: an object of variable names (A-Z, 0-9, _): {env!r}")
        return (["env"] + [f"{k}={v}" for k, v in env.items()] if env else []) \
            + ["python3", str(el.COMMON / "fusemount.py"), str(Path(row[1]) / "bin" / "fuse2fs"), str(img), "--"] + argv[2:]
    if argv[0] == "$POKE":   # `$POKE $JIMG OFFSET HEX [ELSE_HEX]`: bytes written into the journal device, which debugfs
        # refuses to open (lib/ext2fs/openfs.c:297-300); nothing is recomputed (tools/corpus/common/poke.py)
        if loop or len(argv) not in (4, 5) or argv[1] != str(names["$JIMG"]):
            raise el.Fatal(f"host step $POKE: `$POKE $JIMG OFFSET HEX [ELSE_HEX]`: {' '.join(argv)[:120]}")
        return ["python3", str(el.COMMON / "poke.py")] + argv[1:]
    if argv[0] == "$OLDVM":   # `$OLDVM KERNEL JOBFILE $IMG`: the job file's lines run on the image under an older kernel (2.x)
        # or the arm64 guest with 64 KiB pages, whose userspace is the static oldinit alone (vm/oldvm.sh, the initramfs route;
        # WSL's glibc does not start on 2.6)
        route = argv[1].startswith("2.") or argv[1].endswith("-arm64-64k")   # a 2.x kernel, or the 64 KiB-page arm64 guest
        if loop or len(argv) != 4 or argv[3] != str(img) or not route or not Path(argv[2]).is_file():
            raise el.Fatal(f"host step $OLDVM: `$OLDVM 2.x|7.3-arm64-64k JOBFILE $IMG` (a job file in the repository): "
                           f"{' '.join(argv)[:120]}")
        if f"linux@{argv[1]}" not in el.env():
            raise el.Fatal(f"host step $OLDVM: {el.ENV_TSV} has no linux@{argv[1]} row")
        return ["sh", str(el.OLDVM), "--kernel", argv[1], "--job", argv[2], argv[3]]
    tool = os.path.basename(argv[0])
    if tool == "truncate" and not loop:   # grow the image before a boot that resizes the volume online (fsop.py resize):
        # exactly `truncate --size SIZE $IMG` with SIZE above the image's size (`-s` is the format's own truncate, where replay
        # starts its recipe, so it is not taken here)
        if len(argv) != 4 or argv[1] != "--size" or argv[3] != str(img) or el.parse_size(argv[2]) <= img.stat().st_size:
            raise el.Fatal(f"host step truncate: only `truncate --size SIZE $IMG` growing the image: {' '.join(argv)[:120]}")
        return argv
    # mke2fs: its super-only form (-S), or, through $LOOPDEV, a volume other than the fixture's image attached to the journal
    # device (-J device=@LOOP@: a second user of an external journal, $IMG2 or the throwaway $OTHER)
    attach = bool(loop) and any("device=@LOOP@" in a for a in argv) and str(img) not in argv
    # a whole format of $IMG run as a non-root "user" (a writer that records who ran it, EXT4-OWNER-006): only as the design's
    # first step, so it replaces the empty volume prepare made before any step wrote to it (the VM steps after it make /cases)
    user_format = s.get("user") is not None and first and not loop and str(img) in argv
    if tool in SUPER_ONLY_TOOLS and "-S" not in argv[1:] and not attach and not user_format:
        raise el.Fatal(f"host step {tool}: only its super-only form (-S: superblock and descriptors rewritten, data kept), or "
                       "through $LOOPDEV with -J device=@LOOP@ on another file than $IMG, or a format of $IMG as a \"user\" "
                       "in the design's first step")
    if tool not in HOST_TOOLS + SUPER_ONLY_TOOLS:
        raise el.Fatal(f"host step not on the allow-list ({', '.join(HOST_TOOLS + SUPER_ONLY_TOOLS)}): {' '.join(argv)[:120]}")
    if "e2fsprogs" in el.WRITERS and argv[0] in HOST_TOOLS + SUPER_ONLY_TOOLS:
        argv[0] = el.e2fs(argv[0])   # the design's older e2fsprogs, by full path so the log names it
    env = s.get("env") or {}
    if not isinstance(env, dict) or any(not ENV_NAME.match(str(k)) for k in env):
        raise el.Fatal(f"host step env: an object of variable names (A-Z, 0-9, _): {env!r}")
    if user_format and tool in SUPER_ONLY_TOOLS and "-S" not in argv[1:]:   # as prepare.py runs the format: its fixed time and
        env = {"E2FSPROGS_FAKE_TIME": str(el.FORMAT_TIME), **el.writer_env(), **env}   # the writer's own mke2fs.conf
    # "hostname": a tool that writes the host's name into the image (e2fsck's MMP block: mmp_nodename) runs in a UTS namespace
    # of its own with that name, so the image holds no machine name
    host = s.get("hostname")
    if host is not None and not re.fullmatch(r"[a-z][a-z0-9-]{0,30}", str(host)):
        raise el.Fatal(f"host step hostname: lowercase letters, digits, hyphens: {host!r}")
    uts = ["unshare", "--uts", "sh", "-c", f'hostname {host} && exec "$@"', "sh"] if host else []
    return (["env"] + [f"{k}={v}" for k, v in env.items()] if env else []) + uts + user_argv(s) + loop + argv


def run_steps(fx, img, record, slug):
    """A design's steps (fx["steps"]): each VM group in one boot (vmjob.py steps), each host step logged on the host; a note on
    the kernel log after each boot. Raises Fatal on a step that fails or a kernel warning."""
    opts = ",".join(fx["configuration"].get("mount", []))
    steps = fx["steps"]
    check_crash(steps)
    for n, (where, group) in enumerate(phases(steps)):
        cases = sorted({c for s in group for c in s.get("case") or []})
        if where == "vm":
            f = img.parent / f"steps-{n}.jsonl"
            crash = "crash" in group[-1]
            f.write_text("".join(json.dumps({"case": s.get("case") or [],
                                             "argv": crash_argv(s) if "crash" in s else s["argv"]}) + "\n"
                                 for s in group), encoding="utf-8")
            kver = step_kernel(group)
            gdb = group[-1].get("gdb") if crash and group[-1]["crash"] == "gdb" else None   # gdbcut.py: the cut point
            res = el.vm_job(img, ["steps", "--opts", opts, "--seed", slug, "--file", f], record=record, case=cases,
                            work=img.parent, label=f"vm-steps-{n}", crash=crash, kernel_version=kver, gdb=gdb)
            problems = el.kernel_problems(res["dmesg"])
            krow = el.env().get(f"linux@{kver}") or el.env()["linux"]
            own = f" (the steps' own kernel {kver}: env.tsv {' '.join(krow[:2])})" if kver else ""
            el.log_note(record, f"build VM (steps group {n}): linux {res['uname']}{own}; {len(problems)} ext4 warning or error "
                                "line(s) in its kernel log"
                        + (f"; the boot ended by the crash step ({group[-1]['crash']}) with the volume mounted, no sync, no unmount: "
                           "vm-run.sh exit 0 with --crash, no exit file from the VM, the image left as a power cut leaves it"
                           if crash else ""), case=cases if crash else ())
            if problems and not fx.get("kernel_warnings_expected"):
                raise el.Fatal(f"kernel log: {problems[0]}")
        else:
            done = []
            for s in group:
                argv = host_argv(s, img, slug, first=s is steps[0])
                rc, out = el.log(record, *argv, case=s.get("case") or [], check=False, output=True)
                if rc != 0 and not s.get("may_fail"):
                    raise el.Fatal(f"host step exit {rc}: {' '.join(argv)[:120]}: {' '.join(out)[-200:]}"
                                   f"{el.space_mark(' '.join(out))}")
                done.append(" ".join(argv))   # whole: a cut inside the image path leaves a machine path the logger cannot
                                              # put the $WORK placeholder back into (lint machine-path)
            el.log_note(record, "the build edited the image on the host between driver steps: " + "; ".join(done), case=cases)


def build(slug, packing, work):
    start = None
    while True:
        img, record, fx, size = pp.prepare(slug, packing, work, start)
        try:
            if fx.get("steps"):
                run_steps(fx, img, record, slug)
                res = None
                break
            for c in fx["cases"]:
                if not (el.TRIGGERS / f"{c}.sh").is_file():
                    raise el.Fatal(f"no trigger for {c}")
            job = ["build", "--opts", ",".join(fx["configuration"].get("mount", [])), "--seed", slug]
            job += [x for c in fx["cases"] for x in ("--case", c)]
            res = el.vm_job(img, job, record=record, case=fx["cases"], work=img.parent, label="vm-build")
            break
        except el.Fatal as e:
            if not el.out_of_space(str(e)) or size * 2 > el.MAX_SIZE:
                raise
            why = str(e)[-160:].replace(VM_MOUNT, "$MOUNT")   # the VM's own mount point, which its logger writes as $MOUNT
            el.log_note(record, f"the build ran out of space at {el.size_text(size)} ({why}); "
                                f"restarting the build at {el.size_text(size * 2)}")
            start = size * 2
    if res is not None:
        problems = el.kernel_problems(res["dmesg"])
        el.log_note(record, f"build VM: linux {res['uname']}; {len(problems)} ext4 warning or error line(s) in its kernel log")
        if problems:
            raise el.Fatal(f"kernel log: {problems[0]}")
        for c in fx["cases"]:
            post_step(c, img, record, slug, fx)
    store = fl.image_dir("ext4", create=True)
    for f in [img] + el.sibling_disks(img):   # the image and the fixture's other files (an external journal device: -img1),
        fl.store_image(f, store / fl.stored_name(f.name))   # each its own dynamic VHDX; storing is not a build step
    fl.validate_written([record], "build")
    return store / fl.stored_name(img.name)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    ap.add_argument("--packing", default=str(pp.DEFAULT_PACKING))
    ap.add_argument("--work", default="/root/corpus-build")
    a = ap.parse_args()
    if os.geteuid() != 0:
        print("error: run as root (KVM and the build VM)", file=sys.stderr)
        return 2
    try:
        dest = build(a.slug, a.packing, a.work)
        print(f"build {a.slug}: {dest.name} built and logged")
        return 0
    except (el.Fatal, fl.Fatal) as e:
        print(f"build {a.slug}: {e}")
        return 1
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
