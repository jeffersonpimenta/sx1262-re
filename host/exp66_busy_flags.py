"""0x0587 = 0x41 and 0x4f in LoRa receive: BUSY was active only with packets (exp60). For what share of the time is it high, for how long, against packets, a wrong
sync word, endless up-chirps and noise? Many short looks at random times; the period is 83.7 ms, states: preamble 7.3, sync word 2.0, payload 39.3 ms (exp48)."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, FILE
from exp44_wave import up
rng = np.random.default_rng(2); import time
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); y = np.load(FILE); w = np.r_[y, np.zeros(120000)]; print("period %.1f ms, looks of 35 us" % (len(w) / 4e3))
    for kind, wave, sync in (("noise", None, None), ("packets", w, None), ("wrong sync word", w, (0x34, 0x44)), ("endless up-chirps", up * .3, None)):
        h.stop()
        if wave is not None: h.tx(F0, 20, wave)
        listen(r); r.x(8, 0, 0, 0, 0, 0, 0, 0, 0)
        if sync: r.standby(); r.wr(0x740, *sync); r.rx()
        else: r.standby(); r.wr(0x740, 0x14, 0x24); r.rx()
        o = []
        for v in (0x41, 0x4F, 0x40, 0x4C):
            m = []
            for _ in range(260): d, fs = r.logic(4096, 0x587, v); m.append((d[:, 1].mean(), np.count_nonzero(np.diff(d[:, 1].astype(int))), d[:, 0].mean(), d[:, 2].mean())); time.sleep(rng.uniform(0, .004))
            m = np.array(m); o.append("%02x: BUSY high %.3f, looks with a change %d, DIO1 %.2f MISO %.2f" % (v, m[:, 0].mean(), (m[:, 1] > 0).sum(), m[:, 2].mean(), m[:, 3].mean()))
        print("%-18s" % kind, " | ".join(o), flush=True)
    h.stop()
