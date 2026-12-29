"""A program that stays in the radio's own processor while it receives. It logs every change of the LoRa receiver state (0x0773) with a time stamp to a ring in RAM until the host
sets a flag. Questions: does SPI register access work meanwhile (BUSY ignored, firmware command N)? Do interrupts still work (receive timeout, DIO1)? Are packets still received,
compared with the same time without the program (alternating)? The HackRF replays the packet of exp47; the radio does not transmit."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, stats, FILE
import patch
from asm816 import *
M, B = 0x0340, 0x0380      # not 0x0400: that is the packet buffer
KEEP = ["i2l", "i2h", "ipl", "iph"]
def resident(irq):
    """RAM M+1: running counter; M+7: stop flag; M+8: write place in the ring; M+9: status register at the start; ring entries: state, 24 bit count of turns, high byte first"""
    return [[push(x) for x in KEEP], ptr(1, 0x0773), ptr(2, M), ptr(0, B), [imm("move", x, 0) for x in ("r0", "r1", "r2", "ipl")],
            st("stat", 2, 9), imm("or_", "stat", 0x20) if irq else NOP,
            "T%d:" % irq, ld("r3", 1), reg("cmp", "a", "r3", "ipl"), j("z", "same%d" % irq), reg("move", "ipl", "r3"),
            [[st(x, 0), reg("inc", "i0l", "i0l")] for x in ("r3", "r2", "r1", "r0")], imm("or_", "i0l", 0x80), st("i0l", 2, 8),
            "same%d:" % irq, reg("inc", "r0", "r0"), reg("incc", "r1", "r1"), reg("incc", "r2", "r2"), st("r1", 2, 1), ld("a", 2, 7), j("z", "T%d" % irq),
            [pop(x) for x in KEEP[::-1]], ret()]
def start(r, p=1): r.wr(M, *([0] * 16)); r.wr(B, *([0] * 128)); r.x(0x99 + p, 0); r.cmd("N", 1)
def stop(r):
    r.wr(M + 7, 1); time.sleep(.005); r.cmd("N", 0)
    if "busy=1" in r.cmd("p"): raise RuntimeError("the program does not stop")
W = commands(None, resident(0), resident(1))
if __name__ == "__main__":
  y = np.load(FILE); w = np.r_[y, np.zeros(120000)]; per = len(w) / 4e6
  with SX() as r:
      r.cmd("N", 0); r.init(F0); r.cmd("f", 8000000); patch.load(r, W, run=False)
      print("1. SPI while the program runs (standby, no signal)"); start(r); print("  ", r.cmd("p")); v = [r.rd(0x320, 15) for _ in range(500)]; c = [r.rd(M + 1)[0] for _ in range(50)]
      bad = 0
      for k in range(500): r.wr(0x0360, k & 255); bad += r.rd(0x0360)[0] != k & 255
      print("   version read right %d of 500; write and read back wrong %d of 500; counter values seen %d of 50" % (v.count(b"SX1261 V2D 2D02"), bad, len(set(c))), r.cmd("p")); stop(r); print("   stopped: status %02x errors %04x" % (r.status(), r.errors()))
      print("2. receive timeout of 100 ms while the program runs"); r.standby(); r.lora(); r.x(8, 2, 0, 2, 0, 0, 0, 0, 0); r.x(2, 3, 255)
      for prog in (0, 1, 2):
          r.standby(); r.x(2, 3, 255); r.x(0x82, 0, 0x19, 0); t = time.perf_counter()
          if prog: start(r, prog)
          d = None
          while time.perf_counter() - t < .4:
              if "dio1=1" in r.cmd("p"): d = time.perf_counter() - t; break
          b = r.cmd("p")
          if prog: stop(r)
          print("   program %d: DIO1 high after %s ms (%s); irq %s status %02x" % (prog, d and round(d * 1e3, 1), b, r.x(0x12, read=3)[2:].hex(), r.status()))
      print("3. packets"); r.x(2, 3, 255); N = [[], [], []]
      with HackRF() as h:
          h.tx(F0, 20, w)
          for k in range(12):
              p = k % 3; listen(r); a = time.perf_counter()
              if p: start(r, p); time.sleep(2 - (time.perf_counter() - a)); stop(r)
              else: time.sleep(2 - (time.perf_counter() - a))
              N[p].append(stats(r))
          h.stop()
      print("   replay every %.1f ms, so about %d in 2 s" % (per * 1e3, 2 / per)); print("   [packets, CRC errors, header errors] without:", N[0]); print("   program 1:", N[1]); print("   program 2, interrupts on:", N[2])
      e = r.rd(B, 128); q = r.rd(M + 8)[0] - 128; print("   core status at the start %02x" % r.rd(M + 9)[0]); e = np.frombuffer(e[q:] + e[:q], np.uint8).reshape(-1, 4).astype(int); T = (e[:, 1] << 16 | e[:, 2] << 8 | e[:, 3]); n = 11 * 62.5e-9     # 11 instructions in a turn without a change
      print("   last state changes (state @ ms since the first shown):", " ".join("%d@%.2f" % (s, (t - T[0]) * n * 1e3) for s, t in zip(e[-24:, 0], T[-24:])))
      r.init(); print("after reset:", r.rd(0x320, 15), "status %02x errors %04x" % (r.status(), r.errors()))
