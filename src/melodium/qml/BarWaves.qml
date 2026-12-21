import QtQuick

// Melodium's waves on the bar, one on each side of the clock, while sound is heard: the sound's spectrum in ten bands as a
// filled wave, mirrored above and below, the bass next to the clock, both ends fading out. As the author's YASB bar had them.
// A click opens Melodium under them; a right click plays or pauses.
Item {
    id: waves
    objectName: "melodiumWaves " + side
    property string side: "left"              // which side of the clock
    readonly property bool shown: player.audible && settings.values.waves
    readonly property int bands: 10
    readonly property int span: 90
    property var target: new Array(bands).fill(0)
    property var drawn: new Array(bands).fill(0)
    property real still: 0                     // how far the drawn wave is from what was heard
    implicitWidth: shown ? span + 4 : 0
    height: bar.height
    clip: true
    visible: width > 0.5
    Behavior on implicitWidth { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }

    Connections {
        target: player
        function onBars(v) {  // 32 bars, low to high: ten bands, each the mean of its share
            const t = []
            for (let i = 0; i < waves.bands; i++) {
                const from = Math.floor(i * v.length / waves.bands), to = Math.max(from + 1, Math.floor((i + 1) * v.length / waves.bands))
                let sum = 0
                for (let j = from; j < to; j++) sum += v[j] || 0
                t.push(sum / (to - from))
            }
            waves.target = t
            waves.still = 1
        }
    }
    onShownChanged: if (!shown) { target = new Array(bands).fill(0); still = 1 }
    FrameAnimation {
        running: waves.visible && waves.still > 0.002
        onTriggered: {
            const step = Math.min(frameTime, 0.05), up = 1 - Math.exp(-18 * step), down = 1 - Math.exp(-6 * step)
            let far = 0
            for (let i = 0; i < waves.bands; i++) {
                const t = waves.target[i], d = waves.drawn[i]
                waves.drawn[i] = d + (t - d) * (t > d ? up : down)
                far = Math.max(far, Math.abs(t - waves.drawn[i]))
            }
            waves.still = far
            canvas.requestPaint()
        }
    }
    Canvas {  // drawn at the screen's own pixels: Canvas is blurry at 150 % otherwise
        id: canvas
        readonly property real ratio: Screen.devicePixelRatio
        readonly property int tall: 20
        width: waves.span * ratio; height: tall * ratio
        scale: 1 / ratio; transformOrigin: Item.TopLeft
        x: waves.side === "left" ? waves.width - waves.span - 2 : 2
        y: Math.round((waves.height - tall) / 2)
        onPaint: {
            const c = getContext("2d"), w = waves.span, h = tall, mid = h / 2, half = h / 2 - 1, n = waves.bands, left = waves.side === "left"
            c.reset(); c.scale(ratio, ratio)
            const xs = [], tops = []
            for (let k = 0; k < n; k++) {
                const v = waves.drawn[left ? n - 1 - k : k]  // the bass next to the clock
                xs.push((k + 0.5) * w / n)
                tops.push(Math.max(0.6, half * Math.min(1, v)))
            }
            c.beginPath()
            c.moveTo(0, mid)
            for (let k = 0; k < n; k++) {  // above: a curve through the middles, the bands as its handles
                const nx = k + 1 < n ? (xs[k] + xs[k + 1]) / 2 : w, ny = k + 1 < n ? mid - (tops[k] + tops[k + 1]) / 2 : mid
                c.quadraticCurveTo(xs[k], mid - tops[k], nx, ny)
            }
            for (let k = n - 1; k >= 0; k--) {  // below, the same mirrored, back to the start
                const nx = k > 0 ? (xs[k] + xs[k - 1]) / 2 : 0, ny = k > 0 ? mid + (tops[k] + tops[k - 1]) / 2 : mid
                c.quadraticCurveTo(xs[k], mid + tops[k], nx, ny)
            }
            c.closePath()
            const fill = c.createLinearGradient(0, 0, w, 0)
            fill.addColorStop(0, left ? theme.colors.accent2 : theme.colors.accent)
            fill.addColorStop(1, left ? theme.colors.accent : theme.colors.accent2)
            c.fillStyle = fill
            c.fill()
            const outer = 24, inner = 14, fade = c.createLinearGradient(0, 0, w, 0)  // both ends fade: the outer one longer
            fade.addColorStop(0, "transparent")
            fade.addColorStop((left ? outer : inner) / w, "white")
            fade.addColorStop(1 - (left ? inner : outer) / w, "white")
            fade.addColorStop(1, "transparent")
            c.globalCompositeOperation = "destination-in"
            c.fillStyle = fade
            c.fillRect(0, 0, w, h)
        }
    }
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: Qt.PointingHandCursor
        onClicked: e => {
            if (e.button === Qt.RightButton) { player.toggle(); return }
            const p = waves.mapToGlobal(0, 0)
            module.open("show", p.x, p.y, waves.width, waves.height)
        }
    }
}
