"""ISO 9660 plug-in for the shared corpus tools in tools/corpus/common/ (see the ext4 plug-in contract, conventions section 1).

Names: TREES, BLOCK_IO, WRITER_COMMAND, SAMPLE_FILE, INCLUDE_ROOTS, derived_names, CORE_WRITERS, VOLUME_KINDS.
Trees: linux (fs/isofs, primary), libisofs, libisoburn, schilytools, libarchive, src (NetBSD: the GitHub mirror has no release tags;
only the local tag netbsd-10-branch-867ccd5d exists, so there is no release history for it). cdrkit is an archive, not a tree.
Excluded tags: linux -rc and v2.6.11-tree; libisofs .rc; libisoburn's pre-1.0 "ZeroXxx" tags (their names hold no digits, so the
tools cannot order them; anything that old reads as "<= libisoburn 1.0.0"); schilytools -beta; libarchive alpha/beta (letter suffix).
"""
import re

TREES = {
    'linux': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v2.6.12', 'prefix': '',
              'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*']},
    'libisofs': {'re': r'^(?:release-|v)\d+\.\d+\.\d+(\.pl\d+)?$', 'cutoff': 'v0.6.2', 'prefix': 'libisofs ',
                 'name_rev_refs': ['refs/tags/release-*', 'refs/tags/v[0-9]*'], 'name_rev_exclude': ['*.rc*']},
    'libisoburn': {'re': r'^(?:release-)?\d+\.\d+\.\d+(\.pl\d+)?$', 'cutoff': '1.0.0', 'prefix': 'libisoburn ',
                   'name_rev_refs': ['refs/tags/release-*', 'refs/tags/[0-9]*'], 'name_rev_exclude': ['Zero*']},
    'schilytools': {'re': r'^\d{4}-\d{2}-\d{2}$', 'cutoff': '2007-12-02', 'prefix': 'schilytools ',
                    'name_rev_refs': ['refs/tags/*'], 'name_rev_exclude': ['*-beta']},
    'libarchive': {'re': r'^v\d+\.\d+\.\d+$', 'cutoff': 'v2.6.0', 'prefix': 'libarchive ',
                   'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*a', '*b']},
    'src': {'re': r'^netbsd-10-branch-[0-9a-f]+$', 'cutoff': 'netbsd-10-branch-867ccd5d', 'prefix': 'netbsd ',
            'name_rev_refs': ['refs/tags/netbsd-*'], 'name_rev_exclude': []},
}

SAMPLE_FILE = r"\.(?:iso|img|image|raw|dd)(?:\.(?:gz|bz2|xz|zst|Z))?(?:\.uu)?$"

INCLUDE_ROOTS = {'linux': ['include/', 'include/uapi/', 'arch/x86/include/', 'arch/x86/include/uapi/'],
                 'libisofs': ['libisofs/', ''],
                 'libisoburn': ['libisoburn/', 'xorriso/', ''],
                 'schilytools': ['mkisofs/', 'include/', ''],
                 'libarchive': ['libarchive/', 'libarchive/test/', ''],
                 'src': ['sys/', 'usr.sbin/makefs/', 'include/']}

CORE_WRITERS = ("xorriso", "xorrisofs", "libisofs", "libisoburn", "genisoimage", "mkisofs")

VOLUME_KINDS = ("volume", "volume descriptor", "boot record", "path table", "boot catalog")

BLOCK_IO = (r"sb_bread|sb_getblk|bread|isofs_bread|read_block|__archive_read_ahead|__archive_read_consume|__archive_read_seek"
            r"|isoburn_read_image|isoburn_read_iso_head|burn_read_data|readsecs|fread|pread|pwrite|fwrite")

WRITER_COMMAND = (r'\b(?:xorriso|xorrisofs|genisoimage|mkisofs|makefs|bsdtar)\b'
                  r'(?:[ \t]+(?:\$\{?\w+\}?|"[^"\n]*"|\S+=\S+))*[ \t]+-{1,2}[A-Za-z]')


def derived_names(item, group):
    """prose spellings of an anchor item: ISO_/RR_/SU_ macros without prefix, struct fields without the struct"""
    out = set()
    m = re.match(r'^(?:ISOFS|ISO|RR|SU|ELTORITO|EL_TORITO|JOLIET|CD)_(\w+)$', item)
    if m:
        out.add(m.group(1).lower().replace('_', ' '))
        out.add(m.group(1).lower())
    if '.' in item:
        out.add(item.rsplit('.', 1)[1])
    return {n for n in out if len(n) >= 4 and re.search(r'[a-z]', n)}
