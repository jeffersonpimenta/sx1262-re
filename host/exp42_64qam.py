"""How far does it go? 16QAM at 62.5 kBd, 64QAM at 12.5 to 31.25 kBd, 64QAM is limited by the 14 dB power range. Captured with exp33, demodulated with exp35."""
import numpy as np
import exp33_qam_tx as q
from hackrf import HackRF
from sx import SX
from exp28_tx import F0, FS, record, active
q.ALPH["64QAM"] = np.array([x + 1j * y for x in range(-7, 8, 2) for y in range(-7, 8, 2)]) / np.sqrt(42)
if __name__ == "__main__":
    rng = np.random.default_rng(8); got = []
    with SX() as r, HackRF(fs=FS) as h:
        r.init(F0); r.cmd("f", 16000000)
        for name, baud, n in (("64QAM", 12.5e3, 1000), ("64QAM", 25e3, 2000), ("64QAM", 31.25e3, 2500), ("QPSK", 62.5e3, 4000), ("16QAM", 62.5e3, 4000), ("64QAM", 62.5e3, 4000)):
            A = q.ALPH[name]; i = rng.integers(0, len(A), n); o, c = q.polar(q.shape(A[i], int(q.RATE / baud)), -1); r.tx_setup(F0); r.freq(q.F1); r.polar_load(q.F1 + o, c); z, st = record(h, lambda: r.polar_fire(q.RATE), vga=20); a = active(z)
            print(name, baud, st, "| share of steps at the lowest power %.2f, frequency at the limit %.3f" % ((c == 0).mean(), (np.abs(o) > 79e3).mean())); got.append((name, baud, -1, i, (z * np.exp(-2j * np.pi * (q.F1 - F0) / 1e6 * np.arange(len(z))))[a[0] - 1500:a[1] + 1500].astype(np.complex64), st))
    np.save("../captures/exp42.npy", np.array(got, object), allow_pickle=True)
