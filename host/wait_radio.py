"""Waits until the radio answers over SPI (for example after the module is reseated), then exits 0."""
import time
from sx import SX
end = time.time() + 3500; last = None
while time.time() < end:
    try:
        r = SX(); r.cmd("R"); v = r.rd(0x320, 16); st = r.status(); r.s.close()
        m = f"status {st:02x} version {v}"
        if st not in (0, 0xFF): print(m, flush=True); raise SystemExit(0)
    except (StopIteration, OSError, RuntimeError, ValueError) as e: m = type(e).__name__
    if m != last: print(m, flush=True); last = m
    time.sleep(2)
raise SystemExit("radio never answered")
