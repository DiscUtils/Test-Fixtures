# lvm coverage report

Forms contained in a fixture against forms listed (catalog/lvm/checklist.tsv, made by tools/corpus/common/checklist.py). `tally`: a fixture's image satisfies the form's case rule (catalog/lvm/case-rules.tsv); `proven`: a per-case trigger and proof proved it in a fixture; `claimed`: only a build log introduces it.

**Total: 1247 of 1270 forms contained (98%).**

## By kind

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| case | 978 | 955 (98%) | 917 | 0 | 38 | 928 | 50 |
| invariant | 292 | 292 (100%) | 0 | 0 | 292 | 0 | 0 |

## By origin

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| broken | 292 | 292 (100%) | 0 | 0 | 292 | 0 | 0 |
| field-edit | 283 | 281 (99%) | 274 | 0 | 7 | 275 | 8 |
| foreign | 9 | 8 (89%) | 8 | 0 | 0 | 9 | 0 |
| old | 52 | 45 (87%) | 45 | 0 | 0 | 52 | 0 |
| writer | 634 | 621 (98%) | 590 | 0 | 31 | 592 | 42 |

## By scope

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| object | 1199 | 1179 (98%) | 866 | 0 | 313 | 877 | 47 |
| volume | 71 | 68 (96%) | 51 | 0 | 17 | 51 | 3 |

## By area

| | listed | contained | tally | proven | claimed | with a rule | not tallied (`-`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| cache | 105 | 102 (97%) | 77 | 0 | 25 | 80 | 0 |
| cache metadata btree | 1 | 1 (100%) | 0 | 0 | 1 | 0 | 0 |
| integrity | 115 | 115 (100%) | 91 | 0 | 24 | 91 | 9 |
| label | 76 | 73 (96%) | 63 | 0 | 10 | 63 | 3 |
| mda | 84 | 83 (99%) | 65 | 0 | 18 | 66 | 0 |
| mirror | 58 | 58 (100%) | 45 | 0 | 13 | 45 | 1 |
| raid | 158 | 156 (99%) | 119 | 0 | 37 | 119 | 9 |
| seg | 82 | 82 (100%) | 46 | 0 | 36 | 46 | 0 |
| snap | 48 | 48 (100%) | 32 | 0 | 16 | 32 | 1 |
| text | 195 | 194 (99%) | 143 | 0 | 51 | 144 | 4 |
| thin | 125 | 123 (98%) | 92 | 0 | 31 | 94 | 2 |
| vdo | 171 | 161 (94%) | 106 | 0 | 55 | 110 | 19 |
| writecache | 52 | 51 (98%) | 38 | 0 | 13 | 38 | 2 |

## Forms per fixture

| fixture | forms |
|---|---:|
| lvm-layered-targets | 162 |
| lvm-seg-written | 143 |
| lvm-base-three-pvs | 124 |
| lvm-text-keys-2 | 121 |
| lvm-vdo-stacked | 114 |
| lvm-integrity-edited-2 | 111 |
| lvm-layouts-added | 111 |
| lvm-text-written | 107 |
| lvm-cache-written-2 | 105 |
| lvm-cache-chunks | 103 |
| lvm-vdo-thin | 102 |
| lvm-thin-written-2 | 101 |
| lvm-integrity-written-3 | 94 |
| lvm-integrity-journal | 92 |
| lvm-thin-written-4 | 92 |
| lvm-layers-edited-1 | 91 |
| lvm-text-suffixes | 91 |
| lvm-integrity-written-1 | 90 |
| lvm-text-edited-1 | 90 |
| lvm-integrity-written-2 | 89 |
| lvm-raid-written-1 | 89 |
| lvm-thin-written-1 | 89 |
| lvm-integrity-edited | 88 |
| lvm-integrity-kernel-sb | 87 |
| lvm-integrity-keys | 87 |
| lvm-integrity-split | 87 |
| lvm-inv-seg-050 | 87 |
| lvm-raid-layouts | 87 |
| lvm-thin-shapes | 87 |
| lvm-vdo-crashed | 87 |
| lvm-cache-forms | 86 |
| lvm-cache-written-1 | 86 |
| lvm-integrity-discarded | 85 |
| lvm-inv-seg-059 | 85 |
| lvm-inv-thin-037-1 | 85 |
| lvm-old-lvm2-2-02-171 | 85 |
| lvm-vdo-index | 85 |
| lvm-vdo-written-1 | 85 |
| lvm-inv-lv-008 | 84 |
| lvm-inv-seg-054 | 84 |
| lvm-inv-seg-058-1 | 84 |
| lvm-inv-seg-058-2 | 84 |
| lvm-inv-thin-036 | 84 |
| lvm-inv-thin-036-1 | 84 |
| lvm-inv-thin-037 | 84 |
| lvm-inv-thin-038 | 84 |
| lvm-inv-thin-078 | 84 |
| lvm-inv-thin-080 | 84 |
| lvm-inv-thin-080-1 | 84 |
| lvm-inv-thin-114 | 84 |
| lvm-inv-thin-115 | 84 |
| lvm-inv-thin-120 | 84 |
| lvm-vdo-journal-edited | 84 |
| lvm-vdo-settings | 84 |
| lvm-vdo-slabs | 84 |
| lvm-cache-meta | 83 |
| lvm-integrity-refused | 83 |
| lvm-raid-edited-2 | 83 |
| lvm-inv-integ-024 | 82 |
| lvm-inv-integ-025 | 82 |
| lvm-inv-integ-026 | 82 |
| lvm-inv-integ-029 | 82 |
| lvm-inv-integ-029-1 | 82 |
| lvm-inv-integ-029-2 | 82 |
| lvm-inv-seg-058 | 82 |
| lvm-inv-seg-065 | 82 |
| lvm-inv-vdo-050 | 82 |
| lvm-inv-vdo-050-2 | 82 |
| lvm-inv-vdo-100 | 82 |
| lvm-inv-vdo-101 | 82 |
| lvm-inv-vdo-102 | 82 |
| lvm-inv-vdo-102-1 | 82 |
| lvm-inv-vdo-103 | 82 |
| lvm-inv-vdo-155 | 82 |
| lvm-raid-levels | 82 |
| lvm-vdo-base | 82 |
| lvm-vdo-blockmap | 82 |
| lvm-vdo-chapters | 82 |
| lvm-vdo-forms | 82 |
| lvm-vdo-journal-counts | 82 |
| lvm-vdo-mapping-edited | 82 |
| lvm-vdo-written-2 | 82 |
| lvm-inv-integ-001 | 81 |
| lvm-inv-integ-001-1 | 81 |
| lvm-inv-integ-009 | 81 |
| lvm-raid-written-2 | 81 |
| lvm-thin-written-3 | 81 |
| lvm-vdo-added | 81 |
| lvm-vdo-edited-1 | 81 |
| lvm-vdo-high | 81 |
| lvm-vdo-layout | 81 |
| lvm-vdo-states | 81 |
| lvm-vdo-superblock | 81 |
| lvm-vdo-written-3 | 81 |
| lvm-writecache-written | 81 |
| lvm-integrity-mode | 80 |
| lvm-inv-integ-015 | 80 |
| lvm-vdo-edited-2 | 80 |
| lvm-vdo-index-edited | 80 |
| lvm-vdo-threads-refused | 80 |
| lvm-inv-integ-003-1 | 79 |
| lvm-inv-integ-014 | 79 |
| lvm-inv-integ-020 | 79 |
| lvm-inv-integ-021 | 79 |
| lvm-inv-integ-037 | 79 |
| lvm-inv-integ-047 | 79 |
| lvm-inv-seg-064 | 79 |
| lvm-inv-thin-121 | 79 |
| lvm-inv-vdo-019 | 79 |
| lvm-inv-vdo-021 | 79 |
| lvm-inv-vdo-021-1 | 79 |
| lvm-inv-vdo-021-2 | 79 |
| lvm-inv-vdo-057-1 | 79 |
| lvm-inv-vdo-119 | 79 |
| lvm-inv-vdo-169 | 79 |
| lvm-mirror-written | 79 |
| lvm-raid-edited-3 | 79 |
| lvm-vdo-grown | 79 |
| lvm-vdo-index-old | 79 |
| lvm-vdo-slab-sizes | 79 |
| lvm-inv-integ-019 | 78 |
| lvm-inv-vdo-022-1 | 78 |
| lvm-inv-vdo-069 | 78 |
| lvm-inv-vdo-158 | 78 |
| lvm-old-lvm2-2-03-02-refused | 78 |
| lvm-thin-edited-2 | 78 |
| lvm-thin-flagged | 78 |
| lvm-vdo-edited-3 | 78 |
| lvm-vdo-refused | 78 |
| lvm-cache-edited | 77 |
| lvm-inv-vdo-001 | 77 |
| lvm-inv-vdo-006 | 77 |
| lvm-inv-vdo-014-1 | 77 |
| lvm-inv-vdo-020-3 | 77 |
| lvm-inv-vdo-022 | 77 |
| lvm-inv-vdo-022-3 | 77 |
| lvm-inv-vdo-022-4 | 77 |
| lvm-inv-vdo-047 | 77 |
| lvm-inv-vdo-070 | 77 |
| lvm-inv-vdo-071 | 77 |
| lvm-inv-vdo-071-1 | 77 |
| lvm-inv-vdo-072 | 77 |
| lvm-inv-vdo-072-1 | 77 |
| lvm-inv-vdo-162 | 77 |
| lvm-inv-vdo-166 | 77 |
| lvm-raid-takeover | 77 |
| lvm-vdo-readonly | 77 |
| lvm-inv-lv-005 | 76 |
| lvm-inv-lv-021 | 76 |
| lvm-inv-lv-048 | 76 |
| lvm-inv-seg-032-1 | 76 |
| lvm-inv-vdo-017 | 76 |
| lvm-inv-vdo-018 | 76 |
| lvm-inv-vdo-019-1 | 76 |
| lvm-inv-vdo-020 | 76 |
| lvm-inv-vdo-020-1 | 76 |
| lvm-inv-vdo-020-2 | 76 |
| lvm-inv-vdo-055-1 | 76 |
| lvm-inv-vdo-063 | 76 |
| lvm-inv-vdo-063-1 | 76 |
| lvm-inv-vdo-064 | 76 |
| lvm-inv-vdo-165 | 76 |
| lvm-mirror-segments | 76 |
| lvm-old-vdo-6-2-0-35 | 76 |
| lvm-thin-edited | 76 |
| lvm-vdo-new | 76 |
| lvm-inv-cache-082 | 75 |
| lvm-inv-seg-041 | 75 |
| lvm-inv-seg-041-3 | 75 |
| lvm-inv-thin-002 | 75 |
| lvm-inv-thin-003 | 75 |
| lvm-inv-thin-017 | 75 |
| lvm-inv-thin-021 | 75 |
| lvm-inv-thin-024 | 75 |
| lvm-inv-vdo-003 | 75 |
| lvm-inv-vdo-003-1 | 75 |
| lvm-inv-vdo-003-2 | 75 |
| lvm-inv-vdo-005 | 75 |
| lvm-inv-vdo-007-1 | 75 |
| lvm-inv-vdo-007-2 | 75 |
| lvm-inv-vdo-008 | 75 |
| lvm-inv-vdo-008-1 | 75 |
| lvm-inv-vdo-009 | 75 |
| lvm-inv-vdo-114 | 75 |
| lvm-old-vdo-8-1-0-264 | 75 |
| lvm-raid-added | 75 |
| lvm-raid-reshape | 75 |
| lvm-text-group-written-3 | 75 |
| lvm-thin-merging | 75 |
| lvm-vdo-dirty | 75 |
| lvm-cache-flagged | 74 |
| lvm-cache-interrupted | 74 |
| lvm-headers-added | 74 |
| lvm-inv-cache-039-6 | 74 |
| lvm-inv-cache-053 | 74 |
| lvm-inv-raid-002 | 74 |
| lvm-inv-raid-003 | 74 |
| lvm-inv-raid-004 | 74 |
| lvm-inv-raid-004-1 | 74 |
| lvm-inv-raid-004-2 | 74 |
| lvm-inv-raid-054 | 74 |
| lvm-inv-raid-055 | 74 |
| lvm-inv-raid-055-1 | 74 |
| lvm-inv-seg-001 | 74 |
| lvm-inv-seg-002 | 74 |
| lvm-inv-seg-003 | 74 |
| lvm-inv-seg-005-1 | 74 |
| lvm-inv-seg-012 | 74 |
| lvm-inv-seg-033 | 74 |
| lvm-inv-seg-042 | 74 |
| lvm-inv-seg-045 | 74 |
| lvm-inv-seg-046-2 | 74 |
| lvm-inv-seg-046-3 | 74 |
| lvm-inv-seg-047 | 74 |
| lvm-inv-seg-048 | 74 |
| lvm-inv-seg-048-1 | 74 |
| lvm-inv-seg-051 | 74 |
| lvm-inv-thin-020 | 74 |
| lvm-inv-thin-021-2 | 74 |
| lvm-inv-thin-041 | 74 |
| lvm-inv-vdo-022-2 | 74 |
| lvm-inv-vdo-114-1 | 74 |
| lvm-mirror-edited | 74 |
| lvm-inv-cache-003 | 73 |
| lvm-inv-cache-006 | 73 |
| lvm-inv-cache-009 | 73 |
| lvm-inv-cache-009-1 | 73 |
| lvm-inv-cache-013-1 | 73 |
| lvm-inv-cache-027 | 73 |
| lvm-inv-cache-030-1 | 73 |
| lvm-inv-cache-048 | 73 |
| lvm-inv-seg-049 | 73 |
| lvm-inv-seg-052-4 | 73 |
| lvm-inv-seg-053-1 | 73 |
| lvm-inv-vdo-016-1 | 73 |
| lvm-mirror-logs | 73 |
| lvm-inv-cache-007 | 72 |
| lvm-inv-cache-008 | 72 |
| lvm-inv-cache-011 | 72 |
| lvm-inv-cache-013 | 72 |
| lvm-inv-cache-019 | 72 |
| lvm-inv-cache-019-1 | 72 |
| lvm-inv-cache-030 | 72 |
| lvm-inv-cache-037 | 72 |
| lvm-inv-cache-038-1 | 72 |
| lvm-inv-cache-042 | 72 |
| lvm-inv-cache-051 | 72 |
| lvm-inv-cache-051-1 | 72 |
| lvm-inv-cache-072-1 | 72 |
| lvm-inv-cache-074 | 72 |
| lvm-inv-cache-076 | 72 |
| lvm-inv-seg-004 | 72 |
| lvm-inv-seg-052 | 72 |
| lvm-inv-seg-052-3 | 72 |
| lvm-inv-seg-053 | 72 |
| lvm-inv-text-011-1 | 72 |
| lvm-inv-thin-108 | 72 |
| lvm-inv-vdo-015 | 72 |
| lvm-inv-vdo-016 | 72 |
| lvm-thin-foreign | 72 |
| lvm-inv-seg-040 | 71 |
| lvm-inv-vdo-010 | 71 |
| lvm-old-lvm2-2-02-171-refused | 71 |
| lvm-pvmove-running | 71 |
| lvm-sparse-large | 71 |
| lvm-thin-added | 71 |
| lvm-vdo-journal-refused | 71 |
| lvm-headers-slots-2 | 70 |
| lvm-inv-cache-001 | 70 |
| lvm-inv-cache-010 | 70 |
| lvm-missing-replaced | 70 |
| lvm-refused-thin | 70 |
| lvm-thin-unsent | 70 |
| lvm-integrity-text | 69 |
| lvm-inv-thin-001 | 69 |
| lvm-inv-thin-015 | 69 |
| lvm-missing-raid | 69 |
| lvm-old-lvm2-2-02-111 | 69 |
| lvm-refused-reshape | 69 |
| lvm-cache-large-meta | 68 |
| lvm-headers-written-3 | 68 |
| lvm-inv-integ-010 | 68 |
| lvm-inv-thin-008 | 68 |
| lvm-inv-thin-072 | 68 |
| lvm-missing-refused | 68 |
| lvm-old-lvm2-2-02-117 | 68 |
| lvm-raid-reshape-raid10 | 68 |
| lvm-raid-written-3 | 68 |
| lvm-refused-cache | 68 |
| lvm-text-added | 68 |
| lvm-inv-thin-006 | 67 |
| lvm-mirror-partial | 67 |
| lvm-missing-returned | 67 |
| lvm-raid-edited | 67 |
| lvm-raid-reshape-offset | 67 |
| lvm-refused-pvmove | 67 |
| lvm-integrity-inline | 66 |
| lvm-inv-thin-005 | 66 |
| lvm-integrity-internal | 65 |
| lvm-inv-raid-052 | 65 |
| lvm-inv-raid-090 | 65 |
| lvm-inv-vdo-160 | 65 |
| lvm-old-lvm2-2-03-05 | 65 |
| lvm-raid-failed-leg | 65 |
| lvm-raid-far-missing | 65 |
| lvm-segments-striped | 65 |
| lvm-snap-written | 65 |
| lvm-headers-written-2 | 64 |
| lvm-inv-raid-037 | 64 |
| lvm-inv-raid-039 | 64 |
| lvm-mirror-large-log | 64 |
| lvm-raid-reshape-cut | 64 |
| lvm-refused-segments | 64 |
| lvm-headers-edited-2 | 63 |
| lvm-headers-edited-4 | 63 |
| lvm-headers-edited-6 | 63 |
| lvm-headers-written-4 | 63 |
| lvm-inv-raid-089 | 63 |
| lvm-inv-raid-091-1 | 63 |
| lvm-inv-raid-113 | 63 |
| lvm-inv-raid-115 | 63 |
| lvm-raid-far | 63 |
| lvm-raid-reshape-stripes | 63 |
| lvm-headers-edited-3 | 62 |
| lvm-inv-cache-064-1 | 62 |
| lvm-inv-lv-032 | 62 |
| lvm-inv-mirror-003 | 62 |
| lvm-inv-mirror-004 | 62 |
| lvm-inv-mirror-005 | 62 |
| lvm-inv-mirror-006 | 62 |
| lvm-inv-mirror-007 | 62 |
| lvm-inv-mirror-007-1 | 62 |
| lvm-inv-mirror-008 | 62 |
| lvm-inv-mirror-019 | 62 |
| lvm-inv-raid-027 | 62 |
| lvm-inv-raid-060-1 | 62 |
| lvm-inv-raid-062 | 62 |
| lvm-inv-raid-091 | 62 |
| lvm-seg-edited | 62 |
| lvm-headers-written-5 | 61 |
| lvm-inv-cache-013-2 | 61 |
| lvm-inv-mirror-001 | 61 |
| lvm-inv-mirror-002 | 61 |
| lvm-inv-mirror-033 | 61 |
| lvm-inv-mirror-033-1 | 61 |
| lvm-inv-mirror-034 | 61 |
| lvm-inv-raid-049 | 61 |
| lvm-inv-raid-060 | 61 |
| lvm-inv-raid-068 | 61 |
| lvm-old-lvm2-2-02-05-refused | 61 |
| lvm-raid-large-region | 61 |
| lvm-integrity-large | 60 |
| lvm-inv-pv-011 | 60 |
| lvm-inv-raid-009-1 | 60 |
| lvm-inv-raid-093 | 60 |
| lvm-inv-raid-116 | 60 |
| lvm-inv-raid-117 | 60 |
| lvm-inv-vdo-004-1 | 60 |
| lvm-old-linux-4-8 | 60 |
| lvm-snap-sizes | 60 |
| lvm-text-edited-5 | 60 |
| lvm-inv-raid-009-2 | 59 |
| lvm-inv-raid-021 | 59 |
| lvm-inv-raid-048 | 59 |
| lvm-inv-raid-094 | 59 |
| lvm-inv-raid-095 | 59 |
| lvm-inv-text-016 | 59 |
| lvm-raid-interrupted | 59 |
| lvm-refused-copies | 59 |
| lvm-snap-invalid | 59 |
| lvm-headers-edited-5 | 58 |
| lvm-inv-mirror-009 | 58 |
| lvm-inv-raid-050 | 58 |
| lvm-inv-raid-063 | 58 |
| lvm-old-lvm2-2-00-15 | 58 |
| lvm-old-lvm2-2-00-15-refused | 58 |
| lvm-inv-mda-008 | 57 |
| lvm-inv-raid-012 | 57 |
| lvm-inv-seg-061 | 57 |
| lvm-inv-snap-005 | 57 |
| lvm-inv-snap-022 | 57 |
| lvm-inv-snap-022-1 | 57 |
| lvm-inv-snap-022-3 | 57 |
| lvm-inv-snap-023-1 | 57 |
| lvm-inv-snap-023-2 | 57 |
| lvm-inv-snap-039 | 57 |
| lvm-inv-thin-014 | 57 |
| lvm-inv-wcache-014 | 57 |
| lvm-inv-wcache-014-3 | 57 |
| lvm-inv-wcache-024 | 57 |
| lvm-old-lvm2-2-02-117-raid10 | 57 |
| lvm-refused-added | 57 |
| lvm-text-edited-4 | 57 |
| lvm-text-written-2 | 57 |
| lvm-writecache-edited | 57 |
| lvm-writecache-start | 57 |
| lvm-headers-edited-1 | 56 |
| lvm-inv-cache-012 | 56 |
| lvm-inv-lv-004 | 56 |
| lvm-inv-lv-004-1 | 56 |
| lvm-inv-mda-037 | 56 |
| lvm-inv-pv-004 | 56 |
| lvm-inv-pv-004-1 | 56 |
| lvm-inv-vg-002 | 56 |
| lvm-pvmove-atomic | 56 |
| lvm-text-group-written-4 | 56 |
| lvm-text-pv-written-1 | 56 |
| lvm-inv-cache-002 | 55 |
| lvm-inv-lv-001 | 55 |
| lvm-inv-lv-001-1 | 55 |
| lvm-inv-lv-002 | 55 |
| lvm-inv-lv-002-1 | 55 |
| lvm-inv-lv-011 | 55 |
| lvm-inv-lv-014 | 55 |
| lvm-inv-lv-014-1 | 55 |
| lvm-inv-lv-018 | 55 |
| lvm-inv-lv-026 | 55 |
| lvm-inv-lv-030 | 55 |
| lvm-inv-lv-036 | 55 |
| lvm-inv-mda-034 | 55 |
| lvm-inv-pv-001 | 55 |
| lvm-inv-pv-006 | 55 |
| lvm-inv-pv-008 | 55 |
| lvm-inv-pv-019-1 | 55 |
| lvm-inv-seg-006 | 55 |
| lvm-inv-seg-006-1 | 55 |
| lvm-inv-seg-024 | 55 |
| lvm-inv-seg-024-1 | 55 |
| lvm-inv-seg-029 | 55 |
| lvm-inv-seg-042-2 | 55 |
| lvm-inv-seg-057 | 55 |
| lvm-inv-seg-061-1 | 55 |
| lvm-inv-seg-082 | 55 |
| lvm-inv-snap-016 | 55 |
| lvm-inv-snap-026 | 55 |
| lvm-inv-snap-038 | 55 |
| lvm-inv-text-001 | 55 |
| lvm-inv-text-003 | 55 |
| lvm-inv-text-004 | 55 |
| lvm-inv-text-004-1 | 55 |
| lvm-inv-text-005-1 | 55 |
| lvm-inv-text-007 | 55 |
| lvm-inv-text-008 | 55 |
| lvm-inv-text-009-2 | 55 |
| lvm-inv-text-010 | 55 |
| lvm-inv-text-011 | 55 |
| lvm-inv-text-012 | 55 |
| lvm-inv-text-013 | 55 |
| lvm-inv-text-017 | 55 |
| lvm-inv-thin-004 | 55 |
| lvm-inv-vg-001 | 55 |
| lvm-inv-vg-002-1 | 55 |
| lvm-inv-vg-006 | 55 |
| lvm-inv-vg-006-1 | 55 |
| lvm-inv-vg-009 | 55 |
| lvm-inv-vg-010 | 55 |
| lvm-refused-groups-2 | 55 |
| lvm-text-edited-2 | 55 |
| lvm-text-edited-3 | 55 |
| lvm-thin-damaged | 55 |
| lvm-headers-written-1 | 54 |
| lvm-inv-mda-002 | 54 |
| lvm-inv-mda-005 | 54 |
| lvm-inv-mda-020 | 54 |
| lvm-inv-mda-035 | 54 |
| lvm-inv-raid-062-1 | 54 |
| lvm-inv-snap-009-1 | 54 |
| lvm-inv-snap-014-1 | 54 |
| lvm-inv-snap-015 | 54 |
| lvm-inv-thin-013 | 54 |
| lvm-inv-thin-018 | 54 |
| lvm-refused-groups | 54 |
| lvm-text-keys | 54 |
| lvm-inv-mda-011 | 53 |
| lvm-inv-mda-012 | 53 |
| lvm-inv-mda-013 | 53 |
| lvm-inv-snap-013 | 53 |
| lvm-inv-snap-018 | 53 |
| lvm-inv-snap-020 | 53 |
| lvm-inv-snap-020-1 | 53 |
| lvm-inv-thin-011 | 53 |
| lvm-inv-wcache-003 | 53 |
| lvm-inv-wcache-007 | 53 |
| lvm-inv-wcache-008 | 53 |
| lvm-inv-wcache-011 | 53 |
| lvm-old-vdo-6-1-0-61-refused | 53 |
| lvm-refused-writecache | 53 |
| lvm-snap-edited-2 | 53 |
| lvm-inv-mda-036 | 52 |
| lvm-inv-raid-029 | 52 |
| lvm-inv-snap-009 | 52 |
| lvm-inv-snap-010 | 52 |
| lvm-inv-thin-022 | 52 |
| lvm-inv-vdo-002 | 52 |
| lvm-inv-vdo-004 | 52 |
| lvm-inv-wcache-005-1 | 52 |
| lvm-inv-wcache-006 | 52 |
| lvm-inv-wcache-050 | 52 |
| lvm-raid-journal | 52 |
| lvm-refused-takeover | 52 |
| lvm-inv-mda-001 | 51 |
| lvm-text-added-2 | 51 |
| lvm-integrity-plain | 50 |
| lvm-inv-mda-004 | 50 |
| lvm-inv-mda-009 | 50 |
| lvm-inv-snap-012 | 50 |
| lvm-inv-wcache-009 | 50 |
| lvm-old-lvm2-2-02-177 | 50 |
| lvm-inv-label-005 | 49 |
| lvm-inv-mda-009-1 | 49 |
| lvm-inv-pv-023 | 49 |
| lvm-inv-wcache-051 | 49 |
| lvm-names-twice | 49 |
| lvm-old-lvm2-2-02-05-tags | 49 |
| lvm-inv-label-002 | 48 |
| lvm-inv-label-007 | 48 |
| lvm-inv-mda-003 | 48 |
| lvm-inv-pv-012 | 48 |
| lvm-inv-pv-021-2 | 48 |
| lvm-inv-pv-024 | 48 |
| lvm-inv-pvhdr-003 | 48 |
| lvm-inv-seg-029-1 | 48 |
| lvm-inv-wcache-004 | 48 |
| lvm-inv-wcache-005 | 48 |
| lvm-names-foreign | 48 |
| lvm-old-lvm2-2-02-05 | 48 |
| lvm-seg-error | 48 |
| lvm-headers-partitioned | 47 |
| lvm-headers-tiny | 47 |
| lvm-inv-label-003 | 47 |
| lvm-inv-label-009-1 | 47 |
| lvm-inv-lv-015 | 47 |
| lvm-inv-pv-019 | 47 |
| lvm-inv-pvhdr-031 | 47 |
| lvm-inv-seg-005 | 47 |
| lvm-inv-seg-007 | 47 |
| lvm-inv-seg-073 | 47 |
| lvm-inv-vg-019 | 47 |
| lvm-raid-journal-twice | 47 |
| lvm-seg-far | 47 |
| lvm-inv-lv-003 | 46 |
| lvm-inv-lv-019 | 46 |
| lvm-inv-seg-013 | 46 |
| lvm-inv-seg-074 | 44 |
| lvm-inv-seg-081 | 42 |
| lvm-headers-unused | 29 |
| lvm-inv-text-005 | 22 |
| lvm-inv-mda-014 | 21 |
| lvm-inv-mda-024 | 20 |
| lvm-inv-text-006 | 20 |
| lvm-inv-mda-007 | 13 |
| lvm-inv-pvhdr-006 | 9 |
| lvm-inv-label-008 | 3 |
| lvm-inv-label-001 | 1 |

## Uncovered forms with a case rule (the next gap fixtures)

Writer-produced first; each line: id, origin, scope, rule, form.

- LVM-VDO-132 (writer, object) `lvm:vsb.physical_blocks=68719476736`: physical_blocks exactly 2^36 = 68719476736 (MAXIMUM_VDO_PHYSICAL_BLOCKS, 256 TiB) in the super block, the accepted maximum, with a 256 TiB sparse _vdata
- LVM-VDO-133 (writer, object) `lvm:vsb.logical_blocks=1099511627776`: logical_blocks exactly 2^40 = 1099511627776 (MAXIMUM_VDO_LOGICAL_BLOCKS, 4 PiB) in the super block
- LVM-CACHE-243 (old, object) `lvm:csb.formatted & lvm:msm.nr_free_cut>0`: Past form: metadata space map of a cache metadata device written by cache_restore up to v1.0.9, where an index entry for a bitmap holding no allocation has n...
- LVM-CACHE-244 (old, object) `lvm:cmap.hints_zero & lvm:csb.read_misses=9 & lvm:cmap.valid>0`: Past form: cache metadata restored by cache_restore up to v1.3.4 from XML without hints: a zero-filled hint array (hint_root nonzero, policy_hint_size = the ...
- LVM-LV-109 (old, object) `lvm:lv.allocation_policy=next free`: Past form: LV with allocation_policy = "next free"
- LVM-MDA-146 (old, object) `lvm:label.bad_crc>0 & lvm:label.count=0`: Past form: PV written by a big-endian host with wrong CRC32 values (label crc_xl, mda_header checksum_xl, raw_locn checksum of the text)
- LVM-THIN-296 (old, object) `lvm:dsm.nr_free_cut>0 | lvm:tsb.formatted & lvm:msm.nr_free_cut>0`: Past form: space map index nr_free cut to the size of the map in thin metadata written by thin_restore up to v1.0.9: always in the last entry of the data spa...
- LVM-THIN-297 (old, object) `lvm:tsb.formatted & !lvm:tsb.csum_ok & lvm:tbt.nodes>0 & lvm:tbt.csum_bad>=2`: Past form: metadata block checksums computed wrongly by thin_restore up to v1.0.3 on a big-endian host (crc32c crate), so superblock, btree node, index and b...
- LVM-VDO-318 (old, object) `lvm:uds.config_version=06.01`: Past form: UDS index config block version '06.01': 'ALBIC' then '06.01' then 8 u32 (32 bytes, no nonce), as vdo 6.1.0.61 writes it
- LVM-CACHE-089 (foreign, object) `lvm:cmap.depth>=3`: Array btree of the mapping array with three levels (internal root above internal nodes above leaves), needing more than one internal node's worth of leaves
- LVM-VDO-139 (field-edit, object) `lvm:uds.layout_version=7`: UDS index geometry of a volume converted from a non-lvm format (reduced geometry): chapters_per_volume reduced by one, remapped_virtual and remapped_physical...

## Uncovered forms without a case rule (12)

These need a fixture built for them whose log introduces them (or a richer tally).

- LVM-LABEL-008 (writer): 512-byte label on a 4096-byte logical-sector device: the label stays at byte offset sector*512 inside the first 2048 bytes
- LVM-LABEL-027 (writer): PV candidate on an unpartitioned s390 DASD device formatted CDL (dasd_information2_t.format == 2): lvm2 treats the device as partitioned and refuses it as a PV
- LVM-PVHDR-111 (writer): Cloned PV (same pv_uuid on two devices) whose VG text carries device_id_type loop_file and device_id: the duplicate is chosen by device_id
- LVM-RAID-166 (writer): md PPL (partial parity log) on a raid5 member: a 4096-byte ppl_header (512 reserved bytes of 0xff, signature u32, padding u32, generation u64, entries_count ...
- LVM-RAID-296 (writer): dm-raid raid4/5/6 journal whose reclaimed head range, sector 0 included, was discarded (reads as zeros) while live meta blocks follow the discarded range
- LVM-VDO-079 (writer): thread_count_config values at defaults and maxima (MAX_VDO_LOGICAL_ZONES 60, MAX_VDO_PHYSICAL_ZONES 16, MAXIMUM_VDO_THREADS 100); runtime/table parameters, n...
- LVM-VDO-152 (writer): Chapter index page overflow: when the next delta list does not fit a page, or lists remain after the last page, the writer removes every entry of a whole del...
- LVM-VDO-335 (writer): UDS closed chapter index page with a collision entry: a second record name of the same chapter delta list and address is stored as value bits, a delta code o...
- LVM-VDO-337 (writer): UDS record pages of a closed chapter with filler records: each unused (chapter closed early because one zone filled) or deleted slot holds a copy of the last...
- LVM-VDO-338 (writer): UDS index volume that has wrapped (more than 1024 closed chapters): physical chapter 0 holds virtual chapter 1024 and the lowest virtual chapter on disk is n...
- LVM-VDO-347 (field-edit): UDS chapter only partly written at a crash: an index page of the newest chapter still holds its earlier bytes (zero on the first pass) and no index save is v...
- LVM-WCACHE-014 (writer): pmem mode (table mode p, cache device persistent memory): the same superblock and entries are read in place via DAX; lvm2 picks p or s by lv_on_pmem
