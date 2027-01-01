# Causes of damage in `squashfs`

One row per state that a known cause leaves; a record's `cause.key` names it, and `kind` is the letter of case-rules B. SquashFS is written once, in one run of a
writer, and never changed in place: there is no interrupted update (a) and no second copy (d). What is left is a lost block (b), a cut-off image (c) and a named
program that writes a form the format does not allow (e).

| Key | Kind | Cause | Written | Not written | Source |
|---|---|---|---|---|---|
| `image-cut` | c | A copy of the volume ends early (a cut-off image file or a short device); the tables stand behind the data, so every cut below bytes_used takes the index of the last table with it (SQUASHFS-DMG-SUPER-015) | every byte before the cut: the superblock and the data blocks there; bytes_used still counts the rest | every byte from the cut to bytes_used: the rest of the data, the fragment blocks and the inode, directory, fragment, export, id and xattr tables | any format (case-rules B c); `linux:fs/squashfs/super.c:258 bytes_used check` (bytes_used above the device size refuses the mount) |
| `nosparse-fragment-dropped` | e | gensquashfs of squashfs-tools-ng 1.3.2 with the sort file flag `nosparse` on a file whose tail is all zeros (SQUASHFS-DMG-FRAG-009) | the file's inode with its fragment index, and the fragment entry appended as start 0, size 0 | the fragment block, which is found all zero, taken as sparse and not written, and so its start and size in the entry | `squashfs-tools-ng:lib/sqfs/block_processor/backend.c:88-98` (a sparse block never sets its fragment entry) and `:196` (`sqfs_frag_table_append` with 0, 0); `squashfs-tools-ng:bin/gensquashfs/sort_by_file.c:171 nosparse` |
| `long-name-stored` | e | tar2sqfs or gensquashfs of squashfs-tools-ng 1.3.2 is given a name of more than 256 bytes (SQUASHFS-DMG-NAME-008) | the name in full, with its length less one in the entry | nothing | `squashfs-tools-ng:lib/sqfs/dir_writer.c:308 ent.size = name_len - 1` |
