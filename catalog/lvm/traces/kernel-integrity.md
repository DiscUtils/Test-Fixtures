# Writer trace: kernel dm-integrity (what is stored, when, in what order)

Tag: linux v7.3. `DI` = `linux:drivers/md/dm-integrity.c`. lvm2 side (table line, text metadata, lvcreate/lvconvert) is in `lvm2-integrity.md`, open-time checks and replay selection in `reader-integrity.md`; neither is repeated. Line numbers are function starts or approximate within the function. All multi-byte on-disk values are little-endian.

**lvm2 default variant:** mode J (B with `--raidintegritymode bitmap`), separate meta_dev (imeta LV), internal_hash crc32c, tag 4, block 512..4096, `recalculate` on creation; no keys, no journal MAC or encryption, no fix_hmac, no discard unless `allow_discards`. FIXED_PADDING is not set with meta_dev.

## Sites covered
| site(s) | section |
|---|---|
| `SB_MAGIC`, `SB_VERSION_1`, `SB_FLAG_*`, `SALT_SIZE` | Superblock |
| `DEFAULT_INTERLEAVE_SECTORS`, `MIN/MAX_LOG2_INTERLEAVE_SECTORS`, `metadata_run_padding` | Superblock, Tag area |
| `JOURNAL_BLOCK_SECTORS`, `JOURNAL_ENTRY_ROUNDUP`, `calculate_journal_section_size`, `journal_entry_size`, `journal_entry_tag`, `journal_entry_is_inprogress` | Journal layout |
| `JOURNAL_MAC_PER_SECTOR`, `section_mac`, `rw_section_mac` | Journal MAC |
| `N_COMMIT_IDS` | Commit ids |
| `dm_integrity_postsuspend` | Clean stop |
| `DEFAULT_SECTORS_PER_BITMAP_BIT`, `BITMAP_BLOCK_SIZE`, `BITMAP_OP_SET`, `bitmap_flush_work` | Bitmap mode |
| `recalculating` | Recalculation |

## Superblock
Where: 8 sectors (4096 B) at `ic->start` of the meta device (else data device). Every write is the whole 4096 bytes; `sb_set_version` runs first (`DI:546 sync_rw_sb`, `DI:488`). The FUA writes are at format, resume and clean stop; recalculation progress is a plain write. No checksum (HMAC only with journal_mac + FIXED_HMAC, last digest-size bytes of sector 0).

Writers of the superblock, in life order:
1. **Format** (`DI:4809 dm_integrity_ctr`, `should_write_sb`): 4096 bytes all zero on disk -> `initialize_superblock` (`DI:4281`); after the ctr has added `recalculate` flags and the bitmap bit size: `init_journal(all sections, seq 0)`, then superblock FUA. So a table that was loaded but never resumed already leaves a formatted superblock and journal. Not in mode R.
2. **Resume** (`DI:3891`): re-reads the superblock. Writes (FUA) when (a) RECALCULATING set in memory by the ctr (table `recalculate` on an existing superblock) or DISCARD_KEYED is missing on disk; (b) `provided_data_sectors` differs from the computed value (device grown or shrunk); (c) DIRTY_BITMAP found set (one write after handling it); (d) DIRTY_BITMAP clear and mode B (sets it). `recalc_sector > provided_data_sectors` is clipped and written.
3. **Recalculation** (`recalc_write_super`, `DI:3175`).
4. **Clean stop** (`DI:3813`): mode B only. Modes J and D write no superblock there (apart from the recalculation worker being drained).

The ctr alone writes nothing into an existing superblock. After any fatal error (`ic->failed`) journal, tag and recalculation writes are skipped.

| off | size | field | first write (format) | updates | clean stop | crash |
|---|---|---|---|---|---|---|
| 0 | 8 | magic "integrt\0" | constant | never | same | same |
| 8 | 1 | version | derived from flags and mode | recomputed on every write | B: stays 3; J: not rewritten | as last written |
| 9 | 1 | log2_interleave_sectors | meta_dev: 0; else fls(interleave) clamped 3..31 (default 15) | never | | |
| 10 | 2 | integrity_tag_size | table tag size | never | | |
| 12 | 4 | journal_sections | requested journal_sectors / section sectors (min 1), lowered until it fits with meta_dev; mode I 0 | never | | |
| 16 | 8 | provided_data_sectors | see below | resume, on size change | | |
| 24 | 4 | flags | see below | resume, recalc, stop | B: DIRTY_BITMAP cleared | DIRTY_BITMAP stays in B |
| 28 | 1 | log2_sectors_per_block | ffs(block/512), 0..3 | never | | |
| 29 | 1 | log2_blocks_per_bitmap_bit | computed (also in mode J) | resume: mode B only | kept | |
| 30 | 2 | pad | 0 | never | | |
| 32 | 8 | recalc_sector | 0 | recalc worker, resume | J: written when the worker drains | up to 16 chunks behind |
| 40 | 8 | pad2 | 0 | never | | |
| 48 | 16 | salt | 16 random bytes only with fix_hmac and a hash/MAC, else 0 | never | | |
| 64 | 4032 | zero | zero | never written by the driver | | |

Version (first match): DISCARD_KEYED 7; INLINE 6; FIXED_HMAC 5; FIXED_PADDING 4; mode B or DIRTY_BITMAP 3; meta_dev or RECALCULATING 2; else 1. lvm2: J 2, B 3; a volume switched B -> J is rewritten as 2 only on the next superblock write (at that resume if DIRTY_BITMAP was set; after a clean B stop it stays 3 until something writes).

Flags: 0x1 HAVE_JOURNAL_MAC (format only); 0x2 RECALCULATING (ctr/resume; **never cleared by the kernel**: no code clears it, so a finished recalculation leaves it set with `recalc_sector = provided_data_sectors`); 0x4 DIRTY_BITMAP (set at mode B resume; cleared at mode B clean stop, or by a J/D resume that found it); 0x8 FIXED_PADDING (format, only without meta_dev and with fix_padding); 0x10 FIXED_HMAC (format); 0x20 INLINE (format, mode I); 0x40 DISCARD_KEYED (format, or ORed at resume; never cleared).

`provided_data_sectors`: meta_dev: data device size rounded down to the block; internal: largest sum of powers of two (>= 8 sectors) whose layout fits.

## Journal layout
Present in modes J, D, B (not R, I). Starts at sector `start + 8`; `journal_sections` sections of `journal_section_sectors`, contiguous.
- Entry size = roundup(8 + 8*spb + tag_size, 8) **bytes** (`DI:4197`); spb = sectors per block. Entries per sector = 504 / size (496 / size with journal MAC). Entries per section = 8 * that. Section sectors = entries * spb + 8. 512 B blocks, tag 4: 24 B, 168 entries, 176 sectors. 4096 B blocks, tag 4: 8+64+4 = 76 -> 80 B, 6 per sector, 48 entries, 392 sectors.
- Section = 8 metadata sectors, then entries * spb data sectors. Data of entry n is at section sector 8 + n*spb.
- **Entry n is in metadata sector n % 8, at byte (n / 8) * entry_size** (`access_journal_entry`, `DI:768`): entries are interleaved across the 8 sectors, not sequential.
- Every one of the section's sectors, metadata and data, ends with an 8-byte commit id at offset 504.
- Without journal MAC, entries may occupy bytes 496..503 (the `mac` field); only the last 8 bytes are reserved.

Entry (within the sector):
| off | size | field |
|---|---|---|
| 0 | 8 | `u.sector`: target logical 512-byte sector. High word (bytes 4..7) 0xFFFFFFFF = unused; 0xFFFFFFFE = in progress |
| 8 | 8*spb | `last_bytes[spb]`: the original bytes 504..511 of each data sector (that slot in the journal copy holds the commit id) |
| 8+8*spb | tag_size | tag (internal hash of the block; without internal hash the caller's integrity payload, zero if none) |
| rest | | roundup padding (zero from init) |

Unused entries: only the high word is set to 0xFFFFFFFF; after `init_journal` the other entry bytes are zero. "In progress" is an in-memory state while data is copied; `integrity_commit` waits for it to end before writing, so the driver does not commit it to disk.

## Commit ids
`base[seq] ^ ((u64)section << 32 ^ sector_in_section)`; base = 0x1111111111111111, 0x2222…, 0x3333…, 0x4444… (4 sequences). `seq` advances to the next (mod 4) when a commit passes the last section (`integrity_commit`, `DI:2897`). Format writes seq 0 everywhere.

## Journal MAC (not lvm2)
`section_mac` (`DI:793`) digests: with FIXED_HMAC the 16-byte salt and le64 section number; then only the 8-byte `u.sector` of every entry (not data, last_bytes or tags). Result cut or zero-padded to 64 bytes; `rw_section_mac` (`DI:863`) stores bytes 8j..8j+7 at offset 496 of metadata sector j (j = 0..7). Computed just before the section is written (commit or `init_journal`); checked only on replay, mismatch is an I/O error "journal mac". With journal_crypt the sections are encrypted on the way out (`encrypt_journal`, `DI:1035`: XOR keystream or per-section cipher), MAC first; not traced further.

## Journal write path (mode J)
1. Write bio (`DI:2352 dm_integrity_map_continue`, `DI:2209 __journal_read_write`): entries reserved at `free_section/free_section_entry` and marked in progress; data copied to the journal data sectors **in memory**; `last_bytes` saved; tag computed (tag = H(salt if FIXED_HMAC, le64 sector, block data), truncated or zero-padded to tag_size); sector written into the entry last. The bio completes now: nothing is on disk.
2. Commit (`integrity_commit`, `DI:2897`), triggered by: the autocommit timer (`commit_time`, default 10000 ms), free entries <= threshold = journal_entries*(100 - watermark)/100 (watermark 50), a flush or FUA bio. A partly filled section is padded (remaining entries stay unused). Commit ids stamped on all sectors of the sections, MACs, then the sections written to the journal with FUA. Data and tag areas are not yet touched. Flush/FUA bios complete after this.
3. Writeback (`integrity_writer` -> `do_journal_write`, `DI:2996`), when free entries <= threshold, at stop, or before a discard that overlaps journalled data: per entry, commit-id slots restored from `last_bytes`, tags written to the tag area (bufio), data copied to its home sectors (adjacent entries merged), older entries for a sector that has a newer committed copy skipped; then tag buffers and data device flushed. **Entries are marked unused in memory only**: on disk a written-back section still looks used until it is reused or re-initialised.

Entries are reused when the writer frees the sections; the next commit overwrites them with the current sequence.

## Modes D and B data path (D not lvm2)
Data goes straight to the data device; tags are computed and put into bufio in parallel (`integrity_metadata`, `DI:1946`), flushed by commit (timer after writes, flush, stop: `dm_integrity_flush_buffers` issues a data device flush, writes the dirty tag buffers, then waits for the flush). The journal is never used for entries. A crash in D leaves data and tags possibly inconsistent; B covers it with the bitmap.

## Tag area
- meta_dev: linear, starts at `start + 8 + journal_sections*section_sectors`; tag of block b at byte b*tag_size; rounded up to the bufio size (128 sectors default, halved down to 8 if needed).
- Internal: per area a of 2^log2_interleave sectors, tags at `initial + a*(interleave + metadata_run)`, data right after; metadata_run = roundup(tag_size * blocks per area, 4096 B with FIXED_PADDING, else 128 KiB) / 512 (`DI:4213`).
- `dm_integrity_rw_tag` (`DI:1420`) rewrites a buffer only where bytes differ. Never-written tags stay as the device had them (zero on a wiped imeta LV).
- Discard (`allow_discards`, internal hash; `integrity_metadata`): tags of the range filled with 0xf6 (keyed discard: H(salt if FIXED_HMAC, sector) with no data), written and flushed **before** the data discard is submitted. Mode J first drains journal entries overlapping the range.

## Bitmap mode (B)
On disk: the first `n_bitmap_blocks` 4096-byte blocks of the journal area (`start + 8 + 8*i` sectors). Bit k = bytes k/8, bit k%8 (LSB first on little-endian hosts); it covers 2^(log2_spb + log2_blocks_per_bitmap_bit) sectors (default 32768 sectors = 16 MiB; raised until the device's bits fit in the journal area). `n_bitmap_blocks = ceil(bits/32768)`.
- Set: a write to a region not yet marked is queued; `bitmap_block_work` (`DI:3489`) sets the bits, writes that 4096-byte block FUA, then lets the data write go.
- Clear: `bitmap_flush_work` (`DI:3542`), `bitmap_flush_interval` (default 10 s) after bits were set: flushes data and tags, clears bits (while RECALCULATING only below `recalc_sector` rounded down to a bit), rewrites all bitmap blocks FUA.
- Resume, DIRTY_BITMAP clear: journal replayed, superblock written with DIRTY_BITMAP, bits 0..N cleared (or set from `recalc_sector` to the end if recalculating), all bitmap blocks written. Only bits for the device are changed; the rest of each block keeps what was in the journal area (init pattern: 0xFF words of unused entries and commit ids), so unused bitmap bytes are not zero.
- Resume, DIRTY_BITMAP set (unclean stop): bitmap read; same bit size and no reset_recalculate: bits kept, and if any is set RECALCULATING + `recalc_sector = 0`; different size: all bits set, new size stored, same flags. Grown device (same size): new bits set first.
- Clean stop: see below; the bitmap area is overwritten by `init_journal`.
- Reboot notifier (`DI:3802`) with no deactivation: flush interval about 10 ms, write completions wait for a bitmap flush; DIRTY_BITMAP **stays set** though the bitmap is mostly clear.

## Recalculation
`integrity_recalc` (`DI:3188`) starts at resume when RECALCULATING and `recalc_sector < provided_data_sectors`. Chunks of up to 32768 sectors (64-bit; also clipped at interleave end without meta_dev): read data, compute tags, write to tag area, then `recalc_sector = end of chunk` in memory. Superblock write every 16th chunk (issued before that chunk is processed, so it records 15 chunks of the current batch), after flushing tag buffers but **not** the data device; and at the end or on suspend. Mode B skips chunks with clear recalc bits (trimming the ends), clears bits as it goes, and queues a bitmap flush. Kernel never clears the flag (above); lvm2 only drops its own `recalculate` key. `reset_recalculate` sets flag and `recalc_sector = 0` at resume. The inline variant (`integrity_recalc_inline`) is mode I, not lvm2.

## Clean stop (`dm_integrity_postsuspend`, `DI:3813`)
Order: stop recalc (writes superblock) and bitmap work; commit; 
- J: write back all committed sections; flush. **Only if something was journalled since resume** (`wrote_to_journal`): `init_journal` over all sections: from the next free section to the end with the current seq, sections before it with the next seq; every sector's bytes 0..503 zeroed (journal data wiped), entries unused, commit ids. Otherwise the journal is left as found, including old used entries after a replay.
- B: flush; `init_journal(all, seq 0)`; DIRTY_BITMAP cleared; superblock FUA.
- D: nothing further.

## Replay and crash states
`replay_journal` (`DI:3624`) picks sections as in `reader-integrity.md`; on acceptance it writes them through `do_journal_write` (tags re-checked against data). If all sections match and mode is J or the journal is empty, the journal is **not** rewritten and appending continues; otherwise all sections are re-initialised with seq `prev(prev(last_used))`, next commit using the following one (`init_journal` in three calls).
| crash point | disk |
|---|---|
| after bio completion, before commit | old data, old tags, journal unchanged |
| during commit | some sectors of a section carry the new commit id: replay stops at that section |
| after commit, before writeback | journal has data+tags; home sectors and tag area old; replay applies |
| during writeback | home sectors partly new; entries still used on disk; replay reapplies |
| B, during writes | DIRTY_BITMAP set, bits set for regions written in the last interval; tags possibly stale there |
| during recalculation | RECALCULATING, `recalc_sector` behind actual progress |

## Read-only functions
`superblock_changed`, `find_commit_seq`, `dm_integrity_check_limits`, `integrity_recheck` (re-reads and verifies, writes no disk metadata), `dm_integrity_status`: reader traces.

## Corrections to other traces
- `lvm2-integrity.md` (first activation, "walks ... then clears RECALCULATING (DI:4010-4030)"): wrong. No code clears `SB_FLAG_RECALCULATING`; only DIRTY_BITMAP is cleared (`DI:3850`, `DI:3985`).
- `reader-integrity.md` ("A clean stop leaves all entries unused"): only if the journal was written since resume (`wrote_to_journal`, `DI:3813`).
- `reader-integrity.md` (recalculation: unaligned bitmap access "rejects"): `block_bitmap_op` (`DI:591`) calls `BUG()`.
- `reader-integrity.md` (journal geometry, `unobserved` overlap of entries and mac bytes): resolved, entries use up to 504 bytes without journal MAC.

## Not traced
`do_crypt`/`xor_journal` keystream construction (journal_crypt, not lvm2); mode I write path (`dm_integrity_map_inline`, not lvm2); `block_bitmap_copy` body. None of these was observed on an image.
