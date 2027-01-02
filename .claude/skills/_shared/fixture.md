# Fixture

What corpus-build makes, for any filesystem or container format: names, files, the store, publishing. What a case is, and its class: [case-rules.md](case-rules.md). How to build
and observe: [corpus-build](../corpus-build/SKILL.md). **The fields of the JSON sidecars stand in the schemas** (`schemas/` at the top of the repository, each field with its
meaning); this file has the rules that no schema can hold.

- **Image:** one file holding one disk, volume or container.
- **Fixture:** one built scenario, named by its slug: one or more images in exactly one state, one key state, one view, and the sidecar files.
- A broken case has a fixture of its own. Valid cases share fixtures by topic.

## 1. Names, store and publishing

**Slug.** Lowercase letters, digits and hyphens, at least three parts, at most 40 characters, starting with the catalog's name. `new-fixture.py` checks that and that it is free.
- A broken image: its case's name in lower case (`fat-grd-chain-042`).
- A shared valid image: `<fs>-val-<topic>` (`ext4-val-4k-casefold`): the options in a word or two, then what it holds.
- A committed slug is not renamed; only `rename-cases.py` does that, once per format. A published shared image that changes gets a new slug.
- When a built case changes its class, its name changes in that word: change the record and the names in the tables by hand, add a row to `names.tsv`, and build the image again under
  its new slug.

**Folder.** `images/<catalog>/`, flat. Every file of a fixture starts with its slug and names it inside. `catalog` is the catalog whose cases the fixture belongs to, not the format
of the bytes: a fixture of the vhdx catalog may hold ext4. The format of the bytes is the view's `volume.format` or `disk.format`.

**What is in git.** Manifest, readme, build log and keys file. View, tally and dump lie beside them but are git-ignored, as is every fetched `.zst`: they are release files, like
the images. Images are never in git: they lie in the image store, `<store>/<catalog>/` (`fixturelib.image_dir`; `CORPUS_IMAGE_STORE`, default `images/` of the main checkout, one
store for all worktrees).

**Images.** Each is a dynamic VHDX `<slug>-img<N>.vhdx`, N from 0, whatever its size, with 1 MiB blocks unless the build names another size: only blocks with data take room. The
manifest hashes the container file as stored; the disk inside is hashed nowhere.
- **A set about containers** (vhd, vhdx) stores each file as it is, `<slug>-img<N>.vhd` or `.vhdx` with `container` `none` and its `place` (the name that the other files expect). It is never
  attached, unpacked or converted on the way.
- **A file that names its parent only by a full path** holds a placeholder of 200 ASCII characters (`lay-out.py`, `filled`), and the manifest's `full_path` says where. The writer makes it, with
  the parent really at that path (for Windows on another drive than the child, since it writes a relative path otherwise). Child and parent have places in different folders. Another copy of the
  placeholder that a reader should not need (the parent name in a VHD's header, under its checksum) stays as it is and is not among the `offsets`. Under `form` `windows` the child lies at the
  top, since file systems inside images know no drive letters; under `native` it lies in a folder, so that a path joined to the child's folder fails. Confirm it at another real path than the
  writer's (`lay-out.py`, then the outside reader); as stored it has to be refused there.
- A build works on a sparse raw image `<slug>-img<N>.dd` in its work folder on WSL's ext4, which keeps holes. Its last step writes the VHDX into the store
  (`fixturelib.store_image`, `qemu-img convert -O vhdx -o subformat=dynamic,block_size=1M`).
- A tool reads the disk through qemu (the VHDX as a VM's drive) or from a sparse raw copy (`fixturelib.unpack_image`), whichever is simpler.
- As small as the cases allow, any apparent size, sparse throughout, never a full-size write. More than about 1 GiB of real data in a fixture needs the user's yes for that fixture.
- A raw file on ext4 with 4 KiB blocks ends at 16 TiB: the work folders of a larger disk go on XFS (`CORPUS_WORK_ROOT`).
- `role` is `image` for the one a reader opens; the other roles are those of record-format section 1, `files`.

**Shared images.** A fixture may read another fixture's image and own none (the unlocked fixtures, section 9): its manifest lists the file by the owner's name, size and hash, and
the slug that starts the file name is the owner (`fixturelib.image_owner`). `new-fixture.py <catalog> <slug> --shares <owner>` starts one, `lint-fixture.py` compares the two
manifests (`shared-image`). `new-fixture.py --rebuild` of an owner names the fixtures that share its image: regenerate them after it.

**Packed store.** The store may keep an image as `<file>.vhdx.zst` alone. `store-pack.py <catalog>` (try `--dry-run`) replaces the plain file only after it has unpacked the `.zst`
again and compared size and hash; a clean build packs its own images unless `CORPUS_PACK_STORE=0`. The manifest names and hashes the plain file all the same, so a script never
opens a store file by its path: `unpack_image`, `sha256_file` or `kept_content` of fixturelib find either form (`fixturelib.kept`).

**Published form.** `<file>.zst` in the zstd seekable format: independent frames of 4 MiB of input, level 8, then the seek table in a trailing skippable frame. Plain `zstd -d`
restores the file; a reader that knows the table reads in place. `seekzstd.py release` writes them, `verify` checks one. The manifest's `bytes` and `sha256` are always of the
uncompressed file; `published` has the place, size and hash of the `.zst`.

**Releases.** The files are assets of GitHub releases of `DiscUtils/Test-Fixtures`, named `<catalog>-<N>`.
- At most 800 assets and 200 fixtures in a release. GitHub's cap is 1000 assets, so one more file per fixture can be added later.
- Fixtures go in slug order, all own files of one in one release; a new fixture goes to the last release with room, else to a new N. A published fixture never moves.
- A shared image is published once, by its owner; the sharing manifest repeats the owner's `published`.
- A changed file is uploaded again under its name (`gh release upload --clobber`) and its manifest entry updated. An entry whose file changed has no `published` until then.
- A manifest holds no URL. The address is `<base>/<published.path>`, base `https://github.com/DiscUtils/Test-Fixtures/releases/download` or a folder of the same layout.
- An image that no outside reader confirmed is not released (corpus-build 4).
- `publish.py <catalog> --store DIR... --out DIR` compresses and writes `published`; a packed `.zst` is taken as it is. Commit the manifests, then run the same with `--upload`.
  **That publishes: only a person runs that, or someone with their explicit approval.** `fetch.py <catalog>` downloads what the manifests name and checks size and hash.

## 2. The files

| File | Its one job | Made by |
|---|---|---|
| `<slug>.build.json` | the build log: every action that made the image, the tools, the cases aimed at (section 5) | the logger, during the build |
| `<slug>-img<N>.vhdx` | the images, in the store | the build |
| `<slug>.manifest.json` | the index of files with sizes, hashes and `published`; `expect` (section 3) | `observe.py` |
| `<slug>.view.jsonl` | what the origin driver shows of the volume (section 4) | `observe.py` |
| `<slug>.tally.json` | the facts of the dump tools, and which cases the fixture holds where (section 8) | `tally.py fixture` |
| `<slug>.dump.txt` | the raw output of the origin's own debug tool: `# fixture: <slug>`, then each command as a header line that starts with `$ ` | `observe.py` |
| `<slug>.readme.md` | generated facts, then the purpose by hand (section 6) | `regen-fixture.py`, a person |
| `<slug>.keys.json` | only of an unlocked fixture: the keys its view was read with (section 9) | `unlock-fixture.py` |

- **No value is in two files.** Hashes are in the manifest; what a dump tool says is in the tally's facts, what the driver says in the view; where a case is held is in the tally,
  which cases a build aims at in its log. A new or existing field that means the same has the same name in every file.
- **No value is typed.** Each comes from a tool's output. Only the readme's purpose is written by hand.
- **The build log cannot be made again.** Every other file comes from the image and the log: `regen-fixture.py <catalog> <slug>` writes them all (view and dump need the origin
  driver: for the Linux formats WSL as root and the build VM). So a changed format of a derived file is applied by regenerating; a changed format of the build log needs a migration
  that loses nothing (`migrate-build-log.py`: each entry, with its placeholders put back, equals the old one).
- **Schema first.** A change starts with the schema: a new version when a reader of the old form would misread the new one, and only the current version is kept. Then the writers,
  readers, lint, this file, the template and the tests.
- **A sidecar names its schema** in its first key, `"$schema": "../../schemas/<file>"`, so editors work offline: keep `schemas/` beside `images/` when sharing a set. A view's lines
  name none.
- **Validated once.** Each process that writes sidecars validates each file as its last step (`fixturelib.validate_written`), not after each step. Without the `jsonschema` package
  this is skipped, and the process says so once.
- **No machine, no time.** No sidecar has a machine name, user or absolute path (section 11), or a time other than the log's `timestamp` and `ended`. What changes what a reader
  sees (tool versions, mount options) is kept once. The same image gives byte-identical manifest, tally and view.
- **Old names inside images stay.** A folder `/cases/<ID>`, a label or a content identity has the name that its case had when the image was built. `catalog/<fs>/names.tsv`
  translates, and scripts find a case's folders with `fixturelib.case_folder`, which gives a list, since merged cases have several. Never build `/cases/<ID>` yourself.

## 3. The manifest

Fields: `schemas/fixture-manifest-7.schema.json`. The manifest does not say what else the fixture holds, nor the volume's state: the tally does. A process that rewrites a file
updates its `bytes` and `sha256`. `sector_size` has to be there for 4096-byte sectors: the VHDX has 512-byte sectors either way and does not tell.

A volume held in part (a degraded RAID, a volume group short of a disk) lists the absent disks in `missing_devices`. The build makes them all and names them in its note (`devices:
<slug>-img1.dd member, <slug>-img2.dd member missing`); view and answers are of the volume opened without them, with the options (`degraded`) in `views[].mount`.

**Checking a set.** `verify-manifest.py MANIFEST... [--images DIR]` finds each named file, plain or `.zst`, beside the manifest or in DIR, and compares size, hash and container
signature, and the placeholder of a `full_path`. It needs the Python standard library and no other file of the repository, so it can be copied anywhere (`zstandard` only for a `.zst`). Lint and every final validation
call it.

**The default limit.** On a broken image a right reader ends within **10 s plus 1 s per 100 MiB of the stored image file, and within 256 MiB of memory**. Starting a machine or
mounting tools does not count. A record with `expected.limit` says otherwise. A hang or crash recorded with the limit it ran into is a result; a run that ends by itself after the
limit has missed it and is no hang (corpus-build 4).

### 3.1 `expect`: what a right reader does

The view says what is on the disk; `expect` says which of it is tested and which answer is right. A test needs manifest and view only, not the catalog.
[docs/using-the-sets.md](../../../docs/using-the-sets.md) explains the block to a user, with the comparison and complete code; `expect.judge` decides the same. `test_guide.py` runs
that code, and with `--set FOLDER [SIDECARS ...]` compares a set with itself and with wrong readings: run it when a set's blocks are written.

**Generated, never edited.** `expect.py images/<catalog>` derives the block from the records, the build log, the view, the tally and the tables of `catalog/<catalog>/`; observe
calls it for each fixture. Writing it changes no hash and no release file. What no source says is left out and listed (`--report`) for a person, who answers in
`catalog/<catalog>/expect.tsv` (`fixture case key value why`; `*`: every fixture of the case), which overrides what is derived. `apply-answers.py` turns a file of settled answers
into such rows. `--check` finds blocks that are behind their sources. A format with proofs or a table of differences from Linux has a small class in `ADAPTERS`; without one its
entries say `no-reader`.

```json
"expect": {"open": "refuses",
  "cases": [{"id": "FAT-CHK-BOOT-003", "class": "CHK", "volume": true, "edit": "boot sector, bytes 510 to 511: 00 00", "result": "refuses", "basis": "defined",
             "fails": "the volume", "still_reads": "nothing: ...", "limit": {"seconds": 10, "memory_mb": 256}, "mistake": "...", "proven": true}]}
```

**Entries**
- One for each case that the build aims at (`cases_introduced`), sorted, none for what the disk only contains. `class`, `fails`, `still_reads` and `mistake` are the record's words;
  `limit` is the record's or the default, worked out for the image. Every class but `VAL` is a broken image.
- `paths` or `volume: true`. For `error-on-access` the paths are the objects that fail, or a folder that holds them all when they are more than ten. A broken volume whose `edit`
  names listed objects has those. An empty case folder of a valid form is only its mark: the entry names the object that the tally names, or `volume`.
- One of `holds` (the tally rule), `edit` (the exact edit) and `form` (the scenario, of a case without a tally rule).
- `result` is derived from the view: a warning or a read-only mount reads as valid, a crash or hang at the open is `refuses`, at an object an error. It has to agree with the
  record's `expected.result`; `--report` lists what does not, and a valid form that Linux refuses, for a person.
- `basis` is a word of the order of truth (conventions section 5). An entry with none rests on one program alone: a gap (`gaps.tsv`) until a second source or a person decides.
- `open` is `refuses` where a right reader gives no listing: the view's state is `refused`, `hangs` or `crashes`, it has no entry line, or a strict reader refuses. `linux` is there
  only where Linux did something else.
- `boot`: a fault of a disc's boot catalog, which the listing does not show: `"volume": true, "boot": true` (a strict reader rejects the catalog) or `"boot": [1]` (these entries),
  with `error-on-access`. The rest reads whole, so it never lets a reader refuse the volume. It comes from an `expect.tsv` row with the key `boot` beside one with `result`;
  `lenient` `[]` where a lenient reader takes the entries as recorded.

**One answer; two only over a fault.** `result` is then the strict answer and `lenient` that of a reader that reads on.
- Where right programs differ over a sound object, `also` has the further answers, each a list of changes that counts whole (an error for one file, other content, no label); a reader that may refuse
  the whole disk: `may_refuse` with the reason. An answer that only the record's `lenient_answer` gives fails a right reader: it goes into expect.tsv too.
- `lenient` is a list of changes to the listing, with every value that the listing lacks; `[]` is the listing as it stands. Of a volume that Linux refuses it has every line,
  folders too; of a folder that Linux could not list, a `line` per object. A fault whose lenient listing would be thousands of lines belongs on a small disk.
- With `lenient`, each path is one object that a strict reader fails on: not the case's folder, nor a folder in place of what fails below it. The path `volume` is for the volume's
  own fields: strict is null for those that `lenient` gives.
- A broken log that cannot be replayed: where the driver tries it and refuses, the view is the refusal and `lenient` has every line. Only where the driver would not get to the
  replay is the view the volume without its log.
- An object that fails for a lenient reader too has `errors` with a value in `lenient` (`{"read": "EIO"}`; the code is free) and the fields that are certain. It has to be there and
  fail.
- **When a fault has `lenient`:** does a reader that notices the fault and reads on, with what is stored and sound, get anything certain that a strict one does not? Yes when only a
  flag, count, checksum or feature field is wrong; when an untouched copy has the data; when one of several entries, extents or records is bad and the others stand; when the
  object's other fields are certain. Otherwise there is none.
- **Certain** is what is stored and has one meaning: not what a search finds (a table by its look, a block by its checksum), not one of two fields that contradict each other where
  the format ranks neither, not a guessed type or layout, not what only the builder knows. Reading on is not repairing: it takes the format's ordinary way to the data and the
  copies kept for reading, never a mapping rebuilt from a structure kept for checking (a reverse map, bitmaps).
- **A checksum is a matter of strictness**, for every format, whatever its driver does. Lenient: what the bytes give. Strict: what has a checksum that does not match is not handed
  on. No stored checksum, or the feature is off: no fault. A bad one at the end of a log can be its normal end. With a sound second copy the one answer is that copy's.
- **An object that may be missing** (`optional`) is the only place where two lists are right, and needs a decision of the user in `docs/decisions.md`; that programs differ is not
  enough, here or for any other answer. Listed, it is compared like any other. Never for the volume, the root, one of several lines with a path, or an `absent` object.

**Names and equal bytes**
- A stored name that a path cannot hold (`/`, `.`, `..`) is given as stored, unless the format's own source rejects it.
- An entry whose name cannot be known: strict, the folder fails; lenient, the object is there and its name is not compared. Sound name and number, another field wrong: lenient
  lists it. Damaged number: lenient leaves it out, and what stands behind it only where its place is stored.
- The same name twice: strict, the folder fails; lenient, both; unless the format gives repeats a meaning. `nth` says which of the lines with one path a change is about.
- The same bytes have the same answer, whether a writer or an edit put them there.
- A fault in a folder's attributes is `{"listxattr": "EIO"}`, never `read`, which says that the folder cannot be listed.

**Only the damaged part has to fail.** A fault reported for more, a folder above or the volume, is accepted when every entry of the disk is a fault, and wrong as soon as one is
`reads-as-valid`. It never excuses listing an object that is not there.

**Where Linux is wrong** the view stays as observed, and rows of `expect.tsv` correct it in `right` (a `field` with its `value`, `absent`, `optional`, or a `line` that Linux leaves
out). A volume that Linux wrongly refuses is `unlisted`: only the lines in `right` are compared. A correction from a `*` row holds only on the disks made for the case; two
corrections of one field must agree; a value corrected to null has to be null or missing. An entry with a correction is not `proven` until a wrong reader was compared with the
corrected listing.

**What nothing defines is not compared.** `not_compared` first has the fields that say something about the running Linux or that the format does not store, from
`catalog/<catalog>/not-compared.tsv` (`field where why`, and `when`, `<volume key>=<value>|<value>`, to limit a row), then the rows of the cases, on every disk that contains the
case. `right` and `lenient` win over it. The field `name`: any name in its folder; with `below`, the same tree under any names (encrypted names). Never `errors`, never everything
below `/`, and no place for a value that is hard to decide. A case about a field of `not-compared.tsv` has the value in `right`, also where the listing shows the same.

**`proven`** follows corpus-build: a reader with the mistake was run and gave other data, or was too strict. Else `unproven` has the reason (words in the schema); `refuses`: the mistake is only a refusal or something left out, and nothing has to be proven. An entry whose
`lenient` is what the wrong reader shows is `choice`: no test can tell them apart. One with `lenient` whose wrong reader was compared with an error only stays unproven until a
`proven` row says that it was compared with the lenient answer too. Null in the listing is not compared: where the mistake is a value that the disk does not have (a label, a time, an
attribute), `right` has the field with null (for `xattrs` null or `{}`, as the set's own right reader says it), and without it the entry is `not-in-view`.

**A disk that is built again needs its answers read again.** Linux gives the view anew; the lines and times in `expect.tsv` come from the disk before. lint-fixture's
`expect-stale` finds times from before the build. A catalog with a strict reader has `answers-of.tsv`, the image from which that reader last gave the right answers; `expect-stale`
compares it with the manifest.

**The original system's own answer has to pass.** `system-view.py <catalog>`, from the root of the set's checkout, judges what the system said of each disk (names, sizes, times,
content, attributes, volume, space) by the answers of the manifest. A line that it prints is a mistake in our answer, a second right answer (`also`, `may_refuse`, `lenient`), or a
mere convention (`not_compared`). Where the case calls a mistake what the system does, the case is wrong. What stands all the same, such as an answer that comes from how the
system was asked, is in the catalog's `system-view-ok.tsv` with its reason. The observations are in `system-view.jsonl`, each with the hashes of the images it read, and are
replaced when a disk is built again. Half of a surrogate pair in a name or label is written U+FFFD in an answer.

For the sets whose view is what Linux returned, run `linux-answer.py <catalog>` after a change to an answer or a new disk. A place where Linux' own answer fails needs its reason in
the `why` of a row of `expect.tsv`; one without a reason is a mistake.

`expect.py --check --one-answer` fails on a case with more than one strict and one lenient answer, a lenient one without exact values, or a fixture whose listing is not found.
Every set passes it.

**Asked against shown.** Run `written.py <catalog>` for each new fixture: it follows the build log and compares each value that a command gave with the view. Explain `differs`
before the fixture is done, look at `unfollowed` yourself, and leave `named` and `unasked` to the defining source. `edited`: the disk was changed after it was written.

## 4. The view

What a correct reader shows of the volume, its log replayed where it has one. One JSON object per line; the first is the volume or disk record, the others are sorted by the raw
bytes of `path`. Keys and values: `schemas/fixture-view-line-3.schema.json`.

- **`space`** of the volume record has the space of the whole volume in bytes, and the system that gave it (`tools/corpus/common/space.py`, written by `observe.py`; Windows' numbers are put in with
  `space.py FOLDER --windows FILE --write`). What a reader has to give: `docs/using-the-sets.md`.
- **Only what the mounted driver reports** (files, contents, statfs, sysfs, mount options, FIEMAP and other ioctls), and **all of it**, not only what today's cases need: a value
  may be hard to get later. Values of the dump tools are the tally's.
- **Left out or null.** A key that the observer never asked for is left out. Asked and found nothing, or not fitting the entry's type, is `null`. So all entry lines have the same
  keys (lint: `key-left-out`), but for `name_raw`, `target_raw`, `entry_type` and `content_prefix`. A view after a replay also leaves out the times that the replay itself set: the
  clock of that run.
- **A refused call is a result** a reader must reproduce: it goes to `errors`, and the observation goes on.
- **Text that is not valid UTF-8** is display text under its key and hex under the key with `_raw`, only then. Compare the `_raw` where there is one. A plug-in gets both with
  `vm.text_raw(bytes)`.
- **A time outside the years 1 to 9999** is `@<seconds>.<nanoseconds>`: seconds since 1970 **plus** nanoseconds, also when negative: `@-62135596801.500000000` is half a second
  before year 1, not the decimal number. The years 1 to 9999 are -62135596800 to 253402300799. Always use `fixturelib.iso_time`.
- **`category`** is a closed world: `ordinary`, `driver-created` (the root, `lost+found`), `system`, `orphan`, `deleted`. A parser declares which it exposes and is held to exactly
  those.
- **Scoped keys** `<catalog>:<name>` are everything format-specific, native raw values too (NTFS 100 ns ticks). NTFS `$FILE_NAME` times belong to one name, so they sit on that
  path's line. The registry is in the format's `rules.md`; lint rejects a key that is neither common nor there.
- **Names, not coded numbers,** in every sidecar: `"type": "file"`, flags as a list of names. A number only where the value is one; an unnamed bit is `"unknown_0x0400"`. Lint
  rejects a number, or a numeric string, in a key that the registry marks `named`.
- **A label that the driver refuses** is null, with the errno name under `<catalog>:label_error`. What only the dump tool gives (ext4's state) is a fact of the tally.
- **Boot lines** of a disc are no part of the listing: corrections and comparisons pass over them.
- **A container** is its virtual disk: a `disk` line, then one line per range, at a size that the format's rules name.

**Content of a file with holes.** The holes are the driver's `SEEK_HOLE` answer (on ext4 an unwritten extent is one, a written block of zeros is not). `content.sha256` is over the
other ranges only, so a 16 TiB sparse file observes in seconds; a reader that sees holes elsewhere disagrees on `holes` first. A preallocated range is read all the same, up to 2^28
bytes of a file: a refusal there is the file's `read` error, and bytes other than zeros are data, not a hole.

**A refused file.** Its `content` is null, and it is read from offset 0 to the first error, to an undefined range or to 2^28 bytes: `content_prefix`. "A prefix, then an error" and
"nothing" differ there; `bytes` equal to `size` says that only the seek was refused. It is recorded, never compared: how much a reader hands out before its error is its own.

**The content generator** is `tools/corpus/common/content.py`, the only source of file content, so any reader can make any byte range again.
- **Stream 1** (ext4, and wherever no stream is named): byte `o` is byte `o mod 32` of SHA-256(`corpus-content/1` NUL seed NUL identity NUL decimal(`o div 32`)). It does not
  compress.
- **Stream 2** (new builds of the other formats): byte `o` is byte `o mod 64` of line `k = o div 64`. The line is `k*64` as 16 lowercase hex digits, a space, the first 8 hex digits
  of SHA-256(seed NUL identity NUL decimal(`k div 8`)), a space and the identity in UTF-8, cut or padded with spaces to 63 bytes, then a line feed. It compresses about 19 times,
  and a shifted or swapped block, the parity of a stripe and another version of the file all differ from it.
- Offset 0 is the first byte of the file, or of the logical volume as its user sees it.
- **Identity:** the path in the volume as display text, used once in an image. A version written over the first, or after a snapshot, has its own (`/vg/lv#2`).
- **Seed:** the slug under which the image was built: `built_as` of the build log where there is one, else the owner's slug; on a shared base the word of the log's note `base:
  <key>, content seed <word>: ...`. Always ask `fixturelib.content_seed`. A build step has it as `$SEED` and the generator as `$CONTENT`.

**`content.ranges`** says what every byte of a file or logical volume is (`content`, `zero`, `other`, `undefined`), without a gap, where the log has the note `content stream N`;
ext4 has none. In a design's `"content"` ranges, `seed` and `stream` default to the design's. `observe.py` works the ranges out of the log and compares every byte in the view's
boot, and that a read at the size gives nothing; a file that differs gets none, and the build is NOT CLEAN. After a replay they are the ranges of the replayed file. What lies
behind the end in the last block is no content. Avoid `undefined`: write or zero the range. `content.py check FILE --view VIEW --path PATH` compares what another reader returned.

## 5. The build log

Fields: `schemas/fixture-build-5.schema.json`. **The log is the recipe:** every command, every action by hand and every step that commands do not show, of all machines, merged by
time. `replay.py <slug>` rebuilds the image from it, and the rebuild must tally the same cases; that shows the log is complete. The steps of a build are in corpus-build.

- **`built_as`** is the slug that the image was built under, when the fixture has another name now. The log's lines keep the old slug and the old case names; `built_as` also seeds
  the contents.
- There is no separate configuration. The size is the last `truncate -s`, the format command the first host step after it that names the image, the options those of the first mount
  (`fixturelib.log_configuration`). Notes hold what no command shows: `devices: <slug>-img1.dd log, ...` and `mount: -t TYPE -o OPTIONS` of a volume that its build never mounted.
- A source tree is made in `$WORK/source`, before the image. The log ends with the last step that changes the image; writing the VHDX is not logged. A field edit is a `run` like
  any other.
- **The cases a build aims at** are the union of its entries' `cases_introduced` (`fixturelib.aimed_cases`). It is a tag, never a location.
- `on` is a role, never a machine: `linux-host` (WSL), `build-vm`, `windows-host`, `hyperv-vm`, `remote`, or another lowercase word.
- `argv` is a list, exactly as run, so odd names need no quoting rules and the log can be turned into a parser's write calls. Whoever runs an entry again takes
  `fixturelib.entry_argv`, which puts bytes that are not UTF-8 back (`argv_raw`).
- A VM's job is one host `run` (`vm-run.sh`), and the VM's own entries are merged in. A case's exit codes and times are read from those, not from the envelope.
- `design` is the hash of what of the design decided the image; `finished.py --stale` compares it with the design of now.

**The logger** is `fixture-log.py`, and `fixture-log.ps1` on Windows hosts and VMs, with the same entries. Log every action that makes or changes the image.

```sh
fixture-log.py --record images/ext4/<slug>.build.json run --case <ID> -- mkdir -p /run/m/cases/<ID>
fixture-log.py --record ... start --name vm --output vm.log -- vm-run.sh --disk img0.dd --gdb -- sh cut.sh   # stays up while other entries run
fixture-log.py --record ... stop --name vm           # waits for it to end; --kill ends it
fixture-log.py --record ... note "attached the disk in Hyper-V Manager"
fixture-log.py --record ... merge vm1.build.json     # brings a VM's log in, by time
fixture-log.ps1 --record ... --on windows-host run --shell powershell -- New-VHD -Path x.vhdx -SizeBytes 64MB
```

A process that stays up (a FUSE mount, a VM that a debugger drives) is a `start` and a `stop`; lint flags one never stopped. A VM booted for one job is a `run`.

**A shared base** (`"seed"` in the design): the log lists the base's entries as its own, with their own times, then the `base:` note, then the design's steps. `replay.py` rebuilds
each base once.

**Builds that start from a finished disk** (`tools/corpus/phase2/fromstore.py`; `build-design.sh` takes both):
- **Closed build:** an image that a closed writer (a Windows machine) made once. The design has no format and no steps: `{"slug", "cases": [IDs], "configuration": {}, "closed":
  {"writer", "build": "<release and build number>", "job": "<repo path of the job file>", "log": "<path of the job's own log>", "image": "<path of the raw image>"}}`, plus `shows`.
  The record keeps the job's text and the hashes (`kind` `closed`). It is never built again: `replay.py` checks the stored disk against the hash and says so; `finished.py --stale`
  compares the job file.
- **On a stored base:** `"base_fixture": "<slug>"` and host steps only (`poke.py`, the format's edit tools). The build starts from that fixture's stored images, checked against its
  manifest, so observe the base first; it takes the base's content seed, mount and disk notes and `dependencies`. `replay.py` starts from the same images.

`build-design.sh --no-observe` builds, tallies and replays, for an observation that runs elsewhere later (`regen-fixture.py`). Such a fixture has no manifest and is not finished.

## 6. The readme

`<slug>.readme.md`: the title (the slug), a generated paragraph `**Facts**` (size from the log, the rest from the tally), for a volume that a right reader refuses a second one,
`**Refused**` (from `expect`: that refusing is right, what is wrong, the mistake, what a lenient reader does), then the purpose. `regen-fixture.py` writes the paragraphs and keeps
what follows (`--readme-only`: no VM).

The purpose is a few sentences by a person: what the fixture is for and why it exists ("the superblock MMP field, which needs an option no other fixture sets"). It repeats nothing
that the paragraphs or the manifest say.

## 7. Observation and comparison

`tools/corpus/phase2/observe.py` with the format's plug-in, for a driver in the build VM; a format whose driver runs elsewhere has its own `scripts/observe.py` in its skill. It
writes view, dump, tally and manifest, and the work file `.corpus-work/<fs>/observe/<slug>.observation.json` (`schemas/fixture-observation-2.schema.json`), which keeps where and
when it was taken. How to run it, its limits and the design keys that steer it: corpus-build.

- **`readers.tsv` comes from the observations** (`readers-table.py`): the reader run, the checker run and the plug-in's `other_readers`. An observation is a source, so keep it
  until the table is written.
- **Copies of their own.** View, reader run and checker run never share a mount. The volume is loaded first as it lies, without replay; where it has a log, the view is of a fresh
  copy that the driver recovers, and the first stays internal, for the tally's names and the second oracle.
- **One run for many cases.** When a reader word of a packed fixture is not `reads-as-valid`, or the kernel log has a problem line, each case is read again in a boot of its own,
  and those words count. A checker's exit cannot be laid on one case: its word per case comes from the difference of the view in the case's folders before and after the repair.
  Where that does not settle it, an isolated scratch fixture (never committed) gives the words.
- **What a repair lost** is found by comparing with the view before it; for what the reader refused before it, with the undamaged volume (`undamaged.py`), and `repair_reference`
  says with what. Lacking or different is `fix-discards-data`, whether the edit or the repair lost it. No loss: a value that the edit changed and the checker left; counts and
  states that a repair may change by nature (`VOLUME_RECOUNTED`); a value where there was none. A new name in a folder that was refused before is a loss, for it may be the rest of
  a lost one, unless the dump of the damaged image lists it. A changed label, UUID or other volume value is a loss for every case. Nothing to compare with is `unobserved`, and gives no row in `readers.tsv`;
  `report-only` and `abort` stay the word whatever was written.
- **The second oracle.** Every value that both the view and the tally's facts report is compared, object by object number; a difference is a `disagreement` to investigate, never
  settled by picking one. Only the format's tally part parses dump output.
- **A dump that contradicts itself** (debugfs 1.47.4 prints the 1950 time `0xdb3aea00:00000000` as 2086): the raw value is compared, and the case goes to `dump_self_inconsistent`
  with its cause.
- **A reference reader that is not Linux** is the plug-in's `REFERENCE_READER`; its differences are in `catalog/<fs>/reader-differs.tsv`, else `linux-differs.tsv`.

`compare.py` checks an observation by script. A case passes when it is present, its tally entry resolves (section 8) and the reader's word fits `expected.result`; a refusal, hang
or crash passes where the record expects it. Checker words are evidence for `readers.tsv` and fail nothing. An image whose hash changed while observing, a disagreement, or a
self-contradiction of the dump without a cause fails the fixture. A result that disagrees goes back to the record (step 5). It compares words, not values: whether "mtime is 1950"
is right is for `written.py` and a person at review.

## 8. The tally

`tally.py fixture <slug>` (in WSL) walks the disk with the format's own dump tools and turns their output into **facts**, then evaluates every tally rule against them. Fields:
`schemas/fixture-tally-5.schema.json`. The format part, `tally_<catalog>.py`, is the only code that reads dump output.

- **Facts** are named `<catalog>:<structure>.<field>` (`ext4:sb.block_size`, `ext4:inode.flag.extents`); word lists are families of tags. The tally keeps every superblock and inode
  field that the dump shows; a computed fact exists only where a rule uses it. `VOCABULARY` in the format part is the one source: `tally.py facts-md` writes
  `catalog/<catalog>/facts.md` from it, and `check-rules` fails when the file differs or a rule names an unknown fact.
- **Objects** are keyed by path: the first path of a hard-linked one, `<N>` for one that no folder names or whose printed name another has. Two objects with one path stop the
  tally: the format part gives each its own.
- **Which files are walked:** those whose role is in the format part's `TALLY_ROLES`; the others have only name and role.
- **Tally rules** are `catalog/<catalog>/tally-rules.tsv` (`id rule note`): alternatives joined by ` | `, each a conjunction joined by ` & ` of `name`, `!name` or `name<op>value`
  (`~`: a list with that entry). Atoms on volume structures (`VOLUME_PREFIXES`) hold on the volume, all others of one conjunction on **one** object. `-`: not tallied, the note says
  why. The note is free text, and `partial: <what the facts do not show>` when the rule holds on more than the form; `rule-check.py` asks for one beside an OR.
- **What a person accepts** of the checks' findings is in `rule-ok.tsv` (`check id reason`), one line per case and check, never without a reason.
- **A case entry** has `at` (`volume`, or the object made for the case when it satisfies the rule, else the first in path order) and `count`. Every case whose rule holds is listed,
  and every one the log introduces: `count` 0 when its rule holds nowhere, none when the rule is `-`. Older ext4 fixtures were built per case with a proof script; their entries
  carry its lines in `proof`.
- **A path is the name that the driver shows.** Where the dump tools print another (an encrypted name), observe takes it from the view of the volume as it lies, by object number.
  After a replay the view may show another object under a number, so `rematch` and lint then keep the stored `at`.
- **Rules only look at facts:** after a change of rules `tally.py rematch SLUG... | --all --fs <catalog>` rewrites each tally's cases in seconds, without images; lint reports the
  ones left behind (`rules-changed`). Changed facts (a new parser) need regenerating.

`checklist.py` writes `checklist.tsv` from the tallies and logs: per case its tally rule, `home` (the image whose log aims at it), the images that contain it (count 1 or more), and
whether the parser reads it and writes it back; `tally.py compare A B` compares two tallies' cases. Lint and `compare.py` check each entry
against the manifest, the view and the dump (`case-file`, `case-at`, `case-fields`, `case-contains`).

## 9. Unlocked fixtures and the keys file

A fixture with encrypted folders is observed without keys and stays so: no-key names, null contents and targets. Its unlocked view is a fixture of its own, `<slug>-unlocked`, which
shares the image and is observed with the keys loaded. `unlock-fixture.py <catalog> <original>` starts it; `regen-fixture.py` writes the rest, the original first, since the keys
file comes from the original's view and tally.

- **The keys are throwaway test keys made from the slug the image was built under** (`fsop.crypt_keys(seed)`: sha512("crypt-key:" seed); the build uses the same function), no
  secrets: anyone can derive them, and they protect nothing. A folder whose logged `crypt-dir` step ran with another seed word has that word's key. A word that starts with
  `withheld-` gets no entry: that folder stays locked.
- **Observe** adds the keys right after each mount in the VM (`vmjob.py --keys`) and checks that the kernel names each v2 key as the file does. The manifest's view entry names the
  file.
- The build log is empty, its `note` says whose image it reads. The facts are the original's, the case paths the real names. The readme says what the view adds.

## 11. Placeholders

No log entry, note or sidecar has an absolute path of the machine that built it. A path is one of these and a relative path; a program on PATH is its bare name (`python3`).

| Placeholder | Meaning | linux-host (WSL) | build-vm | windows-host, hyperv-vm |
|---|---|---|---|---|
| `$REPO` | the checkout the build runs from, a worktree too | its `/mnt/<drive>/...` path | the same path, over 9p | its drive path |
| `$WORK` | the build's scratch folder of the fixture: `$WORK/<slug>-img0.dd` | `/root/corpus-build-<slug>/<slug>` | not used (the image is `/dev/vda`) | the build's folder |
| `$MOUNT` | where the volume under build is mounted | a FUSE or loop mount point | `/run/m` | its drive or folder |
| `$TOOLS` | the pinned tools: `$TOOLS/e2fsprogs-1.47.4/sbin/mkfs.ext4` | `/opt/corpus` | `/opt/corpus`, over 9p | their install folder |

- The build scripts give the loggers the real prefixes (`FIXTURE_LOG_REPO`, `_WORK`, `_MOUNT`, `_TOOLS`), and `replay.py` puts back those of the machine that replays.
- Lint checks build log, manifest, keys file and readme: `placeholder-unknown`, and `machine-path` for what looks like one (`/mnt/`, `/root/`, `/home/`, `/opt/`, `/run/`, `/tmp/`,
  `/usr/`, a drive letter). Tally and view quote the image itself (a last mount point) and are not checked.
- A new placeholder only when a real path needs one: here, `fixturelib.PLACEHOLDERS` and both loggers.
