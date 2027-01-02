"""ReiserFS plug-in for the shared corpus tools in tools/corpus/common/. Names that they look up: TREES, SAMPLE_FILE, INCLUDE_ROOTS, CORE_WRITERS, VOLUME_KINDS, BLOCK_IO, WRITER_COMMAND.
The driver was in Linux from v2.4.1 to v6.12; the one of 3.5 was a patch to v2.2."""
TREES = {
    'linux': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v2.6.12', 'prefix': '', 'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*', '*-tree', '*-dontuse']},
    'reiserfsprogs': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v3.6.19', 'prefix': 'reiserfsprogs-', 'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*']},
}
SAMPLE_FILE = r"\.(?:img|image|raw|dd|reiserfs)(?:\.(?:gz|bz2|xz|zst))?$"
INCLUDE_ROOTS = {'linux': ['include/', 'include/uapi/', 'fs/reiserfs/'], 'reiserfsprogs': ['', 'include/']}
CORE_WRITERS = ("linux reiserfs driver", "mkreiserfs", "reiserfsck", "reiserfstune")
VOLUME_KINDS = ("volume", "filesystem", "superblock", "log", "journal", "tree root")
BLOCK_IO = r"sb_bread|sb_getblk|journal_bread|ll_rw_block|submit_bh|bread|getblk|bwrite|pread|pwrite"
WRITER_COMMAND = r'\b(?:mkreiserfs|mkfs\.reiserfs|reiserfsck|reiserfstune|debugreiserfs|resize_reiserfs)\b(?:[ \t]+\S+)*?[ \t]+-{1,2}[A-Za-z]'
