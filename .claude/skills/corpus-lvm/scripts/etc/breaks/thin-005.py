# The mapping tree is another one, in which the two volumes have each other's mappings, with the superblock's checksum of before. The recipe
# spoils the checksum of a sound superblock.
m = ld.ThinMeta(lv("vg/pool_tmeta"))
r = m.sb["data_mapping_root"]
x = next(n for n in range(m.dev.size // 4096 - 1, 0, -1) if not any(m.dev.read(n * 4096, 4096)))
b = bytearray(m.block(r))
o = 32 + 8 * struct.unpack_from("<I", b, 20)[0]
b[o:o + 8], b[o + 8:o + 16] = b[o + 8:o + 16], b[o:o + 8]
b[8:16] = struct.pack("<Q", x)
b[:4] = struct.pack("<I", ld.block_csum(bytes(b), "btree"))
edit(f"lv:vg/pool_tmeta:+{x * 4096}=hex:{b.hex()}")
edit(f"thin:vg/pool_tmeta:data_mapping_root=le64:{x}")
