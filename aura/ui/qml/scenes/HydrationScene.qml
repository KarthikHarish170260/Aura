import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"
import ".."

Item {
    id: root

    readonly property bool wideMode: width >= 780

    ScrollView {
        anchors.fill: parent
        contentWidth: availableWidth
        clip: true

        GridLayout {
            width: root.width
            columns: root.wideMode ? 2 : 1
            columnSpacing: 20
            rowSpacing: 20

            // -----------------------------------------------------------------
            // Left: Controls, Targets & Schedule
            // -----------------------------------------------------------------
            GlassCard {
                Layout.preferredWidth: root.wideMode ? 340 : -1
                Layout.fillWidth: !root.wideMode
                Layout.fillHeight: root.wideMode
                implicitHeight: hydLeftCol.implicitHeight + 40
                padding: 20

                ColumnLayout {
                    id: hydLeftCol
                    width: parent.width
                    spacing: 16

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        LucideIcon { name: "droplets"; size: 17; color: Theme.accentPrimary }
                        Text {
                            text: "HYDRATION COACHING"
                            font.pixelSize: 12
                            font.weight: Font.Bold
                            font.letterSpacing: 0.8
                            font.family: Theme.fontMono
                            color: Theme.textPrimary
                            Layout.fillWidth: true
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        text: "Steady water intake supports intervertebral disc elasticity, tear-film lubrication, and sustained alertness."
                        font.pixelSize: 12
                        font.family: Theme.fontSans
                        color: Theme.textSecondary
                        wrapMode: Text.WordWrap
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        Text {
                            text: hydrationViewModel.todayCount.toString()
                            font.pixelSize: 40
                            font.weight: Font.Bold
                            font.family: Theme.fontMono
                            color: hydrationViewModel.isGoalMet ? Theme.statusGood : Theme.accentPrimary
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            Text {
                                text: "of " + hydrationViewModel.dailyGoal + " glasses (" + (hydrationViewModel.dailyGoal * 250) + " ml)"
                                font.pixelSize: 13
                                font.family: Theme.fontSans
                                color: Theme.textPrimary
                            }
                            Text {
                                text: Math.round(hydrationViewModel.fillPercentage * 100) + "% achieved"
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                                font.family: Theme.fontMono
                                color: hydrationViewModel.isGoalMet ? Theme.statusGood : Theme.textSecondary
                            }
                        }
                    }

                    // Progress track
                    Rectangle {
                        Layout.fillWidth: true
                        height: 8
                        radius: 4
                        color: Theme.trackBg
                        Rectangle {
                            height: parent.height
                            width: parent.width * Math.min(1.0, hydrationViewModel.fillPercentage)
                            radius: 4
                            color: hydrationViewModel.isGoalMet ? Theme.statusGood : Theme.accentPrimary
                            Behavior on width { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
                        }
                    }

                    // Action Buttons
                    GlassButton {
                        Layout.fillWidth: true
                        text: "Log 1 Glass (250ml)"
                        iconName: "plus"
                        isPrimary: true
                        accentColor: Theme.accentPrimary
                        onClicked: hydrationViewModel.logDrink(1)
                    }

                    GlassButton {
                        Layout.fillWidth: true
                        text: "Log 500ml Bottle (2 Glasses)"
                        iconName: "droplets"
                        onClicked: hydrationViewModel.logDrink(2)
                    }

                    GlassButton {
                        Layout.fillWidth: true
                        text: "Snooze Next Reminder"
                        iconName: "clock"
                        onClicked: hydrationViewModel.snooze()
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                    // Daily Target Stepper Control
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Text {
                            text: "Daily Goal (Glasses)"
                            font.pixelSize: 12
                            font.family: Theme.fontSans
                            color: Theme.textSecondary
                            Layout.fillWidth: true
                        }

                        GlassButton {
                            compact: true
                            iconName: "minus"
                            text: ""
                            disabled: hydrationViewModel.dailyGoal <= 2
                            onClicked: appViewModel.setHydrationGoal(hydrationViewModel.dailyGoal - 1)
                        }

                        Text {
                            text: hydrationViewModel.dailyGoal.toString()
                            font.pixelSize: 13
                            font.weight: Font.Bold
                            font.family: Theme.fontMono
                            color: Theme.textPrimary
                            Layout.preferredWidth: 26
                            horizontalAlignment: Text.AlignHCenter
                        }

                        GlassButton {
                            compact: true
                            iconName: "plus"
                            text: ""
                            disabled: hydrationViewModel.dailyGoal >= 20
                            onClicked: appViewModel.setHydrationGoal(hydrationViewModel.dailyGoal + 1)
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Next reminder"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true }
                        Text { text: hydrationViewModel.nextReminderCountdown; font.pixelSize: 12; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.accentPrimary }
                    }
                }
            }

            // -----------------------------------------------------------------
            // Right: Fluid Vessel Visualization
            // -----------------------------------------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.fillHeight: root.wideMode
                implicitHeight: Math.max(400, vesselCol.implicitHeight + 48)
                padding: 24

                ColumnLayout {
                    id: vesselCol
                    anchors.centerIn: parent
                    width: Math.min(380, parent.width)
                    spacing: 20

                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "DAILY HYDRATION VESSEL"
                        font.pixelSize: 11
                        font.weight: Font.Bold
                        font.letterSpacing: 1.0
                        font.family: Theme.fontMono
                        color: Theme.textSecondary
                    }

                    // Clean 2D Fluid Vessel
                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        width: 152
                        height: 236
                        radius: 24
                        color: Theme.trackBg
                        border.color: hydrationViewModel.isGoalMet ? Theme.statusGood : Theme.accentPrimary
                        border.width: 2
                        clip: true

                        Rectangle {
                            anchors.bottom: parent.bottom
                            anchors.left: parent.left
                            anchors.right: parent.right
                            height: parent.height * Math.min(1.0, hydrationViewModel.fillPercentage)
                            color: hydrationViewModel.isGoalMet ? Theme.statusGood : Theme.accentPrimary
                            opacity: 0.72
                            Behavior on height {
                                SpringAnimation { spring: 3.2; damping: 0.55; epsilon: 0.5 }
                            }
                        }

                        Column {
                            anchors.centerIn: parent
                            spacing: 2
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: Math.round(hydrationViewModel.fillPercentage * 100) + "%"
                                font.pixelSize: 28
                                font.weight: Font.Bold
                                font.family: Theme.fontMono
                                color: Theme.textPrimary
                            }
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: (hydrationViewModel.todayCount * 250) + " ml"
                                font.pixelSize: 12
                                font.family: Theme.fontMono
                                color: Theme.textSecondary
                            }
                        }
                    }

                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: hydrationViewModel.isGoalMet
                              ? "Daily hydration target completed"
                              : (hydrationViewModel.goalRemaining + " glasses remaining today")
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        font.family: Theme.fontSans
                        color: hydrationViewModel.isGoalMet ? Theme.statusGood : Theme.textPrimary
                    }
                }
            }
        }
    }
}
