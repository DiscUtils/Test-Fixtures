ID = 'UDF-INV-FILE-009'; ELEMENT = 2
BASE = 'fresh image'; CHECKSUM = 'recompute'
HOST = 'truncate -s 4M img.img; $MKUDFFS --media-type=hd --space=unalloctable img.img'
EDITS = [dict(at='use', offset=27, size=1, value=0x05, old=1)]
