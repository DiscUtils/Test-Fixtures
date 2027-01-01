"""The two builds that start from a finished disk, not from a format command (fixture.md section 5). build.py and replay.py use this.

A closed build: an image that a closed writer (a Windows machine) made once. The design has no format and no steps, but
    "cases": [IDs], "closed": {"writer": NAME, "build": "release and build number", "job": <repo path of the job file>,
                               "log": <path of the job's own log>, "image": <path of the raw image>}
(a relative path is taken from the repository; `X:\\...` is read as /mnt/x off Windows). The build imports the image; the record keeps
the writer, the job file's text and SHA-256 (line ends as LF), the log's SHA-256 and the raw image's. It cannot be built again:
replay.py checks the stored image against the record.

A build on a stored base: the design says "base_fixture": <slug> instead of a format, and only host steps. The build starts from that
fixture's stored images (checked against its manifest), and replay.py starts from the same ones (checked against the record).
"""
import hashlib
import json
import os
import re
from pathlib import Path

import contents
import envlib as el
import fixturelib as fl   # envlib put tools/corpus/common on the path

CLOSED_KEYS = ("writer", "build", "job", "log", "image")


def resolve(repo, path):
    w = re.match(r"([A-Za-z]):[/\\](.*)", str(path))
    if w and os.name != "nt":
        return Path(f"/mnt/{w[1].lower()}") / w[2].replace("\\", "/")
    p = Path(path)
    return p if p.is_absolute() else Path(repo) / p


def job_text(repo, job):
    """(text with LF line ends, its SHA-256) of a job file of the repository."""
    if Path(job).is_absolute() or ".." in Path(job).parts or ":" in job or "\\" in job:
        raise el.Fatal(f'closed.job: a path inside the repository, with "/": {job!r}')
    f = Path(repo) / job
    if not f.is_file():
        raise el.Fatal(f"closed.job: no file {job}")
    text = f.read_bytes().decode("utf-8").replace("\r\n", "\n")
    return text, hashlib.sha256(text.encode()).hexdigest()


def fresh_work(slug, work):
    import shutil
    wdir = Path(work) / slug
    shutil.rmtree(wdir, ignore_errors=True)
    wdir.mkdir(parents=True)
    el.WORK = wdir
    return wdir


def record_of(slug):
    record = el.REPO / "images" / el.FS / f"{slug}.build.json"
    if not record.exists():
        raise el.Fatal(f"{record} does not exist: run new-fixture.py {el.FS} {slug} first")
    return record


def save(record, **keys):
    rec = json.loads(record.read_text(encoding="utf-8"))
    rec.update(keys)
    fl.atomic_write_text(record, json.dumps(rec, indent=2, ensure_ascii=False) + "\n")


def closed(slug, design, work):
    """Import the closed writer's image: (raw work image, record path)."""
    c = design["closed"]
    if not isinstance(c, dict) or set(c) != set(CLOSED_KEYS) or not all(isinstance(c[k], str) and c[k].strip() for k in CLOSED_KEYS):
        raise el.Fatal(f'"closed": an object of the texts {", ".join(CLOSED_KEYS)}')
    if design.get("steps") or design.get("source") or (design.get("configuration") or {}).get("format") or "base_fixture" in design:
        raise el.Fatal('a "closed" design has no format, source, steps or base_fixture')
    cases = design.get("cases")
    if not isinstance(cases, list) or not cases or not all(isinstance(x, str) for x in cases):
        raise el.Fatal('a "closed" design names its "cases"')
    size = (design.get("configuration") or {}).get("sector_size", 512)
    if size not in fl.SECTOR_SIZES:
        raise el.Fatal(f"configuration.sector_size is 512 or 4096: {size!r}")
    fl.SECTOR, fl.KERNEL_WORDS = size, ""
    text, job_sha = job_text(el.REPO, c["job"])
    source, log = resolve(el.REPO, c["image"]), resolve(el.REPO, c["log"])
    for what, f in (("image", source), ("log", log)):
        if not f.is_file():
            raise el.Fatal(f"closed.{what}: no file {f}")
    record = record_of(slug)
    img = fresh_work(slug, work) / f"{slug}-img0.dd"
    el.copy_sparse(source, img)
    save(record, kind="closed",
         closed={"writer": c["writer"], "build": c["build"], "job": c["job"], "job_text": text, "job_sha256": job_sha,
                 "log_sha256": fl.sha256_file(log), "image_sha256": fl.sha256_file(img), "image_bytes": img.stat().st_size},
         dependencies=[{"name": c["writer"], "version": c["build"], "role": "format-tool"}])
    if size != 512:
        el.log_note(record, f"{fl.SECTOR_NOTE} {size}")
    el.log_note(record, f"imported the image that a closed writer made: {c['writer']}, {c['build']}, job {c['job']}; "
                        "it is not built again", case=sorted(cases))
    return img, record


def check_closed(fs, slug, build, work):
    """replay.py on a closed build: None when the stored image holds the disk the record names, else what is wrong."""
    wdir = Path(work) / slug
    wdir.mkdir(parents=True, exist_ok=True)
    stored = fl.image_dir(fs) / fl.stored_name(f"{slug}-img0.dd")
    if not fl.is_kept(stored):
        return f"not in the store: {stored.name}"
    raw = wdir / f"{slug}-img0.dd"
    raw.unlink(missing_ok=True)
    fl.unpack_image(stored, raw)
    got, want = fl.sha256_file(raw), build["closed"]["image_sha256"]
    raw.unlink()
    return None if got == want else f"the stored image's disk is {got[:12]}..., the record says {want[:12]}..."


def disk_name(stored, slug):
    """<slug>-img<n>.dd for a base's stored file <owner>-img<n>.vhdx."""
    m = re.search(r"-img(\d+)\.", stored)
    if not m:
        raise el.Fatal(f"not an image's name: {stored}")
    return f"{slug}-img{m[1]}.dd"


def unpack_base(fs, slug, images, wdir):
    """Unpack the stored images [{"file", "sha256"}] of a base as <slug>-img<n>.dd in `wdir`, each checked against its hash."""
    for e in images:
        stored = fl.image_dir(fs) / e["file"]
        if not fl.is_kept(stored) or fl.sha256_file(stored) != e["sha256"]:
            raise el.Fatal(f"base: the image store has no {e['file']} with the SHA-256 {e['sha256'][:12]}...")
        fl.unpack_image(stored, Path(wdir) / disk_name(e["file"], slug))


def based(slug, design, work):
    """The disks and the log of a design with "base_fixture", before its steps: (image path, record path, fixture entry)."""
    base = design["base_fixture"]
    cfg = dict(design.get("configuration") or {})
    if cfg.get("format") or design.get("source") or design.get("seed"):
        raise el.Fatal('a design with "base_fixture" has no format, source or seed')
    steps = design.get("steps") or []
    if not steps or any(s.get("where") != "host" for s in steps):
        raise el.Fatal('a design with "base_fixture" has host steps only ("where": "host")')
    folder = el.REPO / "images" / el.FS
    manifest = folder / f"{base}.manifest.json"
    if not str(base).startswith(f"{el.FS}-") or base == slug or not manifest.is_file():
        raise el.Fatal(f"base_fixture {base!r}: another fixture of {el.FS} that has a manifest")
    images = [{"file": e["file"], "sha256": e["sha256"]} for e in json.loads(manifest.read_text(encoding="utf-8"))["images"]]
    owner = fl.image_owner(images[0]["file"])
    made = json.loads((folder / f"{owner}.build.json").read_text(encoding="utf-8"))
    fl.use_drives(made)
    record = record_of(slug)
    wdir = fresh_work(slug, work)
    unpack_base(el.FS, slug, images, wdir)
    seed = fl.content_seed(made, owner)
    options, mtype = fl.log_mount(made)
    roles, gone = fl.device_roles(made), fl.missing_devices(made)
    if mtype:
        cfg.setdefault("mount_type", mtype)
    if roles:
        cfg.setdefault("devices", [{"role": r, **({"missing": True} if n in gone else {})} for n, r in sorted(roles.items())])
    save(record, base_fixture={"slug": base, "images": images}, dependencies=made["dependencies"])
    if roles:
        el.log_note(record, "devices: " + ", ".join(f"{slug}-img{n}.dd {r}{' missing' if n in gone else ''}" for n, r in sorted(roles.items())))
    if fl.SECTOR != 512:
        el.log_note(record, f"{fl.SECTOR_NOTE} {fl.SECTOR}")
    if fl.KERNEL_WORDS:
        el.log_note(record, f"{fl.KERNEL_WORDS_NOTE} {fl.KERNEL_WORDS}")
    if options or mtype:
        el.log_note(record, "mount:" + (f" -t {mtype}" if mtype else "") + (f" -o {','.join(options)}" if options else ""))
    el.log_note(record, f"base: {images[0]['sha256']}, content seed {seed}: the disks are those of the stored images of {base}")
    fx = {**design, "configuration": cfg, "seed": seed, "cases": sorted({c for s in steps for c in s.get("case") or []})}
    return wdir / f"{slug}-img0.dd", record, contents.with_stream(fx)
