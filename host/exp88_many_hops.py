"""Many jumps in one LoRa packet from the SX1262: the frequency word written about every 4 ms over 8 channels of 200 kHz (919.4 to 920.8 MHz), -9 dBm, one packet of 52 ms.
HackRF: which channel is occupied when, and does anything else appear within +/-1.5 MHz? Within the agreed limits."""
import threading, time
import numpy as np
from hackrf import HackRF
from sx import SX, frf
from exp28_tx import F0
from exp47_replay import MSG
LO = 920.1e6; CH = 919.4e6 + 2e5 * np.array([3, 6, 0, 5, 2, 7, 1, 4]); B = 2048
with SX() as r, HackRF(fs=4e6) as h:
    r.init(F0); r.cmd("f", 8000000); W = [frf(c) for c in CH]
    for hop in (False, True):
        r.tx_setup(float(CH[0])); r.lora(7, 4); r.x(0x8C, 0, 8, 0, len(MSG), 1, 0); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, *MSG); r.x(8, 2, 1, 0, 0, 0, 0, 0, 0); o = {}
        t = threading.Thread(target=lambda: o.update(z=h.rx(LO, 2400000, 24, 20))); t.start(); time.sleep(.28); r.x(0x83, 0, 0x25, 0x80); a = time.perf_counter(); k = 1
        while hop and time.perf_counter() - a < .048:
            if time.perf_counter() - a > .004 * k: r.wr(0x88B, *W[k % 8]); k += 1
        time.sleep(.09 if hop else .13); irq = r.x(0x12, read=3).hex(); r.standby(); t.join(); z = o["z"]; q = len(z) // B; S = np.abs(np.fft.fft(z[:q * B].reshape(q, B) * np.hanning(B), axis=1)) ** 2; f = np.fft.fftfreq(B, 1 / 4e6) + LO
        P = np.array([S[:, np.abs(f - c - 4e3) < 7.5e4].sum(1) for c in np.sort(CH)]); tot = P.max(0); on = np.flatnonzero(tot > 30 * np.median(tot)); seq = P[:, on].argmax(0); run = [(int(s), round(len(g) * B / 4e3, 1)) for g in np.split(seq, np.flatnonzero(np.diff(seq)) + 1) for s in [g[0]]]
        X = S[on].mean(0) / S[np.setdiff1d(np.arange(q), on)].mean(0); out = (np.abs(f - 920.1e6) > 9.5e5) & (np.abs(f - 920.1e6) < 1.5e6); print("%s: irq %s, on air %.1f ms, (channel, ms): %s\n   strongest outside the channels: %.1f dB over noise, inside %.1f dB" % ("hopping" if hop else "fixed", irq, len(on) * B / 4e3, run, 10 * np.log10(X[out].max()), 10 * np.log10(X[(np.abs(f - 920.1e6) < 8e5) & (np.abs(f - LO) > 3e4)].max())), flush=True)
    print("order asked:", [int(round((c - 919.4e6) / 2e5)) for c in CH])
