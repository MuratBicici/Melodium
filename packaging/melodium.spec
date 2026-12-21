# pyinstaller packaging/melodium.spec   ->   dist/Melodium
from iumkit.packaging import build

build("melodium", SPECPATH)
