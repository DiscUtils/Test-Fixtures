"""UDF plug-in for the shared corpus tools in tools/corpus/common/ (see the ext4 plug-in for the contract).

Names: TREES, BLOCK_IO, WRITER_COMMAND, SAMPLE_FILE, INCLUDE_ROOTS, derived_names, CORE_WRITERS, VOLUME_KINDS.
Trees: linux (fs/udf, primary), udftools (tags 1.0.0b1..2.3), src (NetBSD: the GitHub mirror has no release tags; only the local
tag netbsd-10-branch-867ccd5d exists, so there is no release history for it).
"""
import re

TREES = {
    'linux': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v2.6.12', 'prefix': '',
              'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*']},
    'udftools': {'re': r'^(?:\d+\.\d+|1\.0\.0b\d)$', 'cutoff': '1.0.0b1', 'prefix': 'udftools ',
                 'name_rev_refs': ['refs/tags/*'], 'name_rev_exclude': []},
    'src': {'re': r'^netbsd-10-branch-[0-9a-f]+$', 'cutoff': 'netbsd-10-branch-867ccd5d', 'prefix': 'netbsd ',
            'name_rev_refs': ['refs/tags/netbsd-*'], 'name_rev_exclude': []},
}

SAMPLE_FILE = r"\.(?:img|image|iso|udf|raw|dd)(?:\.(?:gz|bz2|xz|zst))?$"

INCLUDE_ROOTS = {'linux': ['include/', 'include/uapi/', 'arch/x86/include/', 'arch/x86/include/uapi/'],
                 'udftools': ['include/', ''],
                 'src': ['sys/', 'sys/fs/udf/', 'sbin/newfs_udf/', 'usr.sbin/makefs/', 'include/']}

CORE_WRITERS = ("linux", "udf driver", "udftools", "mkudffs", "udfinfo", "udflabel", "wrudf", "cdrwtool", "pktsetup")

VOLUME_KINDS = ("volume", "anchor", "volume descriptor", "partition", "logical volume integrity", "sparing table", "vat",
                "metadata partition", "file set descriptor")

BLOCK_IO = (r"udf_tread|udf_bread|sb_bread|sb_getblk|__bread|bread|udf_read_phys_dscr|udf_read_phys_sectors|udf_read_logvol_dscr"
            r"|udf_read_extattr|read_block|write_block|udf_write_phys_dscr|pread|pwrite|udf_write_dscr_phys|fsync_blocks")

WRITER_COMMAND = (r'\b(?:mkudffs|mkfs\.udf|udflabel|udfinfo|wrudf|cdrwtool|newfs_udf|makefs|genisoimage|mkisofs)\b'
                  r'(?:[ \t]+(?:\$\{?\w+\}?|"[^"\n]*"|\S+=\S+))*[ \t]+-[A-Za-z]')

def derived_names(item, group):
    """prose spellings of an anchor item: UDF_/UDF_FLAG_ macros without prefix, struct fields without the struct"""
    out = set()
    m = re.match(r'^(?:UDF_FLAG|UDF_VERS|UDF|TAG_IDENT|ICBTAG_FLAG|ICBTAG_FILE_TYPE|FE_PERM|EXTENT_|UDF_ID)_?(\w+)$', item)
    if m:
        out.add(m.group(1).lower().replace('_', ' '))
        out.add(m.group(1).lower())
    if '.' in item:
        f = item.rsplit('.', 1)[1]
        out.add(f)
    return {n for n in out if len(n) >= 4 and re.search(r'[a-z]', n)}
