r"""FAT (FAT12/16/32) plug-in for the shared corpus tools in tools/corpus/common/ (see .claude/skills/_shared/conventions.md section 1).

Release-tag regexes (checked against `git tag` of the caches):
  linux       ^v\d+\.\d+(\.\d+)?$   includes v2.6.12 ... v7.3 and v2.6.x.y stable-less tags; excludes -rc tags and v2.6.12-rc*.
  dosfstools  ^v\d+\.\d+(\.\d+)?$   includes v2.11, v3.0.0 ... v3.0.28, v4.0, v4.1, v4.2 (all release tags; there is no older naming
                                    and no pre-release tag in the cache).
"""
import re

TREES = {
    'linux': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v2.6.12', 'prefix': '',
              'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*']},
    'dosfstools': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v2.11', 'prefix': 'dosfstools ',
                   'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*']},
}

SAMPLE_FILE = r"\.(?:img|image|raw|dd|ima|vfd|flp)(?:\.(?:gz|bz2|xz|zst))?$"

INCLUDE_ROOTS = {'linux': ['include/', 'include/uapi/', 'fs/fat/', 'fs/nls/'],
                 'dosfstools': ['src/', ''],
                 'mtools': [''],
                 'kernel': ['hdr/', 'kernel/'],
                 'format': ['']}

CORE_WRITERS = ("fat driver", "linux", "dosfstools", "mkfs.fat", "fsck.fat", "fatlabel")

VOLUME_KINDS = ("volume", "boot sector", "bpb", "fsinfo", "fat", "reserved region", "root directory")

BLOCK_IO = r"sb_bread|sb_getblk|fat_bmap|fat_get_block|fat_bread|bread\(|__bread|fat_sync_bhs|\bfs_read\b|\bfs_write\b|\bpread\b|\bpwrite\b"

WRITER_COMMAND = (r'\b(?:mkfs\.fat|mkfs\.vfat|mkfs\.msdos|mkdosfs|fsck\.fat|fsck\.vfat|fsck\.msdos|dosfsck|dosfslabel|fatlabel|'
                  r'mformat|mcopy|mlabel|mmd|mdel|mattrib|mmove|mdeltree|mpartition|mbadblocks|mdoctorfat)\b'
                  r'(?:[ \t]+(?:\$\{?\w+\}?|"[^"\n]*"|\S+=\S+))*[ \t]+-[A-Za-z]')

# calls into the format code that read or write the volume (triage-uncovered.py)
LIBRARY_API = r'\bfat_[a-z]\w*\s*\(|\bfs_read\s*\(|\bfs_write\s*\(|\bread_boot\s*\(|\bget_fat\s*\(|\bset_fat\s*\(|\bDOS_FS\b'

_PREFIX = re.compile(r'^(?:BS_|BPB_|DIR_|LDIR_|FSI_|BPB_FAT32_|BPB_32_)')

def derived_names(item, group):
    """prose spellings of an anchor item: a struct field without its struct and without the spec's prefixes (BPB_BytsPerSec,
    BytsPerSec); names shorter than 4 characters are dropped"""
    out = set()
    f = item.rsplit('.', 1)[1] if '.' in item else item
    out.add(f)
    g = _PREFIX.sub('', f)
    out.add(g)
    out.add(re.sub(r'^(?:s|i|de|fat_|msdos_)_', '', g))
    return {n for n in out if len(n) >= 4 and re.search(r'[A-Za-z]', n)}
