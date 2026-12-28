"""Do the pin function registers route internal signals to DIO1 or BUSY? All values of 0x0586-0x0589 and some neighbours, in FSK receive.
DIO3 powers the TCXO, so its output (bit 3 of 0x0580-0x0585) is not touched."""
import json, time
from sx import SX
t0 = time.time(); hits = []
with SX() as r:
    def start(): r.init(916e6); r.cmd("f", 16000000); r.fsk(); r.rx()
    def edges(us=300): return [int(x) for x in r.cmd("h", us).split()]
    start(); print("0580-059f", r.rd(0x580, 32).hex(), "| 0680", r.rd(0x680, 4).hex(), "| idle pins", edges(3000))
    base = edges(3000)
    for a in (0x586, 0x587, 0x588, 0x589, 0x58A, 0x58B, 0x58C, 0x58D, 0x58E, 0x58F, 0x680):
        o = r.rd(a)[0]; seen = {}
        r.wr(a, o ^ 0xFF); m = r.rd(a)[0] ^ o; r.wr(a, o)
        if r.status() >> 4 & 7 != 5: print("%03x inverted ends reception" % a); start()
        for v in range(256):
            if (v ^ o) & ~m: continue
            r.wr(a, v)
            try: e = edges()
            except RuntimeError: e = None
            try: st = r.status()
            except RuntimeError: st = -1
            k = "edges dio1 %s busy %s levels %d %d" % (e[1] if e[1] < 3 else "many", e[3] if e[3] < 3 else "many", e[2] > e[0] // 2, e[4] > e[0] // 2) if e else "none"
            seen.setdefault((k, st >> 4 & 7 if st >= 0 else st), []).append((v, e))
            try: r.wr(a, o); ok = r.status() >> 4 & 7 == 5
            except RuntimeError: ok = False
            if not ok: start()
        print("%03x = %02x, writable mask %02x" % (a, o, m))
        for (k, st), l in seen.items(): print("    mode %d %s: %d values, %s%s" % (st, k, len(l), " ".join("%02x" % v for v, _ in l[:20]), "  e.g. %s" % l[0][1] if "many" in k else ""), flush=True)
print("%.0f s" % (time.time() - t0))
