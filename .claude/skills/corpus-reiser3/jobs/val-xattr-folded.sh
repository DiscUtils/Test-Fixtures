# The sum over an attribute's value as Linux for ARM writes it: folded to 16 bits
. $(dirname "$0")/lib.sh
mk 12M --format 3.6 -s 513 -u 7a0b0000-0000-4000-8000-000000000009
machine arm64 <<'J'
mount @D1 /m reiserfs user_xattr
mkdir /m/cases
case REISERFS-VAL-XATTR-009
fill @/file-with-attribute 100 s
setxattr @/file-with-attribute user.summed 0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
umount /m
J
