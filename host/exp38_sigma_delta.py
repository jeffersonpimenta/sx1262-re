"""Is 0x08f3 the sigma-delta output of the fractional divider? Prediction made before the run, from one value (916 MHz: mean 1.6): mean = frac(f / 32 MHz) + 1.
Also: the undocumented error bits 0x3000 of GetDeviceErrors, and the calibration word against temperature drift. Receive only."""
import numpy as np, time
from sx import SX
with SX() as r:
    r.init(916e6); r.cmd("f", 16000000); r.fsk(); E = []
    for f in (864e6, 866e6, 868e6, 872e6, 876e6, 880e6, 884e6, 888e6, 892e6, 895e6, 896e6, 915e6, 920e6, 433e6, 440e6, 470e6):
        r.standby(); r.freq(f); r.rx(); d = r.capture(0x8F3, 1, 12000)[0].reshape(-1).astype(np.uint8).astype(np.int8).astype(float); fr = f / 32e6 % 1; E.append((fr, d.mean()))
        print("%5.0f MHz  f/32M %.4f  frac %.4f  mean %.3f  values %s" % (f / 1e6, f / 32e6, fr, d.mean(), sorted(set(d.astype(int).tolist()))))
    E = np.array(E); print("mean - frac - 1: average %+.3f, largest %.3f | correlation of mean with frac %.4f" % ((E[:, 1] - E[:, 0] - 1).mean(), np.abs(E[:, 1] - E[:, 0] - 1).max(), np.corrcoef(E.T)[0, 1]))
    r.freq(916e6); raw = lambda: r.x(0x17, read=3).hex()
    for name, go in (("standby RC", r.standby), ("standby crystal", lambda: r.x(0x80, 1)), ("synthesizer", lambda: r.x(0xC1)), ("receive", r.rx), ("standby RC again", r.standby)):
        r.x(0x07, 0, 0); go(); time.sleep(.01); g = [raw() for _ in range(40)]; print("errors, raw reply, %-17s" % name, {k: g.count(k) for k in sorted(set(g))})
