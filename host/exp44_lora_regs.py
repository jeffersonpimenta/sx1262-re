"""Which registers of the LoRa modem follow a received preamble? HackRF repeats SF7 125 kHz up-chirps at known carrier offsets; all of 0x0700 to 0x07ff
is read many times. A register that estimates the frequency error must follow the offset. Controls: no signal, down-chirps. The radio only receives."""
import json
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6; FT = 4e6; n = int(FT * 1.024e-3); t = np.arange(n) / FT; up = np.exp(2j * np.pi * (-62.5e3 * t + 125e3 / 1.024e-3 * t * t / 2)); OFF = [-20e3, -10e3, -5e3, 0, 5e3, 10e3, 20e3]; N = 60
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000); r.lora(7, 4); D = {}
    for name, w, off in [("none", None, 0), ("down", up.conj(), 0)] + [("up", up, o) for o in OFF] + [("up again", up, 10e3), ("none again", None, 0)]:
        h.stop()
        if w is not None: h.tx(F0 + 3.5e3 + off, 20, w * .3)
        r.standby(); r.rx(); D[name, off] = np.array([list(r.rd(0x700, 256)) for _ in range(N)])
    h.stop(); irq = r.x(0x12, read=3).hex(); print("irq", irq, "status %02x" % r.status())
ups = [D["up", o] for o in OFF]; none = D["none", 0]
print("reg | none | down | up at", [o / 1e3 for o in OFF], "kHz, median/spread")
for a in range(256):
    m = [np.median(x[:, a]) for x in ups]; base = np.median(none[:, a]); alls = np.concatenate([x[:, a] for x in D.values()])
    if len(set(alls.tolist())) == 1: continue
    f = lambda x: "%3d/%-3.0f" % (np.median(x[:, a]), x[:, a].std()); print("%03x | %s | %s | %s | again %s" % (0x700 + a, f(none), f(D["down", 0]), " ".join(f(x) for x in ups), f(D["up again", 10e3])))
np.savez("../captures/exp44.npz", **{"%s_%d" % k: v for k, v in D.items()})
