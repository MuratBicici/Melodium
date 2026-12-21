"""What QML sees: the song, the sound's level and bars, the volume, and the buttons; and what the other modules ask (Questium).

The media sessions and the sound are read on threads of their own (media.py, audio.py); their answers come here through
signals. The cover is turned into pictures here, on the main thread: a rounded cover, a blurred backdrop the size of the
card, and the window's colours.
"""

import logging
import time
from pathlib import Path

from PySide6.QtCore import Property, QObject, QRectF, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QImage, QPainter, QPainterPath

from .audio import BARS, Sound
from .colors import blurred, palette
from .media import Media

log = logging.getLogger("melodium")
CARD = (780, 356)        # the card the backdrop is made for, in points
COVER, COVER_RADIUS = 188, 20
SHARP = 2                # pictures are made at twice their size: sharp at 150 % and 200 %
QUIET_AFTER = 2.5        # s without sound before the bar's waves go


def rounded(image: QImage, width: int, height: int, radius: float) -> QImage:
    """The image filling width x height (cropped, not stretched) with round corners, transparent outside them."""
    out = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    out.fill(Qt.GlobalColor.transparent)
    scaled = image.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, width, height), radius, radius)
    painter.setClipPath(path)
    painter.drawImage((width - scaled.width()) // 2, (height - scaled.height()) // 2, scaled)
    painter.end()
    return out


class Player(QObject):
    changed = Signal()               # the song
    levelChanged = Signal()
    audibleChanged = Signal()
    bars = Signal(list)              # 32 numbers 0-1, while the window is open and something plays
    soundChanged = Signal()          # volume or mute
    _from_media = Signal(dict)
    _from_sound = Signal(str, object)

    def __init__(self, folder: Path, media=None, sound=None, now=time.monotonic) -> None:
        super().__init__()
        self.folder = folder
        self._now = now
        self._state: dict = {}
        self._pictures = {"cover": "", "backdrop": "", "colors": {}}
        self._made = 0
        self._level = 0.0
        self._heard = float("-inf")
        self._audible = False
        self._volume, self._muted = -1, False
        self._from_media.connect(self._took_media)
        self._from_sound.connect(self._took_sound)
        self.media = media or Media(self._from_media.emit)
        self.sound = sound or Sound(self._from_sound.emit)
        self._quiet = QTimer(self, interval=500)
        self._quiet.timeout.connect(self._check_quiet)
        self.media.start()
        self.sound.start()

    # --- from the threads ---
    def _took_media(self, state: dict) -> None:
        state = dict(state)
        cover = state.pop("cover", None)
        if not state:  # nothing plays
            self._pictures = {"cover": "", "backdrop": "", "colors": {}}
        else:
            if cover is not None:
                self._pictures = self._make_pictures(cover)
            state.update(self._pictures)
        if state != self._state:
            self._state = state
            self.changed.emit()

    def _make_pictures(self, data: bytes) -> dict:
        empty = {"cover": "", "backdrop": "", "colors": {}}
        image = QImage.fromData(data) if data else QImage()
        if image.isNull():
            return empty
        try:
            covers = self.folder / "covers"
            covers.mkdir(parents=True, exist_ok=True)
            for old in sorted(covers.glob("*.png"), key=lambda f: f.stat().st_mtime)[:-2]:  # the last pair stays: the window fades from it
                old.unlink(missing_ok=True)
            self._made += 1
            stamp = f"{int(time.time())}-{self._made}"
            front, back = covers / f"cover-{stamp}.png", covers / f"backdrop-{stamp}.png"
            rounded(image, COVER * SHARP, COVER * SHARP, COVER_RADIUS * SHARP).save(str(front))
            rounded(blurred(image), CARD[0] * SHARP, CARD[1] * SHARP, 30 * SHARP).save(str(back))
            return {"cover": front.as_uri(), "backdrop": back.as_uri(), "colors": palette(image)}
        except OSError as error:
            log.warning("The cover could not be kept: %s", error)
            return empty

    def _took_sound(self, kind: str, value) -> None:
        if kind == "level":
            if value > 0:
                self._heard = self._now()
                if not self._audible:
                    self._audible = True
                    self._quiet.start()
                    self.audibleChanged.emit()
            if value != self._level:
                self._level = value
                self.levelChanged.emit()
        elif kind == "bars":
            self.bars.emit(value)
        elif kind == "volume":
            volume, muted = value
            if (volume, muted) != (self._volume, self._muted):
                self._volume, self._muted = volume, muted
                self.soundChanged.emit()

    def _check_quiet(self) -> None:
        if self._audible and self._now() - self._heard > QUIET_AFTER:
            self._audible = False
            self._quiet.stop()
            self.audibleChanged.emit()

    # --- for QML ---
    state = Property("QVariantMap", lambda self: self._state, notify=changed)
    level = Property(float, lambda self: self._level, notify=levelChanged)
    audible = Property(bool, lambda self: self._audible, notify=audibleChanged)
    volume = Property(int, lambda self: self._volume, notify=soundChanged)
    muted = Property(bool, lambda self: self._muted, notify=soundChanged)
    barCount = Property(int, lambda self: BARS, constant=True)

    @Slot()
    def toggle(self) -> None:
        self.media.command("toggle")

    @Slot()
    def previous(self) -> None:
        self.media.command("previous")

    @Slot()
    def next(self) -> None:
        self.media.command("next")

    @Slot(float)
    def seek(self, seconds: float) -> None:
        self.media.command("seek", seconds)

    @Slot(str)
    def pick(self, app: str) -> None:
        self.media.command("pick:" + app)

    @Slot(int)
    def setVolume(self, percent: int) -> None:
        percent = max(0, min(100, int(percent)))
        self.sound.ask("volume", percent)
        if percent != self._volume:  # shown at once; what Windows says comes with the next reading
            self._volume = percent
            self.soundChanged.emit()

    @Slot(bool)
    def setMuted(self, on: bool) -> None:
        self.sound.ask("mute", on)
        if on != self._muted:
            self._muted = on
            self.soundChanged.emit()

    def watch(self, on: bool) -> None:
        """The window opened or closed: read fast and hear the spectrum only while it is open."""
        self.media.watch(on)
        self.sound.watch(on)

    def show_waves(self, on: bool) -> None:
        self.sound.show_waves(on)

    def stop(self) -> None:
        self.media.stop()
        self.sound.stop()
