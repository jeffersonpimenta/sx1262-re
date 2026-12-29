"""How can code in the radio clear an interrupt flag? After one FSK packet (flags 0x0e) each candidate write is tried over SPI, 0x058b and GetIrqStatus are read back."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp50_fsk_rearm import setup
F = 924e6; y = np.load("../captures/fsk_packet.npy"); w = np.r_[y, np.zeros(120000)]
with SX() as r, HackRF() as h:
    r.cmd("N", 0); r.init(F); r.cmd("f", 8000000); h.tx(F, 20, w)
    print("0x0580-0x059f", r.rd(0x580, 32).hex(" "))
    for a, v in ((0x58B, 0x00), (0x58B, 0x0C), (0x58B, 0xF3), (0x58D, 0x0C), (0x58D, 0xF3), (0x58C, 0x0C), (0x589, 0x0C), (0x587 + 2, 0xF3), (0x58F, 0x0C), (0x591, 0x0C)):
        setup(r); r.rx(); time.sleep(.12); r.standby(); b = r.rd(0x580, 32); o = r.rd(a)[0]; r.wr(a, v); c = r.rd(0x58B)[0]; i = r.x(0x12, read=3)[2:].hex(); r.wr(a, o); print("%04x (was %02x) <- %02x: 0x058b %02x -> %02x, GetIrqStatus %s" % (a, o, v, b[0xB], c, i), flush=True)
    print("with flags set", b.hex(" ")); h.stop(); r.init(); print("status %02x" % r.status())
