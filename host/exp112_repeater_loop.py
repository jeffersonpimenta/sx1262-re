"""The repeater of exp111 without the waiting time and going back to receive by itself: receive, change, transmit, receive ... with no SPI command. The interrupt flags at 0x058b (bit 1 RxDone,
bit 0 TxDone) are read at about 100 k/s over SPI meanwhile, which gives the time from the end of a packet to the answer: RxDone to TxDone minus 51.456 ms, the calculated length of the packet.
Then: level of the answer with pin 38 of the board (receive path) left on, as it must be when no host switches it. At most 5 transmissions for each arming."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp47_replay import FILE
import patch
from asm816 import *
from exp111_repeater import ALL, DISPATCH, F, FS, M, RX, active, install, program, rom_command, setup
TX = 0x1A69; AIR = 51.456
def point(label): return [ptr(0, 0x0093), (label, "hi"), st("r3", 0, 0), (label, "lo"), st("r3", 0, 1)]
def link(src, base):
    """the assembler with the high or low byte of a label as an immediate for r3"""
    flat = []
    def walk(q):
        for t in q: walk(t) if isinstance(t, list) else flat.append(t)
    walk(src); lab, pc = {}, base
    for t in flat:
        if isinstance(t, str): lab[t.rstrip(":")] = pc
        else: pc += 1
    return assemble([imm("move", "r3", lab[t[0]] >> 8 if t[1] == "hi" else lab[t[0]] & 255) if isinstance(t, tuple) and t[1] in ("hi", "lo") else t for t in flat], base)
def loop():
    inc = lambda k: [ptr(0, M), ld("a", 0, k), reg("inc", "a", "a"), st("a", 0, k)]
    save, back = [push(x) for x in ALL], [[pop(x) for x in ALL[::-1]], RET]
    return ["rx:", save, ptr(1, 0x0773), ld("r3", 1), push("r3"), j("call", RX), pop("r3"), imm("cmp", "r3", 1), j("nz", "end"), inc(1),
            ld("r3", 0, 2), imm("cmp", "r3", 0), j("z", "end"), reg("dec", "r3", "r3"), st("r3", 0, 2), ptr(0, 0x0400), imm("move", "a", ord("S")), st("a", 0, 0), rom_command(3, 0, 0x19, 0), point("tx"), "end:", back,
            "tx:", save, inc(4), j("call", TX), ptr(0, 0x0093), ld("a", 0, 0), j("nz", "end2"), rom_command(2, 255, 255, 255), point("rx"), inc(5), "end2:", back]
def build(): n = len(commands(None, install(0, 0))); return commands(None, install(0x8000 + n, 0)) + link(loop(), 0x8000 + n)
if __name__ == "__main__":
    y = np.load(FILE); w = np.r_[y, np.zeros(400000)]
    with SX() as r, HackRF(fs=FS) as h:
        r.cmd("N", 0); r.init(F); r.cmd("f", 8000000); W = build(); print(len(W), "words"); patch.load(r, W, run=False); print("packet from the HackRF every %.1f ms" % (len(w) / 4e3)); D = []
        for run in range(4):
            setup(r); r.wr(M, *([0] * 8)); r.wr(M + 2, 5); h.tx(F, 20, w); r.x(0x9A, 0); time.sleep(.002); r.x(2, 3, 255); r.cmd("N", 1)
            x, rate = r.capture(0x058B, 1, 100000); r.cmd("N", 0); h.stop(); x = x[:, 0]; ed = lambda b: np.flatnonzero(np.diff((x >> b & 1).astype(int)) == 1) / rate * 1e3
            print("run %d: %.0f k reads/s | packets, left, tx events, back to receive: %s | RxDone at %s ms, TxDone at %s ms | irq %s status %02x" % (run, rate / 1e3, r.rd(M + 1, 5).hex(" "), ed(1).round(2), ed(0).round(2), r.x(0x12, read=3)[2:].hex(), r.status()), flush=True)
            if len(ed(1)) and len(ed(0)): D.append(ed(0)[0] - ed(1)[0] - AIR)
        print("end of packet to start of answer, ms:", np.round(D, 3))
        r.init(F); patch.load(r, program(500), run=False); w = np.r_[np.zeros(400000), y, np.zeros(8000000)]
        for e in (0, 1, 0, 1):
            setup(r); r.wr(M, 0, 0, 1, 0); r.x(0x9A, 0); time.sleep(.002); h.tx(F, 20, w); time.sleep(.18); h.stop(); r.cmd("e", e); z = h.rx(F - 7e5, int(.7 * FS), 24, 16); time.sleep(.05)
            f = np.fft.fftfreq(len(z), 1 / FS) - 7e5; Z = np.fft.fft(z); Z[np.abs(f) > 1e5] = 0; z = np.fft.ifft(Z); a, db = active(z); print("pin 38 = %d during the answer: level %.1f dBFS, %d ms" % (e, 10 * np.log10(np.median(np.abs(z[a[0] * 4000:a[-1] * 4000]) ** 2)) if len(a) > 20 else -999, len(a)), flush=True)
        r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
