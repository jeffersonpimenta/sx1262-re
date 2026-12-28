"""The same for FSK: one packet from the SX1262 (50 kb/s, 25 kHz deviation, 64 bytes, -9 dBm), recorded and played back by the HackRF. Which registers of
0x0580 to 0x08c0 change with the packet? Synchronous reads are not possible, so compare the set of values with packets, without, and with a carrier."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0, FS, record, active
MSG = bytes((37 * i + 11) & 255 for i in range(64)); SYNC = bytes.fromhex("2dd4a55a")
def setup(r): r.fsk(50000, 25000, 0x0A); r.x(0x8C, 0, 64, 0x05, 32, 0, 0, len(MSG), 1, 0); r.wr(0x6C0, *SYNC)
def runs(d, rate, top=14): j = np.r_[0, np.flatnonzero(np.diff(d.astype(int))) + 1, len(d)]; return [(int(d[a]), round(float((b - a) / rate * 1e3), 2)) for a, b in zip(j[:-1], j[1:])][:top]
with SX() as r:
    r.init(F0); r.cmd("f", 16000000)
    with HackRF(fs=FS) as h:
        r.tx_setup(F0); setup(r); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, *MSG); r.x(8, 2, 1, 0, 0, 0, 0, 0, 0)
        def go(): r.x(0x83, 0, 0x19, 0); time.sleep(.12); i = r.x(0x12, read=3).hex(); r.standby(); return i
        z, irq = record(h, go, vga=20); a = active(z); print("sent: irq", irq, "on air %.1f ms" % ((a[1] - a[0]) / 1e3)); x = z[a[0] - 500:a[1] + 500]
    N = len(x); X = np.fft.fft(x); f = np.fft.fftfreq(N, 1e-6); X[np.abs(f) > 90e3] = 0; Y = np.zeros(4 * N, complex); Y[:N // 2] = X[:N // 2]; Y[-(N // 2):] = X[-(N // 2):]; y = np.fft.ifft(Y); y *= .9 / np.abs(y).max(); w = np.r_[y, np.zeros(40000)]; per = len(w) / 4e6; np.save("../captures/fsk_packet.npy", y.astype(np.complex64))
    with HackRF() as h:
        V = {}
        for name, wave in (("none", None), ("carrier", np.ones(4096, complex) * .6), ("packets", w)):
            h.stop()
            if wave is not None: h.tx(F0, 20, wave)
            r.standby(); setup(r); r.x(8, 3, 0xFF, 0, 0, 0, 0, 0, 0); r.x(2, 3, 0xFF); r.x(0, 0, 0, 0, 0, 0, 0); r.rx(); V[name] = np.array([list(r.rd(0x580, 0x340)) for _ in range(60)]); t = time.time(); time.sleep(.5)
            print(name, "irq", r.x(0x12, read=3).hex(), "GetStats", r.x(0x10, read=7).hex(), "| period %.1f ms" % (per * 1e3), flush=True)
        b = r.x(0x13, read=3); p = r.x(0x1E, b[3], read=1 + len(MSG))[-len(MSG):]; print("payload right:", p == MSG)
        cand = [a for a in range(0x340) if set(V["packets"][:, a]) - set(V["none"][:, a]) - set(V["carrier"][:, a]) and not 0x819 - 0x580 <= a <= 0x81C - 0x580]
        for a in cand[:24]: v = V["packets"][:, a]; d, rate = r.capture(0x580 + a, 1, 5000); d = d.reshape(-1).astype(np.uint8); g = runs(d, rate); print("  %03x none %s | course %s%s" % (0x580 + a, sorted(set(V["none"][:, a].tolist()))[:5], g[:12], " ..." if len(g) > 12 else ""), flush=True)
        h.stop()
