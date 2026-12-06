import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"
import ".."

Item {
    id: root

    readonly property bool splitHorizontal: width >= 800

    // Workstation audit toggles
    property bool auditChair: true
    property bool auditFeet: true
    property bool auditMonitor: true
    property bool auditElbows: true

    GridLayout {
        anchors.fill: parent
        columns: root.splitHorizontal ? 2 : 1
        columnSpacing: 20
        rowSpacing: 20

        // ---------------------------------------------------------------------
        // Left Diagnostics Rail (Scrollable so zero clipping at 650px height)
        // ---------------------------------------------------------------------
        GlassCard {
            Layout.preferredWidth: root.splitHorizontal ? 340 : -1
            Layout.fillWidth: !root.splitHorizontal
            Layout.fillHeight: root.splitHorizontal
            Layout.preferredHeight: root.splitHorizontal ? -1 : 320
            padding: 18

            ScrollView {
                anchors.fill: parent
                contentWidth: availableWidth
                clip: true

                ColumnLayout {
                    width: parent.width
                    spacing: 14

                    // Header
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        LucideIcon { name: "target"; size: 17; color: Theme.accentPrimary }
                        Text {
                            text: "ERGONOMIC DIAGNOSTICS"
                            font.pixelSize: 12
                            font.weight: Font.Bold
                            font.letterSpacing: 0.8
                            font.family: Theme.fontMono
                            color: Theme.textPrimary
                            Layout.fillWidth: true
                        }
                    }

                    // Explicit Sensor State Callout Banner
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: stateCol.implicitHeight + 20
                        radius: 10
                        color: {
                            if (postureViewModel.cameraPaused || !postureViewModel.cameraAvailable) return Theme.statusErrorTint;
                            if (!postureViewModel.personDetected || !postureViewModel.aligned) return Theme.statusWarnTint;
                            return Theme.statusGoodTint;
                        }
                        border.color: {
                            if (postureViewModel.cameraPaused || !postureViewModel.cameraAvailable) return Theme.statusError;
                            if (!postureViewModel.personDetected || !postureViewModel.aligned) return Theme.statusWarn;
                            return Theme.statusGood;
                        }
                        border.width: 1

                        ColumnLayout {
                            id: stateCol
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 4

                            Text {
                                Layout.fillWidth: true
                                text: {
                                    if (postureViewModel.cameraPaused) return "CAMERA PAUSED";
                                    if (!postureViewModel.cameraAvailable) return "CAMERA UNAVAILABLE";
                                    if (postureViewModel.status === "low_light") return "LOW LIGHTING DETECTED";
                                    if (!postureViewModel.personDetected) return "AWAITING DETECTION";
                                    return postureViewModel.aligned ? "OPTIMAL ALIGNMENT" : "POSTURE DEVIATION";
                                }
                                font.pixelSize: 10
                                font.weight: Font.Bold
                                font.family: Theme.fontMono
                                color: {
                                    if (postureViewModel.cameraPaused || !postureViewModel.cameraAvailable) return Theme.statusError;
                                    if (!postureViewModel.personDetected || !postureViewModel.aligned) return Theme.statusWarn;
                                    return Theme.statusGood;
                                }
                            }

                            Text {
                                Layout.fillWidth: true
                                text: {
                                    if (postureViewModel.status === "low_light") return "Increase ambient room light or angle your display for detection.";
                                    if (postureViewModel.status === "no_person") return "Center your head and shoulders in view of your laptop camera.";
                                    return postureViewModel.diagnosis;
                                }
                                font.pixelSize: 12
                                font.family: Theme.fontSans
                                color: Theme.textPrimary
                                wrapMode: Text.WordWrap
                            }
                        }
                    }

                    // Forward Head Tilt Meter
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            Text { text: "Forward Head Angle"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true }
                            Text {
                                text: postureViewModel.personDetected ? (postureViewModel.forwardAngle.toFixed(1) + "°") : "--"
                                font.pixelSize: 13
                                font.weight: Font.Bold
                                font.family: Theme.fontMono
                                color: postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            height: 6
                            radius: 3
                            color: Theme.trackBg
                            Rectangle {
                                height: parent.height
                                radius: 3
                                width: postureViewModel.personDetected ? Math.min(parent.width, (postureViewModel.forwardAngle / 45.0) * parent.width) : 0
                                color: postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn
                                Behavior on width { NumberAnimation { duration: 180 } }
                            }
                        }
                    }

                    // Shoulder Slant Meter
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            Text { text: "Shoulder Symmetry"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true }
                            Text {
                                text: postureViewModel.personDetected ? (postureViewModel.shoulderTilt.toFixed(1) + "°") : "--"
                                font.pixelSize: 13
                                font.weight: Font.Bold
                                font.family: Theme.fontMono
                                color: Math.abs(postureViewModel.shoulderTilt) < 6.0 ? Theme.statusGood : Theme.statusWarn
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            height: 6
                            radius: 3
                            color: Theme.trackBg
                            Rectangle {
                                height: parent.height
                                radius: 3
                                width: postureViewModel.personDetected ? Math.min(parent.width, (Math.abs(postureViewModel.shoulderTilt) / 20.0) * parent.width) : 0
                                color: Math.abs(postureViewModel.shoulderTilt) < 6.0 ? Theme.statusGood : Theme.statusWarn
                                Behavior on width { NumberAnimation { duration: 180 } }
                            }
                        }
                    }

                    // Screen Distance Readout
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Screen Proximity"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true }
                        Text {
                            text: !postureViewModel.personDetected
                                  ? "--"
                                  : (postureViewModel.distance > 0.42 ? ("Optimal (" + postureViewModel.distancePct + "%)") : ("Too Close (" + postureViewModel.distancePct + "%)"))
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                            font.family: Theme.fontMono
                            color: postureViewModel.distance > 0.42 ? Theme.statusGood : Theme.statusWarn
                        }
                    }

                    // Biomechanical Cervical Load + ML Classifier Status
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Cervical Load"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true }
                        Text {
                            text: postureViewModel.personDetected
                                  ? (postureViewModel.neckLoadKg.toFixed(1) + " kg • " + postureViewModel.neckLoadTier)
                                  : "5.0 kg • Neutral"
                            font.pixelSize: 12
                            font.weight: Font.Bold
                            font.family: Theme.fontMono
                            color: postureViewModel.neckLoadKg >= 18.0 ? Theme.statusWarn : Theme.accentPrimary
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        LucideIcon { name: "cpu"; size: 13; color: postureViewModel.mlTrained ? Theme.accentSecondary : Theme.textMuted }
                        Text {
                            text: postureViewModel.mlTrained
                                  ? ("RF Classifier (" + Math.round(postureViewModel.mlConfidence * 100) + "% conf)")
                                  : "Heuristic Mode (Calibrate for ML)"
                            font.pixelSize: 11
                            font.family: Theme.fontMono
                            color: postureViewModel.mlTrained ? Theme.accentSecondary : Theme.textSecondary
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                        }
                    }

                    // Live 60s Posture Drift Sparkline
                    Rectangle {
                        Layout.fillWidth: true
                        height: 62
                        radius: 10
                        color: Theme.trackBg
                        border.color: Theme.hairlineBorder
                        border.width: 1
                        clip: true

                        Text {
                            anchors.top: parent.top
                            anchors.left: parent.left
                            anchors.topMargin: 6
                            anchors.leftMargin: 8
                            text: "POSTURE DRIFT STREAM"
                            font.pixelSize: 8
                            font.weight: Font.Bold
                            font.letterSpacing: 0.7
                            font.family: Theme.fontMono
                            color: Theme.textMuted
                            z: 2
                        }

                        Canvas {
                            id: driftSparkline
                            anchors.fill: parent
                            anchors.topMargin: 18
                            anchors.leftMargin: 6
                            anchors.rightMargin: 6
                            anchors.bottomMargin: 6

                            Connections {
                                target: postureViewModel
                                function onHistoryChanged() { driftSparkline.requestPaint(); }
                            }
                            Connections {
                                target: Theme
                                function onIsDarkChanged() { driftSparkline.requestPaint(); }
                            }
                            Component.onCompleted: requestPaint()
                            onWidthChanged: requestPaint()

                            onPaint: {
                                var ctx = getContext("2d");
                                ctx.clearRect(0, 0, width, height);
                                if (width <= 10 || height <= 10) return;

                                // Reference 15 deg ergonomic threshold line
                                var refY = height * (1.0 - Math.min(1.0, 15.0 / 45.0));
                                ctx.strokeStyle = Qt.rgba(Theme.textMuted.r, Theme.textMuted.g, Theme.textMuted.b, 0.35);
                                ctx.lineWidth = 1;
                                ctx.beginPath();
                                ctx.moveTo(0, refY);
                                ctx.lineTo(width, refY);
                                ctx.stroke();

                                var hist = postureViewModel.angleHistory;
                                if (!hist || hist.length < 2) return;

                                ctx.strokeStyle = postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn;
                                ctx.lineWidth = 2;
                                ctx.lineCap = "round";
                                ctx.lineJoin = "round";
                                ctx.beginPath();
                                for (var i = 0; i < hist.length; i++) {
                                    var px = (i / Math.max(1, hist.length - 1)) * width;
                                    var norm = Math.min(1.0, Math.max(0.0, hist[i].angle / 45.0));
                                    var py = height - norm * (height - 4) - 2;
                                    if (i === 0) ctx.moveTo(px, py);
                                    else ctx.lineTo(px, py);
                                }
                                ctx.stroke();
                            }
                        }
                    }

                    // Guided Calibration Progress Bar (Visible during calibration)
                    ColumnLayout {
                        Layout.fillWidth: true
                        visible: postureViewModel.calibrationProgress > 0.0
                        spacing: 4

                        RowLayout {
                            Layout.fillWidth: true
                            Text { text: "Calibrating baseline..."; font.pixelSize: 11; font.family: Theme.fontSans; color: Theme.accentPrimary; Layout.fillWidth: true }
                            Text { text: Math.round(postureViewModel.calibrationProgress * 100) + "%"; font.pixelSize: 11; font.family: Theme.fontMono; color: Theme.accentPrimary }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            height: 6
                            radius: 3
                            color: Theme.trackBg
                            Rectangle {
                                height: parent.height
                                radius: 3
                                width: parent.width * Math.min(1.0, postureViewModel.calibrationProgress)
                                color: Theme.accentPrimary
                            }
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                    // Alert Sensitivity Quick Segmented Switcher
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        Text { text: "ALERT SENSITIVITY"; font.pixelSize: 10; font.weight: Font.DemiBold; font.letterSpacing: 0.8; font.family: Theme.fontMono; color: Theme.textSecondary }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            Repeater {
                                model: ["high", "medium", "low"]
                                delegate: GlassButton {
                                    Layout.fillWidth: true
                                    compact: true
                                    text: modelData.charAt(0).toUpperCase() + modelData.slice(1)
                                    isPrimary: appViewModel.postureSensitivity === modelData
                                    onClicked: appViewModel.setPostureSensitivity(modelData)
                                }
                            }
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                    // Workstation Ergonomic Quick Audit
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            Text { text: "WORKSTATION AUDIT"; font.pixelSize: 10; font.weight: Font.DemiBold; font.letterSpacing: 0.8; font.family: Theme.fontMono; color: Theme.textSecondary; Layout.fillWidth: true }
                            Rectangle {
                                Layout.preferredHeight: 22
                                Layout.preferredWidth: 40
                                radius: 6
                                color: Theme.accentPrimaryTint
                                Text {
                                    anchors.centerIn: parent
                                    text: postureViewModel.ergonomicReport.grade || "A"
                                    font.pixelSize: 11
                                    font.weight: Font.Bold
                                    font.family: Theme.fontMono
                                    color: Theme.accentPrimary
                                }
                            }
                        }

                        Repeater {
                            model: [
                                { key: "chair", label: "Chair supports thighs & lumbar" },
                                { key: "feet", label: "Feet resting flat on floor" },
                                { key: "monitor", label: "Top third of screen at eye level" },
                                { key: "elbows", label: "Forearms & elbows near 90 deg" }
                            ]
                            delegate: MouseArea {
                                Layout.fillWidth: true
                                implicitHeight: auditRow.implicitHeight + 4
                                cursorShape: Qt.PointingHandCursor
                                readonly property bool isChecked: modelData.key === "chair" ? root.auditChair : (modelData.key === "feet" ? root.auditFeet : (modelData.key === "monitor" ? root.auditMonitor : root.auditElbows))
                                onClicked: {
                                    if (modelData.key === "chair") root.auditChair = !root.auditChair;
                                    else if (modelData.key === "feet") root.auditFeet = !root.auditFeet;
                                    else if (modelData.key === "monitor") root.auditMonitor = !root.auditMonitor;
                                    else root.auditElbows = !root.auditElbows;
                                    postureViewModel.evaluateWorkstation(root.auditChair, root.auditFeet, root.auditMonitor, root.auditElbows);
                                }
                                RowLayout {
                                    id: auditRow
                                    anchors.fill: parent
                                    spacing: 8
                                    Rectangle {
                                        Layout.preferredWidth: 16
                                        Layout.preferredHeight: 16
                                        radius: 4
                                        color: isChecked ? Theme.accentPrimary : Theme.trackBg
                                        border.color: isChecked ? Theme.accentPrimary : Theme.hairlineStrong
                                        border.width: 1
                                        LucideIcon {
                                            visible: isChecked
                                            anchors.centerIn: parent
                                            name: "check"
                                            size: 11
                                            color: "#07080B"
                                        }
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.label
                                        font.pixelSize: 11
                                        font.family: Theme.fontSans
                                        color: isChecked ? Theme.textPrimary : Theme.textSecondary
                                        elide: Text.ElideRight
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // ---------------------------------------------------------------------
        // Right Vision Studio Canvas
        // ---------------------------------------------------------------------
        GlassCard {
            Layout.fillWidth: true
            Layout.fillHeight: true
            padding: 0
            cardBorderColor: postureViewModel.personDetected ? (postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn) : Theme.hairlineBorder

            ColumnLayout {
                anchors.fill: parent
                spacing: 0

                // Clean Header Strip inside Vision Panel
                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 48

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 16
                        anchors.rightMargin: 16
                        spacing: 10

                        Rectangle {
                            width: 8; height: 8; radius: 4
                            color: postureViewModel.cameraPaused ? Theme.statusError : (postureViewModel.personDetected ? (postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn) : Theme.accentPrimary)
                        }

                        Text {
                            Layout.fillWidth: true
                            text: postureViewModel.personDetected
                                  ? (postureViewModel.aligned ? "OPTIMAL ALIGNMENT" : postureViewModel.diagnosis.toUpperCase())
                                  : postureViewModel.diagnosis.toUpperCase()
                            font.pixelSize: 12
                            font.weight: Font.Bold
                            font.letterSpacing: 0.6
                            font.family: Theme.fontMono
                            color: Theme.textPrimary
                            elide: Text.ElideRight
                        }

                        Rectangle {
                            height: 24
                            Layout.preferredWidth: sensorTag.implicitWidth + 16
                            radius: 6
                            color: Theme.trackBg
                            Text {
                                id: sensorTag
                                anchors.centerIn: parent
                                text: postureViewModel.privacyMode ? "PRIVACY SKELETON" : "LOCAL RAM VISION"
                                font.pixelSize: 10
                                font.family: Theme.fontMono
                                color: Theme.textSecondary
                            }
                        }
                    }

                    Rectangle {
                        anchors.bottom: parent.bottom
                        anchors.left: parent.left
                        anchors.right: parent.right
                        height: 1
                        color: Theme.hairlineBorder
                    }
                }

                // Live Video Viewport (with Skeleton Loader when awaiting frame)
                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true

                    SkeletonBox {
                        anchors.fill: parent
                        anchors.margins: 24
                        visible: postureViewModel.frameId === 0 && !postureViewModel.cameraPaused
                        active: visible
                    }

                    Image {
                        id: cameraFeed
                        anchors.fill: parent
                        anchors.margins: 12
                        visible: postureViewModel.frameId > 0 && !postureViewModel.cameraPaused
                        fillMode: Image.PreserveAspectFit
                        source: "image://camera/live?id=" + postureViewModel.frameId
                        cache: false
                    }

                    // Camera Paused State Overlay
                    Column {
                        anchors.centerIn: parent
                        visible: postureViewModel.cameraPaused
                        spacing: 10

                        LucideIcon {
                            anchors.horizontalCenter: parent.horizontalCenter
                            name: "video-off"
                            size: 36
                            color: Theme.textMuted
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "Webcam Sensor Paused"
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                            font.family: Theme.fontDisplay
                            color: Theme.textPrimary
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "Camera hardware is fully released until resumed."
                            font.pixelSize: 12
                            font.family: Theme.fontSans
                            color: Theme.textSecondary
                        }
                    }
                }

                // Bottom Responsive Control Dock (Zero Overflow at 900px)
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: controlFlow.implicitHeight + 20
                    color: Theme.surfaceSolid

                    Rectangle {
                        anchors.top: parent.top
                        anchors.left: parent.left
                        anchors.right: parent.right
                        height: 1
                        color: Theme.hairlineBorder
                    }

                    Flow {
                        id: controlFlow
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 10

                        GlassButton {
                            compact: true
                            isPrimary: true
                            accentColor: Theme.statusGood
                            iconName: "target"
                            text: "Snap Upright Baseline"
                            disabled: !postureViewModel.personDetected || postureViewModel.cameraPaused
                            onClicked: postureViewModel.calibrateCurrentPose()
                        }

                        GlassButton {
                            compact: true
                            iconName: "sliders"
                            text: postureViewModel.calibrationProgress > 0 ? "Calibrating..." : "Guided 6s Calibration"
                            disabled: postureViewModel.calibrationProgress > 0 || postureViewModel.cameraPaused
                            onClicked: postureViewModel.startCalibration()
                        }

                        GlassButton {
                            compact: true
                            iconName: "target"
                            isPrimary: postureViewModel.ghostBaseline
                            accentColor: Theme.accentPrimary
                            text: postureViewModel.ghostBaseline ? "Hide Ghost" : "Ghost Baseline"
                            disabled: postureViewModel.cameraPaused
                            onClicked: postureViewModel.toggleGhostBaseline()
                        }

                        GlassButton {
                            compact: true
                            iconName: postureViewModel.privacyMode ? "eye" : "shield"
                            text: postureViewModel.privacyMode ? "Show Camera" : "Privacy Skeleton"
                            onClicked: postureViewModel.setPrivacyMode(!postureViewModel.privacyMode)
                        }

                        GlassButton {
                            compact: true
                            iconName: postureViewModel.cameraPaused ? "video" : "video-off"
                            text: postureViewModel.cameraPaused ? "Resume Camera" : "Pause Camera"
                            onClicked: postureViewModel.setCameraPaused(!postureViewModel.cameraPaused)
                        }
                    }
                }
            }
        }
    }
}
