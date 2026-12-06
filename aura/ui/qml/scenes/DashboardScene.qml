import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"
import ".."

Item {
    id: root

    readonly property bool wideLayout: width >= 880

    ScrollView {
        anchors.fill: parent
        contentWidth: availableWidth
        clip: true

        ColumnLayout {
            width: root.width
            spacing: 20

            // -----------------------------------------------------------------
            // Hero Stage: Signature Aura Core Orb + Live Ergonomic Summary
            // -----------------------------------------------------------------
            GlassCard {
                Layout.fillWidth: true
                implicitHeight: heroContent.implicitHeight + 40
                padding: 20

                GridLayout {
                    id: heroContent
                    width: parent.width
                    columns: root.wideLayout ? 2 : 1
                    columnSpacing: 28
                    rowSpacing: 20

                    // Left: 60 FPS Focal Aura Core Orb
                    Item {
                        Layout.alignment: root.wideLayout ? Qt.AlignVCenter : Qt.AlignHCenter
                        Layout.preferredWidth: 210
                        Layout.preferredHeight: 210

                        AuraCoreOrb {
                            anchors.centerIn: parent
                            orbSize: 204
                            onOrbClicked: orbViewModel.triggerVoice()
                        }
                    }

                    // Right: Status Headline, Live Telemetry Strip & Primary Actions
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignVCenter
                        spacing: 12

                        // Subtle Eyebrow Status Pill
                        Rectangle {
                            Layout.preferredHeight: 26
                            Layout.preferredWidth: statusPillRow.implicitWidth + 18
                            radius: 999
                            color: postureViewModel.personDetected
                                   ? (postureViewModel.aligned ? Theme.statusGoodTint : Theme.statusWarnTint)
                                   : Theme.accentPrimaryTint
                            border.color: postureViewModel.personDetected
                                          ? (postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn)
                                          : Theme.hairlineStrong
                            border.width: 1

                            Row {
                                id: statusPillRow
                                anchors.centerIn: parent
                                spacing: 6

                                LucideIcon {
                                    name: postureViewModel.personDetected ? (postureViewModel.aligned ? "shield-check" : "alert-triangle") : "target"
                                    size: 13
                                    color: postureViewModel.personDetected ? (postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn) : Theme.accentPrimary
                                    anchors.verticalCenter: parent.verticalCenter
                                }

                                Text {
                                    text: postureViewModel.personDetected
                                          ? (postureViewModel.aligned ? "SPINE ALIGNED • LIVE SENSING" : ("ATTENTION • " + postureViewModel.diagnosis.toUpperCase()))
                                          : postureViewModel.diagnosis.toUpperCase()
                                    font.pixelSize: 10
                                    font.weight: Font.Bold
                                    font.letterSpacing: 0.6
                                    font.family: Theme.fontMono
                                    color: postureViewModel.personDetected ? (postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn) : Theme.accentPrimary
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: appViewModel.wellnessScore >= 80
                                  ? "Peak Ergonomic Momentum"
                                  : (postureViewModel.personDetected && !postureViewModel.aligned
                                     ? "Sit back gently and realign your spine"
                                     : "Quiet focus wellness copilot active")
                            font.pixelSize: 24
                            font.weight: Font.Bold
                            font.letterSpacing: -0.6
                            font.family: Theme.fontDisplay
                            color: Theme.textPrimary
                            wrapMode: Text.WordWrap
                        }

                        Text {
                            Layout.fillWidth: true
                            text: "All vision frames stay strictly in transient RAM with zero disk recording. Say \"Aura\" or press Ctrl+K to command any tool."
                            font.pixelSize: 13
                            font.family: Theme.fontSans
                            color: Theme.textSecondary
                            wrapMode: Text.WordWrap
                        }

                        // Primary Action Flow (Never clips)
                        Flow {
                            Layout.fillWidth: true
                            spacing: 10

                            GlassButton {
                                text: "Log Water (+1)"
                                iconName: "droplets"
                                isPrimary: true
                                accentColor: Theme.accentPrimary
                                onClicked: hydrationViewModel.logDrink()
                            }

                            GlassButton {
                                text: "Posture Studio"
                                iconName: "target"
                                onClicked: appViewModel.navigate("posture")
                            }

                            GlassButton {
                                text: "20s Eye Break"
                                iconName: "eye"
                                onClicked: {
                                    appViewModel.navigate("break");
                                    breakViewModel.startBreakNow(20);
                                }
                            }

                            GlassButton {
                                text: appViewModel.focusActive ? ("Focus " + appViewModel.focusFormatted) : "25m Focus Sprint"
                                iconName: "zap"
                                isPrimary: appViewModel.focusActive
                                accentColor: Theme.accentSecondary
                                onClicked: appViewModel.focusActive ? appViewModel.stopFocusSprint() : appViewModel.startFocusSprint(25)
                            }

                            GlassButton {
                                text: "Desk Stretch"
                                iconName: "activity"
                                onClicked: appViewModel.navigate("stretch")
                            }
                        }
                    }
                }
            }

            // -----------------------------------------------------------------
            // 4-Metric Precision Grid (2x2 on compact, 4x1 on wide desktop)
            // -----------------------------------------------------------------
            GridLayout {
                Layout.fillWidth: true
                columns: root.width >= 1060 ? 4 : 2
                columnSpacing: 16
                rowSpacing: 16

                // Tile 1: Composite Wellness Score
                GlassCard {
                    id: scoreTile
                    Layout.fillWidth: true
                    Layout.preferredHeight: 132
                    hoverLift: true
                    padding: 18

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                text: "WELLNESS SCORE"
                                font.pixelSize: 10
                                font.weight: Font.DemiBold
                                font.letterSpacing: 0.8
                                font.family: Theme.fontMono
                                color: Theme.textSecondary
                                Layout.fillWidth: true
                            }
                            LucideIcon { name: "sparkles"; size: 15; color: Theme.accentPrimary }
                        }

                        Row {
                            spacing: 6
                            Text {
                                text: appViewModel.wellnessScore.toString()
                                font.pixelSize: 28
                                font.weight: Font.Bold
                                font.family: Theme.fontMono
                                color: Theme.accentPrimary
                            }
                            Text {
                                text: "/ 100"
                                font.pixelSize: 13
                                font.family: Theme.fontMono
                                color: Theme.textMuted
                                anchors.baseline: parent.children[0].baseline
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: "40% Posture • 30% Water • 30% Breaks"
                            font.pixelSize: 11
                            font.family: Theme.fontSans
                            color: Theme.textSecondary
                            elide: Text.ElideRight
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onEntered: scoreTile.hovered = true
                        onExited: scoreTile.hovered = false
                        onClicked: appViewModel.navigate("analytics")
                    }
                }

                // Tile 2: Posture Telemetry
                GlassCard {
                    id: postureTile
                    Layout.fillWidth: true
                    Layout.preferredHeight: 132
                    hoverLift: true
                    padding: 18

                    readonly property color pCol: postureViewModel.personDetected
                                                  ? (postureViewModel.aligned ? Theme.statusGood : Theme.statusWarn)
                                                  : Theme.textSecondary

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                text: "POSTURE SENSOR"
                                font.pixelSize: 10
                                font.weight: Font.DemiBold
                                font.letterSpacing: 0.8
                                font.family: Theme.fontMono
                                color: Theme.textSecondary
                                Layout.fillWidth: true
                            }
                            LucideIcon { name: "target"; size: 15; color: postureTile.pCol }
                        }

                        Row {
                            spacing: 8
                            Text {
                                text: postureViewModel.personDetected ? (postureViewModel.forwardAngle.toFixed(1) + "°") : "--"
                                font.pixelSize: 28
                                font.weight: Font.Bold
                                font.family: Theme.fontMono
                                color: postureTile.pCol
                            }
                            Text {
                                text: postureViewModel.personDetected ? (postureViewModel.aligned ? "ALIGNED" : "CHECK") : "STANDBY"
                                font.pixelSize: 11
                                font.weight: Font.Bold
                                font.family: Theme.fontMono
                                color: postureTile.pCol
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: postureViewModel.personDetected
                                  ? (postureViewModel.diagnosis + " • " + postureViewModel.neckLoadKg.toFixed(1) + " kg load")
                                  : postureViewModel.diagnosis
                            font.pixelSize: 11
                            font.family: Theme.fontSans
                            color: Theme.textSecondary
                            elide: Text.ElideRight
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onEntered: postureTile.hovered = true
                        onExited: postureTile.hovered = false
                        onClicked: appViewModel.navigate("posture")
                    }
                }

                // Tile 3: Hydration Intake (Click anywhere to log 1 glass)
                GlassCard {
                    id: hydTile
                    Layout.fillWidth: true
                    Layout.preferredHeight: 132
                    hoverLift: true
                    padding: 18

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                text: "HYDRATION (+LOG)"
                                font.pixelSize: 10
                                font.weight: Font.DemiBold
                                font.letterSpacing: 0.8
                                font.family: Theme.fontMono
                                color: Theme.textSecondary
                                Layout.fillWidth: true
                            }
                            LucideIcon { name: "droplets"; size: 15; color: Theme.accentPrimary }
                        }

                        Row {
                            spacing: 6
                            Text {
                                text: hydrationViewModel.todayCount.toString()
                                font.pixelSize: 28
                                font.weight: Font.Bold
                                font.family: Theme.fontMono
                                color: hydrationViewModel.isGoalMet ? Theme.statusGood : Theme.accentPrimary
                            }
                            Text {
                                text: "/ " + hydrationViewModel.dailyGoal + " glasses"
                                font.pixelSize: 13
                                font.family: Theme.fontMono
                                color: Theme.textMuted
                                anchors.baseline: parent.children[0].baseline
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: hydrationViewModel.isGoalMet ? "Daily hydration target reached" : ("Next sip in " + hydrationViewModel.nextReminderCountdown)
                            font.pixelSize: 11
                            font.family: Theme.fontMono
                            color: hydrationViewModel.isGoalMet ? Theme.statusGood : Theme.textSecondary
                            elide: Text.ElideRight
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onEntered: hydTile.hovered = true
                        onExited: hydTile.hovered = false
                        onClicked: hydrationViewModel.logDrink()
                    }
                }

                // Tile 4: Screen Breaks
                GlassCard {
                    id: breakTile
                    Layout.fillWidth: true
                    Layout.preferredHeight: 132
                    hoverLift: true
                    padding: 18

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                text: "20-20-20 BREAKS"
                                font.pixelSize: 10
                                font.weight: Font.DemiBold
                                font.letterSpacing: 0.8
                                font.family: Theme.fontMono
                                color: Theme.textSecondary
                                Layout.fillWidth: true
                            }
                            LucideIcon { name: "eye"; size: 15; color: Theme.accentSecondary }
                        }

                        Row {
                            spacing: 8
                            Text {
                                text: breakViewModel.nextBreakCountdown
                                font.pixelSize: 28
                                font.weight: Font.Bold
                                font.family: Theme.fontMono
                                color: Theme.accentSecondary
                            }
                            Text {
                                text: "NEXT"
                                font.pixelSize: 10
                                font.weight: Font.Bold
                                font.family: Theme.fontMono
                                color: Theme.textMuted
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: "Active: " + breakViewModel.activeTimeFormatted + " • " + breakViewModel.breaksTakenToday + " taken"
                            font.pixelSize: 11
                            font.family: Theme.fontMono
                            color: Theme.textSecondary
                            elide: Text.ElideRight
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onEntered: breakTile.hovered = true
                        onExited: breakTile.hovered = false
                        onClicked: appViewModel.navigate("break")
                    }
                }
            }

            // -----------------------------------------------------------------
            // Interactive Offline Copilot Ask Bar (Voice + Typed Parity)
            // -----------------------------------------------------------------
            GlassCard {
                Layout.fillWidth: true
                implicitHeight: copilotCol.implicitHeight + 36
                padding: 18

                ColumnLayout {
                    id: copilotCol
                    width: parent.width
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        LucideIcon { name: "mic"; size: 15; color: Theme.accentSecondary }
                        Text {
                            text: "Ask Aura Copilot"
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            font.family: Theme.fontDisplay
                            color: Theme.textPrimary
                            Layout.fillWidth: true
                        }
                        Rectangle {
                            Layout.preferredHeight: 20
                            Layout.preferredWidth: offlineChipLbl.implicitWidth + 14
                            radius: 6
                            color: Theme.accentSecondaryTint
                            Text {
                                id: offlineChipLbl
                                anchors.centerIn: parent
                                text: "100% OFFLINE"
                                font.pixelSize: 9
                                font.weight: Font.Bold
                                font.family: Theme.fontMono
                                color: Theme.accentSecondary
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 40
                            radius: 10
                            color: Theme.surfaceElevated
                            border.color: copilotInput.activeFocus ? Theme.accentSecondary : Theme.hairlineStrong
                            border.width: 1

                            TextInput {
                                id: copilotInput
                                anchors.fill: parent
                                anchors.leftMargin: 12
                                anchors.rightMargin: 12
                                verticalAlignment: TextInput.AlignVCenter
                                font.pixelSize: 13
                                font.family: Theme.fontSans
                                color: Theme.textPrimary
                                clip: true
                                selectByMouse: true

                                Text {
                                    anchors.fill: parent
                                    verticalAlignment: Text.AlignVCenter
                                    text: "Ask anything offline or command Aura (e.g. \"Explain cervical load\", \"Log 250ml water\")..."
                                    font.pixelSize: 12
                                    font.family: Theme.fontSans
                                    color: Theme.textMuted
                                    elide: Text.ElideRight
                                    visible: copilotInput.text.length === 0 && !copilotInput.activeFocus
                                }

                                Keys.onReturnPressed: {
                                    if (copilotInput.text.trim().length > 0) {
                                        orbViewModel.submitPrompt(copilotInput.text);
                                        copilotInput.text = "";
                                    }
                                }
                                Keys.onEnterPressed: {
                                    if (copilotInput.text.trim().length > 0) {
                                        orbViewModel.submitPrompt(copilotInput.text);
                                        copilotInput.text = "";
                                    }
                                }
                            }
                        }

                        GlassButton {
                            text: "Ask"
                            iconName: "sparkles"
                            isPrimary: true
                            accentColor: Theme.accentSecondary
                            onClicked: {
                                if (copilotInput.text.trim().length > 0) {
                                    orbViewModel.submitPrompt(copilotInput.text);
                                    copilotInput.text = "";
                                }
                            }
                        }
                    }

                    Flow {
                        Layout.fillWidth: true
                        spacing: 8

                        Repeater {
                            model: ["How is my posture?", "Log 250ml water", "Start 5m break", "Explain cervical load", "Wellness summary"]
                            delegate: GlassButton {
                                compact: true
                                isGhost: true
                                text: modelData
                                onClicked: orbViewModel.submitPrompt(modelData)
                            }
                        }
                    }

                    Rectangle {
                        visible: orbViewModel.copilotReply !== ""
                        Layout.fillWidth: true
                        implicitHeight: replyLbl.implicitHeight + 16
                        radius: 10
                        color: Theme.surfaceElevated
                        border.color: Theme.hairlineBorder
                        border.width: 1

                        Text {
                            id: replyLbl
                            anchors.fill: parent
                            anchors.margins: 8
                            text: orbViewModel.copilotReply
                            font.pixelSize: 12
                            font.family: Theme.fontSans
                            color: Theme.textPrimary
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }

            // -----------------------------------------------------------------
            // Bottom Insights & Quick Multitasking Bar
            // -----------------------------------------------------------------
            GridLayout {
                Layout.fillWidth: true
                columns: root.wideLayout ? 2 : 1
                columnSpacing: 16
                rowSpacing: 16

                // Clinical Guidance Card
                GlassCard {
                    Layout.fillWidth: true
                    implicitHeight: insightCol.implicitHeight + 36
                    padding: 18

                    ColumnLayout {
                        id: insightCol
                        width: parent.width
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            LucideIcon { name: "sparkles"; size: 15; color: Theme.statusGood }
                            Text {
                                text: analyticsViewModel.coachingCards.length > 0 ? analyticsViewModel.coachingCards[0].title : "Ergonomic Coaching"
                                font.pixelSize: 13
                                font.weight: Font.DemiBold
                                font.family: Theme.fontDisplay
                                color: Theme.textPrimary
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                            }
                            Rectangle {
                                Layout.preferredHeight: 20
                                Layout.preferredWidth: badgeLbl.implicitWidth + 14
                                radius: 6
                                color: Theme.statusGoodTint
                                Text {
                                    id: badgeLbl
                                    anchors.centerIn: parent
                                    text: analyticsViewModel.coachingCards.length > 0 ? analyticsViewModel.coachingCards[0].badge : "COACH"
                                    font.pixelSize: 9
                                    font.weight: Font.Bold
                                    font.family: Theme.fontMono
                                    color: Theme.statusGood
                                }
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: analyticsViewModel.coachingCards.length > 0 ? analyticsViewModel.coachingCards[0].text : ""
                            font.pixelSize: 12
                            font.family: Theme.fontSans
                            color: Theme.textSecondary
                            wrapMode: Text.WordWrap
                        }
                    }
                }

                // Streak & Multitasking Controls Card
                GlassCard {
                    Layout.fillWidth: true
                    implicitHeight: quickCol.implicitHeight + 36
                    padding: 18

                    ColumnLayout {
                        id: quickCol
                        width: parent.width
                        spacing: 10

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            LucideIcon { name: "flame"; size: 15; color: Theme.statusWarn }
                            Text {
                                text: achievementsViewModel.streakDays + "-Day Streak • " + achievementsViewModel.rankTitle
                                font.pixelSize: 13
                                font.weight: Font.DemiBold
                                font.family: Theme.fontDisplay
                                color: Theme.textPrimary
                                Layout.fillWidth: true
                                elide: Text.ElideRight
                            }
                        }

                        Flow {
                            Layout.fillWidth: true
                            spacing: 10

                            GlassButton {
                                compact: true
                                text: "Background Tray"
                                iconName: "bell-off"
                                onClicked: appViewModel.minimizeToTray()
                            }

                            GlassButton {
                                compact: true
                                text: "Mini HUD"
                                iconName: "pin"
                                onClicked: appViewModel.toggleMiniMode(true)
                            }

                            GlassButton {
                                compact: true
                                text: "Analytics"
                                iconName: "bar-chart-3"
                                onClicked: appViewModel.navigate("analytics")
                            }

                            GlassButton {
                                compact: true
                                text: "Cmd+K / Ctrl+K"
                                iconName: "command"
                                onClicked: appViewModel.openCommandPalette()
                            }
                        }
                    }
                }
            }
        }
    }
}
