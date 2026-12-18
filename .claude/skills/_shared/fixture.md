# Fixture

The product of Phase 2 (corpus-build) for any filesystem or container format. The words are in [glossary.md](glossary.md); the
schemas of the JSON sidecars are the files in `schemas/` at the top of the repository (section 2); the files to start from are in
[fixture-template/](fixture-template/).

- **Image:** one file holding one disk, volume or container.
- **Fixture:** one built scenario, named by its slug. It holds one or more images plus its sidecar files.
- **Case:** a catalog record. A fixture holds many cases; every case is held by a fixture or is on the not-covered list.

## 1. Names

**Folder:** `images/<catalog>/`, flat, one per catalog (`catalog/<catalog>/`). Every file of a fixture starts with its slug and
names its fixture inside (`fixture` in a JSON sidecar and on a view's first line, `# fixture: <slug>` as a dump's first line, the
readme's title), so files can be linked by it. The images are the exception: they live in the image store, `<store>/<catalog>/`,
never in git (`fixturelib.image_dir`; env `CORPUS_IMAGE_STORE`, default `images/` of the main checkout, shared by every worktree and
git-ignored).

**What is in git.** The manifest, readme, build log and keys are committed. The view, tally and dump sit beside them while a fixture
is built and checked, but are git-ignored: like the images, they are published zstd-compressed as release assets. A fetched
`<file>.zst` is git-ignored too.

**Published form.** Every published file is `<file>.zst` (`ext4-4k-default-img0.vhdx.zst`, `ext4-4k-default.view.jsonl.zst`) in the
zstd seekable format (facebook/zstd `contrib/seekable_format`): independent zstd frames of 4 MiB of input each, at level 8, then the
seek table in a trailing skippable frame. Plain `zstd -d` restores the file; a reader that knows the seek table reads it in place
without unpacking it. `tools/corpus/common/seekzstd.py release` writes them and `verify` checks one. The manifest's `bytes` and `sha256`
are those of the uncompressed file, so a fixture is checked the same way whichever form it was fetched in; the entry's `published`
holds the `.zst`'s own size and SHA-256 (section 3).

**Releases.** The files are assets of GitHub releases of the upstream repository `DiscUtils/Test-Fixtures`, named
`<catalog>-<N>` (`ext4-1`, `ext4-2`, ...). A release holds at most 800 assets (GitHub's cap is 1000: the headroom lets one more
file be added to every fixture of a release later). A fixture's own files (its images, views, dumps and tally) are all in one
release; a shared image (section 1) is published once, by its owner, and the sharing fixture's entry repeats the owner's
`published`. Fixtures are assigned in slug order, each release filled to 800; a published fixture never moves; a new fixture goes to
the last release with room, else a new N. An asset can be added to a release later; a file is changed by uploading the asset again
under the same name (`gh release upload --clobber`) and updating its manifest entry. A manifest holds no URL: a file's download
address is `<base>/<published.path>`, `<published.path>` being `<release>/<file>.zst` and `<base>` by default
`https://github.com/DiscUtils/Test-Fixtures/releases/download` (a folder of the same layout works as a mirror).
`tools/corpus/common/publish.py <catalog> --store DIR... --out DIR` compresses the files and writes `published` into the manifests;
with `--upload` it then creates the releases and uploads the assets, which publishes: only a person runs it, or someone with their
explicit approval. `tools/corpus/common/fetch.py <catalog>` downloads the `.zst` the manifests name, checking size and SHA-256.

**Catalog, not format.** The sidecars' `catalog` names the catalog whose cases and rules the fixture belongs to, not the format of
the image's bytes: a fixture of the vhdx catalog may hold an ext4 file system. The format of the bytes is the view's `volume.format`
(or `disk.format`).

**Slug:** `<catalog>-<configuration>-<content>`, lowercase letters, digits and hyphens, at most 40 characters, starting with the
folder's catalog name. `configuration` names the format-time options in a word or two (`4k`, `1k-bigalloc`, `dynamic-4m`);
`content` names what it holds (`kitchen`, `dirty-journal`, `sb-mmp`). A committed slug is never renamed; a fixture that changes
after it was published gets a new slug. `new-fixture.py` checks the rule and that the slug is free.

**Images:** every image in the store is a dynamic VHDX, `<slug>-img<N>.vhdx`, N from 0, whatever its size: the container holds
the disk the build made (a raw filesystem, a journal device), with 1 MiB blocks unless the build names another size, so only the
blocks that hold data take room. The manifest names each by its bare file name, with `container` `vhdx` and the size and SHA-256 of
the container file as stored; the disk inside is hashed nowhere. A build works on a sparse raw work image (`<slug>-img<N>.dd` in
its work folder, on WSL's ext4, which keeps holes) and writes the VHDX into the store as its last step (`fixturelib.store_image`:
`qemu-img convert -O vhdx -o subformat=dynamic,block_size=1M`). A tool that reads the disk takes it either from qemu (the VHDX as
the VM's drive) or unpacked sparsely into a temporary raw file (`fixturelib.unpack_image`: `qemu-img convert -O raw`), whichever is
simpler for it; the ext4 tools unpack. Images are as large as their cases need, smallest first, at any apparent size, sparse
throughout (sparse work images and copies, never a full-size write), with at most about 1 GiB of real data per fixture unless the
user accepts more for a named fixture. A raw file holds at most 16 TiB on ext4 with 4 KiB blocks: a larger disk's work folders
go on XFS.

**Roles.** The manifest gives each image its role: `image` (the one a reader opens), or for a multi-file fixture `descriptor`,
`extent`, `parent`, `log`, `journal`, or a role the format names (record-format section 2, `files`). A fixture holds exactly one
state; a second reading of that state is a second view, not a second image (section 3).

**Shared images.** A fixture may read another fixture's image instead of owning one: one fixture, one key state, one view. Its
manifest lists the image by the owner's file name (`ext4-4k-crypt-img0.vhdx`), with the size and SHA-256 the owner's manifest gives;
the fixture whose slug starts the file name owns it (`fixturelib.image_owner`), and the sharing fixture owns no image.
`new-fixture.py <catalog> <slug> --shares <owner>` starts one (only when the owner exists and the store's file hashes as its
manifest says); its build record has no build steps and a `note` naming whose image it reads. `lint-fixture.py` checks that the
owner's manifest lists the file with the same size and hash (`shared-image`); `verify-manifest.py` finds the file by name in the
store. `new-fixture.py --rebuild` of an owner names the fixtures that share its image: they are regenerated after it. The unlocked
fixtures use this (section 9).

## 2. The files

| File | Its one job | Made by |
|---|---|---|
| `<slug>.build.json` | the build record: the log of every action that made the image (the recipe), and the external tools that made it; the cases the build aims at are its steps' `cases_introduced` (section 5) | the logger, during the build |
| `<slug>-img<N>.vhdx` | the images, dynamic VHDX containers in the image store (section 1) | the build, on the origin driver |
| `<slug>.manifest.json` | the index: the files (images, views, dumps, tally) with their roles, containers, sizes and SHA-256 (the only place that holds the hashes) and where each is published; the dependency that made each view and dump; the external tools that observed (section 3) | the observe script |
| `<slug>.tally.json` | the on-disk facts the format's dump tools give (per file the volume, and per object keyed by path) and the cases the fixture holds (`at`, `count`, `file` when not the image, optional `proof`) (section 8) | `tally.py fixture` (the observe script runs it) |
| `<slug>.view.jsonl` | the logical view: only what the mounted origin driver reports after loading the image read-only (section 4) | the format's observe script |
| `<slug>.<reading>.view.jsonl` | a further reading of the same state: `replayed` (after the origin replays the log on a copy), `latest` (an older driver's image read by the latest driver on a copy) | the observe script |
| `<slug>.dump.txt` | the raw output of the origin's own debug tool (`debugfs`, `dumpe2fs`, `Get-VHD`, ...): first the line `# fixture: <slug>`, then each command as a header line | the observe script |
| `<slug>.readme.md` | the generated facts paragraph, then the hand-written purpose (section 6) | `regen-fixture.py`, and a person for the purpose |
| `<slug>.keys.json` | an unlocked fixture's keys file: the encryption keys added before its view was read (section 9) | `unlock-fixture.py`, from `fsop.crypt_keys` |

Each sidecar has one job, and no value is in two of them: an image hash only in the manifest, a value read from a dump tool only
in the tally's facts, a value the driver reports only in a view, where a case is held only in the tally, the cases a build aims at
only on its log's steps. No value in a view, dump, manifest, tally or build record is typed by an agent: each comes from a tool's
output. The only hand-written text is the readme's purpose.

**The irreplaceable record.** The build log is the one file of a fixture that cannot be made again: it records what was done, with
its times. Every other file is regenerated from the image and the log: `tools/corpus/common/regen-fixture.py <catalog> <slug>`
writes the tally, the view, the dump, the manifest, the keys file and the readme's facts (the view and the dump need the origin
driver: for ext4 in WSL as root, with the build VM) and validates them once at its end. A change to a derived file's format is
therefore applied by regenerating it; only a change to the build record's format needs a migration, and that migration is lossless
for everything a log keeps (`migrate-build-log.py`: each rewritten entry, with its placeholders put back, equals the old one).

**The schemas.** Every JSON sidecar format has a JSON Schema (draft 2020-12) in `schemas/` at the top of the repository, named
`<name>-<version>.schema.json` with `$id` `https://github.com/LordMike/DiscUtils-Test-Fixtures/schemas/<file>`:
`fixture-manifest-6`, `fixture-build-4`, `fixture-tally-5`, `fixture-view-line-3` (one line of a view), `fixture-keys-1` (an
unlocked fixture's keys file) and `fixture-observation-2` (the observe script's work file, section 7). A JSON sidecar names its
schema in its first key, `"$schema": "<relative path to the schema file>"` (from images/<catalog>/: `../../schemas/<file>`, so
editors validate offline; keep schemas/ beside images/ when sharing a set); the schema's `$id` stays its identity; a view's lines
name none (the file name says what they are). Only the current version of each schema is kept. A parser's maintainers can validate
the files and generate types from the schemas.

**Schema first.** A change to a sidecar format starts with its schema: the schema file is changed first (a new version,
`<name>-<version+1>.schema.json`, when a reader of the old form would misread the new one), then the writers, the readers, lint,
this file, the template and the tests. Derived files are then regenerated (`regen-fixture.py`); build records are migrated
(`migrate-build-log.py`).

**Validated once, at the end.** Every process that writes or edits sidecars (the build, `regen-fixture.py`, the observe script,
`tally.py fixture` and `rematch`, `new-fixture.py`, `unlock-fixture.py`, `migrate-build-log.py`) validates each file it wrote, once,
as its last step, not after each intermediate step: `fixturelib.validate_written` checks it against its schema and a manifest with
`verify-manifest.py` against the image store. A file that does not validate fails the process with a message naming it. The checks
use the `jsonschema` package; where it is not installed they are skipped, and the process says so once. `lint-fixture.py` validates
with `jsonschema` too.

**No machine details, no times.** A sidecar names no machine, user or absolute path of the machine that built it, and holds no
time, except the build log's entry `timestamp` and `ended` (the only record of how long a build took). Paths are written with the
placeholders of section 11. Tool identity and versions are kept once (the build record's and the manifest's `dependencies` with
their pins), and so is anything that changes what a reader sees (a view's mount options). A rebuild that gives the same image gives
byte-identical manifest, tally and view.

## 3. The manifest

```json
{
  "$schema": "../../schemas/fixture-manifest-6.schema.json",
  "fixture": "ext4-4k-kitchen",
  "catalog": "ext4",
  "images": [{"file": "ext4-4k-kitchen-img0.vhdx", "role": "image", "container": "vhdx", "bytes": 12582912, "sha256": "<64 hex digits>"}],
  "views": [{"file": "ext4-4k-kitchen.view.jsonl", "bytes": 48213, "sha256": "<64 hex digits>", "reading": "loaded", "driver": "linux", "mount": ["ro", "noload"]}],
  "dumps": [{"file": "ext4-4k-kitchen.dump.txt", "bytes": 91544, "sha256": "<64 hex digits>", "tool": "e2fsprogs"}],
  "tally": [{"file": "ext4-4k-kitchen.tally.json", "bytes": 30211, "sha256": "<64 hex digits>"}],
  "dependencies": [{"name": "e2fsprogs", "version": "1.47.4", "pin": "v1.47.4", "role": "dump-tool"},
                   {"name": "linux", "version": "7.3.0", "pin": "v7.3 (kernel.org tarball sha256 ...)", "role": "driver"}]
}
```

- The manifest is the index only: files and roles, sizes and hashes, where each is published, views, dumps, the tally, the external
  tools that observed. It holds no cases (the tally says what the fixture holds) and no state (the tally's facts hold the volume's state).
- `images[].container` is the stored file's format, `vhdx`; `bytes` and `sha256` are the container file's as stored.
  `images[].sha256` is the only record of an image's hash (the build log holds none); the disk inside is not hashed. Every view,
  dump and tally entry has the `bytes` and `sha256` of its file too, written when the file is (a process that rewrites the file
  updates them).
- `published`, optional on every image, view, dump and tally entry: `{"path": "ext4-2/ext4-4k-kitchen-img0.vhdx.zst", "bytes": ...,
  "sha256": ...}`, the place of the `.zst` asset below a download base (the first segment is the release, "Releases" in section 1)
  and the `.zst`'s own size and SHA-256. `publish.py` writes it; `keep_published` (fixturelib) keeps it while a rewritten file is
  unchanged, and an entry whose file changed has none until it is published again.
- `views[].reading`: `loaded` for `<slug>.view.jsonl`, otherwise the `<reading>` of its file name; `driver` the `name` of the
  dependency (role `driver`) that loaded the image, which holds its version; `mount` the options the view was read with; `keys` the
  keys file whose keys were added before the view was read (section 9), absent when none was.
- `dumps[].tool` is the `name` of the dependency (role `dump-tool`) that wrote the dump. `tally` lists the tally file as `views` and
  `dumps` list theirs.
- `dependencies` are the external tools, by name, the version they report and the pinned source; the repository's own scripts are
  not listed.
- `images[]` may name a shared image, another fixture's file (section 1, "Shared images").

**Checking a fixture set.** `tools/corpus/common/verify-manifest.py MANIFEST... [--images DIR]` is how anyone checks a fixture set:
Python 3 standard library only and no other file of the repository, so it can be copied anywhere (`zstandard` is imported only
when a `.zst` is met). Per manifest: every image, view, dump and tally it names is present (beside the manifest, else in `--images`),
as the plain file or as `<file>.zst`; its size equals `bytes` (a plain file of the wrong size is not hashed), its SHA-256 equals
`sha256` (of a `.zst`, the decompressed stream; a `.zst` also matches its `published`), and an image starts with its container's
signature (`vhdxfile`). One line per problem, a summary line, exit 0 or 1.
`lint-fixture.py` and every process's final validation call it, so there is one implementation.

## 4. The view

One JSON object per line, sorted by the raw bytes of `path`; the first line is the volume or disk record. A view holds only what
the mounted driver reports (files, contents, statfs, sysfs, mount options, FIEMAP and other ioctl results); what the format's dump
tools read is in the tally's facts (section 8), so no value is in both. A key the observer never asked for is left out (not
captured); a key it asked for and found nothing is `null` (absent). A key that does not apply to the entry's type is `null` too
(`target` on a file, `content` on a directory), so every entry line of a view has the same keys; `lint-fixture.py` reports a key
left out of some lines (`key-left-out`). `name_raw` is the one key on some lines only: it is there only for a name that is not
valid UTF-8.

**Record every value the driver reports.** A value may be hard to produce later, so a view records every value the origin driver
exposes, for every entry and for the volume, not only the ones today's cases need; the tally keeps every superblock and inode field
the dump tools show (section 8). The registry lists them all, and the raw dump file stays beside the view.

**Common keys** are unprefixed, and only for meanings every format shares:

| Key | Meaning |
|---|---|
| `path` | the path as display text |
| `name_raw` | the last component's bytes in hex, only for a name that is not valid UTF-8 (whose `path` cannot show it exactly); NTFS names are UTF-16 code units |
| `type` | `file`, `dir`, `symlink`, `chardev`, `blockdev`, `fifo`, `socket`, `other` |
| `size` | the size the reader reports, in bytes |
| `mode_octal` | the mode as an octal number in a string, file type bits included (`"0120777"`), where the format has modes |
| `owner` | `{"uid", "gid"}`, or `{"sddl"}` where the format has a security descriptor |
| `nlink`, `object` | the link count; the object id that groups hard links (inode number, MFT reference) |
| `mtime`, `atime`, `ctime`, `btime` | the usual timestamps, ISO 8601 UTC at the format's full precision (`2026-01-01T00:00:00.123456789Z`) |
| `xattrs` | `{"<name>": {"bytes", "sha256"}}` |
| `target` | the symlink target |
| `content` | `{"sha256", "holes": [[offset, length]]}`: the holes as the reader reports them (`SEEK_DATA` / `SEEK_HOLE` over `[0, size)`, in offset order), and the SHA-256 of the data ranges' bytes (below) |
| `category` | `ordinary`, `driver-created` (an object the format tool or the driver makes on its own: the root directory, `lost+found`), `system`, `orphan`, `deleted`: the closed world, so a parser declares the categories it exposes and is held to exactly those |
| `errors` | `{"<operation>": "<errno name>"}`: every call the driver refused for this object while it was observed (`getxattr:<name>`, `listxattr`, `read`, `readlink`, `readdir`, an ioctl's name, ...: ENODATA, ERANGE, EINVAL, EIO), the values that call would have given null; null when it refused nothing. The observation goes on past a refusal, and a reader is held to the same refusal |

**`content.sha256` of a file with holes.** The data ranges are the parts of `[0, size)` outside `holes`, in offset order;
`content.sha256` is the SHA-256 of their bytes concatenated, the holes neither read nor hashed (a 16 TiB sparse file observes in
seconds). A file without holes is one data range, so its `sha256` is that of its `size` bytes. A reader computes the same value by
hashing the bytes of each range it does not report as a hole; a reader that reports holes elsewhere disagrees on `holes` first.
What counts as a hole is the driver's `SEEK_HOLE` answer (on ext4 an unwritten extent is a hole, a written block of zeros is not).

**The content generator** is `tools/corpus/common/content.py`, the only source of file content. Byte `o` of a file is byte
`o mod 32` of SHA-256(`corpus-content/1` NUL seed NUL identity NUL decimal(`o div 32`)). The identity is the file's path in the
volume as display text (`/cases/EXT4-TIME-002/subject`), and the seed is the slug of the fixture that made the image (a shared
image's owner), so no file stores a seed and any reader can regenerate any byte range and compare it with `content.sha256`.
`content.py write` writes the whole size or given ranges (leaving holes); `content.py check` verifies a file outside given holes. A
build step gets it as `$CONTENT` and the seed as `$SEED`.

**Scoped keys** are everything format-specific, named `<catalog>:<name>`: `ext4:flags`, `ntfs:si_crtime` (the
`$STANDARD_INFORMATION` create time), `btrfs:` copy-on-write properties, `fat:` name specialities, `vhdx:` for containers. A scoped
value may be the raw native value (NTFS 100 ns ticks, FAT 2-second times). NTFS `$FILE_NAME` times belong to one name, so they sit on
that path's line. Each catalog's `rules.md` keeps the registry of the view's scoped keys (name, meaning, kind, value encoding,
source `reader`; rules-template section 8); `lint-fixture.py` rejects a key that is neither common nor in the registry, and a
registry without the source. The dump tools' values are the tally's facts, listed in `catalog/<catalog>/facts.md` (section 8).

**Names, not coded numbers.** In every structured fixture file (view, manifest, tally, build record) a named value is written by its
name: `"type": "file"`, not `"type": 0`; flags as a list of names (`["extents", "huge_file"]`) or as tags in the tally; enums by
their name. A reader needs no library or lookup table to parse a fixture. A raw number is used only where the value is a number (a
size, a tick count, an offset, a mode); a bit or value without a name is written `"unknown_0x0400"`. The registry marks each scoped
key `named` or `number`; `lint-fixture.py` rejects a number, or a numeric string such as `"0x80000"`, in a `named` key.

```json
{"fixture": "ext4-4k-kitchen",
 "volume": {"format": "ext4", "label": "kitchen", "uuid": "...", "bytes": 268435456, "ext4:statfs_bsize": 4096,
            "ext4:mount_options": ["ro", "noload"]}}
{"path": "/cases/EXT4-SYMLINK-004/subject", "type": "symlink", "size": 5, "mode_octal": "0120777", "owner": {"uid": 0, "gid": 0},
 "nlink": 1, "object": 14, "mtime": "2026-01-01T00:00:00.000000000Z", "atime": "2026-01-01T00:00:00.000000000Z",
 "ctime": "2026-01-01T00:00:00.000000000Z", "btime": "2026-01-01T00:00:00.000000000Z",
 "xattrs": {"trusted.big": {"bytes": 3000, "sha256": "..."}}, "target": "short", "content": null, "category": "ordinary",
 "ext4:flags": null}
```

- The first line names the fixture (`fixture`, beside `volume` or `disk`). The volume record's common keys are `format` (the
  format of the bytes, not the catalog), `label`, `uuid`, `bytes` and `sector_size`, each where the driver reports it; the rest is
  scoped. A volume value only the format's dump tool gives (ext4's filesystem state) is a fact of the tally, not a key of the view.
  `sector_size` is there only where the format or its container has one; a raw filesystem image file has none.
- **A container** is described as its virtual disk: the first line `{"fixture", "disk": {"format", "bytes", "sector_size", "parent_chain":
  ["<slug>-img1.vhdx"]}}`, then one line per range `{"range": [offset, length], "allocated": true, "sha256": "..."}` in offset
  order, at a range size the format's rules name; anything else is scoped (`vhdx:block_size`).

## 5. The build record

```json
{
  "$schema": "../../schemas/fixture-build-4.schema.json",
  "fixture": "ext4-4k-kitchen",
  "catalog": "ext4",
  "dependencies": [{"name": "e2fsprogs", "version": "1.47.4", "pin": "v1.47.4", "role": "format-tool"},
                   {"name": "linux", "version": "7.3.0", "pin": "v7.3 (kernel.org tarball sha256 ...)", "role": "driver"},
                   {"name": "qemu", "version": "8.2.2", "role": "vm"}],
  "log": [
    {"timestamp": "2026-12-20T09:40:01.000Z", "on": "linux-host", "kind": "run", "argv": ["truncate", "-s", "8M", "$WORK/ext4-4k-kitchen-img0.dd"],
     "exit": 0, "ended": "2026-12-20T09:40:01.010Z"},
    {"timestamp": "2026-12-20T09:40:01.120Z", "on": "linux-host", "kind": "run",
     "argv": ["env", "E2FSPROGS_FAKE_TIME=1767225600", "$TOOLS/e2fsprogs-1.47.4/sbin/mkfs.ext4", "-q", "-F", "-b", "4096", "-I", "256",
              "-O", "extent,64bit", "$WORK/ext4-4k-kitchen-img0.dd"], "exit": 0, "ended": "2026-12-20T09:40:01.410Z"},
    {"timestamp": "2026-12-20T09:40:02.000Z", "on": "build-vm", "kind": "run", "argv": ["mkdir", "-p", "$MOUNT/cases/EXT4-EXTENTS-003"],
     "exit": 0, "ended": "2026-12-20T09:40:02.010Z", "cases_introduced": ["EXT4-EXTENTS-003"]},
    {"timestamp": "2026-12-20T09:40:05.000Z", "on": "windows-host", "kind": "run", "shell": "powershell",
     "argv": ["New-VHD", "-Path", "$WORK/x.vhdx", "-SizeBytes", "64MB", "-Dynamic"], "exit": 0, "ended": "2026-12-20T09:40:06.000Z"},
    {"timestamp": "2026-12-20T09:40:07.000Z", "on": "windows-host", "kind": "note", "text": "Hyper-V Manager: attached the disk to the guest; formatting it there now"}
  ]
}
```

**The log is the recipe.** The log holds every command run, every manual or GUI action and every step the commands do not show
(as a note), entries from every machine merged by time; `tools/corpus/common/replay.py <slug>` rebuilds the image from its `run`
entries. There is no separate configuration: the image size is the last `truncate`, the format command the step after it, the
mount options those of the first mount (`fixturelib.log_configuration` reads them back). The log ends with the last step that
changes the image: writing the finished image into the image store as its VHDX is not a build step and is not logged. The log holds no image
hashes (the manifest does) and no checkpoints. A field edit after the build is a logged `run` like any other. A fixture that shares
another fixture's image (section 1) has an empty `log` and a `note` that says whose image it reads.

**The cases a build aims at** are the union of its log entries' `cases_introduced` (`fixturelib.aimed_cases`): a step that aims to
make a case carries its ID; an entry that aims at none has no `cases_introduced`. Lint, the tally's aimed check and the checklist
read the aimed list through that one helper. Where a case is held, how many objects hold it and its proof are only in the tally.

`dependencies` are the external tools that made the image, from their own output (`mkfs.ext4 -V`, `uname -r` in the build VM), with
their pins; no machine's own kernel or name.

**A log entry.** `timestamp` (when it started) and, for `run` and `stop`, `ended`: UTC with milliseconds, the only times in a
fixture's sidecars. `on` is the role of the machine or context that ran it, never a machine name: `linux-host` (WSL on the build
machine), `build-vm` (the QEMU/KVM build VM), `windows-host`, `hyperv-vm`, `remote`, or another lowercase role word; `shell` names
the shell when the command is not a plain process (`"shell": "powershell"` for a cmdlet). `argv` is a list, exactly as run, its
paths written with the placeholders of section 11 and a program on PATH by its bare name (`python3`, not `/usr/bin/python3`): names
with spaces, quotes or Unicode stay exact without shell quoting rules, and the log can be replayed and translated into a parser's
write calls. A `note` is free text for what the commands do not show: a GUI action, a step done by hand, or a hand-over to another
machine ("formatting the base disk on the Hyper-V guest now"); its paths use the placeholders too.

A VM's job is one host `run` (the envelope: `vm-run.sh` with its argv, exit code and times) and, merged in from the VM's own partial
record, one entry per command the job ran (`on` build-vm: argv, exit code, times, `cases_introduced`). The merged entries are the
per-case record: a case's exit codes and times are read from them, not from the envelope.

**The logger** (`tools/corpus/common/fixture-log.py`, and `fixture-log.ps1` for Windows hosts and VMs, which writes exactly the same
entries):

```sh
fixture-log.py --record images/ext4/ext4-4k-kitchen.build.json run --case EXT4-EXTENTS-003 -- mkdir -p /run/m/cases/EXT4-EXTENTS-003
fixture-log.py --record ... start --name vm --output vm.log -- vm-run.sh --disk img0.dd --gdb -- sh cut.sh  # runs across entries
fixture-log.py --record ... run -- gdb -batch -x cut-point.gdb vmlinux       # the entries that run while it is up
fixture-log.py --record ... stop --name vm        # waits for it to end; logs its exit code and when it ended (--kill ends it)
fixture-log.py --record ... note "attached the disk in Hyper-V Manager"
fixture-log.py --record ... merge vm1.build.json  # brings a VM's log in, by time
fixture-log.ps1 --record ... --on windows-host run --shell powershell -- New-VHD -Path x.vhdx -SizeBytes 64MB
```

`--case ID` tags the entry's `cases_introduced`. `--on ROLE` sets an entry's role (default `$FIXTURE_LOG_ON`, else `linux-host`, or
`windows-host` for the .ps1 and on Windows); the build VM's logger runs with `--on build-vm`. The build scripts give the logger the
placeholder values in `FIXTURE_LOG_REPO`, `FIXTURE_LOG_WORK`, `FIXTURE_LOG_MOUNT` and `FIXTURE_LOG_TOOLS`; it writes each path
prefix as its placeholder in argv and note text. Log every action that makes or changes the image. A process that stays up while
other entries run (a FUSE mount, a VM a debugger drives) is a `start` and a `stop` entry of one name; a VM booted for one job is a
`run`, since the call blocks until the job ends and nothing else runs meanwhile; `lint-fixture.py` flags one never stopped.

**The build flow** (`build-design.sh` for ext4):

1. Build through the logger: `new-fixture.py`, then the format's build script; the log is the recipe.
2. Tally the image (`tally.py fixture <slug>`) and confirm every case of the log's `cases_introduced` is held in the tally's `cases`
   with a count (`tally.py aimed <slug>`). When one is not, build again, up to three builds; then a `note` in the build record names
   what is still missing.
3. Record the view, the dump, the tally, the manifest and the readme's facts (`regen-fixture.py <catalog> <slug>`, which runs the
   format's observe script).
4. Replay the log on a fresh image (`replay.py <slug>`): the rebuild must tally the same cases as the fixture, else the build fails,
   naming the differing case IDs. This shows the log is complete.
5. Every process validates each file it wrote once, at its end (section 2); lint the fixture.

## 6. The readme

`<slug>.readme.md` has the title (the slug), then one generated paragraph of facts, then the hand-written purpose:

```markdown
# ext4-1k-bigalloc

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 16 KiB clusters, 256-byte inodes;
features bigalloc, extent, ...; a journal of 1024 blocks.

The cluster-allocation files of the 4 KiB fixture at the other cluster ratio: a partial last cluster, two extents sharing a
cluster, a hole inside a cluster and an xattr block.
```

`regen-fixture.py` writes the facts paragraph (`fixturelib.readme_facts`: the image size from the build log, the format part's
`readme_facts` from the tally's volume facts) and keeps everything after it. The purpose is a few sentences by a person: what the
fixture is for and why it exists ("the base fixture of the format tool's defaults", "the superblock MMP field, which needs an
option no other fixture sets"), nothing the facts paragraph or the manifest says.

## 7. Observation and comparison

`observe` is a small script per format (`.claude/skills/corpus-<format>/scripts/observe.*`) that runs wherever the origin driver is:
the Linux VM in WSL, a Windows host or VM, a remote machine, or by hand following its steps. `regen-fixture.py` runs it. It loads each
image read-only on a copy, writes the views and the dump, tallies the image, runs the proofs of fixtures built with them, records the
reader's and the checker's results, and writes `.corpus-work/<format>/observe/<slug>.observation.json` (a work file: it keeps where
and when it was taken):

```json
{"fixture": "ext4-4k-kitchen", "where": {"host": "build-1", "driver": "linux v7.3 (vm)", "tools": {"e2fsprogs": "1.47.4"}},
 "timestamp": "2026-12-20T10:00:00Z",
 "images": {"ext4-4k-kitchen-img0.vhdx": {"sha256_before": "...", "sha256_after": "..."}},
 "cases": {"EXT4-EXTENTS-003": {"present": true, "proof": {"subject": 0, "control": 1}, "proof_output": ["..."],
                                "reader": "reads-as-valid", "checker": "no-change"}},
 "disagreements": [],
 "dump_self_inconsistent": [{"path": "/cases/EXT4-TIME-002/subject", "fact": "mtime", "raw": "0xdb3aea00:00000000",
                             "rendered": "Sun Jul 21 06:28:16 2086", "decoded": "1950-06-15T00:00:00.000000000Z",
                             "cause": "e2fsprogs lib/ext2fs/ext2fs.h __decode_extra_sec does not sign-extend the base"}]}
```

`present` is the proof's verdict on `subject`, or for a fixture built through the log without proofs whether the tally holds the
case; `proof` holds the proof's exit codes on `subject` and `control` (`control` null when the case has none); `proof_output` the
lines it printed. A volume case has no control object, so its control is the copy after the checker's repair run when that run
changed the copy: `proof.control` is the proof's exit code there and `proof.control_from` is `checked`. The proof must fail on it,
as on any control. `reader` and `checker` are words of record-format section 7; the schema is
`schemas/fixture-observation-2.schema.json`.

- **Two runs, two copies.** The view comes from a read-only load of one copy (as-is, with log replay off), and the reader word from
  the reader run of rules.md section 3 on another copy (read-write where the rules say so). The checker word comes from the repair
  run on a third copy and the view after it. The view and the reader word are never from the same mount.
- **Packed fixtures.** One reader run and one checker run serve every case of a fixture, so a kernel warning or a checker exit
  cannot be laid on one case. The checker word per case comes from the diff of the view under `/cases/<ID>/`. A word that differs
  from Phase 1's is diagnosed on an isolated scratch fixture (corpus-build section 5), and that fixture's words go in the case's
  `isolated` entry (`{"reader", "checker", "fixture"}`), which compare then uses.
- **The second oracle.** `disagreements` lists the values both the view and the tally's facts report and on which they differ,
  object by object number (corpus-build section 4). The observe script parses no dump output itself: the format's tally part is the
  only parser, and the oracle reads its facts.
- **A dump that contradicts itself.** When the dump's rendering of a field disagrees with its own raw value (debugfs 1.47.4 prints
  the 1950 time `0xdb3aea00:00000000` as 2086), that is not a view-against-image fact: the tally part finds it, the oracle compares
  the raw value, and the case goes to `dump_self_inconsistent`, with the raw value, the rendering, the decoded value and a cause
  pointer. A proof's `contains` line in the tally may still quote the misleading rendering; the readme says so.

`compare.py` runs locally, fully scripted, for fixtures built per case with a trigger and a proof: per case the build aimed at, the
observation and the case's tally entry against the case's expectation (`expected.observed` once there is one, else `expected`). A
case passes when it is present, its proof failed on `control`, its tally entry resolves (section 8), and its words match; a refusal
to load passes when the expectation is a refusal. A case with no `proof` exit codes, or whose control passes the proof, fails. In a
packed fixture a differing word fails as `*-word-packed` until the case's `isolated` words are given. An image hash that changed while
observing, or a disagreement, fails the fixture; `dump_self_inconsistent` entries are counted and do not, but one without a cause
does. Compare checks words and that the tally entries resolve, not values: "mtime is 1950" is the view's job, read by a person at
review. `prove.py` turns a passing comparison into record updates (record-format section 10). A fixture built through the log is
observed (view, dump, reader and checker words, the oracle) and tallied; its tally's cases say where each aimed case is.

## 8. The tally

`tools/corpus/common/tally.py fixture <slug>` (in WSL for ext4) walks the image (its disk, unpacked sparsely from the store's VHDX)
with the format's own dump tools (ext4: `dumpe2fs`,
`debugfs stat`, `ex`, `ls -p`, `htree_dump`, `idump -x`, `block_dump -x`, `ea_get -x`, `logdump`, `dump_mmp`; the format part is
`tally_<catalog>.py`, the only code that turns dump output into facts) into **facts**: volume facts and one set per object in use.
It then evaluates every case rule of `catalog/<catalog>/case-rules.tsv` against them and writes `<slug>.tally.json`:

```json
{"$schema": "../../schemas/fixture-tally-5.schema.json",
 "fixture": "ext4-4k-xattr", "catalog": "ext4",
 "images": [{"file": "ext4-4k-xattr-img0.vhdx", "role": "image", "tallied": true,
             "volume": {"ext4:sb.feature.extent": true, "ext4:sb.block_size": 4096, "ext4:sb.state.clean": true, "...": "..."},
             "objects": {"/cases/EXT4-ACL-002/subject": {"ext4:inode.type": "file", "ext4:inode.flag.extents": true,
                                                         "ext4:acl.access": true, "...": "..."},
                         "<12>": {"ext4:inode.special": true}},
             "errors": []}],
 "cases": {"EXT4-ACL-002": {"at": "/cases/EXT4-ACL-002/subject", "count": 3},
           "EXT4-SB-001": {"at": "volume", "count": 1},
           "EXT4-XATTR-004": {"at": "/cases/EXT4-XATTR-004/subject", "count": 1,
                              "proof": {"contains": ["  user.big (5000)"], "fields": ["xattrs"]},
                              "variant": {"inode size and i_extra_isize": "256"}}}}
```

- `images` are the manifest's, by file name and role (sizes and hashes are the manifest's), the `image` file first. Each file whose
  role the format's tally reads (`TALLY_ROLES` in `tally_<catalog>.py`; ext4: `image` and `journal`) is walked and carries its facts;
  the others carry only their name and role, with `"tallied": false`.
- **The facts** are the only place for values read from the dump tools, each once. Every name is `<catalog>:<structure>.<field>`
  (`ext4:sb.block_size`, `ext4:inode.flag.extents`, `ext4:extent.depth`): format-specific, as a view's scoped keys are. A word-list
  field is a family of tags (`ext4:sb.feature.bigalloc`, `ext4:inode.flag.extents`). The tally keeps every superblock and inode
  field the dump shows; a fact the tally computes rather than reads (`ext4:vol.dir_counts_match`, `ext4:bg.backup_sb`) exists only
  where a case rule uses it. The vocabulary has one source, the format part's `VOCABULARY` (each name with its scope, `read` or
  `computed`, and meaning): `catalog/<catalog>/facts.md` is generated from it (`tally.py facts-md`), and `tally.py check-rules`
  fails when the file differs or a rule names an unknown fact. Objects are keyed by path (the first path of a hard-linked object;
  `<N>` for an object no directory names, N its number).
- **A case rule** (`case-rules.tsv`: id, rule, note) is alternatives joined by ` | `, each a conjunction of atoms joined by ` & `;
  an atom is `name`, `!name`, or `name<op>value` (numbers compare as numbers, text case-blind). Atoms on volume structures (the
  format part's `VOLUME_PREFIXES`; ext4: `ext4:sb.`, `ext4:jsb.`, `ext4:bg.`, `ext4:vol.`, `ext4:journal.`, `ext4:mmp.`) hold on the
  volume; all the other atoms of one conjunction must hold on one object. A rule `-` means the case is not tallied (the note says
  why).
- **A case entry** says where the fixture holds the case: `at`, `volume` or the path of the object (the one the build made for the
  case, `/cases/<ID>/subject` or under `/cases/<ID>/`, when it satisfies the rule, else the first in path order); `count`, how many
  objects satisfy the rule (1 for a volume case); `file`, only when the walked file that holds it is not the `image` file (a
  journal). Every case whose rule holds is listed, and every case the build log introduces: one whose rule holds nowhere has count 0,
  one whose rule is `-` has no count. A case with a proof (the fixtures built per case with a trigger and a proof) is at the object
  the proof looked at, and carries `proof`: the dump lines it printed (`contains`) and the keys it names (`fields`, its
  `# view-fields`: keys of the view line at `at`, of the facts there, or of the volume). `variant` is the value this fixture holds of
  each of the case's variants (record-format section 6).
- A case path is the name the driver shows: where the dump tools show a different name for the same object (an encrypted name,
  which debugfs prints as ciphertext), the loaded view's path for the same object number is used.
- **The rules only look at facts**, so a tally's cases can be recomputed from the file alone: `tally.py rematch SLUG... | --all`
  rewrites each tally's `cases` from its stored facts with the current rules, in seconds, without the image or the dump tools;
  proofs and variants are kept. `lint-fixture.py` recomputes each tally's cases the same way and reports a fixture whose stored cases
  differ (`rules-changed`: run `tally.py rematch`). When the facts themselves change (a new parser), the fixtures are regenerated.

`checklist.py` reads every fixture's tally to fill the checklist's "contained" mark (record-format section 2; a case with count 1
or more) and every build log's `cases_introduced` for its `home` column; `replay.py` compares a rebuild's tally with this one, and
`tally.py compare A B` compares two tallies' cases. `lint-fixture.py` and `compare.py` check each entry against the manifest, the
loaded view and the dump (`case-file`, `case-at`, `case-fields`, `case-contains`).

## 9. Unlocked fixtures and the keys file

A fixture whose image holds encrypted directories is observed without the keys: its view shows the driver's no-key names and null
contents and targets, and it stays that way. Its unlocked view is a fixture of its own, `<slug>-unlocked`: it shares the original's
image (section 1, "Shared images") and is observed with the original's keys loaded, so its view shows the real names, contents and
symlink targets. One fixture, one key state, one view.

- **The keys file** `<slug>.keys.json` (schema `fixture-keys-1`): `fixture`, `catalog`, `seed` (the slug the keys were derived from:
  the original's) and per key its `policy_version` (1 or 2), its `descriptor` (v1, 8 bytes hex) or `identifier` (v2, 16 bytes hex),
  the `raw` key bytes in hex, and the `directories` whose policy names it (paths as the unlocked view shows them). Only an unlocked
  fixture has one. **These are throwaway test keys made from the slug** (`fsop.crypt_keys(seed)`: sha512("crypt-key:" seed), the
  same function `fsop.py crypt-dir --seed` uses at build time), not secrets: anyone can derive them again, and they protect nothing.
- **Observe.** When the keys file exists, the format's observe script adds its keys right after each mount in the VM (ext4:
  `vmjob.py --keys`, `fsop.add_keys`, which checks that the kernel names each v2 key as the file does), and the manifest's view entry
  records it (`"keys": "<slug>.keys.json"`).
- **The other files.** The build record has no build steps: its `log` is empty and its `note` says it reads `<original>`'s image with
  the keys loaded. The tally's facts are the same image's; its case paths are the real names the unlocked view shows. The dump is the
  original's tools' output on the same image. The readme's purpose says what the view adds. `unlock-fixture.py <catalog> <original>`
  starts it; `regen-fixture.py` writes the keys file again from the original's view and tally, so the original is regenerated first.

## 10. Field names

A field name means the same thing in every file it appears in, and fields doing the same job have the same name. The names several
files share:

| Name | Meaning | In |
|---|---|---|
| `$schema` | the relative path from the file's folder to its schema file | every JSON sidecar, the observation |
| `fixture` | the slug of the fixture the file belongs to (equal to the file name's slug) | manifest, build record, tally, keys file, observation, a view's first line; `# fixture:` in a dump; `isolated.fixture` (the scratch fixture's slug) |
| `catalog` | the catalog the fixture belongs to (`catalog/<catalog>/`, `images/<catalog>/`), not the format of the bytes | manifest, build record, tally, keys file |
| `format` | the format of the image's bytes as the driver reads it | a view's `volume` or `disk` line |
| `file` | a bare file name: an image in the store, or a sidecar beside the manifest | manifest `images`, `views`, `dumps`, `tally`; tally `images`, and a case entry when it is not the `image` file |
| `role` | the part an item plays in the fixture: an image's (`image`, `journal`, ...) or a tool's (`driver`, `dump-tool`, `format-tool`, `vm`) | manifest and tally `images`; `dependencies` |
| `bytes` | the length in bytes of stored bytes: a file, a volume, an xattr value | manifest `images`, `views`, `dumps`, `tally`, `published`; view `volume`, `xattrs`; the tally's `ext4:inode.xattrs` |
| `size` | the size a driver states: an entry's st_size | view entry lines |
| `sha256` | the SHA-256 of those bytes, 64 hex digits | manifest `images`, `views`, `dumps`, `tally`, `published`; view `content`, `xattrs`, range lines |
| `published` | where a file is published: `path` (`<release>/<file>.zst`), and the `.zst`'s `bytes` and `sha256` | manifest `images`, `views`, `dumps`, `tally` |
| `count` | how many objects satisfy a case's rule | tally case entries |
| `cases` | per case ID where the fixture holds it, or what was observed | tally; observation |
| `cases_introduced` | the case IDs a build step aims to make; the union over a log is the build's aimed cases | build log entries |
| `at` | where a case is: `volume`, a path, or `<N>` | tally case entries |
| `path` | an object's path as display text | view entry lines; observation `disagreements`, `dump_self_inconsistent` |
| `object` | the object id that groups hard links (inode number, MFT reference) | view entry lines |
| `timestamp`, `ended` | when an action started, and ended (UTC) | build log entries; the observation (`timestamp`: when it was taken) |
| `driver` | the origin driver: a dependency's `name` in the manifest; with its version and route in the observation | manifest `views`; observation `where` |
| `tool` | the debug tools that wrote a dump: a dependency's `name` | manifest `dumps` |
| `reader`, `checker` | a reader or checker word of record-format section 7 | observation case entries, `isolated` |
| `reading` | which reading of the fixture's state a view is (`loaded`, `replayed`, `latest`) | manifest `views` |
| `name`, `version`, `pin` | an external tool, the version it reports, its pinned source | `dependencies` of the manifest and the build record |
| `argv` | a command and its arguments as a list, paths with the placeholders | build log entries |
| `keys` | encryption keys: the keys file a view was read with, or the keys file's entries | manifest `views`; keys file |
| `seed` | the slug a generator derived bytes from: encryption keys | keys file |
| `raw` | a value as stored, before decoding (hex for bytes) | keys file entries; observation `dump_self_inconsistent` |
| `<catalog>:<structure>.<field>` | a fact read or computed from the dump tools (`catalog/<catalog>/facts.md`) | tally `images[].volume`, `objects` |
| `<catalog>:<name>` | a format-specific value the driver reports (the registry of `rules.md`) | view lines |

## 11. Placeholders

No log entry, note or sidecar holds an absolute path of the machine that built the fixture. A path is written as one of these
placeholders followed by a relative path, and a program found on PATH by its bare name (`python3`, `mkfs.ext4` when PATH finds it):

| Placeholder | Meaning | linux-host (WSL) | build-vm | windows-host, hyperv-vm |
|---|---|---|---|---|
| `$REPO` | the repository checkout the build runs from (a worktree included): `$REPO/tools/corpus/common/fsop.py` | `/mnt/<drive>/.../DiscUtils-Test-Fixtures` or a worktree of it | the same path, read over 9p | `N:\...\DiscUtils-Test-Fixtures` |
| `$WORK` | the build's scratch folder for this fixture, where the image is made: `$WORK/ext4-1k-bigalloc-img0.dd` | `/root/corpus-build-<slug>/<slug>` | not used (the image is `/dev/vda`) | the build's folder for the fixture |
| `$MOUNT` | where the volume under build is mounted: `$MOUNT/cases/EXT4-EXTENTS-003` | a FUSE or loop mount point | `/run/m` | the drive or folder the volume is mounted at |
| `$TOOLS` | the pinned tools' install root: `$TOOLS/e2fsprogs-1.47.4/sbin/mkfs.ext4`, `$TOOLS/vm/vm-run.sh` | `/opt/corpus` | `/opt/corpus` (over 9p) | the folder the pinned tools are installed in |

- The loggers write them: the build scripts give the real prefixes in `FIXTURE_LOG_REPO`, `FIXTURE_LOG_WORK`, `FIXTURE_LOG_MOUNT` and
  `FIXTURE_LOG_TOOLS`, and `fixture-log.py` and `fixture-log.ps1` substitute them in argv and note text. `replay.py` substitutes
  them back for the machine that replays (`$WORK` is the replay's own folder).
- `lint-fixture.py` checks the build record, the manifest, the keys file and the readme: a `$NAME` that is not one of these is
  `placeholder-unknown` (the message names the set and says to add a new one to this table, glossary.md, `fixturelib.PLACEHOLDERS`
  and the loggers when a real path needs it); a string that looks like a machine path (`/mnt/`, `/root/`, `/home/`, `/opt/`,
  `/run/`, `/tmp/`, `/usr/`, a drive letter such as `C:\` or `N:/`) is `machine-path`. The tally and the views quote the image
  itself (a superblock's last mount point) and are not checked.
- A new placeholder is added only when a real path needs one, in every place named above.
