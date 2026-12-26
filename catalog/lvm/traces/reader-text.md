# Reader trace: lvm2 v2_03_44 text metadata reader (reader-text)

Pointers are `lvm2:<path>:<line> <symbol>` at tag v2_03_44. `libdm-config.c` = lvm2:libdm/libdm-config.c. Flag kinds: COMPATIBLE_FLAG 0x01, STATUS_FLAG 0x02, SEGTYPE_FLAG 0x04: lvm2:lib/format_text/import-export.h:44-46. Not read: segment and LV import (`_read_lvsegs`), the body of vg_validate beyond its first checks, pvck dump formatting (`unobserved`). Line numbers are the ones read; the stub pointers are approximate.

## check: read path from the mda buffer to a VG
- Buffer is zalloc(size+size2+1), so one NUL follows the text: lvm2:lib/config/config.c:538 config_file_read_fd. The mda checksum is checked on the buffer before parsing; mismatch: warn "Checksum error", read fails: lvm2:lib/config/config.c:594-598.
- Parse call: reads from a device use `dm_config_parse_without_dup_node_check` (or `dm_config_parse_only_section` "physical_volumes" for pv summaries); other reads use `dm_config_parse`: lvm2:lib/config/config.c:604-615. pvck dump also uses the no-dup parse: lvm2:tools/pvck.c:265,994.
- text_read_metadata: for each version ops, `check_version` false -> try next; true -> `read_vg` (failure ends with no VG), then `read_desc`: lvm2:lib/format_text/import.c:170-185. Only vsn1 exists, so a failed `check_version` leaves vg NULL with only the `_invalid_format` message.
- Parse error: `dm_config_parse` false -> the area read fails, warn "Couldn't read volume group metadata": lvm2:lib/format_text/import.c:150-157; libdm-config.c:184-206 `_do_dm_config_parse`.

## check: config grammar tokenizer
- First token fetched with tok_prev=TOK_SECTION_E (identifier context): libdm-config.c:195-205. Values are allowed only when the previous token is `=`, `[` or `,`: libdm-config.c:812-815 `_get_token`.
- Whitespace by isspace (so \r, \t, \n, \v, \f); `#` comment runs to end of line (a NUL also stops it): libdm-config.c:955-975 `_eat_space`. Comments and blank lines are valid anywhere a token can start, inside arrays too. Trailing comments after a value work the same.
- End of input: end pointer reached or a NUL byte -> TOK_EOF. A NUL inside the buffer ends the parse silently; later bytes are never read: libdm-config.c:818-823. NUL padding after the last `}` is fine.
- `"`: scans to the closing `"`, a backslash skips the next byte; an unterminated string stops at end/NUL and the token has no closing quote: libdm-config.c:850-860. `'`: scans to the next `'`, no escapes: :862-869. A token shorter than 2 bytes -> "expected a string token": libdm-config.c:497-504 `_string_tok`. For an unterminated `"abc` at the end of the buffer the token is long enough, so the last byte is stripped as if it were the quote (effect beyond that `unobserved`).
- Number token: first char `.`, digit, `+` or `-` in value position: continues over digits, one `.` allowed (-> TOK_FLOAT), anything else ends the token: libdm-config.c:872-891. Outside value position the same characters start an identifier.
- Identifier / bare word: runs to whitespace, `#`, `=`, `{` or `}`; in value position it is TOK_STRING_BARE: libdm-config.c:893-903. `,`, `[`, `]` are not delimiters, so `abc,def` is one word.
- Consequences (derived from the code above): `0x10` tokenises as int `0` then identifier `x10`, so strtoll's base-0 hex never sees more than a digit run; a leading-0 token like `010` is read by strtoll base 0 as octal 8. `12abc` is int `12` then identifier `abc`; the next `_section` finds no `=`/`{` and fails with "unexpected token" rather than "Failed to read int token".

## check: config grammar parse (_file, _section, _value, _type)
- `_file`: sections until EOF; an input with no tokens yields a NULL root and `_do_dm_config_parse` returns 0: libdm-config.c:518-534, :203.
- `_section`: key is an identifier, `"..."` (unescaped by `dm_unescape_double_quotes`) or `'...'`; then `{` (section) or `=` (value): libdm-config.c:622-690. Empty key -> "empty section identifier", parse fails: :650-654. Section keys written quoted by the writer: libdm-config.c:392.
- Nesting: at `{`, `p->depth >= MAX_SECTION_DEPTH (128)` -> "maximum section nesting depth exceeded", fails: libdm-config.c:44,659-666. Depth is 0 for a root-level section, so 128 nested levels (counting the root-level one) are accepted and the 129th is refused. This differs from stubs LVM-TEXT-024 (127 last accepted) and LVM-INV-TEXT-001 (128 refused): by the code the boundary is 128 accepted / 129 refused (`unobserved` by run).
- Missing `}` at end of text: the section loop calls `_section` at EOF, `match(TOK_IDENTIFIER)` fails -> "unexpected token", parse fails: libdm-config.c:672-677,631-645.
- Key without `=`/`{`: `match(TOK_EQ)` fails -> "unexpected token": libdm-config.c:684. `key =` followed by `}`, `]`, `=`, `{` or EOF -> `_type` default "expected a value": libdm-config.c:798-802 `_type`. `key =` followed by another bare word swallows that word as the value (value position).
- `_value`: `[ ... ]` elements via `_type`, optional single comma after each: libdm-config.c:700-730. `[]` -> one DM_CFG_EMPTY_ARRAY value. A trailing comma is accepted; a leading or doubled comma fails ("expected a value"); a nested `[` fails the same way (arrays are flat). Whitespace-only separation: after an int/float/bare token the next token is scanned in identifier context, so `[1 2]` fails on `2`; `["a" "b"]` works since a quote starts a string in any context. Unterminated array runs to EOF -> `_type` fails.
- `_type`: TOK_INT -> `strtoll(base 0)`; errno, no digits or endptr != token end -> "Failed to read int token", except ERANGE on key `creation_time`: value becomes 1527120000 (2018-05-24), one warning "Invalid creation_time found in metadata" per parse: libdm-config.c:742-765. TOK_FLOAT -> strtod, type DM_CFG_FLOAT: :767-777. Single-quoted, double-quoted (`\"` and `\\` undone) and bare words all give DM_CFG_STRING: :779-805. A lone `+` or `-` in value position is an INT token with no digits -> "Failed to read int token".
- Duplicate scalar key, dup check ON (string/file reads): `_find_or_make_node` returns the existing node, then `root->v` is overwritten and, if it was already set, warn "Ignoring duplicate config value"; the later value wins: libdm-config.c:684-690,562-615. (The stub LVM-TEXT-026 says the first is kept; by this code the later one wins on the dup-check path.)
- Duplicate scalar key, dup check OFF (device reads): a new node is made each time, no warning; `_config_reverse` restores source order and `dm_config_find_node` returns the first match, so the first value is read: libdm-config.c:203,584-606.
- Duplicate sections with the dup check ON merge into one node; with it OFF they stay separate siblings and the lookup finds the first: libdm-config.c:584-606.

## check: value getters
- `dm_config_get_uint32/uint64`: only DM_CFG_INT; negative ints are cast (uint32 truncation, uint64 wrap), no range check: libdm-config.c:1283-1309. A float or string reads as "not found".
- `dm_config_get_str`: only DM_CFG_STRING: libdm-config.c:1313-1326. A float or int in a string key reads as absent. `dm_config_get_list`: any node with a value, scalar or array (a scalar is a one-element list): :1328-1341. `dm_config_get_section`: node without value: :1343-1355. `dm_config_has_node`: any node: :1358.

## check: text version check (contents, version)
- `contents` node must exist ("missing contents field"), be a DM_CFG_STRING equal to "Text Format Volume Group" (else "unrecognised contents field"): lvm2:lib/format_text/import_vsn1.c:57-77 `_vsn1_check_version`; lvm2:lib/format_text/import-export.h:28-29. A valueless `contents { }` section is "unrecognised".
- `version` missing -> "missing version number"; not DM_CFG_INT or != 1 -> "unrecognised version number": import_vsn1.c:79-92. `1.0` (float) and `"1"` (string) are refused.
- Message form: `log_error` "Can't process text format file - %s.": import_vsn1.c:51-54. Keys are looked up at the root only.

## check: root description, creation_host, creation_time
- `_read_desc`: description string, absent or not a string -> ""; creation_time via uint32 getter (absent or non-int -> 0); `*when = u`: import_vsn1.c:1306-1323. Escaped quotes are undone by the parser; non-ASCII bytes pass through (no encoding check in the tokenizer).
- `_read_vgsummary`: creation_host string else "": import_vsn1.c:1341-1346. `creation_host_system_id` is written (export.c:357-358) but no reader code in import_vsn1.c reads it.
- Writer: lvm2:lib/format_text/export.c:338-362 `_print_header`: "# Generated by LVM2 version ..." line, contents, version, blank line, description (quotes escaped by `dm_escape_double_quotes`), `creation_host = "<nodename>"<TAB># <uname fields>`, `creation_host_system_id` only if `cmd->system_id` is non-empty, `creation_time = <epoch><TAB># <ctime>`.
- Header position: before the VG section when `f->header` is set, else after its closing `}`: lvm2:lib/format_text/export.c:985,1012. The reader accepts either order.

## check: finding the VG section (_read_vg, _read_vgsummary)
- The VG is the first root node without a value; root scalar keys before and after it are skipped; a second root section is never read: import_vsn1.c:1075-1081, :1353-1359. No such node -> "Couldn't find volume group in file", read fails: :1079,1357.
- VG name is the node key (a quoted key with odd characters works): `alloc_vg("read_vg", cmd, vgn->key)` import_vsn1.c:1083; libdm-config.c:625-632. Name validation on read: `unobserved` (validate_name_detailed is on the create path: lvm2:lib/metadata/metadata.c:548).
- `_read_vg` required (failure returns NULL, VG read fails): `id` (`_read_id`: "Couldn't find uuid" / "Invalid uuid"), `seqno`, `status`, `extent_size`, `max_lv`, `max_pv` (INT each), section `physical_volumes` ("Couldn't find section"): import_vsn1.c:1104-1195. Optional: `format` (unknown name -> error "Unrecognised format"), `lock_type`, `lock_args`, `pr`, `system_id`, `allocation_policy` (unknown -> warning, ALLOC_NORMAL), `profile`, `metadata_copies`, `tags`, `logical_volumes`, `historical_logical_volumes`: import_vsn1.c:1090-1230. `flags` is optional on every object.
- `_read_vgsummary` needs `id`, `status`, `seqno`; `system_id`, `lock_type` optional; pv section failures are only debug-logged; extent_size, max_lv, max_pv are NOT read: import_vsn1.c:1362-1397.
- PV section (`_read_pv`): empty section -> "Empty pv section"; needs `id`, `status`, `pe_start`, `pe_count`; optional `dev_size`, `device`, `device_id`, `device_id_type`, `tags`, `ba_start`/`ba_size` (exactly one non-zero -> "incomplete bootloader area specification", fails): import_vsn1.c:167-266.
- Unknown keys in the root, VG, PV, LV or segment sections are never looked up, so they are ignored silently; "Late addition" at import_vsn1.c:226 marks optional keys. There is no strict mode.
- VG status WRITE_LOCKED is folded into LVM_WRITE: import_vsn1.c:1150-1154.

## check: status and flags lists (read_flags)
- `_read_flag_config`: `status` required (`dm_config_get_list` fails if the node is missing or valueless -> "Could not find status flags"; a scalar counts as a one-element list); read with mask STATUS_FLAG|SEGTYPE_FLAG; then `flags` optional, read with COMPATIBLE_FLAG: import_vsn1.c:130-155. Failure messages "Could not read status flags" / "Could not read flags".
- `read_flags`: `[]` -> success, status unchanged; each element must be DM_CFG_STRING else "Status value is not a string." (a number or nested array): lvm2:lib/format_text/flags.c:179-195.
- The lookup walks the table up to the first entry with a NULL description and matches `kind & mask` plus the name: flags.c:197-203. Internal-only entries (NULL description: PARTIAL_VG, PRECOMMITTED, ARCHIVED_VG in the VG table; PV_MOVED_VG, UNLABELLED_PV in the PV table; LV_NOSCAN onward in the LV table) end the walk, so their names never match. An unknown name with STATUS_FLAG in the mask -> "Unknown status flag 'X'." and return 0: flags.c:221-224. In `flags` (mask COMPATIBLE only) an unknown name, a STATUS-kind name or an internal-only name is silently ignored.
- A COMPATIBLE name in `status` (WRITE_LOCKED, NOAUTOACTIVATE) is unknown there -> error, except LV `CACHE_VOL`, accepted in either list: flags.c:197-199. A STATUS name in `flags` is ignored. SEGTYPE names (RESHAPE ...) are accepted in `status` (mask includes SEGTYPE_FLAG).
- VG name "PARTIAL" in status sets PARTIAL_VG and skips the unknown error: flags.c:206-220. PV `MISSING` is in the PV table as both COMPATIBLE and STATUS entries: flags.c:54-55, so either list works.
- Order of names is irrelevant on read (set union). The writer prints in table order: flags.c:31-41; `print_flags` flags.c:154-175 warns "Not all flags successfully exported" for unprintable bits. Status order against the table order: no check (LVM-TEXT-035).
- Tables are per object type (`_get_flags`, flags.c:127-139). Bit values: EXPORTED_VG 0x2 (VG and PV); ALLOCATABLE_PV 0x8 = ARCHIVED_VG; PARTIAL_VG 0x1 (PV_EXT_USED 0x1 is a separate uint32 field); MISSING_PV 0x800000 (INTEGRITY is an LV flag with the same bit); UNLABELLED_PV 0x80000000 (WRITECACHE likewise): lvm2:lib/metadata/metadata-exported.h:54-108. INTEGRITY and WRITECACHE bit values were not re-read here (`unobserved`).
- High LV bits: LV_VDO_POOL_DATA 0x8000000000000000 and LV_CACHE_USES_CACHEVOL 0x4000000000000000: metadata-exported.h:166,170. LV_VDO_POOL_DATA has no description (internal-only): never written, and `status = ["LV_VDO_POOL_DATA"]` is "Unknown status flag". CACHE_USES_CACHEVOL is a SEGTYPE_FLAG: it is written in the segment `type` string, read by `read_lvflags` (unknown token -> warning "Unrecognised flag(s)", returns 0), and also readable from `status`: flags.c:96,232-270.

## check: format names and mda count
- FMT_TEXT_NAME "lvm2", FMT_TEXT_ALIAS "text", FMT_TEXT_ORPHAN_VG_NAME = ORPHAN_VG_NAME(FMT_TEXT_NAME): lvm2:lib/format_text/format-text.h:21-23. The VG `format` key resolves these through `get_format_by_name`: import_vsn1.c:1112-1116.
- FMT_TEXT_MAX_MDAS_PER_PV bounds the mda loops at lvm2:lib/format_text/format-text.c:1767,2096 (value in layout.h: `unobserved`; the packet says 2).

## vgck: vg_validate
- vgck without options: per VG `vg_validate`, failure -> ECMD_FAILED; then `vg_missing_pv_count` > 0 -> error "The volume group is missing %d physical volumes", failed: lvm2:tools/vgck.c:85-99 `vgck_single`. `--updatemetadata` rewrites metadata with vg_write/vg_commit: vgck.c:24-72.
- vg_validate (lvm2:lib/metadata/metadata.c:2287) first checks: allocation policy cling_by_tags; status LVM_WRITE_LOCKED set internally (the reader folds it, so only an in-memory VG trips it); then tags and the pv list against `pv_count`. The remaining PV/LV/segment checks are `unobserved` (body past line 2330 not read). `vg_validate` is called at metadata.c:2958.
- vgck sees only what vg_read hands it: a text the reader refuses never reaches `vgck_single`. Depth, empty-identifier, unterminated-string and missing-key failures are reader failures, not vg_validate failures.

## pvck --dump metadata
- pvck parses the text with `dm_config_parse_without_dup_node_check` (no duplicate warning): lvm2:tools/pvck.c:265,994. `_dump_metadata` at pvck.c:1467; modes PRINT_CURRENT/PRINT_ALL at pvck.c:3174-3180. Output on unparsable text: `unobserved`. Other pvck details are in reader-mda.

## Unobserved summary
- vg_validate's PV/LV/segment checks; effect of an unterminated `"` at buffer end; pvck dump output for unparsable text; layout.h value of FMT_TEXT_MAX_MDAS_PER_PV; VG/LV/PV name validation on read; the 128/129 depth boundary by run.
