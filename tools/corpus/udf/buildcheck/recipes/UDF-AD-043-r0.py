CASE = 'UDF-AD-043'; ROUTE = 0
# base UDF-VAT-001 route 0 (the same edits as UDF-VAT-018). OPEN: blocks A=100 B=101 C=102 (partition relative).
# The next unique ID of this base is 17, not 16: the record then asks for U, U+1, U+2 = 17, 18, 19
# HOST also does what EDITS cannot: the copies of the root entry, the data of multi, the whole FIDs with their tags (serial
# from the image), and the VAT data edits (trailer moved, entries 2 and 3): that block has no tag and CHECKSUM would
# write one into it
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=cdr --udfrev=0x0150 --blocksize=2048 --minblocks=2048 img.img
python3 -I - <<'PY'
import struct
F = open('img.img', 'r+b')
def u(b, o, n=4): return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def rd(off, n):
    F.seek(off); return bytearray(F.read(n))
def blk(n): return rd(n * BS, BS)
def put(off, data):
    F.seek(off); F.write(bytes(data))
def retag(b):
    b[8:10] = struct.pack('<H', crc(b[16:16 + u(b, 10, 2)])); b[4] = 0; b[4] = sum(b[:16]) & 255
    return b
for BS in (512, 1024, 2048, 4096):
    a = blk(256)
    if len(a) == BS and u(a, 0, 2) == 2 and u(a, 12) == 256:
        break
def vds(tag):
    for n in range(16):
        b = blk(u(a, 20) + n)
        if u(b, 0, 2) == tag:
            return b
    raise SystemExit('no descriptor %d' % tag)
PS = u(vds(5), 188)
def fsd(): return blk(PS + u(vds(6), 252))
VS = next(n for n in range(2047, 256, -1) if u(blk(n), 0, 2) == 261 and blk(n)[27] == 0)
assert VS == 2047, 'the VAT file entry is not the last block'
V = VS - PS
e = blk(VS)
assert u(e, 168) == 220 and u(e, 56, 8) == 44 and u(e, 172) == 44 and not any(blk(VS - 1))
data = bytearray(e[396:440]) + bytes(BS - 44)
put((VS - 1) * BS, data)
e[34:36] = struct.pack('<H', u(e, 34, 2) & ~7 | 1)
e[64:72] = struct.pack('<Q', 1)
e[172:176] = struct.pack('<I', 16)
e[396:440] = struct.pack('<IIH', 44, V - 1, 0) + bytes(6) + bytes(28)
e[10:12] = struct.pack('<H', 396)
put(VS * BS, retag(e))

assert u(data, 4) != 0
root = blk(PS + u(data, 4))
assert u(root, 0, 2) == 261 and u(root, 168) == 0 and u(root, 56, 8) == 40 and u(root, 172) == 40
lv = None
for k in range(16):
    b = blk(u(vds(6), 436) + k)
    if u(b, 0, 2) != 9:
        break
    lv = b
assert u(lv, 40, 8) == 17 and u(lv, 72) == 2, 'next unique ID or partition count not as the edits assume'
for n in (100, 101, 102, 103):
    assert not any(blk(PS + n))
put((PS + 100) * BS, root)
put((PS + 101) * BS, root)
put((PS + 102) * BS, b'A' * 2048 + b'B' * 2048)
data[16:52] = data[8:44]
data[8:16] = struct.pack('<II', 100, 101)
put((VS - 1) * BS, data)
rn = PS + u(data, 4)
for off, body in ((216, '0100000600080000020000000100000011000000000008656d707479'),
                  (260, '01000006000800000300000001000000120000000000086d756c7469')):
    fid = bytearray(16) + bytearray.fromhex(body)
    fid[0:4] = struct.pack('<HH', 257, 2)
    fid[6:8] = root[176 + 6:176 + 8]
    fid[10:12] = struct.pack('<H', 28)
    fid[12:16] = struct.pack('<I', 1)
    put(rn * BS + off, retag(fid))
F.close()
PY
'''
EDITS = [
    {'structure': 'VAT file entry', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 52, 'at': 'vat'},
    {'structure': 'allocation descriptors of the VAT file entry', 'field': 'long_ad 0 extLength', 'offset': 396, 'size': 4, 'value': 52, 'at': 'vat'},
    {'structure': 'LVExtensionEA', 'field': 'numFiles', 'offset': 258, 'size': 4, 'value': 2, 'at': 'vat'},
    {'structure': 'file entry empty (partition block 100)', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 2, 'at': 'lb:0:100'},
    {'structure': 'file entry empty (partition block 100)', 'field': 'icbTag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:100'},
    {'structure': 'file entry empty (partition block 100)', 'field': 'icbTag.flags', 'offset': 34, 'size': 2, 'value': 3, 'at': 'lb:0:100'},
    {'structure': 'file entry empty (partition block 100)', 'field': 'permissions', 'offset': 44, 'size': 4, 'value': 4228, 'at': 'lb:0:100'},
    {'structure': 'file entry empty (partition block 100)', 'field': 'fileLinkCount', 'offset': 48, 'size': 2, 'value': 1, 'at': 'lb:0:100'},
    {'structure': 'file entry empty (partition block 100)', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'lb:0:100'},
    {'structure': 'file entry empty (partition block 100)', 'field': 'logicalBlocksRecorded', 'offset': 64, 'size': 8, 'value': 0, 'at': 'lb:0:100'},
    {'structure': 'file entry empty (partition block 100)', 'field': 'uniqueID', 'offset': 160, 'size': 8, 'value': 17, 'at': 'lb:0:100'},
    {'structure': 'file entry empty (partition block 100)', 'field': 'lengthExtendedAttr', 'offset': 168, 'size': 4, 'value': 0, 'at': 'lb:0:100'},
    {'structure': 'file entry empty (partition block 100)', 'field': 'lengthAllocDescs', 'offset': 172, 'size': 4, 'value': 0, 'at': 'lb:0:100'},
    {'structure': 'file entry empty (partition block 100)', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 160, 'at': 'lb:0:100'},
    {'structure': 'file entry multi (partition block 101)', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 3, 'at': 'lb:0:101'},
    {'structure': 'file entry multi (partition block 101)', 'field': 'icbTag.fileType', 'offset': 27, 'size': 1, 'value': 5, 'at': 'lb:0:101'},
    {'structure': 'file entry multi (partition block 101)', 'field': 'icbTag.flags', 'offset': 34, 'size': 2, 'value': 1, 'at': 'lb:0:101'},
    {'structure': 'file entry multi (partition block 101)', 'field': 'permissions', 'offset': 44, 'size': 4, 'value': 4228, 'at': 'lb:0:101'},
    {'structure': 'file entry multi (partition block 101)', 'field': 'fileLinkCount', 'offset': 48, 'size': 2, 'value': 1, 'at': 'lb:0:101'},
    {'structure': 'file entry multi (partition block 101)', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 4096, 'at': 'lb:0:101'},
    {'structure': 'file entry multi (partition block 101)', 'field': 'logicalBlocksRecorded', 'offset': 64, 'size': 8, 'value': 2, 'at': 'lb:0:101'},
    {'structure': 'file entry multi (partition block 101)', 'field': 'uniqueID', 'offset': 160, 'size': 8, 'value': 18, 'at': 'lb:0:101'},
    {'structure': 'file entry multi (partition block 101)', 'field': 'lengthExtendedAttr', 'offset': 168, 'size': 4, 'value': 0, 'at': 'lb:0:101'},
    {'structure': 'file entry multi (partition block 101)', 'field': 'lengthAllocDescs', 'offset': 172, 'size': 4, 'value': 16, 'at': 'lb:0:101'},
    {'structure': 'file entry multi (partition block 101)', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 176, 'at': 'lb:0:101'},
    {'structure': 'file entry multi (partition block 101)', 'field': 'long_ad 0', 'offset': 176, 'size': 16, 'value': b'\x00\x10\x00\x00f\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00', 'at': 'lb:0:101'},
    {'structure': 'allocation descriptors of / (FIDs behind the 40-byte parent FID)', 'field': 'FID empty body', 'offset': 232, 'size': 28, 'value': b'\x01\x00\x00\x06\x00\x08\x00\x00\x02\x00\x00\x00\x01\x00\x00\x00\x11\x00\x00\x00\x00\x00\x08empty', 'at': 'path:/'},
    {'structure': 'allocation descriptors of / (FIDs behind the 40-byte parent FID)', 'field': 'FID multi body', 'offset': 276, 'size': 28, 'value': b'\x01\x00\x00\x06\x00\x08\x00\x00\x03\x00\x00\x00\x01\x00\x00\x00\x12\x00\x00\x00\x00\x00\x08multi', 'at': 'path:/'},
    {'structure': 'fileEntry of /', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 128, 'at': 'path:/'},
    {'structure': 'fileEntry of /', 'field': 'lengthAllocDescs', 'offset': 172, 'size': 4, 'value': 128, 'at': 'path:/'},
    {'structure': 'fileEntry of /', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 288, 'at': 'path:/'},
    {'structure': 'logicalVolIntegrityDescImpUse', 'field': 'numFiles (80 + 2*8 + 32)', 'offset': 128, 'size': 4, 'value': 2, 'at': 'lvid'},
    {'structure': 'logicalVolHeaderDesc', 'field': 'uniqueID', 'offset': 40, 'size': 8, 'value': 19, 'at': 'lvid'},
]
CHECKSUM = 'recompute'

def u(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def cks(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def sealed(loc):
    """tag checksum and CRC of the descriptor hold"""
    return [(loc, 4, 1, lambda i: cks(i.get(loc))), (loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + u(i.get(loc), 10, 2)]))]
def holds(cond):
    # reads the tag identifier of the file set descriptor (256) and expects it only when the condition holds
    return ('fsd', 0, 2, lambda i: 256 if cond(i) else 0)
def whole(b):
    return b[4] == cks(b) and u(b, 8, 2) == crc(b[16:16 + u(b, 10, 2)])
CHECKS = [
    ('vatfe', 27, 1, 0),
    ('vatfe', 34, 2, ('mask', 7, 1)),
    ('vatfe', 56, 8, 52),
    ('vatfe', 258, 4, 2),
    ('vat', -35, 22, b'*UDF Virtual Alloc Tbl'),
    ('vat', 8, 4, 100),
    ('vat', 12, 4, 101),
    holds(lambda i: [n for o, n, x in i.fids(*i.lookup('/'))] == ['', 'empty', 'multi']),
    ('fid:/empty', 28, 2, 1),
    ('fid:/multi', 28, 2, 1),
    ('fid:/empty', 24, 4, 2),
    ('fid:/multi', 24, 4, 3),
    ('fe:/empty', 34, 2, ('mask', 7, 3)),
    ('fe:/empty', 56, 8, 0),
    ('fe:/empty', 172, 4, 0),
    ('fe:/empty', 27, 1, 5),
    ('fe:/multi', 34, 2, ('mask', 7, 1)),
    ('fe:/multi', 27, 1, 5),
    ('fe:/multi', 56, 8, 4096),
    ('ad:/multi:0', 0, 4, 4096),
    ('ad:/multi:0', 4, 4, 102),
    ('ad:/multi:0', 8, 2, 0),
    ('data:/multi', 0, 4096, b'A' * 2048 + b'B' * 2048),
    ('lvid', 128, 4, 2),
    ('lvid', 40, 8, 19),
    ('fe:/empty', 160, 8, 17),
    ('fe:/multi', 160, 8, 18),
    ('fid:/empty', 32, 4, 17),
    ('fid:/multi', 32, 4, 18),
    ('fe:/', 56, 8, 128),
    *sealed('vatfe'),
    *sealed('fe:/'),
    *sealed('fe:/empty'),
    *sealed('fe:/multi'),
    *sealed('fid:/empty'),
    *sealed('fid:/multi'),
    *sealed('lvid'),
]
