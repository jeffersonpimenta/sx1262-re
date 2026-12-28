"""A real LoRa packet without writing an encoder: the SX1262 sends one packet (16 bytes, SF7, 125 kHz, -9 dBm), the HackRF records it and plays it back to the
same radio. Then: is it received, and what do the undocumented registers show during a packet? python exp47_replay.py [make]"""
import sys, time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0, FS, record, active
MSG = b"sx1262-re test 1"; FILE = "../captures/lora_packet.npy"
def make(r):
    with HackRF(fs=FS) as h:
        r.tx_setup(F0); r.lora(7, 4); r.x(0x8C, 0, 8, 0, len(MSG), 1, 0); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, *MSG); r.x(0x08, 2, 1, 0, 0, 0, 0, 0, 0)
        def go(): r.x(0x83, 0, 0x25, 0x80); time.sleep(.17); i = r.x(0x12, read=3).hex(); r.standby(); return i     # the radio itself stops after 150 ms
        z, irq = record(h, go, sec=.6, vga=20); a = active(z); print("sent: irq", irq, "| on air %.1f ms, %.0f dB over noise" % ((a[1] - a[0]) / 1e3, a[2] - a[3])); x = z[a[0] - 1000:a[1] + 1000]
    N = len(x) // 100 * 100; X = np.fft.fft(x[:N]); f = np.fft.fftfreq(N, 1e-6); X[np.abs(f) > 90e3] = 0; Y = np.zeros(4 * N, complex); Y[:N // 2] = X[:N // 2]; Y[-N // 2:] = X[-N // 2:]; y = np.fft.ifft(Y); y *= .9 / np.abs(y).max(); np.save(FILE, y.astype(np.complex64))
def listen(r, n=0):
    r.standby(); r.lora(7, 4); r.x(0x08, 3, 0xFF, 0, 0, 0, 0, 0, 0); r.x(0, 0, 0, 0, 0, 0, 0); r.x(2, 3, 0xFF); r.rx()
def stats(r): x = r.x(0x10, read=7); return [int.from_bytes(x[2 + 2 * i:4 + 2 * i], "big") for i in range(3)]
if __name__ == "__main__":
    with SX() as r:
        r.init(F0); r.cmd("f", 16000000)
        if "make" in sys.argv: make(r)
        y = np.load(FILE); w = np.r_[y, np.zeros(120000)]; per = len(w) / 4e6; print("replay every %.1f ms" % (per * 1e3))
        with HackRF() as h:
            for off in (0, 5e3, -5e3, 15e3):
                h.stop(); h.tx(F0 + off, 20, w); listen(r); c = int.from_bytes(r.rd(0x74D, 2), "big"); time.sleep(1.5); s = stats(r); b = r.x(0x13, read=3); p = r.x(0x1E, b[3], read=1 + len(MSG))[-len(MSG):]; q = r.x(0x14, read=4)
                print("offset %+.0f kHz: packets, CRC, header %s of about %d | preamble counter +%d | payload %r | packet status %s | 0x076b-d %s" % (off / 1e3, s, 1.5 / per, int.from_bytes(r.rd(0x74D, 2), "big") - c, p, q[2:].hex(), r.rd(0x76B, 3).hex()), flush=True)
            h.stop()
