ID = 'UDF-INV-PMAP-032'; ELEMENT = 0
BASE = 'fresh image'; CHECKSUM = 'recompute'
# how: UDF-PMAP-013 built with a block size of 1024, so that the 134-byte map table fits the descriptor's block
HOST = '$MKUDFFS --blocksize=1024 --vat --new-file img.img 4096'
EDITS = [dict(at='lvd+510', offset=0, size=64, value=lambda v: v.get('lvd')[446:510]),
         dict(at='lvd', offset=264, size=4, value=134, old=70),
         dict(at='lvd', offset=268, size=4, value=3, old=2),
         dict(at='lvd', offset=10, size=2, value=424 + 134, extra='how: descCRCLength set to 424 + 134')]
