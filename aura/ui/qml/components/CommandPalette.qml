import QtQuick
import QtQuick.Controls.Basic
import ".."

Item {
    id: root
    anchors.fill: parent
    visible: appViewModel.commandPaletteOpen
    z: 900

    property string queryText: ""

    readonly property var allCommands: [
        { title: "Go to Dashboard", subtitle: "Open primary Aura Core hub", category: "Navigate", icon: "layout-dashboard", shortcut: "1", run: function() { appViewModel.navigate("dashboard"); } },
        { title: "Open Posture Vision Studio", subtitle: "Live webcam calibration and OSHA workstation check", category: "Navigate", icon: "target", shortcut: "2", run: function() { appViewModel.navigate("posture"); } },
        { title: "Open Hydration Monitor", subtitle: "Log drinks and configure daily water goal", category: "Navigate", icon: "droplets", shortcut: "3", run: function() { appViewModel.navigate("hydration"); } },
        { title: "Open 20-20-20 Break Timer", subtitle: "Start ocular decompression or movement break", category: "Navigate", icon: "eye", shortcut: "4", run: function() { appViewModel.navigate("break"); } },
        { title: "Open Desk Stretch Studio", subtitle: "Guided posture stretch with real-time alignment verification", category: "Navigate", icon: "activity", shortcut: "5", run: function() { appViewModel.navigate("stretch"); } },
        { title: "Open Wellness Analytics", subtitle: "Weekly trajectory chart, AI coaching cards & PDF export", category: "Navigate", icon: "bar-chart-3", shortcut: "6", run: function() { appViewModel.navigate("analytics"); } },
        { title: "Open Milestones & Trophies", subtitle: "Streaks and earned ergonomic achievements", category: "Navigate", icon: "trophy", shortcut: "7", run: function() { appViewModel.navigate("achievements"); } },
        { title: "Open System Settings", subtitle: "Sensitivity, schedules, DND rules & preferences", category: "Navigate", icon: "settings", shortcut: "8", run: function() { appViewModel.navigate("settings"); } },
        { title: "Log 1 Glass of Water (+250ml)", subtitle: "Instant hydration entry saved to local SQLite database", category: "Quick Action", icon: "droplets", shortcut: "W", run: function() { hydrationViewModel.logDrink(); } },
        { title: "Set Upright Posture Baseline", subtitle: "Snap your current seated position as calibrated reference", category: "Posture", icon: "target", shortcut: "B", run: function() { postureViewModel.calibrateCurrentPose(); } },
        { title: "Start Guided 6s Calibration", subtitle: "Multi-sample calibration and personalized ML training", category: "Posture", icon: "sliders", shortcut: "C", run: function() { postureViewModel.startCalibration(); } },
        { title: "Start 20-Second Eye Break", subtitle: "20-20-20 visual recovery countdown", category: "Quick Action", icon: "eye", shortcut: "E", run: function() { appViewModel.navigate("break"); breakViewModel.startBreakNow(20); } },
        { title: "Start 25m Deep Focus Sprint", subtitle: "Focused Pomodoro sprint synchronized with ergonomic protection", category: "Focus", icon: "zap", shortcut: "F", run: function() { appViewModel.startFocusSprint(25); } },
        { title: "Start 50m Deep Work Block", subtitle: "Extended flow sprint with end-of-block ocular rest alert", category: "Focus", icon: "clock", shortcut: "D", run: function() { appViewModel.startFocusSprint(50); } },
        { title: "Stop Active Focus Sprint", subtitle: "End current deep focus countdown timer", category: "Focus", icon: "x", shortcut: "", run: function() { appViewModel.stopFocusSprint(); } },
        { title: "Activate Voice Assistant", subtitle: "Listen for any of 38 offline speech commands", category: "Voice AI", icon: "mic", shortcut: "Ctrl+Alt+A", run: function() { orbViewModel.triggerVoice(); } },
        { title: "Toggle Privacy Skeleton Mode", subtitle: "Hide raw camera feed and draw wireframe only", category: "Privacy", icon: "shield", shortcut: "P", run: function() { postureViewModel.setPrivacyMode(!postureViewModel.privacyMode); } },
        { title: "Toggle Ghost Baseline Guide", subtitle: "Overlay calibrated upright alignment silhouette on camera", category: "Posture", icon: "target", shortcut: "G", run: function() { appViewModel.navigate("posture"); postureViewModel.toggleGhostBaseline(); } },
        { title: "Export Weekly PDF Audit Report", subtitle: "Generate reportlab wellness report to Desktop", category: "Analytics", icon: "file-text", shortcut: "R", run: function() { analyticsViewModel.exportPdf(); appViewModel.navigate("analytics"); } },
        { title: "Switch Light / Dark Theme", subtitle: "Toggle between Obsidian Studio Dark and Porcelain Glass Light", category: "Appearance", icon: Theme.isDark ? "sun" : "moon", shortcut: "T", run: function() { appViewModel.toggleTheme(); } },
        { title: "Switch to Floating Mini HUD", subtitle: "Compact always-on-top telemetry bar for laptop work", category: "Window", icon: "pin", shortcut: "M", run: function() { appViewModel.toggleMiniMode(true); } },
        { title: "Minimize to System Tray", subtitle: "Run quietly in background with floating popup alerts", category: "Window", icon: "bell-off", shortcut: "H", run: function() { appViewModel.minimizeToTray(); } },
        { title: "Test Posture Popup Alert", subtitle: "Preview always-on-top posture alert banner and audio cue", category: "Diagnostics", icon: "alert-triangle", shortcut: "", run: function() { appViewModel.testAlert("posture"); } }
    ]

    function filteredCommands() {
        var q = queryText.trim().toLowerCase();
        if (!q) return allCommands;
        var out = [];
        for (var i = 0; i < allCommands.length; i++) {
            var item = allCommands[i];
            if (item.title.toLowerCase().indexOf(q) !== -1 ||
                item.subtitle.toLowerCase().indexOf(q) !== -1 ||
                item.category.toLowerCase().indexOf(q) !== -1) {
                out.push(item);
            }
        }
        return out;
    }

    onVisibleChanged: {
        if (visible) {
            queryText = "";
            searchInput.text = "";
            searchInput.forceActiveFocus();
        }
    }

    // Dimmed Backdrop
    Rectangle {
        anchors.fill: parent
        color: Theme.isDark ? Qt.rgba(0, 0, 0, 0.58) : Qt.rgba(15/255, 23/255, 42/255, 0.25)

        MouseArea {
            anchors.fill: parent
            onClicked: appViewModel.closeCommandPalette()
        }
    }

    // Center Floating Command Surface
    Rectangle {
        id: modalBox
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: 90
        width: Math.min(580, root.width - 48)
        height: Math.min(480, root.height - 140)
        radius: 16
        color: Theme.surfaceElevated
        border.color: Theme.hairlineStrong
        border.width: 1
        clip: true

        scale: root.visible ? 1.0 : 0.96
        Behavior on scale {
            SpringAnimation { spring: 3.8; damping: 0.45; epsilon: 0.005 }
        }

        Column {
            anchors.fill: parent
            spacing: 0

            // Top Search Field Bar
            Item {
                width: parent.width
                height: 54

                Row {
                    anchors.fill: parent
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16
                    spacing: 12

                    LucideIcon {
                        name: "search"
                        size: 18
                        color: Theme.accentPrimary
                        anchors.verticalCenter: parent.verticalCenter
                    }

                    TextInput {
                        id: searchInput
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - 96
                        font.pixelSize: 14
                        font.family: Theme.fontSans
                        color: Theme.textPrimary
                        selectionColor: Theme.accentPrimary
                        clip: true

                        onTextChanged: root.queryText = text
                        Keys.onEscapePressed: appViewModel.closeCommandPalette()
                        Keys.onReturnPressed: {
                            var list = root.filteredCommands();
                            if (list.length > 0) {
                                appViewModel.closeCommandPalette();
                                list[0].run();
                            }
                        }

                        Text {
                            visible: parent.text === ""
                            text: "Search commands, scenes, or actions..."
                            font.pixelSize: 14
                            font.family: Theme.fontSans
                            color: Theme.textMuted
                        }
                    }

                    Rectangle {
                        width: 44
                        height: 24
                        radius: 6
                        color: Theme.trackBg
                        border.color: Theme.hairlineBorder
                        border.width: 1
                        anchors.verticalCenter: parent.verticalCenter

                        Text {
                            anchors.centerIn: parent
                            text: "ESC"
                            font.pixelSize: 10
                            font.family: Theme.fontMono
                            font.weight: Font.DemiBold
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

            // Scrollable Command List
            ScrollView {
                width: parent.width
                height: parent.height - 54
                contentWidth: availableWidth
                clip: true

                Column {
                    width: parent.width
                    padding: 8
                    spacing: 4

                    Repeater {
                        model: root.filteredCommands()
                        delegate: Rectangle {
                            width: parent.width - 16
                            height: 48
                            radius: 10
                            color: cmdMouse.containsMouse ? Theme.accentPrimaryTint : "transparent"
                            border.color: cmdMouse.containsMouse ? Qt.rgba(56/255, 189/255, 248/255, 0.25) : "transparent"
                            border.width: 1

                            Row {
                                anchors.fill: parent
                                anchors.leftMargin: 12
                                anchors.rightMargin: 12
                                spacing: 12

                                LucideIcon {
                                    name: modelData.icon
                                    size: 17
                                    color: cmdMouse.containsMouse ? Theme.accentPrimary : Theme.textSecondary
                                    anchors.verticalCenter: parent.verticalCenter
                                }

                                Column {
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: parent.width - 110
                                    spacing: 1

                                    Text {
                                        text: modelData.title
                                        font.pixelSize: 13
                                        font.weight: Font.DemiBold
                                        font.family: Theme.fontSans
                                        color: Theme.textPrimary
                                        elide: Text.ElideRight
                                        width: parent.width
                                    }

                                    Text {
                                        text: modelData.subtitle
                                        font.pixelSize: 11
                                        font.family: Theme.fontSans
                                        color: Theme.textSecondary
                                        elide: Text.ElideRight
                                        width: parent.width
                                    }
                                }

                                Rectangle {
                                    visible: modelData.shortcut !== ""
                                    width: Math.max(26, scTxt.implicitWidth + 12)
                                    height: 22
                                    radius: 6
                                    color: Theme.trackBg
                                    border.color: Theme.hairlineBorder
                                    border.width: 1
                                    anchors.verticalCenter: parent.verticalCenter

                                    Text {
                                        id: scTxt
                                        anchors.centerIn: parent
                                        text: modelData.shortcut
                                        font.pixelSize: 10
                                        font.family: Theme.fontMono
                                        color: Theme.textSecondary
                                    }
                                }
                            }

                            MouseArea {
                                id: cmdMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    appViewModel.closeCommandPalette();
                                    modelData.run();
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
