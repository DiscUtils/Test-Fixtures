ID = 'UDF-INV-SPACE-014'; ELEMENT = 0
BASE = 'fresh image'; CHECKSUM = 'recompute'
# how: the record's own base choices (UDF-SPACE-001 form, 512-byte blocks, 3000 blocks)
HOST = 'truncate -s 1536000 img.img; $MKUDFFS --media-type=hd --space=unallocbitmap --blocksize=512 img.img'
EDITS = [dict(at='sbd', offset=16, size=4, value=2728, old=2720),
         dict(at='sbd', offset=20, size=4, value=341, old=340),
         dict(at='sbd', offset=364, size=1, value=0x01, old=0)]
WRITE = [['write', '/new', 0, 4096]]
def full(v):
    v.put('sbd', 24, bytes(340))              # the descriptor CRC (8 bytes) does not cover the bitmap
    v.put('lvidfree', 0, bytes(4))
    v.seal('lvid')
ENTRIES = {1: dict(state=full)}               # depends_on: no free bit before the partition end
NOTE = 'the full partition is made by clearing bits 0 to 2719 of the bitmap, not by writing files'
