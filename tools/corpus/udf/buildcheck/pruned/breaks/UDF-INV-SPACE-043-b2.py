ID = 'UDF-INV-SPACE-043'; ELEMENT = 2
BASE = 'fresh image'; CHECKSUM = 'recompute'
HOST = 'truncate -s 8M img.img; $MKUDFFS --media-type=cdrw --udfrev=0x0150 img.img'
EDITS = [dict(at='fe:/Non-Allocatable Space', offset=34, size=2, value=lambda v: v.num('fe:/Non-Allocatable Space', 34, 2) & ~0x0400)]
SUBJECT = '/Non-Allocatable Space'
ENTRIES = {0: dict(opts='unhide')}
