"""Other values of the window register 0x0610: does one show the upper 6 bits of the ROM words? Then its neighbours, one bit at a time."""
from sx import SX
P = (0x4000, 0x4010, 0x5000, 0x6000, 0x7F00, 0x8000, 0xA000, 0xC000, 0xE000, 0x1000, 0x2000, 0x3000)
with SX() as r:
    r.init(); seen = {}
    print("0600-061f", r.rd(0x600, 32).hex())
    for v in [0x00, 0x10] + [0x10 | 1 << b for b in (0, 1, 2, 3, 5, 6, 7)] + [1 << b for b in (0, 1, 2, 3, 5, 6, 7)] + [0x1F, 0x70, 0xF0, 0xFF]:
        r.wr(0x610, v); back = r.rd(0x610)[0]; s = r.status(); d = tuple(r.rd(a, 16).hex() for a in P); r.wr(0x610, 0)
        k = seen.setdefault(d, []); k.append((hex(v), hex(back), hex(s)))
        if s in (0, 0xFF) or r.status() >> 4 & 7 != 2: print("state changed at", hex(v), hex(s)); r.init()
    for d, k in seen.items():
        print(k); print("  ", " ".join("%04x:%s" % (a, x) for a, x in zip(P, d) if x.strip("0")))
    base = r.rd(0x4000, 16)
    for a in (0x604, 0x605, 0x606, 0x607, 0x60C, 0x60D, 0x60E, 0x60F, 0x611, 0x612, 0x613, 0x614):
        o = r.rd(a)[0]
        for b in range(8):
            r.wr(a, o ^ 1 << b); back = r.rd(a)[0]
            r.wr(0x610, 0x10); x = r.rd(0x4000, 16); r.wr(0x610, 0); r.wr(a, o)
            if back != o or r.status() != 0xA2: print("%03x bit %d writable: %02x -> %02x, status %02x, rom view %s" % (a, b, o, back, r.status(), x.hex()))
            if r.status() >> 4 & 7 != 2: r.init()
