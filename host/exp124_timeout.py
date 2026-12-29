"""Why does the repeater of exp120 stop with a timeout (flag 0x0200)? One program, different orders of good (g) and bad (b) packets and different limits for the answer (SetTx parameter);
0x058a/0x058b and the radio mode are read during the run, which gives the time of the timeout after the start of the last answer.
Result: the log of the program at 0x0380 to 0x0385 overwrote RAM that the ROM uses for transmission. With the log at 0x0350 no timeout is left. The radio is stopped after 0.15 s of transmission."""
import sys, time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp47_replay import FILE
import patch
from exp111_repeater import F, FS, M, setup
from exp120_crc_repeater import build, spoil
if __name__ == "__main__":
    y = np.load(FILE); bad = spoil(y); gap = np.zeros(340000); W = build(); P = (len(y) + len(gap)) / 4e3; print("packet period %.1f ms" % P)
    with SX() as r, HackRF(fs=FS) as h:
        r.cmd("N", 0); r.init(F); r.cmd("f", 8000000); patch.load(r, W, run=False)
        for q in ("gbb", "gb", "gbbb", "g", "gbb", "gggggb", "bbbbbg"):
            w = np.concatenate([np.r_[y if c == "g" else bad, gap] for c in q]); setup(r); r.wr(M, *([0] * 8)); r.wr(M + 2, 5); r.wr(M + 7, 1); r.wr(0x350, *([0] * 32)); r.x(0x9A, 0); time.sleep(.002); r.x(2, 3, 255)
            h.tx(F, 20, w); on = None; t0 = time.time(); S = []
            while time.time() - t0 < 1.8:
                x = r.rd(0x058A, 2); m = r.rd(M, 8); S.append((time.time() - t0, x[0], m[1], 5 - m[2], m[4], m[5], r.status() >> 4 & 7))
                on = (on or time.time()) if S[-1][-1] == 6 else None
                if on and time.time() - on > .15: r.standby(); print("STOPPED: transmitting too long"); break
            h.stop(); S = np.array(S); on = np.flatnonzero(S[:, 1].astype(int) & 2); ch = [] if len(q) > 1 else [i for i in range(1, len(S)) if (S[i, 2:] != S[i - 1, 2:]).any()]
            print("%-7s ring %s | timeout at %s ms\n     time ms: seen, answers, tx events, back, mode: %s" % (q, r.rd(0x350, min(m[1], 32)).hex(" "), "%.0f" % (S[on[0], 0] * 1e3) if len(on) else "none", "  ".join("%.0f:%d,%d,%d,%d,%d" % (S[i, 0] * 1e3, *S[i, 2:]) for i in ch)), flush=True)
        r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
