"""The sound on its way to the speakers: the main volume, how loud it is right now, and its spectrum.

Everything runs on one thread of its own (the audio objects belong to the thread that made them). It reads:
- the level, from Windows' own meter (cheap): the bar's waves move with it;
- the spectrum, only while the window is open and something plays: the sound going to the speakers is listened to
  (WASAPI loopback) and turned into bars. Nothing is recorded or kept;
- the main volume and mute, while the window is open; and sets them when asked.

The interfaces are declared here from Windows' own headers (mmdeviceapi.h, endpointvolume.h, audioclient.h).
"""

import cmath
import ctypes
import itertools
import logging
import math
import sys
import threading
import time
from array import array
from collections import deque

log = logging.getLogger("melodium")
BARS = 32
WINDOWS = sys.platform == "win32"


# --- the spectrum ---
class Fft:
    """A 512-point real transform, its tables made once."""

    N = 512

    def __init__(self) -> None:
        n = self.N
        self.window = [0.5 - 0.5 * math.cos(2 * math.pi * i / (n - 1)) for i in range(n)]
        self.turns = {}
        size = 2
        while size <= n // 2:
            self.turns[size] = [cmath.exp(-2j * math.pi * k / size) for k in range(size // 2)]
            size *= 2
        self.halves = [cmath.exp(-2j * math.pi * k / n) for k in range(n // 2)]

    def _fft(self, x: list) -> list:
        n = len(x)
        if n == 1:
            return x
        even, odd = self._fft(x[::2]), self._fft(x[1::2])
        turned = [w * v for w, v in zip(self.turns[n], odd, strict=True)]
        return [a + b for a, b in zip(even, turned, strict=True)] + [a - b for a, b in zip(even, turned, strict=True)]

    def magnitudes(self, samples: list) -> list:
        y = [a * b for a, b in zip(samples, self.window, strict=True)]
        half = self.N // 2
        z = self._fft([complex(a, b) for a, b in zip(y[::2], y[1::2], strict=True)])
        mirrored = [z[0].conjugate()] + [v.conjugate() for v in z[:0:-1]]
        return [abs((a + b) + w * -1j * (a - b)) / (2 * half) for a, b, w in zip(z, mirrored, self.halves, strict=True)]


class Bars:
    """The spectrum as bars spaced the way the ear hears, 0-1."""

    def __init__(self, rate: float) -> None:
        self.fft = Fft()
        step = rate / Fft.N
        edges = [55 * (11000 / 55) ** (i / BARS) / step for i in range(BARS + 1)]
        self.ranges = list(itertools.pairwise(edges))
        self.tilt = [(0.5 * (a + b)) ** 0.55 for a, b in self.ranges]
        self.top = 0.02

    def of(self, samples: list) -> list:
        m = self.fft.magnitudes(samples)
        last, out = len(m) - 1, []
        for (a, b), tilt in zip(self.ranges, self.tilt, strict=True):
            if b - a < 1.5:  # the low bars are narrower than one step of the transform: read between two
                middle = (a + b) / 2
                i = min(int(middle), last - 1)
                v = m[i] + (m[i + 1] - m[i]) * (middle - i)
            else:
                v = max(m[int(a):min(last, int(b)) + 1], default=0.0)
            out.append(v * tilt)
        peak = max(out)
        self.top = max(peak, self.top * 0.996, 0.002)  # a quiet song fills the bars too
        return [min(1.0, v / self.top) ** 0.62 for v in out]


class Level:
    """How loud, 0-1, against the last seconds' quietest and loudest: quiet and loud songs move alike."""

    def __init__(self) -> None:
        self.low, self.high = 0.0, 0.2

    def of(self, peak: float) -> float:
        self.high = peak if peak > self.high else self.high + (peak - self.high) * 0.008
        self.low = peak if peak < self.low else self.low + (peak - self.low) * 0.008
        return max(0.0, min(1.0, (peak - self.low) / max(0.06, self.high - self.low))) if peak > 0.0005 else 0.0


# --- Windows' audio interfaces ---
_com_lock = threading.Lock()


def com() -> None:
    """Opens COM on the calling thread (multithreaded). comtypes sets up only the thread that imports it first, with the flags it finds then."""
    with _com_lock:
        first = "comtypes" not in sys.modules
        if first:
            sys.coinit_flags = 0
        import comtypes

        if not first:
            try:
                comtypes.CoInitializeEx(0)
            except OSError:  # already open on this thread in the other mode: the audio objects work there too
                pass



def _interfaces():
    from ctypes import POINTER, c_float, c_int, c_int64, c_ubyte, c_uint32, c_void_p, c_wchar_p
    from ctypes.wintypes import BOOL, DWORD, WORD

    import comtypes
    from comtypes import GUID, HRESULT, STDMETHOD, IUnknown

    class WAVEFORMATEX(ctypes.Structure):
        _fields_ = (("wFormatTag", WORD), ("nChannels", WORD), ("nSamplesPerSec", DWORD), ("nAvgBytesPerSec", DWORD),
                    ("nBlockAlign", WORD), ("wBitsPerSample", WORD), ("cbSize", WORD))

    class IMMDevice(IUnknown):
        _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
        _methods_ = [  # noqa: RUF012  (comtypes reads this list as it is)
            STDMETHOD(HRESULT, "Activate", [POINTER(GUID), DWORD, c_void_p, POINTER(POINTER(IUnknown))]),
            STDMETHOD(HRESULT, "OpenPropertyStore", [DWORD, POINTER(c_void_p)]),
            STDMETHOD(HRESULT, "GetId", [POINTER(c_wchar_p)]),
            STDMETHOD(HRESULT, "GetState", [POINTER(DWORD)]),
        ]

    class IMMDeviceEnumerator(IUnknown):
        _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
        _methods_ = [  # noqa: RUF012  (comtypes reads this list as it is)
            STDMETHOD(HRESULT, "EnumAudioEndpoints", [c_int, DWORD, POINTER(c_void_p)]),
            STDMETHOD(HRESULT, "GetDefaultAudioEndpoint", [c_int, c_int, POINTER(POINTER(IMMDevice))]),
            STDMETHOD(HRESULT, "GetDevice", [c_wchar_p, POINTER(POINTER(IMMDevice))]),
            STDMETHOD(HRESULT, "RegisterEndpointNotificationCallback", [c_void_p]),
            STDMETHOD(HRESULT, "UnregisterEndpointNotificationCallback", [c_void_p]),
        ]

    class IAudioEndpointVolume(IUnknown):
        _iid_ = GUID("{5CDF2C82-841E-4546-9722-0CF74078229A}")
        _methods_ = [  # noqa: RUF012  (comtypes reads this list as it is)
            STDMETHOD(HRESULT, "RegisterControlChangeNotify", [c_void_p]),
            STDMETHOD(HRESULT, "UnregisterControlChangeNotify", [c_void_p]),
            STDMETHOD(HRESULT, "GetChannelCount", [POINTER(c_uint32)]),
            STDMETHOD(HRESULT, "SetMasterVolumeLevel", [c_float, POINTER(GUID)]),
            STDMETHOD(HRESULT, "SetMasterVolumeLevelScalar", [c_float, POINTER(GUID)]),
            STDMETHOD(HRESULT, "GetMasterVolumeLevel", [POINTER(c_float)]),
            STDMETHOD(HRESULT, "GetMasterVolumeLevelScalar", [POINTER(c_float)]),
            STDMETHOD(HRESULT, "SetChannelVolumeLevel", [c_uint32, c_float, POINTER(GUID)]),
            STDMETHOD(HRESULT, "SetChannelVolumeLevelScalar", [c_uint32, c_float, POINTER(GUID)]),
            STDMETHOD(HRESULT, "GetChannelVolumeLevel", [c_uint32, POINTER(c_float)]),
            STDMETHOD(HRESULT, "GetChannelVolumeLevelScalar", [c_uint32, POINTER(c_float)]),
            STDMETHOD(HRESULT, "SetMute", [BOOL, POINTER(GUID)]),
            STDMETHOD(HRESULT, "GetMute", [POINTER(BOOL)]),
        ]

    class IAudioMeterInformation(IUnknown):
        _iid_ = GUID("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")
        _methods_ = [STDMETHOD(HRESULT, "GetPeakValue", [POINTER(c_float)])]  # noqa: RUF012

    class IAudioClient(IUnknown):
        _iid_ = GUID("{1CB9AD4C-DBFA-4C32-B178-C2F568A703B2}")
        _methods_ = [  # noqa: RUF012  (comtypes reads this list as it is)
            STDMETHOD(HRESULT, "Initialize", [c_int, DWORD, c_int64, c_int64, POINTER(WAVEFORMATEX), POINTER(GUID)]),
            STDMETHOD(HRESULT, "GetBufferSize", [POINTER(c_uint32)]),
            STDMETHOD(HRESULT, "GetStreamLatency", [POINTER(c_int64)]),
            STDMETHOD(HRESULT, "GetCurrentPadding", [POINTER(c_uint32)]),
            STDMETHOD(HRESULT, "IsFormatSupported", [c_int, POINTER(WAVEFORMATEX), POINTER(POINTER(WAVEFORMATEX))]),
            STDMETHOD(HRESULT, "GetMixFormat", [POINTER(POINTER(WAVEFORMATEX))]),
            STDMETHOD(HRESULT, "GetDevicePeriod", [POINTER(c_int64), POINTER(c_int64)]),
            STDMETHOD(HRESULT, "Start", []),
            STDMETHOD(HRESULT, "Stop", []),
            STDMETHOD(HRESULT, "Reset", []),
            STDMETHOD(HRESULT, "SetEventHandle", [c_void_p]),
            STDMETHOD(HRESULT, "GetService", [POINTER(GUID), POINTER(POINTER(IUnknown))]),
        ]

    class IAudioCaptureClient(IUnknown):
        _iid_ = GUID("{C8ADBD64-E71E-48A0-A4DE-185C395CD317}")
        _methods_ = [  # noqa: RUF012  (comtypes reads this list as it is)
            STDMETHOD(HRESULT, "GetBuffer", [POINTER(POINTER(c_ubyte)), POINTER(c_uint32), POINTER(DWORD), c_void_p, c_void_p]),
            STDMETHOD(HRESULT, "ReleaseBuffer", [c_uint32]),
            STDMETHOD(HRESULT, "GetNextPacketSize", [POINTER(c_uint32)]),
        ]

    return {"comtypes": comtypes, "GUID": GUID, "IUnknown": IUnknown, "WAVEFORMATEX": WAVEFORMATEX, "IMMDevice": IMMDevice,
            "IMMDeviceEnumerator": IMMDeviceEnumerator, "IAudioEndpointVolume": IAudioEndpointVolume,
            "IAudioMeterInformation": IAudioMeterInformation, "IAudioClient": IAudioClient, "IAudioCaptureClient": IAudioCaptureClient,
            "CLSID": GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}")}


class Speakers:
    """The default output device's volume, meter and loopback, on the thread that made it."""

    CLSCTX_ALL, RENDER, MULTIMEDIA, LOOPBACK = 23, 0, 1, 0x00020000

    def __init__(self) -> None:
        self.i = i = _interfaces()
        self.enumerator = i["comtypes"].CoCreateInstance(i["CLSID"], interface=i["IMMDeviceEnumerator"], clsctx=1)  # CLSCTX_INPROC_SERVER
        self.device = self._default()
        self.id = self._id(self.device)
        self.volume = self._activate(i["IAudioEndpointVolume"])
        self.meter = self._activate(i["IAudioMeterInformation"])

    def _default(self):
        device = ctypes.POINTER(self.i["IMMDevice"])()
        self.enumerator.GetDefaultAudioEndpoint(self.RENDER, self.MULTIMEDIA, ctypes.byref(device))
        return device

    def _id(self, device) -> str:
        text = ctypes.c_wchar_p()
        device.GetId(ctypes.byref(text))
        value = text.value or ""
        ctypes.windll.ole32.CoTaskMemFree(ctypes.cast(text, ctypes.c_void_p))
        return value

    def _activate(self, interface):
        unknown = ctypes.POINTER(self.i["IUnknown"])()
        self.device.Activate(ctypes.byref(interface._iid_), self.CLSCTX_ALL, None, ctypes.byref(unknown))
        return unknown.QueryInterface(interface)

    def still_default(self) -> bool:
        """False when another output device became the default (headphones plugged in)."""
        return self._id(self._default()) == self.id

    def peak(self) -> float:
        value = ctypes.c_float()
        self.meter.GetPeakValue(ctypes.byref(value))
        return value.value

    def read_volume(self) -> tuple[int, bool]:
        level, mute = ctypes.c_float(), ctypes.c_int()
        self.volume.GetMasterVolumeLevelScalar(ctypes.byref(level))
        self.volume.GetMute(ctypes.byref(mute))
        return round(level.value * 100), bool(mute.value)

    def set_volume(self, percent: int) -> None:
        self.volume.SetMasterVolumeLevelScalar(max(0.0, min(1.0, percent / 100)), None)

    def set_mute(self, on: bool) -> None:
        self.volume.SetMute(1 if on else 0, None)

    def listen(self, going, publish, tick=lambda: None, every=lambda: 0.0) -> None:
        """Turns the sound going to the speakers into bars while going() is true, at most once in every() seconds, calling tick() at
        every turn. Comes back after three quiet seconds too. Nothing is kept."""
        i = self.i
        client = self._activate(i["IAudioClient"])
        form = ctypes.POINTER(i["WAVEFORMATEX"])()
        client.GetMixFormat(ctypes.byref(form))
        try:
            f = form.contents
            rate, channels, frame, bits, tag = int(f.nSamplesPerSec), int(f.nChannels), int(f.nBlockAlign), int(f.wBitsPerSample), int(f.wFormatTag)
            if tag == 0xFFFE:  # WAVE_FORMAT_EXTENSIBLE: the real kind is in the first number of its sub-format
                tag = int.from_bytes(ctypes.string_at(ctypes.cast(form, ctypes.c_void_p).value + 24, 4), "little")
            client.Initialize(0, self.LOOPBACK, 2_000_000, 0, form, None)  # shared, loopback, 200 ms
        finally:
            ctypes.windll.ole32.CoTaskMemFree(ctypes.cast(form, ctypes.c_void_p))
        kind = {(3, 32): ("f", 1.0), (1, 16): ("h", 1 / 32768), (1, 32): ("i", 1 / 2147483648)}.get((tag, bits))
        if kind is None:
            raise OSError(f"unsupported sound format {tag}/{bits}")
        code, scale = kind
        skip = max(1, round(rate / 24000))  # 24 kHz is enough and halves the work
        bars = Bars(rate / skip)
        ring: deque = deque([0.0] * Fft.N, maxlen=Fft.N)
        unknown = ctypes.POINTER(i["IUnknown"])()
        client.GetService(ctypes.byref(i["IAudioCaptureClient"]._iid_), ctypes.byref(unknown))
        capture = unknown.QueryInterface(i["IAudioCaptureClient"])
        client.Start()
        try:
            heard = checked = made = time.monotonic()
            size, data, frames, flags = ctypes.c_uint32(), ctypes.POINTER(ctypes.c_ubyte)(), ctypes.c_uint32(), ctypes.c_ulong()
            while going():
                time.sleep(0.016)
                tick()
                now, fresh = time.monotonic(), False
                capture.GetNextPacketSize(ctypes.byref(size))
                while size.value:
                    capture.GetBuffer(ctypes.byref(data), ctypes.byref(frames), ctypes.byref(flags), None, None)
                    n = int(frames.value)
                    try:
                        raw = b"" if flags.value & 2 or not n else ctypes.string_at(data, n * frame)  # 2: silent
                    finally:
                        capture.ReleaseBuffer(n)
                    if raw:
                        a = array(code)
                        a.frombytes(raw)
                        left, right = a[0::channels], a[min(1, channels - 1)::channels]
                        both = [(x + y) * 0.5 * scale for x, y in zip(left, right, strict=False)]
                        if skip > 1:
                            both = [sum(p) / skip for p in zip(*(both[k::skip] for k in range(skip)), strict=False)]
                        ring.extend(both)
                        fresh = fresh or max(map(abs, both), default=0) > 1e-5
                    capture.GetNextPacketSize(ctypes.byref(size))
                if fresh:
                    heard = now
                    if now - made >= every():
                        made = now
                        publish("bars", bars.of(list(ring)))
                elif now - heard > 3:
                    publish("bars", [0.0] * BARS)
                    return
                if now - checked > 2:  # headphones plugged in: start again on the new device
                    checked = now
                    if not self.still_default():
                        return
        finally:
            client.Stop()


class Sound(threading.Thread):
    """Reads the sound on its own thread and says what it found with publish(kind, value), on this thread.

    kinds: "level" (0-1, while sound is heard; 0 when it stops), "bars" (32 numbers, while the window is open or the bar shows waves), "volume" ((percent, muted)).
    """

    def __init__(self, publish, speakers=None) -> None:
        super().__init__(daemon=True, name="Melodium sound")
        self.publish = publish
        self._make = speakers or Speakers
        self.watching = threading.Event()   # the window is open: volume and spectrum
        self.waves = threading.Event()      # the bar shows waves: the level
        self._asked: dict = {}
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stopped = False

    def ask(self, what: str, value) -> None:
        with self._lock:
            self._asked[what] = value
        self._wake.set()

    def watch(self, on: bool) -> None:
        (self.watching.set if on else self.watching.clear)()
        self._wake.set()

    def show_waves(self, on: bool) -> None:
        (self.waves.set if on else self.waves.clear)()
        self._wake.set()

    def stop(self) -> None:
        self._stopped = True
        self._wake.set()

    def _going(self) -> bool:
        return (self.watching.is_set() or self.waves.is_set()) and not self._stopped and not self._asked

    def _every(self) -> float:
        return 0.0 if self.watching.is_set() else 1 / 30  # the bar's small waves are smoothed in QML: 30 a second is plenty

    def run(self) -> None:
        if WINDOWS:
            com()
        failed: set[str] = set()
        speakers, failures = None, 0
        level, heard, quiet = Level(), 0.0, True
        while not self._stopped:
            try:
                if speakers is None or time.monotonic() - getattr(speakers, "made", 0) > 3 and not speakers.still_default():
                    speakers = self._make()
                    speakers.made = time.monotonic()
                with self._lock:
                    asked, self._asked = self._asked, {}
                for what, value in asked.items():
                    speakers.set_volume(int(value)) if what == "volume" else speakers.set_mute(bool(value))
                if self.watching.is_set():
                    self.publish("volume", speakers.read_volume())
                peak = speakers.peak()
                now = time.monotonic()
                if peak > 0.0005:
                    heard = now
                loud = now - heard < 2.0
                if (self.watching.is_set() or self.waves.is_set()) and loud and not asked:
                    read_at = [now]

                    def tick(s=speakers, read_at=read_at) -> None:  # the bar's waves and the volume go on while the spectrum is read
                        if self.waves.is_set():
                            self.publish("level", level.of(s.peak()))
                        if self.watching.is_set() and time.monotonic() - read_at[0] > 0.5:
                            read_at[0] = time.monotonic()
                            self.publish("volume", s.read_volume())

                    speakers.listen(self._going, self.publish, tick, self._every)  # comes back when something is asked, nobody looks, it is quiet or the device changes
                    continue
                if self.waves.is_set() and loud:
                    quiet = False
                    self.publish("level", level.of(peak))
                    self._wake.wait(0.033)
                elif not quiet:
                    quiet = True
                    self.publish("level", 0.0)
                    self.publish("bars", [0.0] * BARS)
                elif self.watching.is_set() or self.waves.is_set():
                    self._wake.wait(0.5 if self.watching.is_set() else 0.25)
                else:  # nobody looks: nothing is read until the window opens or the bar wants waves
                    self._wake.wait(30)
                self._wake.clear()
                failed.clear()
                failures = 0
            except Exception as error:  # noqa: BLE001  (no device, a device that went away: try again in a moment)
                if type(error).__name__ not in failed:
                    failed.add(type(error).__name__)
                    log.warning("The sound could not be read: %s: %s", type(error).__name__, error)
                speakers = None
                failures += 1
                if failures == 2:  # not a device changing over: no volume to show, rather than what was true before
                    self.publish("volume", (-1, False))
                self._wake.wait(2)
                self._wake.clear()
