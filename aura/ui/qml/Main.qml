import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "components"
import "scenes"

ApplicationWindow {
    id: window
    width: 1260
    height: 820
    minimumWidth: 900
    minimumHeight: 650
    visible: true
    title: "Aura — Wellness Studio"
    color: Theme.bgCanvas

    Behavior on color { ColorAnimation { duration: 220 } }

    // Global Keyboard Shortcuts
    Shortcut {
        sequence: "Ctrl+K"
        onActivated: appViewModel.toggleCommandPalette()
    }
    Shortcut {
        sequence: "Escape"
        enabled: appViewModel.commandPaletteOpen
        onActivated: appViewModel.closeCommandPalette()
    }

    onClosing: function(close) {
        if (appViewModel.closeToTray) {
            close.accepted = false;
            appViewModel.minimizeToTray();
        } else {
            close.accepted = true;
            appViewModel.quitApp();
        }
    }

    Connections {
        target: appViewModel
        function onMiniModeChanged(isMini) {
            if (isMini) {
                window.minimumWidth = 480
                window.minimumHeight = 48
                window.width = 560
                window.height = 54
                window.flags = Qt.Window | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint
            } else {
                window.flags = Qt.Window
                window.minimumWidth = 900
                window.minimumHeight = 650
                window.width = 1260
                window.height = 820
            }
        }
    }

    readonly property var navItems: [
        { id: "dashboard", label: "Dashboard", icon: "layout-dashboard", subtitle: "Aura Core overview and live telemetry" },
        { id: "posture", label: "Posture", icon: "target", subtitle: "Computer-vision spinal alignment studio" },
        { id: "hydration", label: "Hydration", icon: "droplets", subtitle: "Daily intake rhythm and fluid targets" },
        { id: "break", label: "Breaks", icon: "eye", subtitle: "20-20-20 ocular rest and recovery intervals" },
        { id: "stretch", label: "Stretch", icon: "activity", subtitle: "Guided cervical and scapular decompression" },
        { id: "analytics", label: "Analytics", icon: "bar-chart-3", subtitle: "7-day trajectory and clinical coaching" },
        { id: "achievements", label: "Trophies", icon: "trophy", subtitle: "Streaks and unlocked ergonomic milestones" },
        { id: "settings", label: "Settings", icon: "settings", subtitle: "Thresholds, themes, privacy and voice" }
    ]

    function currentNavMeta() {
        for (var i = 0; i < navItems.length; i++) {
            if (navItems[i].id === appViewModel.currentScene) return navItems[i];
        }
        return navItems[0];
    }

    // -------------------------------------------------------------------------
    // Floating Always-On-Top Desktop Popup Banner (Works Even When Hidden/Minimized!)
    // -------------------------------------------------------------------------
    Window {
        id: desktopAlertWindow
        objectName: "desktopAlertWindow"
        transientParent: null
        visible: appViewModel.isDesktopAlertVisible
        flags: Qt.Tool | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
        color: "transparent"
        width: 480
        height: 108
        x: {
            var sw = (Qt.application.screens.length > 0) ? Qt.application.screens[0].width : Screen.width;
            return Math.max(20, Math.round(((sw > 0 ? sw : 1920) - width) / 2));
        }
        y: 28

        onVisibleChanged: {
            if (visible) {
                desktopAlertWindow.raise();
            }
        }

        readonly property color bannerAccent: {
            if (appViewModel.desktopAlertType === "posture") return Theme.statusWarn;
            if (appViewModel.desktopAlertType === "hydration") return Theme.accentPrimary;
            return Theme.accentSecondary;
        }

        Rectangle {
            anchors.fill: parent
            radius: 16
            color: Theme.surfaceElevated
            border.color: desktopAlertWindow.bannerAccent
            border.width: 1.5
            clip: true

            Rectangle {
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                width: 4
                color: desktopAlertWindow.bannerAccent
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 18
                anchors.rightMargin: 16
                anchors.topMargin: 12
                anchors.bottomMargin: 12
                spacing: 14

                Rectangle {
                    Layout.preferredWidth: 42
                    Layout.preferredHeight: 42
                    radius: 12
                    color: Theme.trackBg
                    border.color: Theme.hairlineBorder
                    border.width: 1

                    LucideIcon {
                        anchors.centerIn: parent
                        name: appViewModel.desktopAlertType === "posture" ? "target" : (appViewModel.desktopAlertType === "hydration" ? "droplets" : "eye")
                        size: 20
                        color: desktopAlertWindow.bannerAccent
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 3

                    Text {
                        Layout.fillWidth: true
                        text: appViewModel.desktopAlertTitle
                        font.pixelSize: 12
                        font.weight: Font.Bold
                        font.letterSpacing: 0.4
                        font.family: Theme.fontMono
                        color: desktopAlertWindow.bannerAccent
                        elide: Text.ElideRight
                    }

                    Text {
                        Layout.fillWidth: true
                        text: appViewModel.desktopAlertMessage
                        font.pixelSize: 12
                        font.family: Theme.fontSans
                        color: Theme.textPrimary
                        wrapMode: Text.WordWrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                    }
                }

                ColumnLayout {
                    spacing: 6

                    GlassButton {
                        compact: true
                        isPrimary: true
                        accentColor: desktopAlertWindow.bannerAccent
                        text: appViewModel.desktopAlertType === "hydration" ? "Log 1 Glass" : "Acknowledge"
                        onClicked: {
                            if (appViewModel.desktopAlertType === "hydration") {
                                hydrationViewModel.logDrink();
                            }
                            appViewModel.dismissDesktopAlert();
                        }
                    }

                    GlassButton {
                        compact: true
                        isGhost: true
                        text: "Dismiss"
                        onClicked: appViewModel.dismissDesktopAlert()
                    }
                }
            }
        }
    }

    // Subtle Atmospheric Radial Field Behind Floating Panels
    Rectangle {
        anchors.fill: parent
        visible: !appViewModel.isMiniMode
        color: Theme.bgCanvas
        z: 0

        Canvas {
            id: bgAtmosphere
            anchors.fill: parent
            opacity: Theme.isDark ? 0.55 : 0.35
            onPaint: {
                var ctx = getContext("2d");
                ctx.clearRect(0, 0, width, height);
                var g1 = ctx.createRadialGradient(width * 0.65, height * 0.15, 20, width * 0.65, height * 0.15, width * 0.48);
                g1.addColorStop(0, Qt.rgba(56/255, 189/255, 248/255, 0.10));
                g1.addColorStop(1, "transparent");
                ctx.fillStyle = g1;
                ctx.fillRect(0, 0, width, height);

                var g2 = ctx.createRadialGradient(width * 0.25, height * 0.85, 20, width * 0.25, height * 0.85, width * 0.42);
                g2.addColorStop(0, Qt.rgba(99/255, 102/255, 241/255, 0.08));
                g2.addColorStop(1, "transparent");
                ctx.fillStyle = g2;
                ctx.fillRect(0, 0, width, height);
            }
            Connections {
                target: Theme
                function onIsDarkChanged() { bgAtmosphere.requestPaint(); }
            }
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
        }
    }

    // -------------------------------------------------------------------------
    // Full Desktop Shell: Floating Left Rail + Top Command Bar + Main Canvas
    // -------------------------------------------------------------------------
    RowLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 16
        visible: !appViewModel.isMiniMode
        z: 5

        // Left Translucent Navigation Dock (64px collapsed / 220px expanded)
        GlassCard {
            id: navRail
            Layout.fillHeight: true
            Layout.preferredWidth: appViewModel.railExpanded ? 220 : 66
            padding: 12

            Behavior on Layout.preferredWidth {
                SpringAnimation { spring: 3.8; damping: 0.48; epsilon: 0.5 }
            }

            ColumnLayout {
                anchors.fill: parent
                spacing: 8

                // Brand Row + Rail Collapse Control
                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 40
                    spacing: 8

                    Rectangle {
                        Layout.preferredWidth: 32
                        Layout.preferredHeight: 32
                        radius: 9
                        color: Theme.accentPrimaryTint
                        border.color: Qt.rgba(56/255, 189/255, 248/255, 0.35)
                        border.width: 1
                        visible: appViewModel.railExpanded

                        LucideIcon {
                            anchors.centerIn: parent
                            name: "sparkles"
                            size: 16
                            color: Theme.accentPrimary
                        }
                    }

                    Text {
                        visible: appViewModel.railExpanded
                        Layout.fillWidth: true
                        text: "Aura"
                        font.pixelSize: 17
                        font.weight: Font.Bold
                        font.letterSpacing: -0.4
                        font.family: Theme.fontDisplay
                        color: Theme.textPrimary
                    }

                    Rectangle {
                        Layout.preferredWidth: 32
                        Layout.preferredHeight: 32
                        radius: 8
                        color: railToggleMouse.containsMouse ? Theme.surfaceHover : "transparent"

                        LucideIcon {
                            anchors.centerIn: parent
                            name: "panel-left"
                            size: 16
                            color: Theme.textSecondary
                        }

                        MouseArea {
                            id: railToggleMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: appViewModel.toggleRail()
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: Theme.hairlineBorder
                }

                // Navigation Stack
                ScrollView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    contentWidth: availableWidth
                    clip: true

                    Column {
                        width: parent.width
                        spacing: 4

                        Repeater {
                            model: window.navItems
                            delegate: NavPill {
                                width: parent.width
                                text: modelData.label
                                iconName: modelData.icon
                                collapsed: !appViewModel.railExpanded
                                active: appViewModel.currentScene === modelData.id
                                onClicked: appViewModel.navigate(modelData.id)
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: Theme.hairlineBorder
                }

                // Live Sensor Integrity Pill at Rail Base
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: appViewModel.railExpanded ? 54 : 42
                    radius: 10
                    color: Theme.trackBg
                    border.color: Theme.hairlineBorder
                    border.width: 1

                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 8

                        Rectangle {
                            Layout.preferredWidth: 8
                            Layout.preferredHeight: 8
                            radius: 4
                            Layout.alignment: Qt.AlignVCenter | (appViewModel.railExpanded ? Qt.AlignLeft : Qt.AlignHCenter)
                            color: postureViewModel.personDetected
                                   ? (postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn)
                                   : Theme.textMuted
                        }

                        ColumnLayout {
                            visible: appViewModel.railExpanded
                            Layout.fillWidth: true
                            spacing: 1

                            Text {
                                Layout.fillWidth: true
                                text: postureViewModel.personDetected ? (postureViewModel.aligned ? "Posture Aligned" : "Check Posture") : "Vision Standby"
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                                font.family: Theme.fontSans
                                color: Theme.textPrimary
                                elide: Text.ElideRight
                            }

                            Text {
                                Layout.fillWidth: true
                                text: postureViewModel.diagnosis
                                font.pixelSize: 10
                                font.family: Theme.fontMono
                                color: Theme.textSecondary
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
            }
        }

        // Right Workspace Column: Floating Top Command Bar + Voice Bar + Scene Canvas
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            // Floating Top Command Bar
            GlassCard {
                id: topCommandBar
                Layout.fillWidth: true
                Layout.preferredHeight: 58
                padding: 10

                RowLayout {
                    id: topCommandRow
                    anchors.fill: parent
                    anchors.leftMargin: 8
                    anchors.rightMargin: 8
                    spacing: 8

                    // Current Route Title & Subtitle
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 92
                        spacing: 1

                        Text {
                            text: window.currentNavMeta().label
                            font.pixelSize: 15
                            font.weight: Font.Bold
                            font.letterSpacing: -0.3
                            font.family: Theme.fontDisplay
                            color: Theme.textPrimary
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }

                        Text {
                            text: window.currentNavMeta().subtitle
                            font.pixelSize: 11
                            font.family: Theme.fontSans
                            color: Theme.textSecondary
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                    }

                    // Ctrl+K Spotlight Search / Quick Launcher Pill
                    Rectangle {
                        Layout.preferredWidth: topCommandRow.width >= 820 ? 210 : (topCommandRow.width >= 660 ? 142 : 114)
                        Layout.preferredHeight: 34
                        radius: 10
                        color: searchBtnMouse.containsMouse ? Theme.surfaceHover : Theme.trackBg
                        border.color: searchBtnMouse.containsMouse ? Theme.hairlineStrong : Theme.hairlineBorder
                        border.width: 1

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 8
                            spacing: 6

                            LucideIcon { name: "search"; size: 15; color: Theme.textSecondary }
                            Text {
                                Layout.fillWidth: true
                                text: topCommandRow.width >= 780 ? "Quick command..." : (topCommandRow.width >= 660 ? "Search..." : "Cmd")
                                font.pixelSize: 12
                                font.family: Theme.fontSans
                                color: Theme.textMuted
                                elide: Text.ElideRight
                            }
                            Rectangle {
                                Layout.preferredWidth: 42
                                Layout.preferredHeight: 20
                                radius: 5
                                color: Theme.surfaceGlass
                                border.color: Theme.hairlineBorder
                                border.width: 1
                                Text {
                                    anchors.centerIn: parent
                                    text: "Ctrl+K"
                                    font.pixelSize: 9
                                    font.family: Theme.fontMono
                                    color: Theme.textSecondary
                                }
                            }
                        }

                        MouseArea {
                            id: searchBtnMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: appViewModel.openCommandPalette()
                        }
                    }

                    // Deep Focus Sprint Pill (Visible while active)
                    Rectangle {
                        visible: appViewModel.focusActive
                        Layout.preferredHeight: 32
                        Layout.preferredWidth: focusPillRow.implicitWidth + 16
                        radius: 10
                        color: Theme.accentSecondaryTint
                        border.color: Qt.rgba(99/255, 102/255, 241/255, 0.40)
                        border.width: 1

                        Row {
                            id: focusPillRow
                            anchors.centerIn: parent
                            spacing: 6
                            LucideIcon { name: "zap"; size: 13; color: Theme.accentSecondary; anchors.verticalCenter: parent.verticalCenter }
                            Text {
                                text: "Focus " + appViewModel.focusFormatted
                                font.pixelSize: 11; font.weight: Font.Bold; font.family: Theme.fontMono
                                color: Theme.textPrimary; anchors.verticalCenter: parent.verticalCenter
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: appViewModel.stopFocusSprint()
                        }
                    }

                    // Context DND Badge (Visible when meeting or fullscreen active)
                    Rectangle {
                        visible: appViewModel.dndActive
                        Layout.preferredHeight: 32
                        Layout.preferredWidth: dndRow.implicitWidth + 18
                        radius: 10
                        color: Theme.statusWarnTint
                        border.color: Qt.rgba(245/255, 158/255, 11/255, 0.35)
                        border.width: 1

                        Row {
                            id: dndRow
                            anchors.centerIn: parent
                            spacing: 6
                            LucideIcon { name: "shield-check"; size: 14; color: Theme.statusWarn; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: appViewModel.contextStatus; font.pixelSize: 11; font.family: Theme.fontMono; color: Theme.statusWarn; anchors.verticalCenter: parent.verticalCenter }
                        }
                    }

                    // Voice Assistant Quick Trigger (Always-On Direct Listening + Manual Push-to-Talk)
                    GlassButton {
                        compact: true
                        iconName: "mic"
                        text: orbViewModel.isVoiceActive ? "Listening" : (appViewModel.alwaysListen ? "Always On" : "Hey Aura")
                        accentColor: Theme.accentSecondary
                        isPrimary: orbViewModel.isVoiceActive
                        onClicked: orbViewModel.triggerVoice()
                    }

                    // Dual Theme Switcher (Obsidian Studio <-> Porcelain Glass)
                    GlassButton {
                        compact: true
                        iconName: Theme.isDark ? "sun" : "moon"
                        text: ""
                        onClicked: appViewModel.toggleTheme()
                    }

                    // Floating Mini HUD Toggle
                    GlassButton {
                        compact: true
                        iconName: "pin"
                        text: "Mini"
                        onClicked: appViewModel.toggleMiniMode(true)
                    }

                    // Background System Tray Mode
                    GlassButton {
                        compact: true
                        iconName: "bell-off"
                        text: "Tray"
                        onClicked: appViewModel.minimizeToTray()
                    }
                }
            }

            // Docked Voice HUD Capsule (Flows cleanly above scene canvas—zero overlap)
            GlassCard {
                id: voiceHudCapsule
                visible: orbViewModel.isVoiceActive
                Layout.fillWidth: true
                Layout.preferredHeight: 54
                padding: 10
                cardBorderColor: orbViewModel.orbState === "speaking" ? Theme.statusGood : Theme.accentSecondary

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 8
                    anchors.rightMargin: 8
                    spacing: 14

                    // Dynamic Audio-Energy Equalizer Bars
                    Row {
                        spacing: 3
                        Layout.alignment: Qt.AlignVCenter
                        Repeater {
                            model: 5
                            delegate: Rectangle {
                                width: 3
                                height: Math.max(6, 22 * Math.abs(Math.sin((index + 1) * 0.75 + (orbViewModel.energy * 3.8))))
                                radius: 1.5
                                color: orbViewModel.orbState === "speaking" ? Theme.statusGood : Theme.accentSecondary
                                anchors.verticalCenter: parent.verticalCenter
                                Behavior on height { NumberAnimation { duration: 75 } }
                            }
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1

                        Text {
                            text: "AURA VOICE — " + orbViewModel.orbState.toUpperCase()
                            font.pixelSize: 10
                            font.weight: Font.Bold
                            font.letterSpacing: 0.8
                            font.family: Theme.fontMono
                            color: orbViewModel.orbState === "speaking" ? Theme.statusGood : Theme.accentSecondary
                        }

                        Text {
                            Layout.fillWidth: true
                            text: orbViewModel.voiceText !== "" ? orbViewModel.voiceText : "Listening for offline command..."
                            font.pixelSize: 13
                            font.weight: Font.Medium
                            font.family: Theme.fontSans
                            color: Theme.textPrimary
                            elide: Text.ElideRight
                        }
                    }

                    GlassButton {
                        visible: orbViewModel.requiresConfirmation
                        compact: true
                        isPrimary: true
                        accentColor: Theme.statusError
                        iconName: "check-circle"
                        text: "Confirm"
                        onClicked: orbViewModel.confirmPendingAction(true)
                    }

                    GlassButton {
                        visible: orbViewModel.requiresConfirmation
                        compact: true
                        isGhost: true
                        iconName: "x"
                        text: "Cancel"
                        onClicked: orbViewModel.confirmPendingAction(false)
                    }

                    GlassButton {
                        visible: !orbViewModel.requiresConfirmation
                        compact: true
                        isGhost: true
                        iconName: "x"
                        text: "Dismiss"
                        onClicked: orbViewModel.dismissVoice()
                    }
                }
            }

            // Spacious Main Scene Container
            Item {
                id: mainContent
                Layout.fillWidth: true
                Layout.fillHeight: true

                Loader {
                    id: sceneLoader
                    anchors.fill: parent
                    sourceComponent: {
                        switch (appViewModel.currentScene) {
                            case "dashboard": return compDashboard;
                            case "posture": return compPosture;
                            case "hydration": return compHydration;
                            case "analytics": return compAnalytics;
                            case "break": return compBreak;
                            case "achievements": return compAchievements;
                            case "settings": return compSettings;
                            case "stretch": return compStretch;
                            default: return compDashboard;
                        }
                    }

                    onLoaded: {
                        fadeInAnim.stop();
                        if (appViewModel.reduceMotion) {
                            item.opacity = 1.0;
                        } else {
                            fadeInAnim.target = item;
                            item.opacity = 0.88;
                            fadeInAnim.restart();
                        }
                    }
                    NumberAnimation {
                        id: fadeInAnim
                        target: sceneLoader.item
                        property: "opacity"
                        from: 0.88; to: 1.0
                        duration: appViewModel.reduceMotion ? 0 : 140
                        easing.type: Easing.OutCubic
                    }
                }

                Component { id: compDashboard; DashboardScene {} }
                Component { id: compPosture; PostureScene {} }
                Component { id: compHydration; HydrationScene {} }
                Component { id: compAnalytics; AnalyticsScene {} }
                Component { id: compBreak; BreakScene {} }
                Component { id: compAchievements; AchievementsScene {} }
                Component { id: compSettings; SettingsScene {} }
                Component { id: compStretch; StretchScene {} }
            }
        }
    }

    // -------------------------------------------------------------------------
    // Command Palette Modal Overlay (Ctrl+K)
    // -------------------------------------------------------------------------
    CommandPalette {}

    // -------------------------------------------------------------------------
    // Floating Compact Mini-HUD Bar for Multitasking
    // -------------------------------------------------------------------------
    Rectangle {
        id: miniHudBar
        anchors.fill: parent
        visible: appViewModel.isMiniMode
        color: Theme.surfaceElevated
        border.color: postureViewModel.personDetected ? (postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn) : Theme.hairlineStrong
        border.width: 1.5
        radius: 12
        clip: true

        MouseArea {
            anchors.fill: parent
            property real lastX: 0
            property real lastY: 0
            onPressed: function(mouse) { lastX = mouse.x; lastY = mouse.y; }
            onPositionChanged: function(mouse) {
                if (pressed) {
                    window.x += mouse.x - lastX;
                    window.y += mouse.y - lastY;
                }
            }
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 10
            spacing: 12

            Row {
                spacing: 6
                LucideIcon { name: "sparkles"; size: 15; color: Theme.accentPrimary; anchors.verticalCenter: parent.verticalCenter }
                Text { text: "Aura"; font.pixelSize: 12; font.weight: Font.Bold; font.family: Theme.fontDisplay; color: Theme.textPrimary; anchors.verticalCenter: parent.verticalCenter }
            }

            Rectangle { width: 1; height: 16; color: Theme.hairlineBorder }

            Row {
                spacing: 6
                Rectangle {
                    width: 8; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter
                    color: postureViewModel.personDetected ? (postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn) : Theme.textMuted
                }
                Text {
                    text: postureViewModel.personDetected
                          ? (postureViewModel.aligned ? ("Aligned " + postureViewModel.forwardAngle.toFixed(0) + "°") : postureViewModel.diagnosis)
                          : "Standby"
                    font.pixelSize: 11; font.weight: Font.DemiBold; font.family: Theme.fontMono
                    color: postureViewModel.personDetected ? (postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn) : Theme.textSecondary
                    anchors.verticalCenter: parent.verticalCenter
                    elide: Text.ElideRight
                    width: 110
                }
            }

            Rectangle { width: 1; height: 16; color: Theme.hairlineBorder }

            // Clickable Hydration Counter (+1 Glass)
            Rectangle {
                height: 28
                Layout.preferredWidth: hydMiniRow.implicitWidth + 14
                radius: 8
                color: hydMiniMouse.containsMouse ? Theme.accentPrimaryTint : "transparent"

                Row {
                    id: hydMiniRow
                    anchors.centerIn: parent
                    spacing: 5
                    LucideIcon { name: "droplets"; size: 13; color: Theme.accentPrimary; anchors.verticalCenter: parent.verticalCenter }
                    Text { text: hydrationViewModel.todayCount + "/" + hydrationViewModel.dailyGoal; font.pixelSize: 11; font.weight: Font.DemiBold; font.family: Theme.fontMono; color: Theme.textPrimary; anchors.verticalCenter: parent.verticalCenter }
                }

                MouseArea {
                    id: hydMiniMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: hydrationViewModel.logDrink()
                }
            }

            Rectangle { width: 1; height: 16; color: Theme.hairlineBorder }

            Row {
                spacing: 5
                LucideIcon { name: appViewModel.focusActive ? "zap" : "eye"; size: 13; color: Theme.accentSecondary; anchors.verticalCenter: parent.verticalCenter }
                Text { text: appViewModel.focusActive ? ("F " + appViewModel.focusFormatted) : breakViewModel.nextBreakCountdown; font.pixelSize: 11; font.weight: Font.DemiBold; font.family: Theme.fontMono; color: Theme.textPrimary; anchors.verticalCenter: parent.verticalCenter }
            }

            Item { Layout.fillWidth: true }

            GlassButton { compact: true; isGhost: true; iconName: "bell-off"; text: ""; onClicked: appViewModel.minimizeToTray() }
            GlassButton { compact: true; iconName: "maximize-2"; text: ""; onClicked: appViewModel.toggleMiniMode(false) }
        }
    }
}
