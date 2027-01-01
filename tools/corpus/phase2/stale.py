"""Whether a fixture's design still says what its image was built from (finished.py --stale).

What decides the bytes of an image are the design's keys DECIDES, without a step's TAGS. Its texts (the purpose, "shows", "accepted" lines, the
reasons) do not. build.py writes the hash of that part into the build record (`design`). A record from before has none: there the design's size,
format, mount options and steps are compared with the commands in the log. That finds a command that is in one of them only. It does not find
another kernel or older writer of a step, nor another step that the log writes the same way.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "common")]
import envlib as el  # noqa: E402
import fixturelib as fl  # noqa: E402
import formats  # noqa: E402
import fromstore  # noqa: E402
import replay as rp  # noqa: E402

DECIDES = ("seed", "configuration", "source", "steps", "writers", "content_stream", "closed", "base_fixture")
TAGS = ("case", "may_fail")
DISK = re.compile(r"\$WORK/[^/]+-img\d+\.dd$")
SCRIPTS = {"$CONTENT": "content.py", "$FSOP": "fsop.py", "$OPS": "ops.py", "$POKE": "poke.py", "$LOOPDEV": "loopdev.py"}


def design_hash(design):
    """The SHA-256 of what of a design file decides its image."""
    part = {k: design[k] for k in DECIDES if k in design}
    for k in ("source", "steps"):
        if k in part:
            part[k] = [{a: b for a, b in s.items() if a not in TAGS} for s in part[k] or []]
    return hashlib.sha256(json.dumps(part, sort_keys=True).encode()).hexdigest()


def changed(design, build, fmt, repo=el.REPO):
    """What of the design is not what the image was built from, one text each; [] when nothing is. fmt: the format's plug-in.
    Of a closed build also its job file, of a build on a stored base also the base's images in its manifest."""
    other = []
    if build.get("closed"):
        job = build["closed"]["job"]
        try:
            if fromstore.job_text(repo, job)[1] != build["closed"]["job_sha256"]:
                other.append(f"the job file {job} is not the one the image was made with")
        except el.Fatal as e:
            other.append(str(e))
    base = build.get("base_fixture")
    if base:
        manifest = repo / "images" / base["slug"].split("-")[0] / f"{base['slug']}.manifest.json"
        now = json.loads(manifest.read_text(encoding="utf-8")).get("images") if manifest.is_file() else []
        if [e.get("sha256") for e in now or []] != [e["sha256"] for e in base["images"]]:
            other.append(f"the images of the base {base['slug']} are not those of the build")
    if build.get("design"):
        return other + ([] if build["design"] == design_hash(design) else ["the design's steps or configuration are not those of the build (its hash in the build record)"])
    return other + against_log(design, build, fmt)


def plain(argv):
    """argv without `--stream N`, which the engine adds to a content command."""
    argv = [str(a) for a in argv]
    return [a for n, a in enumerate(argv) if a != "--stream" and argv[n - 1:n] != ["--stream"]]


def filled(argv, design, fmt, slug):
    """A design's command with its placeholders as the log writes them, for a build under the name `slug`; its first word stays."""
    mtype = design["configuration"].get("mount_type")
    disk = lambda n: f"$WORK/{slug}-img{n}.dd"  # noqa: E731
    names = [("$SEED", design.get("seed", slug)), *((f"$IMG{n}", disk(n)) for n in range(255, 0, -1)), *((k, disk(n)) for k, n in fmt.IMG_ALIASES.items()),
             ("$IMG", disk(0)), ("$OTHER", "$WORK/other-volume.dd"), ("$SRC", "$WORK/source"), ("$MNT", "$MOUNT"), ("/opt/corpus/", "$TOOLS/"),
             *((f"$DEV{n}", "/dev/vd" + formats.disk_letters(n)) for n in range(255, 0, -1)), ("$DEV", "/dev/vda")]
    out = []
    for a in formats.case_steps(fmt, argv, mtype):
        for k, v in names:
            a = a.replace(k, v)
        out.append(a)
    return plain(out)


def same_word(want, got):
    """True for equal arguments, and for a program that the log names by its path."""
    return want == got or "/" not in want and got.startswith(("/", "$TOOLS/", "$REPO/")) and got.rsplit("/", 1)[1] == want


def is_step(want, got, env=()):
    """True when the log's command `got` ends as the design's `want` says: the same program, or a script for its `$WORD`, and the same arguments. A
    format's own word may add the disk at the end and the names of options (`--job`)."""
    if want[0].startswith("$") and want[0] not in SCRIPTS:
        got = got[:-1] if DISK.match(got[-1]) and not DISK.match(want[-1]) else got
        got = [a for a in got if not re.fullmatch(r"--[a-z-]+", a) or a in want]
    n = len(got) - len(want)
    if n < 0 or not all(map(same_word, want[1:], got[n + 1:])) or not all(x in got for x in env):
        return False
    script = SCRIPTS.get(want[0])
    return same_word(script, got[n]) or got[n].endswith("/" + script) if script else want[0].startswith("$") or same_word(want[0], got[n])


def against_log(design, build, fmt):
    """changed() for a build record without the design's hash."""
    cfg, out, slug = design["configuration"], [], fl.log_slug(build)
    try:
        _, recipe = rp.recipe(build)
    except rp.Fatal as e:
        return [f"not told: {e}"]
    log = [(e, plain(re.sub(r"^/dev/hd(?=[a-z]$)", "/dev/vd", a) for a in fl.entry_argv(e))) for where, x in recipe for e in (x if where == "vm" else [x])]
    # the disks and their format
    sizes = [a[2] for e, a in log if fl.sizes_image(e)]
    size = str(cfg.get("size", "auto"))
    if sizes and re.fullmatch(r"\d+[KMGTkmgt]?", size):
        got, want = el.parse_size(sizes[-1]), el.parse_size(size)
        if got < want or cfg.get("exact_size") and got != want:
            out.append(f"the size: {size}, built with {sizes[-1]}")
    wanted = []
    if cfg.get("format"):
        tool, *args = cfg["format"]
        wanted.append(fmt.format_argv(tool, args))
    for n, d in enumerate(fmt.devices(cfg), 1):
        if any(a[:2] == ["truncate", "--size"] and a[-1].endswith(f"-img{n}.dd") for _, a in log):   # ext4's older logs have none
            wanted.append(["truncate", "--size", str(d["size"]), f"$IMG{n}"])
        if d.get("format"):
            tool, *args = d["format"]
            wanted.append(fmt.device_format_argv(tool, args, f"$IMG{n}", str(d["size"])))
    gone = tuple(n for n, d in enumerate(fmt.devices(cfg), 1) if d.get("missing"))
    if gone != fl.missing_devices(build):
        out.append(f"the missing devices: {gone}, built with {fl.missing_devices(build)}")
    used = set()
    for argv in wanted:
        argv = filled(argv, design, fmt, slug)
        at = next((n for n, (_, a) in enumerate(log) if n not in used and is_step(argv, a)), None)
        if at is None:
            out.append(f"not in the log: {' '.join(argv)[:200]}")
        used.add(at)
    formats_of = {w[0] for w in wanted}
    # the mount options of the boots
    boots = [e["argv"] for e in build["log"] if e.get("kind") == "run" and "--opts" in e["argv"]]
    opts = {a[a.index("--opts") + 1] for a in boots}
    if opts and opts != {",".join(cfg.get("mount") or [])}:
        out.append(f"the mount options: {','.join(cfg.get('mount') or []) or 'none'}, built with {' and '.join(sorted(x or 'none' for x in opts))}")
    # the steps, in their order
    steps = [*(design.get("source") or []), *(design.get("steps") or [])]
    if any(str(s.get("kernel", "")).startswith("2.6") for s in steps):
        return out or ["not told: a 2.6 kernel's boot logs its steps as one script"]
    pos = 0
    for s in steps:
        want = ["$FSOP", "crash", s["crash"]] if "crash" in s else filled(s["argv"], design, fmt, slug)
        env = [f"{k}={v}" for k, v in (s.get("env") or {}).items()]
        fits = (lambda a: a[-len(want) - 1:-1] and is_step(want, a[:-1])) if "crash" in s else lambda a: is_step(want, a, env)   # noqa: B023
        at = next((n for n in range(pos, len(log)) if n not in used and fits(log[n][1])), None)
        if at is None:
            if s.get("crash") != "gdb" and not s.get("during_verity"):
                out.append(f"not in the log: {' '.join(want)[:200]}")
            continue
        used.add(at)
        pos = at + 1
    for n, (e, a) in enumerate(log):   # what the engine runs of its own names no case, no file on the volume and, on the host, no disk
        own = a[0] in ("truncate", "umount") or Path(a[0]).name in formats_of or "crash" in a
        if n not in used and not own and (e.get("cases_introduced") or any(x.startswith("$MOUNT/") and x != "$MOUNT/cases" for x in a)
                                       or e.get("on") != "build-vm" and any(map(DISK.match, a))):
            out.append(f"not in the design: {' '.join(a)[:200]}")
    return out


def stale(fs, repo):
    """(how many fixtures have a design and an image, {slug: changed()}) of the catalog `fs` in `repo`; only fixtures with something to say are named."""
    fmt, out, n = formats.load(fs), {}, 0
    for p in sorted((repo / "catalog" / fs / "designs").glob("*.json")):
        design = json.loads(p.read_text(encoding="utf-8"))
        record = repo / "images" / fs / f"{p.stem}.build.json"
        if design.get("slug") != p.stem or not record.is_file():
            continue
        build = json.loads(record.read_text(encoding="utf-8"))
        if not build["log"]:   # begun, not built
            continue
        n += 1
        said = changed(design, build, fmt, repo)
        if said:
            out[p.stem] = said
    return n, out
