#!/usr/bin/env python3
"""The file operations of a fixture build that no allow-listed tool does (build brief, plan A5): fs-verity and fscrypt, through
their ioctls, and ext4's own online changes. `resize`, `tune-sb`, `swap-boot` and `checkpoint` are ext4 ioctls; the shutdown
ioctl of `crash` is also XFS's; the rest is the VFS's. Another format's own ioctls go in its skill's scripts/ops.py (`$OPS` in a
step). Each subcommand is one operation with explicit parameters, so a fixture log entry `fsop.py <op> ...` can be
translated into a writer's call as directly as `mkdir` or `setfattr`.

Usage (as root, on a mounted Linux filesystem):
    fsop.py verity FILE [--hash sha256|sha512] [--block-size N] [--salt HEX] [--signature-size N]
        FS_IOC_ENABLE_VERITY on FILE (closed for writing first); with --signature-size, N bytes that are no signature
        (signature_bytes) are passed as the built-in one, which a kernel without CONFIG_FS_VERITY_BUILTIN_SIGNATURES stores unchecked
    fsop.py measure-verity FILE
        FS_IOC_MEASURE_VERITY: print the file digest the kernel reports, as `<algorithm> <hex> FILE`
    fsop.py crypt-dir DIR --seed S [--version 1|2] [--contents MODE] [--filenames MODE] [--flags N] [--log2-data-unit-size N]
        add the key derived from S (crypt_keys: sha512("crypt-key:" S), 64 bytes; never stored on the image) to the filesystem and
        set an encryption policy on the empty directory DIR. MODE: aes-256-xts, aes-256-cts, aes-128-cbc, aes-128-cts, adiantum,
        aes-256-hctr2, speck128-256-xts, speck128-256-cts (the fscrypt mode names; Speck on v4.18 and v4.19 only; a v1 key goes to
        the user keyring on a kernel without FS_IOC_ADD_ENCRYPTION_KEY); --flags: the policy flags number (padding 0-3, 0x4 direct key, 0x8 iv_ino_lblk_64,
        0x10 iv_ino_lblk_32); --log2-data-unit-size: byte 4 of a v2 policy (0: the block size; v6.7 and later)
    fsop.py crypt-keys --seed S
        print the keys crypt-dir derives from S as JSON, one entry per policy version (a keys file's `keys`, fixture.md section 9):
        {"policy_version", "descriptor" (v1) or "identifier" (v2), "raw"}, hex. Throwaway test keys: anyone can derive them again.
    fsop.py add-keys MNT --file KEYS.json
        add every key of a keys file (<slug>.keys.json) to the filesystem mounted at MNT, as crypt-dir adds its key; a v2 key
        whose identifier the kernel returns differs from the file's is an error. Then the encrypted objects read with their keys.
    fsop.py mksock PATH
        bind an AF_UNIX socket at PATH, which leaves its socket inode (no allow-listed tool makes one)
    fsop.py fill DIR --count N --seed S --identity-root R [--size BYTES] [--name-len L] [--prefix P]
        create N regular files in DIR (names: P followed by the zero-padded index, padded with 'x' to L bytes when L is given),
        each BYTES long with the content generator's bytes for (S, R/<name>), R being DIR's path inside the volume
        (/cases/<ID>/subject); empty files when BYTES is 0: one step for a directory of many entries
    fsop.py link-many TARGET DIR --count N [--name-len L] [--prefix P]
        N hard links to TARGET in DIR, named like `fill` names them
    fsop.py unlink-many DIR --count N [--name-len L] [--prefix P] [--keep-every K]
        unlink the N names link-many or fill made in DIR (same N, L, P), all of them or all but every K-th: a directory as large
        as the driver grew it (ext4 never shrinks a directory) with few entries left (a 64 KiB-block htree of 8189 leaves)

    fsop.py hold-unlinked DIR --count N [--size BYTES] [--prefix P] [--seed S --identity-root R] [--xattr NAME=LEN]...
        create N files in DIR as `fill` does (each given xattr NAME of LEN bytes of the content generator's stream for
        (S, R/<name>#NAME)), open each, unlink it, and leave a detached process holding them open (until the VM
        ends): N open unlinked files, which an unclean end leaves on the orphan list (or in the orphan file). The volume cannot be
        unmounted while they are held, so a design that uses it ends with a crash step.
        --fsync: fsync each file after it is created and again, through the open descriptor, after its unlink (a fast commit of an
        inode whose link count is 0, EXT4-FC-027). --release I (repeatable): once all are unlinked the holder closes the I-th
        file (from 0), which is evicted and leaves the orphan list (its orphan file slot zeroed between live ones, EXT4-ORPHAN-029)
    fsop.py set-quota MNT --id N [--type user|group|project] [--values BHARD BSOFT CURSPACE IHARD ISOFT CURINODES BTIME ITIME]
        quotactl Q_SETQUOTA for id N with every if_dqblk field valid (limits, usage, grace times; all 0 by default): setquota
        sets limits only (EXT4-QUOTA-026: id 0 with every field zero, written with dqb_itime 1 while its dquot is held)
    fsop.py create-raw DIR --name-hex HEX [--fsync]
        create an empty regular file in DIR whose name is the bytes HEX (a name that is not valid UTF-8, which no argv of a
        design can carry), and fsync it with --fsync
    fsop.py crash MODE MNT
        MODE poweroff | shutdown | shutdown-logflush: the build VM's crash step (vmjob.py ends the boot without an unmount right
        after it, vm-run.sh --crash). shutdown: EXT4_IOC_SHUTDOWN on MNT with EXT4_GOING_FLAGS_NOLOGFLUSH (the running transaction
        is lost), shutdown-logflush: with EXT4_GOING_FLAGS_LOGFLUSH (the journal is committed first), poweroff: no ioctl, the
        volume stays mounted until the power goes. What is committed (sync -f, fsync) before this step is on the disk. Writes
        the mode to the marker file /job/crash (CORPUS_CRASH_MARK) that tells vmjob.py and vm-run.sh the end is expected.
        --during-verity FILE [--after-blocks N]: first start FS_IOC_ENABLE_VERITY on FILE in a detached child and crash once N
        Merkle tree blocks are written (st_blocks): an interrupted verity enable (the inode on the orphan list). A design writes
        it as the crash step {"crash": MODE, "during_verity": "$MOUNT/...", "after_blocks": N}
        MODE gdb --then-symlink TARGET LINK: the cut point is a breakpoint of the host's kernel debugger (gdbcut.py) inside the
        operation, which is queued in /job/crash-then and run by vmjob.py after its result line (the VM is killed during it)
    fsop.py resize MNT --blocks N
        EXT4_IOC_RESIZE_FS: grow the mounted volume online to N blocks (the disk must be that large already: a design grows
        $IMG first with a host step `truncate --size SIZE $IMG`)
    fsop.py readdir DIR
        list DIR and print the entry count or the error the driver returned (EUCLEAN, EBADMSG, EIO); exit 0 either way: a
        step that makes the driver meet a damaged directory on purpose (ext4_error; with errors=remount-ro the journal aborts
        and s_errno is written)
    fsop.py tune-sb MNT [--encoding N] [--encoding-flags N] [--errors-behavior N] [--mnt-count N] [--max-mnt-count N]
                        [--checkinterval N] [--def-hash-alg N] [--set-compat M] [--set-incompat M] [--set-ro-compat M]
                        [--clear-compat M] [--clear-incompat M] [--clear-ro-compat M]
                        [--reserved-uid N] [--reserved-gid N]
        EXT4_IOC_SET_TUNE_SB_PARAM (v6.18+) on the mounted volume: the given superblock fields (each with its EXT4_TUNE_FL_* bit)
        and feature bits to set or clear (EXT4_TUNE_FL_EDIT_FEATURES; masks of the superblock's feature words, e.g.
        --set-incompat 0x20000 for casefold); the kernel refuses what it does not allow online (EINVAL, EOPNOTSUPP)
    fsop.py freeze MNT
        FIFREEZE (fsfreeze -f) on the mounted volume: the journal is flushed and the superblock written without needs_recovery,
        the volume stays mounted and frozen (orphans of files held open stay recorded); a design follows it with a crash step
    fsop.py swap-boot FILE
        EXT4_IOC_SWAP_BOOT on the regular file FILE: the boot loader inode 5 takes its blocks, size and i_blocks; FILE is left
        empty (ctime and i_generation of both inodes are set by the kernel, not reproducible)
    fsop.py checkpoint MNT [--flags N]
        EXT4_IOC_CHECKPOINT on MNT (flags: 0x1 discard, 0x2 zeroout, 0x4 dry run; default 0): the journal is committed and
        checkpointed, so what it held (an orphan list head s_last_orphan, an inode's i_dtime) is in place on the disk, while
        needs_recovery stays set on a mounted volume (fs/ext4/ioctl.c ext4_ioctl_checkpoint)

Prints nothing on success; one line on an error. Exit 0, 1 when the ioctl failed, 2 on bad arguments. Python 3.9+, standard library.
"""
import argparse
import ctypes
import errno
import hashlib
import hmac
import json
import os
import struct
import sys
import time

try:
    import fcntl
except ImportError:   # not on Linux: crypt-keys still runs, the ioctls do not
    fcntl = None

FS_IOC_ENABLE_VERITY = 0x40806685
FS_IOC_MEASURE_VERITY = 0xC0046686   # _IOWR('f', 134, struct fsverity_digest)
FS_IOC_ADD_ENCRYPTION_KEY = 0xC0506617
FS_IOC_SET_ENCRYPTION_POLICY = 0x800C6613
EXT4_IOC_SHUTDOWN = 0x8004587D   # _IOR('X', 125, __u32)
EXT4_IOC_CHECKPOINT = 0x4004662B   # _IOW('f', 43, __u32)
GOING = {"shutdown": 2, "shutdown-logflush": 1}   # EXT4_GOING_FLAGS_NOLOGFLUSH, EXT4_GOING_FLAGS_LOGFLUSH
CRASH_MARK = os.environ.get("CORPUS_CRASH_MARK", "/job/crash")   # in the build VM: the job share the host reads (vm-run.sh --crash)
CRASH_THEN = os.path.join(os.path.dirname(CRASH_MARK), "crash-then")   # crash gdb: the operation vmjob.py runs last
HASHES = {"sha256": 1, "sha512": 2}
MODES = {"aes-256-xts": 1, "aes-256-cts": 4, "aes-128-cbc": 5, "aes-128-cts": 6, "adiantum": 9, "aes-256-hctr2": 10,
         "speck128-256-xts": 7, "speck128-256-cts": 8}   # Speck: v4.18 and v4.19 only; the numbers are SM4's from v6.x
SYS_ADD_KEY = 248              # x86_64 add_key(2)
KEY_SPEC_USER_KEYRING = -4     # found by the kernel's request_key from every process of the user (v1 policies before v5.4)


def add_key_keyring(key):
    """A v1 key the pre-v5.4 way, for kernels without FS_IOC_ADD_ENCRYPTION_KEY: add_key(2) of a "logon" key named
    "fscrypt:<descriptor hex>" holding struct fscrypt_key {u32 mode 0; u8 raw[64]; u32 size} to the user keyring."""
    raw = bytes.fromhex(key["raw"])
    payload = struct.pack("<I64sI", 0, raw, len(raw))
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    r = libc.syscall(SYS_ADD_KEY, b"logon", f"fscrypt:{key['descriptor']}".encode(), payload, ctypes.c_size_t(len(payload)),
                     ctypes.c_int(KEY_SPEC_USER_KEYRING))
    if r < 0:
        e = ctypes.get_errno()
        raise OSError(e, f"add_key fscrypt:{key['descriptor']}: {os.strerror(e)}")
    return bytes.fromhex(key["descriptor"])


def signature_bytes(n):
    """N bytes that stand in for a built-in signature: SHA-512 blocks of a counter, the same in every build."""
    return b"".join(hashlib.sha512(b"not-a-signature:%d" % i).digest() for i in range((n + 63) // 64))[:n]


def measure_verity(path):
    """(algorithm name, digest) of FS_IOC_MEASURE_VERITY: struct fsverity_digest {u16 algorithm; u16 size; u8 digest[]}."""
    arg = bytearray(struct.pack("<HH", 0, 64) + bytes(64))
    fd = os.open(path, os.O_RDONLY)
    try:
        fcntl.ioctl(fd, FS_IOC_MEASURE_VERITY, arg, True)
    finally:
        os.close(fd)
    alg, size = struct.unpack_from("<HH", arg)
    return {v: k for k, v in HASHES.items()}[alg], bytes(arg[4:4 + size])


def verity(path, hash_name, block_size, salt_hex, signature_size=0):
    salt = bytes.fromhex(salt_hex or "")
    buf = ctypes.create_string_buffer(salt, max(1, len(salt)))
    sig = ctypes.create_string_buffer(signature_bytes(signature_size), max(1, signature_size))
    arg = struct.pack("<IIIIQIIQ", 1, HASHES[hash_name], block_size, len(salt), ctypes.addressof(buf) if salt else 0,
                      signature_size, 0, ctypes.addressof(sig) if signature_size else 0)
    fd = os.open(path, os.O_RDONLY)
    try:
        fcntl.ioctl(fd, FS_IOC_ENABLE_VERITY, arg + bytes(11 * 8))
    finally:
        os.close(fd)


def key_identifier(raw):
    """The v2 key identifier the kernel computes for a raw key (fs/crypto/keyring.c, fs/crypto/hkdf.c): HKDF-SHA512 with no salt
    (64 zero bytes), info "fscrypt\\0" followed by HKDF_CONTEXT_KEY_IDENTIFIER (1), 16 bytes."""
    prk = hmac.new(bytes(64), raw, hashlib.sha512).digest()
    return hmac.new(prk, b"fscrypt\0" + bytes([1]) + b"\x01", hashlib.sha512).digest()[:16]


def crypt_keys(seed):
    """The keys crypt-dir derives from `seed` (a fixture's slug): one raw key, sha512("crypt-key:" seed), named by a v1 descriptor
    (the first 8 bytes of sha512 of the key) and by a v2 identifier. [{"policy_version", "descriptor" or "identifier", "raw"}],
    hex; the one implementation the build (crypt-dir) and the observe script's keys file use."""
    raw = hashlib.sha512(("crypt-key:" + seed).encode()).digest()
    return [{"policy_version": 1, "descriptor": hashlib.sha512(raw).digest()[:8].hex(), "raw": raw.hex()},
            {"policy_version": 2, "identifier": key_identifier(raw).hex(), "raw": raw.hex()}]


def add_key(fd, key):
    """FS_IOC_ADD_ENCRYPTION_KEY of one key entry (crypt_keys) on an open file of the filesystem; the identifier the kernel
    returns for a v2 key (key_spec type 2), or the descriptor for a v1 key (type 1), as bytes."""
    raw = bytes.fromhex(key["raw"])
    if key["policy_version"] == 2:
        arg = bytearray(struct.pack("<II32sII8I", 2, 0, b"", len(raw), 0, *([0] * 8)) + raw)
        fcntl.ioctl(fd, FS_IOC_ADD_ENCRYPTION_KEY, arg, True)
        return bytes(arg[8:24])
    desc = bytes.fromhex(key["descriptor"])
    arg = bytearray(struct.pack("<II32sII8I", 1, 0, desc, len(raw), 0, *([0] * 8)) + raw)
    try:
        fcntl.ioctl(fd, FS_IOC_ADD_ENCRYPTION_KEY, arg, True)
    except OSError as e:
        if e.errno != 25:   # ENOTTY: a kernel before v5.4 (an older-driver build) takes v1 keys from the keyring only
            raise
        return add_key_keyring(key)
    return desc


def crypt_dir(path, seed, version, contents, filenames, flags, data_unit_bits=0):
    if data_unit_bits and version != 2:
        raise ValueError("--log2-data-unit-size: a v2 policy only")
    key = next(k for k in crypt_keys(seed) if k["policy_version"] == version)
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        name = add_key(fd, key)
        if version == 2:   # the identifier the kernel returned names the key
            pol = struct.pack("<BBBBB3s16s", 2, MODES[contents], MODES[filenames], flags, data_unit_bits, b"\0\0\0", name)
        else:
            pol = struct.pack("<BBBB8s", 0, MODES[contents], MODES[filenames], flags, name)
        fcntl.ioctl(fd, FS_IOC_SET_ENCRYPTION_POLICY, pol)
    finally:
        os.close(fd)


def add_keys(mnt, keys_file):
    """Add every key of a keys file to the filesystem mounted at `mnt`; ValueError when the kernel names a v2 key differently."""
    keys = json.loads(open(keys_file, encoding="utf-8").read())["keys"]
    fd = os.open(mnt, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for k in keys:
            got = add_key(fd, k).hex()
            want = k.get("identifier") or k.get("descriptor")
            if got != want:
                raise ValueError(f"the kernel names the v{k['policy_version']} key {got}, the keys file says {want}")
    finally:
        os.close(fd)
    return len(keys)


def mksock(path):
    import socket
    with socket.socket(socket.AF_UNIX) as s:
        s.bind(path)


def names(count, prefix, name_len):
    width = len(str(max(count - 1, 0)))
    for i in range(count):
        n = f"{prefix}{i:0{width}d}"
        yield n.ljust(name_len, "x") if name_len else n


def fill(d, count, seed, size, name_len, prefix, identity_root, which=1):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import content
    os.makedirs(d, exist_ok=True)
    for n in names(count, prefix, name_len):
        p = os.path.join(d, n)
        if size:
            content.write(p, seed, f"{identity_root.rstrip('/')}/{n}", [(0, size)], which)
        else:
            os.close(os.open(p, os.O_WRONLY | os.O_CREAT, 0o644))


def link_many(target, d, count, name_len, prefix):
    os.makedirs(d, exist_ok=True)
    for n in names(count, prefix, name_len):
        os.link(target, os.path.join(d, n))


def unlink_many(d, count, name_len, prefix, keep_every):
    """Unlink the names link-many/fill made (same count, name length and prefix), keeping every K-th (index % K == 0) when K is
    given: a directory the driver grew stays as large as it got (ext4 never merges or frees directory blocks), its entries few."""
    for i, n in enumerate(names(count, prefix, name_len)):
        if not (keep_every and i % keep_every == 0):
            os.unlink(os.path.join(d, n))


def hold_unlinked(d, count, seed, size, prefix, identity_root, xattrs=(), do_fsync=False, release=(), which=1):
    if any(i < 0 or i >= count for i in release):
        raise ValueError(f"--release: an index from 0 to {count - 1}")
    fill(d, count, seed, size, 0, prefix, identity_root, which)
    fds = []
    for n in names(count, prefix, 0):
        p = os.path.join(d, n)
        for name, length in xattrs:   # value: the content generator's bytes for (seed, <file's identity>#<xattr name>)
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import content
            os.setxattr(p, name, content.stream(seed, f"{identity_root.rstrip('/')}/{n}#{name}", 0, length, which))
        fd = os.open(p, os.O_RDONLY)
        fds.append(fd)
        if do_fsync:
            os.fsync(fd)
        os.unlink(p)
        if do_fsync:
            os.fsync(fd)
    r, w = os.pipe()
    if os.fork() == 0:   # the holder: its own session, no standard streams (the logger waits for them), the fds stay open
        try:
            os.setsid()
            dn = os.open(os.devnull, os.O_RDWR)
            for i in (0, 1, 2):
                os.dup2(dn, i)
            for i in release:   # the last reference to that file: evicted now, before the parent goes on
                os.close(fds[i])
            os.close(r)
            os.close(w)
            while True:
                time.sleep(3600)
        finally:
            os._exit(0)
    os.close(w)
    os.read(r, 1)   # returns at the end of the pipe: the holder has closed its copy, so it is detached
    for fd in fds:
        os.close(fd)


def create_raw(d, name_hex, do_fsync):
    name = bytes.fromhex(name_hex)
    if not name or b"/" in name or b"\0" in name:
        raise ValueError("--name-hex: a name of 1 or more bytes without '/' or NUL")
    fd = os.open(os.path.join(os.fsencode(d), name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        if do_fsync:
            os.fsync(fd)
    finally:
        os.close(fd)


def verity_in_progress(path, after_blocks, timeout=120.0):
    """Start FS_IOC_ENABLE_VERITY on `path` in a detached child (its own session, no standard streams) and return once the file
    has grown by `after_blocks` filesystem blocks of Merkle tree (st_blocks, which counts the delayed-allocation reservation of the
    tree pages ext4 writes past EOF): the enable is then in progress (the inode on the orphan list, EXT4_STATE_VERITY_IN_PROGRESS)
    and the caller crashes the volume. ValueError when the ioctl ends first (a bigger file is needed) or the timeout passes."""
    bs = os.statvfs(path).f_bsize
    start = os.stat(path).st_blocks
    pid = os.fork()
    if pid == 0:
        try:
            os.setsid()
            dn = os.open(os.devnull, os.O_RDWR)
            for i in (0, 1, 2):
                os.dup2(dn, i)
            verity(path, "sha256", bs, "")
        except BaseException:
            pass
        finally:
            os._exit(0)
    deadline = time.monotonic() + timeout
    while (os.stat(path).st_blocks - start) * 512 < after_blocks * bs:
        if os.waitpid(pid, os.WNOHANG)[0]:
            raise ValueError(f"FS_IOC_ENABLE_VERITY on {path} ended before {after_blocks} tree blocks were written: "
                             "use a bigger file or a smaller --after-blocks")
        if time.monotonic() > deadline:
            raise ValueError(f"FS_IOC_ENABLE_VERITY on {path}: no {after_blocks} tree blocks after {timeout:.0f} s")
        time.sleep(0.0005)


def crash(mode, mnt, during_verity=None, after_blocks=1, then_symlink=None):
    if during_verity:   # the crash lands while FS_IOC_ENABLE_VERITY is building the Merkle tree
        verity_in_progress(during_verity, after_blocks)
    if mode == "gdb":   # the operation the debugger cuts runs after vmjob.py's result line (run_crash_then)
        if not then_symlink:
            raise ValueError("crash gdb: --then-symlink TARGET LINK names the operation the breakpoint cuts")
        with open(CRASH_THEN, "w") as f:
            json.dump(["symlink", *then_symlink], f)
    elif mode != "poweroff":
        fd = os.open(mnt, os.O_RDONLY | os.O_DIRECTORY)
        try:   # the argument is a pointer to the flags (fs/ext4/ioctl.c: get_user)
            fcntl.ioctl(fd, EXT4_IOC_SHUTDOWN, struct.pack("<I", GOING[mode]))
        finally:
            os.close(fd)
    with open(CRASH_MARK, "w") as f:
        f.write(mode + "\n")
        f.flush()
        os.fsync(f.fileno())


# EXT4_IOC_SET_TUNE_SB_PARAM (v6.18+, include/uapi/linux/ext4.h): struct ext4_tune_sb_params, 232 bytes, and the fields the
# tune-sb op sets: name -> (struct offset, struct format, EXT4_TUNE_FL_* bit)
TUNE_FMT = "<IIHHHHQQQIIIIHHBBHIIIIIIIII64s68s"
TUNE_SIZE = struct.calcsize(TUNE_FMT)
EXT4_IOC_SET_TUNE_SB_PARAM = (1 << 30) | (TUNE_SIZE << 16) | (ord("f") << 8) | 46   # _IOW('f', 46, struct ext4_tune_sb_params)
TUNE_FIELDS = {"errors_behavior": (2, 0x1), "mnt_count": (3, 0x2), "max_mnt_count": (4, 0x4), "checkinterval": (1, 0x8),
               "def_hash_alg": (15, 0x200), "encoding": (13, 0x10000), "encoding_flags": (14, 0x20000),
               "reserved_uid": (10, 0x40), "reserved_gid": (11, 0x80)}
FEATURE_MASKS = ("set_compat", "set_incompat", "set_ro_compat", "clear_compat", "clear_incompat", "clear_ro_compat")


def tune_sb(mnt, fields, masks):
    """EXT4_IOC_SET_TUNE_SB_PARAM on the volume mounted at MNT: `fields` {name: value} of TUNE_FIELDS (each sets its
    EXT4_TUNE_FL_* bit), `masks` {set_incompat: N, ...} the features to set and clear (EXT4_TUNE_FL_EDIT_FEATURES). The kernel
    writes the superblock through the journal (fs/ext4/ioctl.c ext4_ioctl_set_tune_sb)."""
    vals = [0] * len(struct.unpack(TUNE_FMT, bytes(TUNE_SIZE)))
    vals[-2:] = [b"", b""]
    flags = 0
    for name, value in fields.items():
        idx, bit = TUNE_FIELDS[name]
        vals[idx] = value
        flags |= bit
    if any(masks.values()):
        flags |= 0x4000   # EXT4_TUNE_FL_EDIT_FEATURES
        for i, name in enumerate(FEATURE_MASKS):
            vals[21 + i] = masks.get(name, 0)   # set_feature_compat_mask is field 21 (after feature_compat/incompat/ro_compat)
    vals[0] = flags
    fd = os.open(mnt, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.ioctl(fd, EXT4_IOC_SET_TUNE_SB_PARAM, struct.pack(TUNE_FMT, *vals))
    finally:
        os.close(fd)


EXT4_IOC_RESIZE_FS = 0x40086610   # _IOW('f', 16, __u64)


def resize(mnt, blocks):
    """EXT4_IOC_RESIZE_FS on the volume mounted at MNT: grow it online to `blocks` blocks (the device must already be that
    large: a host step `truncate --size` of $IMG before the boot)."""
    fd = os.open(mnt, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.ioctl(fd, EXT4_IOC_RESIZE_FS, struct.pack("<Q", blocks))
    finally:
        os.close(fd)


FIFREEZE = 0xC0045877            # _IOWR('X', 119, int)
EXT4_IOC_SWAP_BOOT = 0x6611      # _IO('f', 17)


def freeze(mnt):
    """FIFREEZE on the volume mounted at MNT (fsfreeze -f): ext4_freeze flushes the journal and writes the superblock without
    needs_recovery while the volume stays mounted read-write (orphans of files still held open stay recorded). The volume is
    left frozen: a design ends the boot with a crash step (poweroff), so nothing thaws it."""
    fd = os.open(mnt, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.ioctl(fd, FIFREEZE, struct.pack("<i", 0))
    finally:
        os.close(fd)


def swap_boot(path):
    """EXT4_IOC_SWAP_BOOT on the regular file PATH (opened for writing, as the ioctl needs): the boot loader inode 5 takes the
    file's blocks, size and i_blocks, the file is left empty (fs/ext4/ioctl.c swap_inode_boot_loader)."""
    fd = os.open(path, os.O_WRONLY)
    try:
        fcntl.ioctl(fd, EXT4_IOC_SWAP_BOOT)
    finally:
        os.close(fd)


def checkpoint(mnt, flags):
    fd = os.open(mnt, os.O_RDONLY | os.O_DIRECTORY)
    try:   # the argument is a pointer to the flags (fs/ext4/ioctl.c: get_user)
        fcntl.ioctl(fd, EXT4_IOC_CHECKPOINT, struct.pack("<I", flags))
    finally:
        os.close(fd)


Q_SETQUOTA = 0x800008   # include/uapi/linux/quota.h
QIF_ALL = 0x3f          # QIF_LIMITS | QIF_USAGE | QIF_TIMES
QUOTA_TYPES = {"user": 0, "group": 1, "project": 2}


def set_quota(mnt, qtype, qid, values):
    """quotactl(Q_SETQUOTA) for one id with every field of struct if_dqblk given (limits, usage and grace times, all valid):
    what setquota cannot do, since it sets limits only. `values`: bhardlimit, bsoftlimit, curspace, ihardlimit, isoftlimit,
    curinodes, btime, itime."""
    dev = next((f.split()[0] for f in open("/proc/self/mounts") if f.split()[1] == os.path.realpath(mnt)), None)
    if dev is None:
        raise ValueError(f"{mnt} is not a mount point")
    blk = struct.pack("<8QI4x", *values, QIF_ALL)   # struct if_dqblk: eight __u64, __u32 dqb_valid, padded to 8
    libc = ctypes.CDLL(None, use_errno=True)
    buf = ctypes.create_string_buffer(blk, len(blk))
    if libc.quotactl((Q_SETQUOTA << 8) | QUOTA_TYPES[qtype], dev.encode(), qid, buf) != 0:
        e = ctypes.get_errno()
        raise OSError(e, os.strerror(e))


def read_file(path):
    """Reads the whole file and drops nothing: the driver then knows its holes (ext4's extent status tree)."""
    n = 0
    with open(path, "rb") as f:
        while True:
            part = f.read(1 << 20)
            if not part:
                return n
            n += len(part)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="op", required=True)
    cp = sub.add_parser("checkpoint")
    cp.add_argument("mnt")
    cp.add_argument("--flags", type=lambda s: int(s, 0), default=0)
    hu = sub.add_parser("hold-unlinked")
    hu.add_argument("dir")
    hu.add_argument("--count", type=int, required=True)
    hu.add_argument("--size", type=int, default=0)
    hu.add_argument("--prefix", default="o")
    hu.add_argument("--seed", default="")
    hu.add_argument("--identity-root", default="")
    hu.add_argument("--stream", type=int, choices=(1, 2), default=1, help="the content generator's stream (content.py)")
    hu.add_argument("--xattr", action="append", default=[], metavar="NAME=LEN",
                    help="set xattr NAME of LEN bytes on each file before it is unlinked (repeatable)")
    hu.add_argument("--fsync", action="store_true", help="fsync each file after its creation and after its unlink")
    hu.add_argument("--release", type=int, action="append", default=[], metavar="I",
                    help="the holder closes the I-th file (from 0) once all are unlinked (repeatable)")
    sub.add_parser("read").add_argument("file")
    sq = sub.add_parser("set-quota")
    sq.add_argument("mnt")
    sq.add_argument("--type", choices=sorted(QUOTA_TYPES), default="user")
    sq.add_argument("--id", type=int, required=True)
    sq.add_argument("--values", type=int, nargs=8, default=[0] * 8,
                    metavar="N", help="bhard bsoft curspace ihard isoft curinodes btime itime (default all 0)")
    rw = sub.add_parser("create-raw")
    rw.add_argument("dir")
    rw.add_argument("--name-hex", required=True)
    rw.add_argument("--fsync", action="store_true")
    cr = sub.add_parser("crash")
    cr.add_argument("mode", choices=["poweroff", "shutdown", "shutdown-logflush", "gdb"])
    cr.add_argument("mnt")
    cr.add_argument("--during-verity", metavar="FILE", help="crash while FS_IOC_ENABLE_VERITY on FILE is in progress")
    cr.add_argument("--after-blocks", type=int, default=1, help="with --during-verity: once this many tree blocks are written")
    cr.add_argument("--then-symlink", nargs=2, metavar=("TARGET", "LINK"), help="with gdb: the operation the breakpoint cuts")
    rs = sub.add_parser("resize")
    rs.add_argument("mnt")
    rs.add_argument("--blocks", type=int, required=True)
    rd = sub.add_parser("readdir")
    rd.add_argument("dir")
    fz = sub.add_parser("freeze")
    fz.add_argument("mnt")
    sub.add_parser("mksock").add_argument("path")
    sb = sub.add_parser("swap-boot")
    sb.add_argument("file")
    ts = sub.add_parser("tune-sb")
    ts.add_argument("mnt")
    for name in TUNE_FIELDS:
        ts.add_argument("--" + name.replace("_", "-"), dest=name, type=lambda s: int(s, 0))
    for name in FEATURE_MASKS:
        ts.add_argument("--" + name.replace("_", "-"), dest=name, type=lambda s: int(s, 0), default=0,
                        help="a feature mask (the superblock word's bits)")
    f = sub.add_parser("fill")
    f.add_argument("dir")
    f.add_argument("--count", type=int, required=True)
    f.add_argument("--seed", required=True)
    f.add_argument("--size", type=int, default=0)
    f.add_argument("--name-len", type=int, default=0)
    f.add_argument("--prefix", default="f")
    f.add_argument("--identity-root", required=True)
    f.add_argument("--stream", type=int, choices=(1, 2), default=1, help="the content generator's stream (content.py)")
    lm = sub.add_parser("link-many")
    lm.add_argument("target")
    lm.add_argument("dir")
    lm.add_argument("--count", type=int, required=True)
    lm.add_argument("--name-len", type=int, default=0)
    lm.add_argument("--prefix", default="l")
    um = sub.add_parser("unlink-many")
    um.add_argument("dir")
    um.add_argument("--count", type=int, required=True)
    um.add_argument("--name-len", type=int, default=0)
    um.add_argument("--prefix", default="l")
    um.add_argument("--keep-every", type=int, default=0)
    v = sub.add_parser("verity")
    v.add_argument("file")
    v.add_argument("--hash", choices=sorted(HASHES), default="sha256")
    v.add_argument("--block-size", type=int, default=4096)
    v.add_argument("--salt", default="")
    v.add_argument("--signature-size", type=int, default=0)
    mv = sub.add_parser("measure-verity")
    mv.add_argument("file")
    c = sub.add_parser("crypt-dir")
    c.add_argument("dir")
    c.add_argument("--seed", required=True)
    c.add_argument("--version", type=int, choices=[1, 2], default=2)
    c.add_argument("--contents", choices=sorted(MODES), default="aes-256-xts")
    c.add_argument("--filenames", choices=sorted(MODES), default="aes-256-cts")
    c.add_argument("--flags", type=lambda s: int(s, 0), default=0)
    c.add_argument("--log2-data-unit-size", type=int, default=0)
    k = sub.add_parser("crypt-keys")
    k.add_argument("--seed", required=True)
    ak = sub.add_parser("add-keys")
    ak.add_argument("mnt")
    ak.add_argument("--file", required=True)
    a = ap.parse_args()
    try:
        if a.op == "read":
            print(read_file(a.file))
        elif a.op == "crypt-keys":
            print(json.dumps(crypt_keys(a.seed)))
        elif a.op == "add-keys":
            add_keys(a.mnt, a.file)
        elif a.op == "verity":
            verity(a.file, a.hash, a.block_size, a.salt, a.signature_size)
        elif a.op == "measure-verity":
            alg, digest = measure_verity(a.file)
            print(f"{alg} {digest.hex()} {a.file}")
        elif a.op == "fill":
            fill(a.dir, a.count, a.seed, a.size, a.name_len, a.prefix, a.identity_root, a.stream)
        elif a.op == "hold-unlinked":
            if (a.size or a.xattr) and not (a.seed and a.identity_root):
                raise ValueError("--size and --xattr need --seed and --identity-root")
            xattrs = [(x.partition("=")[0], int(x.partition("=")[2])) for x in a.xattr]
            hold_unlinked(a.dir, a.count, a.seed, a.size, a.prefix, a.identity_root, xattrs, a.fsync, a.release, a.stream)
        elif a.op == "set-quota":
            set_quota(a.mnt, a.type, a.id, a.values)
        elif a.op == "create-raw":
            create_raw(a.dir, a.name_hex, a.fsync)
        elif a.op == "crash":
            crash(a.mode, a.mnt, a.during_verity, a.after_blocks, a.then_symlink)
        elif a.op == "resize":
            resize(a.mnt, a.blocks)
        elif a.op == "readdir":
            try:   # the driver's refusal is the point (an ext4_error on a damaged directory): printed, not a failure
                print(f"readdir {a.dir}: {len(os.listdir(a.dir))} entries")
            except OSError as e:
                print(f"readdir {a.dir}: {errno.errorcode.get(e.errno, e.errno)} ({e.strerror})")
        elif a.op == "tune-sb":
            fields = {n: getattr(a, n) for n in TUNE_FIELDS if getattr(a, n) is not None}
            masks = {n: getattr(a, n) for n in FEATURE_MASKS}
            if not fields and not any(masks.values()):
                raise ValueError("tune-sb: nothing to set")
            tune_sb(a.mnt, fields, masks)
        elif a.op == "checkpoint":
            checkpoint(a.mnt, a.flags)
        elif a.op == "freeze":
            freeze(a.mnt)
        elif a.op == "mksock":
            mksock(a.path)
        elif a.op == "swap-boot":
            swap_boot(a.file)
        elif a.op == "link-many":
            link_many(a.target, a.dir, a.count, a.name_len, a.prefix)
        elif a.op == "unlink-many":
            unlink_many(a.dir, a.count, a.name_len, a.prefix, a.keep_every)
        else:
            crypt_dir(a.dir, a.seed, a.version, a.contents, a.filenames, a.flags, a.log2_data_unit_size)
        return 0
    except (OSError, ValueError) as e:
        print(f"fsop {a.op}: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
