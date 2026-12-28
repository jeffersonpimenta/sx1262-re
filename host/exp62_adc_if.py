"""Prediction written before the run: with the gain fixed at the maximum, a tone at offset d is found in the 32 Mbit/s stream of DIO1 (0x0587 = 0x47) at
|d - 3.5 + 250| kHz (intermediate frequency 250 kHz), and its amplitude follows the level dB by dB. Receive only."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp61_adc_bits import bits, spec, F0
def tone_in(r, want=None, N=6):
    S = 0
    for _ in range(N): d, fs = r.logic(131072, 0x587, 0x47); a, b, br = bits(d, fs); f, P = spec(a[:34000], br); S = S + P / N
    m = (f > 12e3) & (f < 1.2e6); i = np.where(m, S, 0).argmax(); fl = np.median(S[(f > 5e4) & (f < 5e5)]); near = lambda x: S[np.abs(f - x) < 3e3].max() / fl
    A = 2 * S[i] * 32e6 / 34000 * 1.0; return f[i], 10 * np.log10(S[i] / fl), 10 * np.log10(near(want)) if want else None, 10 * np.log10(fl), 10 * np.log10(S[i])
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); r.fsk(); r.x(8, 0, 0, 0, 0, 0, 0, 0, 0); hits = 0; T = [-600, -450, -330, -200, -100, -50, 50, 100, 150, 200, 300, 500]; h.stop(); r.standby(); r.rx(); r.wr(0x89F, 4); x = tone_in(r); print("no tone: strongest %.0f kHz %.1f dB over the floor, floor %.1f" % (x[0] / 1e3, x[1], x[3]))
    for d in T:
        h.stop(); h.tx(F0 + d * 1e3, 20, np.full(4096, .3, complex)); w = abs(d - 3.5 + 250) * 1e3; x = tone_in(r, w); ok = abs(x[0] - w) < 3e3; hits += ok; print("tone %+5d kHz: predicted %5.1f, found %5.1f kHz, %4.1f dB over the floor %s" % (d, w / 1e3, x[0] / 1e3, x[1], "ok" if ok else "NO (%.1f dB at the prediction)" % x[2]), flush=True)
    print("%d of %d as predicted" % (hits, len(T))); L = np.arange(-40, 1, 5); y = []
    for dB in L: h.stop(); h.tx(F0 + 100e3, 20, np.full(4096, .95 * 10 ** (dB / 20), complex)); x = tone_in(r, 346.5e3); y.append(x[2] + x[3]); print("level %+3d dB: line %.1f dB, floor %.1f" % (dB, x[2] + x[3], x[3]), flush=True)
    r.wr(0x89F, 7); h.stop(); print("steps per 5 dB:", np.round(np.diff(y), 1).tolist(), "status %02x" % r.status())
