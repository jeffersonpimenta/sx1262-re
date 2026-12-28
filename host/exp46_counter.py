"""What does the counter 0x074d:0x074e count? Compared with GetStats (packets, CRC errors, header errors) and the interrupt flags, with no signal, a tone,
down-chirps and an endless preamble at two lengths of the timeout for sync; and what clears it. Receive only."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp44_wave import up, F0
def cnt(r): return int.from_bytes(r.rd(0x74D, 2), "big")
def stats(r): x = r.x(0x10, read=7); return [int.from_bytes(x[2 + 2 * i:4 + 2 * i], "big") for i in range(3)]
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000); r.lora(7, 4); r.x(0x08, 0x03, 0xFF, 0, 0, 0, 0, 0, 0)
    for name, w in (("nothing", None), ("tone", np.ones(4096, complex)), ("down-chirps", up.conj()), ("up-chirps", up), ("up-chirps weak", up * .03)):
        h.stop(); 
        if w is not None: h.tx(F0 + 3.5e3, 20, w * .3)
        r.standby(); r.x(0x00, 0, 0, 0, 0, 0, 0); r.x(0x02, 0x03, 0xFF); r.rx(); a = cnt(r); t0 = time.time(); time.sleep(1.5); b = cnt(r); dt = time.time() - t0; print("%-15s counter +%d in %.2f s (%.1f ms each) | GetStats packets, CRC, header %s | irq %s" % (name, b - a, dt, dt / max(1, b - a) * 1e3, stats(r), r.x(0x12, read=3)[2:].hex()), flush=True)
    c = [("before", cnt(r))]; h.stop()
    for name, f in (("ResetStats", lambda: r.x(0, 0, 0, 0, 0, 0, 0)), ("standby", r.standby), ("receive", r.rx), ("set to 0 by writing", lambda: (r.standby(), r.wr(0x74D, 0, 0)))): f(); c.append((name, cnt(r)))
    print("counter after", c)
    print("other registers of the group while a preamble is seen:"); h.tx(F0 + 3.5e3, 20, up * .3); r.standby(); r.rx()
    for a in (0x707, 0x709, 0x74A, 0x773, 0x795):
        d, rate = r.capture(a, 1, 8000); d = d.reshape(-1).astype(np.uint8); v, k = np.unique(d, return_counts=True); g = np.flatnonzero(np.diff(d.astype(int))); print("  %03x %d values, commonest %s, changes %.0f per second" % (a, len(v), [(int(v[i]), int(k[i])) for i in np.argsort(-k)[:6]], len(g) / len(d) * rate))
    h.stop()
