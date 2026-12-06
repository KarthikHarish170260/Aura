import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"
import ".."

Item {
    id: root

    property var breakdown: analyticsViewModel.scoreBreakdown
    property var history: analyticsViewModel.weeklyHistory
    readonly property bool splitHorizontal: width >= 860

    ScrollView {
        anchors.fill: parent
        contentWidth: availableWidth
        clip: true

        GridLayout {
            width: root.width
            columns: root.splitHorizontal ? 2 : 1
            columnSpacing: 20
            rowSpacing: 20

            // -----------------------------------------------------------------
            // Left Column: Score Breakdown, Adaptive Bandit & Offline AI Coach
            // -----------------------------------------------------------------
            ColumnLayout {
                Layout.preferredWidth: root.splitHorizontal ? 340 : -1
                Layout.fillWidth: !root.splitHorizontal
                Layout.alignment: Qt.AlignTop
                spacing: 16

                GlassCard {
                    Layout.fillWidth: true
                    implicitHeight: scoreCol.implicitHeight + 38
                    padding: 19

                    ColumnLayout {
                        id: scoreCol
                        width: parent.width
                        spacing: 14

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            LucideIcon { name: "bar-chart-3"; size: 17; color: Theme.accentPrimary }
                            Text {
                                text: "SCORE BREAKDOWN"
                                font.pixelSize: 12; font.weight: Font.Bold; font.letterSpacing: 0.8; font.family: Theme.fontMono
                                color: Theme.textPrimary
                                Layout.fillWidth: true
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: "Transparent weighted scoring across spine posture, daily hydration, and screen-break compliance."
                            font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; wrapMode: Text.WordWrap
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                        // Posture (40 pts)
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 5
                            RowLayout {
                                Layout.fillWidth: true
                                Text { text: "Posture Alignment"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textPrimary; Layout.fillWidth: true }
                                Text { text: (root.breakdown.posture ? root.breakdown.posture.points : 0) + " / 40 pts"; font.pixelSize: 12; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.accentPrimary }
                            }
                            Rectangle {
                                Layout.fillWidth: true; height: 6; radius: 3; color: Theme.trackBg
                                Rectangle { height: parent.height; radius: 3; color: Theme.accentPrimary; width: parent.width * Math.min(1.0, root.breakdown.posture ? (root.breakdown.posture.points / 40.0) : 0) }
                            }
                        }

                        // Hydration (30 pts)
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 5
                            RowLayout {
                                Layout.fillWidth: true
                                Text { text: "Daily Hydration"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textPrimary; Layout.fillWidth: true }
                                Text { text: (root.breakdown.hydration ? root.breakdown.hydration.points : 0) + " / 30 pts"; font.pixelSize: 12; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.statusGood }
                            }
                            Rectangle {
                                Layout.fillWidth: true; height: 6; radius: 3; color: Theme.trackBg
                                Rectangle { height: parent.height; radius: 3; color: Theme.statusGood; width: parent.width * Math.min(1.0, root.breakdown.hydration ? (root.breakdown.hydration.points / 30.0) : 0) }
                            }
                        }

                        // Breaks (30 pts)
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 5
                            RowLayout {
                                Layout.fillWidth: true
                                Text { text: "20-20-20 Breaks"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textPrimary; Layout.fillWidth: true }
                                Text { text: (root.breakdown.breaks ? root.breakdown.breaks.points : 0) + " / 30 pts"; font.pixelSize: 12; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.accentSecondary }
                            }
                            Rectangle {
                                Layout.fillWidth: true; height: 6; radius: 3; color: Theme.trackBg
                                Rectangle { height: parent.height; radius: 3; color: Theme.accentSecondary; width: parent.width * Math.min(1.0, root.breakdown.breaks ? (root.breakdown.breaks.points / 30.0) : 0) }
                            }
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                        // Exports
                        Flow {
                            Layout.fillWidth: true
                            spacing: 8

                            GlassButton {
                                compact: true
                                iconName: "download"
                                text: "Export CSV"
                                onClicked: {
                                    var rows = analyticsViewModel.exportCsv("sessions", "aura_export_sessions.csv");
                                    exportStatusText.text = rows > 0 ? ("Exported " + rows + " session rows to Desktop CSV.") : "CSV written to Desktop.";
                                }
                            }

                            GlassButton {
                                compact: true
                                iconName: "file-text"
                                text: "Export PDF Report"
                                accentColor: Theme.statusGood
                                onClicked: {
                                    var p = analyticsViewModel.exportPdf();
                                    exportStatusText.text = p !== "" ? "Weekly audit PDF saved to Desktop." : "PDF report export unavailable.";
                                }
                            }
                        }

                        Text {
                            id: exportStatusText
                            visible: text !== ""
                            Layout.fillWidth: true
                            text: ""
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                            font.family: Theme.fontSans
                            color: Theme.statusGood
                            wrapMode: Text.WordWrap
                        }
                    }
                }

                // Adaptive Bandit & Local AI Coach Card
                GlassCard {
                    Layout.fillWidth: true
                    implicitHeight: coachBoxCol.implicitHeight + 38
                    padding: 19

                    ColumnLayout {
                        id: coachBoxCol
                        width: parent.width
                        spacing: 10

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            LucideIcon { name: "sparkles"; size: 16; color: Theme.accentSecondary }
                            Text {
                                text: "ADAPTIVE ERGONOMIC COACH"
                                font.pixelSize: 11; font.weight: Font.Bold; font.letterSpacing: 0.7; font.family: Theme.fontMono
                                color: Theme.textPrimary
                                Layout.fillWidth: true
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: analyticsViewModel.adaptiveRecommendation
                            font.pixelSize: 11
                            font.family: Theme.fontSans
                            color: Theme.textMuted
                            wrapMode: Text.WordWrap
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                        Text {
                            Layout.fillWidth: true
                            text: analyticsViewModel.coachBusy ? "Thinking with local biometric context..." : analyticsViewModel.coachAdvice
                            font.pixelSize: 12
                            font.family: Theme.fontSans
                            color: Theme.textPrimary
                            wrapMode: Text.WordWrap
                        }

                        // Custom Interactive Coach Question Bar
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 34
                                radius: 9
                                color: Theme.trackBg
                                border.color: coachInput.activeFocus ? Theme.accentSecondary : Theme.hairlineBorder
                                border.width: 1

                                TextInput {
                                    id: coachInput
                                    anchors.fill: parent
                                    anchors.leftMargin: 10
                                    anchors.rightMargin: 10
                                    verticalAlignment: TextInput.AlignVCenter
                                    font.pixelSize: 12
                                    font.family: Theme.fontSans
                                    color: Theme.textPrimary
                                    selectionColor: Theme.accentPrimary
                                    clip: true

                                    Text {
                                        anchors.fill: parent
                                        verticalAlignment: Text.AlignVCenter
                                        text: "Ask Coach about pain, water, or score..."
                                        font.pixelSize: 12
                                        font.family: Theme.fontSans
                                        color: Theme.textMuted
                                        visible: !coachInput.text
                                        elide: Text.ElideRight
                                    }

                                    Keys.onReturnPressed: {
                                        if (coachInput.text.trim() !== "") {
                                            analyticsViewModel.askCoach(coachInput.text);
                                            coachInput.text = "";
                                        }
                                    }
                                }
                            }

                            GlassButton {
                                compact: true
                                isPrimary: true
                                accentColor: Theme.accentSecondary
                                iconName: "send"
                                text: "Ask"
                                onClicked: {
                                    if (coachInput.text.trim() !== "") {
                                        analyticsViewModel.askCoach(coachInput.text);
                                        coachInput.text = "";
                                    } else {
                                        analyticsViewModel.askCoach("How is my score today?");
                                    }
                                }
                            }
                        }

                        Flow {
                            Layout.fillWidth: true
                            spacing: 6

                            GlassButton { compact: true; text: "Neck Strain"; onClicked: analyticsViewModel.askCoach("How to relieve neck strain at laptop?") }
                            GlassButton { compact: true; text: "Monitor Height"; onClicked: analyticsViewModel.askCoach("Optimal laptop monitor height?") }
                            GlassButton { compact: true; text: "Eye Fatigue"; onClicked: analyticsViewModel.askCoach("Prevent digital eye strain") }
                            GlassButton { compact: true; text: "Today's Score"; onClicked: analyticsViewModel.askCoach("Diagnose my focus and wellness score today") }
                        }
                    }
                }
            }

            // -----------------------------------------------------------------
            // Right Column: 7-Day Real Chart, Coaching Deck & History Table
            // -----------------------------------------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignTop
                implicitHeight: rightCol.implicitHeight + 40
                padding: 20

                ColumnLayout {
                    id: rightCol
                    width: parent.width
                    spacing: 18

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "7-DAY WELLNESS TRAJECTORY"
                            font.pixelSize: 12; font.weight: Font.Bold; font.letterSpacing: 0.8; font.family: Theme.fontMono
                            color: Theme.textPrimary
                            Layout.fillWidth: true
                        }
                        GlassButton {
                            compact: true
                            isGhost: true
                            iconName: "rotate-ccw"
                            text: "Refresh"
                            onClicked: analyticsViewModel.refresh()
                        }
                    }

                    // Responsive 7-Day Real Bar Chart (Zero overlap)
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 150
                        spacing: 10

                        Repeater {
                            model: root.history
                            delegate: ColumnLayout {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                spacing: 6

                                Item {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true

                                    Text {
                                        anchors.bottom: barRect.top
                                        anchors.bottomMargin: 4
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        text: Math.round(modelData.score).toString()
                                        font.pixelSize: 10
                                        font.weight: Font.Bold
                                        font.family: Theme.fontMono
                                        color: modelData.day === "Today" ? Theme.accentPrimary : Theme.textSecondary
                                    }

                                    Rectangle {
                                        id: barRect
                                        anchors.bottom: parent.bottom
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        width: Math.min(28, Math.max(14, parent.width * 0.45))
                                        radius: 6
                                        color: modelData.day === "Today" ? Theme.accentPrimary : (modelData.score > 0 ? Theme.accentSecondary : Theme.trackBg)
                                        height: Math.max(8, (modelData.score / 100.0) * (parent.height - 22))
                                        Behavior on height { NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }
                                    }
                                }

                                Text {
                                    Layout.alignment: Qt.AlignHCenter
                                    text: modelData.day
                                    font.pixelSize: 11
                                    font.weight: modelData.day === "Today" ? Font.Bold : Font.Normal
                                    font.family: Theme.fontMono
                                    color: modelData.day === "Today" ? Theme.accentPrimary : Theme.textSecondary
                                }
                            }
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                    Text {
                        text: "CLINICAL INSIGHTS"
                        font.pixelSize: 11; font.weight: Font.Bold; font.letterSpacing: 0.8; font.family: Theme.fontMono
                        color: Theme.textSecondary
                    }

                    // Responsive Coaching Cards Grid (Wraps cleanly instead of crushing titles!)
                    GridLayout {
                        Layout.fillWidth: true
                        columns: parent.width >= 600 ? 3 : 1
                        columnSpacing: 12
                        rowSpacing: 12

                        Repeater {
                            model: analyticsViewModel.coachingCards
                            delegate: Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: cardInner.implicitHeight + 24
                                radius: 12
                                color: Theme.trackBg
                                border.color: modelData.type === "warning" ? Theme.statusWarn : (modelData.type === "positive" ? Theme.statusGood : Theme.hairlineBorder)
                                border.width: 1

                                ColumnLayout {
                                    id: cardInner
                                    anchors.fill: parent
                                    anchors.margins: 12
                                    spacing: 6

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 6

                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.title
                                            font.weight: Font.DemiBold
                                            font.pixelSize: 12
                                            font.family: Theme.fontDisplay
                                            color: Theme.textPrimary
                                            elide: Text.ElideRight
                                        }

                                        Rectangle {
                                            Layout.preferredHeight: 18
                                            Layout.preferredWidth: bTxt.implicitWidth + 10
                                            radius: 5
                                            color: modelData.type === "warning" ? Theme.statusWarnTint : (modelData.type === "positive" ? Theme.statusGoodTint : Theme.accentSecondaryTint)

                                            Text {
                                                id: bTxt
                                                anchors.centerIn: parent
                                                text: modelData.badge
                                                font.pixelSize: 8
                                                font.weight: Font.Bold
                                                font.family: Theme.fontMono
                                                color: modelData.type === "warning" ? Theme.statusWarn : (modelData.type === "positive" ? Theme.statusGood : Theme.accentSecondary)
                                            }
                                        }
                                    }

                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.text
                                        font.pixelSize: 11
                                        font.family: Theme.fontSans
                                        color: Theme.textSecondary
                                        wrapMode: Text.WordWrap
                                    }
                                }
                            }
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                    // Clean Tabular Telemetry Log
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 12
                            Text { text: "DAY"; Layout.preferredWidth: 56; font.pixelSize: 10; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.textMuted }
                            Text { text: "SCORE"; Layout.preferredWidth: 68; font.pixelSize: 10; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.textMuted }
                            Text { text: "WATER"; Layout.preferredWidth: 64; font.pixelSize: 10; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.textMuted }
                            Text { text: "BREAKS"; Layout.preferredWidth: 64; font.pixelSize: 10; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.textMuted }
                            Text { text: "POSTURE TIME"; Layout.fillWidth: true; font.pixelSize: 10; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.textMuted }
                        }

                        Repeater {
                            model: root.history
                            delegate: RowLayout {
                                Layout.fillWidth: true
                                spacing: 12
                                Text { text: modelData.day; Layout.preferredWidth: 56; font.pixelSize: 12; font.weight: Font.Medium; font.family: Theme.fontMono; color: Theme.textPrimary }
                                Text { text: Math.round(modelData.score) + " / 100"; Layout.preferredWidth: 68; font.pixelSize: 12; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.accentPrimary }
                                Text { text: modelData.glasses + " gl"; Layout.preferredWidth: 64; font.pixelSize: 12; font.family: Theme.fontMono; color: Theme.textSecondary }
                                Text { text: modelData.breaks.toString(); Layout.preferredWidth: 64; font.pixelSize: 12; font.family: Theme.fontMono; color: Theme.statusGood }
                                Text { text: modelData.good_min + "m good • " + modelData.bad_min + "m alert"; Layout.fillWidth: true; font.pixelSize: 11; font.family: Theme.fontSans; color: Theme.textSecondary; elide: Text.ElideRight }
                            }
                        }
                    }
                }
            }
        }
    }
}
