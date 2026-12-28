"""Does the phase follow the frequency writes? A known random phase walk at constant power, then with power steps. 125 k steps/s."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0, FS, record, active
F1 = 920.2e6; RATE = 125e3
rng = np.random.default_rng(2)
with SX() as r, HackRF(fs=FS) as h:
    r.init(F0); r.cmd("f", 16000000)
    for name, dev, code in (("slow walk, +/-5 kHz", 5e3, 8), ("+/-20 kHz", 20e3, 8), ("+/-60 kHz", 60e3, 8), ("+/-20 kHz with power steps", 20e3, None)):
        n = 2500; f = np.round(rng.uniform(-dev, dev, n) / (32e6 / 2**25)) * (32e6 / 2**25); f[:50] = f[-50:] = 0; c = np.full(n, code) if code is not None else np.repeat(rng.integers(4, 13, n // 5), 5)
        r.tx_setup(F0); r.freq(F1); r.polar_load(F1 + f, c); z, st = record(h, lambda: r.polar_fire(RATE), vga=20); z = z * np.exp(-2j * np.pi * (F1 - F0) / 1e6 * np.arange(len(z))); a = active(z)
        t = np.arange(n * 8) / 1e6; ph = np.interp(t, np.arange(n + 1) / RATE, np.r_[0, np.cumsum(f) / RATE]) * 2 * np.pi; best = (9e9,)
        for k in range(a[0] - 200, a[0] + 900):
            e = np.unwrap(np.angle(z[k:k + len(ph)] * np.exp(-1j * ph)))[::8]; x = np.arange(len(e)); q = np.polyfit(x, e, 1); best = min(best, ((e - np.polyval(q, x)).std(), k - a[0], q[0] / 8 * 1e6 / 2 / np.pi))
        print("%s: %s | phase error %.1f degrees rms, start %d us, offset %.0f Hz" % (name, st, np.degrees(best[0]), best[1], best[2]), flush=True); np.save("../captures/exp34_%d_%s.npy" % (dev / 1e3, code), z[a[0] - 500:a[1] + 500])
