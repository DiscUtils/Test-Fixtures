# The cache holds newer bytes of the origin's blocks 0 and 1; the entry of origin block 0 now names block 1, too.
def u(b, o, n=8): return int.from_bytes(b[o:o+n], "little")
def meta(name):
    d = lv(name); s = d.read(0, 4096)
    assert u(s, 32) == 0o6142003, "no dm-cache superblock"
    assert ld.block_csum(s, "cache_super") == u(s, 0, 4), "sb checksum"
    return d, s
def block(d, n, kind):
    b = d.read(n * 4096, 4096)
    assert ld.block_csum(b, kind) == u(b, 0, 4), "%s block %d checksum" % (kind, n)
    return b
def first_array(d, root):
    while True:
        b = block(d, root, "btree")
        v = u(b, 32 + 8 * u(b, 20, 4))
        if u(b, 4, 4) & 2:
            n = v; break
        root = v
    a = block(d, n, "array")
    assert u(a, 16) == n and u(a, 4, 4) == (4096 - 24) // u(a, 12, 4) and u(a, 8, 4) <= u(a, 4, 4), "array header"
    return n, a
def entries(a): return [u(a, 24 + 8 * i) for i in range(u(a, 8, 4))]
d, s = meta("vg/cpool_cpool_cmeta")
n, a = first_array(d, u(s, 192))
e = entries(a)      # the kernel promotes the two blocks in either order
assert sorted(x >> 16 for x in e if x & 1) == [0, 1], e[:3]
i = next(k for k, x in enumerate(e) if x & 1 and x >> 16 == 0)
edit("block:vg/cpool_cpool_cmeta:%d+%d=le64:0x10001:array" % (n, 24 + 8 * i))
