"""Flip every writable bit of the digital registers in receive, one at a time and restored: does a still register come alive?
Left out: DIO and TCXO control (0x0580-0x0587), the mode sequencer (0x05a0-0x05bf: flips there end reception), the patch window, and everything from 0x08c1 (analog, PA, regulators)."""
import json, sys, time
from sx import SX
mode = sys.argv[1] if len(sys.argv) > 1 else "fsk"; lo, hi = (int(x, 16) for x in sys.argv[2:4]) if len(sys.argv) > 3 else (0x5C0, 0x8C1)
out = {}; t0 = time.time(); lost = []
with SX() as r:
    def start(first=False):
        r.init(916e6); r.cmd("f", 16000000); getattr(r, mode)(); r.rx()
        if first: r.cmd("B", 300, 0)
        if r.status() >> 4 & 7 != 5: raise RuntimeError("not in receive: %02x" % r.status())
    start(True); print("baseline live", r.cmd("B", 100, 1))
    def sane():
        """0x06c0 (sync word) must accept a write, and the radio must be in receive"""
        o = r.rd(0x6C0)[0]; r.wr(0x6C0, o ^ 0x55); ok = r.rd(0x6C0)[0] == o ^ 0x55; r.wr(0x6C0, o); return ok and r.status() >> 4 & 7 == 5
    for a in range(lo, hi):
        if a % 16 == 0 and not sane(): print("not sane before %03x, restarting" % a); start(); print("  sane now:", sane())
        if a == 0x610: continue
        try: t = r.cmd("F", a, 4).split()
        except RuntimeError as e: print("%03x" % a, "no answer", e); lost.append(a); start(); continue
        out["%03x" % a] = t
        if any("LOST" in x for x in t): lost.append(a); print("%03x" % a, *t); start()
        elif any("," in x for x in t[1:]): print("%03x" % a, t[0], *[x for x in t[1:] if "," in x], flush=True)
print("%d registers, %d with writable bits, %.0f s, lost at %s" % (len(out), sum(len(t) > 1 for t in out.values()), time.time() - t0, ["%03x" % a for a in lost]))
json.dump(out, open(f"../captures/exp07_{mode}.json", "w"))
