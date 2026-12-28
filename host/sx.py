"""Host side of the SX1262 probe (firmware/). Needs PROBE_PORT when several Espressif boards are connected."""
import os, struct, time
import numpy as np, serial
from serial.tools import list_ports

class SX:
    def __init__(self, port=None):
        port = port or os.environ.get("PROBE_PORT") or next(p.device for p in list_ports.comports() if p.vid == 0x303A)
        self.s = serial.Serial(port, 115200, timeout=5, write_timeout=3); time.sleep(.2)
        self.s.write(b"\n"); self.s.reset_input_buffer()
        if "sx1262-probe" not in self.cmd("p"): raise RuntimeError("not the probe firmware")
    def __enter__(self): return self
    def __exit__(self, *_):
        try: self.standby()
        finally: self.s.close()
    def cmd(self, *a):
        self.s.reset_input_buffer(); self.s.write((" ".join(map(str, a)) + "\n").encode())
        r = self.s.readline().decode("latin1").strip()
        if not r.startswith("OK"): raise RuntimeError((a, r))
        return r[3:]
    def x(self, *b, read=0):
        """raw transaction; returns every MISO byte"""
        return bytes.fromhex(self.cmd("x", bytes(b).hex() + "00" * read))
    def rd(self, a, n=1): return b"".join(bytes.fromhex(self.cmd("d", a + i, min(256, n - i))) for i in range(0, n, 256))
    def wr(self, a, *v): self.x(0x0D, a >> 8, a & 255, *v)
    def status(self): return self.x(0xC0, read=1)[1]
    def errors(self): return int.from_bytes(self.x(0x17, read=3)[2:4], "big")
    def activity(self, a, n, reads=200):
        """{address: (changes, and, or)} for the bytes that changed"""
        o = {}
        for i in range(0, n, 64):
            for t in self.cmd("s", a + i, min(64, n - i), reads).split():
                q = t.split(":"); o[int(q[0], 16)] = (int(q[1]), int(q[2], 16), int(q[3], 16))
        return o
    def capture(self, a, width, reads):
        """(reads, width) bytes and the read rate in Hz; repeated when the serial port lost something (rare)"""
        for k in range(3):
            try: return self._capture(a, width, reads)
            except (RuntimeError, ValueError, IndexError):
                if k == 2: raise
                time.sleep(.3); self.s.reset_input_buffer()
    def _capture(self, a, width, reads):
        self.s.reset_input_buffer(); self.s.write(f"c {a} {width} {reads}\n".encode()); r = self.s.readline().split()
        if r[:1] != [b"BIN"]: raise RuntimeError(r)
        n, us = int(r[1]), int(r[2]); b = self.s.read(n)
        if len(b) != n: raise RuntimeError("short capture")
        return np.frombuffer(b, np.uint8).reshape(-1, width), n / width / us * 1e6
    # --- documented commands only below this line
    def standby(self): self.x(0x80, 0)
    def init(self, f=915e6):
        """reset, TCXO at 1.8 V on DIO3 (this board), DIO2 as RF switch, calibration"""
        self.cmd("R"); self.standby()
        self.x(0x97, 0x02, 0, 0x01, 0x40)     # SetDio3AsTcxoCtrl 1.8 V, 5 ms
        self.x(0x07, 0, 0)                    # ClearDeviceErrors
        self.x(0x89, 0x7F); time.sleep(.02)   # Calibrate all
        self.x(0x9D, 1)                       # SetDio2AsRfSwitchCtrl
        self.x(0x98, 0xE1, 0xE9)              # CalibrateImage 902-928 MHz
        self.freq(f)
    def freq(self, f): self.x(0x86, *struct.pack(">I", round(f * 2**25 / 32e6)))
    def fsk(self, br=50000, fdev=25000, bw=0x09):
        self.x(0x8A, 0); v = round(32 * 32e6 / br); d = round(fdev * 2**25 / 32e6)
        self.x(0x8B, *v.to_bytes(3, "big"), 0, bw, *d.to_bytes(3, "big"))
        self.x(0x8C, 0, 32, 0x05, 32, 0, 0, 255, 1, 0)   # 32 bit preamble and sync word, 255 bytes, no CRC, no whitening
    def lora(self, sf=7, bw=4):
        self.x(0x8A, 1); self.x(0x8B, sf, bw, 1, 0); self.x(0x8C, 0, 8, 0, 255, 1, 0)
    def rx(self): self.cmd("e", 1); self.x(0x82, 0xFF, 0xFF, 0xFF); time.sleep(.01)
    def rssi(self): return -self.x(0x15, read=2)[2] / 2
    def logic(self, n=8192, reg=0, val=0):
        """fast capture of DIO1, BUSY, MISO as columns of 0/1, with a register set only meanwhile; and the sample rate"""
        self.s.reset_input_buffer(); self.s.write(f"D {n} {reg} {val}\n".encode()); r = self.s.readline().split()
        if r[:1] != [b"BIN"]: raise RuntimeError(r)
        b = np.frombuffer(self.s.read(int(r[1])), np.uint8); return np.stack([b >> i & 1 for i in range(3)], 1), len(b) / int(r[2]) * int(r[3]) * 1e6
    def adc(self, n=32704, mode=0):
        """raw bits (+1/-1) of the sigma-delta converter at 32 Mbit/s, real signal at 250 kHz intermediate frequency; n bytes, about 8 ms at most"""
        self.s.reset_input_buffer(); self.s.write(f"A {0x47} {mode} {n}\n".encode()); q = self.s.readline().split()
        if q[:1] != [b"BIN"]: raise RuntimeError(q)
        b = np.frombuffer(self.s.read(int(q[1])), np.uint8); return np.unpackbits(b) * 2. - 1    # the length counted by the driver is always 0, but the buffer is filled
    def scan(self, f0, step, n, settle=100, reads=2):
        """strongest power in dBm at n frequencies while staying in FSK receive (enter it near the middle first), and the time for the sweep in s"""
        w = round(f0 * 2**25 / 32e6); self.s.reset_input_buffer(); self.s.write(f"W {w} {round(step * 2**25 / 32e6)} {n} {settle} {reads}\n".encode()); q = self.s.readline().split()
        if q[:1] != [b"BIN"]: raise RuntimeError(q)
        return np.frombuffer(self.s.read(int(q[1])), np.uint8).reshape(-1, 2)[:, 0] / -2., int(q[2]) / 1e6
    def linear(self, n, shift=4, bits=8):
        """n continuous complex samples at 250 kSa/s from the converter bits (bits: 8 or 16 per component, 1 = full scale), usable to about +/-80 kHz; and the status line"""
        self.s.reset_input_buffer(); self.s.write(f"L {n} {shift} {int(bits == 8)}\n".encode()); q = self.s.readline().split()
        if q[:1] != [b"BIN"]: raise RuntimeError(q)
        b = bytearray(); need = int(q[1])
        while len(b) < need:
            c = self.s.read(min(65536, need - len(b)))
            if not c: raise RuntimeError("stream stalled at %d of %d" % (len(b), need))
            b += c
        x = np.frombuffer(bytes(b), np.int8) / 128. if bits == 8 else np.frombuffer(bytes(b), "<i2") / 32768.; return x[0::2] + 1j * x[1::2], self.s.readline().decode().strip()
    STEP = {0x09: 16, 0x0A: 32, 0x0B: 64, 0x0C: 128, 0x0D: 256, 0x11: 20, 0x12: 40}   # clocks of 16 MHz per sample, by FSK bandwidth code
    def stream(self, n, step=16, mode=0x44, trim=None):
        """n continuous complex samples of one bit per component at 16 MHz / step, in FSK receive; and the status line"""
        trim = -(step // 4) if trim is None else trim   # measured: away from the changes of the pins
        n &= ~3; self.s.reset_input_buffer(); self.s.write(f"S {n} {step} {mode} {trim % step}\n".encode()); r = self.s.readline().split()
        if r[:1] != [b"BIN"]: raise RuntimeError(r)
        b = bytearray(); need = int(r[1])
        while len(b) < need:
            q = self.s.read(min(65536, need - len(b)))
            if not q: raise RuntimeError("stream stalled at %d of %d" % (len(b), need))
            b += q
        st = self.s.readline().decode().strip(); x = np.frombuffer(bytes(b), np.uint8); x = (x[:, None] >> np.arange(0, 8, 2) & 3).reshape(-1)
        return ((x & 1) * 2.0 - 1) + 1j * ((x >> 1) * 2.0 - 1), st
    def tx_setup(self, f, power=-9):
        """lowest PA setting of the SX1262 (documented commands); 915 to 928 MHz only"""
        if not 915.2e6 <= f <= 927.8e6 or power != -9: raise ValueError("outside the agreed band or power")
        self.standby(); self.cmd("e", 0); self.x(0x8A, 0); self.freq(f); self.x(0x95, 2, 2, 0, 1); self.x(0x8E, power & 0xFF, 4)
    def upload(self, data):
        b = bytes(data)
        if len(b) > 130048: raise ValueError("too long")
        for i in range(0, len(b), 1024):
            k = b[i:i + 1024]; self.cmd("U", len(k), i); self.s.write(k); r = self.s.readline().decode("latin1").strip()
            if r != "OK %d" % len(k): raise RuntimeError(r)
    def fire(self, reg=0, width=4, steps=200, rate=1e4):
        """carrier with one register write per step from the uploaded data (reg 0: none); at most 0.2 s, enforced by the firmware.
        Only the frequency registers: others can raise the power (0x0883: the low 5 bits are dB above -9 dBm, so 0x7f is the maximum)"""
        if reg and not (0x88B <= reg and reg + width <= 0x88F): raise ValueError("only 0x088b to 0x088e during a carrier")
        return self.cmd("T", reg, width if reg else 0, steps, round(240e6 / rate))
    def burst(self, reg=0, data=None, width=4, steps=None, rate=1e5):
        if data is not None: self.upload(data); steps = len(bytes(data)) // width
        return self.fire(reg, width, steps, rate)
    MAX_CODE = 15    # +6 dBm, also enforced by the firmware
    def polar_load(self, f, code):
        """f in Hz (within one value of 0x088b), code in dB above -9 dBm"""
        f = np.asarray(f, float); w = np.round(f * 2**25 / 32e6).astype(np.uint32); code = np.broadcast_to(np.asarray(code), f.shape)
        if f.min() < 915.2e6 or f.max() > 927.8e6 or code.min() < 0 or code.max() > self.MAX_CODE: raise ValueError("outside the agreed band or power")
        if len(np.unique(w >> 24)) > 1: raise ValueError("crosses a value of 0x088b")
        b = np.stack([code, w >> 16 & 255, w >> 8 & 255, w & 255], 1).astype(np.uint8); self.upload(b.tobytes()); self._n = len(f)
    def polar_fire(self, rate): return self.cmd("P", self._n, round(240e6 / rate))
def frf(f): return np.round(np.atleast_1d(np.asarray(f, float)) * 2**25 / 32e6).astype(">u4").tobytes()
