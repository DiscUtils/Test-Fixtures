ID = 'UDF-INV-SPACE-043'; ELEMENT = 1
BASE = 'fresh image'; CHECKSUM = 'recompute'
HOST = 'truncate -s 8M img.img; $MKUDFFS --media-type=cdrw --udfrev=0x0150 img.img'
EDITS = [dict(at='fe:/Non-Allocatable Space', offset=56, size=8, value=2048, old=0)]
SUBJECT = '/Non-Allocatable Space'
ENTRIES = {0: dict(opts='unhide')}
SAYS = ['/Non-Allocatable Space:size']
