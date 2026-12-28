"""Register 0x08BE in FSK receive: fast power reading. Does its ripple follow the offset of a received carrier? Radio only receives."""
import json
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6; N = 16384; out = []
def look(r):
    d, f = r.capture(0x8BE, 1, N); db = d[:, 0] / -2.0; x = 10 ** (db / 10)  # dBm in 0.5 dB steps, then power
    y = x / x.mean() - 1; p = np.abs(np.fft.rfft(y * np.hanning(N))) ** 2; p[:4] = 0; k = int(np.argmax(p))
    return dict(rate=f, db=float(db.mean()), sd=float(db.std()), peak=float(p[k] / np.median(p)), f=k * f / N)
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000); r.fsk(); r.rx()
    plan = [None, 0, 5e3, 10e3, 15e3, None, 20e3, 25e3, 30e3, 35e3, None, -10e3, -20e3, -30e3, 20e3, None]
    for t in plan:
        h.stop()
        if t is not None: h.tx(F0 + t, 20)
        for rep in range(2):
            v = look(r); v["tone"] = t; out.append(v); print("tone %-8s rate %.0f  %.1f dBm sd %.2f  peak %6.0fx at %6.0f Hz" % (t, v["rate"], v["db"], v["sd"], v["peak"], v["f"]), flush=True)
    h.stop()
    print("window register 089b =", r.rd(0x89B).hex(), " documented RSSI", r.rssi())
json.dump(out, open("../captures/exp03.json", "w"))
# the ripple may be aliased: test f = |f0 + tone| folded into 0..rate/2, one free parameter f0
g = np.array([(v["tone"], v["f"], v["rate"]) for v in out if v["tone"] is not None])
def fold(x, fs): x = np.abs(x) % fs; return np.minimum(x, fs - x)
c = np.arange(0, 110e3, 100); hit = lambda q: [int((np.abs(fold(z + q[:, 0], q[:, 2]) - q[:, 1]) < 600).sum()) for z in c]
h1 = hit(g); rng = np.random.default_rng(1)
null = [max(hit(np.c_[rng.permutation(g[:, 0]), g[:, 1:]])) for _ in range(200)]
print("folded model: best f0 %.0f Hz, %d of %d captures within 600 Hz; shuffled tones: at most %d" % (c[int(np.argmax(h1))], max(h1), len(g), max(null)))
