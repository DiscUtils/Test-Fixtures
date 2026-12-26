ID = 'UDF-INV-AD-023'; ELEMENT = 0
BASE = 'UDF-AD-014-r0'; CHECKSUM = 'recompute'
# /file of the recipe (the record's /f): its FE is in the metadata partition, its long_ad names block 4 of partition 0.
# The record does not say which block X is copied to make the AED there, so an empty AED is written (record-faults.tsv)
def aed(v):
    block = v.num('ad:/file:0', 4)
    d = bytearray(v.bs)
    d[0:2] = (258).to_bytes(2, 'little')
    d[2:4] = v.get('fe:/file')[2:4]                       # descriptor version
    d[6:8] = v.get('fe:/file')[6:8]                       # serial number
    d[10:12] = (8).to_bytes(2, 'little')
    d[12:16] = block.to_bytes(4, 'little')
    place = [((v.pstart(0) + block) * v.bs, v.bs)]
    v.poke(place, bytes(d))
    v.seal(place)
PREP = aed
EDITS = [dict(at='ad:/file:0', offset=0, size=4, value=lambda v: 0xC0000000 | v.bs, old=4096)]
SUBJECT = '/file'
