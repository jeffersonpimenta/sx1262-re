"""How often is an SPI reply wrong? Known answers read many times in standby and in receive, at several SPI clocks: commands (GetStats, GetIrqStatus,
GetDeviceErrors: all zero) and registers (sync word 0x06c0, 8 known bytes)."""
import sys
from collections import Counter
from sx import SX
K = bytes.fromhex("a55a3cc30ff0817e")
with SX() as r:
    r.init(916e6); r.fsk(); r.wr(0x6C0, *K)
    for state, go in (("standby", r.standby), ("receive", r.rx)):
        for hz in (1000000, 4000000, 8000000, 12000000, 16000000):
            r.cmd("f", hz); go(); r.x(8, 0, 0, 0, 0, 0, 0, 0, 0); r.x(2, 3, 0xFF); r.x(7, 0, 0); r.x(0, 0, 0, 0, 0, 0, 0); n = 400; o = []
            for name, c, k in (("GetStats", 0x10, 7), ("GetIrq", 0x12, 3), ("GetErrors", 0x17, 3)):
                q = Counter(r.x(c, read=k).hex()[4:] for _ in range(n)); bad = {a: b for a, b in q.items() if a.strip("0")}; o.append("%s %d wrong %s" % (name, sum(bad.values()), dict(list(bad.items())[:3])))
            q = sum(r.rd(0x6C0, 8) != K for _ in range(n)); print("%-8s %2.0f MHz, of %d each: %s | registers %d wrong" % (state, hz / 1e6, n, "; ".join(o), q), flush=True)
