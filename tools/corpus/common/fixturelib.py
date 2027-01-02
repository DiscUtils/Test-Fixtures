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
import errno
import fnmatch
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import casebook
import memlimit  # noqa: F401  (limits the memory of this process)

TEMPLATE_REL = ".claude/skills/_shared/fixture-template"
SCHEMA_DIR = Path(__file__).resolve().parents[3] / "schemas"
CATALOG_ROOT = Path(__file__).resolve().parents[3] / "catalog"   # a tool with --root sets it to that repository's
SCHEMA_BASE = "https://github.com/LordMike/DiscUtils-Test-Fixtures/schemas/"
SCHEMA_FILES = {"manifest": "fixture-manifest-7.schema.json", "build": "fixture-build-5.schema.json",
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
UNOPENED = ("refused", "hangs", "crashes")   # a view's volume `state` when the driver did not open the volume: that line is all of the view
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
        out.append("slug must be lowercase letters, digits and hyphens, at least three hyphen-separated parts")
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
    return None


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
    store is $CORPUS_IMAGE_STORE when set, else images/ of the main checkout, so every worktree's images sit in one folder, to zip and
    share. `create` makes the folder when it is missing (for a writer)."""
    env = os.environ.get(IMAGE_STORE_ENV)
    d = (Path(env) if env else main_checkout() / "images") / fmt
    if create:
        d.mkdir(parents=True, exist_ok=True)
    return d


# ---- stored images: dynamic VHDX containers --------------------------------------------------------------------------------

CONTAINER = "vhdx"           # every image in the store is a dynamic VHDX holding the raw disk the build made (fixture.md section 1)
STORED = (CONTAINER, "vhd", "vmdk")   # the extensions of the store's files: a VHD, VHDX or VMDK file that is itself under test is stored as it is (manifest: container none)
VHDX_BLOCK_SIZE = "1M"       # the VHDX block size, unless a build names another
WORK_EXT = ".dd"             # a work image (the build's, or one unpacked from the store): a raw disk, sparse


def stored_name(name):
    """The store's file name for a work image name: <slug>-img<N>.dd -> <slug>-img<N>.vhdx."""
    return re.sub(r"\.[a-z0-9]+$", "", Path(name).name) + "." + CONTAINER


def work_name(name):
    """The raw work image's file name for a store file name: <slug>-img<N>.vhdx -> <slug>-img<N>.dd."""
    return re.sub(r"\.[a-z0-9]+$", "", Path(name).name) + WORK_EXT


PACKED = ".zst"              # a store file may be kept as <file>.zst (seekzstd.py's format, the later release asset); the manifest names the plain file


def kept(path):
    """The file that holds the store file `path`: itself, else <path>.zst, else None. `path` is always the plain name; everything that
    opens a store file asks here, or goes through is_kept, kept_bytes, sha256_file, unpack_image, kept_files or drop_kept."""
    path = Path(path)
    packed = path.with_name(path.name + PACKED)
    return path if path.is_file() else packed if packed.is_file() else None


def is_kept(path):
    return kept(path) is not None


def kept_files(folder, pattern):
    """The plain paths, sorted, of the store files in `folder` whose plain name matches `pattern`, in either form."""
    folder = Path(folder)
    return sorted({p.with_name(p.name.removesuffix(PACKED)) for x in (pattern, pattern + PACKED) for p in folder.glob(x) if p.is_file()
                   if fnmatch.fnmatch(p.name.removesuffix(PACKED), pattern)}) if folder.is_dir() else []


def drop_kept(path):
    """Delete the store file `path` in both forms."""
    path = Path(path)
    for p in (path, path.with_name(path.name + PACKED)):
        p.unlink(missing_ok=True)


def kept_bytes(path):
    """The size of the plain file that `path` names (of a .zst: what its seek table says)."""
    f = kept(path)
    if f is None:
        raise Fatal(f"not in the store: {path}")
    if f == Path(path):
        return f.stat().st_size
    import seekzstd
    try:
        return seekzstd.total(f)
    except ValueError as e:
        raise Fatal(str(e))


def kept_content(path):
    """The plain file's bytes in chunks, from either form. Fatal for a damaged .zst."""
    f = kept(path)
    if f is None or f == Path(path):
        with open(path, "rb") as r:
            yield from iter(lambda: r.read(1 << 20), b"")
        return
    import seekzstd
    try:
        yield from seekzstd.content(f)
    except ValueError as e:
        raise Fatal(str(e))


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
    dest.with_name(dest.name + PACKED).unlink(missing_ok=True)   # of the image that this one replaces
    tmp.unlink()
    return dest


def unpack_image(stored, dest):
    """Unpack the disk of the store file `stored` (a VHDX, kept as it is or as .zst: kept()) into the raw file `dest`, sparse: unallocated blocks and zero runs
    become holes, so a 16 TiB disk with 100 MiB of data takes 100 MiB. `dest`'s folder must take a file of the disk's size (ext4
    with 4 KiB blocks stops at 16 TiB: larger disks go on XFS). Returns `dest`."""
    import shutil
    import subprocess
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    def convert(f):
        if not unpack_large(f, dest):
            subprocess.run(["qemu-img", "convert", "-q", "-f", CONTAINER, "-O", "raw", str(f), str(dest)], check=True)
    f = kept(stored)
    if f == Path(stored):
        try:
            convert(f)
        except subprocess.CalledProcessError:
            f = kept(stored)   # store-pack.py may have taken the plain file away just now
            if f == Path(stored):
                raise
    if f is None:
        raise Fatal(f"not in the store: {stored}")
    if f != Path(stored):   # qemu-img needs a file it can seek in: the plain VHDX, beside `dest` for as long as it reads
        plain = dest.with_name(f"{dest.name}.{os.getpid()}.{CONTAINER}")
        try:
            write_sparse(kept_content(stored), plain)
            convert(plain)
        finally:
            plain.unlink(missing_ok=True)
    # qemu-img writes every allocated VHDX block out whole, zeros included (a 1 MiB block holding one 4 KiB bitmap): punch the
    # zero runs out again, so a disk whose metadata is spread over many groups stays as small as its data
    if shutil.which("fallocate"):
        subprocess.run(["fallocate", "--dig-holes", str(dest)], check=True)
    return dest


VHDX_FILE_PARAMETERS = "caa16737-fa36-4d43-b3b6-33f0aa44e76b"   # [MS-VHDX] 2.6.2: the metadata items that the store reads
VHDX_DISK_SIZE = "2fa54224-cd1b-4876-b211-5dbed83bf4b8"
VHDX_LOGICAL_SECTOR = "8141bf1d-a96f-4709-ba47-f233a8faab5f"
VHDX_HEAD_BYTES = 256 << 20   # how far into a store file its headers, region table and metadata are looked for (qemu-img: after the BAT)


def _guid(text):
    import uuid
    return uuid.UUID(text).bytes_le


def vhdx_metadata(at):
    """(has a log to replay, the BAT's offset, {item GUID bytes: its first 8 bytes}) of a VHDX read by `at(offset, n)` -> bytes ([MS-VHDX]
    2.2: the headers at 64 KiB and 128 KiB, the region table at 192 KiB, the metadata table), None when it is no VHDX or lacks the regions."""
    if at(0, 8) != b"vhdxfile":
        return None
    heads = [h for h in (at(0x10000, 4096), at(0x20000, 4096)) if h[:4] == b"head"]
    table = at(0x30000, 0x10000)
    if not heads or table[:4] != b"regi":
        return None
    region = {table[i:i + 16]: int.from_bytes(table[i + 16:i + 24], "little") for i in range(16, 16 + 32 * int.from_bytes(table[8:12], "little"), 32)}
    bat, meta = (region.get(_guid(g)) for g in ("2dc27766-f623-4200-9d64-115e9bfd4a08", "8b7ca206-4790-4b9a-b8fe-575f050f886e"))
    if not bat or not meta:
        return None
    table = at(meta, 0x10000)
    if table[:8] != b"metadata":
        return None
    item = {table[i:i + 16]: at(meta + int.from_bytes(table[i + 16:i + 20], "little"), 8) for i in range(32, 32 + 32 * int.from_bytes(table[10:12], "little"), 32)}
    return any(any(h[48:64]) for h in heads), bat, item


def stored_sector_size(stored):
    """The logical sector size that the store file `stored` (a VHDX, plain or kept as .zst) says in its metadata ([MS-VHDX] 2.6.2.4):
    512 or 4096, else None (not in the store, no VHDX, metadata beyond its first VHDX_HEAD_BYTES, another size)."""
    if stored is None or not is_kept(stored):
        return None
    head, chunks = bytearray(), kept_content(stored)

    def at(offset, n):   # the file's bytes, read on only as far as asked
        while len(head) < min(offset + n, VHDX_HEAD_BYTES):
            chunk = next(chunks, b"")
            if not chunk:
                break
            head.extend(chunk)
        return bytes(head[offset:offset + n])
    try:
        found = vhdx_metadata(at)
    except (Fatal, OSError):
        return None
    finally:
        chunks.close()
    sector = found and found[2].get(_guid(VHDX_LOGICAL_SECTOR))
    size = int.from_bytes(sector[:4], "little") if sector and len(sector) >= 4 else None
    return size if size in SECTOR_SIZES else None


def unpack_large(vhdx, dest, least=64 << 30):
    """Copy only the blocks that a dynamic VHDX of a disk of `least` bytes or more has into the raw file `dest`. qemu-img reads the absent
    ones too, as zeros: minutes for 2 TiB. False, with nothing written, for a smaller disk and for a VHDX with a parent, a log to
    replay or a block that is neither whole nor absent: those are qemu-img's."""
    with open(vhdx, "rb") as f:
        def at(offset, n):
            f.seek(offset)
            return f.read(n)
        found = vhdx_metadata(at)
        if not found or found[0]:
            return False
        bat, item = found[1:]
        try:
            params, size, sector = (item[_guid(g)] for g in (VHDX_FILE_PARAMETERS, VHDX_DISK_SIZE, VHDX_LOGICAL_SECTOR))
        except KeyError:
            return False
        block, size, sector = int.from_bytes(params[:4], "little"), int.from_bytes(size, "little"), int.from_bytes(sector[:4], "little")
        if size < least or params[4] & 2:
            return False
        ratio, count = (sector << 23) // block, -(-size // block)
        entries = at(bat, 8 * (count + (count - 1) // ratio))
        have = []
        for i in range(count):
            e = int.from_bytes(entries[8 * (i + i // ratio):8 * (i + i // ratio) + 8], "little")
            if e & 7 == 6:
                have.append((i * block, e >> 20 << 20))
            elif e & 7 == 7:
                return False
        with open(dest, "wb") as out:
            for where, start in have:
                for piece in range(0, min(block, size - where), 1 << 20):
                    data = at(start + piece, min(1 << 20, size - where - piece))
                    if data.count(0) != len(data):
                        out.seek(where + piece)
                        out.write(data)
            out.truncate(size)
    return True


def write_sparse(chunks, dest, piece=1 << 16):
    """Write the byte chunks to the file `dest`, with a hole where a piece is all zeros."""
    zeros = bytes(piece)
    with open(dest, "wb") as f:
        for chunk in chunks:
            for i in range(0, len(chunk), piece):
                part = chunk[i:i + piece]
                if part == zeros[:len(part)]:
                    f.seek(len(part), 1)
                else:
                    f.write(part)
        f.truncate(f.tell())


def disk_bytes(stored):
    """The virtual size of the disk inside the plain store file `stored` (qemu-img info)."""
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
            except OSError as e:
                if e.errno != errno.ENXIO:   # ENXIO: no data after pos; else the file cannot be read, which is no hole
                    raise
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
    tmp.write_text(text, encoding="utf-8", errors="backslashreplace", newline="\n")   # replacing() says why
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
    otherwise: the old file is never truncated in place. An unpaired surrogate (an NTFS name may hold one) is written as
    `\\udXXX`, which inside a JSON string is its escape."""
    path = Path(path)
    part = path.with_name(path.name + ".part")
    try:
        with open(part, "w", encoding="utf-8", errors="backslashreplace", newline="\n") as f:
            yield f
        os.replace(part, path)
    finally:
        if part.exists():
            part.unlink()


# ---- hashes and times ------------------------------------------------------------------------------------------------------

def sha256_file(path):
    """The SHA-256 of a file; of a store file that is kept as .zst (kept()), that of the plain file."""
    h = hashlib.sha256()
    for chunk in kept_content(path):
        h.update(chunk)
    return h.hexdigest()


def sha256_disk(path):
    """The SHA-256 of a raw disk. Of one of a terabyte or more, that of its blocks of 64 KiB that are not all zero, each behind its
    offset: nobody waits for the zeros of a sparse file to be read, and the value does not depend on how the file is sparse."""
    size = os.path.getsize(path)
    if size < 1 << 40:
        return sha256_file(path)
    h, block, done = hashlib.sha256(), 1 << 16, -1
    with open(path, "rb") as f:
        for start, end in data_ranges(path):
            for at in range(max(start // block, done + 1) * block, end, block):
                f.seek(at)
                data = f.read(block)
                if data.count(0) != len(data):
                    h.update(b"%d:" % at + data)
                done = at // block
    return h.hexdigest()


def file_entry(path, **extra):
    """A manifest entry of a view, dump or tally file: its bare name with the size and SHA-256 of the file as it is, plus `extra`
    (`driver`, `tool`, ...). `published` is put back by keep_published."""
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


def manifest_text(manifest):
    """The manifest's text. Half of a UTF-16 pair in a path (a name on a FAT disk) has no UTF-8 form, and stays a \\u escape as in the view."""
    return re.sub("[\ud800-\udfff]", lambda m: f"\\u{ord(m[0]):04x}", json.dumps(manifest, indent=2, ensure_ascii=False)) + "\n"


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
        atomic_write_text(mp, manifest_text(m))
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


def iso_time(sec, nsec):
    """A time of a volume, `sec` (signed) seconds since 1970 plus `nsec` nanoseconds, as the views and tallies write it: ISO 8601 UTC
    with nine decimals, or `@<sec>.<nsec>` for a time outside the years 1 to 9999, which ISO 8601 has no agreed form for. The two
    numbers of that form are added also when the first is negative: `@-62135596801.500000000` is half a second before year 1."""
    try:
        t = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(seconds=sec)
    except OverflowError:
        return f"@{sec}.{nsec:09d}"
    return f"{t.year:04d}-{t.month:02d}-{t.day:02d}T{t.hour:02d}:{t.minute:02d}:{t.second:02d}.{nsec:09d}Z"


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

def case_names(build):
    """The rows of the names.tsv of the build's catalog, which translate the case names in its log and on its disks."""
    return casebook.names(CATALOG_ROOT / str((build or {}).get("catalog") or ""))


def todays_cases(build, logged, rows=None):
    """The cases that the names `logged` in the fixture's log stand for today, sorted: a removed one is none, one that became several is
    those whose image is this fixture's."""
    rows, out = case_names(build) if rows is None else rows, set()
    for old in logged:
        mine = [r for r in rows if r["old"] == old]
        new = casebook.new_names(None, old, mine)
        if len(new) > 1:
            new = [r["new"] for r in mine if r["new"] in new and r["new_image"] == build.get("fixture")]
        here = {r["new"] for r in mine if r["new_image"] in (build.get("fixture"), (build.get("fixture") or "").removesuffix("-unlocked"))}
        whole = any(not r["reason"].startswith("merged") for r in mine)
        # a broken case is only in the image named after it, and a case that was merged into another only where that one is
        out |= {x for x in new if x in here or whole and casebook.class_of(x) == "VAL"} if mine else {old}
    return sorted(out)


def aimed_cases(build, rows=None):
    """The cases a fixture's build aimed at: the union of its log entries' `cases_introduced`, by their names of today, and of `cases_added`
    (cases recorded after the build whose form the disk already holds, named as they are today; its tally must hold each), without those of
    `cases_dropped` (cases the log aims at the disk that the disk does not hold, named as they are today: the bytes stay, the case is
    left off this disk), sorted. `rows`: the names.tsv, where it is not the one of the build's catalog in CATALOG_ROOT."""
    logged, added, dropped = build_lists(build)
    return sorted((set(todays_cases(build, logged, rows) if logged else []) | added) - dropped)


def build_lists(build):
    """(the names the log's entries introduce, `cases_added`, `cases_dropped`) of a build record, each a set of strings."""
    build = build if isinstance(build, dict) else {}
    log = build.get("log") if isinstance(build.get("log"), list) else []
    logged = {c for e in log if isinstance(e, dict) for c in e.get("cases_introduced") or [] if isinstance(c, str)}
    added, dropped = ({c for c in (build.get(k) if isinstance(build.get(k), list) else []) if isinstance(c, str)} for k in ("cases_added", "cases_dropped"))
    return logged, added, dropped


def dropped_problems(build, rows=None):
    """What is wrong with a build record's `cases_dropped`: a case the log does not aim at (nothing to drop), or one that `cases_added` names too."""
    logged, added, dropped = build_lists(build)
    aimed = set(todays_cases(build, logged, rows) if logged else [])
    return [f"{c} is in cases_added and cases_dropped" if c in added else f"{c} is in cases_dropped, and the build log does not aim at it"
            for c in sorted(dropped) if c in added or c not in aimed]


def log_slug(build):
    """The slug that the fixture's log names its images with ($WORK/<slug>-img<N>.dd): the one they were built under."""
    return build.get("built_as") or build["fixture"]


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


def log_runs(build):
    return [e for e in ((build or {}).get("log") or []) if isinstance(e, dict) and e.get("kind") == "run" and isinstance(e.get("argv"), list)]


def entry_argv(entry):
    """A log entry's arguments as they ran: those of `argv_raw` from their bytes (surrogate escapes, as Python has a file name)."""
    raw = entry.get("argv_raw") or {}
    return [bytes.fromhex(raw[str(i)]).decode("utf-8", "surrogateescape") if str(i) in raw else a for i, a in enumerate(entry["argv"])]


def log_notes(build, start):
    """The texts after `start` of the log's notes that begin with it."""
    return [str(e["text"])[len(start):].strip() for e in ((build or {}).get("log") or [])
            if isinstance(e, dict) and e.get("kind") == "note" and str(e.get("text", "")).startswith(start)]


OPEN_MARK = "boot: "   # starts the note vmjob.py logs in the VM before it opens the volume (replay.recipe)


def sizes_image(entry):
    """True for the `truncate -s SIZE <image>` that starts a build at a size (prepare.py), not a source step's or another file's."""
    a = entry.get("argv") or []
    return entry.get("on") != "build-vm" and a[:2] == ["truncate", "-s"] and len(a) > 3 \
        and bool(re.search(r"(^|[/\\])[^/\\]+-img0\.[a-z0-9]+$", str(a[-1]))) and not str(a[-1]).startswith("$WORK/source/")


def log_mount(build):
    """(options, type) of the log's first mount of the volume (a later remount is a step); of a build that mounts nothing, what
    prepare.py's `mount: -t TYPE -o OPTIONS` note says; ([], None) when the log has neither."""
    argv = next((e["argv"] for e in log_runs(build) if e["argv"][:1] == ["mount"]), None)
    if argv is None:
        argv = (log_notes(build, "mount:") or [""])[-1].split()
    after = lambda flag: argv[argv.index(flag) + 1] if flag in argv[:-1] else None  # noqa: E731
    return [x for x in (after("-o") or "").split(",") if x], after("-t")


def base_note(build):
    """(the hash, the content seed) of a build on a shared base, from build.py's `base: HASH, content seed WORD` note, else None."""
    m = re.match(r"([0-9a-f]{64}), content seed ([a-z0-9-]+)", (log_notes(build, "base:") or [""])[-1] if build else "")
    return m and (m[1], m[2])


SECTOR_SIZES = (512, 4096)
SECTOR_NOTE = "sector size:"   # starts the note of a build whose disks do not have 512-byte sectors (prepare.py)
SECTOR = 512                   # the sector size of the disks of the fixture in hand, for the VM's drives, loop devices and the format's tally part
KERNEL_WORDS_NOTE = "kernel words:"   # starts the note of a build whose boots take more words on the kernel command line (prepare.py)
KERNEL_WORDS = ""              # those words, for every VM boot of the fixture in hand


def use_drives(build, stored=None):
    """Set SECTOR and KERNEL_WORDS to what a fixture's log says (the sector size: sector_size), before anything boots a VM or tallies its disks."""
    global SECTOR, KERNEL_WORDS
    said = log_notes(build, KERNEL_WORDS_NOTE)
    SECTOR, KERNEL_WORDS = sector_size(build, stored), said[-1].strip() if said else ""


def sector_size(build, stored=None):
    """The sector size of a fixture's disks: what the log's note says; else what the store file `stored` (its image) says in its
    metadata (a disk made before the note, put into a 4096-byte VHDX later); else 512."""
    said = log_notes(build, SECTOR_NOTE)
    return int(said[-1].split()[0]) if said else stored_sector_size(stored) or 512


def content_seed(build, slug):
    """The seed of a fixture's contents: the word that the designs of one base share, else the slug it was built under (`slug` for a
    build that has no log yet)."""
    note = base_note(build)
    return note[1] if note else (build or {}).get("built_as") or slug


def stored_folders(fmt, mtype, case, rows):
    """The names that a case's folders under /cases can have on a volume opened as `mtype` (None: the format's), its own first: a disk keeps
    the names of the day it was built (casebook.folders), written as the driver stores them (the plug-in's case_folder)."""
    return list(dict.fromkeys(fmt.case_folder(c, mtype or fmt.MOUNT_TYPE) for c in casebook.folders(None, case, rows)))


def case_folder(build, case, rows=None):
    """stored_folders of a case in a built fixture, for the type its log mounts; the plain names for a catalog without a plug-in. `rows`: the
    names.tsv, for a caller with many cases."""
    formats = _formats()
    build = build or {}
    rows = case_names(build) if rows is None else rows
    try:
        fmt = formats.load(build.get("catalog") or formats.fs_of(build.get("fixture") or ""))
    except formats.Fatal:
        return casebook.folders(None, case, rows)
    return stored_folders(fmt, log_mount(build)[1], case, rows)


def case_paths(build, case, rows=None):
    """The folders of a case_folder's names: /cases/<name>."""
    return [f"/cases/{n}" for n in case_folder(build, case, rows)]


def _formats():
    p = str(Path(__file__).resolve().parents[1] / "phase2")
    if p not in sys.path:
        sys.path.insert(0, p)
    import formats
    return formats


def _devices(build):
    """[(n, role, missing)] of prepare.py's `devices: <slug>-img1.dd ROLE, <slug>-img2.dd ROLE missing, ...` note."""
    parts = (log_notes(build, "devices:") or [""])[-1].split(",")
    found = [re.fullmatch(r"\S+-img([0-9]+)\.dd ([a-z][a-z0-9-]*)( missing)?", p.strip()) for p in parts]
    return [(int(m.group(1)), m.group(2), bool(m.group(3))) for m in found if m]


def device_roles(build):
    """{n: role} of a fixture's disks <slug>-img<n>, n from 1; {} for a build without the note (_devices)."""
    return {n: role for n, role, _ in _devices(build)}


def missing_devices(build):
    """The <n> of the disks that the build made and the fixture leaves out: not attached, not stored."""
    return tuple(n for n, _, missing in _devices(build) if missing)


def plain_flags(build, name):
    """The flags of the format command `name` that choose nothing (the format's PLAIN_FLAGS); () for a catalog without a plug-in."""
    formats = _formats()
    try:
        return formats.load((build or {}).get("catalog") or formats.fs_of((build or {}).get("fixture") or "")).PLAIN_FLAGS.get(name, ())
    except formats.Fatal:
        return ()


def log_configuration(build):
    """What a build log says the configuration was, in the shape config_values reads: {"size": the last `truncate -s` of the image,
    "format_argv": the format command (the host's first run after it, or in the log, that names the image and is no truncate, without
    `env` assignments, a loopdev.py prefix, the image, and the format's PLAIN_FLAGS), "mount": the options of the volume's mount
    (log_mount)}. Empty values when the log has none."""
    runs = [e for e in log_runs(build) if e.get("on") != "build-vm"]
    host = [e["argv"] for e in runs]
    start = max((n for n, e in enumerate(runs) if sizes_image(e)), default=None)
    size, image = (host[start][2], host[start][-1]) if start is not None else (None, None)
    fmt = None
    for a in host[start or 0:]:
        named = image if image is not None else next((x for x in a if isinstance(x, str) and re.search(r"-img0\.dd$", x)), None)
        if a[0] == "truncate" or named is None or not any(isinstance(x, str) and named in x for x in a):
            continue
        while a and (a[0] == "env" or "=" in a[0]):
            a = a[1:]
        if len(a) > 4 and str(a[1]).endswith("/loopdev.py"):
            a = a[a.index("--", 2) + 1:]   # python3 loopdev.py [--sector-size N] FILE --
        if re.search(r"(^|/)vm-run\.sh$", a[0]):   # the first boot, no format command before it
            break
        name = Path(a[0]).name
        drop = (*plain_flags(build, name), named)
        fmt = [name] + [x for x in a[1:] if x not in drop]
        break
    return {"size": size, "format_argv": fmt, "mount": log_mount(build)[0]}


def tool_env(fs):
    """The environment the format's dump tools run with (tools/corpus/phase2/envlib.py: the pinned packages of its environment file
    first on PATH), for a tally part."""
    p = str(Path(__file__).resolve().parents[1] / "phase2")
    if p not in sys.path:
        sys.path.insert(0, p)
    import envlib
    if envlib.FS != fs:
        envlib.use(fs)
    return envlib.tool_env()


def readme_facts(build, tally, manifest=None, plugin=None):
    """The readme's generated first paragraph (fixture.md section 6): the image size (the build log's last truncate; the manifest's
    `bytes` are the container file's, not the disk's) and what the format part's readme_facts says of the tally's volume facts."""
    size = log_configuration(build or {})["size"]
    for e in log_runs(build or {}):             # a design's step that makes the disk longer or shorter later
        if e["argv"][:2] == ["truncate", "--size"] and str(e["argv"][-1]).endswith("-img0.dd"):
            size = e["argv"][2]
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
README_REFUSED_PREFIX = "**Refused** "


def readme_refused(expect):
    """The readme's second generated paragraph, of a volume that a right reader refuses (the manifest's `expect`), else None."""
    if (expect or {}).get("open") != "refuses":
        return None
    out = [f"{README_REFUSED_PREFIX}(generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time."]
    for e in expect["cases"]:
        if e["result"] == "refuses":
            why = e.get("edit") or e.get("form") or e.get("holds")
            out.append(e["id"] + (f": {why.rstrip('.')}." if why else ".") + (f" The mistake it shows: {e['mistake'].rstrip('.')}." if "mistake" in e else ""))
            if "lenient" in e:
                out.append("That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.")
    return " ".join(out)


def readme_with_facts(text, slug, facts, refused=None):
    """The readme with its generated paragraphs (the first after the title) replaced by `facts` and `refused` (readme_refused); a readme
    without them gets them before its text, which stays as the purpose."""
    lines = (text or "").replace("\r\n", "\n").split("\n")
    body = "\n".join(lines[1:]).strip("\n") if lines and lines[0].startswith("# ") else (text or "").strip("\n")
    paras = [p for p in body.split("\n\n") if p.strip()]
    if paras and paras[0].startswith(README_FACTS_PREFIX):
        paras = paras[1:]
    if paras and paras[0].startswith(README_REFUSED_PREFIX):
        paras = paras[1:]
    return "\n\n".join([f"# {slug}", facts] + ([refused] if refused else []) + paras) + "\n"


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


# The mount option without which the driver replays the volume's log. A new format whose driver replays one (formats.py
# replayed_options) is added here: lint, tally.py rematch and compare.py tell a view after a replay by it.
NO_REPLAY = {"ext4": "noload", "xfs": "norecovery", "btrfs": "rescue=nologreplay"}


def replayed(fmt, mount):
    """Whether a view of this mount shows the volume after a replay of its log, where it has one."""
    return fmt in NO_REPLAY and mount is not None and NO_REPLAY[fmt] not in mount


def case_problems(cid, entry, image_names, image_file, lines, volume_facts, object_facts, dump_text, view_path=None, after_replay=False):
    """[(code, message)] for one case entry of a tally (fixture.md section 8): its `file` (absent: the `image` file) is one of the
    manifest's images; its `at`
    is a line of the view (`volume`: the view's volume line; `<N>`, an object no directory names, is not looked up; a path
    the view cannot list, such as a raw no-key name or an object that is no file, is an object of the facts that no view line shows
    under another path; `view_path`, the format's, gives the view's path of such an object: an LV of its segment;
    `after_replay`: the tally names the volume as it lies, and the replay may have given the object a name that volume lacks) when the file is the `image`; the proof's fields are keys of that view line or of the facts at `at`, or of the volume (its view line or
    its facts); the proof's `contains` lines are text of the dump. `lines`: the view's line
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
    if f == image_file:
        if lines is None:
            out.append(("case-view", "the view does not exist"))
        elif at == "volume":   # a container's view: its disk record
            first = lines[0] if lines else None
            line = next((first[k] for k in ("volume", "disk") if isinstance(first, dict) and isinstance(first.get(k), dict)), None)
            if line is None:
                out.append(("case-at", "the view has no volume or disk line first"))
        elif at.startswith("/"):   # `<N>`: an object no directory names, which no view shows
            line = next((o for o in lines if isinstance(o, dict) and o.get("path") == at), None)
            first = lines[0].get("volume") if lines and isinstance(lines[0], dict) else None
            # a volume the driver did not open has a view of its volume line alone (UNOPENED): no path is a line of it
            if line is None and not (isinstance(first, dict) and first.get("state") in UNOPENED and len(lines) == 1):
                # an object the view cannot list (a raw no-key name, a directory the driver fails to read) is checked against the
                # tally's facts instead: the facts name the path, and no view line shows that object under another path
                number, shown = facts_number(object_facts.get(at)), view_path(at) if view_path and at in object_facts else None
                line = next((o for o in lines if isinstance(o, dict) and o.get("path") == shown), None) if shown else None
                if at not in object_facts:
                    out.append(("case-at", f"path {at} is not a line of the view, nor an object of the tally's facts"))
                elif line is None and number is not None:
                    others = [o.get("path") for o in lines if isinstance(o, dict) and o.get("object") == number]
                    # after a replay, a name that the volume as it lies does not have is one that the log gave the object
                    if others and not (after_replay and any(p not in object_facts for p in others)):
                        out.append(("case-at", f"path {at} is not a line of the view, which shows its object {number} elsewhere"))
    proof = entry.get("proof") if isinstance(entry.get("proof"), dict) else {}
    facts = volume_facts if at == "volume" else object_facts.get(at)
    first = (lines or [None])[0] if f == image_file else None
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
