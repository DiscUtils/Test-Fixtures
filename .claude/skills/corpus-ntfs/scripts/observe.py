#!/usr/bin/env python3
"""Observe an NTFS fixture from a server read (fixture.md section 7): the view is Windows', taken by machines/server/jobs/p2.ps1.

Usage (in WSL as root, from the repository root; regen-fixture.py runs it):
    python3 .claude/skills/corpus-ntfs/scripts/observe.py <slug>... [--packing FILE] [--work /root/corpus-observe] [--no-validate]

Reads .corpus-work/ntfs/p2/reads/<slug>/ (image.sha256, mode, view.jsonl or observation.txt, check.txt, check.exit, *.json of the outside
readers, chkdsk.txt, chkdsk.exit, build.txt) and the stored image, and refuses when the folder is missing or its image.sha256 is not the
raw hash of the stored image. It runs the engine's own observe (tools/corpus/phase2/observe.py) with the VM boots answered from the
folder and the checker answered from chkdsk, then names Windows as the driver in the manifest and the observation and keeps the outside
readers' results as `other_readers` (ungraded). A file FAKE in the folder marks a test's made-up read; the observation says so.
Writes what the engine writes. Exit 0 observed, 1 a step failed, 2 could not run.
"""
import argparse
import importlib.util
import json
import platform
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
PHASE2 = REPO / "tools" / "corpus" / "phase2"
sys.path[:0] = [str(PHASE2), str(REPO / "tools" / "corpus" / "common"), str(Path(__file__).resolve().parent)]
import storedview  # noqa: E402
_spec = importlib.util.spec_from_file_location("engine_observe", PHASE2 / "observe.py")
engine = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(engine)
el, fl, formats = engine.el, engine.fl, engine.formats

DRIVER = "windows-server-2025"
SERVER_BASE = "26100"     # the installation medium's build (machines/README.md); the revision is in build.txt where the job wrote it
READERS = ("records", "sleuthkit", "libfsntfs", "ntfs3")
UNOPENED_WORDS = {"refused": "refused", "hang": "hangs", "crash": "crashes"}
LINES = 500


class Read:
    """One server read folder."""

    def __init__(self, slug):
        self.dir = el.REPO / ".corpus-work" / el.FS / "p2" / "reads" / slug
        need = f"needs a server read: p2.ps1 -Read {slug}"
        if not (self.dir / "image.sha256").is_file():
            raise el.Fatal(f"{need} (no {self.dir.relative_to(el.REPO).as_posix()}/image.sha256)")
        if (self.dir / "failed.txt").is_file():
            raise el.Fatal(f"{need} (the last one failed: {self.text('failed.txt')[:200]})")
        self.sha256 = self.text("image.sha256").lower()
        self.mode = self.text("mode")
        if self.mode not in ("ro", "child"):
            raise el.Fatal(f"{need} (mode is {self.mode!r}, not ro or child)")
        self.build = self.text("build.txt") or SERVER_BASE
        self.fake = (self.dir / "FAKE").is_file()
        self.lines, self.volume, self.word = [], {"label": None, "uuid": None}, None
        if (self.dir / "view.jsonl").is_file():
            rows = [json.loads(x) for x in formats.lines((self.dir / "view.jsonl").read_text(encoding="utf-8-sig")) if x.strip()]
            if not rows or "volume" not in rows[0]:
                raise el.Fatal(f"{need} (view.jsonl does not start with the volume's line)")
            self.volume = {"label": None, "uuid": None, **{k: v for k, v in rows[0]["volume"].items() if k != "format"}}
            said = self.volume.pop("errors", None)   # the view's volume record has no common `errors` key (fixture-view-line-3)
            if said:
                self.volume["ntfs:volume_errors"] = said
            self.lines = rows[1:]
            for x in self.lines:     # the lister writes a lone surrogate as U+FFFD; the raw form tells such paths apart
                if x.get("ntfs:path_raw"):
                    x["path"] = bytes.fromhex(x["ntfs:path_raw"]).decode("utf-16-le", "surrogatepass")
            if any("ntfs:index_after" in x for x in self.lines):   # a key on one line is on every line, null where it does not apply
                for x in self.lines:
                    x.setdefault("ntfs:index_after", None)
        else:
            said = self.text("observation.txt")
            if said == "hang-or-crash":   # two tries of different kinds: the last one's kind is the word
                tries = [x for x in formats.lines(self.text("tries.txt")) if x.startswith("try ")]
                said = tries[-1].split(":")[1].strip() if tries else "crash"
            if said not in UNOPENED_WORDS:
                raise el.Fatal(f"{need} (no view.jsonl, and observation.txt says {said!r})")
            self.word = UNOPENED_WORDS[said]
            self.volume["state"] = self.word

    def correct(self, raw):
        """The values of the stored disk in place of those of the mounted child (storedview.py). Free clusters after the replay of a log: `replayed-free.txt`, where there is one."""
        disk, why = storedview.read(raw)
        if why:
            print(f"observe: {self.dir.name}: the listing keeps the values of the mounted child: {why}")
            return
        said = self.text("replayed-free.txt")
        if said:
            disk["volume"]["ntfs:free_clusters"] = int(said)
        self.volume, self.lines = storedview.correct(self.volume, self.lines, disk)

    def text(self, name):
        f = self.dir / name
        return f.read_text(encoding="utf-8-sig", errors="replace").strip() if f.is_file() else ""

    def job(self, disk, job_args, work=None, label="vm", **_):
        """In place of envlib.vm_job: what the server showed, as the VM's view and read jobs give it."""
        args = [str(a) for a in job_args]
        if args[0] not in ("view", "read"):
            raise el.Fatal(f"observe: the {args[0]} job has no server counterpart")
        if self.word in ("hangs", "crashes"):
            raise el.Stuck(self.word, {"at": "open"}, uname=self.build)
        if args[0] == "view" and self.word:   # a refusal reaches the engine as the VM's does: an error with what the job gave
            e = el.Fatal("Windows does not open the volume")
            e.refused, e.result = True, {"dmesg": [], "uname": self.build}
            raise e
        if args[0] == "view":
            return {"view": [dict(x) for x in self.lines], "volume": dict(self.volume), "dmesg": [], "uname": self.build}
        cases = [args[i + 1] for i, a in enumerate(args) if a == "--case"]
        words, folders = {}, json.loads(args[args.index("--folders") + 1]) if "--folders" in args else {}
        for c in cases:
            names = folders.get(c) or [el.FMT.case_folder(c, el.FMT.MOUNT_TYPE)]
            mine = [x for n in names for x in el.FMT.case_lines(self.lines, c, n)] or self.lines
            bad = any(x.get("errors") for x in mine)
            words[c] = "refuses" if self.word else "error-on-access" if bad else "reads-as-valid"
        return {"words": words, "also": {}, "read": [x["path"] for x in self.lines], "missing": [], "endless": {}, "over": {},
                "volume_word": "refuses" if self.word else "reads-as-valid", "read_write": None, "used": None, "dmesg": [], "uname": self.build}

    def check(self, el_, img, others, volume):
        """In place of the format's check: chkdsk without /f (rules.md section 3). It never repairs."""
        code = self.text("chkdsk.exit")
        if not code:
            return None
        run = {"argv": ["chkdsk", "V:"], "output": formats.lines(self.text("chkdsk.txt"))[-LINES:]}
        if code in ("0", "2", "3"):
            state, run["exit"] = "clean" if code == "0" else "report-only", int(code)
        elif code in ("aborted", "none"):
            state, run["exit"], run["ended"] = "abort", None, f"chkdsk: {code}"
        else:
            raise el.Fatal(f"chkdsk.exit is {code!r}: rules.md section 3 knows 0, 2, 3 and no exit code")
        return {"runs": [run], "state": state, "repaired": False}

    def other_readers(self):
        said = formats.lines(self.text("check.txt"))
        out = []
        for name in READERS:
            f = self.dir / f"{name}.json"
            if f.is_file():
                d = json.loads(f.read_text(encoding="utf-8-sig", errors="surrogatepass"))
                mine = [x for x in said if x.split()[1:2] == [name]]
                out.append({"argv": ["compare.py", "outside", name], "exit": 1 if "failed" in d else 0,
                            "output": [d["failed"]] if "failed" in d else mine[:LINES]})
        if said:
            code = self.text("check.exit")
            out.append({"argv": ["compare.py", "check"], "exit": int(code) if code.lstrip("-").isdigit() else None,
                        "output": [f"read by the outside readers: {self.text('readers-read.txt') or 'not said'}", *said[-LINES:]]})
        return out


def observe(slug, packing, work, validate=True):
    read = Read(slug)
    folder = el.REPO / "images" / el.FS
    img = engine.fixture_image(folder, slug)
    if not fl.is_kept(img):
        raise el.Fatal(f"image not found: {img}")
    probe = Path(work) / f"{slug}.probe.dd"
    probe.parent.mkdir(parents=True, exist_ok=True)
    probe.unlink(missing_ok=True)
    fl.unpack_image(img, probe)
    raw = fl.sha256_disk(probe)
    try:
        if raw == read.sha256 and read.lines:    # Windows wrote to a mounted child; of a volume mounted read-only it says the log version that it would write
            read.correct(probe)
    finally:
        probe.unlink()
    if raw != read.sha256:
        raise el.Fatal(f"needs a server read: p2.ps1 -Read {slug} (the read is of an image with the raw SHA-256 {read.sha256[:12]}..., "
                       f"the stored one has {raw[:12]}...)")
    keep = el.vm_job, el.FMT.check
    el.vm_job, el.FMT.check = read.job, read.check
    try:
        said = engine.observe(slug, packing, work, validate=False)
    finally:
        el.vm_job, el.FMT.check = keep

    manifest_file = folder / f"{slug}.manifest.json"
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    view = manifest["views"][0]
    view["driver"], view["mount"] = DRIVER, ["ro"] if read.mode == "ro" else ["rw"]
    manifest["dependencies"] = [d for d in manifest["dependencies"] if d["role"] != "driver"] \
        + [{"name": DRIVER, "version": read.build, "role": "driver"}]
    fl.keep_published(manifest, manifest_file)
    fl.atomic_write_text(manifest_file, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")

    obs_file = el.REPO / ".corpus-work" / el.FS / "observe" / f"{slug}.observation.json"
    obs = json.loads(obs_file.read_text(encoding="utf-8"))
    tools = {k: v for k, v in obs["where"]["tools"].items() if k != "vmjob"}
    obs["where"] = {"host": platform.node(), "driver": f"{DRIVER} {read.build}",
                    "route": ("FAKE read, made up for a test: " if read.fake else "") + "Hyper-V corpus-server2025 "
                             "(machines/server/jobs/p2.ps1), read in by corpus-ntfs/scripts/observe.py",
                    "tools": {**tools, "server-read": f"corpus-ntfs/scripts/observe.py {engine.git_blob(__file__)}"}}
    others = read.other_readers()
    if others:
        obs["other_readers"] = others
    fl.atomic_write_text(obs_file, json.dumps(obs, indent=2, ensure_ascii=False) + "\n")
    if validate:
        tally = folder / f"{slug}.tally.json"
        fl.validate_written([folder / view["file"], manifest_file, tally, obs_file], "observe")
    return said


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", nargs="+")
    ap.add_argument("--packing")
    ap.add_argument("--work", default="/root/corpus-observe")
    ap.add_argument("--no-validate", action="store_true")
    a = ap.parse_args()
    worst = 0
    for slug in a.slug:
        try:
            el.use(formats.fs_of(slug))
            print(observe(slug, a.packing or el.CATALOG / "packing.json", a.work, not a.no_validate), flush=True)
        except (el.Fatal, fl.Fatal, engine.tl.Fatal) as e:
            print(f"observe {slug}: {e}", flush=True)
            worst = max(worst, 1)
        except (OSError, ValueError, KeyError) as e:
            print(f"error: {slug}: {type(e).__name__}: {e}", file=sys.stderr)
            worst = 2
    return worst


if __name__ == "__main__":
    sys.exit(main())
