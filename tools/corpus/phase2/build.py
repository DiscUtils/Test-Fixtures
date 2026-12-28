#!/usr/bin/env python3
"""Build a fixture's image (corpus-build section 2): prepare.py's empty volume, then the design's steps on it, and the image in the
image store, every action logged.

Usage (in WSL as root):
    python3 tools/corpus/phase2/build.py <slug> [--packing FILE] [--work /root/corpus-build]

The format is the slug's first part (formats.py: its plug-in); --packing is as in prepare.py. When a step runs out of space (ENOSPC),
the whole build restarts at twice the size, up to 4 GiB (envlib.MAX_SIZE), with a note in the record; with "exact_size" it fails.

The design's "steps" run in order: consecutive VM steps in one boot (vmjob.py steps: the volume opened, the steps, then sync and
unmount), host steps ("where": "host") on the unmounted disks between boots, a note after each group. The log ends with the last step
that changes the image. Then each sparse raw disk <slug>-img<N>.dd is written into the image store (fixturelib.image_dir, never git)
as <slug>-img<N>.vhdx, a dynamic VHDX with 1 MiB blocks (fixturelib.store_image), without the logger: storing it is not a build step.
The log holds no image hashes (the manifest, which observe writes, is the only place that does): replay.py checks that the log is
complete. As its last step the build validates the build record against its schema (fixturelib.validate_written).

VM steps: {"case": [IDs], "argv": [...]}, a program of the allow-list (formats.STEP_TOOLS and the format's STEP_TOOLS) or a word:
`$CONTENT` (content.py), `$FSOP` (fsop.py), `$OPS` (the format's own scripts/ops.py), or one of the format's (its step_argv hook).
`$MOUNT` is the mount point, `$SEED` the slug, `$DEV` the volume's device, `$DEV1`, ... the other disks'. "kernel": "<version>" boots
another kernel (a `linux@<version>` row of the environment file) for its group; the logged vm-run.sh --kernel names it. On a 2.6
kernel a step is one operation of the old-vm.sh job (oldkernel.py), logged and replayed like the others.

A crash step, {"crash": "poweroff"|"shutdown"|"shutdown-logflush", "case": [...]}, is the last VM step: the boot ends with the volume
mounted (fsop.py crash, then vmjob.py powers the VM off without sync or unmount; vm-run.sh --crash accepts that end), the image as a
power cut or the shutdown ioctl leaves it. Commit what must be on the disk before it (`sync -f`, `sync FILE`). {"crash": "gdb",
"symlink": [TARGET, LINK], "gdb": "<repo path of a gdb script>"} cuts inside the operation: the boot runs under the host's kernel
debugger (gdbcut.py, vm-run.sh --gdb), the VM makes the symlink after its result line, and the script's breakpoint kills the VM inside
it. Only host steps may follow a crash step (nothing mounts the image again).

Host steps: a program of the format's HOST_TOOLS (its check_host_tool hook), or
  truncate --size SIZE $IMG    only to grow the image before a boot that resizes it (`-s` is the format's truncate, where replay starts)
  $LOOPDEV FILE -- TOOL ...    TOOL with FILE on a loop device as @LOOP@ (loopdev.py)
  $POKE $IMG<N> OFFSET HEX [ELSE_HEX]   bytes written at an offset, checksums left stale (poke.py), on the disks of POKE_DISKS
  a word of the format's (its host_argv hook)
`$IMG` is the image, `$IMG1`, ... the other disks (`$IMG2` also a second volume a step makes), `$SRC` the design's source tree (files
for mcopy, a folder a second mksquashfs appends), `$OTHER` a throwaway file. "may_fail":
true takes any exit code. "env": {"NAME": "value"} are variables the tool runs with, logged as part of the command (`env NAME=value
tool ...`), so replay runs it the same. "user": N (a non-root uid) runs it under `setpriv` as that user, keeping only
CAP_DAC_OVERRIDE. "hostname": "NAME" runs it in a UTS namespace of that name, so no machine name lands in the image.

A shared base: a design with "seed": "<word>" gets everything before its first host step (the formatted volume alone when that is its
first step) from a base that every design with the same
configuration, source, steps up to there (their cases too) and seed shares. `$SEED`, which contents are made from, is then that word in
all of them, not the slug. The base is built once per key, the SHA-256 of these, the rows of the environment file it uses and the engine's
scripts, under $CORPUS_BASES (default <work root>/corpus-bases, the work root $CORPUS_WORK_ROOT or /root); each design's disks are sparse
copies of its disks. The design's log has all the base's entries, under its own image names, then a note with the key and the seed
(`base: ...`, fixturelib.base_note). replay.py rebuilds a base once in the same way.

A packing file as --packing (fixtures built per case): one boot runs each case's trigger (catalog/<fs>/triggers/<CASE-ID>.sh) in the
packing's order, logged with --case, with MNT, SEED and CONTENT set; then each case's host step after the driver, when it has one
(<CASE-ID>.post.sh; `# after: mount` in it has the driver mount and unmount the image once more).

Prints one line. Exit 0 when built, 1 when a step failed, 2 when it could not run.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contents  # noqa: E402
import envlib as el  # noqa: E402
import formats  # noqa: E402
import oldkernel  # noqa: E402
import prepare as pp  # noqa: E402
import stale  # noqa: E402
sys.path.insert(0, str(el.COMMON))
import fixturelib as fl  # noqa: E402
import tally as tl  # noqa: E402


def post_step(case, img, record, slug, fx):
    """A case's host step after the driver: catalog/<fs>/triggers/<ID>.post.sh, when it exists, runs on the host on the unmounted
    image (IMG, SEED, the pinned tools on PATH), logged with --case; what it printed goes into a note that says the build edited the
    image after the driver. A `# after: mount` line in it then has the driver mount the image read-write and unmount it (vmjob.py
    cycle); its warnings are expected of a state and go into a note, not a failure."""
    post = el.TRIGGERS / f"{case}.post.sh"
    if not post.is_file():
        return
    rel = post.relative_to(el.REPO).as_posix()
    _, out = el.log(record, "bash", post, case=[case], extra_env={"IMG": str(img), "SEED": slug}, output=True)
    el.log_note(record, f"{case}: the build edited the image on the host after the driver ({rel}): " + "; ".join(out), case=[case])
    if re.search(r"^# after: mount\s*$", post.read_text(encoding="utf-8"), re.M):
        res = el.vm_job(img, ["cycle", *pp.mount_args(fx["configuration"]), "--case", case], record=record, case=[case], work=img.parent,
                        label=f"vm-after-{case}")
        problems = el.kernel_problems(res["dmesg"])
        el.log_note(record, f"{case}: driver mount after the host step: linux {res['uname']}; kernel log: "
                    + ("; ".join(problems) if problems else f"no {el.FS} warning or error"), case=[case])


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
        raise el.Fatal(f"step kernel {k!r}: {el.ENV_TSV} has no linux@{k} row (corpus-{el.FS}-setup builds the kernels)")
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
    geteuid() is not 0) then records N. [] without "user"."""
    u = s.get("user")
    if u is None:
        return []
    if not isinstance(u, int) or isinstance(u, bool) or not 0 < u < 0xFFFFFFFF:
        raise el.Fatal(f"host step user: a non-root numeric uid: {u!r}")
    return ["setpriv", f"--reuid={u}", f"--regid={u}", "--clear-groups", "--inh-caps=+dac_override",
            "--ambient-caps=+dac_override"]


def host_argv(s, img, slug, first=False, mtype=None):
    """A design host step's command as it runs and is logged: placeholders filled, the allow-list checked, an older writer's tool
    by full path, and its "env" as a leading `env NAME=value ...` (so the log, and replay, carry it). `first`: the step is the
    design's first step."""
    fmt = el.FMT
    src = img.parent / "source"
    disk = lambda n: img.with_name(img.name.replace("-img0.", f"-img{n}."))  # noqa: E731
    names = {**{f"$IMG{n}": disk(n) for n in range(255, 0, -1)}, **{k: disk(n) for k, n in fmt.IMG_ALIASES.items()},
             "$OTHER": img.parent / "other-volume.dd", "$SRC": src, "$IMG": img}   # longest first: $IMG1 is a prefix of $IMG10
    if any("$SRC" in str(a) and ".." in re.split(r"[/=:,]", str(a)) for a in s["argv"]):
        raise el.Fatal(f"host step names a path outside $SRC: {' '.join(map(str, s['argv']))[:120]}")
    argv = []
    for a in formats.case_steps(fmt, s["argv"], mtype):
        a = a.replace("$SEED", slug)
        for k, v in names.items():
            a = a.replace(k, str(v))
        argv.append(a)
    pp.stays_in(argv, src)
    env = s.get("env") or {}
    if not isinstance(env, dict) or any(not pp.ENV_NAME.match(str(k)) for k in env):
        raise el.Fatal(f"host step env: an object of variable names (A-Z, 0-9, _): {env!r}")
    loop = None
    if argv[0] == "$LOOPDEV":   # `$LOOPDEV FILE -- TOOL ...`: TOOL runs with FILE on a loop device as @LOOP@ (loopdev.py)
        if len(argv) < 4 or argv[2] != "--":
            raise el.Fatal(f"host step $LOOPDEV: `$LOOPDEV FILE -- TOOL ARGS...`: {' '.join(argv)[:120]}")
        loop, argv = argv[1], argv[3:]
    tool = os.path.basename(argv[0])
    with_env = lambda e, x: (["env"] + [f"{k}={v}" for k, v in e.items()] if e else []) + x  # noqa: E731
    if argv[0].startswith("$") or tool == "truncate":
        shown = " ".join(argv)[:120]
        if loop:
            raise el.Fatal(f"host step {argv[0]} does not run through $LOOPDEV: {shown}")
        if argv[0] == "$POKE":   # nothing is recomputed (tools/corpus/common/poke.py)
            allowed = [str(img if n == 0 else disk(n)) for n in (range(10) if fmt.POKE_DISKS is None else fmt.POKE_DISKS)]
            if len(argv) not in (4, 5) or argv[1] not in allowed:
                raise el.Fatal(f"host step $POKE: `$POKE DISK OFFSET HEX [ELSE_HEX]`, DISK one of "
                               f"{', '.join(Path(a).name for a in allowed[:3])}: {shown}")
            return with_env(env, ["python3", str(el.COMMON / "poke.py")] + argv[1:])
        if tool == "truncate":   # grow the image before a boot that resizes the volume online, or ("cut": true) cut it short,
            # a break: exactly `truncate --size SIZE $IMG` (`-s` is the format's own truncate, where replay starts its recipe)
            if (len(argv) != 4 or argv[1] != "--size" or argv[3] != str(img) or el.parse_size(argv[2]) == img.stat().st_size
                    or (el.parse_size(argv[2]) < img.stat().st_size) != (s.get("cut") is True)):
                raise el.Fatal(f'host step truncate: only `truncate --size SIZE $IMG` growing the image, or cutting it in a step with "cut": true: {shown}')
            return with_env(env, argv)
        real = fmt.host_argv(el, argv, s, img)
        if real is None:
            raise el.Fatal(f"host step {argv[0]}: not a word of the engine or of {el.FS}: {shown}")
        return with_env(env, real)
    env = {**fmt.check_host_tool(el, tool, argv, s, img, loop, first), **env}
    argv[0] = el.tool(tool)   # a pinned program, which the log names by its bare name; the design's older writer by its full path
    # "hostname": a tool that writes the host's name into the image (e2fsck's MMP block: mmp_nodename) runs in a UTS namespace
    # of its own with that name, so the image holds no machine name
    host = s.get("hostname")
    if host is not None and not re.fullmatch(r"[a-z][a-z0-9-]{0,30}", str(host)):
        raise el.Fatal(f"host step hostname: lowercase letters, digits, hyphens: {host!r}")
    uts = ["unshare", "--uts", "sh", "-c", f'hostname {host} && exec "$@"', "sh"] if host else []
    return with_env(env, uts + user_argv(s) + (["python3", str(el.COMMON / "loopdev.py"), loop, "--"] if loop else []) + argv)


def check_base(cases, img, fx, slug, bases):
    """Before the first host step of the `cases`: el.Fatal when the rule of one holds already (tally.held_before), so the tally could not
    tell a failed edit from a good one. catalog/<fs>/rule-ok.tsv accepts a case (`held-before <id> <reason>`). The facts are kept in
    .corpus-work/<fs>/base/<slug>.json with those of earlier host steps (`bases`), for rule-check.py."""
    rules, ok = tl.load_rules(el.FS), tl.rules_ok(el.FS)
    cases = [c for c in cases if rules.get(c, ("-", ""))[0] != "-"]
    if not cases:
        return
    mod, roles = tl.plugin(el.FS), [d.get("role") for d in fx["configuration"].get("devices") or []]
    gone = [bool(d.get("missing")) for d in fx["configuration"].get("devices") or []]
    disks = [p for n, p in enumerate(el.sibling_disks(img)) if not (n < len(gone) and gone[n])]
    try:
        facts = tl.file_facts(mod, img, [(p, roles[n] if n < len(roles) else None) for n, p in enumerate(disks)])
    except tl.Fatal:   # two objects with one path: the tally part's fault, and the finished image's tally would stop on it too
        raise
    except Exception as e:   # noqa: BLE001 - no volume yet (the step makes it), or none the dump tools read: no rule holds on it
        print(f"build {slug}: no tally of the disk before the edit of {', '.join(cases)} ({type(e).__name__}: {str(e)[:160]})")
        return
    folders = {c: el.FMT.case_folder(c, fx["configuration"].get("mount_type") or el.FMT.MOUNT_TYPE) for c in cases}
    bases.append({"cases": cases, "folders": folders, "facts": {"volume": facts["volume"], "objects": facts["objects"]}})
    f = base_file(slug)
    f.parent.mkdir(parents=True, exist_ok=True)
    fl.write_lines(f, [json.dumps({"fixture": slug, "bases": bases}, ensure_ascii=False) + "\n"])
    held = {c: at for c, at in tl.held_before(facts, rules, mod, cases, folders).items() if ("held-before", c) not in ok}
    if held:
        raise el.Fatal("the rule holds before the case's edit, so it cannot show that the edit worked: "
                       + "; ".join(f"{c} at {at} ({rules[c][0]})" for c, at in held.items()))


def base_file(slug):
    return el.REPO / ".corpus-work" / el.FS / "base" / f"{slug}.json"


def run_steps(fx, img, record, slug, done=0):
    """A design's steps (fx["steps"]): each VM group in one boot (vmjob.py steps), each host step logged on the host; a note on
    the kernel log after each boot. The first `done` steps are on the disks already (a shared base's). Raises Fatal on a step that fails or
    a kernel warning."""
    steps, seed = fx.get("steps") or [], fx.get("seed", slug)
    check_crash(steps)
    if pp.read_only(fx) and any(s.get("where", "vm") == "vm" for s in steps):
        raise el.Fatal("a VM step in a read-only design: the driver writes nothing (its files come from \"source\" steps)")
    bases, edited = [], set()
    base_file(slug).unlink(missing_ok=True)
    booted = bool(fx["configuration"].get("format")) and not pp.read_only(fx) and not el.FMT.NO_MOUNT and not pp.one_boot(fx)   # prepare's boot filled the dependencies
    for n, (where, group) in enumerate(phases(steps[done:])):
        if n == done == 0 and pp.one_boot(fx):
            group = [{**{k: v for k, v in group[0].items() if k == "kernel"}, "argv": ["mkdir", "$MOUNT/cases"]}, *group]
        cases = sorted({c for s in group for c in s.get("case") or []})
        if where == "vm":
            f = img.parent / f"steps-{n}.jsonl"
            crash = "crash" in group[-1]
            kver = step_kernel(group)
            label = el.kernel_label(el.env().get(f"linux@{kver}") or el.env()["linux"]) if kver else None
            old = oldkernel.needed(label or el.kernel())
            f.write_text("".join(json.dumps({"case": s.get("case") or [],
                                             "argv": crash_argv(s) if "crash" in s else s["argv"]}) + "\n"
                                 for s in group), encoding="utf-8")
            gdb = group[-1].get("gdb") if crash and group[-1]["crash"] == "gdb" else None   # gdbcut.py: the cut point
            res = oldkernel.boot(img, oldkernel.steps_of(group, fx["configuration"].get("mount") or [], fx["configuration"].get("mount_type"),
                                                         seed), label or el.kernel(), img.parent, f"vm-steps-{n}", record, cases) if old else \
                el.vm_job(img, ["steps", *pp.mount_args(fx["configuration"]), "--seed", seed, "--file", f], record=record,
                          case=cases, work=img.parent, label=f"vm-steps-{n}", crash=crash, kernel_version=label, gdb=gdb)
            if not booted:   # the first boot of a design without prepare's: the record can name the driver now
                pp.fill_record(record, fx, res["uname"], el.env().get(f"linux@{kver}") if kver else None)
                booted = True
            problems = el.kernel_problems(res["dmesg"])
            krow = el.env().get(f"linux@{kver}") or el.env()["linux"]
            own = f" (the steps' own kernel {kver}: env.tsv {' '.join(krow[:2])})" if kver else ""
            el.log_note(record, f"build VM (steps group {n}){el.vm_word()}: linux {res['uname']}{own}; {len(problems)} {el.FS} warning or error "
                                "line(s) in its kernel log"
                        + (f"; the boot ended by the crash step ({group[-1]['crash']}) with the volume mounted, no sync, no unmount: "
                           + ("old-vm.sh's job ended with poweroff" if old else "vm-run.sh exit 0 with --crash, no exit file from the VM")
                           + ", the image left as a power cut leaves it"
                           if crash else ""), case=cases if crash else ())
            if problems and not fx.get("kernel_warnings_expected"):
                raise el.Fatal(f"kernel log: {problems[0]}")
        else:
            done = []
            check_base([c for c in cases if c not in edited], img, fx, slug, bases)
            edited |= set(cases)
            for s in group:
                argv = host_argv(s, img, seed, first=s is steps[0], mtype=fx["configuration"].get("mount_type"))
                rc, out = el.log(record, *argv, case=s.get("case") or [], check=False, output=True)
                if rc != 0 and not s.get("may_fail"):
                    raise el.Fatal(f"host step exit {rc}: {' '.join(argv)[:120]}: {' '.join(out)[-200:]}"
                                   f"{el.space_mark(' '.join(out))}")
                n = formats.program(argv)   # its program as the logger writes it: the bare name when it is the one on PATH
                if shutil.which(Path(argv[n]).name, path=el.tool_env()["PATH"]) == argv[n]:
                    argv[n] = Path(argv[n]).name
                done.append(" ".join(argv))   # whole: a cut inside the image path leaves a machine path the logger cannot
                                              # put the $WORK placeholder back into (lint machine-path)
            el.log_note(record, "the build edited the image on the host between driver steps: " + "; ".join(done), case=cases)


SEED_WORD = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


def by_triggers(fx):
    """True for a packing's entry that says nothing of how its cases are made: their triggers do. A design with "steps" has said it, also with none."""
    return "steps" not in fx and not fx.get("source") and not pp.read_only(fx)


def base_key(fx, shared):
    """The key of the base a design's `shared` steps make; of one that triggers make, its cases and their scripts count."""
    kernels = {f"linux@{s['kernel']}" for s in shared if "kernel" in s}
    rows = {k: v for k, v in el.env().items() if k in {"linux", *kernels, *el.FMT.PACKAGES, *map(el.tool_row, pp.format_tools(fx))}
            or k.split("@")[0] in (fx.get("writers") or {})}
    tool = (fx["configuration"].get("format") or [""])[0]
    ops = formats.skills() / f"corpus-{el.FS}" / "scripts"
    code = sorted([*Path(__file__).parent.glob("*.py"), el.CONTENT, el.COMMON / "fsop.py", el.COMMON / "loopdev.py", *ops.glob("*.py")])
    made_by = {c: hashlib.sha256(p.read_bytes()).hexdigest() if (p := el.TRIGGERS / f"{c}.sh").is_file() else None for c in fx["cases"]} if by_triggers(fx) else None
    what = {"fs": el.FS, "triggers": made_by and list(made_by.items()), "seed": fx["seed"], "configuration": fx["configuration"], "source": fx.get("source"), "steps": shared, "rows": rows,
            "writers": fx.get("writers"), "warns": fx.get("kernel_warnings_expected"), "format_cases": pp.format_cases(fx, el.load_cases(el.CATALOG), tool),
            "code": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in code}}
    return hashlib.sha256(json.dumps(what, sort_keys=True).encode()).hexdigest()


def wait_past(log):
    """Wait until this host's clock has passed the log's last time: the VM's can be a moment ahead, and a log is sorted by time."""
    last = max((datetime.datetime.fromisoformat(e["timestamp"]) for e in log if e.get("timestamp")), default=None)
    if last:
        time.sleep(min(max((last - datetime.datetime.now(datetime.timezone.utc)).total_seconds() + 0.002, 0), 5))


def on_base(slug, fx, work):
    """The design's disks and log as its shared base leaves them (the module's docstring); (image path, record path, how many of its steps
    are done)."""
    if not isinstance(fx["seed"], str) or not SEED_WORD.fullmatch(fx["seed"]):
        raise el.Fatal(f"\"seed\": lowercase letters, digits and hyphens: {fx['seed']!r}")
    steps = fx.get("steps") or []
    if any("crypt-dir" in s["argv"] for s in steps if "argv" in s):   # unlock-fixture.py derives the keys from the slug
        raise el.Fatal("a design with encrypted folders has no \"seed\"")
    check_crash(steps)
    done = next((n for n, s in enumerate(steps) if s.get("where", "vm") == "host"), len(steps))
    el.use_writers(fx)
    record = el.REPO / "images" / el.FS / f"{slug}.build.json"
    if not record.exists():
        raise el.Fatal(f"{record} does not exist: run new-fixture.py {el.FS} {slug} first")
    pp.check_folder_names(fx)
    if el.FMT.CONTENT_STREAM == 2:   # all of the design: prepare sees the base's steps only
        contents.check_design(fx, fx["seed"])
    key = base_key(fx, steps[:done])
    name, folder = f"{el.FS}-base-{key[:12]}", el.bases_root() / el.FS / key
    with el.made_once(folder) as tmp:
        if tmp:
            own = tmp / "build.json"
            own.write_text(json.dumps({**json.loads(record.read_text(encoding="utf-8")), "fixture": name, "dependencies": [], "log": []}), encoding="utf-8")
            made(name, None, tmp, {**fx, "slug": name, **({"steps": steps[:done]} if "steps" in fx else {})}, own)
    wdir = Path(work) / slug
    shutil.rmtree(wdir, ignore_errors=True)
    wdir.mkdir(parents=True)
    el.WORK = wdir
    for p in sorted((folder / name).glob(f"{name}-img*.dd")) + [p for p in [folder / name / "source"] if p.is_dir()]:
        el.copy_sparse(p, wdir / p.name.replace(name, slug))
    base = json.loads((folder / "build.json").read_text(encoding="utf-8").replace(name, slug))
    rec = json.loads(record.read_text(encoding="utf-8"))
    rec["dependencies"] = base["dependencies"]
    rec["log"] += base["log"]
    fl.atomic_write_text(record, json.dumps(rec, indent=2, ensure_ascii=False) + "\n")
    wait_past(base["log"])
    el.log_note(record, f"base: {key}, content seed {fx['seed']}: the steps above ran once for every design on this base; the disks are copies of its disks")
    return wdir / f"{slug}-img0.dd", record, done


def made(slug, packing, work, fx=None, record=None):
    """prepare.py's volume with the design's steps (or its packing's triggers) on it, begun again at twice the size when a step runs out of
    space: (image path, record path, fixture entry, the result of the triggers' boot or None)."""
    start = None
    while True:
        img, record, fx, size = pp.prepare(slug, packing, work, start, fx, record)
        try:
            if not by_triggers(fx):
                run_steps(fx, img, record, slug)
                return img, record, fx, None
            for c in fx["cases"]:
                if not (el.TRIGGERS / f"{c}.sh").is_file():
                    raise el.Fatal(f"no trigger for {c}")
            job = ["build", *pp.mount_args(fx["configuration"]), "--seed", slug]
            job += [x for c in fx["cases"] for x in ("--case", c)]
            return img, record, fx, el.vm_job(img, job, record=record, case=fx["cases"], work=img.parent, label="vm-build")
        except el.Fatal as e:
            if el.out_of_space(str(e)) and fx["configuration"].get("exact_size"):
                raise el.Fatal(f"the design's size {fx['configuration'].get('size')} is too small, and \"exact_size\" lets the build try no other: {e}")
            if not el.out_of_space(str(e)) or not size or size * 2 > el.MAX_SIZE:
                raise
            why = str(e)[-160:].replace(VM_MOUNT, "$MOUNT")   # the VM's own mount point, which its logger writes as $MOUNT
            el.log_note(record, f"the build ran out of space at {el.size_text(size)} ({why}); "
                                f"restarting the build at {el.size_text(size * 2)}")
            start = size * 2


def no_pointers(packing, slug):
    """Refuse a design whose own file git LFS has not filled in: its pointer text would end up on the disk."""
    for f in sorted(Path(packing).parent.glob(slug + ".*")):
        with open(f, "rb") as h:
            if h.read(23) == b"version https://git-lfs":
                raise el.Fatal(f"{f} is a git LFS pointer, not the file: `git lfs pull --include` it first")


def build(slug, packing, work):
    design = json.loads(Path(packing).read_text(encoding="utf-8"))   # as it is now: a person may change it while the build runs
    no_pointers(packing, slug)
    fx = pp.fixture_entry(packing, slug)
    if fx.get("seed"):
        img, record, done = on_base(slug, fx, work)
        res = None
        run_steps(fx, img, record, slug, done)
    else:
        img, record, fx, res = made(slug, packing, work)
    if res is not None:
        problems = el.kernel_problems(res["dmesg"])
        el.log_note(record, f"build VM: linux {res['uname']}; {len(problems)} {el.FS} warning or error line(s) in its kernel log")
        if problems:
            raise el.Fatal(f"kernel log: {problems[0]}")
        for c in fx["cases"]:
            post_step(c, img, record, slug, fx)
    if design.get("slug") == slug:   # finished.py --stale compares it with the design of later
        rec = json.loads(Path(record).read_text(encoding="utf-8"))
        rec["design"] = stale.design_hash(design)
        fl.atomic_write_text(record, json.dumps(rec, indent=2, ensure_ascii=False) + "\n")
    store = fl.image_dir(el.FS, create=True)
    gone = fl.missing_devices(json.loads(Path(record).read_text(encoding="utf-8")))
    for n, f in enumerate([img] + el.sibling_disks(img)):   # the image and the fixture's other files (<slug>-img1.dd, ...),
        if n in gone:
            fl.drop_kept(store / fl.stored_name(f.name))   # of an earlier build
        else:
            fl.store_image(f, store / fl.stored_name(f.name))   # each its own dynamic VHDX; storing is not a build step
    fl.validate_written([record], "build")
    return store / fl.stored_name(img.name)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    ap.add_argument("--packing")
    ap.add_argument("--work", default="/root/corpus-build")
    a = ap.parse_args()
    if os.geteuid() != 0:
        print("error: run as root (KVM and the build VM)", file=sys.stderr)
        return 2
    try:
        el.use(formats.fs_of(a.slug))
        dest = build(a.slug, a.packing or pp.default_packing(a.slug), a.work)
        print(f"build {a.slug}: {dest.name} built and logged")
        return 0
    except (el.Fatal, fl.Fatal, tl.Fatal) as e:
        print(f"build {a.slug}: {e}")
        return 1
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
