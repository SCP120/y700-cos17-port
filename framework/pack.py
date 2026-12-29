"""Compact identical code items in the TB-9707F offline build without stripping debug data."""

import hashlib
import struct
import sys
import zipfile
import zlib

from census import Path, b, co, offsets, refs, u


def put(pos: int, value: int) -> None:
    struct.pack_into("<I", output, pos, value)


# DEX 039 from the local dexlib writer has only class_data, hiddenapi and map after code.
start = offsets[0]
end = co[0][1]
mapping = u(52)
sections = {u(i): i for i in range(mapping + 4, mapping + 4 + 12 * u(mapping), 12)}
assert list(sections)[-4:] == [0x2001, 0x2000, 0xF000, 0x1000]
assert u(sections[0x2000] + 8) == end
items = {o: b[o:q] for o, q in zip(offsets, offsets[1:] + [end])}
unique = list(dict.fromkeys(items.values()))
# Class data starts unaligned. Keep the final item last and preserve its encoded length.
last = unique.pop()
assert items[offsets[-1]] == last
if "sort" in sys.argv:
    unique.sort(key=lambda item: (item[:8], item[12:]))
unique.append(last)
output = bytearray(b[:start])
address = {}
for item in unique:
    assert len(output) % 4 == 0
    address[item] = len(output)
    output.extend(item)
delta = end - len(output)
assert delta % 4 == 0
output.extend(b[end:])
for pos, old, stop in refs:
    new = address[items[old]]
    for k in range(pos, stop):
        output[k - delta] = (new & 127) | (128 if k + 1 < stop else 0)
        new >>= 7
    assert new == 0
for pos, old in co:
    put(pos + 24, old - delta)
for pos in sections.values():
    if u(pos + 8) >= end:
        put(pos + 8 - delta, u(pos + 8) - delta)
put(sections[0x2001] + 4 - delta, len(unique))
put(32, len(output))
put(52, mapping - delta)
put(104, u(104) - delta)
output[12:32] = hashlib.sha1(output[32:]).digest()
put(8, zlib.adler32(output[12:]))
Path("packed.dex").write_bytes(output)
with (
    zipfile.ZipFile("oplus-framework.jar") as z,
    zipfile.ZipFile("packed.jar", "w") as w,
):
    for i in z.infolist():
        w.writestr(i, output if i.filename == "classes.dex" else z.read(i))
