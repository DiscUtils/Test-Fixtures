# Final native MFT pressure observation

Server 2025 Datacenter 26100.33822, ntfs.sys 10.0.26100.1. The single pressure child ended at `disk-full-112` after 26 successful creates. Both copies of FILEs 12–23 stayed byte-identical to their source. This closes the bounded investigation with the 16-versus-24 question unresolved. [Workload and verification commands](../../../../../../tools/dataset/ntfs/pressure.md) · [Earlier controlled observations](../results-26100.33822.md)

| Measurement | Format | Pressure |
|---|---:|---:|
| MFT unnamed data, logical / initialized / allocated bytes | 65,536 / 65,536 / 65,536 | same |
| MFT unnamed bitmap, logical / initialized / allocated bytes | 8 / 8 / 65,536 | 4,104 / 4,104 / 65,536 |
| First eight bitmap bytes in disk order | `ffff00ff3f000000` | `ffff00ffffffffff` |
| Allocated primary FILEs in the 64-record data stream | 30 | 56 |
| Caller-available bytes at first and last guest samples | 1,038,811,136 | 65,536 |
| Free clusters reported by the volume | 15,915 | 65 |

The guest logged creation of `f19-p-0001.bin` through `0026.bin` at slots 38–63 in order. The full file IDs agree with the corresponding on-disk FILE sequences and ordinals. ntfsls confirmed these 26 names and the absence of 0027. FILE 38 backed the 1,038,745,600-byte filler. Independent ntfscat reads of FILEs 39–63 returned the seed bytes `11 22 33`. The logged Open/CreateNew for 0027 failed with HRESULT_FROM_WIN32(ERROR_DISK_FULL). The final live sample reported one caller-available cluster and 65 volume-free clusters. These are different Windows counters. The endpoints establish the refusal, without identifying which internal allocation request failed.

Both nonresident attributes of FILE 0 kept their single 64 KiB runs, unnamed data at LCN 5375 and bitmap at LCN 5374. Independent ntfsinfo, ntfscluster and ntfscat reads showed exactly 4,096 appended zero bitmap bytes. All set bits still refer to records below 64. Every live MFT-valid-length sample was 65,536. The bitmap had room to describe more FILEs than the data stream contained. Its logical growth consumed existing allocation and supplies no evidence of another MFT data extent or an allocated FILE above 63.

On the format-to-pressure edge the primary and mirror both changed meaningfully at 0 (bitmap descriptor), 5 (standard information and directory index attributes), and 9 ($SDS and $SII). Each resulting pair matched in all 1,024 serialized bytes. Neighboring records in groups 0–3, 4–7 and 8–11 changed only in fixup serialization. Newly allocated primaries 38–63 each retained a byte-identical unused mirror template. Primaries 30 and 32–34 also changed while their mirrors stayed stale, as in the earlier format mount-only control. FILEs 12–15 remained allocated, unnamed and without a base link. FILEs 16–23 remained free. Neither side changed a byte at 12–23, and FILE 0 had no attribute list. No low target or control/overwrite fork resulted. [Parent comparison](comparisons/format-to-pressure.txt) · [Archived mount-control comparison](comparisons/archived-control-vs-pressure.txt)

The standalone child was 1,077,936,128 bytes, SHA-256 `bec34fcd3d7d7120da8597f3c951b835d86f3a3402d7b046d6e52ed4aecd4b8c`. Its sealed parent was the reviewed 00-format image, SHA-256 `95fa6b114622b18e3122e1a2ed98e308bf265661b45e11439d7fbdb0d19cce39`. The receipt and job link the images by ID and hash. Clean dismount, clear dirty bit, journal status Clean, serial, partition GUID and 512e/64 KiB/1 KiB geometry agreed. Linux reproduced both Windows inspections from the images with the handoff probe. Independent ntfs-3g 2022.10.3 checked the raw pairs, USA-restored contents and primary bitmap on both exports. Sealing the result reprinted some UTC timestamps with fewer trailing fractional zeros; all timestamp digits with nonzero significance and all other guest fields matched.

The six original JSON files and both derived comparisons are retained here. The transport ZIP contained the same six JSON files byte-for-byte. The existing baseline and workload (Test-Fixtures `f13d63d`) suffice to reproduce setup and measurement-only analysis. The near-full image remains in the original returned output for image-backed re-verification. It demonstrated no new inclusion or exclusion at 12–23 to justify permanent LFS storage or a provider inventory entry.

To reproduce the bitmap check, use the runbook to verify receipts, inspect both images and run the paired comparison with `--ntfs-3g`. Export each partition to a new temporary file with `MirrorInspect IMAGE --export-partition PART.raw`. Run `ntfsinfo -i 0 PART.raw`, `ntfscluster -I 0 PART.raw` and `ntfscat -a 0xb0 -i 0 PART.raw > bitmap`. Check the first eight bytes, total length and every byte after offset 8.
