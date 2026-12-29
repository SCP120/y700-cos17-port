import struct
from pathlib import Path

b = Path("new.dex").read_bytes()


def u(o):
    return struct.unpack_from("<I", b, o)[0]


def read(o):
    v = 0
    for i in range(5):
        v |= (b[o] & 127) << (7 * i)
        o += 1
        if b[o - 1] < 128:
            return v, o
    raise ValueError


def fields(o):
    counts = []
    for _ in range(4):
        n, o = read(o)
        counts.append(n)
    for _ in range(sum(counts[:2]) * 2):
        _, o = read(o)
    for _ in range(sum(counts[2:])):
        _, o = read(o)
        _, o = read(o)
        c, t = read(o)
        if c:
            yield o, c, t
        o = t


co = [(i, u(i + 24)) for i in range(u(100), u(100) + 32 * u(96), 32) if u(i + 24)]
refs = [x for _, o in co for x in fields(o)]
offsets = sorted({x[1] for x in refs})
debug = sorted({u(c + 8) for c in offsets if u(c + 8)})


def size(z, end):
    vals = [b[o:q] for o, q in zip(z, z[1:] + [end])]
    print(len(vals), len(set(vals)), sum(map(len, vals)) - sum(map(len, set(vals))))


size(offsets, co[0][1])
size(debug, offsets[0])
print(co[0], offsets[0], debug[0])
