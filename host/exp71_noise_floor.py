"""Why is the noise about 20 dB above thermal (-174 + 10 log 234 kHz + 6 dB = -114 dBm)? Mean power from 0x08be in 234 kHz with the HackRF closed: against frequency, antenna switch
(pin 38), gain level, and the read traffic itself (fast SPI reads against slow ones). Receive only."""
import time
import numpy as np
from sx import SX
def lin(v): return 10 * np.log10(np.mean(10 ** (np.asarray(v, float) / -20)))
def fast(r, n=4000): return lin(r.capture(0x8BE, 1, n)[0].reshape(-1).astype(np.uint8))
def slow(r, n=60):
    o = []
    for _ in range(n): time.sleep(.003); o.append(r.rd(0x8BE)[0])
    return lin(o)
with SX() as r:
    r.init(916e6)
    for hz in (16000000, 8000000, 2000000):
        r.cmd("f", hz); r.standby(); r.fsk(bw=0x0A); r.freq(916e6); r.rx(); print("SPI %2d MHz: fast reads %.1f dBm, slow reads %.1f dBm" % (hz / 1e6, fast(r), slow(r)), flush=True)
    r.cmd("f", 8000000)
    for sw in (1, 0): r.cmd("e", sw); time.sleep(.01); print("pin 38 = %d: fast %.1f, slow %.1f dBm" % (sw, fast(r), slow(r)))
    r.cmd("e", 1); F = list(range(860, 961, 4)); a = []; b = []
    for f in F: r.standby(); r.freq(f * 1e6); r.rx(); a.append(fast(r, 1500)); b.append(slow(r, 25))
    print("MHz : fast / slow dBm"); print("  ".join("%d:%.0f/%.0f" % q for q in zip(F, a, b)))
    fine = np.arange(914, 918.01, .25); c = []
    for f in fine: r.standby(); r.freq(f * 1e6); r.rx(); c.append(slow(r, 25))
    print("fine:", "  ".join("%.2f:%.0f" % q for q in zip(fine, c)))
    for bw, name in ((9, 467), (10, 234), (11, 117), (12, 58), (13, 29)): r.standby(); r.fsk(bw=bw); r.freq(916e6); r.rx(); x = slow(r, 60); print("bandwidth %d kHz: %.1f dBm, noise figure if thermal %.0f dB" % (name, x, x + 174 - 10 * np.log10(name * 1e3)))
    for v in (0x94, 0x96, 0x97): r.wr(0x8AC, v); time.sleep(.01); print("0x08ac = %02x: %.1f dBm" % (v, slow(r)))
    r.wr(0x8AC, 0x94)
