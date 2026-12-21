"""The window's colours from the song's cover, and the cover's soft blurred copy for the background.

The same way the author's gallery takes colours from the wallpaper: the two strongest hues of the cover become the accents,
the first one a dark background; the accents are lightened until text in them reads on that background.
"""

import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage


def _hsl(r, g, b):
    r, g, b = r / 255, g / 255, b / 255
    high, low = max(r, g, b), min(r, g, b)
    light, spread = (high + low) / 2, high - low
    if spread == 0:
        return 0.0, 0.0, light
    saturation = spread / (1 - abs(2 * light - 1))
    hue = ((g - b) / spread) % 6 if high == r else (b - r) / spread + 2 if high == g else (r - g) / spread + 4
    return hue * 60, min(saturation, 1.0), light


def _rgb(h, s, light):
    h %= 360
    c = (1 - abs(2 * light - 1)) * s
    x, m = c * (1 - abs((h / 60) % 2 - 1)), light - c / 2
    part = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][int(h // 60) % 6]
    return tuple(int((v + m) * 255 + 0.5) for v in part)


def _luminance(color):
    v = [x / 255 / 12.92 if x / 255 <= 0.03928 else ((x / 255 + 0.055) / 1.055) ** 2.4 for x in color]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def _accent(h, s, base):
    light = 0.62
    while light < 0.90:
        color = _rgb(h, s, light)
        if (_luminance(color) + 0.05) / (_luminance(base) + 0.05) >= 7:  # text in it reads on every cover
            return color
        light += 0.02
    return _rgb(h, s, 0.90)


def palette(image: QImage) -> dict:
    """base, surface, hover, border, text, muted, accent, accent2 as #rrggbb: the theme's own names."""
    small = image.scaled(48, 48, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    small = small.convertToFormat(QImage.Format.Format_RGBX8888)
    data = bytes(small.constBits())[:48 * 48 * 4]
    weight, cx, cy, sat = ([0.0] * 36 for _ in range(4))
    for i in range(0, len(data), 4):
        h, s, light = _hsl(data[i], data[i + 1], data[i + 2])
        chroma = s * (1 - abs(2 * light - 1))
        if chroma < 0.10 or light < 0.12 or light > 0.94:
            continue
        d, w = int(h // 10) % 36, chroma * chroma
        weight[d] += w
        cx[d] += w * math.cos(math.radians(h))
        cy[d] += w * math.sin(math.radians(h))
        sat[d] += w * s
    if sum(weight) / 2304 < 0.0002:  # a black and white cover
        h1 = h2 = 230.0
        s1 = s2 = 0.10
        base_s = 0.06
    else:
        smooth = [weight[i] + 0.5 * (weight[i - 1] + weight[(i + 1) % 36]) for i in range(36)]

        def read(i):
            near = [(i - 1) % 36, i, (i + 1) % 36]
            return math.degrees(math.atan2(sum(cy[j] for j in near), sum(cx[j] for j in near))) % 360, sum(sat[j] for j in near) / sum(weight[j] for j in near)

        a = max(range(36), key=smooth.__getitem__)
        h1, d1 = read(a)
        far = [i for i in range(36) if min(abs(i - a), 36 - abs(i - a)) >= 5 and weight[i] > 0]
        b = max(far, key=smooth.__getitem__) if far else -1
        h2, d2 = read(b) if b >= 0 and smooth[b] >= 0.12 * smooth[a] else ((h1 + 40) % 360, d1)
        s1, s2 = (max(0.50, min(0.85, d)) for d in (d1, d2))
        base_s = 0.24
    base = _rgb(h1, base_s, 0.10)
    colors = {"base": base, "surface": _rgb(h1, base_s, 0.17), "hover": _rgb(h1, base_s, 0.25), "border": _rgb(h1, base_s, 0.28),
              "text": _rgb(h1, base_s + 0.06, 0.92), "muted": _rgb(h1, base_s * 0.8, 0.74), "accent": _accent(h1, s1, base), "accent2": _accent(h2, s2, base)}
    return {k: "#{:02x}{:02x}{:02x}".format(*v) for k, v in colors.items()}


def blurred(image: QImage) -> QImage:
    """A very soft copy for the background: shrinking and growing in steps is cheaper than a blur filter."""
    smooth, any_ratio = Qt.TransformationMode.SmoothTransformation, Qt.AspectRatioMode.IgnoreAspectRatio
    out = image.convertToFormat(QImage.Format.Format_RGB32)
    for side in (96, 10, 20, 40, 80, 160):
        out = out.scaled(side, side, any_ratio, smooth)
    return out
