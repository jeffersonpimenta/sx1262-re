"""exp89 left one odd point: shift 0.0 ms gave 7 of 16 while both neighbours gave 16 of 16. Chance, or a real narrow bad spot? Shifts from -0.6 to +0.6 ms in 0.1 ms steps,
random order, many short runs. Then the jump every symbol with the shift varied, to see whether 41 of 55 can be improved."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp89_hop_core import wave, run
rng = np.random.default_rng(17); same = np.arange(8)
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000)
    for T, N, S, tot in ((4e-3, 8, np.arange(-6, 7) / 1e4, 26), (1.024e-3, 32, np.arange(-9, 4, 2) / 1e4, 20)):
        h.stop(); h.tx(F0, 26, wave(T, N)); D = {s: [0, 0, 0] for s in S}; t0 = time.time()
        while time.time() - t0 < tot:
            for s in rng.permutation(S): g, k = run(r, T, N, s, same, .45); D[s][0] += g; D[s][1] += k; D[s][2] += g < .7 * k
        print("jump every %.3f ms: " % (T * 1e3) + "  ".join("%+.1f: %d/%d (%d bad runs)" % (s * 1e3, *D[s]) for s in S), flush=True)
    h.stop()
