"""Does 0x074d:0x074e follow the carrier offset of a LoRa preamble (exp44 suggested about 16 per bin)? Each offset 8 times, shuffled, receive restarted each time.
Alternatives: it holds the timing of the symbol window, random at each start; or it moves with time. Also: which registers tell preamble from other signals?"""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp44_wave import up, F0
OFF = np.arange(-20, 21, 5) * 1e3; rng = np.random.default_rng(4)
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000); r.lora(7, 4); G = {o: [] for o in OFF}; T = []
    for o in np.concatenate([rng.permutation(OFF) for _ in range(8)]):
        h.stop(); h.tx(F0 + 3.5e3 + o, 20, up * .3); r.standby(); r.rx(); x = []
        for _ in range(12): b = r.rd(0x74A, 5); x.append((b[3] << 8 | b[4], b[0])); 
        G[o].append(np.array(x))
    print("offset kHz | first value of each start | spread within a start | 074a")
    for o in OFF: g = np.array(G[o]); print("%+5.0f | %s | %s" % (o / 1e3, " ".join("%4d" % v for v in g[:, 0, 0]), " ".join("%4d" % v for v in np.ptp(g[:, :, 0], axis=1))))
    x = np.repeat(OFF, 8); y = np.array([g[0, 0] for o in OFF for g in G[o]], float); print("range of values %d to %d; linear correlation with offset %.3f" % (y.min(), y.max(), np.corrcoef(x, y)[0, 1]))
    best = max(((abs(np.exp(2j * np.pi * (y / M - s * x / 976.5625 / 128)).mean()), M, s) for M in (512, 1024, 2048, 4096) for s in np.arange(-4, 4.01, .25)), key=lambda q: q[0]); print("as a circular value: agreement %.2f with modulus %d and %.2f turns per 125 kHz (chance about %.2f for one try, higher as the best of 132)" % (*best, 1 / np.sqrt(len(x))))
    h.stop(); h.tx(F0 + 3.5e3, 20, up * .3); r.standby(); r.rx(); d, rate = r.capture(0x74D, 2, 4000); v = d[:, 0].astype(int) << 8 | d[:, 1]; j = np.flatnonzero(np.diff(v)); print("fast capture %.0f reads/s: %d distinct values, changes %d, first values %s, median time between changes %.2f ms" % (rate, len(set(v.tolist())), len(j), [int(v[0])] + v[j[:14] + 1].tolist(), np.median(np.diff(j)) / rate * 1e3 if len(j) > 1 else -1))
    h.stop()
