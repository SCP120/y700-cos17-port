#!/bin/bash
# Match erofs_read_inode and erofs_fill_symlink in the TB-9707F 4.19 kernel.
set -euo pipefail
image=${1:?EROFS image}
tree=${2:?Extracted filesystem}
# This kernel uses 4 KiB pages. EROFS inode slots are 32 bytes.
dump.erofs -s "$image" | grep -E '^Filesystem blocksize: +4096$'
find "$tree" -type l -print0 | while IFS= read -r -d '' link; do
    dump.erofs --path="${link#"$tree"}" "$image"
done | awk '
/^Path :/ {path = $3}
/^Size:/ {size = $2}
/^NID:/ {nid = $2; layout = $6}
/^Inode size:/ {
    count++
    if (layout != 2) next
    end = (nid * 32) % 4096 + $3
    # A split extended inode advances the page, unlike a split xattr.
    if (end > 4096) end -= 4096
    if (end + $6 + size > 4096) {
        print "Inline symlink crosses page:", path, nid
        failed = 1
    }
}
END {print "Checked symlinks:", count; if (!count || failed) exit 1}'
