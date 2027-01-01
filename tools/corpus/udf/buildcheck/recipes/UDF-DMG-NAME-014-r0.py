CASE = 'UDF-DMG-NAME-014'; ROUTE = 0
WRITER = ('linux@4.4',)
GUEST = '''
truncate -s 8M img.img; $MKUDFFS --media-type=hd --udfrev=0x0201 img.img
mount -t udf -o loop,utf8 img.img /mnt
: >"/mnt/$(printf 'a\\360\\237\\230\\200')"; sync; umount /mnt
'''
def stored(i):
    fe, ref = i.lookup('/')
    for _, _, r in i.fids(fe, ref):
        if r[19] == 4 and r[38 + r[36]:42 + r[36]] == b'\x10\x00a?':
            return 266
    return 0
CHECKS = [('fe:/', 0, 2, stored)]                  # a FID with identifier 10 00 61 3F
