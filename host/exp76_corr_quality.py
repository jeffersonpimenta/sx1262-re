"""Is 0x0795 (with 0x0796) a measure of how chirp-like the signal is? Endless up-chirps (SF7) at levels from strong to far below detection, shuffled; controls: a tone of
the same power, up-chirps of another spreading factor, nothing. A useful measure moves gradually with the level and only for the right chirps. Antenna isolated."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp44_wave import F0, FT
def up(sf): n = int(FT * 2**sf / 125e3); t = np.arange(n) / FT; T = 2**sf / 125e3; return np.exp(2j * np.pi * (-62.5e3 * t + 125e3 / T * t * t / 2))
W = {"SF7 chirps": up(7), "SF8 chirps": up(8), "tone": np.ones(4096, complex)}; LV = [(20, 0), (10, 0), (0, 0), (0, -4), (0, -8), (0, -12), (0, -16), (0, -20)]; rng = np.random.default_rng(3); D = {}
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); r.lora(7, 4)
    jobs = [("nothing", None)] * 4 + [(k, l) for k in W for l in LV if k == "SF7 chirps" or l[1] in (0, -8)] * 2
    for i in rng.permutation(len(jobs)):
        k, l = jobs[i]; h.stop()
        if l: h.tx(F0 + 3.5e3, l[0], W[k] * .9 * 10 ** (l[1] / 20))
        r.standby(); r.rx(); r.cmd("e", 0); time.sleep(.03); c0 = int.from_bytes(r.rd(0x74D, 2), "big"); a = r.capture(0x795, 2, 5000)[0].astype(np.uint8); s = np.mean([r.rd(0x773)[0] > 1 for _ in range(40)]); c = int.from_bytes(r.rd(0x74D, 2), "big") - c0; D.setdefault((k, l), []).append((a, s, c))
    r.cmd("e", 1); h.stop()
for k in ["nothing"] + list(W):
    for l in [None] + LV:
        if (k, l) not in D: continue
        a = np.concatenate([x[0] for x in D[k, l]]); q = np.percentile(a[:, 0], [5, 25, 50, 75, 95]); hi = np.bincount(a[:, 1], minlength=4)[:6] / len(a); v = a[:, 1].astype(int) * 256 + a[:, 0]; print("%-11s %-10s 0795: 5/25/50/75/95 %% %s | 0796 shares %s | both as one number, median %d | preamble state %.2f, counter +%d" % (k, "" if l is None else "%d%+d dB" % l, " ".join("%3d" % x for x in q), " ".join("%.2f" % x for x in hi), np.median(v), np.mean([x[1] for x in D[k, l]]), sum(x[2] for x in D[k, l])))
