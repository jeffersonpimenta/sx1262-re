"""Do the LoRa findings hold at other settings than SF7, 125 kHz? State register 0x0773, live signal to noise 0x0795 and the counter 0x074d with packets of SF9 and SF10 at 250 and
500 kHz (sent by the radio at -9 dBm, 921 MHz, played back by the HackRF)."""
import threading, time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp47_replay import MSG
F = 921e6; LO = 920.2e6; FS = 4e6; s8 = lambda v: v - 256 * (v > 127)
def setp(r, sf, bw): r.x(0x8A, 1); r.x(0x8B, sf, bw, 1, 0); r.x(0x8C, 0, 8, 0, len(MSG), 1, 0)
with SX() as r, HackRF(fs=FS) as h:
    r.init(F); r.cmd("f", 8000000)
    for sf, bw, k in ((7, 5, 250), (9, 5, 250), (9, 6, 500), (10, 6, 500), (5, 4, 125)):
        r.tx_setup(F); setp(r, sf, bw); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, *MSG); o = {}
        t = threading.Thread(target=lambda: o.update(z=h.rx(LO, int(.42 * FS), 24, 24))); t.start(); time.sleep(.25); r.x(0x83, 0, 0x28, 0); time.sleep(.15); r.standby(); t.join(); z = o["z"]; Z = np.fft.fft(z); f = np.fft.fftfreq(len(z), 1 / FS); Z[(f < 4.5e5) | (f > 1.15e6)] = 0; z = np.fft.ifft(Z); p = np.convolve(np.abs(z) ** 2, np.ones(400) / 400, "same"); on = np.flatnonzero(p > .25 * np.percentile(p, 95)); y = z[max(0, on[0] - 800):on[-1] + 800]; w = np.r_[y * .9 / np.abs(y).max(), np.zeros(120000)]; T = 2**sf / k; h.tx(LO, 10, w); r.standby(); setp(r, sf, bw); r.x(8, 3, 0xFF, 0, 0, 0, 0, 0, 0); r.x(0, 0, 0, 0, 0, 0, 0); r.rx(); c0 = int.from_bytes(r.rd(0x74D, 2), "big"); r.cmd("e", 0); live = []; pk = []; a = time.time()
        while time.time() - a < 2:
            b = r.rd(0x773)[0]; v = r.rd(0x795)[0]
            if b == 5 and r.rd(0x773)[0] == 5: live.append(s8(v) / 4)
            if r.x(0x12, read=3)[3] & 2: r.x(2, 3, 0xFF); pk.append(s8(r.x(0x14, read=4)[3]) / 4)
        c1 = int.from_bytes(r.rd(0x74D, 2), "big"); d, rate = r.capture(0x773, 1, 16000); d = d.reshape(-1).astype(int); j = np.r_[0, np.flatnonzero(np.diff(d)) + 1, len(d)]; run = [(int(d[u]), round(float((e - u) / rate * 1e3), 1)) for u, e in zip(j[:-1], j[1:])][:7]; h.stop()
        print("SF%d %d kHz (symbol %.2f ms): %d packets, SnrPkt %.1f, 0x0795 in payload %.1f dB (%d reads), counter +%d | states (value, ms) %s" % (sf, k, T, len(pk), np.median(pk) if pk else np.nan, np.median(live) if live else np.nan, len(live), c1 - c0, run), flush=True)
    r.cmd("e", 1)
