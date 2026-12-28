#!/bin/bash
# The TB-9707F has no Oplus IPerformance provider. Check once instead of polling.
set -euo pipefail
cd "${1:?Extracted system directory}"
file=liboplusvideoboostservice.so
case "${2-C09}" in
    C09) abis=(lib lib64) ;;
    EX01-C01)
        abis=(lib64)
        test ! -e "lib/$file" && test ! -L "lib/$file" || exit 1
        ;;
    *) echo 'Unsupported VideoBoost donor' >&2; exit 1 ;;
esac
for lib in "${abis[@]}"; do
    test ! -L "$lib" && test -f "$lib/$file" && test ! -L "$lib/$file" || exit 1
done
if [[ ${2-C09} == EX01-C01 ]]; then
    sha256sum -c <<'SUMS'
53d5546ccba7564a90032fe1e7b0ebd37d7346a63e9f38436424f5b2070d3634  lib64/liboplusvideoboostservice.so
SUMS
else
sha256sum -c <<'SUMS'
ea4ecbd83906653df154292fdb97cfc8aa4fd8baad4020e2565bbca186647f28  lib/liboplusvideoboostservice.so
5e42d7ec179ebb6f3575ddc5e6eaf8a1e97176e7acf0f015a99e60f4c71756a7  lib64/liboplusvideoboostservice.so
SUMS
fi
# Preserve Android packed relocations, constructors and segment layout.
python3 - "${abis[@]}" <<'PY'
from pathlib import Path
import struct
import sys


def patch(path: Path) -> bytes:
    data = bytearray(path.read_bytes())
    # ELF32/64 section header offsets and field widths from elf.h.
    wide = data[4] == 2
    word = "<Q" if wide else "<I"
    width = struct.calcsize(word)
    headers = struct.unpack_from(word, data, 40 if wide else 32)[0]
    stride, count, names = struct.unpack_from("<HHH", data, 58 if wide else 46)
    sections = {}
    for index in range(count):
        header = headers + index * stride
        name = struct.unpack_from("<I", data, header)[0]
        fields = header + 8 + 2 * width
        offset, size = struct.unpack_from("<QQ" if wide else "<II", data, fields)
        sections[index] = name, offset, size, fields + width
    base = sections[names][1]
    table = {bytes(data[base+n:data.index(0, base+n)]): (o, s, h)
             for n, o, s, h in sections.values()}
    start, size, size_field = table[b".dynstr"]
    old = b"AServiceManager_getService\0"
    new = b"AServiceManager_checkService\0"
    delta = len(new) - len(old)
    end = start + size
    pos = data.index(old, start, end)
    if min(o for o, _, _ in table.values() if o >= end) < end + delta or any(data[end:end+delta]):
        raise ValueError("No string table padding")
    data[pos:end+delta] = new + data[pos+len(old):end]
    struct.pack_into(word, data, size_field, size+delta)

    def shift(field: int) -> None:
        value = struct.unpack_from("<I", data, field)[0]
        if value > pos - start:
            struct.pack_into("<I", data, field, value+delta)

    # All string consumers on the pinned inputs, as listed by llvm-readelf -S.
    offset, length, _ = table[b".dynsym"]
    for entry in range(offset, offset+length, 24 if wide else 16):
        shift(entry)
    offset, length, _ = table[b".dynamic"]
    for entry in range(offset, offset+length, 2*width):
        tag = struct.unpack_from(word, data, entry)[0]
        if tag in (1, 14):  # DT_NEEDED and DT_SONAME
            shift(entry+width)
        elif tag == 10:  # DT_STRSZ
            struct.pack_into(word, data, entry+width, size+delta)
    offset, length, _ = table[b".gnu.version_r"]
    while offset:
        _, number, _, aux, following = struct.unpack_from("<HHIII", data, offset)
        shift(offset+4)  # Elf_Verneed.vn_file
        aux += offset
        for _ in range(number):
            shift(aux+8)  # Elf_Vernaux.vna_name
            aux += struct.unpack_from("<I", data, aux+12)[0]
        offset = offset+following if following else 0
    return bytes(data)


paths = [Path(lib, "liboplusvideoboostservice.so") for lib in sys.argv[1:]]
for path, output in zip(paths, list(map(patch, paths))):
    path.write_bytes(output)
PY
