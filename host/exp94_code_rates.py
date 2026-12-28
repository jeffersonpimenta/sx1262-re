"""Coding rates outside the datasheet for this chip: SetModulationParams takes 1 to 4 (4/5 to 4/8). What do 0 and 5 to 15 do? Time on air of a 32 byte packet, SF7, 125 kHz, -9 dBm,
921 MHz, and reception of the played back packet by the same radio (explicit header, so the receiver learns the rate from the packet). Radio timeout 160 ms."""
import threading, time
import numpy as np
from hackrf import HackRF
from sx import SX
MSG = bytes(range(65, 97)); F = 921e6; LO = 920.3e6; FS = 4e6
def setp(r, cr): r.x(0x8A, 1); r.x(0x8B, 7, 4, cr, 0); r.x(0x8C, 0, 8, 0, len(MSG), 1, 0)
def stats(r): x = r.x(0x10, read=7); return [int.from_bytes(x[2 + 2 * i:4 + 2 * i], "big") for i in range(3)]
with SX() as r, HackRF(fs=FS) as h:
    r.init(F); r.cmd("f", 8000000)
    for cr in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9):   # 5 to 7 are the documented long interleaver (datasheet table 13-49), found out after the run
        r.tx_setup(F); setp(r, cr); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, *MSG); r.x(8, 2, 1, 0, 0, 0, 0, 0, 0); o = {}
        t = threading.Thread(target=lambda: o.update(z=h.rx(LO, int(.45 * FS), 24, 24))); t.start(); time.sleep(.25); r.x(0x83, 0, 0x28, 0); time.sleep(.18); i = r.x(0x12, read=3).hex()[4:]; r.standby(); t.join(); z = o["z"]; N = len(z); Z = np.fft.fft(z); f = np.fft.fftfreq(N, 1 / FS); Z[(f < 5.5e5) | (f > 8.5e5)] = 0; z = np.fft.ifft(Z); p = np.convolve(np.abs(z) ** 2, np.ones(400) / 400, "same"); on = np.flatnonzero(p > .25 * np.percentile(p, 95)); ms = (on[-1] - on[0]) / 4e3; y = z[max(0, on[0] - 800):on[-1] + 800]; w = np.r_[y * .9 / np.abs(y).max(), np.zeros(60000)]
        h.tx(LO, 24, w); r.standby(); setp(r, 1); r.x(8, 3, 0xFF, 0, 0, 0, 0, 0, 0); r.x(0, 0, 0, 0, 0, 0, 0); r.x(2, 3, 0xFF); r.rx(); a = time.time(); time.sleep(1); s = stats(r); n = (time.time() - a) / (len(w) / FS); b = r.x(0x13, read=3); ok = r.x(0x1E, b[3], read=1 + len(MSG))[-len(MSG):] == MSG; h.stop()
        print("coding rate %d%s: irq %s, on air %.1f ms (%.2f symbols) | received %d, CRC %d, header %d of about %d%s" % (cr, "" if 1 <= cr <= 7 else " (undocumented)", i, ms, ms / 1.024, *s, n, ", payload right" if ok and s[0] else ""), flush=True)
