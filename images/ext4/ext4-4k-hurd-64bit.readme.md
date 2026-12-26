# ext4-4k-hurd-64bit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features dir_index, ea_inode, ext_attr, large_file, resize_inode, sparse_super; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-SB-065: ext4:sb.filesystem_os_type=Hurd & ext4:sb.feature.64bit | ext4:sb.filesystem_os_type=Hurd & ext4:sb.feature.ea_inode. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A Hurd volume (creator OS 1, 128-byte inodes) that gained the ea_inode feature through tune2fs, a feature the Hurd compatibility cannot support. The 64bit variant is not here: the kernel refuses to mount a Hurd volume with 64bit, and the build needs a mount on its first boot.
