CASE = 'UDF-ICB-195'; ROUTE = 0
WRITER = ('udftools@1.0.0b1',)
HOST = '''
truncate -s 8388608 img.img
$MKUDFFS --blocksize=2048 img.img
'''
def rootlbn(i):
    return int.from_bytes(i.fsd()[404:408], 'little')
CHECKS = [
    ('fe:/lost+found', 28, 4, rootlbn),            # parentICBLocation block
    ('fe:/lost+found', 28, 4, ('ne', 0)),
    ('fe:/lost+found', 32, 2, 0),                  # partition reference 0
    ('fe:/', 28, 6, 0),                            # the root holds zero
]
# NOT CHECKED stream directory holds zero (this build has no stream directory)
