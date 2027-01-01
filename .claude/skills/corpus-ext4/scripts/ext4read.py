"""A strict ext4 reader, written from the kernel's documentation and source, for the proofs of the ext4 cases (proofs.py). Not a reader that counts for an
answer: Linux is that. proofs.py runs it as it is, and again with one piece of its text replaced: that is the careless reader.

    Volume(path, journal=None, replay=True, keys=()).lines(targets) -> [first line, a line for each object], in the form of a view

Refused: the volume does not open. Bad: an object fails. Linux only (the CRC32c comes from the kernel, AF_ALG); a disk with a key needs python3-cryptography."""
import base64
import functools
import hashlib
import hmac
import os
import socket
import struct
import sys
import unicodedata
import zlib

sys.setrecursionlimit(5000)
INCOMPAT = {"filetype": 2, "recover": 4, "journal_dev": 8, "meta_bg": 0x10, "extents": 0x40, "64bit": 0x80, "mmp": 0x100, "flex_bg": 0x200, "ea_inode": 0x400,
            "dirdata": 0x1000, "csum_seed": 0x2000, "largedir": 0x4000, "inline_data": 0x8000, "encrypt": 0x10000, "casefold": 0x20000}
KNOWN = sum(INCOMPAT.values()) - 0x1000 - 8
RO = {"sparse_super": 1, "large_file": 2, "huge_file": 8, "gdt_csum": 0x10, "dir_nlink": 0x20, "extra_isize": 0x40, "quota": 0x100, "bigalloc": 0x200,
      "metadata_csum": 0x400, "readonly": 0x1000, "project": 0x2000, "shared_blocks": 0x4000, "verity": 0x8000, "orphan_present": 0x10000}
COMPAT = {"has_journal": 4, "ext_attr": 8, "resize_inode": 0x10, "dir_index": 0x20, "sparse_super2": 0x200, "fast_commit": 0x400, "stable_inodes": 0x800, "orphan_file": 0x1000}
FL_ENCRYPT, FL_INDEX, FL_HUGE, FL_EXTENTS, FL_VERITY, FL_EA_INODE, FL_INLINE, FL_CASEFOLD = 0x800, 0x1000, 0x40000, 0x80000, 0x100000, 0x200000, 0x10000000, 0x40000000
TYPES = {1: "fifo", 2: "chardev", 4: "dir", 6: "blockdev", 8: "file", 10: "symlink", 12: "socket"}
PREFIX = {1: "user.", 2: "system.posix_acl_access", 3: "system.posix_acl_default", 4: "trusted.", 6: "security.", 7: "system.", 8: "system.richacl", 10: "gnu."}
HIDDEN = (5, 9)
TRUST_INDEX = False     # a name that the index does not lead to: gone (True), or looked for in all blocks
READ_MOST = 1 << 29      # more bytes of one file than this are compared by their places
le16 = lambda b, o: int.from_bytes(b[o:o + 2], "little")  # noqa: E731
le32 = lambda b, o: int.from_bytes(b[o:o + 4], "little")  # noqa: E731
be16 = lambda b, o: int.from_bytes(b[o:o + 2], "big")  # noqa: E731
be32 = lambda b, o: int.from_bytes(b[o:o + 4], "big")  # noqa: E731
be64 = lambda b, o: int.from_bytes(b[o:o + 8], "big")  # noqa: E731
p32 = lambda v: struct.pack("<I", v & 0xFFFFFFFF)  # noqa: E731


class Bad(Exception):
    """An object that cannot be read. `op`: the operation that a view would name."""
    op = None


class Refused(Exception):
    """The volume cannot be opened."""


class NoKey(Bad):
    pass


@functools.lru_cache(4096)
def _crc_socket(seed):
    s = socket.socket(socket.AF_ALG, socket.SOCK_SEQPACKET, 0)
    s.bind(("hash", "crc32c"))
    s.setsockopt(socket.SOL_ALG, socket.ALG_SET_KEY, p32(seed))
    return s


@functools.lru_cache(1 << 16)
def crc32c(seed, data):
    """As the kernel's crc32c(): neither end is inverted."""
    s = socket.socket(socket.AF_ALG, socket.SOCK_SEQPACKET, 0)
    with s:
        s.bind(("hash", "crc32c"))
        s.setsockopt(socket.SOL_ALG, socket.ALG_SET_KEY, p32(seed))
        op, _ = s.accept()
        with op:
            data = bytes(data)
            for at in range(0, len(data) or 1, 32768):
                op.send(data[at:at + 32768], socket.MSG_MORE if at + 32768 < len(data) else 0)
            return ~int.from_bytes(op.recv(4), "little") & 0xFFFFFFFF


def crc16(seed, data):
    for b in data:
        seed ^= b
        for _ in range(8):
            seed = seed >> 1 ^ (0xA001 if seed & 1 else 0)
    return seed


def crc32_be(seed, data):
    table = _be_table()
    for b in data:
        seed = seed << 8 & 0xFFFFFFFF ^ table[seed >> 24 ^ b]
    return seed


@functools.lru_cache(1)
def _be_table():
    out = []
    for i in range(256):
        c = i << 24
        for _ in range(8):
            c = (c << 1 ^ (0x04C11DB7 if c >> 31 else 0)) & 0xFFFFFFFF
        out.append(c)
    return out


# ---- names: hashes and folding ---------------------------------------------------------------------------------------------------

M32 = 0xFFFFFFFF
NEWER = {0x2C2F, 0x2C5F, 0xA7C0, 0xA7C1, 0xA7C7, 0xA7C8, 0xA7C9, 0xA7CA, 0xA7D0, 0xA7D1, 0xA7D6, 0xA7D7, 0xA7D8, 0xA7D9, 0xA7F5, 0xA7F6, *range(0x10570, 0x105C0)}   # not assigned in Unicode 12.1


def ignorable(c):
    n = ord(c)
    return n in (0xAD, 0x34F, 0x61C, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x3164, 0xFEFF, 0xFFA0) or 0x180B <= n <= 0x180E or 0x200B <= n <= 0x200F or 0x202A <= n <= 0x202E \
        or 0x2060 <= n <= 0x206F or 0xFE00 <= n <= 0xFE0F or 0xFFF0 <= n <= 0xFFF8 or 0x1BCA0 <= n <= 0x1BCA3 or 0x1D173 <= n <= 0x1D17A or 0xE0000 <= n <= 0xE0FFF


def fold(raw):
    """The bytes of a name as a casefold folder compares it: NFDi with the case folded (Unicode 12.1); None: no valid UTF-8, compared as it is."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    text = "".join(c for c in decompose(text) if not ignorable(c))
    text = "".join(c if ord(c) in NEWER else c.casefold() for c in text)
    return decompose(text).encode("utf-8")


def decompose(text):
    return unicodedata.normalize("NFD", text)


def half_md4(buf, words):
    a, b, c, d = buf
    rol = lambda v, n: (v << n | v >> 32 - n) & M32  # noqa: E731
    f = lambda x, y, z: z ^ x & (y ^ z)  # noqa: E731
    g = lambda x, y, z: (x & y) + ((x ^ y) & z)  # noqa: E731
    h = lambda x, y, z: x ^ y ^ z  # noqa: E731
    for fn, k, order, turn in ((f, 0, range(8), (3, 7, 11, 19)), (g, 0x5A827999, (1, 3, 5, 7, 0, 2, 4, 6), (3, 5, 9, 13)), (h, 0x6ED9EBA1, (3, 7, 2, 6, 1, 5, 0, 4), (3, 9, 11, 15))):
        for n, i in enumerate(order):
            a = rol(a + fn(b, c, d) + words[i] + k & M32, turn[n & 3])
            a, b, c, d = d, a, b, c
    return [x + y & M32 for x, y in zip(buf, (a, b, c, d))]


def tea(buf, words):
    b0, b1, total = buf[0], buf[1], 0
    a, b, c, d = words[:4]
    for _ in range(16):
        total = total + 0x9E3779B9 & M32
        b0 = b0 + ((b1 << 4) + a ^ b1 + total ^ (b1 >> 5) + b) & M32
        b1 = b1 + ((b0 << 4) + c ^ b0 + total ^ (b0 >> 5) + d) & M32
    return [buf[0] + b0 & M32, buf[1] + b1 & M32, *buf[2:]]


def words_of(msg, num, signed):
    """str2hashbuf: `num` words of the name's next bytes, filled up with its length."""
    pad = len(msg) | len(msg) << 8
    pad |= pad << 16
    out, val, n = [], pad, min(len(msg), num * 4)
    for i in range(n):
        c = msg[i] - 256 if signed and msg[i] > 127 else msg[i]
        val = c + (val << 8) & M32
        if i % 4 == 3:
            out.append(val)
            val = pad
    if len(out) < num:
        out.append(val)
    return out + [pad] * (num - len(out))


def siphash(key, data):
    k0, k1 = struct.unpack("<QQ", key)
    v = [k0 ^ 0x736F6D6570736575, k1 ^ 0x646F72616E646F6D, k0 ^ 0x6C7967656E657261, k1 ^ 0x7465646279746573]
    m64 = (1 << 64) - 1

    def turn(times):
        a, b, c, d = v
        for _ in range(times):
            a = a + b & m64; b = (b << 13 | b >> 51) & m64 ^ a; a = (a << 32 | a >> 32) & m64  # noqa: E702
            c = c + d & m64; d = (d << 16 | d >> 48) & m64 ^ c  # noqa: E702
            a = a + d & m64; d = (d << 21 | d >> 43) & m64 ^ a  # noqa: E702
            c = c + b & m64; b = (b << 17 | b >> 47) & m64 ^ c; c = (c << 32 | c >> 32) & m64  # noqa: E702
        v[:] = a, b, c, d
    data = data + bytes(-(len(data) + 1) % 8) + bytes([len(data) & 255])
    for at in range(0, len(data), 8):
        w = int.from_bytes(data[at:at + 8], "little")
        v[3] ^= w
        turn(2)
        v[0] ^= w
    v[2] ^= 255
    turn(4)
    return v[0] ^ v[1] ^ v[2] ^ v[3]


def dirhash(name, version, seed):
    """(hash, minor hash) of a name: versions 0 legacy, 1 half MD4, 2 TEA, and 3 to 5 the same over unsigned bytes."""
    signed = version < 3
    buf = [0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476]
    if any(seed):
        buf = list(seed)
    minor = 0
    kind = version % 3
    if kind == 0:
        h0, h1 = 0x12A3FE2D, 0x37ABE8F9
        for b in name:
            c = b - 256 if signed and b > 127 else b
            h = h1 + (h0 ^ c * 7152373 & M32) & M32
            if h & 0x80000000:
                h = h - 0x7FFFFFFF & M32
            h1, h0 = h0, h
        major = h0 << 1 & M32
    elif kind == 1:
        at = 0
        while at < len(name):
            buf = half_md4(buf, words_of(name[at:], 8, signed))
            at += 32
        major, minor = buf[1], buf[2]
    else:
        at = 0
        while at < len(name):
            buf = tea(buf, words_of(name[at:], 4, signed))
            at += 16
        major, minor = buf[0], buf[1]
    major &= ~1
    if major == 0xFFFFFFFE:
        major = 0xFFFFFFFC
    return major, minor


# ---- encryption ------------------------------------------------------------------------------------------------------------------

def aes(key, mode, data, decrypt=True):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
    c = Cipher(algorithms.AES(key), mode)
    c = c.decryptor() if decrypt else c.encryptor()
    return c.update(data) + c.finalize()


def xts(key, tweak, data, algorithm="AES"):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    if algorithm == "AES":
        return aes(key, modes.XTS(tweak), data)
    half = len(key) // 2                                                  # SM4: the mode by hand
    block = lambda k, b, d: (lambda c: c.update(b) + c.finalize())((lambda x: x.decryptor() if d else x.encryptor())(Cipher(algorithms.SM4(k), modes.ECB())))  # noqa: E731
    t, out = int.from_bytes(block(key[half:], tweak, False), "little"), []
    for at in range(0, len(data), 16):
        w = t.to_bytes(16, "little")
        out.append(bytes(a ^ b for a, b in zip(block(key[:half], bytes(a ^ b for a, b in zip(data[at:at + 16], w)), True), w)))
        t = t << 1 ^ (0x100000000000000000000000000000087 if t >> 127 else 0)
    return b"".join(out)


def cts(key, iv, data):
    """CBC with ciphertext stealing (CS3), decrypted."""
    from cryptography.hazmat.primitives.ciphers import modes
    if len(data) == 16:
        return aes(key, modes.CBC(iv), data)
    n = (len(data) - 1) // 16 * 16 - 16
    last = len(data) - n - 16
    a, b = data[n:n + 16], data[n + 16:]
    d = aes(key, modes.ECB(), a)
    tail = bytes(x ^ y for x, y in zip(d, b))
    full = b + d[last:]
    before = aes(key, modes.CBC(iv), data[:n]) if n else b""
    return before + bytes(x ^ y for x, y in zip(aes(key, modes.ECB(), full), data[n - 16:n] if n else iv)) + tail


def hkdf(key, info, size):
    prk = hmac.new(bytes(64), key, hashlib.sha512).digest()
    out, t, n = b"", b"", 1
    while len(out) < size:
        t = hmac.new(prk, t + b"fscrypt\0" + info + bytes([n]), hashlib.sha512).digest()
        out += t
        n += 1
    return out[:size]


def chacha(key, nonce, size, rounds=12):
    """The XChaCha key stream: a 32-byte nonce, of which 24 bytes come first and the block counter is in the end."""
    rol = lambda v, n: (v << n | v >> 32 - n) & M32  # noqa: E731

    def rounds_of(s):
        s = list(s)

        def q(a, b, c, d):
            s[a] = s[a] + s[b] & M32; s[d] = rol(s[d] ^ s[a], 16); s[c] = s[c] + s[d] & M32; s[b] = rol(s[b] ^ s[c], 12)  # noqa: E702
            s[a] = s[a] + s[b] & M32; s[d] = rol(s[d] ^ s[a], 8); s[c] = s[c] + s[d] & M32; s[b] = rol(s[b] ^ s[c], 7)  # noqa: E702
        for _ in range(rounds // 2):
            for z in ((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15), (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)):
                q(*z)
        return s
    const = (0x61707865, 0x3320646E, 0x79622D32, 0x6B206574)
    k = struct.unpack("<8I", key)
    sub = rounds_of((*const, *k, *struct.unpack("<4I", nonce[:16])))
    k = (*sub[:4], *sub[12:])
    counter, out = int.from_bytes(nonce[24:32], "little"), []
    for n in range((size + 63) // 64):
        s = (*const, *k, *struct.unpack("<2I", (counter + n & (1 << 64) - 1).to_bytes(8, "little")), *struct.unpack("<2I", nonce[16:24]))
        out.append(struct.pack("<16I", *(a + b & M32 for a, b in zip(rounds_of(s), s))))
    return b"".join(out)[:size]


def poly1305(r, data):
    r = int.from_bytes(r, "little") & 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF
    h = 0
    for at in range(0, len(data), 16):
        b = data[at:at + 16]
        h = (h + int.from_bytes(b + b"\1", "little")) * r % ((1 << 130) - 5)
    return h & (1 << 128) - 1


def nh(key, data):
    """NH with 4 passes of 64-bit sums over 32-bit words; the key words move by 4 for each pass."""
    w = struct.unpack(f"<{len(data) // 4}I", data)
    out = b""
    for p in range(4):
        total = 0
        for i in range(0, len(w), 4):
            k = key[p * 4 + i:p * 4 + i + 4]
            total += (w[i] + k[0] & M32) * (w[i + 2] + k[2] & M32) + (w[i + 1] + k[1] & M32) * (w[i + 3] + k[3] & M32)
        out += (total & (1 << 64) - 1).to_bytes(8, "little")
    return out


def adiantum(key, tweak, data):
    """Adiantum (XChaCha12, AES-256, NHPoly1305), decrypted."""
    from cryptography.hazmat.primitives.ciphers import modes
    stream = chacha(key, b"\1" + bytes(31), 32 + 16 + 16 + 1072)
    kaes, kt, km, knh = stream[:32], stream[32:48], stream[48:64], struct.unpack("<268I", stream[64:])
    bulk, last = data[:-16], data[-16:]

    def hashed(left):
        head = poly1305(kt, struct.pack("<QQ", len(left) * 8, 0) + tweak)
        msg = left + bytes(-len(left) % 16)
        parts = b"".join(nh(knh, msg[at:at + 1024]) for at in range(0, len(msg), 1024))
        return head + poly1305(km, parts)
    mask = (1 << 128) - 1
    middle = (int.from_bytes(last, "little") + hashed(bulk) & mask).to_bytes(16, "little")
    left = bytes(a ^ b for a, b in zip(bulk, chacha(key, middle + b"\1" + bytes(15), len(bulk))))
    return left + (int.from_bytes(aes(kaes, modes.ECB(), middle), "little") - hashed(left) & mask).to_bytes(16, "little")


def polyval_mul(a, b):
    """The product of POLYVAL's field (RFC 8452), x^128 + x^127 + x^126 + x^121 + 1, with x^-128."""
    p = 0
    for i in range(128):
        if a >> i & 1:
            p ^= b << i
    for i in range(128):
        if p >> i & 1:
            p ^= (1 | 1 << 121 | 1 << 126 | 1 << 127 | 1 << 128) << i
    return p >> 128


def hctr2(key, tweak, data):
    """AES-256-HCTR2, decrypted."""
    from cryptography.hazmat.primitives.ciphers import modes
    enc = lambda b: aes(key, modes.ECB(), b, False)  # noqa: E731
    num = lambda b: int.from_bytes(b, "little")  # noqa: E731
    h, mask = num(enc(bytes(16))), enc(b"\1" + bytes(15))

    def hashed(msg):
        rest = len(msg) % 16
        y = polyval_mul(2 * len(tweak) * 8 + 2 + (1 if rest else 0), h)
        for at in range(0, len(tweak), 16):
            y = polyval_mul(y ^ num(tweak[at:at + 16].ljust(16, b"\0")), h)
        if rest:
            msg = msg + b"\1" + bytes(15 - rest)
        for at in range(0, len(msg), 16):
            y = polyval_mul(y ^ num(msg[at:at + 16]), h)
        return y
    u, v = data[:16], data[16:]
    uu = num(u) ^ hashed(v)
    mm = num(aes(key, modes.ECB(), uu.to_bytes(16, "little")))
    s = uu ^ mm ^ num(mask)
    stream = b"".join(enc((s ^ n + 1).to_bytes(16, "little")) for n in range((len(v) + 15) // 16))
    plain = bytes(a ^ b for a, b in zip(v, stream))
    return (mm ^ hashed(plain)).to_bytes(16, "little") + plain


KEY_SIZE = {1: 64, 4: 32, 5: 16, 6: 16, 7: 32, 8: 16, 9: 32, 10: 32}


class Crypt:
    """What a folder's or file's context says, and the key that opens it."""
    def __init__(self, vol, ino, raw, kind):
        self.vol, self.ino, self.kind = vol, ino, kind
        version = raw[0] if raw else 0
        if version not in (1, 2) or len(raw) != {1: 28, 2: 40}[version]:
            raise Bad("the encryption context has a version that is not known")
        self.version, self.contents, self.names, self.flags = raw[:4]
        self.unit = vol.bs
        if version == 1:
            self.who, self.nonce = raw[4:12], raw[12:28]
        else:
            self.who, self.nonce = raw[8:24], raw[24:40]
            if raw[4]:
                self.unit = 1 << raw[4]
        pairs = ((1, 4), (5, 6), (9, 9)) if version == 1 else ((1, 4), (5, 6), (9, 9), (1, 10), (7, 8))
        if (self.contents, self.names) not in pairs or self.flags & (~7 if version == 1 else ~31):
            raise Bad("the encryption policy has a mode or a flag that is not known")
        self.master = vol.keys.get(self.who)

    @functools.cached_property
    def key(self):
        mode = self.contents if self.kind == "file" else self.names
        size = KEY_SIZE[mode]
        if self.master is None:
            raise NoKey("no key")
        if self.flags & 4:                                             # DIRECT_KEY: one key for the mode, the nonce goes into the IV
            return self.master[:size] if self.version == 1 else hkdf(self.master, b"\3" + bytes([mode]), size)
        if self.flags & 8:
            return hkdf(self.master, b"\4" + bytes([mode]) + self.vol.uuid, size)
        if self.flags & 16:
            return hkdf(self.master, b"\6" + bytes([mode]) + self.vol.uuid, size)
        if self.version == 1:
            from cryptography.hazmat.primitives.ciphers import modes
            return aes(self.nonce, modes.ECB(), self.master[:size], False)
        return hkdf(self.master, b"\2" + self.nonce, size)

    def iv(self, index):
        if self.flags & 4:
            return struct.pack("<Q", index) + self.nonce + bytes(8)
        if self.flags & 8:
            index |= self.ino << 32
        elif self.flags & 16:
            index = siphash(hkdf(self.master, b"\7", 16), struct.pack("<Q", self.ino)) + index & 0xFFFFFFFF
        return struct.pack("<Q", index) + bytes(24)

    def data(self, index, raw):
        mode, key, iv = self.contents, self.key, self.iv(index)
        if mode == 1:
            return xts(key, iv[:16], raw)
        if mode == 7:
            return xts(key, iv[:16], raw, "SM4")
        if mode == 9:
            return adiantum(key, iv, raw)
        from cryptography.hazmat.primitives.ciphers import modes
        return aes(key, modes.CBC(aes(hashlib.sha256(key).digest(), modes.ECB(), iv[:16], False)), raw)   # ESSIV

    def name(self, raw):
        """The name in plain text, without the padding."""
        key, iv = self.key, self.iv(0)
        if len(raw) < 16:
            raise Bad("an encrypted name of fewer than 16 bytes")
        out = self.unpadded(key, iv, raw)
        return out.rstrip(b"\0")

    def unpadded(self, key, iv, raw):
        if self.names == 4:
            return cts(key, iv[:16], raw)
        if self.names == 6:
            return cts(key, iv[:16], raw)
        if self.names == 9:
            return adiantum(key, iv, raw)
        if self.names == 10:
            return hctr2(key, iv, raw)
        raise Bad("a mode of names that is not known")

    def hash_key(self):
        """The key of the hashes of a folder with both encryption and casefold."""
        if self.master is None:
            raise NoKey("no key")
        return hkdf(self.master, b"\5" + self.nonce, 16)


def shown_locked(raw, hashes=(0, 0)):
    """What an encrypted name looks like without the key."""
    text = struct.pack("<II", *hashes) + (raw if len(raw) <= 149 else raw[:149] + hashlib.sha256(raw[149:]).digest())
    return base64.urlsafe_b64encode(text).rstrip(b"=")


# ---- the volume ------------------------------------------------------------------------------------------------------------------

class Disk:
    def __init__(self, path):
        self.fd = os.open(path, os.O_RDONLY)
        self.size = os.lseek(self.fd, 0, 2)

    def at(self, off, n):
        if off < 0 or off + n > self.size:
            raise Bad(f"a place outside the image: {off}")
        return os.pread(self.fd, n, off)


class Inode:
    pass


class Volume:
    def __init__(self, path, journal=None, replay=True, keys=()):
        self.disk = Disk(path)
        self.other = Disk(journal) if journal else None
        self.keys, self.over, self.raw_over, self.maps, self.folders = dict(keys), {}, {}, {}, {}
        self.cache, self.made = {}, {}
        self.open()
        if self.compat & COMPAT["has_journal"]:
            self.load_journal(replay)
            if self.over:                                              # the superblock and the descriptors can be in the log
                self.cache, self.made = {}, {}
                self.open()
            self.fast_commits()

    def at(self, off, n):
        """Bytes of the volume, with what the log puts over them."""
        if not self.over:
            return self.disk.at(off, n)
        out = b""
        while n:
            block, skip = divmod(off, self.bs)
            part = min(n, self.bs - skip)
            out += self.over[block][skip:skip + part] if block in self.over else self.disk.at(off, part)
            off, n = off + part, n - part
        return out

    def block(self, n):
        if not 0 < n < self.blocks:
            raise Bad(f"block {n} is outside the volume")
        return self.at(n * self.bs, self.bs)

    def open(self):
        if self.disk.size < 2048:
            raise Refused("the image is too short")
        s = self.sb = self.at(1024, 1024)
        if le16(s, 56) != 0xEF53:
            raise Refused("no ext4 signature")
        self.rev = le32(s, 76)
        self.compat, self.incompat, self.ro = le32(s, 92), le32(s, 96), le32(s, 100)
        if self.incompat & ~KNOWN:
            raise Refused("a feature that is not known")
        self.has = {**{k: bool(self.compat & b) for k, b in COMPAT.items()}, **{k: bool(self.incompat & b) for k, b in INCOMPAT.items()}, **{k: bool(self.ro & b) for k, b in RO.items()}}
        if self.has["metadata_csum"] and self.has["gdt_csum"]:
            self.has["gdt_csum"] = False
        if self.has["metadata_csum"] and (s[373] != 1 or crc32c(M32, s[:1020]) != le32(s, 1020)):
            raise Refused("the superblock's checksum is wrong")
        if self.has["encrypt"] and s[374]:
            raise Refused("an encryption level that is not known")
        self.uuid = s[104:120]
        self.seed = le32(s, 0x270) if self.has["csum_seed"] else crc32c(M32, self.uuid)
        log = le32(s, 24)
        if log > 6:
            raise Refused("a block size above 64 KiB")
        self.bs = 1024 << log
        self.first = le32(s, 20)
        self.blocks = le32(s, 4) | (le32(s, 0x150) << 32 if self.has["64bit"] else 0)
        self.bpg, self.ipg, self.inodes = le32(s, 32), le32(s, 40), le32(s, 0)
        self.cluster = 1024 << le32(s, 28) if self.has["bigalloc"] else self.bs
        if le32(s, 28) < log or self.cluster < self.bs:
            raise Refused("a cluster smaller than a block")
        self.isize = 128 if self.rev == 0 else le16(s, 88)
        if self.isize < 128 or self.isize & self.isize - 1 or self.isize > self.bs:
            raise Refused("a wrong inode size")
        self.dsize = le16(s, 254) if self.has["64bit"] else 32
        if self.dsize < 32 or self.dsize > self.bs or self.dsize & self.dsize - 1:
            raise Refused("a wrong descriptor size")
        if not self.bpg or not self.ipg or self.ipg > self.bs * 8:
            raise Refused("a wrong group size")
        if self.blocks * self.bs > self.disk.size or self.first >= self.blocks:
            raise Refused("the image is shorter than the volume")
        self.groups = (self.blocks - self.first + self.bpg - 1) // self.bpg
        self.creator = le32(s, 72)
        self.signed = not le32(s, 0x160) & 2
        self.hash_seed = struct.unpack_from("<4I", s, 0xEC)
        self.hash_version = s[0xFC]
        self.sb_block = 1 if self.bs == 1024 else 0
        self.descs = {}
        self.check_groups()

    def label(self):
        return self.sb[120:136].split(b"\0")[0]

    # -- groups --

    def has_super(self, g):
        if g == 0:
            return True
        if self.has["sparse_super2"]:
            return g in (le32(self.sb, 0x24C), le32(self.sb, 0x250))
        if g == 1 or not self.has["sparse_super"]:
            return True
        return any(self.power(g, b) for b in (3, 5, 7))

    @staticmethod
    def power(g, base):
        while g % base == 0:
            g //= base
        return g == 1

    def desc_block(self, nr):
        if not self.has["meta_bg"] or nr < le32(self.sb, 0x104):
            return self.sb_block + nr + 1
        g = nr * self.per_desc_block()
        skip = 1 if self.has_super(g) else 0
        if self.bs == 1024 and nr == 0 and self.first == 0:
            skip += 1
        return g * self.bpg + self.first + skip

    def per_desc_block(self):
        return self.bs // self.dsize

    def desc(self, g):
        if g not in self.descs:
            per = self.per_desc_block()
            raw = self.at(self.desc_block(g // per) * self.bs + g % per * self.dsize, self.dsize)
            wide = self.dsize >= 64
            hi = lambda o: le32(raw, o) << 32 if wide else 0  # noqa: E731
            d = {"raw": raw, "block_bitmap": le32(raw, 0) | hi(32), "inode_bitmap": le32(raw, 4) | hi(36), "table": le32(raw, 8) | hi(40),
                 "free": le16(raw, 12) | (le16(raw, 0x2C) << 16 if wide else 0), "flags": le16(raw, 18), "unused": le16(raw, 28)}
            if self.has["metadata_csum"]:
                ok = crc32c(crc32c(self.seed, p32(g)), raw[:30] + b"\0\0" + raw[32:]) & 0xFFFF == le16(raw, 30)
            elif self.has["gdt_csum"]:
                ok = crc16(crc16(crc16(0xFFFF, self.uuid), p32(g)), raw[:30] + (raw[32:] if self.has["64bit"] else b"")) == le16(raw, 30)
            else:
                ok = True
            if not ok:
                raise Refused(f"the checksum of group {g} is wrong")
            low, high = (g * self.bpg + self.first, (g + 1) * self.bpg + self.first) if not self.has["flex_bg"] else (self.first, self.blocks)
            size = (self.ipg * self.isize + self.bs - 1) // self.bs
            if not low <= d["table"] <= min(high, self.blocks) - size or d["table"] <= self.sb_block:
                raise Refused(f"the inode table of group {g} is outside of its place")
            self.descs[g] = d
        return self.descs[g]

    def check_groups(self):
        for g in range(self.groups) if self.groups <= 4096 else (0, 1, self.groups - 1):
            self.desc(g)

    def free(self):
        return sum(self.desc(g)["free"] for g in range(self.groups)) * self.cluster // self.bs if self.groups <= 4096 else None

    def usable(self):
        """The blocks that statfs gives: without those that the volume needs for itself, where the superblock has their number."""
        needs = le32(self.sb, 0x248)
        return self.blocks - needs * (self.cluster // self.bs) if needs else None

    # -- inodes --

    def place(self, ino):
        g, i = divmod(ino - 1, self.ipg)
        if g >= self.groups:
            raise Bad(f"inode {ino} is in a group that is not there")
        return self.desc(g)["table"] * self.bs + i * self.isize

    def inode(self, ino, special=False):
        if ino in self.cache:
            return self.cache[ino]
        first = 11 if self.rev == 0 else le32(self.sb, 84)
        if not 1 <= ino <= self.inodes or ino < first and ino != 2 and not special:
            raise Bad(f"inode {ino} is out of range")
        try:
            raw = self.raw_over.get(ino) or self.at(self.place(ino), self.isize)
        except Refused as e:
            raise Bad(str(e))
        i = Inode()
        i.ino, i.raw = ino, raw
        stored = le16(raw, 128) if self.isize > 128 else 0
        if self.isize > 128 and (128 + stored > self.isize or stored & 3):
            raise Bad(f"i_extra_isize of inode {ino} is wrong")
        i.stored_extra = stored
        i.extra = stored or (32 if self.isize > 128 else 0)
        i.gen = le32(raw, 100)
        if self.has["metadata_csum"]:
            i.seed = crc32c(crc32c(self.seed, p32(ino)), p32(i.gen))
            if self.creator == 0 and ino not in self.raw_over:
                self.check_inode(i, raw, stored)
        i.mode, i.links, i.flags = le16(raw, 0), le16(raw, 26), le32(raw, 32)
        i.type = TYPES.get(i.mode >> 12)
        i.uid = le16(raw, 2) | le16(raw, 120) << 16
        i.gid = le16(raw, 24) | le16(raw, 122) << 16
        i.size = le32(raw, 4)
        if i.type == "file" or self.has["largedir"]:
            i.size |= le32(raw, 108) << 32
        if i.size >> 63:
            raise Bad("a negative size")
        if i.type == "file" and i.flags & FL_EXTENTS and i.size > self.bs << 32:
            raise Bad("a size above what a map can have")
        i.count = le32(raw, 28)
        if self.has["huge_file"]:
            i.count |= le16(raw, 116) << 32
            if i.flags & FL_HUGE:
                i.count *= self.bs // 512
        i.acl = le32(raw, 104) | (le16(raw, 118) << 32 if self.has["64bit"] else 0)
        i.data = raw[40:100]
        fits = lambda o: 128 + i.extra >= o + 4  # noqa: E731
        when = lambda lo, ex: self.when(raw, lo, ex if self.isize > 128 and fits(ex) else None)  # noqa: E731
        i.ctime, i.mtime, i.atime = when(12, 132), when(16, 136), when(8, 140)
        i.btime = when(144, 148) if self.isize > 128 and fits(144) else None
        i.project = le32(raw, 156) if self.has["project"] and self.isize > 128 and fits(156) else 0
        if i.links == 0:
            raise Bad(f"inode {ino} has no link")
        self.cache[ino] = i
        return i

    def check_inode(self, i, raw, stored):
        wide = self.isize > 128 and stored >= 4
        text = raw[:124] + b"\0\0" + raw[126:130] + (b"\0\0" if wide else raw[130:132]) + raw[132:]
        got = crc32c(i.seed, text)
        want = le16(raw, 124) | (le16(raw, 130) << 16 if wide else 0)
        if got & (M32 if wide else 0xFFFF) != want:
            raise Bad(f"the checksum of inode {i.ino} is wrong")

    @staticmethod
    def when(raw, lo, extra):
        """(seconds, nanoseconds): 32 signed bits, and two more above them beside the nanoseconds."""
        sec = le32(raw, lo)
        sec -= sec >> 31 << 32
        more = le32(raw, extra) if extra else 0
        return sec + ((more & 3) << 32), more >> 2

    @staticmethod
    def device(i):
        old, new = le32(i.data, 0), le32(i.data, 4)
        if old:
            return [old >> 8 & 255, old & 255]
        return [new >> 8 & 0xFFF, new & 255 | new >> 12 & 0xFFF00]

    # -- maps: [(first block of the file, number, first block of the disk, unwritten)] in order --

    def map(self, i):
        if i.ino in self.maps:
            return self.maps[i.ino]
        if not hasattr(i, "map"):
            i.map = self.extents(i, i.data, None, (i.size + self.bs - 1) // self.bs) if i.flags & FL_EXTENTS else self.pointers(i)
        return i.map

    def extents(self, i, node, depth, limit):
        magic, entries, most, deep = struct.unpack_from("<4H", node, 0)
        room = (len(node) - 12) // 12
        if magic != 0xF30A or entries > most or most > room or deep > 5 or depth is not None and deep != depth:
            raise Bad("a wrong extent header")
        if len(node) > 60 and self.has["metadata_csum"]:
            tail = 12 + 12 * most
            if crc32c(i.seed, node[:tail]) != le32(node, tail):
                raise Bad("the checksum of an extent block is wrong")
        out, after = [], 0
        for n in range(entries):
            e = node[12 + 12 * n:24 + 12 * n]
            at = le32(e, 0)
            if deep:
                child = le32(e, 4) | le16(e, 8) << 32
                out += self.extents(i, self.block(child), deep - 1, limit)
                continue
            size, start = le16(e, 4), le32(e, 8) | le16(e, 6) << 32
            unwritten = size > 0x8000
            size -= 0x8000 if unwritten else 0
            if size == 0 or at < after or start + size > self.blocks or start <= self.first:
                raise Bad("a wrong extent")
            after = at + size
            out.append((at, size, start, unwritten))
        return out

    def pointers(self, i):
        per, out = self.bs // 4, []
        top = struct.unpack("<15I", i.data)

        def add(at, block):
            if not 0 < block < self.blocks:
                raise Bad(f"block {block} is outside the volume")
            if out and out[-1][0] + out[-1][1] == at and out[-1][2] + out[-1][1] == block:
                out[-1] = (out[-1][0], out[-1][1] + 1, out[-1][2], False)
            else:
                out.append((at, 1, block, False))

        def below(block, level, at):
            for n, b in enumerate(struct.unpack(f"<{per}I", self.block(block))):
                if b == 0:
                    continue
                if level == 1:
                    add(at + n, b)
                else:
                    below(b, level - 1, at + n * per ** (level - 1))
        for n in range(12):
            if top[n]:
                add(n, top[n])
        if top[12]:
            below(top[12], 1, 12)
        if top[13]:
            below(top[13], 2, 12 + per)
        if top[14]:
            below(top[14], 3, 12 + per + per * per)
        return out

    # -- data --

    def pieces(self, i, start, end):
        """(offset, length, offset on the disk or None for zeros) of the bytes from start to end."""
        pos = start
        for at, count, block, unwritten in self.map(i):
            lo, hi = max(at * self.bs, pos), min((at + count) * self.bs, end)
            if hi <= lo:
                continue
            if lo > pos:
                yield pos, lo - pos, None
            yield lo, hi - lo, None if unwritten else block * self.bs + lo - at * self.bs
            pos = hi
        if pos < end:
            yield pos, end - pos, None

    def raw_data(self, i, start, end):
        out = b"".join(bytes(n) if at is None else self.at(at, n) for _, n, at in self.pieces(i, start, end))
        return out

    def inline(self, i):
        """What an inode holds in itself: 60 bytes, and the value of system.data."""
        value = next((v for idx, name, v in self.attributes_inside(i) if idx == 7 and name == b"data"), b"")
        return i.data + value

    def reading(self, i):
        """A function (start, end) -> bytes for a file's content."""
        if i.flags & FL_INLINE:
            text = self.inline(i)[:i.size]
            text = text + bytes(i.size - len(text)) if i.size < READ_MOST else text
            return lambda a, b: text[a:b]
        crypt = self.crypt(i, "file") if i.flags & FL_ENCRYPT else None
        if crypt:
            crypt.key
        verity = Verity(self, i, crypt) if i.flags & FL_VERITY else None

        def read(a, b):
            raw = self.raw_data(i, a, b) if not crypt else self.decrypted(i, crypt, a, b)
            if verity:
                verity.check(a, b, raw)
            return raw
        return read

    def decrypted(self, i, crypt, a, b):
        unit = crypt.unit
        lo, hi = a // unit * unit, -(-b // unit) * unit
        out = b""
        for off, n, at in self.pieces(i, lo, hi):
            if at is None:
                out += bytes(n)
                continue
            for k in range(0, n, unit):
                out += crypt.data((off + k) // unit, self.at(at + k, unit))
        return out[a - lo:b - lo]

    def crypt(self, i, kind):
        raw = next((v for idx, name, v in self.all_attributes(i) if idx == 9 and name == b"c"), None)
        if raw is None:
            raise Bad("an encrypted object without a context")
        return Crypt(self, i.ino, raw, kind)

    def length(self, i):
        """The size that a reader gives a file."""
        return i.size

    def content(self, i, holes):
        """The digest of a file, as the listing has it: of the bytes outside `holes`, which are the listing's; other than zeros in those count too."""
        size = self.length(i)
        if not i.flags & FL_INLINE:
            for at, count, start, _ in self.map(i):
                if start + count > self.blocks:
                    raise Bad("data behind the end of the volume")
        read, h, pos, done = self.reading(i), hashlib.sha256(), 0, 0
        for off, n in [*(holes or ()), (size, 0)]:
            while pos < min(off, size):
                part = min(off - pos, size - pos, 1 << 20)
                done += part
                if done > READ_MOST:
                    return "long " + hashlib.sha256(repr([size, self.map(i)]).encode()).hexdigest()
                text = read(pos, pos + part)
                if len(text) != part:
                    raise Bad("the file ends before its size")
                h.update(text)
                pos += part
            pos = max(pos, off + n)
        for off, n in holes or ():
            for a, k, at in () if i.flags & FL_INLINE else self.pieces(i, off, min(off + n, size)):
                if (at is not None or i.flags & FL_ENCRYPT) and k < READ_MOST:
                    for x in range(a, a + k, 1 << 20):
                        text = read(x, min(x + (1 << 20), a + k))
                        if text.count(0) != len(text):
                            h.update(text)
        return h.hexdigest()

    # -- attributes: [(index, name, value)] --

    def attributes_inside(self, i):
        start = 128 + i.extra
        if not i.stored_extra or start + 4 > self.isize or le32(i.raw, start) != 0xEA020000:
            return []
        return self.entries(i, i.raw, start + 4, start + 4, self.isize)

    def attributes_block(self, i):
        if not i.acl:
            return []
        b = self.block(i.acl)
        if le32(b, 0) != 0xEA020000 or le32(b, 8) != 1:
            raise Bad("no attribute block")
        if self.has["metadata_csum"] and crc32c(crc32c(self.seed, struct.pack("<Q", i.acl)), b[:16] + bytes(4) + b[20:]) != le32(b, 16):
            raise Bad("the checksum of an attribute block is wrong")
        return self.entries(i, b, 32, 0, self.bs)

    def all_attributes(self, i):
        if not hasattr(i, "attributes"):
            inside = self.attributes_inside(i)
            i.attributes = inside + [x for x in self.attributes_block(i) if (x[0], x[1]) not in {(a, b) for a, b, _ in inside}]
        return i.attributes

    def entries(self, i, buf, at, base, end):
        out = []
        while at + 4 <= end and le32(buf, at):
            if at + 16 > end:
                raise Bad("an attribute entry behind the end")
            nlen, idx, off, inum, size, hashed = buf[at], buf[at + 1], le16(buf, at + 2), le32(buf, at + 4), le32(buf, at + 8), le32(buf, at + 12)
            name = buf[at + 16:at + 16 + nlen]
            if at + 16 + nlen > end or b"\0" in name:
                raise Bad("an attribute's name behind the end")
            if inum:
                value = self.big_value(i, inum, size, hashed, name)
            else:
                if size and (base + off + size > end or base + off < at):
                    raise Bad("an attribute's value behind the end")
                value = buf[base + off:base + off + size]
            out.append((idx, name, value))
            at += 16 + nlen + 3 & ~3
        return out

    def big_value(self, i, inum, size, hashed, name):
        """The value that has an inode of its own, with its two hashes."""
        v = self.inode(inum, True)
        if not v.flags & FL_EA_INODE or v.size != size or size == 0:
            raise Bad("the inode of a value is wrong")
        value = self.raw_data(v, 0, size)
        lustre = le32(v.raw, 16) == i.ino and v.gen == i.gen               # written before the hashes were there
        if not lustre:
            digest = crc32c(self.seed, value)
            if digest != le32(v.raw, 8):
                raise Bad("the hash of a value is wrong")
            if hashed not in (self.entry_hash(name, (digest,), True), self.entry_hash(name, (digest,), False)):
                raise Bad("the hash of a value's entry is wrong")
        return value

    @staticmethod
    def entry_hash(name, words, signed):
        h = 0
        for b in name:
            h = h << 5 & M32 ^ h >> 27 ^ (b - 256 if signed and b > 127 else b) & M32
        for w in words:
            h = h << 16 & M32 ^ h >> 16 ^ w
        return h

    @staticmethod
    def acl(value):
        """An access list in the form that programs get: 8 bytes for every entry."""
        if len(value) < 4 or le32(value, 0) != 1:
            raise Bad("an access list of a version that is not known")
        out, at = [], 4
        while at < len(value):
            if at + 4 > len(value):
                raise Bad("an access list that ends in an entry")
            tag, perm = le16(value, at), le16(value, at + 2)
            if tag in (2, 8):
                if at + 8 > len(value):
                    raise Bad("an access list that ends in an entry")
                out.append((tag, perm, le32(value, at + 4)))
                at += 8
            elif tag in (1, 4, 16, 32):
                out.append((tag, perm, M32))
                at += 4
            else:
                raise Bad("an access list with an entry that is not known")
        return struct.pack("<I", 2) + b"".join(struct.pack("<HHI", *e) for e in out) if out else None

    def attributes(self, i):
        """({name: value}, {operation: error}) as a program sees them"""
        out, errors = {}, {}
        for idx, name, value in self.all_attributes(i):
            if idx in HIDDEN or idx == 7 and name == b"data" and i.flags & FL_INLINE:
                continue
            if idx not in PREFIX:
                continue
            text = PREFIX[idx] + name.decode("utf-8", "replace")
            if idx in (2, 3):
                try:
                    value = self.acl(value)
                except Bad as e:
                    errors[f"getxattr:{text}"] = str(e)
                    out[text] = None
                    continue
                if value is None:
                    continue
            out[text] = {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}
        return out or None, errors

    # -- links --

    def fast(self, i):
        if i.flags & FL_INLINE:
            return False
        if self.has["ea_inode"]:
            return 0 < i.size < 60
        return i.count - (self.cluster // 512 if i.acl else 0) == 0

    def target(self, i):
        crypt = self.crypt(i, "names") if i.flags & FL_ENCRYPT else None
        if i.size == 0:
            raise Bad("a link without a target")
        if i.flags & FL_INLINE:
            text = self.inline(i)[:i.size]
        elif self.fast(i):
            if i.size >= 60:
                raise Bad("a short link that is too long")
            text = i.data[:i.size]
        else:
            if i.size > self.bs:
                raise Bad("a link's target above one block")
            text = self.raw_data(i, 0, i.size)
        if crypt:
            n = le16(text, 0)
            if n == 0 or n + 2 > len(text):
                raise Bad("a link's encrypted target is too long")
            raw = text[2:2 + n]
            return crypt.name(raw) if crypt.master else shown_locked(raw)
        return text.split(b"\0")[0]

    # -- folders: [(name as stored, inode, type or None, (hash, minor) as stored or None, block)] --

    def listed(self, i):
        if i.ino in self.folders:
            return self.folders[i.ino]
        if not hasattr(i, "names"):
            i.names = self.names(i)
        return i.names

    def names(self, i):
        if i.flags & FL_INLINE:
            value = self.inline(i)[60:]
            return [*self.in_block(i, i.data[4:], 0, False), *(self.in_block(i, value, 0, False) if len(value) >= 12 else [])]
        try:
            nodes = set(self.index(i) or ())
        except Bad as e:
            nodes = self.without_index(i, e)
        out = []
        for n in range(i.size // self.bs):
            piece = next(iter(self.pieces(i, n * self.bs, (n + 1) * self.bs)))
            if piece[2] is None and not self.unwritten_at(i, n):
                continue                                               # a hole
            b = self.at(self.where(i, n), self.bs)
            if n in nodes and n:
                continue                                               # an index block looks like one unused entry
            out += self.in_block(i, b, n, self.has["metadata_csum"] and not (n == 0 and i.flags & FL_INDEX))
        return out

    def without_index(self, i, why):
        """The blocks of an index that is damaged: the names are in the other blocks, and those are whole."""
        out = set()
        for n in range(1, i.size // self.bs):
            try:
                b = self.at(self.where(i, n), 8)
            except Bad:
                continue
            if le32(b, 0) == 0 and le16(b, 4) in (self.bs, 0, 65535) and b[6] == 0:
                out.add(n)
        return out

    def unwritten_at(self, i, n):
        return any(at <= n < at + count for at, count, _, _ in self.map(i))

    def where(self, i, n):
        """The place of block n of a folder: a folder has no unwritten blocks, whatever its extents say."""
        for at, count, block, _ in self.map(i):
            if at <= n < at + count:
                return (block + n - at) * self.bs
        raise Bad("a hole in a folder's index")

    def hashed_names(self, i):
        return bool(i.flags & FL_ENCRYPT and i.flags & FL_CASEFOLD)

    def in_block(self, i, b, n, tail):
        """The entries of one block. tail: its last 12 bytes are the checksum."""
        size, at, out = len(b), 0, []
        if tail:
            t = b[size - 12:]
            if le32(t, 0) or le16(t, 4) != 12 or t[6] or t[7] != 0xDE:
                raise Bad("a folder's block has no room for its checksum")
            if crc32c(i.seed, b[:size - 12]) != le32(t, 8):
                raise Bad("the checksum of a folder's block is wrong")
        while at < size:
            if at + 8 > size:
                raise Bad("a name's entry behind the end of the block")
            ino, step, nlen = le32(b, at), le16(b, at + 4), b[at + 6]
            kind = b[at + 7] if self.has["filetype"] else None
            if step in (0, 65535):
                step = self.bs
            elif self.bs == 65536:
                step = step & 65532 | (step & 3) << 16
            if step < 8 + 3 + nlen & ~3 or step & 3 or at + step > size:
                raise Bad("a wrong record length in a folder")
            if ino > self.inodes:
                raise Bad(f"a name's inode {ino} is out of range")
            if ino:
                name = b[at + 8:at + 8 + nlen]
                own = None
                if self.hashed_names(i) and name not in (b".", b".."):
                    k = at + 8 + (nlen + 3 & ~3)
                    own = le32(b, k), le32(b, k + 4)
                if not (nlen == 1 and name[0:1] == b"." or nlen == 2 and name == b".."):
                    if b"/" in name and not i.flags & FL_ENCRYPT:
                        raise Bad("a name with a slash in it")
                    out.append((name, ino, kind, own, n))
            at += step
        return out

    # -- the index --

    def index(self, i, name=None, hashes=None):
        """{block: its entries} of a folder's index, or None: the folder has none, or one that a reader has to leave alone."""
        if not i.flags & FL_INDEX or not self.has["dir_index"] or i.flags & FL_INLINE:
            return None
        root = self.at(self.where(i, 0), self.bs)
        info = 24
        version, length, levels = root[info + 4], root[info + 5], root[info + 6]
        if version > 6 or version == 6 and not self.hashed_names(i) or le32(root, info) or levels > (3 if self.has["largedir"] else 2) or length != 8:
            return None
        out = {}
        self.node(i, 0, root, info + length, levels, out)
        return out

    def node(self, i, n, b, at, levels, out):
        """The entries [(hash, block)] of an index block at `at`, and of those below it."""
        limit, count = le16(b, at), le16(b, at + 2)
        head = at + 8 if n and self.hashed_names(i) else at                # those folders keep 8 bytes more free
        room = (self.bs - head - (8 if self.has["metadata_csum"] else 0)) // 8
        if limit != room or not 1 <= count <= limit:
            raise Bad("a wrong index block")
        if self.has["metadata_csum"]:
            end = at + limit * 8
            if crc32c(i.seed, b[:at + count * 8] + b[end:end + 4] + bytes(4)) != le32(b, end + 4):
                raise Bad("the checksum of an index block is wrong")
        found = [(0 if k == 0 else le32(b, at + 8 * k), le32(b, at + 8 * k + 4) & 0x0FFFFFFF) for k in range(count)]
        if n in out:
            raise Bad("an index that goes round")
        out[n] = found
        for _, child in found if levels else ():
            c = self.at(self.where(i, child), self.bs)
            self.node(i, child, c, 8, levels - 1, out)
        for _, child in () if levels else found:
            if child >= i.size // self.bs:
                raise Bad("an index entry behind the end of the folder")

    def hash_of(self, i, name, version=None):
        """The hash by which the index of this folder has a name (as it is stored)."""
        if version is None:
            version = self.hash_version
        if version <= 2 and not self.signed:
            version += 3
        if i.flags & FL_CASEFOLD:
            folded = fold(name) if not i.flags & FL_ENCRYPT else None
            name = name if folded is None else folded
        return dirhash(name, version, self.hash_seed)

    def equal(self, i, one, other):
        """Whether two names are the same in this folder."""
        if one == other:
            return True
        if i.flags & FL_CASEFOLD and not i.flags & FL_ENCRYPT:
            a, b = fold(one), fold(other)
            return a is not None and a == b
        return False

    def find(self, i, entry):
        """The entry that opens under a listed name: by the index where the folder has one, else name by name."""
        name, names = entry[0], self.listed(i)
        try:
            tree = self.kept(("tree", i.ino), lambda: self.index(i)) if i.ino not in self.folders else None
        except Bad:
            tree = None
        same = lambda e: self.equal(i, e[0], name)  # noqa: E731
        if tree:
            root = self.at(self.where(i, 0), self.bs)
            version = root[28]
            h = entry[3][0] if self.hashed_names(i) else self.hash_of(i, name, version)[0]
            for block in self.leaves(tree, 0, h, root[30]):
                got = next((e for e in self.by_block(i, names)[1].get(block, ()) if same(e)), None)
                if got:
                    return got
            if TRUST_INDEX:
                return None
        return next((e for e in names if same(e)), None)

    def kept(self, key, make):
        """What make() gives, made once for the folder that is read."""
        if key not in self.made:
            self.made[key] = make()
        return self.made[key]

    def by_block(self, i, names):
        def make():
            out = {}
            for e in names:
                out.setdefault(e[4], []).append(e)
            return names, out
        return self.kept(("names", i.ino, id(names)), make)

    def leaves(self, tree, n, h, levels):
        """The leaf blocks that can have the hash h: the last whose start is not above it, and those after it that go on with the same hash."""
        flat = self.kept(("flat", id(tree), n, levels), lambda: self.flat(tree, n, levels))
        k = max(j for j, (start, _) in enumerate(flat) if j == 0 or start & ~1 <= h)
        while k > 0 and flat[k][0] & 1 and flat[k][0] & ~1 == h:
            k -= 1
        yield flat[k][1]
        while k + 1 < len(flat) and flat[k + 1][0] & 1 and flat[k + 1][0] & ~1 == h:
            k += 1
            yield flat[k][1]

    def flat(self, tree, n, levels):
        if not levels:
            return tree[n]
        out = []
        for start, child in tree[n]:
            part = self.flat(tree, child, levels - 1)
            out += [(start, part[0][1]), *part[1:]]
        return out

    def shown(self, i, entry, crypt):
        """A name as a program sees it."""
        name = entry[0]
        if not crypt:
            return name
        if crypt.master:
            return crypt.name(name)
        if entry[3]:
            return shown_locked(name, entry[3])
        by_hash = self.has["dir_index"] and (i.flags & (FL_INDEX | FL_INLINE) or i.size == self.bs)
        return shown_locked(name, self.hash_of(i, name) if by_hash else (0, 0))

    # -- the listing --

    def lines(self, targets=None, holes=None, budget=250000):
        """[first line, one line for each object]. targets: paths; only they, what is below them and the way to them are read. holes: {path: the
        listing's holes}."""
        text = lambda b: b.decode("utf-8", "replace")  # noqa: E731
        first = {"volume": {"format": "ext4", "label": text(self.label()) if self.label() else None, "uuid": self.uuid_text(), "ext4:statfs_bsize": self.bs,
                            **({"ext4:statfs_blocks": self.usable()} if self.usable() else {}), **({"ext4:statfs_bfree": self.free()} if self.groups <= 4096 else {}), "ext4:statfs_files": self.inodes}}
        first["volume"].update(stored("label", self.label()))
        out, holes, self.left = [first], holes or {}, budget
        wanted = None if targets is None else [t.rstrip("/") or "/" for t in targets]

        def goes(path):
            return wanted is None or any(t == "/" or path == "/" or path == t or path.startswith(t + "/") or t.startswith(path + "/") for t in wanted)

        def walk(path, ino, kind, above, name=b""):
            self.left -= 1
            if self.left < 0:
                raise RecursionError("the listing does not end")
            line = {"path": path, **stored("name", name), "errors": None}
            out.append(line)
            try:
                i = self.inode(ino)
                line.update(self.stat(i, kind))
            except Bad as e:
                line["errors"] = {"lstat": str(e) or "EIO"}
                return
            errors = {}
            if i.type == "dir" and ino in above:
                line["errors"] = {"readdir": "ELOOP"}
                return
            try:
                self.fill(line, i, errors, holes.get(path))
            except NoKey as e:
                errors["open"] = str(e)
            except Bad as e:
                errors[e.op or {"dir": "readdir", "symlink": "readlink"}.get(i.type, "read")] = str(e)
            if i.type == "dir":
                try:
                    crypt = self.crypt(i, "names") if i.flags & FL_ENCRYPT else None
                    names = self.listed(i)
                except Bad as e:
                    errors["readdir"] = str(e)
                    names = []
                for entry in names:
                    try:
                        name = self.shown(i, entry, crypt)
                    except Bad as e:
                        errors["readdir"] = str(e)
                        continue
                    here = ("" if path == "/" else path) + "/" + text(name)
                    if not goes(here):
                        continue
                    try:
                        found = self.find(i, entry)
                    except Bad:
                        found = None
                    if found is None:
                        out.append({"path": here, **stored("name", name), "errors": {"lstat": "ENOENT"}})
                        continue
                    walk(here, found[1], found[2], (*above, ino), name)
            line["errors"] = errors or None
        walk("/", 2, None, ())
        return out

    def uuid_text(self):
        h = self.uuid.hex()
        return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"

    def kind(self, i, listed):
        """The type of an object: that of its inode."""
        return i.type

    def stat(self, i, listed):
        t = self.kind(i, listed)
        if t is None:
            raise Bad(f"inode {i.ino} has no type that is known")
        return {"type": t, "size": self.length(i) if t == "file" else i.size, "mode_octal": "0" + format(i.mode, "o"), "owner": {"uid": i.uid, "gid": i.gid}, "nlink": i.links, "object": i.ino,
                "mtime": iso(i.mtime), "atime": iso(i.atime), "ctime": iso(i.ctime), "btime": iso(i.btime) if i.btime else None, "ext4:blocks": i.count or (i.size + 511 >> 9 if i.flags & FL_INLINE and t == "file" else 0),
                "ext4:projid": i.project if t in ("file", "dir") else None, "ext4:generation": i.gen if t in ("file", "dir") else None,
                "ext4:rdev": self.device(i) if t in ("chardev", "blockdev") else None}

    def fill(self, line, i, errors, holes):
        """The content, the target and the attributes."""
        try:
            line["xattrs"], failed = self.attributes(i)
            errors.update(failed)
        except Bad as e:
            errors["listxattr"] = str(e)
            line["xattrs"] = None
        t = line["type"]
        if t == "symlink":
            target = self.target(i)
            line["target"] = target.decode("utf-8", "replace")
            crypt = self.crypt(i, "names") if i.flags & FL_ENCRYPT else None
            if crypt and crypt.master:
                line["size"] = len(target)                             # the inode's size is that of the encrypted form
            line.update(stored("target", target))
        if t == "file":
            if not i.flags & FL_INLINE:
                self.map(i)
            line["content"] = {"sha256": self.content(i, holes)}
        if t in ("file", "dir") and not i.flags & FL_INLINE:
            line["ext4:fiemap"] = self.fiemap(i)

    def fiemap(self, i):
        joined = []
        for a, n, p, u in self.map(i):
            if joined and i.flags & FL_EXTENTS and joined[-1][3] == u and joined[-1][0] + joined[-1][1] == a and joined[-1][2] + joined[-1][1] == p:
                joined[-1] = (joined[-1][0], joined[-1][1] + n, joined[-1][2], u)
            else:
                joined.append((a, n, p, u))
        out = [{"logical": a * self.bs, "physical": p * self.bs, "length": n * self.bs, "flags": (["unwritten"] if u else []) + ([] if i.flags & FL_EXTENTS else ["merged"])} for a, n, p, u in joined]
        if out:
            out[-1]["flags"].insert(0, "last")
        return out

    # -- the journal --

    def load_journal(self, replay):
        self.fc = None
        number = le32(self.sb, 0xE0)
        if self.other:
            s = self.other.at(1024, 1024)
            bs = 1024 << le32(s, 24)
            start = (1024 // bs + 1) * bs
            if le16(s, 56) != 0xEF53 or not le32(s, 96) & 8 or s[104:120] != self.sb[0xD0:0xE0]:
                raise Refused("the journal's device is not the volume's")
            self.log_block = lambda n: self.other.at(n * bs if n else start, bs)  # noqa: E731
            count = le32(s, 4)
        elif number:
            try:
                j = self.journal_inode(number)
                places = self.map(j)
            except Bad as e:
                raise Refused(f"the journal's inode: {e}")
            count = j.size // self.bs

            def one(n):
                for at, size, block, unwritten in places:
                    if at <= n < at + size:
                        return self.disk.at((block + n - at) * self.bs, self.bs)
                raise Bad("a hole in the journal")
            self.log_block = one
        elif le32(self.sb, 0xE4):
            if self.has["recover"]:
                raise Refused("the journal is on another device")
            return
        else:
            raise Refused("no journal")
        try:
            log = Log(self, self.log_block, count)
            if replay and self.has["recover"]:
                self.over = log.replay()
                self.fc = log.fast
        except Bad as e:
            raise Refused(f"the journal: {e}")

    def journal_inode(self, number):
        return self.inode(number, True)

    # -- fast commits: what they change is kept beside the disk --

    def fast_commits(self):
        if not getattr(self, "fc", None):
            return
        try:
            FastCommit(self, self.fc)
        except Bad as e:
            raise Refused(f"the fast commits: {e}")


class Log:
    """The jbd2 log. The first block of its own is its superblock; positions are block numbers of the log."""
    def __init__(self, vol, block, count):
        self.vol, self.block, self.fast = vol, block, None
        s = self.sb = block(0)
        if be32(s, 0) != 0xC03B3998 or be32(s, 4) not in (3, 4):
            raise Bad("no journal superblock")
        self.v2 = be32(s, 4) == 4
        self.bs, self.maxlen, self.first = be32(s, 12), be32(s, 16), be32(s, 20)
        self.sequence, self.start = be32(s, 24), be32(s, 28)
        self.compat, self.incompat, self.ro = (be32(s, 36), be32(s, 40), be32(s, 44)) if self.v2 else (0, 0, 0)
        if self.incompat & ~0x3F or self.ro:
            raise Bad("a feature of the journal that is not known")
        if self.bs != vol.bs or self.maxlen > count or self.first == 0:
            raise Bad("wrong sizes in the journal")
        self.v3, self.csum2, self.wide, self.asynchronous = bool(self.incompat & 16), bool(self.incompat & 8), bool(self.incompat & 2), bool(self.incompat & 4)
        self.sums = self.v3 or self.csum2
        self.uuid = s[48:64]
        self.seed = crc32c(M32, self.uuid) if self.sums else 0
        if self.sums and (s[80] != 4 or crc32c(M32, s[:252] + bytes(4) + s[256:1024]) != be32(s, 252)):
            raise Bad("the checksum of the journal's superblock is wrong")
        self.last = self.maxlen
        self.area = None
        if self.incompat & 32:
            size = be32(s, 84) or 256
            self.last = self.maxlen - size
            self.area = range(self.last + 1, self.maxlen)

    def next(self, at, n=1):
        at += n
        while at >= self.last:
            at -= self.last - self.first
        return at

    def tag_size(self):
        if self.v3:
            return 16
        return 8 + (4 if self.wide else 0) + (2 if self.csum2 else 0)

    def tags(self, b):
        """[(block of the volume, flags, checksum)] of a descriptor block"""
        out, at, end, size = [], 12, self.bs - (4 if self.sums else 0), self.tag_size()
        while at + size <= end:
            flags = be32(b, at + 4) if self.v3 else be16(b, at + 6)
            to = be32(b, at) | (be32(b, at + 8) << 32 if self.wide else 0)
            out.append((to, flags, be32(b, at + 12) if self.v3 else be16(b, at + 4)))
            at += size + (0 if flags & 2 else 16)
            if flags & 8:
                break
        return out

    def tail_ok(self, b):
        return not self.sums or crc32c(self.seed, b[:self.bs - 4] + bytes(4)) == be32(b, self.bs - 4)

    def commit_ok(self, b):
        return not self.sums or crc32c(self.seed, b[:16] + bytes(4) + b[20:]) == be32(b, 16) or crc32c(self.seed, b[:16] + bytes(4) + b[20:60] + bytes(self.bs - 60)) == be32(b, 16)

    def replay(self):
        if self.start == 0:
            return {}
        end = self.scan()
        over = {}
        self.write(self.revokes(end), end, over)
        self.fast = (self, self.area, end) if self.area is not None else None
        return over

    def walk(self, end=None):
        """(position, block, its kind, its transaction) of the log's own blocks, up to the first that is none."""
        at, number, seen = self.start, self.sequence, 0
        while seen <= self.maxlen and number != end:
            b = self.block(at)
            if be32(b, 0) != 0xC03B3998 or be32(b, 8) != number:
                return
            kind = be32(b, 4)
            yield at, b, kind, number
            skip = 1
            if kind == 1:
                skip += len(self.tags(b))
            elif kind == 2:
                number = number + 1 & M32
            elif kind != 5:
                return
            at = self.next(at, skip)
            seen += skip

    def scan(self):
        """The first transaction that is not to be applied."""
        doubt, latest, total, end = False, 0, M32, self.sequence
        for at, b, kind, number in self.walk():
            if kind == 1:
                if not self.tail_ok(b):
                    doubt = True
                if self.compat & 1:
                    total = crc32_be(total, b)
                    for n in range(len(self.tags(b))):
                        total = crc32_be(total, self.block(self.next(at, n + 1)))
            elif kind == 5:
                if not self.tail_ok(b):
                    doubt = True
            elif kind == 2:
                time = be64(b, 48)
                if doubt:
                    if time >= latest:
                        raise Bad(f"a wrong checksum in transaction {number}")
                    return number
                if self.compat & 1:
                    found = be32(b, 16)
                    ok = found == total and b[12] == 1 and b[13] == 4 or b[12] == 0 and b[13] == 0 and found == 0
                    total = M32
                else:
                    ok = self.commit_ok(b)
                if not ok:
                    if time < latest or self.asynchronous:
                        return number
                    raise Bad(f"the commit of transaction {number} is wrong")
                latest = time
                end = number + 1 & M32
        return end

    def revokes(self, end):
        """{block of the volume: the latest transaction that revokes it}"""
        out = {}
        for _, b, kind, number in self.walk(end):
            if kind == 5:
                size, used = 8 if self.wide else 4, be32(b, 12)
                if used > self.bs - (4 if self.sums else 0):
                    raise Bad("a revoke block with too many bytes")
                for k in range(16, used - size + 1, size):
                    to = int.from_bytes(b[k:k + size], "big")
                    if to not in out or later(number, out[to]):
                        out[to] = number
        return out

    def write(self, revoked, end, over):
        bad = False
        for at, b, kind, number in self.walk(end):
            if kind != 1:
                continue
            for n, (to, flags, total) in enumerate(self.tags(b)):
                data = self.block(self.next(at, n + 1))
                if to in revoked and not later(number, revoked[to]):
                    continue
                if self.sums:
                    got = crc32c(crc32c(self.seed, struct.pack(">I", number)), data)
                    if got != total if self.v3 else got & 0xFFFF != total:
                        bad = True
                        continue
                if flags & 1:
                    data = struct.pack(">I", 0xC03B3998) + data[4:]
                if to * self.bs >= self.vol.disk.size:                  # the log may make the volume larger
                    raise Bad("a block of the log goes behind the end of the volume")
                over[to] = data
        if bad:
            raise Bad("a wrong checksum of a block in the log")


def stored(field, raw):
    """{<field>_raw: the bytes in hex} of a text that is not UTF-8."""
    try:
        (raw or b"").decode("utf-8")
        return {}
    except UnicodeDecodeError:
        return {field + "_raw": raw.hex()}


def later(one, other):
    """Whether transaction `one` comes after `other`: the numbers go round."""
    return 0 < (one - other & M32) < 0x80000000


class FastCommit:
    """The fast commit area after the log: tags of what changed in inodes, names and extents."""
    def __init__(self, vol, fast):
        self.vol = vol
        self.log, self.area, self.tid = fast
        for tag, value in self.valid():
            self.apply(tag, value)

    def tags(self, b):
        """(number, value, position) of the tags of a block"""
        at = 0
        while at + 4 <= len(b):
            tag, size = le16(b, at), le16(b, at + 2)
            if at + 4 + size > len(b):
                tag, size = 0, len(b)                                  # no tag that is known
            yield tag, b[at + 4:at + 4 + size], at
            at += 4 + size

    def valid(self):
        """The tags up to the last tail that is right."""
        out, waiting, total, good = [], [], 0, False
        for n in self.area:
            b = self.log.block(n)
            if n == self.area[0] and le16(b, 0) != 9:
                return []
            for tag, value, at in self.tags(b):
                if tag == 9:
                    if le32(value, 0):
                        raise Bad("a fast commit with a feature that is not known")
                    if le32(value, 4) != self.tid:
                        return out
                if tag == 8:
                    total = crc32c(total, b[at:at + 4] + value[:4])
                    if le32(value, 0) != self.tid or le32(value, 4) != total:
                        if good:
                            return out
                        raise Bad("a fast commit without a tail that is right")
                    out += waiting
                    waiting, total, good = [], 0, True
                    continue
                if tag not in range(1, 10):
                    if good:
                        return out
                    raise Bad(f"a fast commit's tag {tag} is not known")
                total = crc32c(total, b[at:at + 4] + value)
                waiting.append((tag, value))
        return out

    def apply(self, tag, value):
        if tag == 6:
            self.inode(le32(value, 0), value[4:])
        elif tag == 1:
            self.add_range(value)
        elif tag == 2:
            self.del_range(value)
        elif tag in (3, 4, 5):
            self.name(tag, le32(value, 0), le32(value, 4), value[8:])

    def fresh(self, ino):
        self.vol.cache.pop(ino, None)

    def inode(self, ino, new):
        vol = self.vol
        old = vol.raw_over.get(ino) or vol.at(vol.place(ino), vol.isize)
        raw = old[:0] + new[:40] + self.body(ino, old, new) + new[100:] + old[len(new):]
        if ino not in vol.maps and le32(new, 32) & FL_EXTENTS:
            vol.maps[ino] = self.map_before(ino, old)
        vol.raw_over[ino] = raw
        self.fresh(ino)

    def body(self, ino, old, new):
        """The 60 bytes of the block map: the log's only where they are the content itself; what maps blocks comes with tags of its own."""
        return old[40:100] if le32(new, 32) & FL_EXTENTS else new[40:100]

    def map_before(self, ino, old):
        """The map that the tags change: that of the inode on the disk, when it is in use as it is and has extents."""
        vol, i = self.vol, Inode()
        i.ino, i.data, i.size, i.flags = ino, old[40:100], 0, le32(old, 32)
        if not i.flags & FL_EXTENTS or not le16(old, 26):
            return []
        i.seed = crc32c(crc32c(vol.seed, p32(ino)), old[100:104])
        return vol.extents(i, i.data, None, 0)

    def map(self, ino):
        vol = self.vol
        if ino not in vol.maps:
            i = vol.inode(ino, True)
            vol.maps[ino] = list(vol.extents(i, i.data, None, 0) if i.flags & FL_EXTENTS else vol.pointers(i))
        return vol.maps[ino]

    def unlinked(self, ino):
        """One name of an inode less; with its last name its blocks go too."""
        raw = self.vol.raw_over.get(ino) or self.vol.at(self.vol.place(ino), self.vol.isize)
        links = max(0, le16(raw, 26) - 1)
        if raw[1] >> 4 == 4 or not links:
            links, self.vol.maps[ino] = 0, []
        self.vol.raw_over[ino] = raw[:26] + struct.pack("<H", links) + raw[28:]
        self.fresh(ino)

    def cut(self, ino, at, size):
        """The map without the blocks from `at` on."""
        out = []
        for a, n, p, u in self.map(ino):
            if a < at:
                out.append((a, min(n, at - a), p, u))
            if a + n > at + size:
                k = max(0, at + size - a)
                out.append((a + k, n - k, p + k, u))
        self.vol.maps[ino] = out

    def add_range(self, value):
        ino, at, size, start = le32(value, 0), le32(value, 4), le16(value, 8), le32(value, 12) | le16(value, 10) << 32
        unwritten = size > 0x8000
        size -= 0x8000 if unwritten else 0
        self.cut(ino, at, size)
        self.vol.maps[ino] = sorted([*self.vol.maps[ino], (at, size, start, unwritten)])

    def del_range(self, value):
        self.cut(le32(value, 0), le32(value, 4), le32(value, 8))

    def name(self, tag, folder, ino, name):
        vol = self.vol
        i = vol.inode(folder, True)
        if i.flags & FL_ENCRYPT:
            raise Bad("a plain name for an encrypted folder")
        names = list(vol.listed(i))
        there = next((e for e in names if vol.equal(i, e[0], name)), None)
        if tag == 5:
            if there and there[1] == ino:
                names.remove(there)
                self.unlinked(ino)
        elif not there:
            names.append((name, ino, None, None, 0))
        elif there[1] != ino:
            names[names.index(there)] = (there[0], ino, None, None, there[4])
        vol.folders[folder] = names
        if tag == 3 and ino in vol.raw_over and vol.raw_over[ino][1] >> 4 == 4 and ino not in vol.folders:
            vol.folders[ino] = []


class Verity:
    """fs-verity: a tree of hashes and a descriptor behind the content, at the next multiple of 64 KiB."""
    HASHES = {1: ("sha256", 32, 64), 2: ("sha512", 64, 128)}

    def __init__(self, vol, i, crypt):
        self.vol, self.i, self.crypt, self.known = vol, i, crypt, {}
        self.meta = i.size + 65535 & ~65535
        d = self.descriptor()
        version, alg, log, salt, _, data = struct.unpack_from("<BBBBIQ", d, 0)
        if version != 1 or alg not in self.HASHES or data != i.size or salt > 32 or not 10 <= log <= 16:
            raise Bad("a verity descriptor that is not known")
        self.alg, self.digest, pad = self.HASHES[alg]
        self.root, self.size = d[16:16 + self.digest], 1 << log
        text = d[80:80 + salt]
        self.salt = text + bytes(-len(text) % pad)
        self.per = self.size // self.digest
        count, levels = (i.size + self.size - 1) // self.size, []
        while count > 1:
            count = (count + self.per - 1) // self.per
            levels.append(count)
        if len(levels) > 8:
            raise Bad("a verity tree that is too deep")
        self.starts, at = {}, 0
        for level in reversed(range(len(levels))):                     # the root's block comes first
            self.starts[level] = at
            at += levels[level]
        self.levels = len(levels)

    def stored(self, start, end):
        """Bytes behind the content; they are encrypted where the file is."""
        if self.crypt:
            return self.vol.decrypted(self.i, self.crypt, start, end)
        return self.vol.raw_data(self.i, start, end)

    def descriptor(self):
        vol, places = self.vol, self.vol.map(self.i)
        if not places or not self.i.flags & FL_EXTENTS:
            raise Bad("a verity file without a descriptor")
        end = (places[-1][0] + places[-1][1]) * vol.bs
        size = le32(self.stored(end - 4, end), 0)
        at = (end - 4 - size) // vol.bs * vol.bs
        if size < 256 or size > 16384 or at < self.meta:
            raise Bad("a verity descriptor with a wrong size")
        return self.stored(at, at + size)

    def hash(self, data):
        return hashlib.new(self.alg, self.salt + data).digest()

    def wanted(self, level, n):
        """The right hash of block n of the content (level 0) or of a level of the tree."""
        if level == self.levels:
            return self.root
        key = level, n // self.per
        if key not in self.known:
            at = self.meta + (self.starts[level] + n // self.per) * self.size
            b = self.stored(at, at + self.size)
            if self.hash(b) != self.wanted(level + 1, n // self.per):
                raise Bad("the verity tree does not fit")
            self.known[key] = b
        return self.known[key][n % self.per * self.digest:][:self.digest]

    def check(self, a, b, raw):
        for at in range(a // self.size * self.size, b, self.size):
            block = raw[at - a:at - a + self.size] if a <= at else None
            if block is None or len(block) < self.size and at + len(block) < self.i.size:
                block = (self.vol.raw_data(self.i, at, min(at + self.size, self.i.size)) if not self.crypt else self.vol.decrypted(self.i, self.crypt, at, min(at + self.size, self.i.size)))
            block = block[:max(0, self.i.size - at)]
            if self.hash(block + bytes(self.size - len(block))) != self.wanted(0, at // self.size):
                raise Bad("the content does not fit its verity tree")


def iso(t):
    sec, nsec = t[0] + t[1] // 10 ** 9, t[1] % 10 ** 9                   # 30 bits can hold more than a second
    import datetime
    return (datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=sec)).strftime("%Y-%m-%dT%H:%M:%S").rjust(19, "0") + f".{nsec:09d}Z"


def main():
    import json
    v = Volume(sys.argv[1])
    for line in v.lines(sys.argv[2:] or None):
        print(json.dumps(line, ensure_ascii=False))


if __name__ == "__main__":
    main()
