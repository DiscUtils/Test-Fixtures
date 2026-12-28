"""Btrfs plug-in for the shared corpus tools in tools/corpus/common/ (installed as .claude/skills/corpus-btrfs/scripts/plugin.py).

Names looked up by the common tools: TREES, BLOCK_IO, derived_names, WRITER_COMMAND, LIBRARY_API, SAMPLE_FILE, INCLUDE_ROOTS,
CORE_WRITERS, VOLUME_KINDS (see the ext4 plug-in for who uses which).
Tag notes: linux release tags are vN.M and vN.M.K (-rc, -tree and -dontuse tags excluded); the first release with fs/btrfs is
v2.6.29 (v2.6.28 has none); the catalog starts at v2.6.31 (rules.md section 0). btrfs-progs release tags are vN.N and vN.N.N (oldest v0.2, 2007; -rc tags excluded).
"""
import re

TREES = {
    'linux': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v2.6.31', 'prefix': '',
              'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*', '*-tree', '*-dontuse']},
    'btrfs-progs': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v0.19', 'prefix': 'btrfs-progs-',
                    'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*']},
}

SAMPLE_FILE = r"\.(?:img|image|raw|dd|btrfs|btrfs-image)(?:\.(?:gz|bz2|xz|zst))?$"

INCLUDE_ROOTS = {'linux': ['include/', 'include/uapi/', 'arch/x86/include/', 'arch/x86/include/uapi/', 'fs/btrfs/'],
                 'btrfs-progs': ['', 'include/']}

CORE_WRITERS = ("btrfs driver", "linux", "btrfs-progs", "mkfs.btrfs", "btrfs check", "btrfstune", "btrfs-convert", "btrfs")

VOLUME_KINDS = ("volume", "filesystem", "superblock", "chunk", "device", "tree root", "log", "block group")

BLOCK_IO = (r"read_tree_block|btrfs_read_extent_buffer|read_extent_buffer_pages|btrfs_read_dev_super|btrfs_read_disk_super|"
            r"btrfs_read_dev_one_super|read_cache_page_gfp|btrfs_submit_bbio|submit_bbio|submit_bio|bio_add_folio|"
            r"read_data_from_disk|write_data_to_disk|read_whole_eb|btrfs_pread|btrfs_pwrite|pread|pread64|pwrite")

WRITER_COMMAND = (r'\b(?:mkfs\.btrfs|btrfstune|btrfs-convert|btrfs-image|btrfs-select-super|btrfs-corrupt-block|btrfs)\b'
                  r'(?:[ \t]+(?:\$\{?\w+\}?|"[^"\n]*"|[a-z][\w-]*|\S+=\S+))*[ \t]+-{1,2}[A-Za-z]')

LIBRARY_API = r'\bbtrfs_[a-z]\w*\s*\('


def derived_names(item, group):
    """prose spellings of an anchor item: feature name of BTRFS_FEATURE_* macros, a struct field without its prefix"""
    out = set()
    m = re.match(r'^BTRFS_(?:FEATURE_(?:COMPAT_RO|COMPAT|INCOMPAT)|INODE|BLOCK_GROUP|SUPER_FLAG|HEADER_FLAG|FILE_EXTENT|'
                 r'CSUM_TYPE|COMPRESS|FT|FS)_(\w+)$', item)
    if m:
        out.add(m.group(1).lower())
    m = re.match(r'^BTRFS_(\w+?)_(?:KEY|OBJECTID)$', item)
    if m:
        out.add(m.group(1).lower())
    if '.' in item:
        out.add(item.rsplit('.', 1)[1])
    return {n for n in out if len(n) >= 4 and re.search(r'[a-z]', n)}
