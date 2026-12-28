# lvm coverage report

Forms contained in a fixture against forms listed (catalog/lvm/checklist.tsv, made by tools/corpus/common/checklist.py). `tally`: a fixture's image satisfies the form's case rule (catalog/lvm/case-rules.tsv); `proven`: a per-case trigger and proof proved it in a fixture; `claimed`: only a build log introduces it.

**Total: 726 of 726 forms contained (100%).**

## By kind

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| case | 434 | 434 (100%) | 423 | 0 | 11 | 423 | 11 |
| invariant | 292 | 292 (100%) | 0 | 0 | 292 | 0 | 0 |

## By origin

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| broken | 292 | 292 (100%) | 0 | 0 | 292 | 0 | 0 |
| field-edit | 126 | 126 (100%) | 121 | 0 | 5 | 121 | 5 |
| foreign | 1 | 1 (100%) | 1 | 0 | 0 | 1 | 0 |
| old | 21 | 21 (100%) | 21 | 0 | 0 | 21 | 0 |
| writer | 286 | 286 (100%) | 280 | 0 | 6 | 280 | 6 |

## By scope

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| object | 692 | 692 (100%) | 408 | 0 | 284 | 408 | 10 |
| volume | 34 | 34 (100%) | 15 | 0 | 19 | 15 | 1 |

## By area

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| cache | 58 | 58 (100%) | 33 | 0 | 25 | 33 | 0 |
| cache metadata btree | 1 | 1 (100%) | 0 | 0 | 1 | 0 | 0 |
| integrity | 52 | 52 (100%) | 33 | 0 | 19 | 33 | 4 |
| label | 38 | 38 (100%) | 27 | 0 | 11 | 27 | 1 |
| mda | 44 | 44 (100%) | 26 | 0 | 18 | 26 | 0 |
| mirror | 30 | 30 (100%) | 18 | 0 | 12 | 18 | 0 |
| raid | 99 | 99 (100%) | 68 | 0 | 31 | 68 | 1 |
| seg | 57 | 57 (100%) | 21 | 0 | 36 | 21 | 0 |
| snap | 31 | 31 (100%) | 16 | 0 | 15 | 16 | 0 |
| text | 125 | 125 (100%) | 76 | 0 | 49 | 76 | 2 |
| thin | 71 | 71 (100%) | 42 | 0 | 29 | 42 | 0 |
| vdo | 93 | 93 (100%) | 49 | 0 | 44 | 49 | 2 |
| writecache | 27 | 27 (100%) | 14 | 0 | 13 | 14 | 1 |

## Forms per fixture

| fixture | forms |
|---|---:|
| lvm-seg-written | 48 |
| lvm-layered-targets | 46 |
| lvm-base-three-pvs | 40 |
| lvm-vdo-stacked | 40 |
| lvm-vdo-thin | 38 |
| lvm-layouts-added | 36 |
| lvm-vdo-journal-edited | 35 |
| lvm-cache-written-2 | 34 |
| lvm-raid-layouts | 33 |
| lvm-text-written | 33 |
| lvm-vdo-crashed | 33 |
| lvm-inv-vdo-169 | 32 |
| lvm-text-keys-2 | 32 |
| lvm-cache-chunks | 31 |
| lvm-cache-forms | 31 |
| lvm-integrity-edited-2 | 31 |
| lvm-inv-vdo-022-1 | 31 |
| lvm-inv-vdo-069 | 31 |
| lvm-inv-vdo-158 | 31 |
| lvm-inv-vdo-162 | 31 |
| lvm-old-lvm2-2-03-02-refused | 31 |
| lvm-raid-written-1 | 31 |
| lvm-text-edited-1 | 31 |
| lvm-thin-written-2 | 31 |
| lvm-vdo-added | 31 |
| lvm-vdo-edited-2 | 31 |
| lvm-vdo-forms | 31 |
| lvm-vdo-written-1 | 31 |
| lvm-inv-vdo-001 | 30 |
| lvm-inv-vdo-006 | 30 |
| lvm-inv-vdo-014-1 | 30 |
| lvm-inv-vdo-020-3 | 30 |
| lvm-inv-vdo-022 | 30 |
| lvm-inv-vdo-022-3 | 30 |
| lvm-inv-vdo-022-4 | 30 |
| lvm-inv-vdo-047 | 30 |
| lvm-inv-vdo-050 | 30 |
| lvm-inv-vdo-050-2 | 30 |
| lvm-inv-vdo-070 | 30 |
| lvm-inv-vdo-071 | 30 |
| lvm-inv-vdo-071-1 | 30 |
| lvm-inv-vdo-072 | 30 |
| lvm-inv-vdo-072-1 | 30 |
| lvm-inv-vdo-100 | 30 |
| lvm-inv-vdo-101 | 30 |
| lvm-inv-vdo-102 | 30 |
| lvm-inv-vdo-102-1 | 30 |
| lvm-inv-vdo-103 | 30 |
| lvm-inv-vdo-155 | 30 |
| lvm-inv-vdo-166 | 30 |
| lvm-layers-edited-1 | 30 |
| lvm-old-vdo-6-2-0-35 | 30 |
| lvm-thin-written-4 | 30 |
| lvm-vdo-base | 30 |
| lvm-vdo-blockmap | 30 |
| lvm-vdo-edited-1 | 30 |
| lvm-vdo-high | 30 |
| lvm-vdo-slabs | 30 |
| lvm-vdo-written-3 | 30 |
| lvm-cache-written-1 | 29 |
| lvm-inv-seg-064 | 29 |
| lvm-inv-vdo-003 | 29 |
| lvm-inv-vdo-005 | 29 |
| lvm-inv-vdo-007-2 | 29 |
| lvm-inv-vdo-008 | 29 |
| lvm-inv-vdo-008-1 | 29 |
| lvm-inv-vdo-009 | 29 |
| lvm-inv-vdo-016-1 | 29 |
| lvm-inv-vdo-017 | 29 |
| lvm-inv-vdo-018 | 29 |
| lvm-inv-vdo-019 | 29 |
| lvm-inv-vdo-019-1 | 29 |
| lvm-inv-vdo-020 | 29 |
| lvm-inv-vdo-020-1 | 29 |
| lvm-inv-vdo-020-2 | 29 |
| lvm-inv-vdo-021 | 29 |
| lvm-inv-vdo-021-1 | 29 |
| lvm-inv-vdo-021-2 | 29 |
| lvm-inv-vdo-022-2 | 29 |
| lvm-inv-vdo-055-1 | 29 |
| lvm-inv-vdo-057-1 | 29 |
| lvm-inv-vdo-063 | 29 |
| lvm-inv-vdo-063-1 | 29 |
| lvm-inv-vdo-064 | 29 |
| lvm-inv-vdo-119 | 29 |
| lvm-inv-vdo-165 | 29 |
| lvm-old-vdo-8-1-0-264 | 29 |
| lvm-vdo-edited-3 | 29 |
| lvm-vdo-grown | 29 |
| lvm-vdo-layout | 29 |
| lvm-vdo-mapping-edited | 29 |
| lvm-vdo-readonly | 29 |
| lvm-vdo-settings | 29 |
| lvm-vdo-slab-sizes | 29 |
| lvm-vdo-states | 29 |
| lvm-vdo-superblock | 29 |
| lvm-vdo-threads-refused | 29 |
| lvm-vdo-written-2 | 29 |
| lvm-cache-meta | 28 |
| lvm-inv-seg-050 | 28 |
| lvm-inv-vdo-003-1 | 28 |
| lvm-inv-vdo-003-2 | 28 |
| lvm-inv-vdo-007-1 | 28 |
| lvm-inv-vdo-016 | 28 |
| lvm-text-suffixes | 28 |
| lvm-thin-shapes | 28 |
| lvm-thin-written-1 | 28 |
| lvm-vdo-index | 28 |
| lvm-vdo-new | 28 |
| lvm-inv-seg-059 | 27 |
| lvm-inv-thin-037-1 | 27 |
| lvm-inv-vdo-015 | 27 |
| lvm-inv-vdo-114 | 27 |
| lvm-raid-takeover | 27 |
| lvm-inv-lv-008 | 26 |
| lvm-inv-seg-054 | 26 |
| lvm-inv-seg-058-1 | 26 |
| lvm-inv-seg-058-2 | 26 |
| lvm-inv-thin-036 | 26 |
| lvm-inv-thin-036-1 | 26 |
| lvm-inv-thin-037 | 26 |
| lvm-inv-thin-038 | 26 |
| lvm-inv-thin-078 | 26 |
| lvm-inv-thin-080 | 26 |
| lvm-inv-thin-080-1 | 26 |
| lvm-inv-thin-114 | 26 |
| lvm-inv-thin-115 | 26 |
| lvm-inv-thin-120 | 26 |
| lvm-inv-thin-121 | 26 |
| lvm-inv-vdo-010 | 26 |
| lvm-inv-vdo-114-1 | 26 |
| lvm-old-lvm2-2-02-171 | 26 |
| lvm-raid-added | 26 |
| lvm-raid-edited-3 | 26 |
| lvm-vdo-dirty | 26 |
| lvm-vdo-journal-refused | 26 |
| lvm-cache-deep | 25 |
| lvm-cache-edited | 25 |
| lvm-cache-flagged | 25 |
| lvm-cache-interrupted | 25 |
| lvm-headers-slots-2 | 25 |
| lvm-inv-cache-082 | 25 |
| lvm-inv-seg-032-1 | 25 |
| lvm-inv-seg-041 | 25 |
| lvm-inv-seg-041-3 | 25 |
| lvm-inv-seg-058 | 25 |
| lvm-raid-edited-2 | 25 |
| lvm-raid-reshape | 25 |
| lvm-headers-added | 24 |
| lvm-integrity-journal | 24 |
| lvm-inv-cache-003 | 24 |
| lvm-inv-cache-006 | 24 |
| lvm-inv-cache-007 | 24 |
| lvm-inv-cache-009 | 24 |
| lvm-inv-cache-013-1 | 24 |
| lvm-inv-cache-030-1 | 24 |
| lvm-inv-cache-039-6 | 24 |
| lvm-inv-cache-042 | 24 |
| lvm-inv-cache-048 | 24 |
| lvm-inv-cache-053 | 24 |
| lvm-inv-cache-072-1 | 24 |
| lvm-inv-integ-010 | 24 |
| lvm-inv-raid-002 | 24 |
| lvm-inv-raid-003 | 24 |
| lvm-inv-raid-004 | 24 |
| lvm-inv-raid-004-1 | 24 |
| lvm-inv-raid-004-2 | 24 |
| lvm-inv-raid-054 | 24 |
| lvm-inv-raid-055 | 24 |
| lvm-inv-raid-055-1 | 24 |
| lvm-inv-seg-001 | 24 |
| lvm-inv-seg-002 | 24 |
| lvm-inv-seg-003 | 24 |
| lvm-inv-seg-005-1 | 24 |
| lvm-inv-seg-012 | 24 |
| lvm-inv-seg-033 | 24 |
| lvm-inv-seg-042 | 24 |
| lvm-inv-seg-045 | 24 |
| lvm-inv-seg-046-2 | 24 |
| lvm-inv-seg-046-3 | 24 |
| lvm-inv-seg-047 | 24 |
| lvm-inv-seg-048-1 | 24 |
| lvm-inv-seg-051 | 24 |
| lvm-missing-raid | 24 |
| lvm-missing-refused | 24 |
| lvm-missing-replaced | 24 |
| lvm-refused-cache | 24 |
| lvm-refused-pvmove | 24 |
| lvm-segments-striped | 24 |
| lvm-integrity-discarded | 23 |
| lvm-inv-cache-008 | 23 |
| lvm-inv-cache-009-1 | 23 |
| lvm-inv-cache-011 | 23 |
| lvm-inv-cache-013 | 23 |
| lvm-inv-cache-019 | 23 |
| lvm-inv-cache-019-1 | 23 |
| lvm-inv-cache-027 | 23 |
| lvm-inv-cache-037 | 23 |
| lvm-inv-cache-038-1 | 23 |
| lvm-inv-cache-051 | 23 |
| lvm-inv-cache-051-1 | 23 |
| lvm-inv-cache-074 | 23 |
| lvm-inv-cache-076 | 23 |
| lvm-inv-seg-004 | 23 |
| lvm-inv-seg-040 | 23 |
| lvm-inv-seg-048 | 23 |
| lvm-inv-seg-049 | 23 |
| lvm-inv-seg-052 | 23 |
| lvm-inv-seg-052-3 | 23 |
| lvm-inv-seg-052-4 | 23 |
| lvm-inv-seg-053 | 23 |
| lvm-inv-seg-053-1 | 23 |
| lvm-inv-text-011-1 | 23 |
| lvm-inv-thin-002 | 23 |
| lvm-inv-thin-003 | 23 |
| lvm-inv-thin-017 | 23 |
| lvm-inv-thin-020 | 23 |
| lvm-inv-thin-021 | 23 |
| lvm-inv-thin-021-2 | 23 |
| lvm-inv-thin-024 | 23 |
| lvm-inv-thin-041 | 23 |
| lvm-inv-vdo-160 | 23 |
| lvm-mirror-written | 23 |
| lvm-raid-written-3 | 23 |
| lvm-text-added | 23 |
| lvm-text-group-written-3 | 23 |
| lvm-thin-edited | 23 |
| lvm-thin-merging | 23 |
| lvm-writecache-written | 23 |
| lvm-integrity-edited | 22 |
| lvm-integrity-kernel-sb | 22 |
| lvm-integrity-keys | 22 |
| lvm-inv-cache-001 | 22 |
| lvm-inv-cache-030 | 22 |
| lvm-inv-lv-005 | 22 |
| lvm-inv-lv-021 | 22 |
| lvm-inv-lv-048 | 22 |
| lvm-inv-text-016 | 22 |
| lvm-inv-thin-108 | 22 |
| lvm-mirror-edited | 22 |
| lvm-mirror-logs | 22 |
| lvm-missing-returned | 22 |
| lvm-old-lvm2-2-02-111 | 22 |
| lvm-pvmove-running | 22 |
| lvm-raid-far-missing | 22 |
| lvm-raid-reshape-raid10 | 22 |
| lvm-refused-copies | 22 |
| lvm-refused-reshape | 22 |
| lvm-thin-edited-2 | 22 |
| lvm-thin-flagged | 22 |
| lvm-headers-edited-4 | 21 |
| lvm-headers-written-2 | 21 |
| lvm-headers-written-3 | 21 |
| lvm-integrity-inline | 21 |
| lvm-integrity-split | 21 |
| lvm-integrity-text | 21 |
| lvm-integrity-written-1 | 21 |
| lvm-inv-cache-010 | 21 |
| lvm-inv-mda-037 | 21 |
| lvm-inv-thin-001 | 21 |
| lvm-inv-thin-015 | 21 |
| lvm-inv-vdo-004-1 | 21 |
| lvm-mirror-partial | 21 |
| lvm-mirror-segments | 21 |
| lvm-old-lvm2-2-00-15 | 21 |
| lvm-old-lvm2-2-03-05 | 21 |
| lvm-raid-failed-leg | 21 |
| lvm-raid-far | 21 |
| lvm-raid-reshape-cut | 21 |
| lvm-raid-reshape-offset | 21 |
| lvm-refused-thin | 21 |
| lvm-snap-sizes | 21 |
| lvm-text-edited-5 | 21 |
| lvm-thin-unsent | 21 |
| lvm-headers-edited-2 | 20 |
| lvm-headers-edited-6 | 20 |
| lvm-integrity-refused | 20 |
| lvm-integrity-written-2 | 20 |
| lvm-inv-integ-001 | 20 |
| lvm-inv-integ-001-1 | 20 |
| lvm-inv-integ-009 | 20 |
| lvm-inv-integ-020 | 20 |
| lvm-inv-integ-021 | 20 |
| lvm-inv-integ-024 | 20 |
| lvm-inv-integ-025 | 20 |
| lvm-inv-integ-026 | 20 |
| lvm-inv-integ-029 | 20 |
| lvm-inv-integ-029-1 | 20 |
| lvm-inv-integ-029-2 | 20 |
| lvm-inv-lv-001 | 20 |
| lvm-inv-lv-001-1 | 20 |
| lvm-inv-lv-002 | 20 |
| lvm-inv-lv-002-1 | 20 |
| lvm-inv-lv-004 | 20 |
| lvm-inv-lv-004-1 | 20 |
| lvm-inv-lv-011 | 20 |
| lvm-inv-lv-014 | 20 |
| lvm-inv-lv-014-1 | 20 |
| lvm-inv-lv-018 | 20 |
| lvm-inv-lv-026 | 20 |
| lvm-inv-lv-030 | 20 |
| lvm-inv-lv-036 | 20 |
| lvm-inv-mda-002 | 20 |
| lvm-inv-mda-005 | 20 |
| lvm-inv-mda-008 | 20 |
| lvm-inv-mda-020 | 20 |
| lvm-inv-mda-034 | 20 |
| lvm-inv-pv-001 | 20 |
| lvm-inv-pv-004 | 20 |
| lvm-inv-pv-004-1 | 20 |
| lvm-inv-pv-006 | 20 |
| lvm-inv-pv-008 | 20 |
| lvm-inv-pv-019-1 | 20 |
| lvm-inv-raid-027 | 20 |
| lvm-inv-seg-006 | 20 |
| lvm-inv-seg-006-1 | 20 |
| lvm-inv-seg-024 | 20 |
| lvm-inv-seg-024-1 | 20 |
| lvm-inv-seg-029 | 20 |
| lvm-inv-seg-042-2 | 20 |
| lvm-inv-seg-057 | 20 |
| lvm-inv-seg-065 | 20 |
| lvm-inv-seg-082 | 20 |
| lvm-inv-text-001 | 20 |
| lvm-inv-text-003 | 20 |
| lvm-inv-text-004-1 | 20 |
| lvm-inv-text-007 | 20 |
| lvm-inv-text-008 | 20 |
| lvm-inv-text-009-2 | 20 |
| lvm-inv-text-010 | 20 |
| lvm-inv-text-011 | 20 |
| lvm-inv-text-012 | 20 |
| lvm-inv-text-013 | 20 |
| lvm-inv-thin-006 | 20 |
| lvm-inv-thin-008 | 20 |
| lvm-inv-thin-072 | 20 |
| lvm-inv-vg-001 | 20 |
| lvm-inv-vg-002 | 20 |
| lvm-inv-vg-002-1 | 20 |
| lvm-inv-vg-006 | 20 |
| lvm-inv-vg-006-1 | 20 |
| lvm-inv-vg-009 | 20 |
| lvm-inv-vg-010 | 20 |
| lvm-snap-invalid | 20 |
| lvm-snap-written | 20 |
| lvm-headers-written-4 | 19 |
| lvm-integrity-internal | 19 |
| lvm-integrity-mode | 19 |
| lvm-inv-cache-064-1 | 19 |
| lvm-inv-integ-014 | 19 |
| lvm-inv-integ-015 | 19 |
| lvm-inv-integ-019 | 19 |
| lvm-inv-integ-047 | 19 |
| lvm-inv-mda-011 | 19 |
| lvm-inv-mda-012 | 19 |
| lvm-inv-mda-013 | 19 |
| lvm-inv-mda-035 | 19 |
| lvm-inv-mirror-002 | 19 |
| lvm-inv-raid-052 | 19 |
| lvm-inv-raid-062 | 19 |
| lvm-inv-raid-090 | 19 |
| lvm-inv-raid-113 | 19 |
| lvm-inv-raid-115 | 19 |
| lvm-inv-seg-061 | 19 |
| lvm-inv-snap-005 | 19 |
| lvm-inv-snap-022 | 19 |
| lvm-inv-snap-022-1 | 19 |
| lvm-inv-snap-022-3 | 19 |
| lvm-inv-snap-023-1 | 19 |
| lvm-inv-snap-023-2 | 19 |
| lvm-inv-snap-039 | 19 |
| lvm-inv-text-004 | 19 |
| lvm-inv-text-005-1 | 19 |
| lvm-inv-text-017 | 19 |
| lvm-inv-thin-005 | 19 |
| lvm-raid-reshape-stripes | 19 |
| lvm-text-group-written-4 | 19 |
| lvm-thin-foreign | 19 |
| lvm-writecache-edited | 19 |
| lvm-writecache-start | 19 |
| lvm-integrity-large | 18 |
| lvm-inv-cache-012 | 18 |
| lvm-inv-cache-013-2 | 18 |
| lvm-inv-integ-003-1 | 18 |
| lvm-inv-integ-037 | 18 |
| lvm-inv-mda-001 | 18 |
| lvm-inv-mda-036 | 18 |
| lvm-inv-mirror-001 | 18 |
| lvm-inv-pv-011 | 18 |
| lvm-inv-raid-037 | 18 |
| lvm-inv-raid-049 | 18 |
| lvm-inv-raid-060-1 | 18 |
| lvm-inv-raid-062-1 | 18 |
| lvm-inv-raid-068 | 18 |
| lvm-inv-raid-089 | 18 |
| lvm-inv-raid-091-1 | 18 |
| lvm-inv-raid-117 | 18 |
| lvm-inv-snap-016 | 18 |
| lvm-inv-snap-038 | 18 |
| lvm-inv-thin-004 | 18 |
| lvm-inv-thin-013 | 18 |
| lvm-inv-thin-018 | 18 |
| lvm-old-linux-4-8 | 18 |
| lvm-raid-large-region | 18 |
| lvm-refused-groups | 18 |
| lvm-refused-groups-2 | 18 |
| lvm-refused-segments | 18 |
| lvm-snap-edited-2 | 18 |
| lvm-text-edited-2 | 18 |
| lvm-text-edited-3 | 18 |
| lvm-text-edited-4 | 18 |
| lvm-text-pv-written-1 | 18 |
| lvm-text-written-2 | 18 |
| lvm-headers-edited-3 | 17 |
| lvm-inv-cache-002 | 17 |
| lvm-inv-label-002 | 17 |
| lvm-inv-label-007 | 17 |
| lvm-inv-lv-032 | 17 |
| lvm-inv-mda-004 | 17 |
| lvm-inv-mirror-003 | 17 |
| lvm-inv-mirror-004 | 17 |
| lvm-inv-mirror-005 | 17 |
| lvm-inv-mirror-006 | 17 |
| lvm-inv-mirror-007 | 17 |
| lvm-inv-mirror-007-1 | 17 |
| lvm-inv-mirror-008 | 17 |
| lvm-inv-mirror-019 | 17 |
| lvm-inv-mirror-033 | 17 |
| lvm-inv-mirror-033-1 | 17 |
| lvm-inv-mirror-034 | 17 |
| lvm-inv-raid-009-1 | 17 |
| lvm-inv-raid-009-2 | 17 |
| lvm-inv-raid-021 | 17 |
| lvm-inv-raid-039 | 17 |
| lvm-inv-raid-060 | 17 |
| lvm-inv-raid-091 | 17 |
| lvm-inv-raid-093 | 17 |
| lvm-inv-raid-116 | 17 |
| lvm-inv-seg-061-1 | 17 |
| lvm-inv-snap-009 | 17 |
| lvm-inv-snap-009-1 | 17 |
| lvm-inv-snap-010 | 17 |
| lvm-inv-snap-013 | 17 |
| lvm-inv-snap-014-1 | 17 |
| lvm-inv-snap-018 | 17 |
| lvm-inv-snap-020 | 17 |
| lvm-inv-snap-020-1 | 17 |
| lvm-inv-snap-026 | 17 |
| lvm-inv-thin-011 | 17 |
| lvm-inv-thin-014 | 17 |
| lvm-inv-vdo-002 | 17 |
| lvm-inv-vdo-004 | 17 |
| lvm-old-vdo-6-1-0-61-refused | 17 |
| lvm-raid-interrupted | 17 |
| lvm-refused-added | 17 |
| lvm-seg-edited | 17 |
| lvm-text-keys | 17 |
| lvm-headers-edited-1 | 16 |
| lvm-headers-written-1 | 16 |
| lvm-headers-written-5 | 16 |
| lvm-inv-label-003 | 16 |
| lvm-inv-raid-029 | 16 |
| lvm-inv-raid-048 | 16 |
| lvm-inv-raid-050 | 16 |
| lvm-inv-raid-063 | 16 |
| lvm-inv-raid-094 | 16 |
| lvm-inv-raid-095 | 16 |
| lvm-inv-snap-012 | 16 |
| lvm-inv-snap-015 | 16 |
| lvm-inv-thin-022 | 16 |
| lvm-inv-wcache-003 | 16 |
| lvm-inv-wcache-007 | 16 |
| lvm-inv-wcache-008 | 16 |
| lvm-inv-wcache-011 | 16 |
| lvm-inv-wcache-014 | 16 |
| lvm-inv-wcache-014-3 | 16 |
| lvm-inv-wcache-024 | 16 |
| lvm-old-lvm2-2-02-05-tags | 16 |
| lvm-old-lvm2-2-02-117-raid10 | 16 |
| lvm-text-added-2 | 16 |
| lvm-inv-label-005 | 15 |
| lvm-inv-mda-009 | 15 |
| lvm-inv-mirror-009 | 15 |
| lvm-inv-pv-021-2 | 15 |
| lvm-inv-pv-023 | 15 |
| lvm-inv-pv-024 | 15 |
| lvm-inv-raid-012 | 15 |
| lvm-inv-seg-029-1 | 15 |
| lvm-inv-wcache-005-1 | 15 |
| lvm-inv-wcache-006 | 15 |
| lvm-inv-wcache-050 | 15 |
| lvm-label-4k-sectors | 15 |
| lvm-names-twice | 15 |
| lvm-old-lvm2-2-02-05 | 15 |
| lvm-refused-takeover | 15 |
| lvm-text-next-free | 15 |
| lvm-headers-partitioned | 14 |
| lvm-headers-tiny | 14 |
| lvm-inv-label-009-1 | 14 |
| lvm-inv-lv-015 | 14 |
| lvm-inv-mda-003 | 14 |
| lvm-inv-mda-009-1 | 14 |
| lvm-inv-pv-012 | 14 |
| lvm-inv-pv-019 | 14 |
| lvm-inv-pvhdr-003 | 14 |
| lvm-inv-seg-007 | 14 |
| lvm-inv-vg-019 | 14 |
| lvm-inv-wcache-004 | 14 |
| lvm-inv-wcache-005 | 14 |
| lvm-inv-wcache-009 | 14 |
| lvm-inv-wcache-051 | 14 |
| lvm-raid-journal | 14 |
| lvm-seg-error | 14 |
| lvm-inv-lv-003 | 13 |
| lvm-inv-lv-019 | 13 |
| lvm-inv-pvhdr-031 | 13 |
| lvm-inv-seg-073 | 13 |
| lvm-seg-far | 13 |
| lvm-inv-seg-005 | 12 |
| lvm-inv-seg-013 | 12 |
| lvm-inv-seg-074 | 12 |
| lvm-inv-seg-081 | 12 |
| lvm-headers-unused | 9 |
| lvm-inv-mda-014 | 6 |
| lvm-inv-text-005 | 6 |
| lvm-inv-mda-024 | 4 |
| lvm-inv-text-006 | 4 |
| lvm-inv-mda-007 | 3 |
| lvm-inv-pvhdr-006 | 3 |
| lvm-inv-label-001 | 1 |
| lvm-inv-label-008 | 1 |

## Uncovered forms with a case rule (the next gap fixtures)

Writer-produced first; each line: id, origin, scope, rule, form.


## Uncovered forms without a case rule (0)

These need a fixture built for them whose log introduces them (or a richer tally).

