"""A repeater inside the radio: at the end of a received LoRa packet our routine changes the first byte of the packet in the buffer and calls the SetTx routine of the ROM; no SPI command
between reception and transmission. The routine waits 0.5 s first, only so that the HackRF can change from sending to receiving. Control: the same without our routine.
Limits: one transmission for each arming (counter in RAM), LoRa packet of 52 ms with a timeout of 100 ms, -9 dBm, 924 MHz. The recorded answer is played back to the radio to read it."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp47_replay import MSG, FILE
import patch
from asm816 import *
F = 924e6; FS = 4e6; M = 0x0340; RX, DISPATCH = 0x1492, 0x0035
ALL = ["stat", "a", "i0l", "i0h", "i1l", "i1h", "i2l", "i2h", "ipl", "iph", "r0", "r1", "r2", "r3"]
def wait(ms):    # 65536 turns of 3 instructions for each step of 12.3 ms, about
    return [] if not ms else [imm("move", "i2h", round(ms / 1e3 / (65536 * 2 / 16e6))), imm("move", "r0", 0), imm("move", "r1", 0), "W:", reg("dec", "r0", "r0"), j("nz", "W"), reg("dec", "r1", "r1"), j("nz", "W"), reg("dec", "i2h", "i2h"), j("nz", "W")]
def rom_command(index, *par): return [ptr(0, 0x009A), [[imm("move", "a", p), st("a", 0, k)] for k, p in enumerate(par)], imm("move", "r3", index), j("call", DISPATCH)]
def hook(ms):
    """RAM M: calls, M+1: packets seen, M+2: transmissions still allowed, M+3: result of SetTx"""
    inc = lambda k: [ptr(0, M), ld("a", 0, k), reg("inc", "a", "a"), st("a", 0, k)]
    return [[push(x) for x in ALL], ptr(1, 0x0773), ld("r3", 1), push("r3"), inc(0), j("call", RX), pop("r3"), imm("cmp", "r3", 1), j("nz", "end"), inc(1),
            ld("r3", 0, 2), imm("cmp", "r3", 0), j("z", "end"), reg("dec", "r3", "r3"), st("r3", 0, 2), ptr(0, 0x0400), imm("move", "a", ord("S")), st("a", 0, 0), wait(ms), rom_command(3, 0, 0x19, 0), ptr(0, M), st("r2", 0, 3),
            "end:", [pop(x) for x in ALL[::-1]], RET_IP]
RET_IP = RET
def install(a, rom): return [ptr(0, 0x0093), imm("move", "r3", a >> 8), st("r3", 0, 0), imm("move", "r3", a & 255), st("r3", 0, 1), ret()]
def program(ms): n = len(commands(None, install(0, RX))); return commands(None, install(0x8000 + n, RX)) + assemble(hook(ms), 0x8000 + n)
def setup(r):
    r.tx_setup(F); r.lora(7, 4); r.x(0x8C, 0, 8, 0, 16, 1, 0); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(8, 3, 0xFF, 0, 0, 0, 0, 0, 0); r.x(2, 3, 255); r.wr(0x400, *([0] * 256)); r.rx()
def active(z):
    p = np.add.reduceat(np.abs(z) ** 2, np.arange(0, len(z), 4000)); n = np.median(p); on = np.flatnonzero(p > 6 * n); return on, 10 * np.log10(p.max() / n)
if __name__ == "__main__":
    y = np.load(FILE); w = np.r_[np.zeros(400000), y, np.zeros(8000000)]
    with SX() as r, HackRF(fs=FS) as h:
        r.cmd("N", 0); r.init(F); r.cmd("f", 8000000); patch.load(r, program(500), run=False); rec = None
        for on in (0, 1, 1):
            h.stop(); setup(r); r.wr(M, 0, 0, 1, 0)
            if on: r.x(0x9A, 0); time.sleep(.002)
            h.tx(F, 20, w); time.sleep(.18); h.stop(); r.cmd("e", 0); z = h.rx(F - 7e5, int(.9 * FS), 24, 24); time.sleep(.05)
            f = np.fft.fftfreq(len(z), 1 / FS) - 7e5; Z = np.fft.fft(z); Z[np.abs(f) > 1e5] = 0; z = np.fft.ifft(Z) * np.exp(-2j * np.pi * 7e5 / FS * np.arange(len(z))); a, db = active(z)
            print("our routine %d: irq %s status %02x | calls, packets, transmissions left, SetTx result %s | on the air %d ms, %.0f dB | buffer %r" % (on, r.x(0x12, read=3)[2:].hex(), r.status(), r.rd(M, 4).hex(" "), len(a), db, r.rd(0x400, 16)), flush=True)
            if on and len(a) > 20: rec = z[max(0, a[0] * 4000 - 8000):(a[-1] + 2) * 4000]
        if rec is not None:
            r.init(F); setup(r); h.tx(F, 20, np.r_[rec * .9 / np.abs(rec).max(), np.zeros(200000)]); time.sleep(1); h.stop(); x = r.x(0x10, read=7); b = r.x(0x13, read=3)
            print("answer played back: packets, CRC, header errors", [int.from_bytes(x[2 + 2 * i:4 + 2 * i], "big") for i in range(3)], "payload", r.x(0x1E, b[3], read=17)[-16:], "sent by the HackRF:", MSG)
        r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
