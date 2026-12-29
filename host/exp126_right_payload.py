"""On the air: what does the repeater send for a good packet that follows bad ones, without and with the start of the packet (RAM 0x02a9) given to SetBufferBaseAddress from inside?
SetRx after each packet that is not answered was tried first: it does not bring the pointer back while receiving, and the old data still went out. The program waits 0.5 s before the answer so that the HackRF can
change to receiving; the recorded answer is then played back to the radio. One answer for each arming, 924 MHz, -9 dBm."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp47_replay import FILE
import patch
from exp111_repeater import F, FS, M, active, setup
from exp120_crc_repeater import build, spoil
if __name__ == "__main__":
    y = np.load(FILE); bad = spoil(y); gap = np.zeros(340000)
    with SX() as r, HackRF(fs=FS) as h:
        for base in (0, 1, 0, 1):
            for q in ("bg", "bbg"):
                r.cmd("N", 0); r.init(F); r.cmd("f", 8000000); patch.load(r, build(base, 500), run=False); setup(r); r.wr(M, *([0] * 8)); r.wr(M + 2, 1); r.wr(M + 7, 1); r.x(0x9A, 0); time.sleep(.002)
                h.tx(F, 20, np.concatenate([np.r_[y if c == "g" else bad, gap] for c in q] + [np.zeros(8000000)])); time.sleep(.139 * len(q) + .06); h.stop(); r.cmd("e", 0); z = h.rx(F - 7e5, int(.8 * FS), 24, 24); time.sleep(.05); m = r.rd(M, 8); st = r.status()
                f = np.fft.fftfreq(len(z), 1 / FS) - 7e5; Z = np.fft.fft(z); Z[np.abs(f) > 1e5] = 0; z = np.fft.ifft(Z) * np.exp(-2j * np.pi * 7e5 / FS * np.arange(len(z))); a, db = active(z); r.init(F)
                if len(a) < 20: print("own start %d %-4s no answer seen: counters %s status %02x" % (base, q, m.hex(" "), st), flush=True); continue
                rec = z[max(0, a[0] * 4000 - 8000):(a[-1] + 2) * 4000]; r.cmd("e", 1); setup(r); r.x(0, 0, 0, 0, 0, 0, 0); h.tx(F, 20, np.r_[rec * .9 / np.abs(rec).max(), np.zeros(200000)]); time.sleep(.6); h.stop(); s = r.x(0x10, read=7); b = r.x(0x13, read=3)
                print("own start %d %-4s seen %d bad %d | on the air %d ms, %.0f dB | played back: packets, CRC, header %s payload %r" % (base, q, m[1], m[6], len(a), db, [int.from_bytes(s[2 + 2 * i:4 + 2 * i], "big") for i in range(3)], bytes(r.x(0x1E, b[3], read=17)[-16:])), flush=True)
        r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
