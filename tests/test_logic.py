"""Melodium's parts without a window: the spectrum, the level, the app names, the colours, the player and the sound loop."""

import math
import time

from fake import FakeMedia, FakeSound, FakeSpeakers, cover_png
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage

from melodium.audio import BARS, Bars, Level, Sound
from melodium.colors import blurred, palette
from melodium.main import HEIGHT, WIDTH, place
from melodium.media import Media, app_name
from melodium.player import Player


def wait(qt, done, seconds=3.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        qt.processEvents()
        if done():
            return True
        time.sleep(0.01)
    return False


def test_a_low_tone_lights_the_low_bars_and_a_high_one_the_high():
    bars = Bars(24000)
    tone = lambda hz: [math.sin(2 * math.pi * hz * i / 24000) for i in range(512)]
    low, high = bars.of(tone(80)), Bars(24000).of(tone(6000))
    assert len(low) == BARS and all(0 <= v <= 1 for v in low + high)
    assert max(range(BARS), key=low.__getitem__) < 5
    assert max(range(BARS), key=high.__getitem__) > 24
    assert Bars(24000).of([0.0] * 512) == [0.0] * BARS


def test_the_level_follows_the_song_not_its_loudness():
    quiet, loud = Level(), Level()
    a, b = [], []
    for i in range(1500):  # some seconds of a song
        swing = 0.5 + 0.5 * math.sin(i / 3)
        a.append(quiet.of(0.05 + 0.05 * swing))
        b.append(loud.of(0.5 + 0.5 * swing))
    a, b = a[-60:], b[-60:]
    assert abs(sum(a) - sum(b)) / 60 < 0.2 and max(a) - min(a) > 0.6  # a quiet song swings a little less: hiss is not lifted and all(0 <= v <= 1 for v in a + b)
    assert Level().of(0.0) == 0.0


def test_app_names_read_well():
    assert app_name("SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify") == "Spotify"
    assert app_name("308046B0AF4A39CB") == "Firefox"
    assert app_name("MSEdge") == "Edge"
    assert app_name("com.groovium.desktop") == "Groovium"
    assert app_name("C:\\Program Files\\VideoLAN\\VLC\\vlc.exe") == "VLC"
    assert app_name("Microsoft.ZuneMusic_8wekyb3d8bbwe!Microsoft.ZuneMusic") == "Media Player"


def test_the_window_opens_in_the_middle_whichever_wave_was_clicked():
    screen = QRect(0, 36, 1707, 1031)
    middle = QRect((1707 - WIDTH) // 2, 36, WIDTH, HEIGHT)
    assert place(QRect(760, 4, 94, 28), screen) == (middle, {"fromBottom": False})  # the left wave
    assert place(QRect(950, 4, 94, 28), screen) == (middle, {"fromBottom": False})  # the right one
    rect, props = place(QRect(10, 1040, 20, 20), screen)
    assert rect.left() == middle.left() and rect.bottom() == screen.bottom() and props == {"fromBottom": True}


def test_cover_colours_read_and_follow_the_cover(qt):
    red = QImage.fromData(cover_png("#d0306a"))
    colors = palette(red)
    assert set(colors) == {"base", "surface", "hover", "border", "text", "muted", "accent", "accent2"}
    base, accent = QColor(colors["base"]), QColor(colors["accent"])
    assert base.lightnessF() < 0.2 and accent.lightnessF() > 0.55
    assert abs(accent.hslHueF() * 360 - QColor("#d0306a").hslHueF() * 360) < 20
    grey = palette(QImage.fromData(cover_png("#808080")))  # no colour at all: calm greys, still readable
    assert QColor(grey["accent"]).hslSaturationF() < 0.2
    assert blurred(red).size().width() == 160


def test_the_player_keeps_the_song_its_pictures_and_steers(qt, tmp_path):
    media, sound = FakeMedia(), FakeSound()
    player = Player(tmp_path, media=media, sound=sound)
    assert media.started and sound.started
    changes = []
    player.changed.connect(lambda: changes.append(dict(player.state)))
    song = {"title": "Song", "artist": "Band", "playing": True, "length": 200.0, "position": 10.0, "stamp": time.time(), "coverKey": "a",
            "app": "spotify#1", "apps": [{"id": "spotify#1", "name": "Spotify", "playing": True}], "canPrevious": True, "canNext": True, "canSeek": True}
    player._from_media.emit({**song, "cover": cover_png()})
    assert wait(qt, lambda: changes)
    state = player.state
    assert state["title"] == "Song" and state["cover"].startswith("file:") and state["backdrop"] and state["colors"]["accent"]
    assert len(list((tmp_path / "covers").glob("*.png"))) == 2
    player._from_media.emit({**song, "position": 11.0, "cover": None})  # the same cover: kept, not made again
    assert wait(qt, lambda: len(changes) == 2) and player.state["cover"] == state["cover"]
    player._from_media.emit({**song, "cover": None})
    player._from_media.emit({**song, "cover": None})
    qt.processEvents()
    assert len(changes) <= 4
    first = state["backdrop"]
    player._from_media.emit({**song, "title": "Other", "cover": cover_png("#3060d0")})
    assert wait(qt, lambda: player.state.get("title") == "Other")
    kept = {f.as_uri() for f in (tmp_path / "covers").glob("*.png")}
    assert len(kept) == 4 and first in kept  # the old backdrop is still there while the new one fades in
    player._from_media.emit({})
    assert wait(qt, lambda: player.state == {})
    player.toggle()
    player.next()
    player.previous()
    player.seek(42.5)
    player.pick("chrome#1")
    assert media.done == ["toggle", "next", "previous", ("seek", 42.5), "pick:chrome#1"]
    player.setVolume(130)
    player.setMuted(True)
    assert sound.asked == [("volume", 100), ("mute", True)] and player.volume == 100 and player.muted
    player.watch(True)
    assert media.fast and sound.watching
    player.stop()
    assert media.stopped and sound.stopped


def test_the_player_hears_sound_and_then_quiet(qt, tmp_path):
    clock = [100.0]
    player = Player(tmp_path, media=FakeMedia(), sound=FakeSound(), now=lambda: clock[0])
    player._from_sound.emit("level", 0.4)
    assert wait(qt, lambda: player.audible) and player.level == 0.4
    clock[0] += 1
    player._check_quiet()
    assert player.audible
    clock[0] += 3
    player._check_quiet()
    assert not player.audible
    player._from_sound.emit("volume", (55, True))
    assert wait(qt, lambda: player.volume == 55) and player.muted


def test_the_sound_loop_reads_only_what_is_looked_at():
    peaks = [0.3]
    speakers = FakeSpeakers(peaks)
    got = []
    sound = Sound(lambda kind, value: got.append(kind), speakers=lambda: speakers)
    sound.start()
    time.sleep(0.3)
    assert got == []  # the window is closed and the bar shows no waves: nothing is read
    sound.show_waves(True)
    time.sleep(0.3)
    assert "level" in got and "bars" in got and "volume" not in got  # the bar's waves come from the spectrum
    sound.watch(True)
    time.sleep(0.4)
    assert "bars" in got and "volume" in got
    sound.ask("volume", 70)
    time.sleep(0.3)
    assert ("volume", 70) in speakers.done
    sound.watch(False)
    sound.show_waves(False)
    peaks[0] = 0.0
    time.sleep(2.6)  # quiet for two seconds: one zero, then nothing
    got.clear()
    time.sleep(0.4)
    assert got == []
    sound.stop()
    sound.join(2)
    assert not sound.is_alive()


def test_stopping_the_media_thread_is_not_an_error(monkeypatch, caplog):
    async def forever(self):
        await self._wake.wait()

    monkeypatch.setattr(Media, "_run", forever)
    media = Media(lambda state: None)
    media.start()
    deadline = time.monotonic() + 5
    while not (media.loop and media.loop.is_running()) and time.monotonic() < deadline:
        time.sleep(0.01)
    media.stop()
    media.join(5)
    assert not media.is_alive() and not caplog.records
