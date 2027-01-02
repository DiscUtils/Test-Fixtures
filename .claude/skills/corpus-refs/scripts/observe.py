#!/usr/bin/env python3
"""Observe a ReFS fixture from a server read (fixture.md section 7): the view is Windows', taken by ../machine/refs.ps1 -Read.

Usage (in WSL as root, from the repository root; regen-fixture.py runs it):
    python3 .claude/skills/corpus-refs/scripts/observe.py <slug>... [--packing FILE] [--work /root/corpus-observe] [--no-validate]

Reads .corpus-work/refs/p2/reads/<slug>/ (image.sha256, build.txt, view-MODE.jsonl or refused-MODE.txt) and the stored image, and refuses when the
folder is missing or its image.sha256 is not the raw hash of the stored image. MODE is the design's "read" (ro or child); without one it is child
for a volume that was cut off and ro for the others. It runs the engine's own observe (tools/corpus/phase2/observe.py) with the VM boots
answered from the folder, then names Windows as the driver in the manifest and the observation.
Writes what the engine writes. Exit 0 observed, 1 a step failed, 2 could not run.
"""
import argparse
import hashlib
import importlib.util
import json
import platform
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
PHASE2 = REPO / "tools" / "corpus" / "phase2"
sys.path[:0] = [str(PHASE2), str(REPO / "tools" / "corpus" / "common")]
_spec = importlib.util.spec_from_file_location("engine_observe", PHASE2 / "observe.py")
engine = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(engine)
import rawrefs  # noqa: E402
el, fl, formats = engine.el, engine.fl, engine.formats

DRIVER = "windows-server-2025"
SERVER_BASE = "26100"     # the installation medium's build (machines/README.md); the revision is in build.txt where the job wrote it


def design_of(slug):
    return json.loads((el.CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8"))


def mode_of(slug):
    d = design_of(slug)
    return d.get("read") or ("child" if d.get("server", {}).get("end") == "cut" else "ro")


def promised(lines, cluster):
    """Clusters of files that reserved room, read as zeros and lie nowhere. Other content without a place is compressed."""
    files = {x.get("refs:file_id") or x["path"]: x for x in lines if x.get("refs:runs") and all(lcn < 0 for _, lcn, _ in x["refs:runs"])}
    total = 0
    for x in files.values():
        zeros = hashlib.sha256()
        for at in range(0, x["size"], 1 << 24):
            zeros.update(bytes(min(1 << 24, x["size"] - at)))
        if (x.get("content") or {}).get("sha256") == zeros.hexdigest():
            total += x["refs:allocated"] // cluster     # a hole of a sparse file has no allocation
    return total


class Read:
    """One server read folder."""

    def __init__(self, slug):
        self.dir = el.REPO / ".corpus-work" / el.FS / "p2" / "reads" / slug
        need = f"needs a server read: refs.ps1 -Read {slug}"
        if not (self.dir / "image.sha256").is_file():
            raise el.Fatal(f"{need} (no {self.dir.relative_to(el.REPO).as_posix()}/image.sha256)")
        self.sha256 = self.text("image.sha256").lower()
        self.mode = mode_of(slug)
        self.build = self.text("build.txt") or SERVER_BASE
        self.lines, self.volume, self.word = [], {"label": None, "uuid": None}, None
        if (self.dir / f"view-{self.mode}.jsonl").is_file():
            rows = [json.loads(x) for x in formats.lines((self.dir / f"view-{self.mode}.jsonl").read_text(encoding="utf-8-sig")) if x.strip()]
            if not rows or "volume" not in rows[0]:
                raise el.Fatal(f"{need} (view.jsonl does not start with the volume's line)")
            self.volume = self.volume_line(rows[0])
            self.lines = rows[1:]
            for x in self.lines:     # the lister writes a lone surrogate as U+FFFD; the raw form tells such paths apart
                if x.get("refs:path_raw"):
                    x["path"] = bytes.fromhex(x["refs:path_raw"]).decode("utf-16-le", "surrogatepass")
            if self.mode == "child":   # the mount has changed them: they are not the disk's
                for k in ("refs:free_clusters", "refs:reserved_clusters"):
                    self.volume.pop(k, None)
            elif self.volume.get("refs:free_clusters") is not None:
                self.volume["refs:promised_clusters"] = promised(self.lines, self.volume["refs:cluster_size"])
        else:
            said = self.text(f"refused-{self.mode}.txt")
            if not said:
                raise el.Fatal(f"{need} (neither view-{self.mode}.jsonl nor refused-{self.mode}.txt)")
            self.word = "hangs" if "limit" in said else "crashes" if said.startswith("hang or crash") else "refused"
            self.volume["state"] = self.word

    @staticmethod
    def volume_line(row):
        volume = {"label": None, "uuid": None, **{k: v for k, v in row["volume"].items() if k != "format"}}
        said = volume.pop("errors", None)   # the view's volume record has no common `errors` key (fixture-view-line-3)
        if said:
            volume["refs:volume_errors"] = said
        return volume

    def volume_of(self, mode):
        """What Windows said about the volume in the other way of mounting it; None where it refused."""
        said = self.text(f"view-{mode}.jsonl")
        return self.volume_line(json.loads(formats.lines(said)[0])) if said else None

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
    raw = fl.sha256_file(probe)
    with open(probe, "rb") as f:     # the volume's own size, which Windows gives too where it opens the volume; the image is that of the partition
        boot, _ = rawrefs.boot_of(f, probe.stat().st_size)
    size = rawrefs.u64(boot, 0x18) * rawrefs.u32(boot, 0x20)
    if read.volume.get("bytes", size) != size:
        raise el.Fatal(f"Windows gives the volume {read.volume['bytes']} bytes, and its boot sector {size}")
    stored = f"{boot[0x28]}.{boot[0x29]}"
    if read.lines and read.mode == "child" and read.volume["refs:version"] != stored:     # the writable mount upgraded the volume: its line is not the disk's
        before = read.volume_of("ro")
        if before and before.get("refs:version") == stored:     # Windows mounts the stored disk read-only, even where it opens no file of it
            read.volume = {**before, "refs:promised_clusters": promised(read.lines, before["refs:cluster_size"])}
        else:
            read.volume.update({"refs:version": stored, "refs:from_disk": ["refs:version"]})
            read.volume.pop("refs:volume_features", None)
    probe.unlink()
    if raw != read.sha256:
        raise el.Fatal(f"needs a server read: refs.ps1 -Read {slug} (the read is of an image with the raw SHA-256 {read.sha256[:12]}..., "
                       f"the stored one has {raw[:12]}...)")
    keep, record = el.vm_job, engine.volume_record
    el.vm_job = read.job
    engine.volume_record = lambda fs, given, _: record(fs, given, size)     # the engine has the size of the image
    try:
        said = engine.observe(slug, packing, work, validate=False)
    finally:
        el.vm_job, engine.volume_record = keep, record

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
                    "route": "Hyper-V corpus-server2025 (../machine/refs.ps1), read in by corpus-refs/scripts/observe.py",
                    "tools": {**tools, "server-read": f"corpus-refs/scripts/observe.py {engine.git_blob(__file__)}"}}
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
