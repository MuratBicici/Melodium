"""Stand-ins for Windows' media sessions and speakers: the tests read and change nothing real."""


class FakeMedia:
    def __init__(self):
        self.done = []
        self.fast = None
        self.started = self.stopped = False

    def start(self):
        self.started = True

    def watch(self, fast):
        self.fast = fast

    def command(self, what, value=0.0):
        self.done.append((what, value) if what == "seek" else what)

    def stop(self):
        self.stopped = True


class FakeSound:
    def __init__(self):
        self.asked = []
        self.watching = self.waves = None
        self.started = self.stopped = False

    def start(self):
        self.started = True

    def ask(self, what, value):
        self.asked.append((what, value))

    def watch(self, on):
        self.watching = on

    def show_waves(self, on):
        self.waves = on

    def stop(self):
        self.stopped = True


class FakeSpeakers:
    """For Sound's own loop: a peak that the test sets, and what was asked of it."""

    def __init__(self, peaks):
        self.peaks = peaks
        self.done = []
        self.volume = (40, False)

    def still_default(self):
        return True

    def peak(self):
        return self.peaks[0]

    def read_volume(self):
        return self.volume

    def set_volume(self, percent):
        self.done.append(("volume", percent))
        self.volume = (percent, self.volume[1])

    def set_mute(self, on):
        self.done.append(("mute", on))

    def listen(self, going, publish, tick=lambda: None, every=lambda: 0.0):
        import time

        while going() and self.peaks[0] > 0:
            publish("bars", [0.5] * 32)
            tick()
            time.sleep(0.016)


def cover_png(color="#d0306a", size=64) -> bytes:
    """A made-up cover: one strong colour and a little white."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtGui import QColor, QImage, QPainter

    image = QImage(size, size, QImage.Format.Format_RGB32)
    image.fill(QColor(color))
    painter = QPainter(image)
    painter.fillRect(0, 0, size // 4, size // 4, QColor("white"))
    painter.end()
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data)
