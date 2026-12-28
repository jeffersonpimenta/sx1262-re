"""Amplitude during a carrier: register 0x0883 (0x80 = -9 dBm, one step per dB). 
WARNING: written on the wrong assumption that values under 0x80 lower the power. Only the low 5 bits count (dB above -9 dBm), so 0x7f gave the
maximum, about +25 dB, for 4 ms. SX.fire() now refuses this register; kept as the record of the measurement."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0, FS, record, active, instf
def levels(z, n, step_us, a0):
    P = np.abs(z) ** 2; f = instf(z, 100); o = []
    for i in range(n): s = slice(a0 + int((i + .4) * step_us), a0 + int((i + .9) * step_us)); o.append((10 * np.log10(P[s].mean()), np.median(f[s]) / 1e3))
    return np.array(o)
if __name__ == "__main__":
    with SX() as r, HackRF(fs=FS) as h:
        r.init(F0); r.cmd("f", 16000000)
        def run(reg, vals, us=4000, off=0x80):
            """each value between two references of the unchanged setting"""
            r.tx_setup(F0); seq = np.array([x for v in vals for x in (off, v)] + [off], np.uint8); r.upload(seq); z, st = record(h, lambda: r.fire(reg, 1, len(seq), 1e6 / us)); a = active(z)
            i0 = np.flatnonzero(np.abs(z) ** 2 > 4 * np.percentile(np.abs(z) ** 2, 50 if a is None else 20))[0] if a is None else a[0]; return levels(z, len(seq), us, i0 + 300), st, 10 * np.log10(np.percentile(np.convolve(np.abs(z) ** 2, np.ones(200) / 200, "same"), 15)), z
        for vals in ([0x80, 0x7F, 0x7E, 0x7C, 0x78, 0x74, 0x70, 0x6C, 0x68, 0x60, 0x50, 0x40, 0x20, 0x00, 0x80],):
            L, st, n, z = run(0x883, vals); ref = np.median(L[0::2, 0]); print("0883:", st, "| reference %.1f dB over noise" % (ref - n)); print("   " + " ".join("%02x:%+.1f" % (v, x - ref) for v, x in zip(vals, L[1::2, 0])), "| references %+.1f to %+.1f" % ((L[0::2, 0] - ref).min(), (L[0::2, 0] - ref).max()))
