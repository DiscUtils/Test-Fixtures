
## Round 11 coordinator, stopped 2026-12-30 23:41 (5-hour usage 0.89, resets 2026-12-31 02:00+01:00)
Done: nine sets taken (r11/taken.md), judges run for all nine, verdicts applied by set workers (commits listed in .corpus-work/edits/REPORT-11.md, draft, 50 lines); lint-catalog [no-mistake] rule (ce2141410) and names.tsv split-case key (1602ed1b4), both with tests; readers-table hang seconds (d543ca87c).
Left (detail per set in .corpus-work/edits/r11/PENDING.md):
- fat: LABEL-018/-020 rebuild check, lint-fixture hashes, verify-manifest, 25 r10 sure=no rows, WIN win-fat32 / win-fat32-pulled.
- exfat, partitions: WIN items (win-exfat, win-exfat-pulled; win-bare-ntfs VAL case).
- squashfs: cut-off DMG case, own-slug copies COMPRESS-013/-014.
- iso9660: rerun Linux on DMG-VD-032; README counts.
- xfs: sparse-inode-chunk and cut-off disks; VAL-SUPER-007 design refuses.
- udf: build VAL-EXTENT-040, anchor run-out case, r9 contradictions, closing checks.
- ntfs: Windows-server observation of 3 new disks; lint-fixture.
- btrfs: expect.py/readers-table.py change (case held by tally) in tools/corpus/common, with test.
- ext4, lvm: wait for round 9 hand-over, then take, judge (judge/ext4-q.md, lvm-q.md), work.
- r10 tsvs other than fat not yet committed by round 10.
- Final: cross-set lints/verify-manifest, finish REPORT-11.md (<=70 lines). Deadline: nothing new after 2027-01-01 14:00.

## Round 11 coordinator, 2026-12-31 ~05:50
Done: all eleven sets taken and worked (first and second passes; ext4 and lvm one pass each); ext4 and lvm judges and verdicts; shared tools on corpus-shared (lint per-structure magic, class change keeps number, one reader for lvm, POSIX ACL ENOTSUP, observe.py path); REPORT-11.md (52 lines) with per-set left lists and user questions.
Running: cross-set gates (each set's own tools, verify-manifest with the image store); result goes into REPORT-11.md.
Left: see REPORT-11.md "Left" lines per set; r10 tsvs for xfs, udf, iso9660, ntfs not arrived; .claude changes listed there; no worker running.

## 2026-12-31 09:40 coordinator
- Passes 5 and 6 done and committed; REPORT-11.md 61 lines with gates at 09:37 (all 11 sets 0/0 on disks; lint-catalog only lvm round-9 image and ext4 EXTENT-024/-025 limit).
- Next: seventh pass (WORKER-7.md): tools fixes on corpus-shared, lvm VM rebuilds, ext4 small items.

## 2026-12-31 10:25 coordinator
- Seventh pass, audit and ntfs audit fix done and committed. REPORT-11.md complete (69 lines). All 11 sets: lint-fixture and verify-manifest 0 problems on every disk; lint-catalog only lvm-val-missing-refused (question) and ext4 GRD-EXTENT-024/-025 (question).
- Left: only user questions in REPORT-11.md, the .claude changes listed there, and VM/Windows work named there (lvm VDO-042, ntfs pending grd-name-017 Windows read). No worker running.

## 2026-12-31 11:55 coordinator (round 12)
- Done and committed: NOTE-12 rulings and gaps for squashfs, partitions, exfat, fat, xfs, iso9660, btrfs, udf, lvm, ntfs (r12/<fs>.md); tools: expect.py ruling 10, vmjob renamed folders; NOTE-12b items taken in (ntfs GRD-NAME-017 waits for a full Windows server read).
- Running: ext4 VM observe + CHK-FASTCOMMIT-041/XATTR-040/GROUP-036; tools worker NOTE-12c step A (r12/WORKER-2.md).
- Next: NOTE-12c step B per set (r12/WORKER-2.md), then r12-full/ when the coordinator says, then all-set gates and REPORT-12.md (<= 40 lines, new .claude changes only).

## 2026-12-31 (afternoon) coordinator, weekly 0.93
- SIX SETS FREE sent; handover r12-full/handover.md. Tools 204dd6707, df8a05dd1 in all 11 branches.
- NOTE-13 (r12-full/WORKER-13.md): xfs done (1e8c6bb10, 282/191); fat done (a8deba0bf, 942addc37; 141 disks); lvm part 1 (bb04c3c30, 96/112, lvm.progress.md); ext4 parts 1-3 (7726236a7, b4aa886df, 5ba4a0b8b; 68/122, ext4.progress.md); squashfs part 1 (2586a55b2), duplicates running.
- Running at this note: ext4 part 4 (items 2-4, VAL-JOURNAL/CHK-JOURNAL rebuilds), squashfs duplicates.
- Waiting for the owner (REPORT-12): ext4 crypto locked/unlocked lint rule (15 result-differs); fat LFN-006/-022/SFN-010 and squashfs CHK-XATTR-001 cannot be written in the manifest; lvm questions in lvm.done.md:10 (PVHEADER-013 answered by NOTE-12 4: refuses only); .claude: xfs make-plan 4 removed disks, wrong-readers for reworded mistakes.
- Guards with verdict `out` in r13-rules/guards.tsv: no work, list as skipped in <fs>.done.md (WORKER-13.md "## Guards"); not approved, remove nothing.
- squashfs NOTE-13 done (8c450c776, 186 disks). Resume (from about 13:00 on 1 Jan, limit 1.00): lvm.progress.md, ext4.progress.md; then all-set gates over my five, REPORT-12.md (<= 40 lines).
- lvm part 2 (913015579): answer-empty 22->0, scenario-joined 5->0, RAID-061/071 lenient hashes, MDA-019. Left: RAID-066 to DMG needs a rename of lvm-val-missing-raid and .claude/skills/corpus-lvm edits (owner question, REPORT-12); CACHE-028 writeback image (VM); VG-013: one VM observation with lvm2 2.02+clvmd-less view tomorrow, else candidates `open` with its ruling, change point and design noted (NOTE-12c 2).
- lvm parts 3-4 (e42cc10fa, 399e0a4e0): VG-013 stands (lvm2 2.02.177 locking_type=0); CACHE-028 rebuilt as LVM-DMG-CACHE-256 (old disk removed, not published; .claude shows.tsv/recipe still name 028); PVHEADER-014 to candidates, disk removed; MIRROR-012 lenient corrected 83fc0685. 469 cases / 277 disks. Left: THIN-023 retarget, LV-010 path, LV-022 view content, RAID-066 (owner), VDO-056.
- NOTE-14 approved (owner). Brief r12-full/WORKER-14.md (one set at a time, parts of <= 75 min, <fs>.progress14.md). Order: fat (running), squashfs, xfs, lvm, ext4 (after its NOTE-13 part 6, VAL-JOURNAL rebuilds, running). No worker of mine is in the six other trees.

## 2026-12-31 evening, weekly 0.94: what is left per set (resume from about 13:00 on 1 Jan at 1.00)
- fat: NOTE-13 done; NOTE-14 done (ddd60c97e) except 5 Windows reads (windows-todo.tsv, helper) and .claude names (corpus-fat breaks_volume.py, linux-choice.tsv). fault F26 lost its only disk: coordinator.
- squashfs: NOTE-13 done; NOTE-14 part 1 (54806f04f): left the 3 clear back cases (squashfs.progress14.md). F25/F26 lost their only disks: coordinator. .claude: breaks.py names, phase2.py base file.
- xfs: NOTE-13 done (1e8c6bb10); NOTE-14 not started (r12-full/WORKER-14.md).
- lvm: NOTE-13 parts 1-4 (399e0a4e0); left THIN-023, LV-010, LV-022 content, CACHE-256 publish, RAID-066 (owner), VDO-056 (lvm.progress.md); many of these may go with NOTE-14 guards out. NOTE-14 not started.
- ext4: NOTE-13 part 6 done (e58b088c2: 12 journal rebuilds, new 071..082, old disks removed); left: lenient answers of CHK-JOURNAL-079..082 (replayed tree with the logged copy), GROUP-006 rebuild; then NOTE-14 (ext4.progress.md, WORKER-14.md).
- After all five: gates over the five, REPORT-12.md (<= 40 lines; owner questions: ext4 crypto lint rule, LINK-003 folder-wide lenient, fat LFN-006/-022/SFN-010 and squashfs CHK-XATTR-001 not writable, lvm questions in lvm.done.md, VG-013 non-default lvm2 setting, RAID-066 rename, .claude lists from fat/squashfs/xfs/lvm done files).
- Owner: empty folders D:\d\DiscUtils-Test-Fixtures\removed\si144-round-11\ext4 (no files; a worker path slip) are left for you to remove; the safety check refused rmdir.
