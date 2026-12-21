"""Puts the engine, the player and the window together."""

from pathlib import Path
from typing import ClassVar

from iumkit.manifest import Manifest
from iumkit.module import Module, run
from iumkit.paths import module_root
from PySide6.QtCore import QRect, Slot
from PySide6.QtGui import QCursor, QGuiApplication

from .player import Player

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT = 800, 380


def place(anchor: QRect, screen: QRect) -> tuple[QRect, dict]:
    """In the middle of the screen, under the clock, whichever wave was clicked; at the foot if the anchor is in the lower half."""
    width, height = min(WIDTH, screen.width()), min(HEIGHT, screen.height())
    below = anchor.center().y() > screen.center().y()
    left = screen.left() + (screen.width() - width) // 2
    top = screen.bottom() + 1 - height if below else screen.top()
    return QRect(left, top, width, height), {"fromBottom": below}


class Melodium(Module):
    defaults: ClassVar[dict] = {"shortcut": "ctrl+alt+p", "waves": True, "wheel": 2}

    def __init__(self, qt, manifest=None, folder=HERE, host=None, player=None) -> None:
        super().__init__(qt, manifest or Manifest.load(HERE / "module.json"), folder, host=host)
        self.player = player or Player(module_root(self.manifest.id))
        self._hosted = host is not None
        self.settings.changed.connect(lambda key: self._waves() if key == "waves" else None)
        self._waves()

    def _waves(self) -> None:
        """The level is read only while the bar can show it: inside Corium, with the setting on."""
        self.player.show_waves(self._hosted and bool(self.settings.get("waves")))

    def context(self):
        return {"player": self.player, "melodium": self}

    def area(self, command: str):
        if command != "settings":
            self.player.watch(True)
        if self.anchor is not None:  # the bar piece that was clicked
            screen = QGuiApplication.screenAt(self.anchor.center()) or QGuiApplication.primaryScreen()
            return place(self.anchor, screen.availableGeometry())
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        free = screen.availableGeometry()
        icon = self.tray.geometry() if self.tray else QRect()
        if icon.isValid() and screen.geometry().contains(icon.center()):
            return place(icon, free)
        return place(QRect(free.center().x(), free.top(), 1, 1), free)

    @Slot()
    def closed(self) -> None:
        super().closed()
        self.player.watch(False)

    def stop(self) -> None:
        self.player.stop()
        super().stop()


def main() -> int:
    return run(Melodium, HERE)
