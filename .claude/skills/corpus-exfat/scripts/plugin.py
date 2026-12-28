r"""exFAT plug-in for the shared corpus tools in tools/corpus/common/ (see .claude/skills/_shared/conventions.md section 1).

Release-tag regexes (checked against `git tag` of the caches):
  linux       ^v\d+\.\d+(\.\d+)?$  release tags v2.6.12 ... v7.3; excludes -rc tags. Cut-off v5.4: the first with exFAT code
                                   (drivers/staging/exfat in v5.4-v5.6; fs/exfat from v5.7).
  exfatprogs  ^\d+\.\d+\.\d+$      1.0.1 ... 1.4.5 (all tags of the cache; no "v", no pre-release tags).
  exfat       ^v\d+\.\d+\.\d+$     relan: v1.0.0 ... v1.4.0 (all tags). v1.0.x and v1.1.x are not ancestors of v1.4.0's root history.
"""
import re

STRUCT_COLUMN = 'item'      # the on-disk lists name the structure in `item`, the field in `group`

TREES = {
    'linux': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v5.7', 'prefix': '',
              'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*']},
    'exfatprogs': {'re': r'^\d+\.\d+\.\d+$', 'cutoff': '1.0.1', 'prefix': 'exfatprogs ',
                   'name_rev_refs': ['refs/tags/[0-9]*']},
    'exfat': {'re': r'^v\d+\.\d+\.\d+$', 'cutoff': 'v1.0.0', 'prefix': 'relan exfat ',
              'name_rev_refs': ['refs/tags/v[0-9]*']},
}

# exfatprogs' test images are tests/*/exfat.img.tar.xz
SAMPLE_FILE = r"\.(?:img|image|raw|dd)(?:\.tar)?(?:\.(?:gz|bz2|xz|zst))?$"

INCLUDE_ROOTS = {'linux': ['include/', 'include/uapi/', 'fs/exfat/', 'fs/nls/'],
                 'exfatprogs': ['include/', ''],
                 'exfat': ['libexfat/', '']}

CORE_WRITERS = ("exfat driver", "linux", "exfatprogs", "mkfs.exfat", "fsck.exfat", "tune.exfat", "exfatlabel")

VOLUME_KINDS = ("volume", "boot sector", "boot region", "boot checksum", "oem parameters", "fat region", "allocation bitmap",
                "up-case table", "root directory")

BLOCK_IO = (r"\b(?:sb_bread|sb_breadahead|sb_getblk|exfat_blk_readahead|exfat_update_bhs?|mark_buffer_dirty|sync_dirty_buffer|"
            r"exfat_read|exfat_write|exfat_read_full|exfat_write_full|exfat_read_sector|exfat_write_sector|exfat_pread|exfat_pwrite|"
            r"pread|pwrite)\s*\(")

WRITER_COMMAND = (r'\b(?:mkfs\.exfat|fsck\.exfat|tune\.exfat|dump\.exfat|exfatlabel|exfat2img|defrag\.exfat|mkexfatfs|exfatfsck|'
                  r'dumpexfat|exfatattrib|mount\.exfat(?:-fuse)?)\b'
                  r'(?:[ \t]+(?:\$\{?\w+\}?|"[^"\n]*"|\S+=\S+))*[ \t]+-[A-Za-z]')

# calls into the format code that read or write the volume (triage-uncovered.py)
LIBRARY_API = r'\bexfat_[a-z]\w*\s*\(|\bread_boot_sect\s*\(|\bstruct\s+(?:exfat|exfat_dentry|exfat_entry|pbr|exfat_super_block)\b'


def derived_names(item, group):
    """prose spellings of an anchor item: a struct field without its struct; names shorter than 4 characters are dropped"""
    out = {item.rsplit('.', 1)[-1]}
    out |= {re.sub(r'^(?:exfat_|EXFAT_)', '', n) for n in set(out)}
    return {n for n in out if len(n) >= 4 and re.search(r'[A-Za-z]', n)}
