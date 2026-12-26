ID = 'UDF-INV-SPACE-043'; ELEMENT = 0
BASE = 'fresh image'; CHECKSUM = 'recompute'
HOST = 'truncate -s 8M img.img; $MKUDFFS --media-type=cdrw --udfrev=0x0150 --spartable=2 img.img'
EDITS = [dict(at='fid:/Non-Allocatable Space', offset=18, size=1, value=0, old=1)]
SUBJECT = '/Non-Allocatable Space'
ENTRIES = {0: dict(opts='unhide')}
