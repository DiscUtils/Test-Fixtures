r"""Partition tables plug-in for the shared corpus tools in tools/corpus/common/ (see .claude/skills/_shared/conventions.md section 1).

Release-tag regexes, to be checked against `git tag` of each cache before the version survey uses them. gptfdisk, edk2 and freebsd-src are
release files, not clones, so they have no tree here.
"""
import re

STRUCT_COLUMN = 'item'

TREES = {
    'linux': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v2.6.12', 'prefix': '',
              'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*']},
    'util-linux': {'re': r'^v\d+\.\d+(\.\d+)?$', 'cutoff': 'v2.23', 'prefix': 'util-linux ',
                   'name_rev_refs': ['refs/tags/v[0-9]*'], 'name_rev_exclude': ['*-rc*', '*-start']},
    'parted': {'re': r'^v?\d+\.\d+(\.\d+)?$', 'cutoff': 'v3.0', 'prefix': 'parted ', 'name_rev_refs': ['refs/tags/v[0-9]*']},
}

SAMPLE_FILE = r"\.(?:img|image|raw|dd|gpt|mbr)(?:\.(?:gz|bz2|xz|zst))?$"

INCLUDE_ROOTS = {'linux': ['include/', 'include/uapi/', 'block/partitions/'],
                 'util-linux': ['include/', 'libfdisk/src/', 'libblkid/src/'],
                 'parted': ['include/', 'libparted/labels/']}

CORE_WRITERS = ("sfdisk", "fdisk", "sgdisk", "gdisk", "parted", "pdisk")

VOLUME_KINDS = ("disk", "mbr", "extended boot record", "gpt header", "entry array", "driver descriptor record", "partition map")

BLOCK_IO = (r"\b(?:read_part_sector|read_lba|read_mapping_page|ped_disk_read|ped_device_read|ped_device_write|read_all|write_all|"
            r"read_sector|write_sector|blkid_probe_get_sector|blkid_probe_get_buffer|grub_disk_read|pread|pwrite)\s*\(")

WRITER_COMMAND = (r'\b(?:sfdisk|fdisk|sgdisk|gdisk|cgdisk|fixparts|parted|pdisk|gpart)\b'
                  r'(?:[ \t]+(?:\$\{?\w+\}?|"[^"\n]*"|\S+=\S+))*[ \t]+-[A-Za-z]')

LIBRARY_API = r'\bfdisk_[a-z]\w*\s*\(|\bped_(?:disk|partition)_\w+\s*\('


def derived_names(item, group):
    """prose spellings of an anchor item: a struct field without its struct; names shorter than 4 characters are dropped"""
    n = item.rsplit('.', 1)[-1]
    return {n} if len(n) >= 4 and re.search(r'[A-Za-z]', n) else set()
