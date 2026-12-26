"""squashfs plug-in for the shared corpus tools in tools/corpus/common/ (contract: conventions section 1; model: corpus-ext4 plug-in)."""
import re

TREES = {
    'linux': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v2.6.29', 'prefix': '',
              'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*']},
    # no 4.0..4.3 tags; 4.0 writing arrived 2008-08-07 (commit 7379757), 4.4 is the first tag that writes it
    'squashfs-tools': {'re': r'^\d+\.\d+(-r\d+)?(\.\d+)?$', 'cutoff': '4.4', 'prefix': 'squashfs-tools ',
                       'name_rev_refs': ['refs/tags/[0-9]*'], 'name_rev_exclude': ['*-git*']},
    'squashfs-tools-ng': {'re': r'^v\d+\.\d+(\.\d+)*$', 'cutoff': 'v0.1', 'prefix': 'squashfs-tools-ng ',
                          'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': []},
}

SAMPLE_FILE = r"\.(?:sqfs|squashfs|sfs|img)(?:\.(?:gz|bz2|xz|zst))?$"

INCLUDE_ROOTS = {'linux': ['include/', 'include/uapi/', 'arch/x86/include/', 'arch/x86/include/uapi/'],
                 'squashfs-tools': ['squashfs-tools/', ''],
                 'squashfs-tools-ng': ['include/', 'lib/', 'bin/', '']}

CORE_WRITERS = ("squashfs driver", "linux", "squashfs-tools", "mksquashfs", "sqfstar", "unsquashfs", "sqfscat",
                "squashfs-tools-ng", "gensquashfs", "tar2sqfs", "sqfs2tar", "rdsquashfs", "sqfsdiff", "libsquashfs")

VOLUME_KINDS = ("volume", "filesystem", "superblock", "compression options", "compressor options", "id table", "uid/gid table",
                "fragment table", "export table", "lookup table", "xattr table", "xattr id table", "inode table", "directory table")

BLOCK_IO = (r"squashfs_read_data|squashfs_read_metadata|squashfs_cache_get|squashfs_get_cached_block|squashfs_readahead|"
            r"squashfs_read_table|squashfs_bio_read|squashfs_readpage_block|read_fs_bytes|read_block|read_bytes|write_bytes|"
            r"write_destination|write_fs_bytes|read_inode_table|read_directory_table|sqfs_block_processor_|sqfs_file_read|"
            r"sqfs_file_write|sqfs_meta_reader_read|sqfs_meta_writer_append|sqfs_dir_reader_|\bpread\b|\bpwrite\b")

WRITER_COMMAND = (r'\b(?:mksquashfs|sqfstar|gensquashfs|tar2sqfs|sqfs2tar|unsquashfs|rdsquashfs|sqfscat)\b'
                  r'(?:[ \t]+(?:\$\{?\w+\}?|"[^"\n]*"|\S+=\S+))*[ \t]+-[A-Za-z]')

LIBRARY_API = r'\bsqfs_[a-z]\w*\s*\(|\bsqfs_[a-z]\w*_t\b|\bSQFS_[A-Z]\w*'


def derived_names(item, group):
    """prose spellings of an anchor item: SQUASHFS_/SQFS_ flag macros without prefix, struct fields without prefix"""
    out = set()
    m = re.match(r'^(?:SQUASHFS|SQFS)_(?:\w+?)_?(\w+)$', item)
    if re.match(r'^(?:SQUASHFS|SQFS)_', item):
        base = re.sub(r'^(?:SQUASHFS|SQFS)_', '', item)
        out.add(base.lower())
        out.add(base.lower().replace('_', ' '))
        out.add(re.sub(r'^(?:COMP|FLAG|INODE|XATTR)_', '', base).lower())
    if '.' in item:
        f = item.rsplit('.', 1)[1]
        out.add(f)
        out.add(re.sub(r'^(?:s|i)_', '', f))
    return {n for n in out if len(n) >= 4 and re.search(r'[a-z]', n)}
