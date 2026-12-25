import QtQuick
import QtQuick.Effects
import Ium

// Melodium: what is playing. The cover, its name, the sound's bars, a wave that is also the position, the buttons, the volume.
// The colours come from the cover; without one, from the theme.
Item {
    id: root
    readonly property var t: i18n.t
    readonly property var s: player.state
    readonly property bool there: !!(s && s.title)
    readonly property bool playing: there && !!s.playing
    readonly property string iconFont: ["Segoe Fluent Icons", "Segoe MDL2 Assets"].find(f => Qt.fontFamilies().indexOf(f) >= 0) || "Segoe MDL2 Assets"
    readonly property var c: there && s.colors && s.colors.base ? s.colors : theme.colors
    property color base: c.base;       Behavior on base { ColorAnimation { duration: 600 } }
    property color ink: c.text;        Behavior on ink { ColorAnimation { duration: 600 } }
    property color muted: c.muted;     Behavior on muted { ColorAnimation { duration: 600 } }
    property color accent: c.accent;   Behavior on accent { ColorAnimation { duration: 600 } }
    property color accent2: c.accent2; Behavior on accent2 { ColorAnimation { duration: 600 } }
    property color hover: c.hover;     Behavior on hover { ColorAnimation { duration: 600 } }

    property string panel: ""                 // "" or "settings"
    property bool fromBottom: false
    property bool active: false
    property real shown: 0
    property real arrival: 0
    function prepare() { closing.stop(); shown = 0; arrival = 0; panel = ""; active = true; position = livePosition(); forceActiveFocus(); opening.restart() }
    function dismiss() { if (!active) return; active = false; opening.stop(); closing.restart() }
    function focusLost() { if (active && shown > 0.9) dismiss() }
    function late(i) { const k = Math.max(0, Math.min(1, (arrival - i * 0.07) / 0.6)); return Math.pow(1 - k, 4) }
    function alpha(color, a) { return Qt.rgba(color.r, color.g, color.b, a) }
    function clock(seconds) {
        seconds = Math.max(0, Math.floor(seconds))
        const h = Math.floor(seconds / 3600), m = Math.floor(seconds / 60) % 60
        return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(seconds % 60).padStart(2, "0")
    }
    function livePosition() { return !there ? 0 : Math.min(s.length || 1e9, (s.position || 0) + (s.playing ? Date.now() / 1000 - s.stamp : 0)) }
    ParallelAnimation {
        id: opening
        NumberAnimation { target: root; property: "shown"; to: 1; duration: 480; easing.type: Easing.OutQuint }
        NumberAnimation { target: root; property: "arrival"; from: 0; to: 1; duration: 850 }
    }
    SequentialAnimation {
        id: closing
        NumberAnimation { target: root; property: "shown"; to: 0; duration: 230; easing.type: Easing.InCubic }
        ScriptAction { script: melodium.closed() }
    }

    // --- what moves ---
    property real live: playing ? 1 : 0
    Behavior on live { NumberAnimation { duration: 620; easing.type: Easing.InOutCubic } }
    property var heard: []
    property var heights: new Array(player.barCount).fill(0)
    property real bass: 0                     // the lowest bars: the cover breathes with them
    property real tallest: 0
    property real phase: 0
    property real position: 0
    property real shownPosition: 0
    Connections {
        target: player
        function onBars(v) { root.heard = v }
        function onChanged() { if (!seek.pressed) root.position = root.livePosition() }
    }
    FrameAnimation {
        running: root.active && (root.live > 0 || root.tallest > 0.004 || Math.abs(root.shownPosition - root.position) > 0.02)
        onTriggered: {
            const step = Math.min(frameTime, 0.05)
            if (root.playing && !seek.pressed) root.position = Math.min(root.s.length || 1e9, root.position + step)
            root.shownPosition += (root.position - root.shownPosition) * (1 - Math.exp(-14 * step))
            const up = 1 - Math.exp(-28 * step), down = 1 - Math.exp(-7 * step), h = root.heights
            let low = 0, top = 0
            for (let i = 0; i < h.length; i++) {
                const target = (root.heard[i] || 0) * root.live
                h[i] += (target - h[i]) * (target > h[i] ? up : down)
                if (i < 6) low += h[i]
                top = Math.max(top, h[i])
            }
            root.bass = low / 6; root.tallest = top
            root.phase = (root.phase + step * (2.4 + 2 * root.bass)) % (2 * Math.PI)
            bars.requestPaint(); wave.requestPaint()
        }
    }

    component Words: Text { color: root.ink; font { family: "Segoe UI Variable"; pixelSize: 14; weight: Font.DemiBold } elide: Text.ElideRight }
    component Glyph: Text {
        color: root.ink; font { family: root.iconFont; pixelSize: 16 }
        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
    }
    component Round: Rectangle {
        id: round
        property string glyph
        property bool big: false
        property bool usable: true
        property bool square: false
        signal pressed()
        width: big ? 74 : 50; height: big ? 54 : 50
        anchors.verticalCenter: parent ? parent.verticalCenter : undefined
        radius: roundMouse.containsMouse || square ? 17 : height / 2
        opacity: usable ? 1 : 0.35
        color: big ? (roundMouse.containsMouse ? root.accent2 : root.accent) : root.alpha(roundMouse.containsMouse ? root.accent : root.ink, roundMouse.containsMouse ? 0.92 : 0.14)
        scale: roundMouse.pressed ? 0.92 : 1
        Behavior on radius { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
        Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutBack } }
        Glyph { anchors.centerIn: parent; text: round.glyph; font.pixelSize: round.big ? 20 : 15; color: round.big || roundMouse.containsMouse ? root.base : root.ink }
        MouseArea { id: roundMouse; anchors.fill: parent; enabled: round.usable; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: round.pressed() }
    }
    // A canvas drawn at the screen's own pixels: Canvas is blurry at 150 % otherwise
    component Sharp: Item {
        id: sharp
        property alias canvas: drawn
        signal paint(var context)
        function requestPaint() { drawn.requestPaint() }
        Canvas {
            id: drawn
            readonly property real ratio: Screen.devicePixelRatio
            width: sharp.width * ratio; height: sharp.height * ratio
            scale: 1 / ratio; transformOrigin: Item.TopLeft
            onWidthChanged: requestPaint()
            onPaint: { const context = getContext("2d"); context.reset(); context.scale(ratio, ratio); sharp.paint(context) }
        }
    }

    MouseArea { anchors.fill: parent; onClicked: root.dismiss() }
    Item {
        id: card
        objectName: "card"
        x: 10; width: parent.width - 20; height: parent.height - 12
        y: root.fromBottom ? 4 + (1 - root.shown) * 46 : 8 - (1 - root.shown) * 46
        opacity: Math.min(1, root.shown * 1.3); scale: 0.94 + 0.06 * root.shown
        transformOrigin: root.fromBottom ? Item.Bottom : Item.Top
        MouseArea { anchors.fill: parent }

        Rectangle { anchors.fill: parent; radius: 30; color: root.base }
        Repeater {  // the blurred cover behind everything; a new one fades in over the old
            model: 2
            Image {
                required property int index
                readonly property bool front: index === (backdrops.upper ? 1 : 0)
                anchors.fill: parent
                source: front ? backdrops.now : backdrops.before
                asynchronous: true; fillMode: Image.Stretch
                opacity: (front && status === Image.Ready ? 0.75 : 0); visible: opacity > 0
                Behavior on opacity { NumberAnimation { duration: 800; easing.type: Easing.InOutSine } }
            }
        }
        QtObject {
            id: backdrops
            property bool upper: false
            property string now: ""
            property string before: ""
            readonly property string wanted: root.there ? (root.s.backdrop || "") : ""
            onWantedChanged: { before = now; now = wanted; upper = !upper }
        }
        Rectangle {  // the words read on every cover
            anchors.fill: parent; radius: 30; border { width: 1; color: root.alpha(root.accent, 0.28) }
            gradient: Gradient {
                GradientStop { position: 0; color: root.alpha(root.base, 0.58) }
                GradientStop { position: 1; color: root.alpha(root.base, 0.90) }
            }
        }
        Rectangle {  // settings
            objectName: "gearButton"
            anchors { right: parent.right; top: parent.top; margins: 14 }
            width: 34; height: 34; radius: gearMouse.containsMouse ? 11 : 17; z: 2
            visible: settingsPage.opacity < 1; enabled: !root.panel  // the settings' ground fades in over it
            color: root.alpha(root.ink, gearMouse.containsMouse ? 0.16 : 0)
            Behavior on radius { NumberAnimation { duration: 180 } }
            Icon { id: gearIcon; anchors { centerIn: parent; alignWhenCentered: false } name: "settings"; size: 18; color: gearMouse.containsMouse ? root.accent : root.muted }
            MouseArea { id: gearMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { root.panel = "settings"; root.forceActiveFocus() } onContainsMouseChanged: gearIcon.turn(containsMouse) }
        }

        Words { anchors.centerIn: parent; visible: !root.there && settingsPage.opacity < 1; text: root.t.nothing; font.pixelSize: 16; color: root.muted }

        Item {
            anchors { fill: parent; margins: 26 }
            visible: root.there && settingsPage.opacity < 1; enabled: !root.panel
            Item {
                id: cover
                objectName: "cover"
                width: 188; height: 188
                transform: Translate { x: -root.late(0) * 22 }  // not past the card's edge
                opacity: 1 - root.late(0)
                scale: 0.93 + 0.05 * root.live + 0.02 * root.bass
                Repeater {  // two rings that breathe with the bass
                    model: 2
                    Rectangle {
                        required property int index
                        anchors.centerIn: parent; z: -1 - index
                        width: parent.width + 2 * (index + 1) * (2 + 6 * root.bass) * root.live; height: width
                        radius: 20 + (width - parent.width) / 2; opacity: root.live
                        color: root.alpha(index ? root.accent2 : root.accent, index ? 0.16 : 0.36)
                    }
                }
                Rectangle { anchors.fill: parent; radius: 20; color: root.hover; Glyph { anchors.centerIn: parent; visible: !root.s.cover; text: "\uE8D6"; font.pixelSize: 52; color: root.accent } }
                Image { anchors.fill: parent; source: root.there ? (root.s.cover || "") : ""; asynchronous: true; mipmap: true; retainWhileLoading: true }
            }
            Item {
                anchors { left: cover.right; leftMargin: 30; right: parent.right; rightMargin: 30; top: parent.top }
                height: 188
                transform: Translate { x: root.late(1) * 24 }
                opacity: 1 - root.late(1)
                Words { id: title; objectName: "title"; y: 4; width: parent.width; text: root.s.title || ""; font { pixelSize: 29; weight: Font.Bold } }
                Words { anchors.top: title.bottom; anchors.topMargin: 1; width: parent.width; text: root.s.artist || ""; font.pixelSize: 16; color: root.accent }
                Sharp {  // the bars that move with the sound
                    id: bars
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; bottomMargin: 4 }
                    height: 92
                    onPaint: context => {
                        const n = root.heights.length, step = width / n, w = Math.min(9, step * 0.6)
                        const g = context.createLinearGradient(0, 0, width, 0); g.addColorStop(0, root.accent); g.addColorStop(1, root.accent2)
                        context.fillStyle = g; context.beginPath()
                        for (let i = 0; i < n; i++) { const h = w + (height - w) * root.heights[i]; context.roundedRect(i * step + (step - w) / 2, height - h, w, h, w / 2, w / 2) }
                        context.globalAlpha = 0.35 + 0.6 * root.live; context.fill()
                    }
                    Connections { target: root; function onAccentChanged() { bars.requestPaint(); wave.requestPaint() } function onLiveChanged() { bars.requestPaint() } }
                }
            }
            Item {  // the position, as a wave
                id: timeline
                anchors { left: parent.left; right: parent.right; top: cover.bottom; topMargin: 18 }
                height: 28; opacity: (1 - root.late(2)) * ((root.s.length || 0) > 0 ? 1 : 0)
                Words { id: gone; anchors.verticalCenter: parent.verticalCenter; width: Math.max(46, implicitWidth + 6); text: root.clock(root.position); font.pixelSize: 13; color: root.muted }
                Words { id: total; anchors { right: parent.right; verticalCenter: parent.verticalCenter } width: Math.max(46, implicitWidth + 6); horizontalAlignment: Text.AlignRight; text: root.clock(root.s.length || 0); font.pixelSize: 13; color: root.muted }
                Sharp {
                    id: wave
                    objectName: "wave"
                    anchors { left: gone.right; right: total.left; verticalCenter: parent.verticalCenter } height: 28
                    readonly property real part: Math.min(1, root.shownPosition / Math.max(1, root.s.length || 1))
                    property real held: seek.containsMouse || seek.pressed ? 1 : 0
                    Behavior on held { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                    onPartChanged: requestPaint()
                    onHeldChanged: requestPaint()
                    onPaint: context => {
                        const mid = height / 2, from = 8, to = width - 8, at = from + (to - from) * part
                        const swing = root.live * (1 - 0.6 * held) * (3 + 6 * root.bass), k = 2 * Math.PI / 38
                        context.lineCap = "round"; context.lineJoin = "round"
                        if (at + 10 < to) { context.strokeStyle = root.alpha(root.ink, 0.22); context.lineWidth = 5; context.beginPath(); context.moveTo(at + 10, mid); context.lineTo(to, mid); context.stroke() }
                        const g = context.createLinearGradient(from, 0, Math.max(from + 1, at), 0); g.addColorStop(0, root.accent); g.addColorStop(1, root.accent2)
                        context.strokeStyle = g; context.lineWidth = 5; context.beginPath()
                        for (let x = from; ; x = Math.min(at, x + 2.5)) {
                            const fade = Math.min(1, (x - from) / 28, (at - x) / 28), y = mid + swing * fade * Math.sin(x * k - root.phase)
                            if (x === from) context.moveTo(x, y); else context.lineTo(x, y)
                            if (x >= at) break
                        }
                        context.stroke()
                        const h = 17 + 3 * held, w = 5 + 2 * held
                        context.fillStyle = root.ink; context.beginPath(); context.roundedRect(at - w / 2, mid - h / 2, w, h, w / 2, w / 2); context.fill()
                    }
                    MouseArea {
                        id: seek
                        anchors.fill: parent; hoverEnabled: true; enabled: !!root.s.canSeek; cursorShape: Qt.PointingHandCursor
                        function put(x) { root.position = Math.max(0, Math.min(1, (x - 8) / (width - 16))) * root.s.length }
                        onPressed: e => put(e.x)
                        onPositionChanged: e => { if (pressed) put(e.x) }
                        onReleased: player.seek(root.position)
                    }
                }
            }
            Item {
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                height: 54; opacity: 1 - root.late(3)
                transform: Translate { y: root.late(3) * 26 }
                Item {  // more apps than fit melt away at the side where they go on
                    id: appMask
                    anchors.fill: appList; visible: false; layer.enabled: appList.longer
                    readonly property real soft: Math.min(0.3, 36 / Math.max(1, width))
                    Rectangle {
                        anchors.fill: parent
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 1 - Math.max(0, Math.min(1, (appList.contentX - appList.originX) / 20))) }
                            GradientStop { position: appMask.soft; color: "white" }
                            GradientStop { position: 1 - appMask.soft; color: "white" }
                            GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 1 - Math.max(0, Math.min(1, (appList.originX + appList.contentWidth - appList.width - appList.contentX) / 20))) }
                        }
                    }
                }
                ListView {  // the apps playing: one is shown and steered
                    id: appList
                    objectName: "apps"
                    currentIndex: (root.s.apps || []).findIndex(a => a.id === root.s.app)  // keeps it in sight
                    highlightMoveDuration: 220
                    function whole(n) { return Math.round(n * Screen.devicePixelRatio) / Screen.devicePixelRatio }  // on whole pixels, or the layer is blurred
                    readonly property bool longer: contentWidth > width + 1
                    layer.enabled: longer
                    layer.effect: MultiEffect { maskEnabled: true; maskSource: appMask; maskThresholdMin: 0.5; maskSpreadAtMin: 1 }
                    y: whole((parent.height - height) / 2); width: whole(buttons.x - 18)
                    height: 36; orientation: ListView.Horizontal; spacing: 6; clip: true; boundsBehavior: Flickable.StopAtBounds
                    model: root.s.apps || []
                    delegate: Rectangle {
                        id: chip
                        required property var modelData
                        readonly property bool chosen: modelData.id === root.s.app
                        objectName: "app " + modelData.name
                        height: 36; width: chipRow.width + 26; radius: chipMouse.containsMouse && !chosen ? 12 : 18
                        color: chosen ? root.alpha(root.accent, 0.26) : root.alpha(root.ink, chipMouse.containsMouse ? 0.16 : 0.07)
                        border { width: chosen ? 1.5 : 0; color: root.accent }
                        Behavior on radius { NumberAnimation { duration: 200 } }
                        Row {
                            id: chipRow; anchors.centerIn: parent; spacing: 7
                            Rectangle { width: 7; height: 7; radius: 4; anchors.verticalCenter: parent.verticalCenter; color: chip.modelData.playing ? root.accent2 : root.alpha(root.ink, 0.35) }
                            Words { text: chip.modelData.name; font.pixelSize: 13; width: Math.min(implicitWidth, 110) }
                        }
                        MouseArea { id: chipMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: player.pick(chip.modelData.id) }
                    }
                }
                Row {
                    id: buttons
                    anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; bottom: parent.bottom }
                    spacing: 12
                    Round { objectName: "previous"; glyph: "\uE892"; usable: !!root.s.canPrevious; onPressed: player.previous() }
                    Round { objectName: "toggle"; glyph: root.playing ? "\uE769" : "\uE768"; big: true; square: root.playing; onPressed: player.toggle() }
                    Round { objectName: "next"; glyph: "\uE893"; usable: !!root.s.canNext; onPressed: player.next() }
                }
                Item {  // the main volume
                    id: volume
                    anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                    width: 214; height: 40; enabled: player.volume >= 0; opacity: enabled ? 1 : 0.45
                    property real target: Math.max(0, player.volume)
                    property real drawn: target
                    property bool mine: false     // the user moves it: what Windows says waits a moment
                    Connections { target: player; function onSoundChanged() { if (!volume.mine) volume.target = Math.max(0, player.volume) } }
                    Timer { id: settle; interval: 900; onTriggered: { volume.mine = false; volume.target = Math.max(0, player.volume) } }
                    function put(v) { mine = true; target = Math.max(0, Math.min(100, Math.round(v))); player.setVolume(target); settle.restart() }
                    Behavior on drawn { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                    onTargetChanged: drawn = target
                    Glyph {
                        width: 34; height: parent.height; text: player.muted ? "\uE74F" : "\uE767"; color: muteMouse.containsMouse ? root.accent : root.ink
                        MouseArea { id: muteMouse; objectName: "mute"; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: player.setMuted(!player.muted) }
                    }
                    Rectangle {
                        x: 40; width: 124; height: volumeMouse.containsMouse || volumeMouse.pressed ? 14 : 10; radius: height / 2; anchors.verticalCenter: parent.verticalCenter
                        color: root.alpha(root.ink, 0.18)
                        Behavior on height { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                        Rectangle { height: parent.height; radius: height / 2; width: height + (parent.width - height) * volume.drawn / 100; color: player.muted ? root.alpha(root.ink, 0.4) : root.accent }
                    }
                    Words { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: player.volume < 0 ? "–" : player.muted ? root.t.muted : root.t.percent.replace("{value}", Math.round(volume.drawn)); font.pixelSize: 13 }
                    MouseArea {
                        id: volumeMouse
                        objectName: "volume"
                        x: 34; width: 136; height: parent.height; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onPressed: e => volume.put((e.x - 6) / 124 * 100)
                        onPositionChanged: e => { if (pressed) volume.put((e.x - 6) / 124 * 100) }
                        onWheel: e => volume.put(volume.target + (e.angleDelta.y > 0 ? 1 : -1) * settings.values.wheel)
                    }
                }
            }
        }

        Rectangle {  // the settings are in the family's colours, not the cover's: they get their own ground
            anchors.fill: parent; radius: 30; color: theme.colors.base; border { width: 1; color: theme.colors.border }
            opacity: settingsPage.opacity; visible: opacity > 0
        }
        SettingsPage {  // ---------- settings ----------
            id: settingsPage
            objectName: "settingsPage"
            x: 26; y: 20; width: parent.width - 52; height: parent.height - 40; settingsCorner: 20
            visible: opacity > 0; opacity: root.panel ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 160 } }
            onBack: { root.panel = ""; root.forceActiveFocus() }
            SettingsGroup {
                title: root.t.player_settings
                SettingSwitch { key: "waves"; visible: system.hosted; text: root.t.waves }  // the waves live on Corium's bar
                SettingChoice { key: "wheel"; text: root.t.wheel; options: [1, 2, 5].map(n => ({ id: n, name: n + "" })) }
            }
        }
    }

    focus: true
    Keys.onEscapePressed: if (panel) { panel = ""; forceActiveFocus() } else dismiss()
    Keys.onSpacePressed: if (!panel) player.toggle()
    Keys.onLeftPressed: if (!panel && s.canPrevious) player.previous()
    Keys.onRightPressed: if (!panel && s.canNext) player.next()
}
