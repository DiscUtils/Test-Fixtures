"""lvm plug-in for the shared corpus tools in tools/corpus/common/ (see the ext4 plug-in for the contract of each name).

Trees: lvm2 (primary, prefix ""), linux (drivers/md), thin-provisioning-tools, vdo.
"""
import re

TREES = {
    # lvm2 release tags v2_00_05 .. v2_03_44; the regex leaves out -rc tags (v2_02_178-rc1), vendor tags (2.03.33-4.el9...) and
    # the LVM1-era v1_* tags. Cut-off = the oldest LVM2 release tag of the history, v2_00_05 (format_text era).
    'lvm2': {'re': r'^v2_\d+_\d+$', 'cutoff': 'v2_00_05', 'prefix': '',
             'name_rev_refs': ['refs/tags/v2_*'], 'name_rev_exclude': ['*-rc*']},
    'linux': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v2.6.12', 'prefix': 'linux ',
              'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*']},
    # release tags vX.Y.Z (and the first 0.0.1); leaves out Fedora_*, rc and helper tags
    'thin-provisioning-tools': {'re': r'^v\d+\.\d+\.\d+$', 'cutoff': 'v0.0.1', 'prefix': 'thin-provisioning-tools ',
                                'name_rev_refs': ['refs/tags/v*'], 'name_rev_exclude': ['*-rc*']},
    # release tags are four numbers (6.1.0.61 .. 8.3.2.1)
    'vdo': {'re': r'^\d+\.\d+\.\d+\.\d+$', 'cutoff': '6.1.0.61', 'prefix': 'vdo ',
            'name_rev_refs': ['refs/tags/[0-9]*'], 'name_rev_exclude': ['*-rc*']},
}

# the struct-field lists hold the structure in `item` and the tree or field in `group`
STRUCT_COLUMN = "item"

SAMPLE_FILE = r"\.(?:img|image|raw|dd|xml|vg|metadata|backup)(?:\.(?:gz|bz2|xz|zst))?$"

INCLUDE_ROOTS = {'lvm2': ['', 'lib/', 'libdm/', 'base/', 'include/', 'libdaemon/'],
                 'linux': ['include/', 'include/uapi/', 'arch/x86/include/', 'arch/x86/include/uapi/', 'drivers/md/'],
                 'thin-provisioning-tools': ['src/', ''],
                 'vdo': ['utils/uds/', 'utils/vdo/', 'utils/', '']}

CORE_WRITERS = ("lvm2", "pvcreate", "vgcreate", "lvcreate", "lvconvert", "lvm", "vgextend", "lvextend", "lvresize", "pvmove",
                "vgsplit", "vgmerge", "lvchange", "vgchange", "linux", "device-mapper", "dmsetup")

VOLUME_KINDS = ("pv", "pv image", "set of pv images", "physical volume", "volume group", "metadata area", "label", "pv header")

BLOCK_IO = (r"dev_read_bytes|dev_read|dev_write|dev_write_bytes|dev_set|dev_get_block|bcache_\w+|_?dev_read_circular|"
            r"read_metadata|read_header|_read_mda_header|dm_bufio_read|dm_bm_read_lock|dm_bm_write_lock|read_cache_page|bread|sb_bread|"
            r"submit_bio|sync_page_io|dm_io\(")

WRITER_COMMAND = (r'\b(?:pvcreate|vgcreate|lvcreate|lvconvert|lvextend|lvreduce|lvresize|lvchange|vgchange|vgextend|vgreduce|vgsplit|'
                  r'vgmerge|pvmove|pvresize|pvck|vgck|lvrename|vgrename|thin_check|thin_repair|cache_check|cache_repair|dmsetup|mdadm)\b'
                  r'(?:[ \t]+(?:\$\{?\w+\}?|"[^"\n]*"|\S+=\S+))*[ \t]+-{1,2}[A-Za-z]')

LIBRARY_API = r'\b(?:dm_|lvm_|vg_|pv_|lv_|dev_|text_|_text_)[a-z]\w*\s*\(|\bstruct (?:volume_group|physical_volume|logical_volume|mda_header|label_header|pv_header)\b'


def derived_names(item, group):
    """prose spellings of an anchor item: lowercase of a constant without a common prefix, or the field of struct.field;
    names shorter than 4 characters are dropped"""
    out = set()
    m = re.match(r'^(?:MDA_|FMT_|LV_|PV_|VG_|SEG_|DM_|MD_|SB_|THIN_|CACHE_)?(\w+)$', item)
    if m and item.isupper():
        out.add(m.group(1).lower())
        out.add(item.lower())
    if '.' in item:
        f = item.rsplit('.', 1)[1]
        out.add(f)
        out.add(re.sub(r'^(?:s|sb|mda|pv|vg|lv|md|dm|le|cpu)_', '', f))
    return {n for n in out if len(n) >= 4 and re.search(r'[a-z]', n)}
