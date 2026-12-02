# Native MFT mirror measurements · Server 2025 build 26100.33822

At clean dismount the new root timestamp in FILE 5 and the changed security attributes in FILE 9 appeared byte-for-byte in their mirror slots. The resident overwrite in FILE 38 and the new security index extension in FILE 39 left the mirror slots at their unused baseline images. Both mount-only controls changed live primary metadata above slot 23. Neither control changed any byte of the mirror.

## Capture and integrity

The seven standalone dynamic VHDXs came from the same formatted volume. The format and seed observations each have independent children. All seven have virtual capacity 1,073,741,824 bytes and container length 104,857,600 bytes. NTFS 3.1 volume `0x9C7011B47011965C` occupies sectors 32768–2097023 on GPT partition `49fbb73e-f598-4fa5-9c9a-fbc93cc848a3`. VHDX and guest reported 512/4096-byte logical/physical sectors. The BPB and ntfs-3g gave 65,536-byte clusters, 1,024-byte FILE records and 4,096-byte index blocks. The logical, initialized and allocated mirror lengths were each 65,536 bytes on every image. The primary started at LCN 5375 and the mirror at LCN 1.

Windows Server 2025 Datacenter reported build 26100, update revision 33822, ntfs.sys 10.0.26100.1 and untfs.dll 10.0.26100.33438. Guest dirty queries returned zero before the workload and before dismount. All operations reported success, including flush, dismount and offline. Stored volume flags were 0x0080, with dirty bit 0x0001 clear. All seven unreplayed journal analyses reported `Clean` with zero redo and undo. Capture on the guest spanned 02:44:32–02:45:04 UTC on 2026-12-02.

| Observation | Source | Verified VHDX SHA-256 |
|---|---|---|
| [00 format](win-build26100-512e-64k-00-format-0f436ffd81ae4c21865e876b83904069.mirror.json) | Fresh disk | `95fa6b114622b18e3122e1a2ed98e308bf265661b45e11439d7fbdb0d19cce39` |
| [01 mount control](win-build26100-512e-64k-01-control-5aafeb5b193b495eaaadb4c73c130071.mirror.json) | 00 | `d6b710f9e93525a3c07f0df452560bc605a7901914571eccf916e9f160e7c3e4` |
| [10 root](win-build26100-512e-64k-10-root-0325033322d34bc2a96ae9538a5bbda4.mirror.json) | 00 | `7467270dbc55d7eba445ddfcbd7db7ccbe43a86a1609dfbaefc9ce167ee8843b` |
| [20 security](win-build26100-512e-64k-20-security-d1f5eff52c9e43549e001e1e46ed71dc.mirror.json) | 00 | `ed124a64493b6d2f662ec4607b6951df46da800d45984590c452ae1bad50cff9` |
| [30 seed](win-build26100-512e-64k-30-seed-c95bfcc2cb5746aaab5a90d3cc0953ab.mirror.json) | 00 | `99d6b3c1dbd2443e71715a4ef1cba46b308397b754dcef6db5d9530674680f08` |
| [31 seeded mount control](win-build26100-512e-64k-31-seed-control-2b0c1152fce643a989c89d017ea707f8.mirror.json) | 30 | `a748444c344239beb89ce4302a9f0b2babd0758528391ea344c9e69412361738` |
| [32 ordinary overwrite](win-build26100-512e-64k-32-ordinary-9191d8178b0445f7b1e21669d44321f4.mirror.json) | 30 | `ca8552751a6f4de5096c7a2ffdf721b5ddaa2b8a5bef7e4f2637dd819c0789fc` |

All source IDs and SHA-256 links matched. The seven Windows inspector JSON documents agreed field-for-field with fresh Linux inspections. The original job and result JSONs are preserved. The embedded result in each sealed receipt agreed with the standalone result after accounting for insignificant trailing zeros in UTC fractional seconds. Both transport ZIPs contained byte-identical copies of the loose files. The archive here consists of the seven images and all 28 original JSON documents.

## Changes along the six source-to-child edges

“Used” means the protected sector tails have been restored, the update sequence array (USA) storage masked, and the record trimmed to its declared used length. It includes FILE headers such as the LSN. “Raw” compares all serialized bytes including the USA and trailing slack. The linked tables give header changes, attribute identities, allocation transitions and final primary/mirror equality for every slot. The adjacent JSON files contain the full attribute digests.

| Source → child | Primary raw changes | Primary used changes | Mirror raw changes | Mirror used changes |
|---|---|---|---|---|
| [Format → control](comparisons/format-to-control.txt) | 28–35 | 30, 32–34 | none | none |
| [Format → root](comparisons/format-to-root.txt) | 4–7, 28–35 | 5, 30, 32–34 | 4–7 | 5 |
| [Format → security](comparisons/format-to-security.txt) | 4–11, 28–39 | 5, 9, 30, 32–34, 38–39 | 4–11 | 5, 9 |
| [Format → seed](comparisons/format-to-seed.txt) | 4–11, 28–39 | 5, 9, 30, 32–34, 38 | 4–11 | 5, 9 |
| [Seed → seeded control](comparisons/seed-to-seed-control.txt) | 28–35 | 30, 32–34 | none | none |
| [Seed → ordinary](comparisons/seed-to-ordinary.txt) | 28–39 | 30, 32–34, 38 | none | none |

Every raw change set on these six edges consists of complete aligned groups of four 1,024-byte FILE slots. Of 80 changed primary slot instances, 47 changed only in fixup serialization and 33 changed in used bytes. The mirror counts were 15 and 5 out of 20. No delta was confined to trailing record slack. For example, on the root edge the USA tags of 4–7 each advanced by one on both sides, while only FILE 5 changed after masking. The pattern is consistent with 4 KiB group serialization. Endpoints establish neither physical write size, atomicity, which layer chose the grouping, nor the timing of the mirror copy.

## Workloads compared with their sibling controls

- **FILE 5, root.** The mount control kept the format last-write FILETIME `134406530765458806`. The root workload stored `126256467060000000` (2001-02-03 04:05:06 UTC) in resident `$STANDARD_INFORMATION` on both sides. The primary and mirror matched in all 1,024 bytes. FILEs 4, 6 and 7 changed only in serialization. [Control vs root](comparisons/control-vs-root.json)
- **FILE 9, security.** All 512 distinct DACL replacements succeeded. Reading `$Secure:$SDS` independently with ntfscat found the binary encodings of all 512 requested SIDs on the security child and none on its control. Stream data and initialized length grew from 263,068 to 369,716 bytes, allocation from 327,680 to 393,216. FILE 9 gained a 344-byte resident `$ATTRIBUTE_LIST` and a reorganized `$SII` index root. Its LSN advanced from `0x2061D4` to `0x43122B`. Its mirror followed byte-for-byte. The root FILE also changed on the child that created `f19-acl.bin`. [Control vs security](comparisons/control-vs-security.json)
- **FILE 39, security extension.** The security child set primary bitmap bit 39 and the FILE in-use flag. Its base reference was `0x0009000000000009` (slot 9, sequence 9). In the reverse direction, five entries in FILE 9's attribute list referenced `0x0027000000000027` (slot 39, sequence 39): `$SDH` index root, `$SDH` and `$SII` index allocations, and both index bitmaps. These five attributes were present in FILE 39. The mirror at 39 retained its original unused FILE, clear in-use bit, base reference zero and LSN zero. Record 38 on this branch held the separate ACL workload file. The paired references establish extension ownership independently of a file name. [Security slot deltas](comparisons/format-to-security.json)
- **FILE 38, seed and overwrite.** The seed allocated `f19-target.bin` at slot 38, sequence 38, and also changed root and security metadata. The seeded control preserved the file and its resident bytes. The overwrite retained the full file ID `00000000000000000026000000000026`. Independent reads returned `11 22 33` on the seed and control and `AA BB CC` on the overwrite child. The primary unnamed resident data and standard information changed, and the LSN advanced from `0x404711` to `0x604537`. No mirror byte changed on the overwrite or seeded-control edge. The mirror at 38 was unused throughout. [Control vs seed](comparisons/control-vs-seed.json) · [Seeded control vs ordinary](comparisons/seed-control-vs-ordinary.json)
- **Incidental high metadata.** Both mount-only edges changed used bytes of FILE 30 (`$TxfLog` directory index root), 32 (`$Tops` data attribute), 33 (`$TxfLog.blf` standard information) and 34 (first log container's standard information). All four were live in the source, and their mirror slots were unused and stayed byte-identical. Direct comparison of each workload with its own control eliminated the delta at 30. Slot 32 then differed only in the inspected header fields, including its LSN, with equal attribute summaries. At 33 and 34 timestamps/LSNs distinguished the sibling endpoints. A mount and dismount alone can produce this background activity. [Unseeded control](comparisons/format-to-control.json) · [Seeded control](comparisons/seed-to-seed-control.json)

## Boundary observations

On all seven endpoints, both raw copies matched at 0–23 **and** 40–63. Raw mismatches occupied 24–39. At format, control and root, 24–37 already differed in used content, while 38–39 differed only in fixups. On the security child all 16 mismatches included used content. On seed, seeded control and overwrite only 39 remained a fixup-only mismatch. Endpoint equality at 40–63 also illustrates why counting an equal prefix cannot determine maintenance.

Across all six edges every raw byte of both copies at 12–23 stayed unchanged. Bitmap bits and FILE flags showed **12–15 allocated**, and **16–23 free**. Both groups contained valid, unnamed FILE templates with base reference zero, sequence equal to slot, LSN zero and USA tag one. The primary bitmap began `ff ff 00 ff 3f 00 00 00` on format, control and root. Its fifth byte became `ff` after security and `7f` on the seed branch. Neither allocated equality at 15 nor free equality at 16 or 23 discriminates a 16-slot prefix from a 24-slot prefix.

A four-slot-only writer cannot account for 5 and 9. A writer that follows every changed live record in the initialized 64-slot span cannot account for 30, 32–34, 38 or 39. Following the base of `$Secure` while leaving its live extension stale also rules out copying every segment belonging to a maintained file. A bounded record-number policy, selected base identities, or gating on the prior mirror allocation state all remain compatible here. Under a strictly contiguous prefix model for meaningful changes alone, 9 is the highest demonstrated inclusion and 30 the lowest demonstrated exclusion. Static mismatches at 24–29 do not supply a new source-to-child meaningful change there.

## Reproduction

Use the [runbook](README.md) to build the inspector from the DiscUtils F19 branch. From the Test-Fixtures root run the following with `probe` pointing to MirrorInspect.dll. The independent pass exports one private partition at a time, opens all original images read-only, and checks geometry, mirror lengths, primary bitmap, raw bytes and USA-restored/normalized hashes using ntfs-3g 2022.10.3. All 448 primary/mirror pairs (896 slot observations) passed. The analyzer writes six parent/child and four direct control/workload comparisons. The commands below reproduce the archived comparison files.

~~~bash
dir=dataset/ntfs/mft-mirror/windows-server-2025/512e-64k
work=$(mktemp -d)
python3 -B tools/dataset/ntfs/MirrorInspect/analyze_run.py "$probe" "$dir" "$work/reports" --ntfs-3g
for f in "$dir"/comparisons/*; do cmp "$f" "$work/reports/$(basename "$f")" || exit 1; done
~~~

For focused independent inspection, export the security child's partition to a new file. `ntfsinfo` follows the attribute-list entries and prints the owning inode for each attribute. In the byte dump, each little-endian attribute-list entry contains a 64-bit segment reference at offset 16 and a 16-bit instance at offset 24. Advance by the entry length at offset 4.

~~~bash
dotnet "$probe" "$dir"/*-20-security-*.vhdx --export-partition "$work/security.raw" > "$work/security.json"
ntfsinfo -i 9 "$work/security.raw"
ntfscat -a 0x20 -i 9 "$work/security.raw" | od -Ax -tx1
ntfscat -a 0xb0 -i 0 "$work/security.raw" | od -Ax -tx1
~~~

The source images and capture sidecars are in fixture commit `a3f69e5`. The workload and inspector used for the Windows capture are versioned at `eed52f2`. The provider inventory lists the seven images and their original JSON files. The comparison directory contains derived research results.
