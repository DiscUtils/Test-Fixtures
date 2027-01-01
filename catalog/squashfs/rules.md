# Rules for `squashfs` records

**Version:** 4, 2026-12-30 (version 1 frozen 2026-12-18). **Record format:** version 6. **Changes:** 4, 2026-12-30: the records follow record format 6 and the renaming of SI-144 (names, class limits); no ruling changes. 3, 2026-12-18: compression scope (section 1); 39 cases and 6 invariants retired as out-of-scope. 2, 2026-12-18: squashfs-tools tree cut-off tag 4.4 in place of 3.2-r2, which writes format 3 (orchestrator correction of the tag; the user's cut-off, format 4.0, is unchanged); no migration.

The record, its vocabulary, placement and the general rulings are in `.claude/skills/_shared/record-format.md`, at the version
above. This file holds only what is specific to `squashfs`. A rule marked (user, date) is a user decision and is not reopened by a
worker, reviewer or settler.

## 0. Run facts

- Sources: `linux` `v7.3`, `squashfs-tools` `4.7.5` and `squashfs-tools-ng` `v1.3.2` under
  `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>` (older tags of the same trees for past forms, `@tag` in the pointer).
  Authority: `linux`, class `reference-implementation`. `squashfs-tools-ng:doc/format.adoc` is an independent description of the
  format: a pointer, never the authority.
- Cut-off: format 4.0 (linux v2.6.29; squashfs-tools tree cut-off tag 4.4, the first tag that writes 4.0, which arrived in commit
  7379757, there being no 4.0 to 4.3 tags; squashfs-tools-ng v0.1) (user, 2026-12-18). Formats 1.x to 3.x are out: an image with
  another major or minor version is an invariant (the kernel refuses it).
- Areas (the `area` field) and the features they own:
  volume (SB: superblock fields, flags, version, sizes, the table start fields and their order; ID: the id table; EXPORT: the
  export (lookup) table); inode (INODE: the common header, inode numbers, types basic and extended, nlink; TIME; OWNER: uid and
  gid through the id table index; SYMLINK; DEV: block and character devices; IPC: fifos and sockets); directory (DIR: headers,
  entry runs, `.`/`..` handling, empty directories; DIRIDX: the directory index of extended directories; NAME: names, lengths
  and bytes); data (FILE: regular file inodes, sizes, block lists, the block size; SPARSE: holes and zero blocks; DUP:
  duplicate files and shared blocks); packing (COMP: the compressor id and its options; META: the metadata block encoding,
  compressed and uncompressed; FRAG: fragments, the fragment table, tail ends and whole small files); xattr (XATTR: the xattr
  table, id table, prefixes, out-of-line values).
- Cross-area owners: a table's index and placement belong to the area of the table (ID and EXPORT to volume, the fragment table
  to packing, the xattr tables to xattr); compression of a block, metadata or data, belongs to packing (COMP, META), the
  structure stored in it to its own area; an inode's xattr index field to xattr; an inode's fragment and block-list fields to
  data, the fragment entry they reach to packing; the root inode reference in the superblock to volume.
- Audit wave limit: at most 4 waves in all: 3 whole-catalog waves plus 1 targeted wave on what the fix rounds touched (user,
  2026-12-18, task brief). Waves 5 to 7 were added on request after that (the session leading all
  formats; the last one 2026-12-22), so the limit is 7 waves, all run.

## 1. Scope

The default scope is conventions section 7, and the goal and its limit are at the top of the conventions.

Format-specific exceptions (from the pilot, each answered by the user):

- Cut-off format 4.0; formats 1.x to 3.x out (user, 2026-12-18).
- Vendor forks of the writers (OpenWrt and firmware mksquashfs variants with their own option layouts, backhand, go-diskfs) are
  not sources: their forms, where no pinned source documents them, are treated as corruption and go where the kernel puts them
  (an invariant when it refuses) (user, 2026-12-18).
- Compression is in scope only to show that the reader decompresses each algorithm, data and metadata: one small sample per
  compressor id, the options-block framing, and the option fields the kernel reads (xz dictionary_size, lz4 version and flags).
  Encoder settings (levels, strategies, BCJ filters, lzo algorithms), option values the kernel does not read, and the internals of
  the compressed streams are stream encoding a conforming decoder handles: out (user, 2026-12-18).

## 2. Writers

Record-format section 9. The entries are `writers` in `catalog/squashfs/sources.json`.

- Reference writers: mksquashfs and sqfstar (squashfs-tools).
- Common writers: gensquashfs, tar2sqfs and libsquashfs (squashfs-tools-ng) (user, 2026-12-18).
- Foreign creators: none.
- Reference reader: the squashfs driver (linux `fs/squashfs/`; read-only).
- Readers that are not the reference reader: unsquashfs (squashfs-tools), sqfs2tar and rdsquashfs (squashfs-tools-ng).
- Debugging tools (never writers; build methods): any binary editor (a byte write at a stream or image offset).

## 3. Checker and verdict mapping

- Checker: none. SquashFS has no checker; `expected.checker` is left out (record-format section 7).
- unsquashfs is not graded: `expected.reader` follows the kernel only. Where a trace shows unsquashfs (or another non-reference
  reader) behaves differently, the record says so in `notes`; Phase 2 also runs `unsquashfs -d <dir> <image>` on each fixture and
  keeps its result in the observation (user, 2026-12-18).
- The log: none (a read-only format, written once).
- The reader's open step and read: `mount -t squashfs -o ro,loop <image> <dir>` (the kernel driver), then read every file, link
  and xattr of the subject (`cat`, `readlink`, `getfattr -d -m -`, `stat`, `ls -la`).

## 4. Key mapping and build host

- Option keys: `<tool>:<option>` for mksquashfs, sqfstar, gensquashfs and tar2sqfs (the option as passed, for example
  `mksquashfs:-comp`, `mksquashfs:-Xbcj`), and for the readers unsquashfs, sqfs2tar and rdsquashfs (reader parameters). Rows of
  `catalog/squashfs/keys.tsv`, made by `.claude/skills/corpus-squashfs/scripts/make_keys.py` from
  `.corpus-work/squashfs/lists/recipe/`.
- Environment keys: `<tool>:env` with `NAME=value`. Kernel configuration: `kconfig:<SYMBOL>` (a reader parameter). Mount options:
  `{"mount": "<option>"}`; the key `mount` stands for every mount option.
- Standard build host (orchestrator, delegated by the user, 2026-12-18: "we just need to hit all cases eventually"): the ext4
  host: WSL Ubuntu 24.04 with mainline linux v7.3 booted in the QEMU/KVM VM (`/opt/corpus/vm/vm-run.sh`), its kernel built with
  every squashfs compressor, xattr support and the XZ BCJ decoders, `CONFIG_SQUASHFS_FILE_CACHE` and the default decompressor
  mode; squashfs-tools 4.7.5 (gzip, lzo, lz4, xz, zstd) and squashfs-tools-ng v1.3.2 (with lzma) built from source into
  `/opt/corpus`. A Kconfig choice that changes the reader's outcome (file direct, decompressor modes, a compressor compiled out)
  is a `reader_parameters` entry `kconfig:<SYMBOL>` of the case that needs it, built as a second kernel of the same tag.
- Pseudo-file definitions (mksquashfs `-p`/`-pf`), mksquashfs actions and gensquashfs file-list lines are build steps (`how`),
  not keys.

## 5. Reference kinds and compressed structures

Record-format section 5. The closed list of references a field edit may use (`catalog/squashfs/locators.tsv` names each
structure and its kind): `fixed`, `table-start`, `table-entry`, `inode-ref`, `dir-listing`, `data-block`, `xattr-ref` (defined in
the header of `.claude/skills/corpus-squashfs/scripts/make_locators.py`).

- Metadata (inode, directory, fragment, id, export, xattr tables) is stored in metadata blocks of up to 8192 bytes, each with a
  2-byte header; a structure there is addressed as a stream offset (record-format section 5).
- Edit values: little-endian integers of the field's size; byte strings as hex.

## 6. Objects and granularity

- Objects (each on-disk struct of every source's spelling belongs to exactly one):
  - `superblock`: the superblock (`squashfs_super_block`, `sqfs_super_t`), its flags and table start fields.
  - `compression options`: the compressor options block of each compressor (`*comp_opts`, `*_options*`).
  - `metadata block`: the metadata block header and the stream it carries (the `encoding` rows).
  - `inode`: the base inode header and every inode type (basic and extended file, directory, symlink, device, ipc).
  - `directory`: the directory listing (`dir_header`, `dir_entry`) and the directory index (`dir_index`).
  - `file data`: a file's block list and data block size words.
  - `fragment`: the fragment table index and entries (`fragment_entry`), fragment blocks and tail ends.
  - `id table`, `export table`: their indexes and entries.
  - `xattr`: the xattr id table (`xattr_id_table`, `xattr_id`), entries and values (`xattr_entry`, `xattr_val`).
- Granularity: one case per value class where the kernel's interpretation or the stored layout changes (record-format section 11);
  per writer only where writers produce a different stored form of the same class (a route otherwise); one case per compressor
  for the options block and the stream, the codec's internal stream format being opaque (conventions section 2).

## 7. Format-specific rulings

(none yet)

## 8. Scoped view keys

The fixture view's keys that only SquashFS has (`_shared/fixture.md` section 4), one row per key: `REGISTRY` of
`.claude/skills/corpus-squashfs/scripts/phase2.py`, which a key the observer adds goes into as well. Not yet reviewed by the user.

- **Source** is `reader` for all of them: the squashfs driver of the pinned kernel in the build VM, on a read-only mount. The driver
  gives no flags, no generation, no extents, no label, no UUID and no birth time. What the disk itself holds is in the tally
  (`facts.md`); the second oracle compares the pairs named in the Meaning column (a `pairs with` note), and type, mode, owner, link
  count, size, times, symlink target, holes, and the names and value sizes of attributes. A file's bytes are checked against the
  design, not against the tally.
- **Read-only is the only state** of a SquashFS mount, so it is no reader word of its own.
- **Kind** as in ext4's section 8: `named`, `number`, `text`, `object`.

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `squashfs:blksize` | Entry: statx stx_blksize | `number` | bytes | `reader` |
| `squashfs:blocks` | Entry: statx stx_blocks (inode.c squashfs_read_inode: a basic file's size, an extended file's size less its field sparse, 0 for every other type, plus the size field of its attribute list); pairs with the facts squashfs:file.size, file.sparse and xattr.size | `number` | 512-byte units | `reader` |
| `squashfs:handle` | Entry: what the volume's export table gives for the inode number of this entry: the inode that open_by_handle_at opens for a handle of that number (export.c squashfs_fh_to_dentry), asked on a fresh mount before any path is read. An error by its name; null in a volume without an export table | `object` | [inode number, type, size] or the errno name | `reader` |
| `squashfs:handles` | Volume: the same for every inode number from 1 to the superblock's inode count: how many were asked, how many gave an inode, the errors by name, and the numbers whose inode has another number (at most 64). Null without an export table (the driver then opens no handle) | `object` | {asked, opened, errors: {name: count}, other: [[number, inode number]]}, not_asked: N when there are more than 70000 | `reader` |
| `squashfs:mount_options` | Volume: the superblock options /proc/self/mountinfo shows for the view mount (super.c squashfs_show_options) | `named` | list of option words as the driver prints them | `reader` |
| `squashfs:rdev` | Entry: statx rdev major and minor, for a device node, null otherwise; pairs with the facts squashfs:dev.major and dev.minor | `number` | [major, minor] | `reader` |
| `squashfs:statfs_bavail` | Volume: statfs f_bavail (always 0) | `number` | blocks | `reader` |
| `squashfs:statfs_bfree` | Volume: statfs f_bfree (always 0) | `number` | blocks | `reader` |
| `squashfs:statfs_blocks` | Volume: statfs f_blocks (bytes_used in blocks, rounded up); pairs with the fact squashfs:sb.bytes_used | `number` | blocks | `reader` |
| `squashfs:statfs_bsize` | Volume: statfs f_bsize (super.c squashfs_statfs: block_size); pairs with the fact squashfs:sb.block_size | `number` | bytes | `reader` |
| `squashfs:statfs_ffree` | Volume: statfs f_ffree (always 0) | `number` | count | `reader` |
| `squashfs:statfs_files` | Volume: statfs f_files (inodes); pairs with the fact squashfs:sb.inodes | `number` | count | `reader` |
| `squashfs:statfs_flags` | Volume: statfs f_flag of the view mount | `named` | list of ST_* names, lowercase | `reader` |
| `squashfs:statfs_frsize` | Volume: statfs f_frsize | `number` | bytes | `reader` |
| `squashfs:statfs_namemax` | Volume: statfs f_namemax (SQUASHFS_NAME_LEN, 256) | `number` | bytes | `reader` |
| `squashfs:statx_attributes` | Entry: statx stx_attributes (masked by stx_attributes_mask); the driver sets none of its own | `named` | list of STATX_ATTR_* names, lowercase | `reader` |
