# Trace: ext4 driver, encrypted and verity files (fscrypt, fs-verity, tune ioctl for the features)

Writer: `ext4 driver` (reference-writer, reference-reader). Source: `linux` v7.3 only (the older trees v2.6.28, v3.1, v3.16, v5.2 are not in
the cache; no record of this unit asks for an `older:` era, so no past form was traced). Profile: `e2fsprogs:misc/mke2fs.conf.in` v1.47.4.
Marks: `traced` = followed in the code, `documented` = a doc or comment says it, `unobserved` = the code does not settle it (runtime
state, kernel config, allocator, timing, a file not read). The kernel is not run: "the kernel builds" means syscalls on an image made by
another writer (mke2fs, see `mke2fs.md`); fs-level facts that mke2fs/tune2fs/e2fsck own are referenced, not repeated. For extents, quota,
unwritten conversion, zero-out thresholds see `ext4-driver-extents.md`, `ext4-driver-quota.md`.

Pointer abbreviations (all `linux:`): `C`=fs/ext4/crypto.c `V`=fs/ext4/verity.c `IO`=fs/ext4/ioctl.c `I`=fs/ext4/inode.c `S`=fs/ext4/super.c
`A`=fs/ext4/ialloc.c `N`=fs/ext4/namei.c `XA`=fs/ext4/xattr.c `XH`=fs/ext4/xattr.h `OR`=fs/ext4/orphan.c `F`=fs/ext4/file.c `H`=fs/ext4/hash.c
`E`=fs/ext4/ext4.h `FP`=fs/crypto/policy.c `FK`=fs/crypto/keysetup.c `FK1`=fs/crypto/keysetup_v1.c `FN`=fs/crypto/fname.c
`FH`=fs/crypto/hooks.c `FC`=fs/crypto/crypto.c `FB`=fs/crypto/block.c `FR`=fs/crypto/keyring.c `FX`=fs/crypto/fscrypt_private.h
`VE`=fs/verity/enable.c `VO`=fs/verity/open.c `VS`=fs/verity/signature.c `VH`=fs/verity/hash_algs.c `VP`=fs/verity/fsverity_private.h
`UV`=include/uapi/linux/fsverity.h `IV`=include/linux/fsverity.h `UC`=include/uapi/linux/fscrypt.h `UX`=include/uapi/linux/ext4.h.
`MK`=e2fsprogs:misc/mke2fs.c `E4`=e2fsprogs:misc/e4crypt.c.

Not read (named so nothing is claimed from them): `fs/ext4/balloc.c` and mballoc (where blocks land), `fs/ext4/page-io.c` end_io (unwritten
conversion order), generic `__block_write_begin` (zero-fill of new buffers), blk-crypto internals, `fs/verity/verify.c` / `pagecache.c`
(read side), `include/linux/fscrypt.h` inline wrappers, `ext4_orphan_cleanup`, `ext4_setup_super` (mount-time sb fields).

---

## 0. Option map (every key of the options file, and what it does to this writer)

| option key | effect on the ext4 driver | pointer | mark |
|---|---|---|---|
| `mkfs.ext4:-O encrypt` | the whole `FS_IOC_*_ENCRYPTION_*` family answers `-EOPNOTSUPP` without it; `test_dummy_encryption` is refused at mount without it; mount refuses `s_encryption_level != 0` and (bs > PAGE_SIZE) | IO:1816-1857, S:2754-2758, S:4833-4837, S:5138-5147 | traced |
| `mkfs.ext4:-O verity` | `FS_IOC_ENABLE_VERITY`, `FS_IOC_MEASURE_VERITY`, `FS_IOC_READ_VERITY_METADATA` answer `-EOPNOTSUPP` without it; mke2fs additionally refuses verity without extent | IO:1889-1903; `mke2fs.md` 4 (mke2fs.c:2467-2473) | traced |
| `mkfs.ext4:-O extent` | verity needs the file to have `EXT4_INODE_EXTENTS` (else `-EOPNOTSUPP`); new regular files, dirs and non-fast symlinks get EXTENTS only with the feature; ioctl route can set `verity` on an extent-less volume (no guard) | V:133-137, A:1341-1347, IO:1257-1276 | traced |
| `mkfs.ext4:-O stable_inodes` | only gate for `IV_INO_LBLK_64/32` policies (`has_stable_inodes`); also makes `EXT4_IOC_SETFSUUID` refuse (`-EOPNOTSUPP`) | C:231-234, FP:147-153, IO:1220-1224 | traced |
| `mkfs.ext4:-I 128/256` | decides where the encryption context xattr lives: 256 -> in the inode body; 128 -> external xattr block (section 5.4) | XH:107-111, XA:2237-2238, 2265-2266 | traced |
| `mkfs.ext4:-b 4096 / 16384` | policy `log2_data_unit_size` upper bound = `i_blkbits`; verity tree block size must be <= fs block and <= PAGE_SIZE; encrypt refuses mount when bs > PAGE_SIZE | FP:272-278, VO:83-89, S:5138-5147 | traced |
| `mkfs.ext4:-O dir_index` | encrypted directory growth beyond one block converts to htree with the hash taken over the ciphertext name | H:314-343, section 7.3 | traced |
| `-o test_dummy_encryption`, `=v1`, `=v2` | section 6.2 (bare option = **v2** in v7.3) | FP:810-854 | traced |
| `-I 128` (second spelling) | same as `-I 128` above (CRYPT-006) | | |
| `-d` (mke2fs -d, route 1 of VERITY-4000) | not the kernel: `copy_fs_verity` copies a host verity file's tree and descriptor; its layout is mke2fs's (`mke2fs.md` sec. on create_inode); the host's FS_IOC_READ_VERITY_METADATA returns the descriptor **without** its signature (`sig_size` zeroed) | linux:fs/verity/read_metadata.c:107-126, e2fsprogs:misc/create_inode.c:578-693 (grep only, not followed) | traced for the host side only |

Profile defaults the driver inherits (`mke2fs.conf.in` v1.47.4): `[defaults]` blocksize 4096, inode_size 256, `base_features` include `ext_attr`; `ext4` fs_type features `has_journal,extent,huge_file,flex_bg,metadata_csum,metadata_csum_seed,64bit,dir_nlink,extra_isize,orphan_file`; `small` (< 512 MiB) overrides blocksize 1024. Consequences used below: metadata_csum (journal gets CSUM_V3 at mount, S:4146-4163, 4434-4435), orphan_file (orphan add goes to the orphan file inode, OR:127-135), huge_file (s_maxbytes = (2^32-1) << blkbits, S:3467-3495), `ext_attr` already set (so the kernel's `ext4_xattr_update_super_block` is a no-op, XA:849-853).

---

## 1. Ioctl entry and common guards (traced)

| ioctl | feature gate | handler | pointer |
|---|---|---|---|
| `FS_IOC_SET_ENCRYPTION_POLICY` | `encrypt` | `fscrypt_ioctl_set_policy` | IO:1816-1819 |
| `FS_IOC_GET_ENCRYPTION_PWSALT` | `encrypt` (checked inside) | `ext4_ioctl_get_encryption_pwsalt` | IO:1821-1822, C:90-91 |
| `FS_IOC_ADD_ENCRYPTION_KEY`, `REMOVE_...`, `GET_..._POLICY(_EX)`, `GET_ENCRYPTION_NONCE`, `GET_..._KEY_STATUS` | `encrypt` | fscrypt_ioctl_* | IO:1824-1857 |
| `FS_IOC_ENABLE_VERITY` / `MEASURE` / `READ_VERITY_METADATA` | `verity` (RO_COMPAT 0x8000) | fsverity_ioctl_* | IO:1889-1903 |
| `EXT4_IOC_SET_TUNE_SB_PARAM` | none (own checks, section 2) | `ext4_ioctl_set_tune_sb` | IO:1922-1923 |

`s_cop = &ext4_cryptops` is set for every mount regardless of the feature (S:5498); `s_vop = &ext4_verityops` only with `CONFIG_FS_VERITY` (S:5500-5502). `unobserved`: kernel config of the build host (CONFIG_FS_ENCRYPTION, CONFIG_FS_VERITY, CONFIG_FS_VERITY_BUILTIN_SIGNATURES, CONFIG_BLK_INLINE_ENCRYPTION_FALLBACK); fs/crypto selects blk-crypto and its fallback (Kconfig:2-5, 38-40), fs/verity needs PAGE_SHIFT <= 16 (Kconfig:7). Both feature masks are in the kernel's supported sets unconditionally: INCOMPAT ENCRYPT (E:2362), RO_COMPAT VERITY (E:2377); `stable_inodes` is a compat bit outside `EXT4_FEATURE_COMPAT_SUPP` (E:2351-2352), which is fine for compat bits.

---

## 2. `EXT4_IOC_SET_TUNE_SB_PARAM` (feature bits set on a mounted volume: EXT4-CHK-CRYPT-027, EXT4-CHK-CRYPT-027 route 2, VERITY-001 route 2)

**Path:** `__ext4_ioctl` -> `ext4_ioctl_set_tune_sb` (IO:1390) -> `ext4_update_superblocks_fn` (IO:187) -> `ext4_update_primary_sb` + `ext4_update_backup_sb` per group -> callback `ext4_sb_setparams` (IO:1319).

**Guards (all traced):**
| condition | result | pointer |
|---|---|---|
| caller lacks `CAP_SYS_ADMIN` | `-EPERM` | IO:1400 |
| `mount_opts` has no NUL in 64 bytes | `-E2BIG` | IO:1406 |
| `set_flags` has a bit outside `TUNE_OPS_SUPPORTED` | `-EOPNOTSUPP` | IO:1410, 1246-1255 |
| `EXT4_TUNE_FL_FEATURES` together with `EDIT_FEATURES` | `-EINVAL` | IO:1424-1426 |
| `FL_FEATURES` form: masks are derived against the current sb (set = wanted & ~current, clear = ~wanted & current), then `set_flags |= EDIT_FEATURES` | | IO:1428-1448 |
| a set mask outside the supported set, or any clear mask bit (all clear masks are 0) | `-EOPNOTSUPP` | IO:1449-1462, 1257-1276 |
| supported **set** masks: compat `DIR_INDEX`, `STABLE_INODES`; incompat `EXTENTS`, `EA_INODE`, `ENCRYPT`, `CSUM_SEED`, `LARGEDIR`, `CASEFOLD`; ro_compat `LARGE_FILE`, `DIR_NLINK`, `EXTRA_ISIZE`, `PROJECT`, `VERITY` | | IO:1257-1272 |
| already-set bits are filtered out of the set mask | no-op for them | IO:1468-1473 |
| `CASEFOLD` / `DIR_INDEX` extra setup (encoding default, hash seed, def_hash_version) | not used by this unit | IO:1474-1508 |
| read-only mount | `-EROFS` (`mnt_want_write_file`) | IO:1525 |
| online resize running | `-EBUSY` | IO:204-209 |
| a backup sb with `metadata_csum` and a wrong checksum | that backup is skipped (error logged; `-EFSBADCRC` is ignored by the group loop) | IO:149-155, 244-248 |

**Defaults:** none; the caller supplies the masks. **No** check that `verity` needs `extent`, that `encrypt` agrees with block size vs PAGE_SIZE (that check is mount-only, S:5134-5150 via S:5430), or that `stable_inodes` needs `encrypt`.

**Writes (traced):**
- Primary sb (`sbi->s_sbh`, byte 1024): `s_feature_compat/incompat/ro_compat |= masks` (sb offsets 0x5C/0x60/0x64, `super.rst`), `s_checksum` recomputed (`ext4_superblock_csum_set`), journaled in one transaction (3 credits) and `sync_dirty_buffer` (IO:59-96, 215-222). Bits: `STABLE_INODES` 0x0800 (E:2195), `ENCRYPT` 0x10000 (E:2234), `VERITY` 0x8000 (E:2216).
- Every backup sb (loop from group 0 over `ext4_list_backups`, skipping the group of the primary sb, so groups 1, 3, 5, 7, 9, 25, 27, 49... with `sparse_super`; the sb sits at the group's first block): same masks, `s_checksum` recomputed when `metadata_csum` (IO:157-158), `sync_dirty_buffer` each. **Only the primary and the first two backups are journaled**, the rest are written unjournaled (IO:178-186, 254-262).
- **Side effect:** `strscpy_pad(es->s_mount_opts, params->mount_opts)` runs unconditionally, not only with `EXT4_TUNE_FL_MOUNT_OPTS` (IO:1365): a caller that leaves `mount_opts` zero wipes the 64 bytes `s_mount_opts` (sb 0x200) in the primary and all backups. traced.
- `s_encrypt_algos` (sb 0x254, 4 bytes) is **not** set by the kernel anywhere (grep of fs/: only `s_encrypt_pw_salt` is touched, C:93-121); mke2fs sets `[0]=1 (AES_256_XTS), [1]=4 (AES_256_CTS)` at creation (MK:3481-3486), tune2fs at its own enable (`tune2fs.md`). So EXT4-CHK-CRYPT-027 route 0 leaves `s_encrypt_algos` = 00 00 00 00 and `s_encrypt_pw_salt` zero.
- No inode, bitmap, descriptor, journal change besides the transaction itself. `s_state`, `s_wtime`, counters untouched by the callback (they change by the normal mount/commit path, `unobserved`).

**Parameter rules:** one ioctl may carry several bits (e.g. ENCRYPT|STABLE_INODES). `verity` + `encrypt` + `stable_inodes` can all be set at runtime on a volume mounted without them. After `ENCRYPT` is set at runtime the crypto ioctls work at once (the ops pointer is unconditional, S:5498) but the mount-time guards are skipped: a block size larger than PAGE_SIZE, which mount would refuse for `encrypt`, is accepted (traced: the check is only in `ext4_check_large_folio`, called from the mount path, S:5430).
`unobserved`: the kernel release that introduced `EXT4_IOC_SET_TUNE_SB_PARAM` (only v7.3 is in the cache); any release before it has no such route.

---

## 3. `FS_IOC_GET_ENCRYPTION_PWSALT` (EXT4-CHK-CRYPT-027)

**Path:** `ext4_ioctl_get_encryption_pwsalt` (C:83-124).
**Guards:** no `encrypt` -> `-EOPNOTSUPP` (C:90); read-only mount -> `-EROFS` when the salt is zero (the write path takes `mnt_want_write_file`, C:94); `copy_to_user` fault -> `-EFAULT`.
**Writes (only when `s_encrypt_pw_salt` is all zero):** `generate_random_uuid` into sb 0x258 (16 bytes), i.e. random bytes with byte 6 high nibble forced to 4 and byte 8 top two bits forced to 10 (`lib/uuid.c`: generate_random_uuid, read with `git show HEAD:lib/uuid.c`); `ext4_superblock_csum_set`; journaled (1 credit) via `ext4_handle_dirty_metadata` on the **primary sb only**: backups keep zero (traced, C:97-110). If the salt is already non-zero the call writes nothing. `e4crypt` calls this ioctl (E4:286, 361).
**Defaults:** mke2fs leaves the salt zero (grep: no write in `misc/mke2fs.c`), so the first call on a mke2fs volume writes. traced.
`unobserved`: the salt value.

---

## 4. Master keys (`FS_IOC_ADD_ENCRYPTION_KEY`, legacy keyrings): nothing goes into the image, but it decides what can be written

| fact | pointer | mark |
|---|---|---|
| add key: v2 identifier needs no capability; a v1 *descriptor* key needs `CAP_SYS_ADMIN` (`-EACCES`) | FR:750-752 | traced |
| raw key size 16..64 bytes (`fscrypt_valid_key_size`); flags only `HW_WRAPPED`, and only with an identifier spec | FR:756-776, 587-591 | traced |
| key identifier of a v2 key = HKDF-SHA512(key, ctx 1, no info), 16 bytes; it is what goes into the v2 context | FR:540, FX:384 | traced |
| `FS_IOC_SET_ENCRYPTION_POLICY` with a **v2** policy needs the identifier added by the calling user (else `-ENOKEY`), `CAP_FOWNER` overrides; a **v1** policy is accepted **without** any key being present | FR:862-888, FP:486-504 | traced |
| creating anything in an encrypted dir needs the dir's key (`fscrypt_require_key` via `fscrypt_policy_to_inherit`), so `mkdir`, `create`, `symlink`, **`mknod`** all fail `-ENOKEY` without it | FP:726-738, FK:739-744 | traced |
| v1 keys: found in the fs keyring by descriptor first, then in the caller's subscribed keyrings as a `logon` key `fscrypt:<hex>` then `ext4:<hex>` (`legacy_key_prefix`), payload size must be exactly `struct fscrypt_key`, size >= mode keysize | FK:476-503, FK1:268-291, 39-90, C:242 | traced |
| `e4crypt add_key/set_policy` path (CRYPT-6065 route A): v1 policy, version byte 0, modes 1 (XTS) and 4 (CTS), `flags = log2(pad/4)`, key via `add_key(logon, "ext4:<desc>")`; the policy ioctl is `EXT4_IOC_SET_ENCRYPTION_POLICY` | E4:372-380, 547-587, 718-751 | traced (tool side) |
| `FS_IOC_REMOVE_ENCRYPTION_KEY` does `sync_filesystem` first, then evicts; writes no sb field | FR:989-1005 | traced |
| `test_dummy_encryption` key: per-boot random 64 bytes (`get_random_once`), added on demand at first key setup; v1 descriptor is 8 bytes of 0x42; v2 identifier is the HKDF of the per-boot key (so it **differs between boots**) | FR:797-844, FK:476-492, FP:828, 834 | traced |
| hardware-wrapped key (CRYPT-028 route 1): only identifiers; the file must use an `IV_INO_LBLK_*` policy (else `-EINVAL`); the fs must be mounted `-o inlinecrypt` (else `-EINVAL` at prepare / `-EOPNOTSUPP` at derive) | FK:360-366, FB:95-104, 180-186 | traced |

---

## 5. `FS_IOC_SET_ENCRYPTION_POLICY` (CRYPT-005 r1, 012 r0, 015 r0, 016, 020, 024-028, 030, 031) and the context it writes

### 5.1 Path
`ext4_ioctl` (IO:1816) -> `fscrypt_ioctl_set_policy` (FP:522) -> `fscrypt_get_policy` -> `set_encryption_policy` (FP:475) -> `fscrypt_supported_policy` -> (v2) `fscrypt_verify_key_added` -> `get_random_bytes(nonce 16)` -> `fscrypt_new_context` -> `ext4_set_context` (C:132, `handle == NULL` branch) -> `ext4_xattr_set_handle` (XA:2351) -> `ext4_mark_inode_dirty`.

### 5.2 Guards in order (traced)
| step | condition | result | pointer |
|---|---|---|---|
| ioctl | `encrypt` feature missing | `-EOPNOTSUPP` | IO:1817 |
| copy | unknown policy `version` byte (not 0 or 2) | `-EINVAL` | FP:533-535, FX:152-161 |
| owner | not owner and no `CAP_FOWNER` | `-EACCES` | FP:541 |
| mount | read-only | `-EROFS` | FP:544 |
| existing | inode already encrypted with an equal policy | returns 0, writes nothing | FP:550-562 |
| existing | already encrypted, different policy (or unreadable context) | `-EEXIST` | FP:560-564 |
| type | not a directory | `-ENOTDIR` | FP:552 |
| dead dir | `IS_DEADDIR` | `-ENOENT` | FP:554 |
| empty | `ext4_empty_dir` false (any live entry beyond `.`/`..` in any block; empty blocks of lost+found count as empty) | `-ENOTEMPTY` | FP:556, N:3065-3136 |
| policy | modes/flags/size per 5.3 | `-EINVAL` | FP:483, 321-331 |
| v2 | key not added by this user | `-ENOKEY` | FP:503-505 |
| ext4 | root inode (ino 2) | `-EPERM` | C:144-145 |
| ext4 | `IS_DAX(inode)` | `-EINVAL` (with WARN) | C:153-154 |
| ext4 | `EXT4_INODE_DAX` flag | `-EOPNOTSUPP` | C:156-157 |
| ext4 | inline-data directory: converted to a block first | | C:159-161 |
| xattr | no room: `-ENOSPC` retried on `ext4_should_retry_alloc` | | C:196-220 |

lost+found (CRYPT-005 route 1, CRYPT-6065): inode 11 has neither the root number nor DAX, so the ioctl succeeds; its preallocated empty blocks are kept, only `EXT4_ENCRYPT_FL` and the context xattr are added. traced.

### 5.3 Policy validity (what `fscrypt_supported_policy` accepts; FP:72-307)
| rule | v1 | v2 | pointer |
|---|---|---|---|
| (contents, filenames) modes | (1,4) AES-256-XTS/CTS, (5,6) AES-128-CBC/CTS, (9,9) Adiantum | v1 pairs plus (1,10) XTS/HCTR2, (7,8) SM4-XTS/CTS | FP:72-100 |
| flags allowed | PAD mask 0x03, `DIRECT_KEY` 0x04 | PAD, `DIRECT_KEY`, `IV_INO_LBLK_64` 0x08, `IV_INO_LBLK_32` 0x10; at most one of the three; any other bit `-EINVAL` | FP:212-217, 248-264, UC:15-22 |
| `DIRECT_KEY` | contents mode == filenames mode and `mode->ivsize >= 24` (only Adiantum, ivsize 32) | same | FP:102-120 |
| `IV_INO_LBLK_*` | n/a | contents mode must be 1 (XTS); fs must have `stable_inodes`; `has_32bit_inodes` (ext4: yes, C:240); `fls64(s_maxbytes-1) - du_bits <= 32`; `IV_INO_LBLK_32` also needs `s_blocksize == PAGE_SIZE` and `du_bits == i_blkbits` | FP:122-198, 279-288, FX:363-366 |
| `log2_data_unit_size` | no field | 0 = block size; else ext4 supports it (`supports_subblock_data_units`), must be in `[9, i_blkbits]` | FP:266-278, C:241 |
| reserved bytes | | must be 0 | FP:301-304 |
| casefolded dir | refused (v1 has no dirhash key) | allowed | FP:224-229 |

With `huge_file` (profile) `s_maxbytes = (2^32-1) << blkbits`, so `fls64(s_maxbytes-1) = blkbits + 32`; `IV_INO_LBLK` is accepted only when `du_bits == blkbits` (du 512 on a 4096 volume gives 35 > 32: refused, `-EINVAL`). Without `huge_file` the limit is `((2^32-1) >> (blkbits-9)) << blkbits` (S:3474-3480). traced.

### 5.4 What is written
| structure | field | value | pointer |
|---|---|---|---|
| context xattr (name index 9, name `c`) | v1 context, 28 bytes: `[0]=1`, `[1]` contents mode, `[2]` filenames mode, `[3]` flags, `[4..11]` descriptor, `[12..27]` random nonce | | FX:69-76, FP:351-366 |
| | v2 context, 40 bytes: `[0]=2`, `[1]` contents, `[2]` filenames, `[3]` flags, `[4]` `log2_data_unit_size` **as given** (12 stays 12, not 0), `[5..7]=0`, `[8..23]` key identifier, `[24..39]` nonce | | FX:78-87, FP:367-383 |
| inode `i_flags` | `EXT4_ENCRYPT_FL` 0x800 set; `S_ENCRYPTED` set in the VFS inode; no other flag changes | | C:209-213 |
| inode ctime, `i_version` | updated by `ext4_xattr_set_handle` (ctime current) | | XA:2481-2482 |
| inode mtime, size, blocks of the directory | unchanged | | traced |
| sb `COMPAT_EXT_ATTR` | set if absent (no-op with the profile) | | XA:849-862 |

Where the context lands (traced, XA:2230-2304, 1633-1857; XH:27, 107-111, 139):
- **256-byte inode, `i_extra_isize` 32** (mke2fs sets `s_want_extra_isize` 32, `mke2fs.md` 12.1; new inodes take `sbi->s_want_extra_isize`, A:1308): ibody header (4 bytes magic `0xEA020000`) at inode+160, first entry at inode+164. Entry (20 bytes = `EXT4_XATTR_LEN(1)`): `e_name_len 1`, `e_name_index 9`, `e_value_offs`, `e_value_inum 0`, `e_value_size` 40 (v2) or 28 (v1), `e_hash 0` (in-inode entries are not hashed, XA:1821-1848), name `c`, 3 pad bytes. Terminator (4 zero bytes) at inode+184. The value sits at the end of the inode: `e_value_offs` = 92 - size, so **v2 value at inode+216..255 (offs 52), v1 value at inode+228..255 (offs 64)**. The inode must have `i_extra_isize != 0` and `128 + extra_isize + 4 + 4 <= inode size` (XH:107-111).
- **128-byte inode** (`i_extra_isize` 0): `EXT4_INODE_HAS_XATTR_SPACE` false, so `-ENOSPC` from the ibody and the context goes to a new external block (`ext4_xattr_block_set`): allocated with `ext4_new_meta_blocks` from the first block of the inode's group; block = header (magic `0xEA020000`, `h_refcount 1`, `h_blocks 1`, `h_hash`, `h_checksum`), entry at +32, value at the end of the block (offs = bs - 40 or bs - 28), entry `e_hash` computed, `h_hash` rehashed, block checksum with `metadata_csum`; inode `i_file_acl` = the block, `i_blocks` + bs/512 (the `i_blocks` accounting and exact block `unobserved`: balloc.c not read) (XA:2022-2034, 2124-2180, 2187). This is the CRYPT-006 form.
- On a **new** inode (inheritance, section 6) the context is created first, before ACL/security xattrs, so it is the first ibody entry (A:1320-1339).
- Existing inline-data dir: `ext4_convert_inline_data` turns it into a one-block linear directory before the context is set (C:159-161); new encrypted dirs never have inline data (A:1310-1314).

---

## 6. Creating inodes in an encrypted directory, and `-o test_dummy_encryption`

### 6.1 Path and rules (traced)
`ext4_create/mkdir/symlink/mknod` -> `__ext4_new_inode` (A:996-1002: `fscrypt_prepare_new_inode`, skipped for EA inodes) -> `fscrypt_policy_to_inherit(dir)` (FP:726-738) -> `fscrypt_setup_encryption_info` (FK:581-648) -> `i_flags |= EXT4_ENCRYPT_FL` -> later in the same transaction `fscrypt_set_context(handle)` (A:1325-1329) -> `ext4_set_context(handle != NULL)` -> `ext4_xattr_set_handle(... XATTR_CREATE)` (C:171-191).

| rule | result | pointer |
|---|---|---|
| parent encrypted | child gets the **parent's** policy (same mode/flags/key id), fresh random nonce; needs the parent's key | FP:730-735, FK:762 |
| parent not encrypted, `test_dummy_encryption` mounted | child gets the dummy policy (**in any unencrypted directory, root and lost+found included**) | FP:737 |
| parent not encrypted, no dummy | child plain | FP:737, FK:740-741 |
| child type | only regular files, directories, symlinks are encrypted; fifo, socket, char/block device in an encrypted dir are plain **with no context and no `ENCRYPT_FL`** (their names in the dir are still ciphertext) | FK:751-758 |
| inheritance of the flag | `EXT4_ENCRYPT_FL` is not in `EXT4_FL_INHERITED`; it is set only through the prepare step | E:545-550, A:1271-1273 |
| inline data | an encrypted inode never gets `MAY_INLINE_DATA` | A:1310-1314 |
| mapping | EXTENTS set on file/dir/non-fast symlink with the feature (so an encrypted regular file has `i_flags` 0x80800) | A:1341-1347 |
| data mode | an encrypted regular file is never in data=journal (falls to ordered) | ext4_jbd2.c:15-22 |
| per-file key | v1: AES-128-ECB(nonce as key) of the master key; v2 default: HKDF ctx 2 over the nonce; `DIRECT_KEY`: per-mode key, nonce in the IV; `IV_INO_LBLK_*`: per-mode key from (mode, fs UUID), inode number in the IV | FK1:207-266, FK:354-410 |

### 6.2 `-o test_dummy_encryption[=v1|v2]` (CRYPT-012 r2, EXT4-VAL-CRYPT-010 r1)
| step | result | pointer |
|---|---|---|
| parse | `-EINVAL` if `CONFIG_FS_ENCRYPTION` off; the argument defaults to **`v2`** when the option is bare; `v1` and `v2` are the only values | S:2141-2162, FP:813-839 |
| policy | v1: modes 1 and 4, flags 0 (PAD_4), descriptor = 8 x 0x42; v2: modes 1 and 4, flags 0, `log2_data_unit_size` 0, identifier = HKDF of the per-boot dummy key | FP:824-835 |
| mount check | volume needs `encrypt` (else `-EINVAL`); a remount may not change it; conflicting values `-EINVAL` | S:2745-2783 |
| effect | every new regular file, dir, symlink made in an unencrypted dir is encrypted with it; the dir tree below inherits the same policy; context written as 5.4 | section 6.1 |

**The base record `EXT4-VAL-CRYPT-007` route entry `-o test_dummy_encryption` (bare) says "the bare option selects the v1 form": in v7.3 the bare option selects v2 (FP:813).** v1 needs `=v1`. (The older kernels' bare form was v1: `unobserved`, v5.2 tree absent.)
The dummy master key is random per boot, so the identifier in a v2 dummy context, and every ciphertext byte, differs between runs: only structure is reproducible. traced.

---

## 7. Encrypted file names (CRYPT-009, 010, 020, 024, 025)

### 7.1 What is written
Names in a directory entry of an encrypted dir are ciphertext; `.` and `..` are not encrypted (`fscrypt_is_dot_dotdot`, FN:351). Name length stored in the dirent = ciphertext length; the dirent type byte is the inode's real type (unchanged). Path: `ext4_add_entry` -> `ext4_fname_setup_filename` (C:22-39) -> `fscrypt_setup_filename` (FN:342-418): `fscrypt_fname_encrypted_size(dir, len, NAME_MAX=255)` -> `fscrypt_fname_encrypt` (FN:94-125).

| quantity | rule | pointer |
|---|---|---|
| ciphertext length | `ct = min(round_up(max(len,16), pad), 255)`; `pad = 4 << (flags & 3)` = 4, 8, 16, 32; `len > 255` -> `-ENAMETOOLONG` | FN:166-180 |
| IV | `fscrypt_generate_iv(index 0)`: 16-byte LE index 0 (plus the nonce for `DIRECT_KEY`, ivsize 32 modes) | FC:81-99 |
| cipher | the **directory's** key; mode = filenames mode (CTS-CBC, HCTR2, Adiantum) | FK:86-95 |
| `.`/`..` | stored plain | FN:351 |

Worked table (PAD_4 unless stated): len 1 -> 16; 15 -> 16; 17 -> 20; 20 -> 20; 33 -> 36; PAD_8/16 len 1, 2, 15 -> 16 (PAD_16 len 17 -> 32); **PAD_32: len 1 -> 32, len 250 -> 255 (round_up 256 clamped), len 255 -> 255** (EXT4-VAL-CRYPT-018: the pad is silently clamped, the name is not rejected). traced.

### 7.2 Where the length matters to layout
dirent `rec_len` = `8 + ct` rounded up to 4 (plus the `metadata_csum` tail in the block; `ext4_dir_rec_len` not re-read here: `unobserved`). A name of 32+ bytes costs 40+ bytes per entry.

### 7.3 Index (CRYPT-010)
A directory that outgrows one block converts to htree when `dir_index` is on (`ext4_add_entry` path, namei.c not re-read here: the conversion itself belongs to the directory trace; the encryption-specific fact is below). Hash: `ext4fs_dirhash` -> `__ext4fs_dirhash` over the **ciphertext** bytes with the sb's default hash version (the sb `s_def_hash_version` and seed), not over the plaintext; `SIPHASH` (casefold+encrypt) is the only version that needs the key and is not used here (H:282-297, 314-343). traced. `hash & ~1`, EOF clamp unchanged.

---

## 8. Encrypted symlinks (CRYPT-032, 033, 034, 4221, 4222)

**Path:** `ext4_symlink` (N:3363) -> `fscrypt_prepare_symlink` (FH:240-283, `max_len = s_blocksize`) -> `ext4_new_inode_start_handle` -> (encrypted) `fscrypt_encrypt_symlink` (FH:285-339) -> block or fast path (N:3412-3434).

| quantity | formula | pointer |
|---|---|---|
| ciphertext | `ct = min(round_up(max(len,16), pad), bs - 3)`; `len > bs - 3` -> `-ENAMETOOLONG`; `pad` from the **directory's** policy (dummy policy: PAD_4) | FH:274-278, FN:166-180 |
| `disk_link.len` | `ct + 2 (le16 length) + 1 (NUL)` | FH:278 |
| on-disk text | `le16 ct`, `ct` ciphertext bytes (encrypted with the symlink's own key, IV index 0), one NUL | FH:309-322 |
| `i_size` = `i_disksize` | `disk_link.len - 1` = `ct + 2` | N:3355-3356, 3429-3430 |
| fast (in `i_block`) | `disk_link.len <= 60`: `EXTENTS_FL` **cleared**, the text is memcpy'd at `i_block` offset 0 (bytes after the text stay zero: `i_data` was zeroed, A:1266), `i_blocks` 0 | N:3424-3430 |
| slow (one block) | `disk_link.len > 60`: block 0 via `ext4_bread` (extents on: EXTENTS kept, one extent len 1), the text copied, rest of the block as the buffer left it | N:3419-3423, 3337-3361 |

Worked (PAD_4): target 20 -> ct 20, len 23, i_size 22, fast. Target 53..56 -> ct 56, len 59, i_size 58, fast (59 text bytes + 1 spare zero byte of `i_block`). Target 57..60 -> ct 60, len 63, i_size 62, slow. Target 100 -> ct 100, len 103, i_size 102, slow. Target 4093 at bs 4096 -> ct = min(4096, 4093) = 4093, len 4096, i_size 4095, slow (**clamp**; 4094 and up `-ENAMETOOLONG`; an unencrypted target may be 4095). traced. The plain fast/slow threshold is `len + 1 <= 60` (target <= 59); the encrypted one is `ct + 3 <= 60`, i.e. `ct <= 57` (target <= 56 with PAD_4, <= 48 with PAD_16, <= 32 with PAD_32; targets 1..16 -> ct 16, len 19, fast). traced (N:3412-3416, FH:278).

---

## 9. Encrypted file contents (CRYPT-007, 008, 026, 027, 028, 030, 031, 1029)

**Path:** buffered write -> `ext4_write_begin` (page cache plaintext) -> writeback `ext4_bio_write_folio` (zeroes the tail of the folio beyond i_size, page-io.c:485) -> `io_submit_add_bh` (page-io.c:421 `fscrypt_set_bio_crypt_ctx(bio, inode, folio_pos+bh_offset)`) -> blk-crypto encrypts in the block layer (native or fallback). Reads set the same context (readpage.c:272-284). ext4 is `is_block_based`: regular-file contents always use blk-crypto, never the bounce-page path (`fscrypt_using_inline_encryption`, FX:399-406; C:239).

| quantity | rule | pointer |
|---|---|---|
| data unit | `1 << du_bits`, `du_bits = log2_data_unit_size` or `i_blkbits` (v1 always block size) | FX:202-220, FK:611-612 |
| DUN (IV) | `pos >> du_bits`, LE64 at IV bytes 0..7, the rest zero; `IV_INO_LBLK_64`: `(ino << 32) | dun` (dun must be <= U32_MAX); `IV_INO_LBLK_32`: `(u32)(siphash(ino) + dun)` (wraps; `fscrypt_limit_io_blocks` splits bios); `DIRECT_KEY`: nonce in IV bytes 8..23 | FC:81-99, FB:197-209, 309-331 |
| key | v2 default: per-file HKDF key (ctx 2, nonce); with `IV_INO_LBLK_*` or `DIRECT_KEY` per-mode keys shared by files of the same (master key, mode, du bits) | FK:214-279, 354-410 |
| block-aligned tail | the partial last block: page tail zeroed in the cache, so **ciphertext of the zero-padded block** is on disk (not zero bytes) | page-io.c:485 |
| holes | no blocks, nothing written | |
| unwritten extents | no data written; when a split zeroes (small extents) `ext4_issue_zeroout` -> `fscrypt_zeroout_range` writes **ciphertext of zero blocks, a different byte pattern per block** | I:411-422, FB:373-414 |
| collapse/insert range on an encrypted inode | `-EOPNOTSUPP` | extents.c:4961-4963 |
| DAX | refused: encrypted inode is excluded from DAX | I:5129-5130, IO:576-586 |
| tail of an encrypted file whose key is absent | orphan cleanup skips the tail zeroing | I:4228-4230 |

`log2_data_unit_size` 9 on a 4096 volume (EXT4-VAL-CRYPT-020): 8 data units per block, `data unit size` passed to blk-crypto `1 << 9`, DUN = byte offset / 512; the context byte 4 = 9. Value 12 (EXT4-VAL-CRYPT-021) is valid and distinct from 0 in the context (a later `set_policy` with 0 on that dir is `-EEXIST`, FP:560-564 via `memcmp`). traced.
CRYPT-026/027 (modes 9,9 + `DIRECT_KEY` 0x04): accepted for v1 and v2 (FP:102-120, 291-294); v1 uses the descriptor key directly (FK1:208-219). traced.
CRYPT-1029 (holes, unwritten extent past EOF with KEEP_SIZE): unwritten extents carry no ciphertext, holes none; the `ftruncate` extension zeroes the EOF block tail through the cache (the write goes encrypted). Key removal before reading the image: `sync_filesystem` first (FR:989-995), so the image is clean. `unobserved`: exact allocation.

---

## 10. `IV_INO_LBLK_64/32`, `stable_inodes`, `-o inlinecrypt` (EXT4-CHK-CRYPT-027, 028)

- `stable_inodes` set at mkfs or by the section-2 ioctl only flips sb compat 0x0800 (and the `setuuid` refusal). It writes nothing per inode.
- Policy `flags 0x08` (v2, contents 1): guards in 5.3; with the profile and 4096 blocks accepted (`du_bits 12`, 44-12 = 32). On the volume **without** `stable_inodes` it is `-EINVAL` (warning text: "doesn't have stable inode numbers").
- `inlinecrypt` (CRYPT-028 route 1): `SB_INLINECRYPT` makes `fscrypt_prepare_inline_crypt_key` pass `BLK_CRYPTO_CFG_ALLOW_HW`; without it the kernel uses the fallback or software crypt; the **on-disk bytes are the same** with and without the option; files protected by a hardware-wrapped key are the exception and can only be accessed with it (documented: `Documentation/filesystems/fscrypt.rst:1336-1342`). The guards are traced (FB:95-104, FK:360-366). Contents of regular files use blk-crypto (fallback when no hardware) with or without the option (FX:399-406).
- The IV for `IV_INO_LBLK_32` needs the hashed inode number, computed after the inode number exists (FP:790-793). traced.

---

## 11. `FS_IOC_ENABLE_VERITY` (VERITY-002..021, 039, 046, 3450, 4000, 4240, 4241)

### 11.1 Path
`ext4_ioctl` (IO:1889) -> `fsverity_ioctl_enable` (VE:326) -> `enable_verity` (VE:179) -> `fsverity_init_merkle_tree_params` (VO:38) -> `ext4_begin_enable_verity` (V:102) -> `build_merkle_tree` (VE:68) -> `ext4_write_merkle_tree_block` (V:376) -> `pagecache_write` (V:67) -> `fsverity_create_info` (VO:189) -> `ext4_end_enable_verity` (V:191) -> `ext4_write_verity_descriptor` (V:171) -> `filemap_write_and_wait` -> set `EXT4_VERITY_FL`, orphan removal in one transaction.

### 11.2 Guards in order (all traced)
| step | condition | result | pointer |
|---|---|---|---|
| gate | no `verity` feature | `-EOPNOTSUPP` | IO:1890 |
| arg | `version != 1` | `-EINVAL` | VE:335 |
| arg | `__reserved1` or `__reserved2` non-zero | `-EINVAL` | VE:338-340 |
| arg | `block_size` not a power of two (0 included) | `-EINVAL` | VE:342 |
| arg | `salt_size > 32` | `-EMSGSIZE` | VE:345 |
| arg | `sig_size > 16128` (= 16384 - 256) | `-EMSGSIZE` | VE:348, VP:98-99, IV:27 |
| perm | `file_permission(MAY_WRITE)` fails (fd may be read-only; the file must be writable by the caller) | `-EACCES` | VE:358 |
| fd | not open for reading | `-EBADF` | VE:366 |
| file | append-only | `-EPERM` | VE:369 |
| file | directory / other non-regular | `-EISDIR` / `-EINVAL` | VE:372-376 |
| mount | read-only | `-EROFS` | VE:378 |
| writers | another writable fd open (`deny_write_access`) | `-ETXTBSY` | VE:382 |
| algorithm | `hash_algorithm` not 1 (SHA-256) or 2 (SHA-512) | `-EINVAL` | VH:11-24, 38-44 |
| block size | `log2(block_size) < 10` **or** `> PAGE_SHIFT` **or** `> i_blkbits` | `-EINVAL` | VO:83-89 |
| block size | `block_size < 2 * digest_size` | `-EINVAL` | VO:99-105 |
| tree depth | more than 8 levels | `-EFBIG` | VO:119-124, VP:21 |
| tree size | `block_size != PAGE_SIZE` **and** total tree blocks > 2^23 (8388608), or > ULONG_MAX | `-EFBIG` | VO:149-154 |
| already | `IS_VERITY` | `-EEXIST` | VE:233-234 |
| ext4 | DAX inode | `-EINVAL` | V:109-110 |
| ext4 | verity already in progress | `-EBUSY` | V:112-113 |
| ext4 | inline data: converted to blocks first | | V:129-131 |
| ext4 | inode without `EXT4_INODE_EXTENTS` (block-mapped file, or volume without `extent`) | `-EOPNOTSUPP` | V:133-137 |
| ext4 | `ext4_truncate` fails | that error | V:143-145 |
| signature | `sig_size != 0` and builtin signatures not configured: **accepted and stored unchecked** (the stub returns 0) | | VP:166-171 |
| signature | `sig_size != 0`, signatures configured, `.fs-verity` keyring empty | `-ENOKEY` | VS:70-84 |
| signature | invalid / untrusted | `-EKEYREJECTED`, `-EBADMSG`, ... | VS:94-112 |
| signature | `sig_size == 0` and `fs.verity.require_signatures=1` | `-EPERM` | VS:61-66 |
| size | descriptor read back later > 16384 | `-EMSGSIZE` at open | VO:326-330 |
| end | `-EFBIG` if `pos + count > s_maxbytes` while writing a tree block | | V:73-74 |

`unobserved`: whether the build host kernel has builtin signatures; the sysctl value.

### 11.3 Tree parameters (traced, VO:38-167)
`bs_t` = `block_size` argument (tree block = data block size for hashing), `d` = digest (32 SHA-256, 64 SHA-512), `H = bs_t / d`, `N = ceil(i_size / bs_t)`. Levels: `L0 = ceil(N/H)`, `L1 = ceil(L0/H)` ... until a level has 1 block; `num_levels` = number of levels (0 when `N <= 1`). Stored **root level first**: `level_start[top] = 0`, then each lower level follows, level 0 (just above the data) last. `tree_size = sum(L) * bs_t`. Root hash = digest of the top block (or of the single data block when `N == 1`, or all zeros when `i_size == 0`). Salt: padded with zeros to the hash algorithm's block size (64 for SHA-256, 128 for SHA-512) and used as the initial hash state of **every** block hash (VH:54-92, 103-128), so the Merkle blocks of a salted file differ from the unsalted ones.
Each hashed block is zero-padded to `bs_t` (the last data block and the last block of each level) (VE:35-41).
Data blocks are read through `__kernel_read` in `bs_t` chunks up to `i_size` (VE:107-124): holes and unwritten extents read as zeros and **stay holes/unwritten** (reading does not allocate; `unobserved` for unwritten conversion: readpage path not followed).

### 11.4 Placement on disk (ext4, V:1-24, 32-35, 171-189)
| item | offset (bytes from file start) | pointer |
|---|---|---|
| data | `0 .. i_size` | |
| hole | `i_size .. M` where `M = round_up(i_size, 65536)` (not allocated, not written) | V:32-35 |
| Merkle tree | `M + level_start*bs_t`, `tree_size` bytes (each tree block is a separate page-cache write) | V:376-382 |
| descriptor | `P = round_up(M + tree_size, fs_block)`; `desc_size = 256 + sig_size`; bytes between `M+tree_size` and `P` are zero (block tail) | V:174-176 |
| descriptor size field | le32 at `Q - 4` where `Q = round_up(P + desc_size + 4, fs_block)` (so the field is the last 4 bytes of the block holding the descriptor end, or of the next block when fewer than 4 bytes remain) | V:177-181, 183-188 |
| last allocated block | `Q / fs_block - 1`; the reader finds the descriptor through the **last extent's end** | V:271-339 |

`desc_size_pos` falls into a new block exactly when `(P + desc_size) mod fs_block` is `0` or `fs_block - 3 .. fs_block - 1` (i.e. descriptor end within 3 bytes before a block boundary, or on it), the EXT4-VAL-VERITY-010 case; the size field leaves the first descriptor block when `256 + sig + 4 > fs_block`, i.e. a signature of more than 3836 bytes at 4096 or 764 bytes at 1024 (EXT4-VAL-VERITY-011); the descriptor itself spans two blocks from 3841 / 769 bytes. Maximum: `desc_size = 16384` (sig 16128, VERITY-039) is accepted (`res > 16384` is the refusal, VO:326).
Descriptor bytes (`struct fsverity_descriptor` as the kernel stores it, UV:47-64): `[0]` version 1, `[1]` hash_algorithm, `[2]` log_blocksize, `[3]` salt_size, `[4..7]` **sig_size le32** (kernel layout; not reserved), `[8..15]` data_size le64 = `i_size`, `[16..79]` root_hash (digest then zeros), `[80..111]` salt (zeros beyond `salt_size`), `[112..255]` reserved zero, `[256..]` signature. Salt size 16 and 32 (EXT4-VAL-VERITY-008/014) fill 16 and 32 bytes at 80. traced.

### 11.5 Writes and states (traced unless marked)
1. `ext4_truncate(inode)` at begin: frees blocks past EOF (incl. KEEP_SIZE fallocate and preallocation), zeroes the tail of the EOF block (re-encrypting for an encrypted file), **sets mtime = ctime = now** and marks the inode dirty (I:4625-4724, esp. 4656-4665, 4720). So verity changes the file's mtime/ctime.
2. `ext4_orphan_add` (journaled, 2 credits): inode into the sb orphan list (`s_last_orphan`, sb 0xE8; `i_dtime` = next) or, with `orphan_file` (profile), into the orphan file block (`i_orphan_idx` = block*per_block + slot); `EXT4_STATE_VERITY_IN_PROGRESS` set (in memory). With **no journal** `ext4_orphan_add` returns 0 and nothing is recorded (OR:110, 127-135, 147-163).
3. Tree and descriptor are written through `aops->write_begin/write_end` past EOF: `ext4_da_write_begin` falls back to the non-delalloc path (`ext4_verity_in_progress`, I:3140-3144), `ext4_write_end` skips the `i_size` update (I:1458, 1463, 1475, 1486), writeback keeps whole folios past `i_size` (I:2089-2093, 2179-2183). Blocks are allocated at write time (not delalloc); with default `dioread_nolock` + `delalloc` (S:4466, ext4_jbd2.h:412-426) they are allocated as **unwritten** extents and converted after the I/O (conversion ordering: `unobserved`, page-io.c not read). `i_size` and `i_disksize` are **unchanged**: writeback clamps `i_disksize` to `i_size` (I:2525-2536).
4. Delalloc **data** of the file that was not flushed before the ioctl is allocated only at `filemap_write_and_wait` (step 5), i.e. **after** the tree/descriptor blocks, so physical order is tree, descriptor, then data. Flush the data (`fsync`) before enabling if data-before-tree is wanted. `unobserved`: allocator goals.
5. `ext4_end_enable_verity`: descriptor written, `filemap_write_and_wait` of data and metadata, then one transaction: `ext4_fc_mark_ineligible` (fast commit), `ext4_orphan_del`, `EXT4_INODE_VERITY` (0x100000) set in `i_flags`, inode marked dirty (V:228-252). Resulting `i_flags` of a verity file: EXTENTS 0x80000 | VERITY 0x100000 = 0x180000 (plus ENCRYPT 0x800).
6. Failure/rollback (`desc == NULL`): `truncate_inode_pages`, `ext4_truncate` again (mtime/ctime updated again), orphan removed, state cleared; **the file keeps its original blocks** (V:257-268).
7. **Crash state** (EXT4-VAL-VERITY-014): between steps 2 and 5: inode on the orphan list/orphan file, `EXT4_VERITY_FL` clear, blocks allocated past `i_size` (partially written), tree/descriptor possibly incomplete; recovery's orphan cleanup truncates them (`ext4_orphan_cleanup`: `unobserved`, not read). Only a crash after the final transaction leaves a verity file. After the ioctl returns, the image holds either a complete verity file or the original file.
8. Superblock: unchanged except the orphan list head during steps 2-5 (back to the previous head after step 5) and `s_last_mounted` (section 12).

### 11.6 Worked layouts (4096-byte fs blocks, SHA-256, `block_size` 4096 unless stated)
| record | i_size | N | levels (L0, L1..) | tree blocks | M | tree at | desc at (P) | size field at | holes (fs blocks) |
|---|---|---|---|---|---|---|---|---|---|
| 002 | 40960 | 10 | [1] | 1 | 65536 | lblk 16 | lblk 17 (69632) | 73724 (lblk 17, off 4092) | 10..15 |
| 003 | 100 | 1 | [] (root hash = digest of data block 0) | 0 | 65536 | none | lblk 16 (65536) | 69628 (lblk 16, off 4092) | 1..15 |
| 004 | 0 | 0 | [] (root hash = 64 zero bytes) | 0 | 0 | none | lblk 0 | 4092 (lblk 0, off 4092) | none |
| 005 | 600000 | 147 | [2, 1] | 3 (root 1 at lblk 160, level 0 at 161-162) | 655360 | lblk 160 | lblk 163 (667648) | 671740 (lblk 163, off 4092) | 147..159 |
| 006 | 104857600 | 25600 | [200, 2, 1] | 203 (root lblk 25600, L1 25601-25602, L0 25603-25802) | 104857600 | lblk 25600 | lblk 25803 (105689088) | 105693180 | none (M = i_size) |
| 007 | 131072 | 32 | [1] | 1 | 131072 | lblk 32 | lblk 33 | 139260 | none |
| 008 | 70000 | **18** (the record says 17) | [1] | 1 | 131072 | lblk 32 | lblk 33 | 139260 | 18..31 |
| 012 (SHA-512, d 64, H 64) | 40960 | 10 | [1] | 1 | 65536 | lblk 16 | lblk 17 | 73724 | 10..15 |
| 4000 | 16777216 | 4096 | [32, 1] | 33 (root lblk 4096, L0 4097-4128) | 16777216 | lblk 4096 | **lblk 4129** (16912384; the record text "next block" is wrong) | 16916476 | none, data all hole |
| 4241 (1 MiB, unwritten 256 blocks, ee_len 0x8100) | 1048576 | 256 | [2, 1] | 3 | 1048576 | lblk 256 | lblk 259 | 1064956 (lblk 259, off 4092) | none; data stays one unwritten extent |
| 039 (sig 16128, i_size <= 4096) | e.g. 100 | 1 | [] | 0 | 65536 | none | lblk 16..19 (desc_size 16384, ends on a block boundary) | **lblk 20** off 4092 (86012) | 1..15 |
| 010 fs bs 1024, `block_size` 1024 | 20480 | 20 | [1] (H = 32) | 1 (1024 bytes) | 65536 | lblk 64 | lblk 65 (66560) | 67580 (lblk 65, off 1020) | 20..63 |
| 010 fs bs 4096, `block_size` 1024 | 20480 | 20 (tree blocks of 1024) | [1] | 1 (1024 B at the start of lblk 16, rest of the fs block zero: `unobserved`, generic write_begin) | 65536 | lblk 16 | lblk 17 | 73724 | 5..15 |

Extents of a verity file (002): data run `[0,10)` plus a second run `[16,2)` (tree+descriptor written consecutively; physical contiguity with data `unobserved`); `i_blocks` = (10+2)*8 = 96 (no extent block). 003: `[0,1)` and `[16,1)`.
Remaining records: 006 hashes 25600 blocks (holes read as zero); 020 sparse file same layout by i_size; 018 (encrypted + verity): same layout; the tree and descriptor are written as plaintext into the cache and **encrypted at writeback with DUN = logical block of the tree block** (page-io.c:421 uses `folio_pos + bh_offset`, so DUN 16 for the first tree block of 002), the hashed data are the plaintext (the read goes through the decrypting `__kernel_read`); file needs its key (`fscrypt_file_open`). 013/014 salt. 015-017, 039 signed: signature copied verbatim to `desc+256`, `sig_size` le32 at `desc+4`; file digest = hash of the descriptor with `sig_size` 0 and no signature (VO:173-182).
**Limits** (traced arithmetic): 046: SHA-256, `block_size` 1024 (H 32): max i_size = 260046816 * 1024 = 266287939584 -> levels 8126463, 253952, 7936, 248, 8, 1 = 8388608 tree blocks (the 2^23 cap, applies because 1024 != PAGE_SIZE); one more block -> `-EFBIG`. M = 266287972352; the tree is 8 GiB. Cap for 2048: 528482240 blocks; for 4096 on a 4096-page kernel **there is no 2^23 cap** (VO:149: `block_size != PAGE_SIZE`), so 3450: i_size 4363686252544 = 1065353089 blocks, levels 8323072, 65024, 508, 4, 1 = 8388609 blocks (32 GiB + 4 KiB), M = 4363686313984 (lblk 1065353104), P = M + 34359742464 = 4398046056448 (< 2^42, within the extent limit `(2^32-1)*4096`, S:3487-3488); `unobserved`: PAGE_SIZE of the host. 4240: i_size 2^34+1, SHA-512 (H 16), `block_size` 1024: levels 1048577, 65537, 4097, 257, 17, 2, 1 (7 levels) = 1118488 blocks (1145331712 bytes); stored order root first: starts at tree block 0 (1), 1 (2), 3 (17), 20 (257), 277 (4097), 4374 (65537), 69911 (1048577); M = 2^34 + 65536 = 17179934720; P = 18325266432; with 1024-byte fs blocks the size field is at `P + 1020`. 4240 needs `large_file` for the 2^34+1 size (i_size_lo 1, i_size_high 4; `large_file` is in the profile `base_features`).
011: block size 16384 (`mke2fs -b 16384`): the mount works on a bs > PAGE_SIZE host only without `encrypt`; the ioctl accepts `block_size` 16384 only if `PAGE_SHIFT >= 14` (VO:83-84) — on a 4096-page kernel it is `-EINVAL` and a smaller `block_size` (<= 4096, power of two) must be used; descriptor and size field then round to 16384-byte fs blocks (`i_blocksize`, V:174-181). `unobserved`: host PAGE_SIZE.

---

## 12. Fields every driver-written base gets from the mount itself (referenced, not new)

| field | what | pointer | mark |
|---|---|---|---|
| `s_last_mounted` (sb 0x88, 64 bytes) | the first successful `open` of any file on a writable mount writes the mount-point path (`d_path` of the mount root, e.g. `/mnt/x`; padded with NULs) into the **primary** sb only, journaled | F:911-960, 977 | traced; value `unobserved` |
| journal superblock features | at mount the kernel sets jbd2 incompat `64BIT` (with `64bit`), `CSUM_V3` (with `metadata_csum`; `journal_checksum` defaults on then) | S:4146-4163, 4434-4435, 4992-4997 | traced; when it reaches disk `unobserved` |
| `s_mnt_count`, `s_mtime`, `s_wtime`, `s_kbytes_written`, free counts, `s_state` | rewritten by mount/commit/unmount | `ext4-driver-extents.md` 14.1 | referenced |
| `s_encrypt_algos` | never touched by the kernel | section 2 | traced |

---

## 13. Base layouts (bases whose last writer is the ext4 driver)

Starting point for every table: the image mke2fs leaves (`mke2fs.md` 12: G2 = `-t ext4 -b 4096` 64 MiB, one group, inode table at block 41, inode N at byte `41*4096 + (N-1)*256`; G1 = `-t ext4` 64 MiB, 1024-byte blocks, 8 groups). The driver rewrites fields in place and adds files; sizes below are the builder's choice (G2 used for worked numbers, the smallest the builds allow is the same 64 MiB: `mke2fs` accepts smaller, `unobserved`).

**Inode numbers.** Group 0 of G2: inodes 1..10 reserved, 11 lost+found, 12 orphan file (profile `orphan_file`), so the first user inode is the first zero bit of the bitmap after the first free inode >= 11 (`find_inode_bit` / `ext4_find_next_zero_bit`, A:727-757, 1081-1082): **13** for the first file (`unobserved` which group the Orlov allocator picks on multi-group images). Inode 13 at byte 41*4096 + 12*256 = 171008 on G2; lost+found (inode 11) at 170496.

### 13.1 Encrypted-directory bases (CRYPT-005, 007, 009, 011, 012, 015, 030, 032; 256-byte inodes)
| structure | where / value | checksum | mark |
|---|---|---|---|
| primary sb (byte 1024) | features unchanged (`encrypt` from mkfs; `s_encrypt_algos` = 01 04 00 00 from mke2fs, MK:3482-3485); `s_encrypt_pw_salt` zero unless `GET_ENCRYPTION_PWSALT` or `e4crypt` ran (section 3); `s_last_mounted` set; free counts/times updated | `s_checksum` at 0x3FC | traced / unobserved values |
| backup sbs | **unchanged** since mkfs by the operations of this unit (the section-2 ioctl is the only one here that writes backups); their `s_state` is 0 (mke2fs). Other kernel sb writes (`ext4_commit_super`, resize) not read | each | traced for this unit, `unobserved` otherwise |
| group descriptors, bitmaps | free counts, `bg_flags` (INODE_UNINIT cleared by first inode, BLOCK_UNINIT by first block) updated per allocation; the checksums recomputed | per descriptor / bitmap csum | traced (A:1141-1188), contents `unobserved` |
| encrypted dir `d` | inode `i_flags` 0x80800 (EXTENTS|ENCRYPT), one block (extent `[0,1)`), `.`/`..` plain, context in the ibody at inode+164: entry 20 bytes + value at inode+216 (v2) / +228 (v1); `i_extra_isize` 32 | inode csum (crc32c over the whole 256 bytes, seed from uuid/ino/generation) at 0x7C/0x82 | traced |
| encrypted regular file (007: 5000 bytes) | `i_flags` 0x80800, `i_size` 5000, 2 data blocks (4096 bs) as one extent, ciphertext of the zero-padded second block; context in ibody; **the tail after byte 5000 of block 1 is ciphertext, not zeros** | inode csum | traced |
| encrypted symlink (032) | `i_flags` 0x800 (**no** EXTENTS), `i_size` 22 for a 20-byte target, `i_block[0..22]` = le16 20, 20 ciphertext bytes, NUL; `i_blocks` 0; context in ibody | inode csum | traced |
| plain special files (011) | `mode` fifo/chr/sock, `i_flags` 0 (no ENCRYPT, no context); names in `d` are ciphertext dirents | inode csum | traced |
| directory entries of `d` | block 0: `.`, `..`, then dirents with ciphertext names (len = `ct`, 16..255), the `metadata_csum` tail | dirent block csum | traced for names, `unobserved` for rec_len arithmetic |
| journal | clean after unmount (`s_start` 0); jbd2 features CSUM_V3 and 64BIT added at mount | none (jbd2 v3: per-block csum in commits) | traced / unobserved timing |
| file length | unchanged from mke2fs (the kernel never changes the image file length) | | |

Per base: 005 route 0 = a file, a directory and a symlink under `d` (CRYPT-005; policy flags 0; the dir's policy written via ioctl, v1 or v2 not named: `unobserved`; **the record gives no policy version**); 005 route 1 = **inode 11** (lost+found): `i_flags` gets 0x800 added (0x80000|0x800, it was made by mke2fs with EXTENTS), the context entry added at inode+164 (v1: value at +228, v2: +216), `i_size` and blocks unchanged (G2: 4 blocks of 4096 = 16384; G1: 12 blocks of 1024), its blocks stay empty dirents; ctime changed; the policy is on the dir but no child exists. 007: 5000-byte file in `d` (policy per the record: unspecified). 009: a few files with names 1..~15 bytes -> 16-byte ciphertext names, one dir block. 011: fifo, chr dev, sock in `d`. 012 route 0: v1 context (version 1, modes 1 and 4, flags 0, descriptor chosen by the builder, nonce random); route 2 and the second (bare) route: dummy policy on every new inode in the root of a mounted volume (**bare = v2**); the dir created in the root is encrypted, the root and lost+found are not; v1 dummy descriptor `42 42 42 42 42 42 42 42`. 015: v2 context (identifier = the key added with `FS_IOC_ADD_ENCRYPTION_KEY`; for route 1 the per-boot dummy identifier). 030: v2 context with byte 4 = 9, one data file whose DUN is `byte/512`. 032: symlink above.
**Context field offsets for a field edit** (absolute inode offset of the value + index): v2 `inode+216+i`: version 216, contents 217, filenames 218, flags 219, du bits 220, reserved 221..223, identifier 224..239, nonce 240..255; v1 `inode+228+i`: version 228, contents 229, filenames 230, flags 231, descriptor 232..239, nonce 240..255. Entry header at inode+164: `e_value_offs` at +166 (2 bytes) = 52 (v2) / 64 (v1), `e_value_size` at +172 = 40 / 28. All with `i_extra_isize` 32 and 256-byte inodes; recompute the inode checksum after an edit. traced.

### 13.2 Verity bases
| base | what the driver leaves | mark |
|---|---|---|
| **VERITY-001** (driver route: feature set by `EXT4_IOC_SET_TUNE_SB_PARAM`) | primary sb and **all** backup sbs: `s_feature_ro_compat |= 0x8000`, `s_checksum` recomputed, **`s_mount_opts` zeroed**; no inode touched; the rest as mke2fs + mount fields | traced |
| **VERITY-002** (40960 bytes) | table 11.6 row 002: inode `i_flags` 0x180000, `i_size` 40960 (`i_size_lo` 0x0000A000), `i_disksize` the same, `i_blocks` 96, extents `[0,10)` and `[16,2)`, mtime = ctime = time of the `ext4_truncate` in begin; Merkle block at lblk 16 (10 digests = 320 bytes then zeros), descriptor at lblk 17 (256 bytes: `01 01 0C 00 00 00 00 00` + data_size 40960 + root hash 32 bytes + zeros), size field `00 01 00 00` at byte 4092 of lblk 17; hole lblk 10..15; orphan list back to its previous head (empty: `s_last_orphan` 0, or the orphan file slot zero) | traced |
| **EXT4-VAL-VERITY-005** (20480 bytes, `block_size` 1024) | rows 010 of 11.6 (1 KiB-fs and 4 KiB-fs variants); descriptor `log_blocksize` 10; root hash = digest of the 1024-byte tree block | traced |
| **VERITY-039** (signature 16128) | row 039: descriptor 16384 bytes at lblk 16..19 (header 256 + signature DER 16128), size field `00 40 00 00` at byte 4092 of lblk 20; needs the same signing cert in `.fs-verity` for any later open (`fsverity_create_info` re-verifies, VO:215) | traced |
Common to every verity base: no checksum covers the tree or descriptor (the file digest is the integrity value), the inode carries `i_checksum` only; `EXT4_VERITY_FL` is the only inode marker; `s_feature_ro_compat` 0x8000 from mkfs. File length of the image: unchanged. Journal: clean after unmount. The blocks written through the cache may exist as **unwritten** extents only transiently (11.5 step 3).

---

## 14. Traps (a build written from what an option is for would miss these)

1. **Bare `-o test_dummy_encryption` is v2 in v7.3** (FP:813), not v1. The dummy key is random per boot: v2 identifiers and ciphertext are not reproducible; v1 uses the fixed descriptor `42*8`.
2. **`test_dummy_encryption` encrypts everything new in unencrypted directories, root and lost+found included**; the root itself and existing files stay plain. No special file is encrypted.
3. **A v1 policy needs no key to be set; a v2 policy needs the identifier added by the same user.** `mknod` in an encrypted dir needs the key even though the node is plain.
4. **Policy set only on an empty directory; the root is refused (EPERM); lost+found is allowed** and keeps its empty blocks (a directory that mke2fs/e2fsck then expects to be unencrypted).
5. **PAD_32 and long symlinks clamp silently** (name 250 -> 255, symlink target 4093 -> ct 4093); symlink `i_size` = ct + 2 and the text carries a le16 prefix and a NUL; the fast/slow decision counts `ct + 3` (<= 60 fast, EXTENTS **cleared** for fast).
6. **`log2_data_unit_size` 12 on a 4096 volume is stored as 12**, not 0: equal behaviour, unequal policy (`-EEXIST` on a later set with 0). `IV_INO_LBLK_*` accepts only `du_bits == blkbits` (with `huge_file`), needs `stable_inodes`, XTS contents; `IV_INO_LBLK_32` needs bs == PAGE_SIZE.
7. **The tail of an encrypted file's last block is ciphertext**, and zero-outs of unwritten extents write non-zero ciphertext: no zero-byte check on an encrypted data block is valid.
8. **The context location depends on the inode size** (256: inode+164..; 128: external block allocated at the first free block of the inode's group). With `-I 128` there is also an `i_file_acl` and an extra block.
9. **`EXT4_IOC_SET_TUNE_SB_PARAM` wipes `s_mount_opts`, writes primary + all backups, does not set `s_encrypt_algos`, and accepts feature combinations mke2fs refuses** (`verity` without `extent`, `encrypt` with bs > PAGE_SIZE). Only the primary and the first two backups are journaled; needs `CAP_SYS_ADMIN`, a writable mount, an fd on the fs.
10. **`FS_IOC_GET_ENCRYPTION_PWSALT` writes the salt (a v4-shaped UUID) into the primary sb on first call**; mke2fs leaves it zero.
11. **Enabling verity touches mtime and ctime** (`ext4_truncate`, twice on failure) and needs the file writable by the caller although the fd is read-only; any writable fd -> `-ETXTBSY`.
12. **The tree starts at the next 64 KiB boundary after `i_size`, even when i_size is already a multiple (then at i_size)**; descriptor starts at the next fs block after the tree; the size field is the last 4 bytes of the block holding the descriptor end, **in the next block when the end is within 3 bytes of (or on) a boundary**. `i_size` and `i_disksize` do not include any of it, but the last extent does: a reader locates the descriptor from the **last extent end**.
13. **Empty and one-block files have no tree**: 0 bytes -> root hash all zero; <= one block -> root hash is the digest of the zero-padded block; descriptor still lands at `M` (lblk 0 for an empty file, lblk 16 for 1..65536 bytes).
14. **`block_size` is the tree block size, bounded by min(fs block, PAGE_SIZE) and >= 1024**: on a 4096-page host a 16384 fs block still takes at most 4096; on a 4096-fs-block volume a 1024 tree block sits in the first quarter of an fs block.
15. **The 2^23 tree-block cap applies only when `block_size != PAGE_SIZE`**; 8 levels max; `-EFBIG` otherwise. Tree sizes are in tree blocks, not fs blocks.
16. **Data not flushed before the ioctl is allocated after the tree** (physical order), and the tree/descriptor blocks are allocated as unwritten first under default dioread_nolock.
17. **A signed file cannot be written without a trusted key and cannot be reopened without it**; an arbitrary signature blob is accepted only on a kernel without builtin signature support (stub), in which case it is stored unchecked.
18. **Crash/interrupt forms**: before the final transaction the inode is on the orphan list (list or orphan file), no VERITY_FL, blocks past EOF; for the encrypted-inode window (`ENCRYPT_FL` without context) there is no kernel path: the context is created in the creating transaction (C:171-191); a form without the context needs no-journal and a lost write (`unobserved`, CRYPT-6013).
19. **Encrypted + verity**: tree and descriptor are encrypted with the file's key at DUN = their logical block number; data hashes are over plaintext. A file with `ENCRYPT_FL` loses data=journal (always ordered).
20. **Records vs code**: EXT4-GRD-VERITY-021 is 18 blocks (not 17); VERITY-4000's descriptor is at lblk 4129, not "the next block"; the CRYPT-012 bare-option entry (v1) contradicts FP:813.
