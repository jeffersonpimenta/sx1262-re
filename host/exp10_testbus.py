"""0x0587: what each of the 256 values puts on DIO1, BUSY and MISO, in FSK receive. The HackRF listens, to make sure that nothing is transmitted."""
import collections, json, time
import numpy as np
from hackrf import HackRF
from sx import SX
def sig(x, f):
    if x.min() == x.max(): return "const%d" % x[0]
    e = np.count_nonzero(np.diff(x.astype(int))); y = x - x.mean(); p = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2; p[:2] = 0; k = int(np.argmax(p))
    return "%.2fMHz line %.2f duty %.2f edges %.1fM/s" % (k * f / len(x) / 1e6, p[max(0, k - 2):k + 3].sum() / p.sum(), x.mean(), e * f / len(x) / 1e6)
res = {}; pw = {}
with SX() as r, HackRF() as h:
    r.init(916e6); r.cmd("f", 16000000); r.fsk(); r.rx(); h.listen(916.5e6, 16, 16)
    def power(): x = h.fresh(0); return float(10 * np.log10(np.mean(np.abs(x - x.mean()) ** 2)))
    base = [power() for _ in range(20)]; print("HackRF background %.1f to %.1f dBFS" % (min(base), max(base)))
    for v in range(256):
        d, f = r.logic(8192, 0x587, v); res[v] = [sig(d[:, i], f) for i in range(3)]; pw[v] = power()
        st = r.status()
        if st >> 4 & 7 != 5: print("%02x left mode %02x" % (v, st)); r.init(916e6); r.cmd("f", 16000000); r.fsk(); r.rx()
    print("sample rate %.2f MHz; HackRF max during sweep %.1f dBFS at %02x" % (f / 1e6, max(pw.values()), max(pw, key=pw.get)))
for v in range(16): print("%02x" % v, " | ".join(res[v]))
g = collections.defaultdict(list)
for v in range(256): g[tuple(x.split(" edges")[0][:12] if "const" not in x else x for x in res[v])].append("%02x" % v)
for k, l in g.items(): print(len(l), k, " ".join(l[:24]))
json.dump({"%02x" % k: v for k, v in res.items()}, open("../captures/exp10.json", "w"))
