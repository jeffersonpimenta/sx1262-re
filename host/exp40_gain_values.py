"""All values of the AGC registers found in exp39: which of them fix the gain (same 0x08bf/0x08c0 with a strong tone and with none)? Receive only."""
import time, json
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6; REGS = {0x89B: range(256), 0x89C: range(256), 0x89F: range(256), 0x8A0: range(256), 0x8A1: range(256)}
def look(r): return np.median(np.array([list(r.rd(0x8BE, 3)) for _ in range(3)]), 0).astype(int).tolist()
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000); r.fsk(); D = {}
    for tone in (30, None):
        h.stop()
        if tone: h.tx(F0 + 20e3, tone)
        for a, vs in REGS.items():
            r.standby(); r.rx(); v0 = r.rd(a)[0]; seen = {}
            for v in vs:
                r.wr(a, v); b = r.rd(a)[0]
                if b in seen: continue
                time.sleep(.001); seen[b] = look(r)
            r.wr(a, v0); D[a, tone] = (v0, seen)
    h.stop(); print("status %02x errors %04x" % (r.status(), r.errors()))
for a in REGS:
    v0, S = D[a, 30]; N = D[a, None][1]; both = [v for v in S if v in N]; fix = [v for v in both if S[v][1:] == N[v][1:]]
    print("%03x (was %02x): %d values, gain fixed for %d; codes 0x08c0 when fixed: %s" % (a, v0, len(both), len(fix), sorted({N[v][2] for v in fix})))
    last = None
    for v in both:
        k = (S[v][1:], N[v][1:])
        if k != last: print("   from %02x: strong bf/c0 %s be %d | none %s be %d" % (v, S[v][1:], S[v][0], N[v][1:], N[v][0])) if len(both) < 40 or a in (0x89B, 0x8A0) else None
        last = k
json.dump({"%x_%s" % k: v for k, v in D.items()}, open("../captures/exp40.json", "w"))
