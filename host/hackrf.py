"""Minimal libhackrf binding. Killing hackrf_transfer.exe can wedge the USB device on Windows;
this stops the stream properly instead. The RF amplifier is never enabled."""
import ctypes as C, os, time
import numpy as np

BIN = os.path.expanduser("~/radioconda/Library/bin")

class Xfer(C.Structure):
    _fields_ = [("dev", C.c_void_p), ("buf", C.POINTER(C.c_uint8)), ("blen", C.c_int),
                ("vlen", C.c_int), ("rx", C.c_void_p), ("tx", C.c_void_p)]
CB = C.CFUNCTYPE(C.c_int, C.POINTER(Xfer))

class HackRF:
    def __init__(self, fs=4e6, bw=2500000):
        self._d = os.add_dll_directory(BIN)
        self.l = C.CDLL(os.path.join(BIN, "hackrf-0.dll"), winmode=0x1000 | 0x100)
        self.fs, self.bw, self.h, self.mode = fs, bw, C.c_void_p(), None
    def ck(self, r):
        if r: raise RuntimeError(f"libhackrf error {r}")
    def __enter__(self):
        self.ck(self.l.hackrf_init()); self.ck(self.l.hackrf_open(C.byref(self.h)))
        self.ck(self.l.hackrf_set_sample_rate(self.h, C.c_double(self.fs)))
        self.ck(self.l.hackrf_set_baseband_filter_bandwidth(self.h, C.c_uint32(self.bw)))
        self.ck(self.l.hackrf_set_amp_enable(self.h, C.c_uint8(0)))
        return self
    def __exit__(self, *_):
        self.stop(); self.l.hackrf_close(self.h); self.l.hackrf_exit()
    def freq(self, f): self.ck(self.l.hackrf_set_freq(self.h, C.c_uint64(int(f))))
    def gain(self, g): self.ck(self.l.hackrf_set_txvga_gain(self.h, C.c_uint32(g)))
    def tx(self, f, gain=0, wave=None):
        """repeat wave (complex, |x|<=1); default is a carrier exactly at f"""
        wave = np.ones(4096, complex) if wave is None else np.asarray(wave)
        b = np.empty(2 * len(wave), np.int8)
        b[0::2] = np.round(wave.real * 127); b[1::2] = np.round(wave.imag * 127)
        pos = 0
        def cb(t):
            nonlocal pos
            n = t[0].blen; o = np.ctypeslib.as_array(t[0].buf, (n,))
            o[:] = np.resize(np.roll(b, -pos), n).view(np.uint8); pos = (pos + n) % len(b)
            t[0].vlen = n
            return 0
        self._cb = CB(cb); self.freq(f); self.gain(gain)
        self.ck(self.l.hackrf_start_tx(self.h, self._cb, None)); self.mode = "tx"; time.sleep(0.2)
    def rx(self, f, n, lna=16, vga=16):
        """capture n complex samples"""
        self.stop(); got = []; cnt = 0
        def cb(t):
            nonlocal cnt
            if cnt < 2 * n:
                got.append(np.ctypeslib.as_array(t[0].buf, (t[0].vlen,)).view(np.int8).copy()); cnt += t[0].vlen
            return 0
        self._cb = CB(cb); self.freq(f)
        self.ck(self.l.hackrf_set_lna_gain(self.h, C.c_uint32(lna))); self.ck(self.l.hackrf_set_vga_gain(self.h, C.c_uint32(vga)))
        self.ck(self.l.hackrf_start_rx(self.h, self._cb, None)); self.mode = "rx"
        end = time.time() + 5 + 2 * n / self.fs
        while cnt < 2 * n and time.time() < end: time.sleep(0.01)
        self.stop()
        if cnt < 2 * n: raise RuntimeError("short RX")
        d = np.concatenate(got)[:2 * n].astype(np.float32) / 128
        return d[0::2] + 1j * d[1::2]
    def listen(self, f, lna=16, vga=16):
        """stream continuously; read with fresh()"""
        import threading
        self.stop(); self._c = threading.Condition(); self._k = 0; self._b = None
        def cb(t):
            b = np.ctypeslib.as_array(t[0].buf, (t[0].vlen,)).view(np.int8).copy()
            with self._c: self._b = b; self._k += 1; self._c.notify_all()
            return 0
        self._cb = CB(cb); self.freq(f)
        self.ck(self.l.hackrf_set_lna_gain(self.h, C.c_uint32(lna))); self.ck(self.l.hackrf_set_vga_gain(self.h, C.c_uint32(vga)))
        self.ck(self.l.hackrf_start_rx(self.h, self._cb, None)); self.mode = "rx"; self.fresh(8)
    def fresh(self, skip=5):
        """one USB buffer that arrives after `skip` others, to get past the queue"""
        with self._c:
            k = self._k + skip + 1
            if not self._c.wait_for(lambda: self._k >= k, 2): raise RuntimeError("no RX data")
            d = self._b.astype(np.float32) / 128
        return d[0::2] + 1j * d[1::2]
    def stop(self):
        if self.mode: getattr(self.l, f"hackrf_stop_{self.mode}")(self.h); self.mode = None
