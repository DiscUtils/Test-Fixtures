# Reader trace: kernel ext4 driver, encryption / verity / quota

Reader: linux v7.3 (`linux:` = `corpus-src/linux/v7.3`). Scope: `fs/crypto/`, `fs/verity/`, `fs/quota/`, `fs/ext4/{crypto,verity,super,inode,file,dir,namei,symlink,readpage,orphan,xattr,ialloc,extents,ioctl}.c`, `kernel/user*.c`. Older tags only where stated (`@tag`).
Marks: **T** traced (code followed), **D** documented (stated in a source comment or doc, not followed), **U** unobserved (code does not settle it; reason given).
Vocabulary (conventions s3): `reads-as-valid`, `refuse-mount`, `mount-ro-only`, `error-on-access`, `remount-ro`, `warn-continue`, `not-detected`, `unobserved`. Error names are the kernel's `-E*`.
`ext4_error*` = `__ext4_error*` -> `ext4_handle_error` (linux:fs/ext4/super.c:696-749): sets `s_mount_state |= EXT4_ERROR_FS`; `errors=continue` returns; `errors=remount-ro` sets `EXT4_FLAGS_EMERGENCY_RO` (not `SB_RDONLY`); `errors=panic` panics; the journal is aborted unless `continue`. `fscrypt_warn`/`fsverity_err`/`quota_error`/`ext4_warning` only print (T: each is a printk wrapper; `quota_error` macro body is in `include/linux/quotaops.h`, not in the tree: U for its body).

## 0. Switches

| Switch | Effect | Default build |
|---|---|---|
| `CONFIG_FS_ENCRYPTION` | off: `fscrypt_file_open` returns `-EOPNOTSUPP` for an `IS_ENCRYPTED` inode, `__fscrypt_prepare_readdir`, `fscrypt_setup_filename` (encrypted dir), `fscrypt_fname_disk_to_usr`, `fscrypt_get_symlink` all `-EOPNOTSUPP`, `fscrypt_has_permitted_context` returns 0 (linux:include/linux/fscrypt.h:580-584,678-690,708-714,740-745,775-778,816-822); `sb->s_cop` unset (super.c:5497-5499) | U (Kconfig has no default: fs/crypto/Kconfig:2-17) |
| `CONFIG_FS_VERITY` | off: `__fsverity_file_open` stub returns `-EOPNOTSUPP` (fsverity.h:247-250) and `fsverity_file_open` calls it for any `IS_VERITY` inode (fsverity.h:313-318); `sb->s_vop` unset (super.c:5500-5502); `ext4_verity_in_progress` false (ext4.h:2124-2128) | U (fs/verity/Kconfig:3-32, no default) |
| `CONFIG_FS_VERITY_BUILTIN_SIGNATURES` | off: `fsverity_verify_signature` stub returns 0, so a signature in the descriptor is never checked and `require_signatures` does not exist (fsverity_private.h:159-176; init.c:15-25) | U (Kconfig:34-49, no default) |
| `fs.verity.require_signatures` sysctl | 1: a descriptor with `sig_size == 0` fails with `-EPERM` (signature.c:61-67); default 0 (`int fsverity_require_signatures;` signature.c:28) | 0 (T) |
| `CONFIG_QUOTA`, `CONFIG_QFMT_V2` | with either off, a read-write mount of a volume with the `quota` or `project` feature is refused (`ext4_feature_set_ok`, super.c:3696-3703); quota code in super.c is `#ifdef CONFIG_QUOTA` (5503-5510, 5719-5726); format `QFMT_VFS_V1` is registered only by quota_v2.c (`dquot_load_quota_sb` returns `-ESRCH` when `find_quota_format` fails, dquot.c:2374-2376) | U (fs/quota/Kconfig:6,48, no default) |
| `__QUOTA_QT_PARANOIA` | `#define`d unconditionally at quota_tree.c:30 (v7.3) and linux:fs/quota/quota_tree.c:23 @v3.1: the paranoia checks (quota_tree.c:311-317, 390-399, 422-427, 727-733) are compiled in | on (T) |
| `CONFIG_QUOTA_DEBUG` | only the "writes happened before/after quota" printks (dquot.c:884-890, 1050-1143) | off (T: default n, quota/Kconfig:28-34) |
| `errors=` / `s_errors` | selects the action of every `ext4_error*` below | volume/mount setting (U) |
| mount `usrquota`/`grpquota`/`prjquota` | with the `quota` feature they only add `DQUOT_LIMITS_ENABLED` per type (`quota_mopt`, super.c:7297-7308); usage tracking is on regardless | T |
| `test_dummy_encryption` | needs the `encrypt` feature, else `-EINVAL` (super.c:2754-2758); a dummy policy only supplies a key on demand (keysetup.c:485-491) | off |
| host `PAGE_SIZE` | `ext4_check_large_folio` (below), `IV_INO_LBLK_32` (policy.c:189-195), verity `log_blocksize` upper bound `PAGE_SHIFT` (open.c:83) and the tree-size test `block_size != PAGE_SIZE` (open.c:149) | U (host) |

---

# A. Encryption

## A1. Mount-time checks (superblock)

Order in `__ext4_fill_super`: `ext4_check_opt_consistency` (5424) -> `ext4_check_large_folio` (5430) -> ... -> `ext4_check_feature_compatibility` (5448) -> geometry (5464). T.

| Check | Condition | Outcome |
|---|---|---|
| `ext4_check_large_folio` super.c:5134-5150 | `encrypt` feature set **and** `sb->s_blocksize > PAGE_SIZE` (strict `>`) | `ext4_msg` "bs(%lu) > ps(%lu) unsupported for encrypt", `-EINVAL`, mount refused (`refuse-mount`), no `ext4_error`. The check runs before feature-compat, so it fires first on a 64 KiB volume with `encrypt`. Only `encrypt` is in `err_str` at v7.3 (no verity/quota term). Block size <= PAGE_SIZE: no effect. Host-dependent: U for any given host (page size) |
| `ext4_check_feature_compatibility` super.c:4833-4837 | `ext4_has_feature_encrypt(sb) && es->s_encryption_level != 0` | `ext4_msg` "Unsupported encryption level %d", `-EINVAL`, `refuse-mount`. The field is read only here and only when `encrypt` is set (grep of fs/: ext4.h:1453 definition, super.c:4833-4835 only). Order: after `ext4_feature_set_ok` (4810) and the DAX checks (4813-4831) |
| `ext4_feature_set_ok` super.c:3649-3656 | `encrypt` bit is in `EXT4_FEATURE_INCOMPAT_SUPP` (ext4.h:2353-2365, unconditional) | known; the mount is not refused for lack of `CONFIG_FS_ENCRYPTION` at this point |
| `s_encrypt_algos[4]`, `s_encrypt_pw_salt[16]` | `s_encrypt_algos`: no reader (grep over `linux/v7.3/fs`: only the ext4.h:1480 definition). `s_encrypt_pw_salt`: read/written only by `ext4_ioctl_get_encryption_pwsalt` | the algorithm list (zero, 1/4, 2/3, any value) is not read: not checked |
| `ext4_ioctl_get_encryption_pwsalt` crypto.c:83-124 | needs `encrypt` feature else `-EOPNOTSUPP`; if the 16 bytes are all zero it generates a random UUID, journals the superblock (writes), then copies out | T. A reader that never calls the ioctl does not touch the field |
| `stable_inodes` compat bit | never refuses a mount (compat features are not checked: `EXT4_FEATURE_COMPAT_SUPP` ext4.h:2351). Read only by `ext4_has_stable_inodes` -> `supported_iv_ino_lblk_policy` (policy.c:147-153) and by the UUID-change ioctl (ioctl.c:1220-1224: `-EOPNOTSUPP`) | T |
| ioctl gate | `FS_IOC_SET_ENCRYPTION_POLICY`, `GET_ENCRYPTION_PWSALT`, `GET_ENCRYPTION_POLICY`, `_EX`, `ADD_ENCRYPTION_KEY`, `REMOVE_ENCRYPTION_KEY` (+`_ALL_USERS`), `GET_ENCRYPTION_KEY_STATUS`, `GET_ENCRYPTION_NONCE` each `-EOPNOTSUPP` without the `encrypt` feature (ioctl.c:1816-1857) | T |
| reading does not test the feature | grep of `ext4_has_feature_encrypt` in fs/ext4: ioctl.c (the gates above), crypto.c:90, super.c:2754, 4833, 5085 (data=journal warning), 5138. `ext4_set_inode_flags` sets `S_ENCRYPTED` from `EXT4_ENCRYPT_FL` alone (inode.c:5165-5166); `sb->s_cop` is set unconditionally when `CONFIG_FS_ENCRYPTION` (super.c:5497-5499) | encrypted inodes on a volume without the feature are read through the same fscrypt paths (T) |
| data=journal | `encrypt` set + `data=journal`: `ext4_msg` KERN_WARNING "encrypted files will use data=ordered" only (super.c:5085-5089) | warn-continue |
| journal inode | `IS_ENCRYPTED(journal_inode)` -> journal rejected (super.c:5948; function not read beyond that line: U) | lead |

## A2. Context fetch: `ext4_get_context` (crypto.c:126-130)

`ext4_xattr_get(inode, index 9, name "c", buf, 40)` (`sizeof(union fscrypt_context)` = 40, fscrypt_private.h:99-103). Called with `len` = 40 from `fscrypt_get_encryption_info` (keysetup.c:677) and from `fscrypt_get_policy` (policy.c:468). T.

`ext4_xattr_get` (xattr.c:708-727): forced shutdown -> `-EIO`; name length > 255 -> `-ERANGE`; then in-inode (`ext4_xattr_ibody_get`, xattr.c:646-695), and only on `-ENODATA` the block (`ext4_xattr_block_get`, 586-643).
- in-inode: `EXT4_STATE_XATTR` clear -> `-ENODATA` (657-658); entry not found -> `-ENODATA` (via `xattr_find_entry`, body not read: U for its corrupt-entry errors); value size > `EXT4_XATTR_SIZE_MAX` -> `-ERANGE`; value size > 40 -> `-ERANGE` (674-675, no fall-through to the block: the error is not `-ENODATA`); else the value.
- block: `i_file_acl == 0` -> `-ENODATA`; block read error; `ext4_xattr_check_block` failure returned as is (body not read: U which errno); entry not found -> `-ENODATA`; size > 40 -> `-ERANGE`.
- Returns the value size in bytes (0 is possible).
Consequences: no xattr (index 9, name `c`) in either place -> `-ENODATA`; a value longer than 40 -> `-ERANGE`; a context stored in an external block works the same as in-inode (xattr.c:720-724).
No index-9 handler exists in `ext4_xattr_handler_map` (xattr.c:88-99), so the context is skipped by `listxattr` (`ext4_xattr_prefix` returns NULL: U for the body, the handler-map absence is T) and `ext4_xattr_list_entries` does not list it (xattr.c:738-740). The attribute is read only by number through `ext4_get_context`.

## A3. Context validation: `fscrypt_get_encryption_info(inode, allow_unsupported)` (keysetup.c:668-710)

Step order (T):
1. key already set up (`fscrypt_has_encryption_key`) -> 0.
2. `get_context` (A2). `res < 0`: if `res == -ERANGE && allow_unsupported` -> 0 (treated as no key); else `fscrypt_warn("Error %d getting encryption context")`, return `res` (`-ENODATA`, `-ERANGE`, `-EIO`, ...).
3. `fscrypt_policy_from_context` (policy.c:403-449): `fscrypt_context_is_valid(ctx, size)` = `size >= 1 && size == fscrypt_context_size(ctx)` where the size is 28 for version byte 1 (`FSCRYPT_CONTEXT_V1`), 40 for version byte 2, **0 for any other version byte (0, 3..255)** (fscrypt_private.h:109-127). Mismatch -> `-EINVAL`: with `allow_unsupported` -> 0 (no key), else `fscrypt_warn("Unrecognized or corrupt encryption context")` and `-EINVAL`. This step does not validate modes/flags/reserved.
4. `fscrypt_supported_policy` (A4). False: `allow_unsupported` -> 0; else `-EINVAL` (no message here; the reason is printed inside).
5. `fscrypt_setup_encryption_info` (A5) with `need_dirhash_key = IS_CASEFOLDED(inode) && S_ISDIR(inode->i_mode)`; `-ENOPKG` with `allow_unsupported` -> 0; `-ENOKEY` -> 0 (always).
Returns 0 with no key set up in the "treated as no key" cases; callers then see `fscrypt_has_encryption_key() == false`.

Callers and their flag (T):
| Caller | `allow_unsupported` | Path |
|---|---|---|
| `fscrypt_require_key` (fscrypt_private.h:746-757): `IS_ENCRYPTED` -> `get_encryption_info(false)`, then no key -> `-ENOKEY` | false | `fscrypt_file_open` (hooks.c:38), `__fscrypt_prepare_setattr` for `ATTR_SIZE` (hooks.c:169-170), `fscrypt_prepare_setflags` (hooks.c:199), `fscrypt_policy_to_inherit(dir)` (policy.c:730-735: creating a name/inode/symlink in an encrypted dir) |
| `fscrypt_get_symlink` (hooks.c:377) | false | readlink / follow |
| `__fscrypt_prepare_readdir` (hooks.c:161-165) | true | `ext4_readdir` (dir.c:143), `htree_dirblock_to_tree` (namei.c:1062-1066) |
| `fscrypt_setup_filename(dir, name, lookup, ...)` (fname.c:356) | `lookup` (1 for `ext4_lookup` via `__fscrypt_prepare_lookup`, hooks.c:119-131; 0 for creation) | lookups, create |
| `fscrypt_has_permitted_context` (policy.c:696-701) | true, for parent then child | A7 |
| `fscrypt_d_revalidate` (fname.c:508) | true | dentry revalidation |
Other ext4 callers of `ext4_fname_setup_filename` pass their own `lookup` value (not enumerated: U).

Error vocabulary summary for a bad context on an **encrypted regular file open** (`fscrypt_file_open`, via `ext4_file_open` file.c:977): `-ENODATA` (no xattr), `-ERANGE` (> 40 bytes), `-EINVAL` (bad version/size/policy), `-ENOKEY` (valid, key absent). None raises `ext4_error`; the volume stays mounted. The failing open also happens before `fsverity_file_open` (file.c:977-983).

## A4. `fscrypt_supported_policy` (policy.c:321-331), ordered

Unknown policy version -> false (cannot happen after step 3).
**v1** (`fscrypt_supported_v1_policy`, 200-232), first failing test wins (each prints `fscrypt_warn`):
1. modes: contents/filenames pair not in `{AES-256-XTS(1)/AES-256-CTS(4), AES-128-CBC(5)/AES-128-CTS(6), Adiantum(9)/Adiantum(9)}` (72-87). Mode values 0, 2, 3, 7, 8, 10 and every other value fail; the SM4 pair (7,8) and HCTR2 (10) are v2-only.
2. flags: any bit outside `PAD_MASK(0x03) | DIRECT_KEY(0x04)` (212-217).
3. `DIRECT_KEY` set and not (`contents == filenames` and mode `ivsize >= offsetofend(iv, nonce)` = 24): only Adiantum (ivsize 32) passes; AES modes (ivsize 16) fail (102-120, modes table keysetup.c:17-78).
4. `IS_CASEFOLDED(inode)` (the inode's `EXT4_CASEFOLD_FL`) -> false "v1 policies can't be used on casefolded directories" (224-229).
**v2** (`fscrypt_supported_v2_policy`, 234-307), in this order:
1. modes: v1 pairs plus `{AES-256-XTS/AES-256-HCTR2(10), SM4-XTS(7)/SM4-CTS(8)}` (89-100); everything else fails.
2. flags: bit outside `PAD_MASK | DIRECT_KEY | IV_INO_LBLK_64(0x08) | IV_INO_LBLK_32(0x10)` (248-255).
3. more than one of `DIRECT_KEY`, `IV_INO_LBLK_64`, `IV_INO_LBLK_32` (257-264).
4. `log2_data_unit_size != 0`: ext4 sets `supports_subblock_data_units = 1` (crypto.c:241), else fail (267-271); `> i_blkbits` or `< 9` fail (272-278: comparison on the inode's `i_blkbits`, i.e. filesystem block size bits; value equal to `i_blkbits` is allowed); `!= i_blkbits` with `IV_INO_LBLK_32` fails (279-289). Value 0 means "block size" (`fscrypt_policy_v2_du_bits`, fscrypt_private.h:202-207).
5. `DIRECT_KEY`: as v1 step 3 (291-294).
6. `IV_INO_LBLK_64|32`: `supported_iv_ino_lblk_policy` (122-198), in order: contents mode must be AES-256-XTS (136); `has_stable_inodes` -> ext4 `stable_inodes` compat bit, else fail (147-153); `has_32bit_inodes` (ext4 sets 1, crypto.c:240) (162-167); `fscrypt_max_file_dun_bits(sb, du_bits) > 32` fails (173-179) where the value is `fls64(s_maxbytes - 1) - du_bits` (fscrypt_private.h:363-366) and ext4 sets `s_maxbytes` = min(`(2^32-1) << blkbits`, upper limit) (super.c:5312, 3467-3495): derived, with the extent limit, `fls64 = 32 + blkbits`, so the value is 32 (accepted) when `du_bits == blkbits` and `32 + blkbits - du_bits` (> 32) when `log2_data_unit_size < blkbits` -> refused (derived from `ext4_max_size`; the non-`huge_file` upper limit at super.c:3474-3480 lowers it: not evaluated, U); `IV_INO_LBLK_32` with `sb->s_blocksize != PAGE_SIZE` fails (189-195).
7. `__reserved[3]` not all zero fails (301-304). (Last, so a context failing earlier reports the earlier reason; the errno is the same.)
All failures -> `-EINVAL` in `get_encryption_info(false)`; `allow_unsupported` callers see "no key".
Not checked: the master key descriptor/identifier bytes (looked up later, A5); the `nonce` (any 16 bytes); `__reserved` of a v1 context (there is none); the byte-order of `flags`; filenames mode for an inode that only uses contents (both modes are validated as a pair regardless of the inode type).
The **mode values** meaning: v7.3 maps 7 -> SM4-XTS, 8 -> SM4-CTS (keysetup.c:48-62; uapi header `git show v7.3:include/uapi/linux/fscrypt.h`). A v1 policy with the pair (7,8) fails step v1.1.

## A5. Key setup and the no-key result (keysetup.c:580-648, 461-548)

`select_encryption_mode`: regular -> contents mode, directory/symlink -> filenames mode, anything else `-EINVAL` + WARN (82-95). `setup_file_encryption_key`: `fscrypt_policy_to_key_spec`; `fscrypt_find_master_key(sb, spec)`:
- not found: test_dummy_encryption policy equal -> key added on demand (485-491); else v2 policy -> `-ENOKEY`; v1 policy -> legacy per-task keyring search (`fscrypt_setup_v1_file_key_via_subscribed_keyrings`, keysetup_v1.c, key description prefix `ext4:`/`fscrypt:`: U, runtime state) (493-503).
- found: `mk_present` false (key removed) -> `-ENOKEY` (507-511); `fscrypt_valid_master_key_size` fails (v1: size < mode keysize, others: size < mode security_strength) -> `-ENOKEY` + warn (429-449, 513-516); derivation per version (v1: `fscrypt_setup_v1_file_key`; v2: `fscrypt_setup_v2_file_key`: DIRECT_KEY -> per-mode key with nonce in the IV, IV_INO_LBLK_64 -> per-mode key from (master, mode, `sb->s_uuid`), IV_INO_LBLK_32 -> same + hashed inode number, else per-file key from nonce; 354-410).
- crypto API missing -> `-ENOPKG` (keysetup.c:108-113) which `get_encryption_info(false)` returns and `(true)` maps to "no key".
`-ENOKEY` becomes 0 in `fscrypt_get_encryption_info` (707-708), so every "key not available" outcome is a successful call without a key; the user-visible `-ENOKEY` comes from `fscrypt_require_key`.
Whether a key is present is runtime state (U): the on-disk context alone never decides it.
IV: `fscrypt_generate_iv` (crypto.c:81-99): index = data-unit index in the file; IV_INO_LBLK_64: `index | (i_ino << 32)`; IV_INO_LBLK_32: `(u32)(hashed_ino + index)`; DIRECT_KEY: 16-byte nonce appended (offset 8). So ciphertext depends on the logical data-unit index, the inode number (IV_INO_LBLK_*) and `sb->s_uuid` (`super_set_uuid(sb, es->s_uuid, 16)`, super.c:5511; IV_INO_LBLK_* key derivation 262-264) (T).

## A6. Open, truncate, directory access

- `ext4_file_open` order (file.c:962-1000): emergency/forced-shutdown test, `ext4_sample_last_mounted`, `fscrypt_file_open`, `fsverity_file_open`, jinode attach (write), `dquot_file_open`.
- `fscrypt_file_open` (hooks.c:32-71): `fscrypt_require_key(inode)` first (A3 errors; no key -> `-ENOKEY`); then, if the parent dentry's inode is encrypted (an RCU peek at `d_parent`, 53-61), `fscrypt_has_permitted_context(parent, inode)` else `-EPERM` + `fscrypt_warn("Inconsistent encryption context (parent directory: %llu)")` (62-68). The unencrypted-child case also lands here (A7). For an unencrypted file in an unencrypted parent nothing happens.
- Without the key a regular file is **not readable** (no raw-ciphertext path): `-ENOKEY` at open. `i_size` and attributes are still reported (`stat` needs no key); truncate with `ATTR_SIZE` needs the key (hooks.c:167-172). Reading ciphertext without the key is only possible below the driver (block device, e2fsprogs).
- Directory `open` (`ext4_dir_open`, dir.c:687-696) does no fscrypt work; the key is looked up in `readdir`/`lookup`.
- `ext4_readdir` (dir.c:130-342): `fscrypt_prepare_readdir(inode)` -> `get_encryption_info(dir, true)` (A3): for a context that is missing it returns `-ENODATA` and the readdir fails; for a corrupt/unsupported context or `-ERANGE` it returns 0 (listing in no-key form). Then names via A7/A8 below.

## A7. Policy of child vs parent: `fscrypt_has_permitted_context(parent, child)` (policy.c:663-718)

Order (T):
1. child is not regular/directory/symlink -> 1 (permitted). So sockets/FIFOs/devices with or without the flag/context are never checked. (668-671)
2. parent not `IS_ENCRYPTED` -> 1. (674-675)
3. child not `IS_ENCRYPTED` -> 0. (678-679)
4. `fscrypt_get_encryption_info(parent, true)`; error -> 0. Same for child (696-701). A child whose context xattr is missing returns `-ENODATA` here -> 0 -> forbidden.
5. `fscrypt_get_policy` of both (451-473): key set up -> cached policy; else `get_context` (`-ERANGE` mapped to `-EINVAL`) and `policy_from_context` (no support check).
6. both `-EINVAL` -> 1 (so unrecognised-context files can be deleted); any other error in either -> 0.
7. `fscrypt_policies_equal` (29-36): same `version` and `memcmp` of `fscrypt_policy_size` bytes: v1 = 12 bytes, v2 = 24 bytes (version, modes, flags, `log2_data_unit_size`, `__reserved[3]`, 16-byte identifier). The nonce is not compared. A policy with `log2_data_unit_size` 12 is not equal to one with 0. Both unsupported-but-identical policies compare equal (the support check is not applied here).
Callers: `ext4_lookup` (namei.c:1794-1802: only when `IS_ENCRYPTED(dir)` and the child is a directory or symlink; mismatch -> `ext4_warning("Inconsistent encryption contexts: %llu/%llu")`, `iput`, `-EPERM`); `fscrypt_file_open` (A6, regular files); link/rename (`__fscrypt_prepare_link` -> `-EXDEV`, hooks.c:74-87; `__fscrypt_prepare_rename`, 91-117). No ext4_error; volume stays mounted. Directory entries of a regular file are **not** checked at lookup, only at open.
Lookup of a name in a directory whose own context is bad is decided before this (A3 + A8).

## A8. Names

Reading (`fscrypt_fname_disk_to_usr`, fname.c:267-316), called from `ext4_readdir` (dir.c:314), `htree_dirblock_to_tree` (namei.c:1118), `ext4_dx_readdir` through it:
1. name is `.` or `..` (compares the on-disk bytes, `name_is_dot_dotdot`) -> copied through unchanged (276-281). Elsewhere `.`/`..` are not special: any entry with those bytes passes.
2. `iname->len < 16` -> `-EUCLEAN` (283-284), **before** the key test: applies with and without the key and for every cipher mode. In the linear loop `goto errout` returns `-EUCLEAN` from `readdir` (entries emitted earlier in the same call are returned by `getdents64`, the error on the next call: fs/readdir.c:404-417); in the htree fill it aborts the fill (`count = err`, namei.c:1121-1124) and `ext4_dx_readdir` returns it (dir.c:617-621). No `ext4_error`.
3. key present -> `fname_decrypt`: `crypto_skcipher_decrypt` over the entire on-disk name length, then `oname->len = strnlen(..)` (stripping NUL padding) (137-164). Failure -> `fscrypt_err` + errno. The on-disk length is **not** required to be a multiple of the policy pad or of 16 (CTS and HCTR2/Adiantum accept any length >= 16: U for the crypto API, the filesystem code has no such test).
4. key absent -> no-key name: base64url of {dirhash[2], up to 149 ciphertext bytes, and for longer names a SHA-256 of the remainder} (289-315). Dirhash is the dirent hash for a casefolded directory (dir.c:305-311) else 0 in `readdir`; the htree path passes `hinfo->hash`.
Lookup (`fscrypt_setup_filename`, fname.c:342-417; `lookup`=1): `.`/`..` or unencrypted dir -> plain. Else `get_encryption_info(dir, true)` (error returned). Key present: `fscrypt_fname_encrypted_size(dir, len, NAME_MAX)`: `orig_len > 255` -> `-ENAMETOOLONG` (166-180: `encrypted = max(len,16)`, rounded up to `4 << (flags & 3)`, then `min(encrypted, 255)`), encrypt, compare bytes (`fscrypt_match_name`, 434-454). Key absent: `iname->len > 252` -> `-ENOENT`; base64url decode must give at least 9 bytes and either <= 149+8 bytes or exactly 189, else `-ENOENT` (386-400); the decoded ciphertext (<= 149 bytes) is compared byte for byte; longer names via SHA-256 (446-452). `ext4_lookup` itself returns `-ENAMETOOLONG` for `d_name.len > 255` first (namei.c:1768-1769).
Htree lookup: `dx_probe` hashes `fname_name(fname)` = the on-disk (ciphertext) name for an encrypted non-casefolded directory; for `IS_ENCRYPTED && IS_CASEFOLDED` the hash was computed earlier (siphash over the casefolded plaintext, `ext4_fname_setup_ci_filename`, namei.c:1361-1397, 823-832). For a long no-key name (`disk_name.name == NULL`) the hash comes from the no-key name (`fname->hash`, crypto.c:10-20). T.
`ext4_fname_setup_ci_filename` skips casefold work for an encrypted directory without a key (namei.c:1370-1374).
Not checked: the on-disk name length is not compared with the `PAD_*` flag; names do not need to be unique after decryption; a dirent whose name length is >= 16 but whose bytes decrypt to a name containing `/` or `\0` is returned as decrypted (strnlen stops at the first NUL; `/` is not tested).

## A9. Symlinks

`ext4_iget` (inode.c:5605-5649): for `S_ISLNK`: immutable/append flag -> `ext4_error_inode` + `-EFSCORRUPTED` (5607-5613); then `IS_ENCRYPTED` -> `ext4_encrypted_symlink_inode_operations` **without** the fast-symlink length checks (5614-5615; those run only in the unencrypted fast branch, 5616-5647). `i_size` of an encrypted symlink is therefore not validated at iget.
`ext4_encrypted_get_link` (symlink.c:26-56): no `dentry` (RCU) -> `-ECHILD`; `ext4_inode_is_fast_symlink` (inode.c:151-164: without `ea_inode`: `S_ISLNK && i_blocks - ea_blocks == 0` and not inline data; with `ea_inode`: `i_size != 0 && i_size < 60`) -> `caddr = i_data`, `max_size = 60`; else `ext4_bread(inode, 0, 0)`: NULL -> `EXT4_ERROR_INODE("bad symlink.")` + `-EFSCORRUPTED`; `max_size = s_blocksize`.
`fscrypt_get_symlink` (hooks.c:355-428), order: cached `i_link` -> return; `get_encryption_info(false)` (errors A3, key absent is not an error); `max_size < 3` -> `-EUCLEAN`; `len = le16(sd->len)`; `len == 0` -> `-EUCLEAN`; `len + 2 > max_size` -> `-EUCLEAN` (so len up to 58 in an `i_data` fast link, up to `blocksize - 2` in a block); then `fscrypt_fname_disk_to_usr(inode, 0, 0, len bytes)`: **`len < 16` -> `-EUCLEAN`** (fname.c:283), decrypt or no-key encode; decrypted/encoded `name[0] == '\0'` -> `-EUCLEAN` (407-409). No `ext4_error` (only `EXT4_ERROR_INODE` for the missing block). T.
The writer limit (ciphertext <= block size - 3 via `max_len - sizeof(sd) - 1`, hooks.c:274-278; `disk_link.len` > 60 selects a block, namei.c:3370-3440: body not read: U) is stricter than the reader limit above by one byte; the reader does not compare `i_size` with `len + 2`. Unencrypted symlinks: block size - 1 (`fscrypt_prepare_symlink` hooks.c:252-259).
`i_size` is not consulted by the reader of an encrypted symlink except through `ext4_inode_is_fast_symlink` in the `ea_inode` variant; `stat` size is replaced by the decoded target length (`fscrypt_symlink_getattr`, hooks.c:451+, symlink.c:58-66; body of the getattr after line 458 not read: U).

## A10. File contents

Read path (`ext4_read_folio` / `ext4_readahead` -> `ext4_mpage_readpages`, readpage.c:137-357): block mapped (`EXT4_MAP_MAPPED`) -> bio with `fscrypt_set_bio_crypt_ctx(bio, inode, pos, ...)` (284) decrypted by blk-crypto (hardware or fallback; the crypto itself is U, outside the tree). A block that is a hole or an unwritten extent has `EXT4_MAP_MAPPED` clear (227-234; initialized extent -> MAPPED extents.c:4343-4358; unwritten buffered READ -> `EXT4_MAP_UNWRITTEN` only, "a read from the block returns 0s", extents.c:4041-4050) and is zero-filled (254-257) without any decryption. A mapped block whose bytes are all zero is decrypted like any other (no content test). Partial or discontiguous folios fall back to `block_read_full_folio` (304-312). An `ext4_map_blocks` error zero-fills the folio and unlocks it without uptodate (219-225) -> `-EIO` to the caller. Inline data: `ext4_has_inline_data` -> `ext4_readpage_inline` before this path (329-333); inline.c has no fscrypt call in its data path (grep: only inline.c:1282, a `fscrypt_str` in the directory listing) -> an inode with both `EXT4_ENCRYPT_FL` and `EXT4_INLINE_DATA_FL` is read without decryption: **U for the open path** (`fscrypt_file_open` still requires the key first), T for the absence of a decrypt call in inline.c. `ext4_iget` has no test against that flag pair (inode.c:5469-5478 tests only inline+extents). `__ext4_iget`'s only encryption-related work is `S_ENCRYPTED` (inode.c:5165) and the symlink ops choice (A9).
Allocated-but-zero ciphertext: decrypts to pseudorandom bytes (T above, not a hole).
Sub-folio data units: `fscrypt_mergeable_bio`, du bits (readpage.c:271-272) U for the block layer.
`fallocate`: `FALLOC_FL_COLLAPSE_RANGE` and `INSERT_RANGE` on an `IS_ENCRYPTED` inode -> `-EOPNOTSUPP` (extents.c:4957-4963). `ext4_move_extents` refuses encrypted inodes (move_extent.c:465, body not read: U). Zero-range of encrypted files uses `fscrypt_zeroout_range` (inode.c:418-422): writer side.

## A11. Special cases

- Root inode with `EXT4_ENCRYPT_FL`: mount tests only `S_ISDIR`, `i_blocks`, `i_size` (super.c:5630-5642): mount succeeds, `S_ENCRYPTED` set. Lookup under root: `fscrypt_setup_filename` (A8) with the root's context: missing -> `-ENODATA` from every lookup; unsupported/corrupt/no key -> no-key lookup: plaintext names longer than 252 chars or not decoding to >= 9 bytes (any name with a character outside base64url, e.g. `lost+found`) -> `-ENOENT`; with the key the plaintext is encrypted and matches no stored plaintext name -> `-ENOENT`. `.` and `..` are exempt (fname.c:351). `readdir` of such a root: entries shorter than 16 bytes give `-EUCLEAN` (A8.2); `ext4_set_context` refuses the root (`-EPERM`, crypto.c:144-145: writer side). No `ext4_error`, `errors=` does not apply. T for the code; the concrete errno per case depends on the context bytes.
- Special file (cdev/bdev/FIFO/socket) with `EXT4_ENCRYPT_FL` and a context: never passed to `get_encryption_info` by the ext4 paths read (A7 step 1 returns first; `ext4_file_open` is for regular files). `S_ENCRYPTED` is set on the in-core inode. U for ioctl paths on such an inode.
- Context xattr on an inode **without** the flag: `ext4_set_inode_flags` takes only the flag (inode.c:5165-5166); nothing reads the context (every fscrypt entry is `IS_ENCRYPTED`-guarded: hooks.c, fscrypt_private.h:748). The xattr is not listed (A2). T.
- Lost+found: no ext4 test of inode 11 on the read path (grep of `EXT4_LPF`: none in the files read); read like any encrypted directory. The e2fsck handling is not in this trace.
- Quota files: `IS_ENCRYPTED(quota inode)` -> `-EINVAL` in `vfs_setup_quota_inode` (dquot.c:2339-2340), see C3.
- `s_cop->empty_dir = ext4_empty_dir` and the "set policy only on an empty directory" rule are in `fscrypt_ioctl_set_policy` (policy.c:550-559: `-ENOTEMPTY`, `-ENOTDIR`, `-ENOENT` for a deleted dir, `-EEXIST` for a different policy): ioctl, not a read path.
- Encrypted + verity file: key before verity (file.c:977-983); verity metadata pages are read through the same inode pagecache, so they are decrypted like data blocks (verity.c:11-19, 41-61; U for decrypt of pages beyond `i_size`: `fscrypt_set_bio_crypt_ctx` uses `pos` of the folio, no `i_size` test in readpage.c:284).

---

# B. Verity

## B1. Inode level

- `EXT4_VERITY_FL` -> `S_VERITY` in `ext4_set_inode_flags` (inode.c:5169-5170): no test of the `verity` feature, the inode type, `EXTENTS_FL` or `INLINE_DATA_FL` (T). `ext4_iget` rejects `INLINE_DATA` + `EXTENTS` together (inode.c:5471-5478, `-EFSCORRUPTED` `ext4_error_inode`).
- `verity` is `EXT4_FEATURE_RO_COMPAT_VERITY` 0x8000, in `EXT4_FEATURE_RO_COMPAT_SUPP` unconditionally (ext4.h:2216, 2377): a volume with the bit mounts read-write irrespective of `CONFIG_FS_VERITY` (U for the config); only ioctls test the feature: `FS_IOC_ENABLE_VERITY`, `FS_IOC_MEASURE_VERITY`, `FS_IOC_READ_VERITY_METADATA` -> `-EOPNOTSUPP` (ioctl.c:1889-1904).
- `ext4_dio_alignment`, `should_enable_dax` read the flag (inode.c:5131, 6255): unrelated to correctness of reads.
- `ext4_verity_metadata_pos(inode) = round_up(i_size, 65536)` (verity.c:32-35).
- A directory/symlink/other inode with `EXT4_VERITY_FL`: `S_VERITY` is set; `fsverity_file_open` runs only from `ext4_file_open` (file.c:981); `FS_IOC_ENABLE_VERITY` on it returns `-EISDIR` (directory) or `-EINVAL` (other) (enable.c:372-376; order: `file_permission(MAY_WRITE)` 358, `FMODE_READ` 366, append `-EPERM` 369-370, then dir/regular). Read paths of directories do not test `IS_VERITY` (readdir/lookup grep: none; `ext4_readpage_limit` and `block_read_full_folio` do, for regular-file reads). T for the files named; other readers of `IS_VERITY` outside ext4 are U.

## B2. Open (`ext4_file_open` -> `fsverity_file_open` -> `__fsverity_file_open` -> `ensure_verity_info`, open.c:350-393)

1. `IS_VERITY` false -> nothing (fsverity.h:313-318).
2. opened for write (`FMODE_WRITE`) -> `-EPERM` (open.c:389-390). (after `fscrypt_file_open`).
3. cached `fsverity_info` for the inode (rhashtable) -> done; else `fsverity_get_descriptor` (314-348):
   a. `get_verity_descriptor(inode, NULL, 0)` = `ext4_get_verity_descriptor` size query (verity.c:341-360) -> B3. Error -> `fsverity_err("Error %d getting verity descriptor size")`, return that error.
   b. size `> FS_VERITY_MAX_DESCRIPTOR_SIZE` (16384; the test is `>`, so 16384 passes) -> `-EMSGSIZE` (open.c:326-330). The limit includes the 256-byte descriptor and signature (`FS_VERITY_MAX_SIGNATURE_SIZE`, fsverity_private.h:98-99).
   c. read the descriptor (second call; `desc_size > buf_size` -> `-ERANGE` cannot happen with the same size) ; read error returned.
   d. `validate_fsverity_descriptor` (269-308), in order, all -> `-EINVAL` (after `fsverity_err`): size `< 256` (`sizeof *desc`); `version != 1`; `__reserved[144]` (offset 0x70) not all zero; `salt_size > 32`; `data_size != inode->i_size`; `sig_size > desc_size - 256`. Descriptor layout (uapi `git show v7.3:include/uapi/linux/fsverity.h`): version@0, hash_algorithm@1, log_blocksize@2, salt_size@3, sig_size(le32)@4, data_size(le64)@8, root_hash[64]@0x10, salt[32]@0x50, reserved[144]@0x70, signature@0x100.
4. `fsverity_create_info` (open.c:189-253): `fsverity_init_merkle_tree_params` (B4); copy the first `digest_size` bytes of `root_hash`; `compute_file_digest` over the 256 bytes with `sig_size` zeroed; `fsverity_verify_signature` (B5); allocate the verified-bitmap when `block_size != PAGE_SIZE` (`-ENOMEM` only).
5. insert into the hash; race handled.
Result codes at open for a bad verity file: B3 errors `-EFSCORRUPTED` (with `ext4_error_inode`), B2.b `-EMSGSIZE`, B2.d `-EINVAL`, B4 `-EINVAL`/`-EFBIG`, B5 `-EPERM`/`-ENOKEY`/`-EKEYREJECTED`/`-EBADMSG`. Only B3 raises `ext4_error` (so only B3 is affected by `errors=`); the volume stays mounted, the failed open is repeated on the next open (no negative cache: `ensure_verity_info` re-reads).
The same descriptor errors repeat for `FS_IOC_MEASURE_VERITY`: `fsverity_get_info` returns NULL when no info is attached -> `-ENODATA` (measure.c:34-36); the file must have been opened (open attaches the info).

## B3. Descriptor location (verity.c:271-339), `ext4_get_verity_descriptor_location`

Order (T):
1. `EXT4_INODE_EXTENTS` clear -> `EXT4_ERROR_INODE("verity file doesn't use extents")`, `-EFSCORRUPTED` (289-292). So `VERITY_FL` + block-mapped (or inline) -> this error on open.
2. `ext4_find_extent(inode, EXT_MAX_BLOCKS - 1, NULL, 0)`: an error from the extent walk is returned as is (its own `ext4_error` for corrupt trees: not traced, other area); `path[depth].p_ext == NULL` (empty extent tree) -> `EXT4_ERROR_INODE("verity file has no extents")`, `-EFSCORRUPTED` (298-303).
3. `end_lblk = ee_block + actual_len` of the **last** extent (including an unwritten one; `ext4_ext_get_actual_len`), `desc_size_pos = end_lblk << blkbits`; `< 4` -> bad (310-311); `desc_size_pos -= 4`.
4. `pagecache_read` of 4 bytes at `desc_size_pos` (read error returned; a hole or unwritten block reads zeros).
5. `desc_size > INT_MAX || desc_size > desc_size_pos` -> bad (325-326; equality allowed).
6. `desc_pos = round_down(desc_size_pos - desc_size, blocksize)`; `desc_pos < round_up(i_size, 65536)` -> bad (328-330).
bad = `EXT4_ERROR_INODE("verity file corrupted; can't find descriptor")`, `-EFSCORRUPTED` (336-338): `ext4_error_inode` -> `ext4_handle_error` (`errors=` applies, super.c:696; `remount-ro` sets emergency-RO, `panic` panics).
Consequences (T): the descriptor start is block-aligned; a descriptor ending 0..3 bytes short of a block boundary pushes the size trailer to the next block because the trailer is wherever the last extent ends; the reader only needs the trailer at the end of the last allocated block, so the descriptor may span any number of blocks (`desc_size` up to 16384 passes step 5/B2.b); no check that the tree region (between `round_up(i_size, 64K)` and `desc_pos`) has the right size, that `desc_pos` is where the tree ends, or that `desc_size >= 256` here (B2.d does that).
`pagecache_read` (41-61) uses `read_mapping_folio`; ext4_read_folio for a page at/after `i_size` for a verity inode uses `ext4_readpage_limit` = `s_maxbytes` (readpage.c:129-135), so pages past EOF are read from disk; `fsverity_get_info` is skipped for them (`folio->index < DIV_ROUND_UP(i_size, PAGE_SIZE)` test, readpage.c:335-338, 351-352), so metadata pages are not themselves verified.

## B4. Merkle tree parameters (`fsverity_init_merkle_tree_params`, open.c:38-167), order

1. hash algorithm: `hash_algorithm >= 3` or no name -> `fsverity_warn("Unknown hash algorithm number")`, `-EINVAL` (hash_algs.c:11-44: 1 = SHA-256 digest 32, 2 = SHA-512 digest 64; 0 invalid).
2. `log_blocksize < 10 || > PAGE_SHIFT || > inode->i_blkbits` -> `-EINVAL` (83-89): the upper bounds are host page size and **filesystem block size**; 10 is the lower bound.
3. `block_size < 2 * digest_size` -> `-EINVAL` (99-105): SHA-256 needs >= 64, SHA-512 >= 128; `hashes_per_block = block_size / digest_size` (SHA-256: 32 at 1024, 128 at 4096; SHA-512: 16 at 1024, 64 at 4096), `log_arity = log_blocksize - log2(digest_size)` (open.c:106-108).
4. levels: `blocks = ceil(i_size / block_size)`; while `blocks > 1`: if `num_levels >= 8` -> `-EFBIG` "Too many levels in Merkle tree" (120-124; `FS_VERITY_MAX_LEVELS` 8); `blocks = ceil(blocks / hashes_per_block)`; level start offsets.
5. total tree blocks `offset`: `(block_size != PAGE_SIZE && offset > 1<<23) || offset > ULONG_MAX` -> `-EFBIG` "Too many blocks in Merkle tree" (149-154). For `block_size == PAGE_SIZE` the 1<<23 bound does not apply.
`i_size == 0` or `i_size <= block_size`: zero levels (`blocks` is 0 or 1): the root hash covers the single data block directly; `data_size == i_size` still required (B2.d).
Not checked: the salt content; unused tail of `root_hash`; `sig_size` content when built-in signatures are off.
The failure message "Error %d initializing Merkle tree parameters" is printed by `fsverity_create_info` (open.c:204-209).

## B5. Signature (`fsverity_verify_signature`, signature.c:53-126), only with `CONFIG_FS_VERITY_BUILTIN_SIGNATURES`

`sig_size == 0`: `require_signatures` -> `-EPERM`, else 0. `sig_size > 0`: empty `.fs-verity` keyring -> `-ENOKEY` ("rejecting signed file"); `verify_pkcs7_signature` over `"FSVerity" || alg || size || digest`: `-ENOKEY`/`-EKEYREJECTED`/`-EBADMSG`/other returned; LSM hook error returned. Signatures are verified irrespective of `require_signatures`. Without the config option every descriptor (signed or not) is accepted here. Keyring contents are runtime state (U).

## B6. Read verification

- Regular read of a verity file: `ext4_read_folio`/`ext4_readahead` look up `vi = fsverity_get_info(inode)` only for folios with `index < ceil(i_size / PAGE_SIZE)` (readpage.c:335-338, 351-352). Bio path: `ext4_set_verity_work` (116-127) -> `mpage_end_io` queues `verity_work` -> `fsverity_verify_bio` (verify.c:448-468); failure sets the bio `BLK_STS_IOERR` -> the folio is not uptodate -> `-EIO` to the reader for that range (`__read_end_io`, 61-70). A bio that already failed with a status skips verification (105-106).
- Hole data (no block mapped) in a folio that is entirely a hole: `fsverity_verify_folio` before `folio_end_read` (readpage.c:254-262); failure -> `set_error_page`: folio zeroed and unlocked non-uptodate (`-EIO`). So all-hole folios are checked against the tree.
- Folios mixing holes and mapped blocks, non-contiguous blocks, or buffer-head folios go through `block_read_full_folio` (readpage.c:304-312; fs/buffer.c:2277-2379 via `git grep` @v7.3): verification happens in the bio completion handler of `block_read_full_folio` (fs/buffer.c:359-386, which queues `verify_bh`, 339-355) for mapped buffers; the zero-fill of unmapped buffers in the same function (buffer.c:2302-2316 by line number only, body past 2303 not read) is not shown to call `fsverity_verify_blocks`: **U whether hole blocks of a partly mapped folio are verified**.
- `verify_data_block` (verify.c:158-321): `data_pos >= i_size` (a block fully past EOF inside the EOF page, only with Merkle block < page size) -> block must be all zero else `fsverity_err("FILE CORRUPTED! Data past EOF is not zeroed")`, failure (196-211). Otherwise ascend from level 0: `read_merkle_tree_page` error -> `fsverity_err("Error %ld reading Merkle tree page")`, failure (247-254); a verified hash block short-circuits; descend verifying each hash block against `want_hash` (`memcmp`, mismatch at verify.c:286 -> "FILE CORRUPTED! pos=..., level=..."), finally the data block hash against the leaf (304-305). Root hash = `vi->root_hash` (273).
- Hash block "verified" cache: PG_checked or the bitmap (86-146): a corrupt tree block is re-verified when the page is re-read.
- Merkle page read: `ext4_read_merkle_tree_page` = `generic_read_merkle_tree_page(inode, index + (metadata_pos >> PAGE_SHIFT))` (verity.c:362-367; pagecache.c:20-28). Tree page position uses only `round_up(i_size, 65536)`; the tree layout in the file is "level n-1 first ... level 0 last" via `level_start` (open.c:130-135).
- Salt: `fsverity_prepare_hash_state` pads salt to the hash block size; the hash of an all-zero block is computed with the salt (`zero_digest`, open.c:156-157).
- Failure scope: only the covered range fails (`-EIO`); mount and other files unaffected; messages via `fsverity_err`, no `ext4_error`.
- 64 KiB boundary: `round_up(i_size, 65536)` (verity.c:34); the gap between `i_size` and the tree start is unallocated (T for the reader: it never reads it; no allocation check).
- `FS_VERITY_MAX_LEVELS` 8, 7-level files: bounded by B4.4/B4.5 only.
- Block size vs Merkle size: tree blocks of `log_blocksize` may be smaller than the filesystem block (down to 1024 with 4096 blocks) (B4.2).

---

# C. Quota

## C1. Enabling at mount (`ext4_enable_quotas`, super.c:7289-7322; `ext4_quota_enable`, 7248-7286)

When it runs (T):
- Read-write mount: `ext4_has_feature_quota(sb) && !sb_rdonly(sb)` in `__ext4_fill_super` (super.c:5719-5726), after `ext4_init_orphan_info` (5716) and before `ext4_orphan_cleanup` (5735). Failure -> `goto failed_mount8` = **mount refused**, error code = the one returned below.
- Read-only mount: not called there. `ext4_orphan_cleanup` (orphan.c:379-506) is the only other mount-time caller: returns early when there is no orphan list and the orphan file is empty (392-395); on a read-only mount it clears `SB_RDONLY` (421-424) and, when `quota` is set and the mount was read-only, calls `ext4_enable_quotas` (430-438): failure -> `ext4_msg(KERN_ERR, "Cannot turn on quotas: error %d")` and **cleanup continues** without quota (`quota_update` stays 0). Other early exits of the cleanup precede it: block device read-only (397-401), unknown ro-compat features (404-408), `EXT4_ERROR_FS` in `s_mount_state` (410-419: list cleared on a rw mount, left on ro).
- Remount rw: `dquot_resume` if suspended, else `ext4_enable_quotas` when the feature is set; error -> `goto restore_opts` (remount fails) (super.c:6844-6853).
- A **read-only** mount without orphans never reads any quota inode; none of C2-C6 runs (`not-detected`).

Per type (`USRQUOTA`, `GRPQUOTA`, `PRJQUOTA`; `EXT4_MAXQUOTAS` 3): the type is skipped when its superblock number is 0 (super.c:7305; `ext4_quota_enable` would return `-EPERM`, 7261-7262). So: `s_usr_quota_inum == 0` (any/all of the three) -> nothing for that type, no error; all three zero with the feature set mounts and tracks nothing. The feature bit alone enables nothing. The superblock fields are read **only** here (and in `is_special_ino`, C1.3); with the `quota` feature clear, `ext4_enable_quotas` is never called, the stale numbers are not used for quota (T).
Sequence for a non-zero number (T):
1. `ext4_check_quota_inum(type, inum)` (7234-7246, introduced between v6.1 and v6.2: absent at v6.1 `ext4_quota_enable` linux:fs/ext4/super.c:6889-6909 @v6.1, present @v6.2): USR: `inum == 3`; GRP: `inum == 4`; PRJ: `inum >= EXT4_GOOD_OLD_FIRST_INO` (11) (strict equality for 3/4, `>=` 11 for project, **no upper bound here**). Fail -> `ext4_error(sb, "Bad quota inum: %lu, type: %d")`, `-EUCLEAN` (7264-7268). `ext4_error` applies `errors=` (and sets `EXT4_ERROR_FS`).
2. `ext4_iget(sb, inum, EXT4_IGET_SPECIAL)` (inode.c:5317-5700 partial): illegal number (`ino < 2` or `> s_inodes_count`; `is_special_ino` is exempt for SPECIAL) -> `__ext4_error "iget: illegal inode #"`, `-EFSCORRUPTED`; `i_extra_isize` bad -> `ext4_error_inode`, `-EFSCORRUPTED`; checksum -> `-EFSBADCRC`; `i_links_count == 0` with SPECIAL -> `ext4_error_inode("iget: special inode unallocated")`, `-EFSCORRUPTED` (5449-5461; an all-zero inode has `links_count` 0 and fails here, regardless of mode); inline+extents flags (5471-5478); `i_size` > max (5486-5491); xattr block/extent-tree validation (5576-5596). On any failure `ext4_quota_enable` does `ext4_error(sb, "Bad quota inode: %lu, type: %d")` (7270-7275, second `ext4_error`) and returns the iget error.
3. `qf_inode->i_flags |= S_NOQUOTA` (in memory only); `dquot_load_quota_inode(qf_inode, type, QFMT_VFS_V1, flags)` with `DQUOT_USAGE_ENABLED | (mount-option ? DQUOT_LIMITS_ENABLED : 0)` (7278-7281). `iput` afterwards.
Failure in `ext4_enable_quotas`: `ext4_warning("Failed to enable quota tracking (type=%d, err=%d, ino=%lu). Please run e2fsck to fix.")`, `ext4_quotas_off(sb, type)`, return err (7309-7317). Quota types processed earlier stay on only until `failed_mount8` tears them down.
`is_special_ino` (ext4.h:3229-3238): `ino < s_first_ino && ino != 2`, or `ino` equal to any of `s_usr_quota_inum`, `s_grp_quota_inum`, `s_prj_quota_inum`, `s_orphan_file_inum`: a non-SPECIAL `ext4_iget` of such a number fails with `ext4_error "illegal inode #"` / `-EFSCORRUPTED` (inode.c:5334-5343) **whether or not the quota feature is set**. Hence a path lookup that reaches the inode named by a stale `s_prj_quota_inum` fails and runs `ext4_error` (C1 note; `ext4_lookup`'s `ext4_valid_inum` check comes first, namei.c:1778-1781).

## C2. `dquot_load_quota_inode` (dquot.c:2445-2457) -> `vfs_setup_quota_inode` (2314-2358) -> `dquot_load_quota_sb` (2361-2438)

Order (T), each returns the error shown:
1. `is_bad_inode` -> `-EUCLEAN`; `!S_ISREG(i_mode)` -> `-EACCES`; `IS_RDONLY(inode)` -> `-EROFS`; quota of this type already loaded -> `-EBUSY`; `IS_ENCRYPTED(inode)` -> `-EINVAL` (2319-2340); `igrab` failure `-EIO`. The mode permission bits, link count (beyond >0 from iget), `IMMUTABLE`/`NOATIME`, `EXTENTS_FL`, owner are not checked (the SYS_FILE flag set by `ext4_enable_quotas` skips the in-memory flag fiddling, 2345-2357).
2. `find_quota_format(QFMT_VFS_V1)` missing -> `-ESRCH`; `!sb->dq_op || !sb->s_qcop`, or `PRJQUOTA` and `dq_op->get_projid == NULL` -> `-EINVAL` (ext4 sets `get_projid = ext4_get_projid`, super.c:1668); `sb->s_user_ns != &init_user_ns` -> `-EINVAL`; usage flag missing -> `-EINVAL`; already loaded `-EBUSY` (2374-2395).
3. `fmt->qf_ops->check_quota_file` returns 0 -> `-EINVAL` (2408-2410).
4. `read_file_info` error -> returned (2416-2418); else `add_dquot_ref` (every inode in the superblock list with `i_writecount > 0` and no dquot gets `dqget` for each type at once; at mount time normally none) (2428); an error disables the type again.
Every failure here is an ordinary errno: **no `ext4_error`**, only the `ext4_warning` of C1; the mount (rw) is still refused.

## C3. Format checks for the hidden quota file (format `QFMT_VFS_V1`, `quota_v2.c`)

I/O: `ext4_quota_read` (super.c:7379-7411): offset > `i_size` -> returns 0 (an empty read); read shortened at `i_size`; a hole reads zeros (`!bh` -> `memset 0`, 7400-7401); an unwritten extent reads its stored bytes (it goes through `ext4_bread`: U which path for unwritten: `ext4_bread` returns the buffer of an unwritten block as a zeroed mapping or not, not traced); a read error is returned. Offsets are 1024-byte quota blocks addressed by `blk << 10` within the **file** (`read_blk`, quota_tree.c:56-63: zero-fills the buffer first), independent of the filesystem block size (quota offsets are translated to `blk = off >> s_blocksize_bits` and `offset = off & (bs-1)`, super.c:7383-7384). Works for block-mapped and extent-mapped files alike (`ext4_bread`).
`v2_check_quota_file` (75-87): header read must return 8 bytes (`size != 8` -> `quota_error "Failed header read"`, returns 0); `dqh_magic != {0xd9c01f11 user, 0xd9c01927 group, 0xd9c03f14 project}[type]` -> 0; `dqh_version > 1` -> 0. Any 0 -> `-EINVAL` at C2.3.
`v2_read_file_info` (90-194), in order: header read again (`size != 8` -> `-EIO` or the negative size); `QFMT_VFS_V1 && version != 1` (a version-0 header on the ext4 hidden file) or `QFMT_VFS_V0 && version != 0` -> `-EINVAL` (107-112); info read at offset 8, 24 bytes, short -> `quota_error "Can't read info structure"`, `-EIO` (114-123); allocate `dqi_priv`; per version `dqi_max_spc_limit`/`dqi_max_ino_limit` = `0xffffffff<<10` / `0xffffffff` (v0) or `2^63-1` (v1) (130-142); `dqi_bgrace`, `dqi_igrace` copied unchecked (zero allowed); `dqi_flags` forced 0 (the stored flags field is ignored); `dqi_blocks`, `dqi_free_blk`, `dqi_free_entry` copied; block size fixed at 1024 (`V2_DQBLKSIZE_BITS` 10); depth = `qtree_depth` = 4 for 256 refs per block (dqblk_qtree.h:47-56); entry size 48 (v0) or 72 (v1) (quotaio_v2.h:38-61); then `-EUCLEAN` sanity checks (162-183): `((loff_t)dqi_blocks << 10) > i_size` (equal passes: a file of exactly `dqi_blocks` blocks, including 2^31 bytes) ; `dqi_free_blk != 0 && (<= QT_TREEOFF(1) || >= dqi_blocks)`; `dqi_free_entry != 0 && (<= 1 || >= dqi_blocks)` (so a head may be 0 or any block 2..dqi_blocks-1). `dqi_blocks == 0`: the file-size test passes; later allocation: `dq_insert_tree` with `dqi_blocks <= QT_TREEOFF` -> `-EIO "Quota tree root isn't allocated!"` (quota_tree.c:422-427).
Not checked: file shorter than `dqi_blocks` is the only length test; a file **longer** than `dqi_blocks << 10` is accepted and the extra blocks are ignored (the next `get_free_dqblk` writes zeros at block `dqi_blocks` and increments, 133-140); no 2 GiB limit in the kernel (that limit exists only in e2fsprogs, not in this tree); `dqi_free_*` lists are not walked at load; counts in entries are not compared with the inodes; `dqb_id` is only compared on lookup.
Header outcomes by mount type (all of C1.1-C2): rw mount -> `refuse-mount`; ro mount without orphans -> not read (`not-detected`); ro mount with orphans -> `Cannot turn on quotas` message and orphan cleanup continues (see the `ext4_error` nuance below).
`ext4_error` nuance for ro+orphans: the iget/inum failures call `ext4_error` -> `EXT4_ERROR_FS` set; the cleanup loop then skips the superblock orphan list (`EXT4_ERROR_FS` test at orphan.c:460-464 sets `es->s_last_orphan = 0` and breaks) while the orphan-**file** loop (476-488) does not test it. Header/tree failures use `ext4_warning` only, so cleanup proceeds without quota. `errors=panic` panics during mount on any `ext4_error` above. T.

## C4. Tree walks and entries (`quota_tree.c`)

Depth 4: `get_index` (32-47) = `(id / 256^(3-depth)) % 256`, most significant byte first. Constants: `MAX_QTREE_DEPTH` 6 (28), `QT_TREEOFF` 1 (quota_tree.h:24), entries per data block `(1024 - 16) / entry_size` = 21 (v0), 14 (v1) (50-54; 16-byte block header `qt_disk_dqdbheader`, quota_tree.h:16-21).
`do_check_range` (80-90): out of range -> `quota_error "Getting %s %u out of range %u-%u"`, `-EUCLEAN`. `check_dquot_block_header` (92-112): `dqdh_next_free` and `dqdh_prev_free` in `0..dqi_blocks-1`, `dqdh_entries` in `0..entries_per_block`.
Lookup of an id's entry (`qtree_read_dquot` 719-779 -> `find_dqentry` 707-717 -> `find_tree_dqentry` 660-704 -> `find_block_dqentry` 622-657), run when `dqget` first acquires that id's dquot (`dquot_acquire`, dquot.c:480-522) i.e. when a file operation charges/inspects a uid/gid/projid (C6):
- slot 0 at any level -> not present (returns 0): the dquot starts empty (`DQ_FAKE_B`, all zeros) and `dquot_acquire` then **creates** the entry (`commit_dqblk` -> insertion) when `!dq_off`.
- non-zero slot not in `[QT_TREEOFF, dqi_blocks-1]` -> `-EUCLEAN` (681-684; **block 1 itself is in range**, the cycle test catches it next); slot equal to a block already on the path (`blks[0..depth]`, root = 1) -> `quota_error "Cycle in quota tree detected"`, `-EIO` (687-695).
- leaf block read: all 16..1023 bytes scanned entry by entry with `is_id`: entry all-zero (`qtree_entry_unused`) -> not it; `le32(dqb_id)` mapped with `make_kqid(&init_user_ns, type, id)` compared to the dquot's id (v2_is_id, quota_v2.c:269-280, 323-334). None matches -> `quota_error "Quota for id %u referenced but not present"`, `-EIO` (644-649). The block header is **not** validated here (no `check_dquot_block_header` call on lookup). A leaf block holding an entry for a different id of the same tree branch is simply scanned.
- any negative result: `qtree_read_dquot` marks the dquot fake and zeroed (`DQ_FAKE_B`, `memset`), logs "Can't read quota structure for id %u", returns the error (735-748); `dquot_acquire` fails (489-492), `dqget` returns the error (1002-1007), `__dquot_initialize` returns it (1462-1468: only `-ESRCH` is ignored). Result: the file operation that needed this id's dquot fails (create, write-open, chown, unlink, ...); other ids and mount unaffected; no `ext4_error` at this layer. `ext4_acquire_dquot` additionally calls `ext4_error_err(... "Failed to acquire dquot type %d")` when `dquot_acquire` fails (super.c:7075-7081): that **does** run `ext4_handle_error` (`errors=`) (T for the call; the helper body `ext4_error_err` not read: U for its exact severity beyond `errors=`).
- entries decoded: v0: limits u32, `bhardlimit`/`bsoftlimit` x 1024, `curspace` u64 bytes; v1: all u64 (quota_v2.c:229-300), values not range-checked on read (a v1 u64 above 2^63 becomes a negative `qsize_t`: U for later effects). The special all-zero case: an entry equal to all zero with `dqb_itime == 1` reads back as `itime 0` (242-246, 295-299).
- `DQ_FAKE_B` set when all four limits are 0 (768-772); at release `qtree_release_dquot` (783-790) **deletes** the entry from the tree when FAKE and `curinodes | curspace == 0`; so a quota file read-write loaded can lose all-zero entries when the id is released.
Insertion (`dq_insert_tree` 417-433, `do_insert_tree` 335-414, `find_free_dqentry` 259-332), on a new id or free path:
- `dqi_blocks <= 1` -> `-EIO`; `dqi_qtree_depth >= 6` -> `-EIO`.
- root/inner read failure -> `-EIO`; `newblk` range `0..dqi_blocks-1` (note lower bound **0**, unlike lookup) else `-EUCLEAN`; `newblk` equal to a block on the path -> `-EIO "Cycle"`; at the last level a non-zero slot -> `-EIO "Inserting already present quota entry"` (paranoia, on).
- `get_free_dqblk` (115-146): `dqi_free_blk != 0`: read that block, `check_dquot_block_header` (`-EUCLEAN`), `dqi_free_blk = dqdh_next_free`; else append: write a zero block at `dqi_blocks`, `dqi_blocks++`. A block returned that is already on the path -> `-EIO "Free block already used in tree"` (350-357).
- `find_free_dqentry`: head of the free-entry list: read + `check_dquot_block_header`; empty list -> new block and `dqi_free_entry`. `dqdh_entries + 1 >= entries_per_block` -> `remove_free_dqentry` (the block leaves the list, neighbours re-linked; failure of its final write is only logged); entry count +1; scan for an all-zero slot: **none -> `quota_error "Data block full but it shouldn't"`, `-EIO`** (paranoia, 311-317, on in v7.3). Because the block was already unlinked, one failed insert removes a full block that was wrongly on the list; the next insert uses the following block. Free-block list cycle (a block whose `dqdh_next_free` points back to a block already used): `get_free_dqblk` keeps popping; the path test fires only when the popped block is on the **current** path, otherwise two ids can share the block (not detected).
- Failure of an insert returns the error through `qtree_write_dquot` ("Error %zd occurred while creating quota") and `dquot_commit`/`dquot_acquire` -> the file operation fails; on failure of a newly allocated level the block is returned to the free list (`put_free_dqblk`).
Deletion (`remove_tree` 544-604, `free_dqentry` 479-541): reads each level; `newblk` range `[QT_TREEOFF, dqi_blocks-1]` (**a zero slot fails `-EUCLEAN`**); cycle test; at the leaf `dq_off >> 10` must equal the block else `-EIO`; `check_dquot_block_header` (`-EUCLEAN`); `dqdh_entries` decremented; when 0 the block moves to the free-block list, when it was full (`entries == per_block - 1` after decrement) it is inserted at the head of the free-entry list. Reached on release of a FAKE zero-usage dquot.
Header checks apply to: block taken from the free-block list, head of free-entry list on insert, and the block of a freed entry (`free_dqentry`); **not** to lookups, not to `remove_free_dqentry`'s neighbours, not to `find_next_id` (which only range-checks slot numbers, 817-824).
`qtree_get_next_id` (792-853) is used by quotactl `GETNEXTQUOTA` only.
Entries/leaf counts after delete/insert (free lists, `dqi_free_blk` nonzero after delete) are bookkeeping only; the file is never truncated (`ext4_quota_write` extends `i_size` only, super.c:7465-7471).

## C5. Usage and limits in the kernel

- Usage in each entry is read as stored (`disk2mem_dqblk`) and **adjusted by deltas** (`dquot_add_space`/`dquot_add_inodes`, dquot.c:1248-1359; `dquot_decr_*`; `dquot_claim_space_nodirty` 1756-1792). No code in fs/quota or the ext4 files read compares the stored usage with a recount (grep of `nconsistent` in dquot.c: only the `CONFIG_QUOTA_DEBUG` messages at 1094-1099, 1137-1143, "Writes happened before quota was turned on"/"after quota was disabled"). T for the files read; ext4's own `ext4_get_inode_usage` and `ext4_get_reserved_space` (super.c:1664-1669) are U.
- Limits are enforced only with `DQUOT_LIMITS_ENABLED` and not for a `DQ_FAKE_B` dquot (dquot.c:1256-1257, 1302-1304).
- What the driver charges: new inode `dquot_alloc_inode` (ialloc.c:1316), blocks via `dquot_alloc_block*` (mballoc.c:6273-6277, balloc.c:762) and reservations (inode.c:1627, claim 372) in `EXT4_C2B` units (cluster-granular on bigalloc: U for the `i_blocks` figure, the charge is `EXT4_C2B(sbi, n)` blocks); quota inodes carry `S_NOQUOTA` (super.c:7278; `__dquot_initialize` returns 0 for `IS_NOQUOTA`, dquot.c:1421-1422); EA-inode values: `ext4_xattr_inode_alloc_quota` charges the **parent** one inode and `round_up_cluster(len)` bytes (xattr.c:926-937, free 939-948) and the EA inode itself gets `S_NOQUOTA` (xattr.c:459, 1523; Lustre-style EA inodes keep their old charging, 943-945).
  The orphan-file inode and the project quota inode: no `S_NOQUOTA` assignment found for the orphan file in orphan.c (grep `NOQUOTA`: none); U for how their usage is attributed (only deltas applied by the driver).
- `dquot_set_dqblk` limits above `dqi_max_*` -> `-ERANGE` (dquot.c:2688-2696): v0 files cap at `0xffffffff` (blocks `<<10`), v1 at 2^63-1; a stored value above the cap is loaded unchanged (no check on read).
- Project ids: `i_projid` is read in `ext4_iget` as `le32(i_projid)` only when the `project` feature is set, the inode size is > 128 and the field lies inside `i_extra_isize`, else `EXT4_DEF_PROJID` (0) (inode.c:5425-5430), then `make_kprojid(&init_user_ns, id)` (5438). With `init_user_ns.projid_map = {first 0, lower_first 0, count 4294967295}` (kernel/user.c:59-68) the mapped range is `0..0xfffffffe`; `map_id_range_down_base` (user_namespace.c:299-316: `last = first + count - 1`) maps 0xffffffff to `(u32)-1` = `INVALID_PROJID` (user_namespace.c:318-336, 557-561; `projid.h` `git show v7.3:include/linux/projid.h`: `INVALID_PROJID = KPROJIDT_INIT(-1)`). `__dquot_initialize` for `PRJQUOTA` (only when project quota is loaded: `sb_has_quota_active(sb, PRJQUOTA)`, dquot.c:1443-1444) calls `get_projid` (`-EOPNOTSUPP` without the feature -> that type is skipped, 1456-1458) then `dqget`: `qid_has_mapping(sb->s_user_ns, qid)` = `from_kqid(...) != (qid_t)-1` (quota.h:187-190; `from_kprojid` -> `map_id_up`, user_namespace.c:384-407, `last = lower_first + count - 1` = 0xfffffffe) is false -> `-EINVAL` (dquot.c:955-956) -> `__dquot_initialize` returns `-EINVAL` for the **whole** inode (usr/grp dquots acquired earlier in the loop are dropped by `dqput_all`, 1462-1468, 1517). Callers that stop on that error: `dquot_file_open` for write opens (dquot.c:2169-2177), `ext4_setattr` (inode.c:6039), `__ext4_new_inode` (ialloc.c:1004), `ext4_xattr_set` (xattr.c:2547), among others (the full list U). Read-only access, lookup and `ext4_iget` do not call it. T. With the project quota type **not** loaded (no `s_prj_quota_inum`, or feature/`quota` clear) the id is stored and never used.
- `kprojid` of a regular id ≠ 0xffffffff, e.g. 0xfffffffe, maps fine.
- `s_prj_quota_inum != 0` while the `project` feature is clear but `quota` is set: `ext4_enable_quotas` still loads it (the PRJ branch tests only the inum, 7305); `get_projid` then returns `-EOPNOTSUPP` per inode so no inode is charged (inode.c:5224-5230). With the `quota` feature clear nothing is loaded (C1).

## C6. Old-style (visible) quota files

Not enabled at mount, except in orphan cleanup: `s_qf_names[type]` set (`usrjquota=`/`grpjquota=` mount options, journaled quota) -> `ext4_quota_on_mount` -> `dquot_quota_on_mount(sb, qf_name, s_jquota_fmt, type)` which resolves the name under the **root directory** (`lookup_noperm_positive_unlocked(&QSTR(qf_name), sb->s_root)`, dquot.c:2514-2531; not found -> that error), `security_quota_on`, `dquot_load_quota_inode(..., DQUOT_USAGE_ENABLED | DQUOT_LIMITS_ENABLED)` (orphan.c:313-319, 440-452): failure -> `ext4_msg("Cannot turn on journaled quota: type %d: error %d")`, continues. Otherwise `quotactl(Q_QUOTAON)` -> `ext4_quota_on` (super.c:7171-7232): `!test_opt(sb, QUOTA)` -> `-EINVAL`; other fs -> `-EXDEV`; already `S_NOQUOTA` -> `-EBUSY`; `dquot_quota_on` -> `dquot_load_quota_inode`; on success sets `NOATIME|IMMUTABLE` on the inode (journaled, failure ignored except it turns quota off again if the inode update errors) (7214-7226). `ext4_quota_off` clears both flags and updates mtime/ctime when the quota feature is clear and the fs is read-write (7324-7373). Quota mount option consistency is in `ext4_check_quota_consistency` (2627-2743): `prjquota` without the `project` feature `-EINVAL`; with the `quota` feature, `usrjquota`/`jqfmt` options are ignored with a message; old and new format mixing `-EINVAL`; journaled format not specified `-EINVAL`.
Formats opened through quotactl: `QFMT_VFS_OLD` (quota_v1.c), `QFMT_VFS_V0`, `QFMT_VFS_V1` (quota_v2.c, same checks as C3 with `QFMT_VFS_V0 && version != 0`).
`QFMT_VFS_OLD` (quota_v1.c): `v1_check_quota_file` (127-157): `i_size == 0` -> 0 (refused `-EINVAL`); `((blocks % sizeof(v1_disk_dqblk)) * BLOCK_SIZE + off) % sizeof(v1_disk_dqblk) != 0` -> 0 (the expression as written reduces `blocks` modulo the record size first; `BLOCK_SIZE` is not defined in the files read: U for the constant); header of 8 bytes whose magic equals the new-format magic for the type (user 0xd9c01f11, group 0xd9c01927; **no project magic here**) -> refused (printk "Refusing to turn on old quota format ... newer quota format"); a header that cannot be read or has another magic -> accepted. `v1_read_file_info` (159-187): reads the record for id 0 at offset 0 (short -> `-EIO`), grace times = `dqb_itime`/`dqb_btime` of that record or the 1-week default when zero (`MAX_IQ_TIME`/`MAX_DQ_TIME` 604800); limits cap `0xffffffff`. Record `v1_disk_dqblk` = six u32 (bhard, bsoft, curblocks, ihard, isoft, curinodes) then two `unsigned long` (`btime`, `itime`): **size 40 bytes on a 64-bit host, 32 on a 32-bit host** (quotaio_v1.h:21-32); entry of id N at `N * sizeof` (34). `v1_read_dqblk` ignores read errors (a short/failed `quota_read` leaves a zeroed record; `quota_read` of a range past EOF returns 0) (56-80): a missing record = zero limits, FAKE. Root's grace times are written back from the info into id 0's record on commit (89-95). `curspace` stored in 1024-byte blocks (`v1_stoqb` rounds up, `v1_qbtos`).
Block order: the file is "an array indexed by id" without a header or tree: no `dqi_blocks` tests, no free lists.

## C7. `s_*_quota_inum` interactions to note

- `ext4_check_quota_inum` does not compare with `s_inodes_count`; an out-of-range number fails later in `ext4_iget` (C1.2).
- Stale/`feature clear` numbers: C1; `is_special_ino` side effect (a normal lookup that resolves to such an inode: `ext4_error` + `-EFSCORRUPTED`).
- A quota number naming the orphan-file inode, or user and project the same inode: no test (U what happens; duplicates are not compared).

---

# Index: record -> section

Section keys: A1..A11 (encryption), B1..B6 (verity), C1..C7 (quota), 0 (switches). "E2fsck" parts of a record are outside this reader trace and listed as `not covered (checker)`.

| Record | Section | Note |
|---|---|---|
| a removed case | A1 | feature + `s_encrypt_algos` not read |
| a removed case | A1 | tune ioctl: `ioctl.c:1263` allows setting `ENCRYPT` (grep: no `s_encrypt_algos` write in ioctl.c); field unread |
| a removed case | A1 | pwsalt ioctl only |
| a removed case | A1, A4 | UUID-change ioctl and IV_INO_LBLK check; resize2fs/tune2fs refusals are not kernel (not covered) |
| EXT4-VAL-CRYPT-001 | A2, A3, A6; checker part not covered (checker) | driver side: no special case for inode 11 (A11) |
| EXT4-VAL-CRYPT-002 | A2 | xattr block fallback |
| EXT4-VAL-CRYPT-003 | A6, A10 | kernel returns `-ENOKEY` at open; ciphertext only below the driver |
| EXT4-VAL-CRYPT-003 | A10 | zero-range writer side: `ext4_issue_zeroout`; read side decrypts mapped blocks |
| EXT4-VAL-CRYPT-004 | A8 | `.`/`..` pass-through; <16 bytes error |
| EXT4-VAL-CRYPT-005 | A8 | `dx_probe` hash input |
| EXT4-VAL-CRYPT-006 | A7, A11 | step 1 of `has_permitted_context` |
| EXT4-VAL-CRYPT-007 | A3, A4, A5 | v1 AES-256-XTS/CTS accepted |
| EXT4-VAL-CRYPT-008 | A3, A4, A5 | v2 |
| EXT4-VAL-CRYPT-009 | A4 | mode pair table |
| EXT4-VAL-CRYPT-010 | A8 | no pad test on read; writer size formula |
| EXT4-VAL-CRYPT-004 | A8 | floor 16 |
| EXT4-VAL-CRYPT-011 | A8 | clamp 255; `-ENAMETOOLONG` for 256 |
| EXT4-VAL-CRYPT-012 | A4, A5 | v1 DIRECT_KEY (Adiantum only) |
| EXT4-VAL-CRYPT-013 | A4, A5 | v2 DIRECT_KEY |
| EXT4-VAL-CRYPT-014 | A4, A5 | IV_INO_LBLK conditions |
| EXT4-VAL-CRYPT-023 | A4 | `log2_data_unit_size` 9 lower bound |
| EXT4-VAL-CRYPT-015 | A4, A7 | equality is by bytes |
| EXT4-VAL-CRYPT-016 | A9 | fast symlink |
| EXT4-VAL-CRYPT-017 | A9 | slow symlink |
| EXT4-VAL-CRYPT-018 | A9 | reader accepts up to block size - 2; writer limit is -3 |
| EXT4-VAL-CRYPT-020 | A10 | holes/unwritten zero-fill; collapse/insert `-EOPNOTSUPP` |
| EXT4-VAL-CRYPT-021 | A4 | v1 pair (7,8) is refused at v7.3 (SM4 is v2-only) |
| EXT4-VAL-CRYPT-001 | A2, A10 | empty file read path |
| EXT4-VAL-CRYPT-003 | A7 | equal policy bytes, nonce differs |
| EXT4-VAL-CRYPT-022 | A10 | no hole detection by content |
| EXT4-VAL-CRYPT-004 | A8, A11 | readdir of dot/dotdot; set-policy rules are ioctl (A11) |
| a removed case | A1 | ioctl gate list |
| EXT4-VAL-CRYPT-016 | A9 | fast edge (`len + 2 <= 60`) |
| EXT4-CRYPT-038 | A9 | slow symlink; `ext4_inode_is_fast_symlink` |
| EXT4-INV-CRYPT-014 | A2, A3, A6, A7 | `-ENODATA`; lookup -> `-EPERM` for child; older-tag `-EACCES`: `ext4_file_open` maps any key error to `-EACCES` (linux:fs/ext4/file.c:290-295 @v4.1; `ext4_generate_encryption_key` (`fs/ext4/crypto_key.c` @v4.1, line not recorded) returns `-EINVAL` for an xattr of size != 28 and the xattr error otherwise, and `ext4_file_open` turns any error of it into `-EACCES`) |
| a removed case | A1 | host page size |
| EXT4-VAL-CRYPT-001 | A11 | driver side only; e2fsck part not covered (checker) |
| a removed case | A1 | field unread |
| EXT4-VAL-CRYPT-019 | A1 | feature not tested on read |
| EXT4-INV-CRYPT-005 | A11, A2 | flag, not xattr, decides |
| EXT4-CRYPT-028 | A7, A11 | special files |
| a removed case | A10 | inline + encrypt: U (open path), no decrypt in inline.c |
| EXT4-QUOTA-001 | C1 | per-type inum |
| EXT4-QUOTA-001 | C1 | zero inum skipped |
| EXT4-QUOTA-001 | C1, C5 | `>= 11`; `is_special_ino` |
| EXT4-QUOTA-001 | C1 | |
| EXT4-VAL-INODE-019 | C1, C5, 0 | feature gate `ext4_feature_set_ok` |
| EXT4-QUOTA-001 | C1, C5 | |
| EXT4-QUOTA-001 | C2 | regular file, not mode/flags |
| EXT4-QUOTA-001 | C3 | block-mapped |
| EXT4-QUOTA-001 | C1, C2, C6 | `-EUCLEAN` (v6.2+); older: no check (`@v6.1`); e2fsck hiding not covered (checker) |
| EXT4-QUOTA-001 | C6 | root dir lookup, vfsv0 |
| a removed case | C6 | vfsold record layout and host size |
| a removed case | C6, C3 | vfsv1 |
| a removed case | C6 | flags set by `ext4_quota_on`, cleared by `ext4_quota_off` |
| a removed case | C5 | usage taken as stored; writer-side recount not covered (checker) |
| a removed case | C5 | usage as stored |
| a removed case | C5 | |
| a removed case | C5 | |
| a removed case | C5 | `EXT4_DEF_PROJID` |
| a removed case | C3 | v1 header |
| a removed case | C4 | depth 4 |
| a removed case | C4 | full block leaves the free-entry list |
| a removed case | C4 | |
| a removed case | C4 | |
| a removed case | C4 | |
| a removed case | C4 | |
| a removed case | C4 | |
| a removed case | C4 | |
| a removed case | C3, C5 | `-ERANGE` is in `do_set_dqblk` |
| a removed case | C3 | |
| EXT4-VAL-INODE-027 | C5 | `-EINVAL` from `dqget` on write-type operations when project quota is loaded |
| a removed case | C3 | equality passes |
| a removed case | C3, C5 | |
| a removed case | C4 | |
| a removed case | C5 | usage as stored |
| a removed case | C1 | |
| a removed case | C1, C7 | e2fsck part not covered (checker) |
| a removed case | C5 | cluster-granular charge: `EXT4_C2B` in ext4; `i_blocks` figure U |
| a removed case | C1 | kernel does not read inodes 3/4 unless named; e2fsck part not covered (checker) |
| a removed case | C1 | `special inode unallocated`; e2fsck part not covered (checker) |
| a removed case | C1 | e2fsck part not covered (checker) |
| a removed case | C5 | |
| a removed case | C3, C4 | |
| a removed case | C5 | |
| EXT4-VAL-VERITY-001 | B1 | |
| EXT4-VAL-VERITY-001 | B2-B6 | |
| EXT4-VAL-VERITY-002 | B3, B4 | |
| EXT4-VAL-VERITY-003 | B3, B4 | empty file with extents: tree blocks make the extent walk non-empty |
| EXT4-VAL-VERITY-004 | B4, B6 | |
| EXT4-VAL-VERITY-015 | B4 | |
| EXT4-VAL-VERITY-016 | B1, B3 | |
| EXT4-VAL-VERITY-001 | B3 | |
| EXT4-VAL-VERITY-005 | B4 | |
| EXT4-VAL-VERITY-005 | B4 | host `PAGE_SHIFT` and block size bound |
| EXT4-VAL-VERITY-006 | B4 | |
| EXT4-VAL-VERITY-007 | B4, B2 | |
| EXT4-VAL-VERITY-008 | B2 | `salt_size <= 32` |
| EXT4-VAL-VERITY-009 | B5 | needs `CONFIG_FS_VERITY_BUILTIN_SIGNATURES` + sysctl |
| EXT4-VAL-VERITY-013 | B3 | |
| EXT4-VAL-VERITY-010 | B2, B3 | |
| EXT4-VAL-VERITY-011 | A11, B6 | |
| EXT4-VAL-VERITY-012 | B6 | whole-hole folios verified; partly-hole folios U |
| EXT4-VAL-SUPER-005 | not covered | orphan processing of the in-progress inode (`ext4_orphan_cleanup`, `ext4_truncate`): only `ext4_process_orphan` (orphan.c:322-360) was read, not the truncate path |
| EXT4-VAL-VERITY-013 | B2, B3 | size 16384 passes `>` test |
| EXT4-VAL-VERITY-014 | B4 | |
| EXT4-VAL-VERITY-014 | B4 | |
| EXT4-VAL-VERITY-012 | B3, B6 | |
| EXT4-VAL-VERITY-015 | B4 | 8-level limit not reached |
| EXT4-VAL-VERITY-012 | B3, B6 | unwritten extent counts as extent end |
| a removed case | B1 | |
| EXT4-VERITY-027 | B1 | |
| EXT4-GRD-CRYPT-026 | A2, A3, A6, A7 | size > 40 -> `-ERANGE`, not `-EINVAL`; directories: no-key treatment |
| EXT4-CHK-CRYPT-027 | A3, A7 | |
| EXT4-CHK-CRYPT-027 | A4 | |
| EXT4-CHK-CRYPT-027 | A4 | |
| EXT4-INV-CRYPT-005 | A4 | |
| EXT4-CHK-CRYPT-027 | A4 | |
| EXT4-CHK-CRYPT-027 | A4 | |
| EXT4-INV-CRYPT-008 | A7 | |
| EXT4-GRD-CRYPT-028 | A8 | |
| EXT4-GRD-CRYPT-029, EXT4-GRD-CRYPT-030 | A9 | extra: len < 16 also `-EUCLEAN` |
| EXT4-CHK-SUPER-022 | A1 | |
| EXT4-INV-CRYPT-012 | A4, A3 | v1 + `IS_CASEFOLDED`: file/symlink/create paths `-EINVAL`; readdir/lookup use `allow_unsupported=true` (no key) |
| EXT4-INV-CRYPT-013 | A11, A8 | |
| EXT4-INV-QUOTA-001 | C1 | |
| EXT4-INV-QUOTA-002 | C1, C2 | `-EACCES` |
| EXT4-INV-QUOTA-003 | C5 | |
| EXT4-INV-QUOTA-004 | C3 | |
| EXT4-INV-QUOTA-005 | C3 | |
| EXT4-INV-QUOTA-006 | C3 | |
| EXT4-INV-QUOTA-007 | C3 | |
| EXT4-INV-QUOTA-008 | C4 | |
| EXT4-INV-QUOTA-009 | C4 | |
| EXT4-INV-QUOTA-010 | C4 | |
| EXT4-INV-QUOTA-011 | C3 | short read -> `-EINVAL` from `check_quota_file` when the file is < 8 bytes, `-EIO` from the info read when 8..31 bytes |
| EXT4-INV-QUOTA-012 | C4 | paranoia compiled in |
| EXT4-INV-QUOTA-013 | C4 | |
| EXT4-INV-QUOTA-014 | C3, C4 | |
| EXT4-INV-QUOTA-015 | C1, C7 | |
| EXT4-INV-VERITY-001 | B1, B3 | |
| EXT4-GRD-VERITY-018 | B3 | |
| EXT4-CHK-VERITY-019 | B2 | |
| EXT4-CHK-VERITY-019 | B4 | |
| EXT4-GRD-VERITY-018 | B2 | |
| EXT4-CHK-VERITY-020 | B6 | |
| EXT4-INV-VERITY-007 | B6 | |
| EXT4-GRD-VERITY-021 | B4 | |

Not covered, with reasons: every e2fsck/e2fsprogs/tune2fs/resize2fs statement of the inputs (checker or writer, outside "the ext4 driver (reference reader)"); EXT4-VAL-SUPER-005 (orphan truncate path not followed); crypto algorithm behaviour, blk-crypto, the keyring (runtime state, outside the tree); host page size and kernel config (switches table).
