"""ad2_device.py -- the Analog Discovery 2 through Digilent's WaveForms SDK (dwf.dll, ctypes).

Only W1 and the two scope channels are used. The supplies (V+, V-) are never switched on.
"""
import ctypes
import time
from ctypes import byref, c_double, c_int, c_ubyte

import numpy as np

import ad2_math as m

CARRIER, SINE, STATE_DONE = c_int(0), c_ubyte(1), 2
W1_MAX = 1.0                       # V peak this script will ever drive
FILTER_DECIMATE, FILTER_AVERAGE, ACQ_SINGLE, TRIG_NONE = c_int(0), c_int(1), c_int(0), c_ubyte(0)


class AD2:
    simulated = False

    def __init__(self, demo=False):
        self.dwf = ctypes.cdll.LoadLibrary("dwf.dll")
        n = c_int()
        self.dwf.FDwfEnum(c_int(0xC000000 if demo else 0), byref(n))     # type filter | demo devices
        if n.value == 0:
            raise RuntimeError("No Analog Discovery found. Plug the AD2 in (USB), and close the WaveForms app.")
        idx = 0
        names = []
        for i in range(n.value):
            s = ctypes.create_string_buffer(32)
            self.dwf.FDwfEnumDeviceName(c_int(i), s)
            names.append(s.value.decode())
            if "Discovery 2" in names[-1] or "Discovery2" in names[-1]:
                idx = i
                break
        self.h = c_int()
        self.dwf.FDwfDeviceOpen(c_int(idx), byref(self.h))
        if self.h.value == 0:
            raise RuntimeError("Could not open the AD2 (is the WaveForms app using it?): " + self._error())
        self.name = names[idx]
        self._ok(self.dwf.FDwfDeviceAutoConfigureSet(self.h, c_int(0)))
        lo, hi = c_int(), c_int()
        self._ok(self.dwf.FDwfAnalogInBufferSizeInfo(self.h, byref(lo), byref(hi)))
        self.nmax = min(hi.value, 8192)
        self._scope_cfg = None
        self.awg_off()
        self._scope((5.0, 5.0), (0.0, 0.0), 100e6, self.nmax)
        time.sleep(2.0)                                   # let the scope offsets settle after opening

    # ---- plumbing
    def _error(self):
        s = ctypes.create_string_buffer(512)
        self.dwf.FDwfGetLastErrorMsg(s)
        return s.value.decode(errors="replace").strip()

    def _ok(self, ret):
        if ret == 0:
            raise RuntimeError("WaveForms SDK error: " + self._error())

    def _scope(self, ranges, offsets, fs, n):
        d, h = self.dwf, self.h
        cfg = (ranges, offsets, round(fs), n)
        if cfg == self._scope_cfg:
            return self._fs
        for ch in (0, 1):
            self._ok(d.FDwfAnalogInChannelEnableSet(h, c_int(ch), c_int(1)))
            self._ok(d.FDwfAnalogInChannelRangeSet(h, c_int(ch), c_double(ranges[ch])))
            self._ok(d.FDwfAnalogInChannelOffsetSet(h, c_int(ch), c_double(offsets[ch])))
            self._ok(d.FDwfAnalogInChannelFilterSet(h, c_int(ch), FILTER_DECIMATE if fs > 50e6 else FILTER_AVERAGE))
        self._ok(d.FDwfAnalogInAcquisitionModeSet(h, ACQ_SINGLE))
        self._ok(d.FDwfAnalogInTriggerSourceSet(h, TRIG_NONE))
        self._ok(d.FDwfAnalogInFrequencySet(h, c_double(fs)))
        self._ok(d.FDwfAnalogInBufferSizeSet(h, c_int(n)))
        self._ok(d.FDwfAnalogInConfigure(h, c_int(1), c_int(0)))
        got = c_double()                                  # read back only after configuring: before it, the old rate comes back
        self._ok(d.FDwfAnalogInFrequencyGet(h, byref(got)))
        self._fs = got.value
        old = self._scope_cfg
        self._scope_cfg = cfg
        if old is not None and old[:2] != cfg[:2]:
            time.sleep(0.3)                               # range/offset relays and amplifiers
        return self._fs

    def _acquire(self, n):
        d, h = self.dwf, self.h
        self._ok(d.FDwfAnalogInConfigure(h, c_int(0), c_int(1)))
        sts, t0 = c_ubyte(), time.time()
        while True:
            self._ok(d.FDwfAnalogInStatus(h, c_int(1), byref(sts)))
            if sts.value == STATE_DONE:
                break
            if time.time() - t0 > 3:
                raise RuntimeError("scope acquisition timed out")
        out = []
        for ch in (0, 1):
            buf = (c_double * n)()
            self._ok(d.FDwfAnalogInStatusData(h, c_int(ch), buf, c_int(n)))
            out.append(np.ctypeslib.as_array(buf).copy())
        return out

    # ---- what the test script uses
    def drive(self, f, amp):
        d, h = self.dwf, self.h
        amp = min(amp, W1_MAX)
        self._ok(d.FDwfAnalogOutNodeEnableSet(h, c_int(0), CARRIER, c_int(1)))
        self._ok(d.FDwfAnalogOutNodeFunctionSet(h, c_int(0), CARRIER, SINE))
        self._ok(d.FDwfAnalogOutNodeFrequencySet(h, c_int(0), CARRIER, c_double(f)))
        self._ok(d.FDwfAnalogOutNodeAmplitudeSet(h, c_int(0), CARRIER, c_double(amp)))
        self._ok(d.FDwfAnalogOutNodeOffsetSet(h, c_int(0), CARRIER, c_double(0.0)))
        self._ok(d.FDwfAnalogOutConfigure(h, c_int(0), c_int(1)))
        got = c_double()
        self._ok(d.FDwfAnalogOutNodeFrequencyGet(h, c_int(0), CARRIER, byref(got)))
        return got.value

    def measure(self, f, amp, averages=8):
        """Drive W1 at f and return (CH1, CH2 complex amplitudes, clipped?)."""
        fa = self.drive(f, amp)
        fs = min(100e6, 100e6 / max(1, int(100e6 // (f * 128))))
        fs = self._scope((5.0, 5.0), (0.0, 0.0), fs, self.nmax)
        time.sleep(0.002)
        ratio, a1s, clipped = [], [], False
        for _ in range(averages):
            v1, v2 = self._acquire(self.nmax)
            a1 = m.sine_fit(v1, fs, fa)[0]
            a2 = m.sine_fit(v2, fs, fa)[0]
            ratio.append(a2 / a1 if abs(a1) > 0 else 0j)
            a1s.append(abs(a1))
            clipped |= max(np.abs(v1).max(), np.abs(v2).max()) > 2.45
        a1 = float(np.mean(a1s))
        return complex(a1), complex(a1 * np.mean(ratio)), clipped      # phases referred to CH1

    def capture(self, fs=100e6, ranges=(5.0, 5.0), offsets=(0.0, 0.0)):
        """Both channels with whatever W1 is doing (off unless drive() was called)."""
        fs = self._scope(tuple(ranges), tuple(offsets), fs, self.nmax)
        v1, v2 = self._acquire(self.nmax)
        return v1, v2, fs

    def awg_off(self):
        self.dwf.FDwfAnalogOutConfigure(self.h, c_int(-1), c_int(0))
        self.dwf.FDwfAnalogOutReset(self.h, c_int(-1))

    def hint(self, setup, **info):
        pass                                              # only the simulated bench needs to know

    def close(self):
        if self.h.value:
            self.awg_off()
            self.dwf.FDwfDeviceClose(self.h)
            self.h = c_int()
