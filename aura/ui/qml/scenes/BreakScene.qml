import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"
import ".."

Item {
    id: root

    ScrollView {
        anchors.fill: parent
        contentWidth: availableWidth
        clip: true

        Item {
            width: parent.width
            implicitHeight: Math.max(root.height, breakCard.implicitHeight + 32)

            GlassCard {
                id: breakCard
                anchors.centerIn: parent
                width: Math.min(640, parent.width - 16)
                implicitHeight: breakCol.implicitHeight + 56
                padding: 28
                cardBorderColor: breakViewModel.isBreakActive ? Theme.accentSecondary : Theme.hairlineBorder

                ColumnLayout {
                    id: breakCol
                    width: parent.width
                    spacing: 20

                    // Status Eyebrow
                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredHeight: 26
                        Layout.preferredWidth: eyePillRow.implicitWidth + 18
                        radius: 999
                        color: Theme.accentSecondaryTint
                        border.color: Qt.rgba(99/255, 102/255, 241/255, 0.35)
                        border.width: 1

                        Row {
                            id: eyePillRow
                            anchors.centerIn: parent
                            spacing: 6
                            LucideIcon { name: "eye"; size: 13; color: Theme.accentSecondary; anchors.verticalCenter: parent.verticalCenter }
                            Text {
                                text: breakViewModel.breakType === "short" ? "20-20-20 OCULAR RECOVERY" : "5-MINUTE MOVEMENT RESET"
                                font.pixelSize: 10; font.weight: Font.Bold; font.letterSpacing: 0.8; font.family: Theme.fontMono
                                color: Theme.accentSecondary
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        text: breakViewModel.isBreakActive ? "Relax Your Focal Muscles" : "Prevent Digital Eye Strain"
                        font.pixelSize: 22
                        font.weight: Font.Bold
                        font.letterSpacing: -0.5
                        font.family: Theme.fontDisplay
                        color: Theme.textPrimary
                    }

                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        text: "Shift your gaze to an object at least 20 feet away, blink slowly to replenish tear film, and breathe evenly."
                        font.pixelSize: 13
                        font.family: Theme.fontSans
                        color: Theme.textSecondary
                        wrapMode: Text.WordWrap
                    }

                    // Ambient Breathing Guidance Ring
                    Item {
                        Layout.alignment: Qt.AlignHCenter
                        width: 184
                        height: 184

                        Rectangle {
                            anchors.centerIn: parent
                            width: 164
                            height: 164
                            radius: 82
                            color: "transparent"
                            border.color: Theme.accentSecondary
                            border.width: 1.5
                            opacity: 0.32

                            SequentialAnimation on scale {
                                loops: Animation.Infinite
                                running: !appViewModel.reduceMotion
                                NumberAnimation { from: 0.86; to: 1.18; duration: 4000; easing.type: Easing.InOutSine }
                                NumberAnimation { from: 1.18; to: 0.86; duration: 4000; easing.type: Easing.InOutSine }
                            }
                        }

                        Rectangle {
                            anchors.centerIn: parent
                            width: 122
                            height: 122
                            radius: 61
                            color: Theme.accentSecondaryTint
                            border.color: Theme.accentSecondary
                            border.width: 2

                            Column {
                                anchors.centerIn: parent
                                spacing: 2

                                Text {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    text: breakViewModel.isBreakActive ? "INHALE / EXHALE" : "NEXT IN"
                                    font.pixelSize: 9
                                    font.weight: Font.Bold
                                    font.letterSpacing: 1.1
                                    font.family: Theme.fontMono
                                    color: Theme.accentSecondary
                                }

                                Text {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    text: breakViewModel.isBreakActive ? (breakViewModel.secondsRemaining + "s") : breakViewModel.nextBreakCountdown
                                    font.pixelSize: 26
                                    font.weight: Font.Bold
                                    font.family: Theme.fontMono
                                    color: Theme.textPrimary
                                }
                            }
                        }
                    }

                    // Compliance & Live Ocular Fatigue Counters
                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        spacing: 20
                        Text { text: "Active: " + breakViewModel.activeTimeFormatted; font.pixelSize: 12; font.family: Theme.fontMono; color: Theme.textSecondary }
                        Text { text: "Breaks: " + breakViewModel.breaksTakenToday; font.pixelSize: 12; font.family: Theme.fontMono; color: Theme.statusGood }
                        Text {
                            text: "Blinks: " + postureViewModel.totalBlinks + " • " + postureViewModel.eyeStrainStatus
                            font.pixelSize: 12
                            font.family: Theme.fontMono
                            color: postureViewModel.eyeStrainStatus === "Rested" ? Theme.accentPrimary : Theme.statusWarn
                        }
                    }

                    // Active vs Idle Action Controls
                    Flow {
                        Layout.alignment: Qt.AlignHCenter
                        visible: breakViewModel.isBreakActive
                        spacing: 12

                        GlassButton {
                            text: "Complete Break"
                            iconName: "check"
                            isPrimary: true
                            accentColor: Theme.statusGood
                            onClicked: {
                                breakViewModel.takeBreak();
                                appViewModel.navigate("dashboard");
                            }
                        }

                        GlassButton {
                            text: "Skip Break"
                            iconName: "skip-forward"
                            onClicked: {
                                breakViewModel.skipBreak();
                                appViewModel.navigate("dashboard");
                            }
                        }
                    }

                    Flow {
                        Layout.alignment: Qt.AlignHCenter
                        visible: !breakViewModel.isBreakActive
                        spacing: 10

                        GlassButton {
                            text: "Start 20s Eye Break"
                            iconName: "play"
                            isPrimary: true
                            accentColor: Theme.accentPrimary
                            onClicked: breakViewModel.startBreakNow(20)
                        }

                        GlassButton {
                            text: "5m Movement"
                            iconName: "activity"
                            accentColor: Theme.accentSecondary
                            onClicked: breakViewModel.startBreakNow(300)
                        }

                        GlassButton {
                            text: appViewModel.focusActive ? ("Stop Focus " + appViewModel.focusFormatted) : "25m Focus Sprint"
                            iconName: "zap"
                            isPrimary: appViewModel.focusActive
                            accentColor: Theme.accentSecondary
                            onClicked: appViewModel.focusActive ? appViewModel.stopFocusSprint() : appViewModel.startFocusSprint(25)
                        }
                    }
                }
            }
        }
    }
}
