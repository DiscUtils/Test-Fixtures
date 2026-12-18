"""ext4 plug-in for the shared corpus tools in tools/corpus/common/ (optional per format; a spec-only format has none).

The common tools load this file with gitrel.load_plugin("ext4") and look up the names below; each tool's header lists the names it
uses and its default when one is missing.

  TREES               trees, release-tag regex, prefix written before a tag in a release string ("" = the primary tree, here linux),
                      default cut-off (survey.cutoff in catalog/ext4/sources.json overrides it), name-rev ref globs   (gitrel.py, change-points.py)
  BLOCK_IO            regex of block-I/O calls                                    (coverage.py --presort, triage-uncovered.py)
  derived_names(item, group)  prose spellings of an anchor item (feature name of a feature macro, a field without its struct)
                                                                                                           (triage-uncovered.py)
  WRITER_COMMAND      regex of a writer program run with arguments in a script or test                      (triage-uncovered.py)
  LIBRARY_API         regex of calls into the format library (libext2fs, ext4_ functions)                   (triage-uncovered.py)
  SAMPLE_FILE         regex of file names that are on-disk samples (images)                                 (triage-uncovered.py)
  INCLUDE_ROOTS       include search roots per tree for project headers                                     (follow-includes.py)
  CORE_WRITERS        writer-name fragments of the format's own tools; a case built by any other writer is origin `foreign`
                                                                                                           (checklist.py)
  VOLUME_KINDS        applies_to fragments of volume-wide structures (a rule on only these is scope `volume`)  (checklist.py)
"""
import re

TREES = {
    'linux': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v2.6.28', 'prefix': '',
              'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*']},
    'e2fsprogs': {'re': r'^v1\.\d+(\.\d+)?$', 'cutoff': 'v1.41.0', 'prefix': 'e2fsprogs ',
                  'name_rev_refs': ['refs/tags/v1.*'], 'name_rev_exclude': ['*-rc*', '*WIP*']},
}

SAMPLE_FILE = r"\.(?:img|image|raw|dd)(?:\.(?:gz|bz2|xz|zst))?$"

INCLUDE_ROOTS = {'linux': ['include/', 'include/uapi/', 'arch/x86/include/', 'arch/x86/include/uapi/'],
                 'e2fsprogs': ['lib/', '', 'lib/ext2fs/']}

CORE_WRITERS = ("ext4 driver", "linux", "e2fsprogs", "mke2fs", "mkfs", "tune2fs", "debugfs", "e2fsck", "resize2fs", "e2image",
                "fuse2fs", "chattr", "setfacl", "fsverity", "fscrypt", "quota")

VOLUME_KINDS = ("volume", "filesystem", "superblock", "journal", "group", "block group", "group descriptor", "bitmap", "mmp block")

BLOCK_IO = r"sb_bread|ext4_read_bh|bread|io_channel_read_blk|ext2fs_read_|ext4_getblk|ext4_bread"

WRITER_COMMAND = (r'\b(?:mke2fs|mkfs\.ext[234]|tune2fs|resize2fs|debugfs|e2fsck|e2fsdroid|fuse2fs|e2image|e2undo|e4defrag|chattr|e4crypt)\b'
                  r'(?:[ \t]+(?:\$\{?\w+\}?|"[^"\n]*"|\S+=\S+))*[ \t]+-[A-Za-z]')

# calls into the format library that reads or writes the volume (triage-uncovered.py: a file using it touches on-disk structures)
LIBRARY_API = r'\bext2fs_[a-z]\w*|\bext2_filsys\b|\bext4_[a-z]\w*\s*\('

def derived_names(item, group):
    """prose spellings of an anchor item: the feature name of a feature macro (dir_index), the field of a struct field without the
    structure (s_hash_seed, hash_seed); names shorter than 4 characters are dropped"""
    out = set()
    m = re.match(r'^EXT[234]_FEATURE_(?:COMPAT|INCOMPAT|RO_COMPAT)_(\w+)$', item)
    if m:
        out.add(m.group(1).lower())
    m = re.match(r'^(?:EXT[234]|FS)_(\w+)_FL$', item)
    if m:
        out.add(m.group(1).lower())
    if '.' in item:
        f = item.rsplit('.', 1)[1]
        out.add(f)
        out.add(re.sub(r'^(?:s|i|bg|ee|ei|eh|e|h|j|t|mmp|ext4_)_', '', f))
    return {n for n in out if len(n) >= 4 and re.search(r'[a-z]', n)}


def CONFIG_PROBLEM(requires):
    """pack.py: why a configuration cannot be built, or None. ext4 rules, both enforced by mke2fs and by the v7.3 driver:
    the block size is a power of two from 1024 to 65536, and the inode size a power of two from 128 up to the block size
    (fs/ext4/super.c:4600 "unsupported inode size"; mke2fs "invalid inode size"). Without -b the corpus base gives 4096."""
    opt = {str(e.get("option")): str(e.get("value", "")) for e in requires if isinstance(e, dict) and "option" in e}
    b, i = opt.get("mkfs.ext4:-b", "4096"), opt.get("mkfs.ext4:-I")
    pow2 = lambda s: s.isdigit() and int(s) > 0 and int(s) & (int(s) - 1) == 0
    if not pow2(b) or not 1024 <= int(b) <= 65536:
        return f"block size {b}: ext4 needs a power of two from 1024 to 65536"
    if i is not None and (not pow2(i) or not 128 <= int(i) <= int(b)):
        return f"inode size {i} with block size {b}: ext4 needs a power of two from 128 up to the block size"
    return None
