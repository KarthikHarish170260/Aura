import QtQuick
import QtQuick.Window
import ".."

Item {
    id: root

    property int orbSize: 210
    property int scoreValue: (typeof appViewModel !== "undefined" && appViewModel) ? appViewModel.wellnessScore : 0
    property string stateName: (typeof orbViewModel !== "undefined" && orbViewModel) ? orbViewModel.orbState : "idle"
    property string orbTone: (typeof orbViewModel !== "undefined" && orbViewModel) ? orbViewModel.orbTone : "cyan"
    property real audioEnergy: (typeof orbViewModel !== "undefined" && orbViewModel) ? orbViewModel.energy : 0.0
    property bool goalMet: (typeof hydrationViewModel !== "undefined" && hydrationViewModel) ? hydrationViewModel.isGoalMet : false
    property bool aligned: (typeof postureViewModel !== "undefined" && postureViewModel) ? postureViewModel.aligned : true
    property bool personDetected: (typeof postureViewModel !== "undefined" && postureViewModel) ? postureViewModel.personDetected : false
    signal orbClicked()

    width: orbSize
    height: orbSize
    implicitWidth: orbSize
    implicitHeight: orbSize

    property real phase: 0.0
    property real rippleScale: 1.0

    readonly property color corePrimaryColor: {
        if (orbTone === "red" || stateName === "alert" || stateName === "red") return Theme.statusError;
        if (orbTone === "amber" || stateName === "attention" || stateName === "amber") return Theme.statusWarn;
        if (stateName === "listening" || stateName === "heard") return Theme.accentSecondary;
        if (stateName === "speaking") return Theme.statusGood;
        if (goalMet && aligned) return Theme.statusGood;
        return Theme.accentPrimary;
    }

    readonly property color coreSecondaryColor: {
        if (stateName === "listening" || stateName === "heard") return Theme.accentPrimary;
        if (stateName === "speaking") return Theme.accentPrimary;
        if (stateName === "alert") return Theme.statusWarn;
        return Theme.accentSecondary;
    }

    Timer {
        interval: 16 // ~60 FPS animation loop
        repeat: true
        running: root.visible && (!root.Window.window || root.Window.window.visible) && !(typeof appViewModel !== "undefined" && appViewModel && appViewModel.reduceMotion)
        onTriggered: {
            var rate = (stateName === "listening" || stateName === "speaking") ? 0.075 : 0.032;
            root.phase = (root.phase + rate + root.audioEnergy * 0.06) % (Math.PI * 200);
            orbCanvas.requestPaint();
        }
    }

    onCorePrimaryColorChanged: orbCanvas.requestPaint()
    onOrbToneChanged: orbCanvas.requestPaint()
    onAudioEnergyChanged: orbCanvas.requestPaint()
    onStateNameChanged: orbCanvas.requestPaint()
    onScoreValueChanged: orbCanvas.requestPaint()

    Connections {
        target: Theme
        function onIsDarkChanged() { orbCanvas.requestPaint(); }
    }

    Canvas {
        id: orbCanvas
        anchors.fill: parent
        antialiasing: true
        Component.onCompleted: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()

        onPaint: {
            var ctx = getContext("2d");
            var w = width;
            var h = height;
            var cx = w / 2;
            var cy = h / 2;
            ctx.clearRect(0, 0, w, h);

            var e = root.audioEnergy;
            var p = root.phase;
            var breathe = Math.sin(p) * 3.5;
            var baseR = Math.min(w, h) * 0.30 + e * 10 + breathe * 0.6;

            // 1. Soft Outer Ambient Glow Halo
            var haloR = baseR * 1.62 + Math.sin(p * 0.7) * 4;
            var gradHalo = ctx.createRadialGradient(cx, cy, baseR * 0.4, cx, cy, haloR);
            gradHalo.addColorStop(0, Qt.rgba(root.corePrimaryColor.r, root.corePrimaryColor.g, root.corePrimaryColor.b, 0.24));
            gradHalo.addColorStop(0.55, Qt.rgba(root.coreSecondaryColor.r, root.coreSecondaryColor.g, root.coreSecondaryColor.b, 0.09));
            gradHalo.addColorStop(1, "transparent");
            ctx.fillStyle = gradHalo;
            ctx.beginPath();
            ctx.arc(cx, cy, haloR, 0, Math.PI * 2);
            ctx.fill();

            // 2. Active Listening / Processing Ripple Ring
            if (root.stateName === "listening" || root.stateName === "speaking" || root.stateName === "heard" || e > 0.05) {
                var ripProg = (p * 0.45) % 1.0;
                var ripR = baseR * (1.08 + ripProg * 0.42);
                ctx.strokeStyle = Qt.rgba(root.corePrimaryColor.r, root.corePrimaryColor.g, root.corePrimaryColor.b, Math.max(0.0, 0.45 * (1.0 - ripProg)));
                ctx.lineWidth = 1.5;
                ctx.beginPath();
                ctx.arc(cx, cy, ripR, 0, Math.PI * 2);
                ctx.stroke();
            }

            // 3. Fluid Mesh Gradient Lobes (Orbiting within Core)
            ctx.save();
            ctx.beginPath();
            ctx.arc(cx, cy, baseR, 0, Math.PI * 2);
            ctx.clip();

            // Base dark/light glass fill
            ctx.fillStyle = Theme.isDark ? Qt.rgba(12/255, 14/255, 20/255, 0.92) : Qt.rgba(255/255, 255/255, 255/255, 0.92);
            ctx.fillRect(cx - baseR, cy - baseR, baseR * 2, baseR * 2);

            // Fluid primary lobe
            var ox1 = cx + Math.cos(p * 0.9) * (baseR * 0.26);
            var oy1 = cy + Math.sin(p * 0.9) * (baseR * 0.26);
            var g1 = ctx.createRadialGradient(ox1, oy1, 2, ox1, oy1, baseR * 0.95);
            g1.addColorStop(0, Qt.rgba(root.corePrimaryColor.r, root.corePrimaryColor.g, root.corePrimaryColor.b, Theme.isDark ? 0.46 : 0.34));
            g1.addColorStop(1, "transparent");
            ctx.fillStyle = g1;
            ctx.fillRect(cx - baseR, cy - baseR, baseR * 2, baseR * 2);

            // Fluid secondary lobe
            var ox2 = cx + Math.cos(-p * 0.65 + 2.1) * (baseR * 0.28);
            var oy2 = cy + Math.sin(-p * 0.65 + 2.1) * (baseR * 0.28);
            var g2 = ctx.createRadialGradient(ox2, oy2, 2, ox2, oy2, baseR * 0.9);
            g2.addColorStop(0, Qt.rgba(root.coreSecondaryColor.r, root.coreSecondaryColor.g, root.coreSecondaryColor.b, Theme.isDark ? 0.38 : 0.26));
            g2.addColorStop(1, "transparent");
            ctx.fillStyle = g2;
            ctx.fillRect(cx - baseR, cy - baseR, baseR * 2, baseR * 2);

            ctx.restore();

            // 4. Precision Outer 1px Specular Ring
            ctx.strokeStyle = Qt.rgba(root.corePrimaryColor.r, root.corePrimaryColor.g, root.corePrimaryColor.b, 0.65);
            ctx.lineWidth = 1.5;
            ctx.beginPath();
            ctx.arc(cx, cy, baseR, 0, Math.PI * 2);
            ctx.stroke();

            // 5. Minimal Outer Progress Arc (Wellness Score out of 100)
            var arcPct = Math.max(0.02, Math.min(1.0, root.scoreValue / 100.0));
            ctx.strokeStyle = Qt.rgba(root.corePrimaryColor.r, root.corePrimaryColor.g, root.corePrimaryColor.b, 0.85);
            ctx.lineWidth = 2.5;
            ctx.lineCap = "round";
            ctx.beginPath();
            ctx.arc(cx, cy, baseR + 10, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * arcPct);
            ctx.stroke();
        }
    }

    // Crisp Central Tabular Score & State Readout
    Column {
        anchors.centerIn: parent
        spacing: 2

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.scoreValue.toString()
            font.pixelSize: Math.round(root.orbSize * 0.19)
            font.weight: Font.Bold
            font.family: Theme.fontMono
            color: Theme.textPrimary
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: {
                if (root.stateName === "listening") return "LISTENING";
                if (root.stateName === "speaking") return "SPEAKING";
                if (root.stateName === "alert") return "ALIGN";
                if (!root.personDetected) return "STANDBY";
                return root.aligned ? "OPTIMAL" : "POSTURE";
            }
            font.pixelSize: 10
            font.weight: Font.DemiBold
            font.letterSpacing: 1.4
            font.family: Theme.fontMono
            color: root.corePrimaryColor
        }
    }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.orbClicked()
    }
}
