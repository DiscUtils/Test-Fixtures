"""Shared helpers of the fixture tools (new-fixture.py, lint-fixture.py, compare.py, tally.py, the format's build and observe
scripts): the slug rule, file names of a fixture, the sidecar schemas and their validation, the template, the scoped-key registry of
a catalog's rules.md, the checks of the manifest's case entries, hashes and times, the image store folder. Spec:
.claude/skills/_shared/fixture.md. Python 3.9+, standard library only; schema validation uses the `jsonschema` package when it is
importable and is skipped (said once) when it is not. Not run by itself.

The schemas are the JSON Schema (draft 2020-12) files in schemas/ at the top of the repository, one per sidecar format; a JSON
sidecar names its schema by `"$schema": "<relative path to the schema file>"` (schema_ref; the schema's `$id` stays its
identity), a view's lines by the file name. Every process that writes sidecars
calls validate_written() once, as its last step, on the files it wrote.
"""
import contextlib
import datetime
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

TEMPLATE_REL = ".claude/skills/_shared/fixture-template"
SCHEMA_DIR = Path(__file__).resolve().parents[3] / "schemas"
SCHEMA_BASE = "https://github.com/LordMike/DiscUtils-Test-Fixtures/schemas/"
SCHEMA_FILES = {"manifest": "fixture-manifest-6.schema.json", "build": "fixture-build-4.schema.json",
                "tally": "fixture-tally-5.schema.json", "view": "fixture-view-line-3.schema.json",
                "observation": "fixture-observation-2.schema.json", "keys": "fixture-keys-1.schema.json"}

# The placeholders a log entry, a note or a sidecar writes instead of a path of the machine that built the fixture, each followed by
# a relative path ($REPO/tools/corpus/common/fsop.py). The vocabulary is .claude/skills/_shared/glossary.md and fixture.md
# "Placeholders"; fixture-log.py and fixture-log.ps1 keep the same names (FIXTURE_LOG_<NAME> tells them the value).
PLACEHOLDERS = {
    "$REPO": "the repository checkout the build runs from (a worktree included)",
    "$WORK": "the build's scratch folder for this fixture, where the image is made",
    "$MOUNT": "the folder where the volume under build is mounted",
    "$TOOLS": "the install root of the pinned tools",
}
PLACEHOLDER_RE = re.compile(r"\$[A-Z][A-Z0-9_]*")
MACHINE_PATH_RE = re.compile(r"(?<![\w$.~-])(?:/(?:mnt|root|home|opt|run|tmp|usr|Users)/|(?<![A-Za-z])[A-Za-z]:[\\/])")


def schema_id(kind):
    """The $id of the schema of a sidecar kind (manifest, build, tally, view, observation): the schema's identity."""
    return SCHEMA_BASE + SCHEMA_FILES[kind]


def schema_ref(kind, folder=None):
    """What a sidecar's `$schema` says: the relative path from the sidecar's folder to its schema file in schemas/, so editors
    find it offline. Default: a fixture sidecar's folder, images/<format>/ (`../../schemas/<file>`)."""
    if folder is None:
        return "../../schemas/" + SCHEMA_FILES[kind]
    return Path(os.path.relpath(SCHEMA_DIR / SCHEMA_FILES[kind], Path(folder).resolve())).as_posix()


def schema_ref_problem(got, kind, path):
    """None when `got` (a sidecar's `$schema`) is a relative path to the schema of `kind` (`../` steps, then schemas/<file>) and,
    for a sidecar inside this repository, leads to that file; else the problem."""
    name = SCHEMA_FILES[kind]
    if not isinstance(got, str) or not re.fullmatch(r"(\.\./)*schemas/" + re.escape(name), got):
        return f"$schema is {got!r}, a {kind} names a relative path to schemas/{name}"
    path = Path(path).resolve()
    if SCHEMA_DIR.parent in path.parents and (path.parent / got).resolve() != (SCHEMA_DIR / name).resolve():
        return f"$schema {got!r} does not lead from {path.parent.name}/ to schemas/{name}"
    return None

FORMAT_RE = re.compile(r"^[a-z0-9]+$")
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+){2,}$")
SLUG_MAX = 40
CASE_ID_RE = re.compile(r"^[A-Z0-9]+(-[A-Z0-9]+)*-[0-9]{3,}$")
LABEL_RE = re.compile(r"^[a-z][a-z0-9-]*$")
LFS_MAGIC = b"version https://git-lfs.github.com/spec/v1"


class Fatal(Exception):
    """The tool could not run (exit code 2)."""


# ---- names -----------------------------------------------------------------------------------------------------------------

def slug_problems(slug, fmt):
    """The reasons `slug` breaks the slug rule of fixture.md section 1 for folder `fmt` (empty list: fine)."""
    out = []
    if not FORMAT_RE.match(fmt or ""):
        out.append(f"format {fmt!r} is not lowercase letters and digits")
    if not SLUG_RE.match(slug):
        out.append("slug must be lowercase letters, digits and hyphens, at least three hyphen-separated parts "
                   "(<format>-<configuration>-<content>)")
    if len(slug) > SLUG_MAX:
        out.append(f"slug is {len(slug)} characters, at most {SLUG_MAX}")
    if slug.split("-")[0] != fmt:
        out.append(f"slug must start with the format name {fmt!r}")
    return out


def name_kind(slug, name):
    """What file `name` is, for fixture `slug` (fixture.md section 2): image, sha256, view, dump, manifest, build, readme, tally,
    keys; None when it is none of the known names."""
    for suffix, kind in ((".sha256", "sha256"), (".manifest.json", "manifest"), (".build.json", "build"),
                         (".readme.md", "readme"), (".dump.txt", "dump"), (".view.jsonl", "view"), (".tally.json", "tally"),
                         (".keys.json", "keys")):
        if name == slug + suffix:
            return kind
    if re.fullmatch(re.escape(slug) + r"-img[0-9]+\.[a-z0-9]+", name):
        return "image"
    m = re.fullmatch(re.escape(slug) + r"\.([a-z][a-z0-9-]*)\.view\.jsonl", name)
    if m:
        return "view"
    return None


def view_reading(slug, name):
    """The reading of a view file name: `loaded` for <slug>.view.jsonl, else the <reading> of <slug>.<reading>.view.jsonl."""
    if name == slug + ".view.jsonl":
        return "loaded"
    m = re.fullmatch(re.escape(slug) + r"\.([a-z][a-z0-9-]*)\.view\.jsonl", name)
    return m.group(1) if m else None


IMAGE_NAME_RE = re.compile(r"^([a-z0-9-]+)-img[0-9]+\.[a-z0-9]+$")


def image_owner(name):
    """The slug of the fixture that owns image file `name` (<owner>-img<N>.<ext>), or None when it is not an image name."""
    m = IMAGE_NAME_RE.match(name or "")
    return m.group(1) if m else None


def shared_image_problems(folder, slug, images):
    """[(code, message)] for the images of fixture `slug`'s manifest (its `images` entries) that another fixture owns (fixture.md
    section 1, "Shared images"): the owner's manifest is in `folder` and lists the same file with the same bytes and sha256."""
    out = []
    for e in images:
        owner = image_owner(e.get("file"))
        if owner is None or owner == slug:
            continue
        mp = Path(folder) / f"{owner}.manifest.json"
        if not mp.is_file():
            out.append(("shared-image", f"{e['file']} belongs to fixture {owner}, which has no manifest in {Path(folder).name}/"))
            continue
        try:
            m = json.loads(mp.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as x:
            out.append(("shared-image", f"{e['file']}: the owner's manifest {mp.name} cannot be read: {x}"))
            continue
        theirs = next((i for i in m.get("images") or [] if isinstance(i, dict) and i.get("file") == e["file"]), None)
        if theirs is None:
            out.append(("shared-image", f"{e['file']} is not in its owner's manifest {mp.name}"))
        elif (theirs.get("bytes"), theirs.get("sha256")) != (e.get("bytes"), e.get("sha256")):
            out.append(("shared-image", f"{e['file']}: bytes or sha256 differ from its owner's manifest {mp.name}"))
    return out


def sharers(folder, owner):
    """The slugs of the fixtures in `folder` whose manifest lists an image that fixture `owner` owns: they read its image and must
    be observed again after it is rebuilt."""
    out = []
    for mp in sorted(Path(folder).glob("*.manifest.json")):
        slug = mp.name[:-len(".manifest.json")]
        if slug == owner:
            continue
        try:
            m = json.loads(mp.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        if any(isinstance(e, dict) and image_owner(e.get("file")) == owner for e in m.get("images") or []):
            out.append(slug)
    return out


# ---- paths -----------------------------------------------------------------------------------------------------------------

def shared_path(root, rel, override=None):
    """The template: --template when given, else <root>/<rel>. Fatal when it does not exist."""
    p = Path(override) if override else Path(root) / rel
    if not p.exists():
        raise Fatal(f"not found: {p}" + ("" if override else " (give --template, or --root of the repository)"))
    return p


IMAGE_STORE_ENV = "CORPUS_IMAGE_STORE"


def main_checkout():
    """The main checkout of this repository: this file's checkout, or for a git worktree (.git is a file naming
    <main>/.git/worktrees/<name>) the checkout it belongs to. A Windows path in that file is mapped to /mnt/<drive> off Windows."""
    root = Path(__file__).resolve().parents[3]
    dotgit = root / ".git"
    if dotgit.is_file():
        m = re.match(r"gitdir:\s*(.+)", dotgit.read_text(encoding="utf-8").strip())
        if m:
            g = m.group(1).strip()
            w = re.match(r"([A-Za-z]):[/\\](.*)", g)
            if w and os.name != "nt":
                g = f"/mnt/{w.group(1).lower()}/{w.group(2)}"
            gp = Path(g)
            if not gp.is_absolute():
                gp = root / gp
            if gp.parent.name == "worktrees":
                return gp.resolve().parents[2]
    return root


def image_dir(fmt, create=False):
    """The folder of format `fmt` in the image store, where the disk images (<slug>-img*) live; never committed (.gitignore). The
    store is $CORPUS_IMAGE_STORE when set, else images/ of the main checkout, so every worktree's images sit in one folder (user,
    2026-12-12: one folder to zip and share). `create` makes the folder when it is missing (for a writer)."""
    env = os.environ.get(IMAGE_STORE_ENV)
    d = (Path(env) if env else main_checkout() / "images") / fmt
    if create:
        d.mkdir(parents=True, exist_ok=True)
    return d


# ---- stored images: dynamic VHDX containers --------------------------------------------------------------------------------

CONTAINER = "vhdx"           # every image in the store is a dynamic VHDX holding the raw disk the build made (fixture.md section 1)
VHDX_BLOCK_SIZE = "1M"       # the VHDX block size, unless a build names another
WORK_EXT = ".dd"             # a work image (the build's, or one unpacked from the store): a raw disk, sparse


def stored_name(name):
    """The store's file name for a work image name: <slug>-img<N>.dd -> <slug>-img<N>.vhdx."""
    return re.sub(r"\.[a-z0-9]+$", "", Path(name).name) + "." + CONTAINER


def work_name(name):
    """The raw work image's file name for a store file name: <slug>-img<N>.vhdx -> <slug>-img<N>.dd."""
    return re.sub(r"\.[a-z0-9]+$", "", Path(name).name) + WORK_EXT


def store_image(raw, dest, block_size=VHDX_BLOCK_SIZE):
    """Write the sparse raw work image `raw` into the store as the dynamic VHDX `dest` (qemu-img convert; zero runs stay
    unallocated), first beside `raw` and then copied over, so the store never holds a half-written file. Returns `dest`."""
    import shutil
    import subprocess
    raw, dest = Path(raw), Path(dest)
    tmp = raw.with_name(stored_name(raw.name) + ".tmp")
    subprocess.run(["qemu-img", "convert", "-q", "-f", "raw", "-O", CONTAINER, "-o", f"subformat=dynamic,block_size={block_size}",
                    str(raw), str(tmp)], check=True)
    part = dest.with_name(dest.name + ".part")
    shutil.copyfile(tmp, part)
    os.replace(part, dest)
    tmp.unlink()
    return dest


def unpack_image(stored, dest):
    """Unpack the disk of the store file `stored` (a VHDX) into the raw file `dest`, sparse: unallocated blocks and zero runs
    become holes, so a 16 TiB disk with 100 MiB of data takes 100 MiB. `dest`'s folder must take a file of the disk's size (ext4
    with 4 KiB blocks stops at 16 TiB: larger disks go on XFS). Returns `dest`."""
    import shutil
    import subprocess
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["qemu-img", "convert", "-q", "-f", CONTAINER, "-O", "raw", str(stored), str(dest)], check=True)
    # qemu-img writes every allocated VHDX block out whole, zeros included (a 1 MiB block holding one 4 KiB bitmap): punch the
    # zero runs out again, so a disk whose metadata is spread over many groups stays as small as its data
    if shutil.which("fallocate"):
        subprocess.run(["fallocate", "--dig-holes", str(dest)], check=True)
    return dest


def disk_bytes(stored):
    """The virtual size of the disk inside the store file `stored` (qemu-img info)."""
    import subprocess
    r = subprocess.run(["qemu-img", "info", "--output=json", str(stored)], check=True, capture_output=True, text=True)
    return json.loads(r.stdout)["virtual-size"]


def data_ranges(path):
    """[(start, end)] of the data a sparse file holds (SEEK_DATA / SEEK_HOLE; the whole file where those are not supported)."""
    out = []
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        if not hasattr(os, "SEEK_DATA"):
            return [(0, size)] if size else []
        pos = 0
        while pos < size:
            try:
                start = os.lseek(f.fileno(), pos, os.SEEK_DATA)
            except OSError:   # ENXIO: no data after pos
                break
            end = os.lseek(f.fileno(), start, os.SEEK_HOLE)
            out.append((start, end))
            pos = end
    return out


def same_content(a, b):
    """True when files `a` and `b` hold the same bytes (a hole reads as zeros), reading only the ranges either holds data in, so
    two 16 TiB sparse disks compare in seconds."""
    if os.path.getsize(a) != os.path.getsize(b):
        return False
    ranges = sorted(data_ranges(a) + data_ranges(b))
    merged = []
    for s, e in ranges:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    with open(a, "rb") as fa, open(b, "rb") as fb:
        for s, e in merged:
            fa.seek(s)
            fb.seek(s)
            while s < e:
                n = min(1 << 20, e - s)
                if fa.read(n) != fb.read(n):
                    return False
                s += n
    return True


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise Fatal(f"cannot read {path}: {e}")
    except json.JSONDecodeError as e:
        raise Fatal(f"{path}: not JSON: {e}")


def read_manifest(path):
    return load_json(path)


def read_build(path):
    return load_json(path)


def atomic_write_text(path, text):
    path = Path(path)
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    for _ in range(50):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.1)
    raise Fatal(f"cannot replace {path}: still open in another process")


# ---- large sidecars ----------------------------------------------------------------------------------------------------------
# A fixture of millions of entries has a view and a tally of gigabytes (ext4-64k-e2fsprogs-1-41-htree: 1.7 and 1.6 GB). They are
# read in 16 MiB pieces and written as they are encoded, never as one read or write of the whole file. They are written to a new
# file beside the old one and renamed over it: in WSL, opening an existing file of gigabytes on the Windows drive with O_TRUNC
# failed with EINVAL inside the build's memory-limited scope (its page cache charged to the scope), while a new file never did.

IO_CHUNK = 1 << 24


def read_text_chunked(path):
    """The UTF-8 text of `path`, read in IO_CHUNK pieces."""
    with open(path, "r", encoding="utf-8") as f:   # newlines as Path.read_text reads them
        return "".join(iter(lambda: f.read(IO_CHUNK), ""))


def read_json(path):
    """The JSON document of `path`, read in pieces (read_text_chunked)."""
    return json.loads(read_text_chunked(path))


def write_json(path, obj, **kw):
    """`obj` as JSON (json.dump's keyword arguments) and a newline, written to `path` as it is encoded: the same bytes as
    json.dumps(obj, **kw) + "\\n", without the whole document in memory."""
    with replacing(path) as f:
        json.dump(obj, f, **kw)
        f.write("\n")


def write_lines(path, lines):
    """Each string of the iterable `lines` written to `path` as it comes (a view: one JSON line each, with its newline)."""
    with replacing(path) as f:
        for line in lines:
            f.write(line)


@contextlib.contextmanager
def replacing(path):
    """A text file (UTF-8, LF) written as <path>.part and renamed over `path` when the block ends without an error, removed
    otherwise: the old file is never truncated in place."""
    path = Path(path)
    part = path.with_name(path.name + ".part")
    try:
        with open(part, "w", encoding="utf-8", newline="\n") as f:
            yield f
        os.replace(part, path)
    finally:
        if part.exists():
            part.unlink()


# ---- hashes and times ------------------------------------------------------------------------------------------------------

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_entry(path, **extra):
    """A manifest entry of a view, dump or tally file: its bare name with the size and SHA-256 of the file as it is, plus `extra`
    (`reading`, `driver`, `tool`, ...). `published` is put back by keep_published."""
    path = Path(path)
    return {"file": path.name, "bytes": path.stat().st_size, "sha256": sha256_file(path), **extra}


def keep_published(manifest, old_path):
    """Put the `published` of the manifest at `old_path` (when there is one) into the entries of `manifest` (a dict about to be
    written) that name the same file with the same size and SHA-256: a file that changed is no longer what was published, so its
    entry has none until publish.py writes it again. Returns `manifest`."""
    try:
        old = json.loads(Path(old_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return manifest
    was = {e["file"]: e for k in ("images", "views", "dumps", "tally") for e in (old.get(k) or [])
           if isinstance(e, dict) and "published" in e and isinstance(e.get("file"), str)}
    for k in ("images", "views", "dumps", "tally"):
        for e in manifest.get(k) or []:
            o = was.get(e.get("file"))
            if o and o.get("bytes") == e.get("bytes") and o.get("sha256") == e.get("sha256"):
                e["published"] = o["published"]
    return manifest


def refresh_manifest_hashes(manifest_path):
    """After a process rewrote a view, dump or tally beside the manifest (tally.py fixture and rematch): bring the size and SHA-256
    of the manifest's entries for those files up to date, and drop the `published` of an entry whose file changed. Does nothing
    when there is no manifest yet. Returns True when it rewrote the manifest."""
    mp = Path(manifest_path)
    if not mp.is_file():
        return False
    m = json.loads(mp.read_text(encoding="utf-8"))
    changed = False
    for k in ("views", "dumps", "tally"):
        for e in m.get(k) or []:
            f = mp.parent / e["file"]
            if f.is_file() and (f.stat().st_size != e.get("bytes") or sha256_file(f) != e.get("sha256")):
                e["bytes"], e["sha256"] = f.stat().st_size, sha256_file(f)
                e.pop("published", None)
                changed = True
    if changed:
        mp.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return changed


def is_lfs_pointer(path):
    """True for a Git LFS pointer file (the image was not smudged on checkout)."""
    try:
        if os.path.getsize(path) > 1024:
            return False
        with open(path, "rb") as f:
            return f.read(len(LFS_MAGIC)) == LFS_MAGIC
    except OSError:
        return False


def utc_now(ms=False):
    t = datetime.datetime.now(datetime.timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%S") + (f".{t.microsecond // 1000:03d}" if ms else "") + "Z"


_TIME_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})$")


def parse_time(s):
    """Seconds since the epoch (float) of an ISO 8601 time with Z or an offset; None when it does not parse."""
    m = _TIME_RE.match(s) if isinstance(s, str) else None
    if not m:
        return None
    y, mo, d, h, mi, sec = (int(m.group(i)) for i in range(1, 7))
    try:
        base = datetime.datetime(y, mo, d, h, mi, sec, tzinfo=datetime.timezone.utc).timestamp()
    except ValueError:
        return None
    frac = float("0." + m.group(7)) if m.group(7) else 0.0
    off = 0
    if m.group(8) != "Z":
        sign = 1 if m.group(8)[0] == "+" else -1
        off = sign * (int(m.group(8)[1:3]) * 3600 + int(m.group(8)[4:6]) * 60)
    return base + frac - off


# ---- the scoped key registry -----------------------------------------------------------------------------------------------

SCOPED_KEY_RE = re.compile(r"^[a-z0-9]+:[a-z0-9_.-]+$")


REGISTRY_SOURCES = ("reader", "dump")
REGISTRY_KINDS = ("named", "number", "text", "object")  # rules-template section 8
REGISTRY_COLUMNS = ("key", "meaning", "kind", "encoding", "source")


def registry_row_problems(text):
    """[(key, cells, wanted)] for each registry row whose number of cells differs from the header's (a `|` inside a cell splits it
    and shifts every later column). [] when the section is missing, has no header, or all rows fit."""
    lines = text.split("\n")
    start = next((i + 1 for i, l in enumerate(lines) if re.match(r"^#{1,6}\s", l) and "scoped view keys" in l.lower()), None)
    if start is None:
        return []
    wanted, out = None, []
    for line in lines[start:]:
        if re.match(r"^#{1,6}\s", line):
            break
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip().strip("` ") for c in re.split(r"(?<!\\)\|", s.strip("|"))]
        if wanted is None and cells[0].lower() == "key":
            wanted = len(cells)
        elif wanted is not None and SCOPED_KEY_RE.match(cells[0]) and len(cells) != wanted:
            out.append((cells[0], len(cells), wanted))
    return out


def is_number_value(v):
    """True for a JSON number (not a bool) or a non-empty list of them: what a registry key of kind `number` holds."""
    if isinstance(v, list):
        return bool(v) and all(is_number_value(x) and not isinstance(x, list) for x in v)
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _registry_table(text):
    """(header cells or None, [(key, cells)]) of the table under the heading that names "Scoped view keys"; None without it."""
    lines = text.split("\n")
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^#{1,6}\s", line) and "scoped view keys" in line.lower():
            start = i + 1
            break
    if start is None:
        return None
    header, rows = None, []
    for line in lines[start:]:
        if re.match(r"^#{1,6}\s", line):
            break
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip().strip("` ") for c in re.split(r"(?<!\\)\|", s.strip("|"))]
        if len(cells) < 3:
            continue
        if SCOPED_KEY_RE.match(cells[0]):
            rows.append((cells[0], cells))
        elif header is None and cells[0].lower() == "key":
            header = [c.lower() for c in cells]
    return header, rows


def parse_registry(text):
    """The registry of a rules.md: {key: kind} from the table under the heading that names "Scoped view keys" (rules-template
    section 8; columns Key | Meaning | Kind | Encoding | Source). None when the heading is missing. Rows whose key is not
    `<scope>:<name>` (the header, the separator, the template's placeholder row) are skipped."""
    t = _registry_table(text)
    if t is None:
        return None
    return {key: cells[2].lower() for key, cells in t[1]}


def parse_registry_sources(text):
    """{key: source} from the registry's Source column (`reader` or `dump`, lowercase; "" when a row has no cell), or None when
    the section or the column is missing."""
    t = _registry_table(text)
    if t is None or t[0] is None or "source" not in t[0]:
        return None
    i = t[0].index("source")
    return {key: (cells[i].lower() if i < len(cells) else "") for key, cells in t[1]}


# ---- the build record --------------------------------------------------------------------------------------------------------

def aimed_cases(build):
    """The case IDs a fixture's build aimed at: the union of its log entries' `cases_introduced`, sorted."""
    log = build.get("log") if isinstance(build, dict) and isinstance(build.get("log"), list) else []
    return sorted({c for e in log if isinstance(e, dict) for c in e.get("cases_introduced") or [] if isinstance(c, str)})


def path_problems(text):
    """[(code, message)] for one string of a log entry or a sidecar: a `$NAME` that is not a placeholder (`placeholder-unknown`),
    and a path of the machine that built it (`machine-path`)."""
    out = []
    if not isinstance(text, str):
        return out
    for name in sorted(set(PLACEHOLDER_RE.findall(text)) - set(PLACEHOLDERS)):
        out.append(("placeholder-unknown", f"{name} is not a placeholder (the set: {', '.join(PLACEHOLDERS)}); if a real path "
                                           "needs a new one, add it to the vocabulary (glossary.md, fixture.md \"Placeholders\", "
                                           "fixturelib.PLACEHOLDERS and the loggers)"))
    m = MACHINE_PATH_RE.search(text)
    if m:
        snip = text[m.start():m.start() + 40]
        out.append(("machine-path", f"{snip!r} is a path of the machine that built it: write it as {', '.join(PLACEHOLDERS)} "
                                    "followed by a relative path, and a program on PATH by its bare name"))
    return out


def strings(v):
    """Every string value in a JSON value (object keys are not values)."""
    if isinstance(v, str):
        return [v]
    if isinstance(v, list):
        return [s for x in v for s in strings(x)]
    if isinstance(v, dict):
        return [s for x in v.values() for s in strings(x)]
    return []


def log_configuration(build):
    """What a build log says the configuration was, in the shape config_values reads: {"size": the last `truncate -s` before the
    format, "format_argv": the format command (the run after it, without `env` assignments, `-q`, `-F` and the image), "mount": the
    -o options of the log's first mount}. Empty values when the log has none."""
    runs = [e for e in (build.get("log") or []) if isinstance(e, dict) and e.get("kind") == "run" and isinstance(e.get("argv"), list)]
    size, fmt, mount, image = None, None, [], None
    for n, e in enumerate(runs):
        a = e["argv"]
        if a[:2] == ["truncate", "-s"] and len(a) > 3 and e.get("on") != "build-vm":
            size, image = a[2], a[-1]
            nxt = runs[n + 1]["argv"] if n + 1 < len(runs) else []
            while nxt and (nxt[0] == "env" or "=" in nxt[0]):
                nxt = nxt[1:]
            fmt = [Path(nxt[0]).name] + [x for x in nxt[1:] if x not in ("-q", "-F", image)] if nxt else None
    for e in runs:   # the first mount of the volume (a later remount is a step)
        a = e["argv"]
        if a and a[0] == "mount":
            mount = [x for x in a[a.index("-o") + 1].split(",") if x] if "-o" in a[:-1] else []
            break
    return {"size": size, "format_argv": fmt, "mount": mount}


def readme_facts(build, tally, manifest=None, plugin=None):
    """The readme's generated first paragraph (fixture.md section 6): the image size (the build log's last truncate; the manifest's
    `bytes` are the container file's, not the disk's) and what the format part's readme_facts says of the tally's volume facts."""
    size = log_configuration(build or {})["size"]
    if size is not None:
        size = size_words(size)
    parts = [f"a {size} image" if size else "an image"]
    vol = next((e.get("volume") for e in (tally or {}).get("images") or [] if isinstance(e, dict) and e.get("role") == "image"
                and e.get("tallied")), None)
    if plugin is not None and hasattr(plugin, "readme_facts") and vol:
        parts.append(plugin.readme_facts(vol))
    return "**Facts** (generated from the build log and the tally): " + "; ".join(parts) + "."


def size_words(size):
    """'2M' or 2097152 -> '2 MiB'."""
    m = re.fullmatch(r"([0-9]+)([KMGT]?)", str(size).strip().upper())
    if not m:
        return str(size)
    n = int(m.group(1)) << {"": 0, "K": 10, "M": 20, "G": 30, "T": 40}[m.group(2)]
    for unit, shift in (("TiB", 40), ("GiB", 30), ("MiB", 20), ("KiB", 10)):
        if n >= 1 << shift and n % (1 << shift) == 0:
            return f"{n >> shift} {unit}"
    return f"{n} bytes"


README_FACTS_PREFIX = "**Facts** "


def readme_with_facts(text, slug, facts):
    """The readme with its facts paragraph (the first paragraph after the title) replaced by `facts`; a readme without one gets it
    before its text, which stays as the purpose."""
    lines = (text or "").replace("\r\n", "\n").split("\n")
    body = "\n".join(lines[1:]).strip("\n") if lines and lines[0].startswith("# ") else (text or "").strip("\n")
    paras = [p for p in body.split("\n\n") if p.strip()]
    if paras and paras[0].startswith(README_FACTS_PREFIX):
        paras = paras[1:]
    return "\n\n".join([f"# {slug}", facts] + paras) + "\n"


_TOKEN = re.compile(r"[A-Za-z0-9_=.^-]+")
_SIZE_TOKEN = re.compile(r"^[0-9]+[kKmMgGtT]?$")


def config_values(configuration):
    """{option: [values]} of a packing, design or build record configuration: each `-x` of the format command (`format` in a
    packing or design file, `format_argv` in a build record) with its comma-split values, and `mount` with the mount options. The
    size is under `size`. A command that is not a list gives nothing."""
    out = {}
    fmt = configuration.get("format_argv", configuration.get("format")) if isinstance(configuration, dict) else None
    if isinstance(fmt, list):
        opt = None
        for tok in (str(t) for t in fmt[1:]):
            if tok.startswith("-") and not _SIZE_TOKEN.match(tok[1:]):
                opt = tok
                out.setdefault(opt, [])
            elif opt is not None:
                out[opt] += [v for v in tok.split(",") if v]
    mount = configuration.get("mount") if isinstance(configuration, dict) else None
    out["mount"] = [str(m) for m in mount] if isinstance(mount, list) else []
    if isinstance(configuration, dict) and isinstance(configuration.get("size"), str):
        out["size"] = [configuration["size"]]
    return out


def prose_names_config(value, configuration):
    """(named, missing): `named` is True when a prose variant value names a value of the configuration (a whole token of it equals
    one); `missing` is the value itself when it is nothing but a size-like token (`1024`, `64M`) the configuration does not hold.
    A longer prose value that names no value is not a contradiction, only untied."""
    vals = config_values(configuration)
    have = {v for vs in vals.values() for v in vs} | {v.split("=", 1)[0] for v in vals["mount"]}
    text = str(value).strip()
    named = any(t in have for t in _TOKEN.findall(text))
    return named, ([text] if _SIZE_TOKEN.match(text) and text not in have else [])


def variant_problems(variant, configuration):
    """Why a fixture's `variant` {key: value} and its `configuration` disagree (fixture.md section 3; empty list: they agree).
    A setting variant (`<tool>:<option>`, `mount`) must be the configuration's value of that option. A prose variant that names a
    size-like value (`1024`) must find it in the configuration; one that names nothing is not checked."""
    out = []
    vals = config_values(configuration)
    for key, value in variant.items():
        value = str(value)
        if key == "mount" or re.match(r"^[a-z0-9]+:-", key):
            opt = "mount" if key == "mount" else key.split(":", 1)[1]
            have = vals.get(opt, [])
            names = [h.split("=", 1)[0] for h in have] if opt == "mount" else None
            if opt == "mount" and value.split("=", 1)[0] in names and value not in have:
                out.append(f"variant mount={value}: the configuration has {', '.join(have)}")
            elif opt != "mount" and not have:
                out.append(f"variant {key}={value}: the configuration does not set {opt}")
            elif opt != "mount" and value not in have:
                out.append(f"variant {key}={value}: the configuration has {opt} {','.join(have)}")
            elif opt == "mount" and value.split("=", 1)[0] not in names:
                out.append(f"variant mount={value}: the configuration has no such mount option")
        else:
            named, missing = prose_names_config(value, configuration)
            if not named and missing:
                out.append(f"variant {key!r}={value!r} names {', '.join(missing)}; the configuration holds none of it")
    return out


_NUMBERISH = re.compile(r"^[+-]?(?:0[xX][0-9a-fA-F]+|[0-9]+(?:\.[0-9]+)?)$")


def numberish(v):
    """True for a number (not a bool) or a string that is purely numeric or 0x hex; `unknown_0x0400` is not."""
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, float)):
        return True
    return isinstance(v, str) and bool(_NUMBERISH.match(v.strip()))


def find_numbers(v):
    """The numberish leaves of a value (lists and objects are searched, object keys are not)."""
    if isinstance(v, list):
        return [x for e in v for x in find_numbers(e)]
    if isinstance(v, dict):
        return [x for e in v.values() for x in find_numbers(e)]
    return [v] if numberish(v) else []


# ---- the sidecar schemas ---------------------------------------------------------------------------------------------------

def sidecar_kind(path):
    """The sidecar kind of a file name: manifest, build, tally, view, observation, keys; None for any other."""
    name = Path(path).name
    for suffix, kind in ((".manifest.json", "manifest"), (".build.json", "build"), (".tally.json", "tally"),
                         (".view.jsonl", "view"), (".observation.json", "observation"), (".keys.json", "keys")):
        if name.endswith(suffix):
            return kind
    return None


def _jsonschema():
    """The jsonschema package's draft 2020-12 validator class, or None when the package is not importable."""
    try:
        import jsonschema
        return jsonschema.Draft202012Validator
    except (ImportError, AttributeError):
        return None


def _where(error):
    return "$" + "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in error.absolute_path)


class Schemas:
    """The sidecar schemas of one schemas/ folder, validated with the jsonschema package. `available` is False when the package
    is not importable; every check then returns no problems and the caller says once that it skipped them."""

    def __init__(self, folder=None):
        self.folder = Path(folder) if folder else SCHEMA_DIR
        self.cls = _jsonschema()
        self._validators = {}

    @property
    def available(self):
        return self.cls is not None

    def validator(self, sid):
        """The validator of the schema whose $id is `sid`. Fatal when it is not one of ours or its file is missing."""
        if sid not in self._validators:
            if not isinstance(sid, str) or not sid.startswith(SCHEMA_BASE):
                raise Fatal(f"{sid!r} is not a schema of {SCHEMA_BASE}")
            path = self.folder / sid[len(SCHEMA_BASE):]
            schema = load_json(path)
            if schema.get("$id") != sid:
                raise Fatal(f"{path}: $id is {schema.get('$id')!r}, not {sid!r}")
            self._validators[sid] = self.cls(schema)
        return self._validators[sid]

    def errors(self, instance, sid, allow_fill=False):
        """`$.path: message` per error of `instance` against the schema `sid` (empty: valid). With `allow_fill`, an error on a
        string holding a `<fill` placeholder is left to lint's fill-left."""
        if not self.available:
            return []
        out = []
        for e in sorted(self.validator(sid).iter_errors(instance), key=lambda e: list(map(str, e.absolute_path))):
            if allow_fill and isinstance(e.instance, str) and "<fill" in e.instance:
                continue
            out.append(f"{_where(e)}: {e.message[:200]}")
        return out

    def file_problems(self, path, allow_fill=False, max_lines=3):
        """The schema problems of one sidecar file, each `name: ...`. A JSON sidecar must name the schema of its kind in
        `$schema`; each line of a view is checked against the view line schema (at most `max_lines` problems per file)."""
        path = Path(path)
        kind = sidecar_kind(path)
        if kind is None:
            return []
        try:
            text = read_text_chunked(path)
        except (OSError, UnicodeDecodeError) as e:
            return [f"{path.name}: {e}"]
        if kind == "view":
            out = []
            for n, line in view_paths_and_lines(text):
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as e:
                    out.append(f"{path.name}:{n}: not JSON: {e}")
                    continue
                out += [f"{path.name}:{n}: {x}" for x in self.errors(obj, schema_id("view"), allow_fill)[:1]]
                if len(out) >= max_lines:
                    break
            return out
        try:
            obj = json.loads(text)
        except json.JSONDecodeError as e:
            return [f"{path.name}: not JSON: {e}"]
        got = obj.get("$schema") if isinstance(obj, dict) else None
        problem = schema_ref_problem(got, kind, path)
        if problem:
            return [f"{path.name}: {problem}"]
        return [f"{path.name}: {x}" for x in self.errors(obj, schema_id(kind), allow_fill)]


def verify_manifest(manifest_path, images=None):
    """[(code, message)] of verify-manifest.py's checks of one manifest (its images' presence, size and SHA-256 in `images` or
    beside it; its views, dumps and tally beside it): the one implementation, which consumers run standalone."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("verify_manifest", Path(__file__).resolve().parent / "verify-manifest.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.verify(manifest_path, images)


def validate_written(paths, tool, folder=None, allow_fill=False, verify_images=True):
    """The last step of every process that writes or edits sidecars: each file it wrote, once, against its schema, and a manifest
    also with verify-manifest.py against the image store (unless `allow_fill`, a template, or not `verify_images`). Raises Fatal
    naming the first problems; says once on stderr when jsonschema is not installed (the schema checks are skipped then). Returns
    True when the schema checks ran."""
    s = Schemas(folder)
    problems = []
    if s.available:
        problems += [p for f in paths for p in s.file_problems(f, allow_fill)]
    else:
        print(f"{tool}: jsonschema is not installed; schema checks of the {len(paths)} file(s) written skipped", file=sys.stderr)
    if verify_images and not allow_fill:
        for f in paths:
            if sidecar_kind(f) == "manifest":
                fmt = Path(f).resolve().parent.name
                problems += [f"{Path(f).name}: [{c}] {m}" for c, m in verify_manifest(f, image_dir(fmt))]
    if problems:
        raise Fatal(f"{tool}: {len(problems)} problem(s) in the files written: " + "; ".join(problems[:3]))
    return s.available


# ---- the tally's case entries ----------------------------------------------------------------------------------------------

def load_view(path):
    """The line objects of a view file (a line that is not JSON is skipped), or None when it cannot be read."""
    try:
        text = read_text_chunked(path)
    except (OSError, UnicodeDecodeError):
        return None
    out = []
    for _, line in view_paths_and_lines(text):
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def facts_number(o):
    """An object's number in its facts (`<catalog>:inode.number`), or None (also for facts that are not an object's)."""
    if not isinstance(o, dict):
        return None
    return next((v for k, v in o.items() if k.endswith(":inode.number") and isinstance(v, int)), None)


def case_problems(cid, entry, image_names, image_file, views, volume_facts, object_facts, dump_text, loaded):
    """[(code, message)] for one case entry of a tally (fixture.md section 8): its `file` (absent: the `image` file) is one of the
    manifest's images; its `at`
    is a line of the loaded view (`volume`: the view's volume line; `<N>`, an object no directory names, is not looked up; a path
    the view cannot list, such as a raw no-key name, is an object of the facts that no view line shows) when the file is the `image`; the proof's fields are keys of that view line or of the facts at `at`, or of the volume (its view line or
    its facts); the proof's `contains` lines are text of the dump. `views` maps a view name to its line
    objects (None when it does not exist); `object_facts` maps a path to its facts in that file."""
    out = []
    if not isinstance(entry, dict):
        return [("case-shape", "the case entry is not an object")]
    f, at = entry.get("file", image_file), entry.get("at")
    if f not in image_names:
        out.append(("case-file", f"file {f} is not one of the manifest's images"))
    if not isinstance(at, str):
        return out
    line = None
    if f == image_file and loaded is not None:
        lines = views.get(loaded)
        if lines is None:
            out.append(("case-view", f"the loaded view {loaded} does not exist"))
        elif at == "volume":   # a container's view: its disk record
            first = lines[0] if lines else None
            line = next((first[k] for k in ("volume", "disk") if isinstance(first, dict) and isinstance(first.get(k), dict)), None)
            if line is None:
                out.append(("case-at", f"the loaded view {loaded} has no volume or disk line first"))
        elif at.startswith("/"):   # `<N>`: an object no directory names, which no view shows
            line = next((o for o in lines if isinstance(o, dict) and o.get("path") == at), None)
            first = lines[0].get("volume") if lines and isinstance(lines[0], dict) else None
            # a volume the driver refused to mount has a view of its volume line alone (state `refused`): no path is a line of it
            if line is None and not (isinstance(first, dict) and first.get("state") == "refused" and len(lines) == 1):
                # an object the view cannot list (a raw no-key name, a directory the driver fails to read) is checked against the
                # tally's facts instead: the facts name the path, and no view line shows that object under another path
                number = facts_number(object_facts.get(at))
                if number is None:
                    out.append(("case-at", f"path {at} is not a line of {loaded}, nor an object of the tally's facts"))
                elif any(isinstance(o, dict) and o.get("object") == number for o in lines):
                    out.append(("case-at", f"path {at} is not a line of {loaded}, which shows its object {number} elsewhere"))
    proof = entry.get("proof") if isinstance(entry.get("proof"), dict) else {}
    facts = volume_facts if at == "volume" else object_facts.get(at)
    first = (views.get(loaded) or [None])[0] if f == image_file and loaded is not None else None
    vline = next((first[k] for k in ("volume", "disk") if isinstance(first, dict) and isinstance(first.get(k), dict)), {})
    known = set(line or {}) | set(facts if isinstance(facts, dict) else {}) | set(vline) | set(volume_facts or {})
    for field in proof.get("fields") or []:
        if field not in known:
            out.append(("case-fields", f"{field} is a key of neither the view line nor the facts at {at}, nor of the volume"))
    for text in proof.get("contains") or []:
        if dump_text is None:
            out.append(("case-contains", "the proof quotes the dump and the fixture lists no dump"))
            break
        if text not in dump_text:
            out.append(("case-contains", f"{text[:40]!r} is not in the dump"))
    return out


def view_paths_and_lines(text):
    """The non-blank lines of a .view.jsonl text, split on LF only (a JSON string may hold U+2028): [(line number, text)]."""
    out = []
    parts = text.split("\n")
    if parts and parts[-1] == "":
        parts.pop()
    for n, line in enumerate(parts, 1):
        out.append((n, line.rstrip("\r")))
    return out
