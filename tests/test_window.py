"""Melodium's window and bar waves inside a host, on Qt's offscreen platform, with made-up sessions and speakers: nothing real is read or steered."""

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

from iumkit.manifest import Manifest

from melodium.main import HERE

SCRIPT = """
    import json, sys, time
    from pathlib import Path
    import iumkit
    import iumkit.outside
    from PySide6.QtCore import Property, QObject, QPointF, Qt, QUrl, qInstallMessageHandler
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlComponent, QQmlContext, QQmlEngine
    from PySide6.QtQuick import QQuickWindow
    from PySide6.QtTest import QTest
    app = QGuiApplication([])
    warnings = []
    qInstallMessageHandler(lambda kind, where, text: warnings.append(text))
    sys.path.insert(0, sys.argv[1])
    iumkit.outside.OutsideClicks.start = lambda self: None  # it reads the real mouse: a click on the real screen would close this window
    from fake import FakeMedia, FakeSound, cover_png
    from iumkit.paths import module_root
    from iumkit.theme import Theme
    from melodium.main import HERE, Melodium
    from melodium.player import Player

    class Host:
        theme = Theme()
        def neighbour(self, module_id):
            return None

    class Bar(QObject):
        height = Property(int, lambda self: 28, constant=True)

    def events(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            app.processEvents()

    def tree(item):
        yield item
        for child in item.childItems():
            yield from tree(child)

    def click(window, item, x=None, y=None):
        point = item.mapToScene(QPointF(item.width() / 2 if x is None else x, item.height() / 2 if y is None else y)).toPoint()
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
        events(0.2)

    media, sound = FakeMedia(), FakeSound()
    player = Player(module_root("melodium"), media=media, sound=sound)
    module = Melodium(app, host=Host(), player=player)
    module.settings.set("language", "tr")
    song = {"title": "Bir Şarkı", "artist": "Bir Grup", "playing": True, "length": 200.0, "position": 50.0, "stamp": time.time(), "coverKey": "a",
            "app": "spotify#1", "apps": [{"id": "spotify#1", "name": "Spotify", "playing": True}, {"id": "chrome#1", "name": "Chrome", "playing": False}],
            "canPrevious": True, "canNext": True, "canSeek": True, "cover": cover_png()}
    events(0.3)
"""


def run(tmp_path, body: str) -> dict:
    script = tmp_path / "offscreen.py"
    script.write_text(textwrap.dedent(SCRIPT) + textwrap.dedent(body), encoding="utf-8")
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QPA_FONTDIR": "C:/Windows/Fonts", "IUM_HOME": str(tmp_path / "ium"), "PYTHONIOENCODING": "utf-8"}
    done = subprocess.run([sys.executable, str(script), str(Path(__file__).parent)], env=env, capture_output=True, text=True, encoding="utf-8", timeout=90, check=False)
    assert done.returncode == 0, done.stderr
    result = json.loads(done.stdout.strip().splitlines()[-1])
    assert result.pop("warnings") == [], done.stdout
    return result


def test_manifest_brings_the_waves_beside_the_clock():
    manifest = Manifest.load(HERE / "module.json")
    assert [(p.id, p.capsule, p.order) for p in manifest.bar] == [("waves-left", "center", 40), ("waves-right", "center", 60)]
    assert all((HERE / p.qml).is_file() for p in manifest.bar)


def test_the_window(tmp_path):
    result = run(tmp_path, """
        result = {"waves at start": sound.waves}
        module.handle("show")
        events(1.2)
        root = module.window.root()
        window = root.window()
        named = lambda name: next(i for i in tree(root) if i.objectName() == name)
        result["empty"] = [i.property("text") for i in tree(root) if i.isVisible() and i.property("text") == "Şu an bir şey çalmıyor"]
        result["watching"] = [media.fast, sound.watching]
        player._from_media.emit(song)
        player._from_sound.emit("volume", (40, False))
        events(1.2)
        result["title"] = named("title").property("text")
        result["cover shown"] = named("cover").isVisible()
        click(window, named("toggle"))
        click(window, named("next"))
        click(window, named("previous"))
        wave = named("wave")
        click(window, wave, 8 + (wave.width() - 16) * 0.25)
        click(window, named("app Chrome"))
        volume = named("volume")
        click(window, volume, 6 + 124 * 0.3)
        click(window, named("mute"))
        root.forceActiveFocus()
        for key in (Qt.Key.Key_Space, Qt.Key.Key_Right, Qt.Key.Key_Left):
            QTest.keyClick(window, key)
        events(0.2)
        result["media"] = media.done
        result["sound"] = sound.asked
        window.grabWindow().save(sys.argv[1] + "/../../melodium-window.png") if "--save" in sys.argv else None
        click(window, named("gearButton"))
        events(0.4)
        result["waves switch"] = named("switch waves").isVisible()
        click(window, named("switch waves"))
        result["waves after switch"] = [module.settings.get("waves"), sound.waves]
        root.dismiss()
        events(0.6)
        result["after closing"] = [media.fast, sound.watching]
        result["warnings"] = [w for w in warnings if "qml" in w.lower()]
        module.stop()
        print(json.dumps(result, ensure_ascii=False))
    """)
    assert result["waves at start"] is True  # inside a host, with the setting on
    assert result["empty"] == ["Şu an bir şey çalmıyor"]
    assert result["watching"] == [True, True]
    assert result["title"] == "Bir Şarkı" and result["cover shown"]
    seek = [m for m in result["media"] if isinstance(m, list)]
    assert result["media"][:3] == ["toggle", "next", "previous"] and seek and abs(seek[0][1] - 50) < 3
    assert "pick:chrome#1" in result["media"]
    assert result["media"][-3:] == ["toggle", "next", "previous"]
    assert result["sound"][0][0] == "volume" and 25 <= result["sound"][0][1] <= 35 and result["sound"][-1] == ["mute", True]
    assert result["waves switch"] and result["waves after switch"] == [False, False]
    assert result["after closing"] == [False, False]


def test_the_bar_waves_come_with_sound_and_open_melodium(tmp_path):
    result = run(tmp_path, """
        opened = []
        module.open_at = lambda command, anchor: opened.append(command)
        engine = QQmlEngine()
        engine.addImportPath(str(Path(iumkit.__file__).parent / "qml"))
        context = QQmlContext(engine.rootContext())
        for name, value in {**module.piece_context(), "bar": Bar()}.items():
            context.setContextProperty(name, value)
        window = QQuickWindow()
        window.resize(400, 36)
        pieces, components = [], []  # a component that goes takes what it made with it
        for piece in module.manifest.bar:
            component = QQmlComponent(engine, QUrl.fromLocalFile(str(HERE / piece.qml)))
            components.append(component)
            made = component.create(context)
            if made is None:
                raise SystemExit(component.errorString())
            made.setParentItem(window.contentItem())
            made.setX(len(pieces) * 200)
            pieces.append(made)
        events(0.4)
        result = {"quiet": [p.width() for p in pieces]}
        player._from_sound.emit("level", 0.6)
        player.bars.emit([0.9 - i / 40 for i in range(32)])
        events(0.6)
        window.grabWindow().save(sys.argv[1] + "/../bar-waves.png") if len(sys.argv) > 2 else None
        result["sound"] = [round(p.width()) for p in pieces]
        click(window, pieces[1])
        QTest.mouseClick(window, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, pieces[0].mapToScene(QPointF(40, 14)).toPoint())
        events(0.2)
        result["opened"], result["media"] = opened, media.done
        player._quiet.stop()
        player._audible = False
        player.audibleChanged.emit()
        events(0.6)
        result["quiet again"] = [p.width() for p in pieces]
        result["warnings"] = [w for w in warnings if "qml" in w.lower()]
        module.stop()
        print(json.dumps(result, ensure_ascii=False))
    """)
    assert result["quiet"] == [0, 0]
    assert result["sound"] == [94, 94]
    assert result["opened"] == ["show"] and result["media"] == ["toggle"]
    assert result["quiet again"] == [0, 0]
