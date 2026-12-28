"""Which registers hold the output power? (1) SetTxParams at several powers in standby, no transmission: what changes? (2) during a carrier at -9 dBm only:
which registers differ from standby? (3) those candidates lowered during a carrier: see exp31.
Part 1 needs SX.tx_setup without its power limit (standby only)."""
import sys
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0, FS, record, active
with SX() as r, HackRF(fs=FS) as h:
    r.init(F0); r.cmd("f", 16000000); D = {}
    for p in (-9, -8, -5, 0, 7, 14): r.tx_setup(F0, p); D[p] = r.rd(0, 0x1000)
    ch = [a for a in range(0x1000) if len({D[p][a] for p in D}) > 1 and not 0x819 <= a <= 0x81C]
    print("changed by SetTxParams in standby:"); [print("  %03x" % a, " ".join("%+d:%02x" % (p, D[p][a]) for p in D)) for a in ch]
    r.tx_setup(F0); s = r.rd(0, 0x1000); r.x(0xD1); t = r.rd(0x580, 0xA80); st = r.status(); r.standby(); print("during the carrier (status %02x) against standby:" % st)
    print("  ", " ".join("%03x:%02x>%02x" % (0x580 + i, s[0x580 + i], t[i]) for i in range(len(t)) if t[i] != s[0x580 + i] and not 0x819 <= 0x580 + i <= 0x81C))
