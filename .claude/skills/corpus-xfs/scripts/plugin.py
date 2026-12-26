"""XFS plug-in for the shared corpus tools in tools/corpus/common/ (installed as .claude/skills/corpus-xfs/scripts/plugin.py).

Names looked up by the common tools: TREES, BLOCK_IO, derived_names, WRITER_COMMAND, LIBRARY_API, SAMPLE_FILE, INCLUDE_ROOTS,
CORE_WRITERS, VOLUME_KINDS (see the ext4 plug-in for who uses which).
Tag notes: linux release tags are vN.M and vN.M.K (rc and -tree/-dontuse tags excluded; the history starts at v2.6.12-rc2, the oldest
release tag with a commit is v2.6.12). xfsprogs-dev release tags are vN.N.N (oldest v1.1.0); Release-1_0_0, XFS-1_3_0pre1 and the
libxfs-*-sync tags are not matched. xfs-documentation has date tags only; it is not a TREE.
"""
import re

TREES = {
    'linux': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v2.6.12', 'prefix': '',
              'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*', '*-tree', '*-dontuse']},
    'xfsprogs-dev': {'re': r'^v\d+\.\d+\.\d+$', 'cutoff': 'v1.1.0', 'prefix': 'xfsprogs-',
                     'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*']},
}

SAMPLE_FILE = r"\.(?:img|image|raw|dd|xfs|metadump)(?:\.(?:gz|bz2|xz|zst))?$"

INCLUDE_ROOTS = {'linux': ['include/', 'include/uapi/', 'arch/x86/include/', 'arch/x86/include/uapi/', 'fs/xfs/'],
                 'xfsprogs-dev': ['include/', 'libxfs/', 'libfrog/', '', 'db/', 'repair/']}

CORE_WRITERS = ("xfs driver", "linux", "xfsprogs", "mkfs.xfs", "mkfs", "xfs_repair", "xfs_db", "xfs_admin", "xfs_growfs", "xfs_io",
                "xfs_copy", "xfs_fsr", "xfs_quota", "xfs_logprint", "xfs_spaceman", "xfs_scrub", "xfs_mdrestore", "xfs_metadump")

VOLUME_KINDS = ("volume", "filesystem", "superblock", "ag header", "agf", "agi", "agfl", "allocation group", "log", "realtime", "quota")

BLOCK_IO = (r"xfs_buf_read|xfs_trans_read_buf|xfs_buf_get|xfs_buf_read_uncached|xfs_buf_read_map|libxfs_buf_read|libxfs_getbuf|"
            r"libxfs_readbuf|xlog_bread|xlog_do_io|xfs_rtbuf_get|pread|submit_bio|bio_add_page|bdev_read")

WRITER_COMMAND = (r'\b(?:mkfs\.xfs|xfs_repair|xfs_db|xfs_admin|xfs_growfs|xfs_io|xfs_copy|xfs_fsr|xfs_quota|xfs_logprint|xfs_mdrestore|'
                  r'xfs_metadump|xfs_spaceman|xfs_scrub|xfs_freeze|xfs_info)\b(?:[ \t]+(?:\$\{?\w+\}?|"[^"\n]*"|\S+=\S+))*[ \t]+-[A-Za-z]')

LIBRARY_API = r'\blibxfs_[a-z]\w*|\bxfs_[a-z]\w*\s*\('

def derived_names(item, group):
    """prose spellings of an anchor item: feature name of XFS_SB_VERSION*/XFS_SB_FEAT_* macros, a struct field without its prefix"""
    out = set()
    m = re.match(r'^XFS_SB_(?:VERSION2?|FEAT_(?:COMPAT|RO_COMPAT|INCOMPAT|INCOMPAT_LOG))_(\w+)$', item)
    if m:
        out.add(m.group(1).lower())
    m = re.match(r'^XFS_(?:DIFLAG2?|DINODE_FMT|AGF|AGI)_(\w+)$', item)
    if m:
        out.add(m.group(1).lower())
    if '.' in item:
        f = item.rsplit('.', 1)[1]
        out.add(f)
        out.add(re.sub(r'^(?:sb|agf|agi|di|l|bb|bt|xfs|sbp)_', '', f))
    return {n for n in out if len(n) >= 4 and re.search(r'[a-z]', n)}
