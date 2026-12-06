import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"
import ".."

Item {
    id: root

    property int stageIndex: 0
    property int secondsRemaining: 15
    property var stages: [
        { title: "Cervical Lateral Decompression", instruction: "Gently tilt your head right for 7 seconds, then left to release upper trapezius and neck tension.", icon: "activity" },
        { title: "Scapular Retraction", instruction: "Draw both shoulder blades back and downward, lifting your chest to reverse forward rounding.", icon: "target" },
        { title: "20-20-20 Ocular Recovery", instruction: "Gaze smoothly into the distance beyond 20 feet and blink slowly to refresh eye hydration.", icon: "eye" }
    ]

    Component.onCompleted: postureViewModel.setStretchStage(0)
    onStageIndexChanged: postureViewModel.setStretchStage(stageIndex)

    Timer {
        id: stageTimer
        interval: 1000
        running: true
        repeat: true
        onTriggered: {
            if (root.secondsRemaining > 1) {
                root.secondsRemaining -= 1;
            } else {
                if (root.stageIndex < 2) {
                    root.stageIndex += 1;
                    root.secondsRemaining = 15;
                } else {
                    stageTimer.stop();
                    appViewModel.navigate("dashboard");
                }
            }
        }
    }

    ScrollView {
        anchors.fill: parent
        contentWidth: availableWidth
        clip: true

        Item {
            width: parent.width
            implicitHeight: Math.max(root.height, stretchCard.implicitHeight + 32)

            GlassCard {
                id: stretchCard
                anchors.centerIn: parent
                width: Math.min(660, parent.width - 16)
                implicitHeight: stretchCol.implicitHeight + 56
                padding: 28
                cardBorderColor: Theme.accentPrimary

                ColumnLayout {
                    id: stretchCol
                    width: parent.width
                    spacing: 18

                    // Top Stage Stepper
                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        spacing: 8

                        Repeater {
                            model: 3
                            delegate: Rectangle {
                                width: index === root.stageIndex ? 32 : 12
                                height: 6
                                radius: 3
                                color: index <= root.stageIndex ? Theme.accentPrimary : Theme.trackBg
                                Behavior on width { NumberAnimation { duration: 200 } }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 14

                        Rectangle {
                            Layout.preferredWidth: 46
                            Layout.preferredHeight: 46
                            radius: 12
                            color: Theme.accentPrimaryTint
                            border.color: Qt.rgba(56/255, 189/255, 248/255, 0.35)
                            border.width: 1

                            LucideIcon {
                                anchors.centerIn: parent
                                name: root.stages[root.stageIndex].icon
                                size: 22
                                color: Theme.accentPrimary
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2

                            Text {
                                text: "STAGE " + (root.stageIndex + 1) + " OF 3"
                                font.pixelSize: 10
                                font.weight: Font.Bold
                                font.letterSpacing: 1.0
                                font.family: Theme.fontMono
                                color: Theme.accentPrimary
                            }

                            Text {
                                Layout.fillWidth: true
                                text: root.stages[root.stageIndex].title
                                font.pixelSize: 20
                                font.weight: Font.Bold
                                font.letterSpacing: -0.4
                                font.family: Theme.fontDisplay
                                color: Theme.textPrimary
                                wrapMode: Text.WordWrap
                            }
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                    Text {
                        Layout.fillWidth: true
                        text: root.stages[root.stageIndex].instruction
                        font.pixelSize: 14
                        font.family: Theme.fontSans
                        color: Theme.textSecondary
                        wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter
                    }

                    // Live Form Verification Badge (via GuidedStretchManager)
                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredHeight: 30
                        Layout.preferredWidth: formRow.implicitWidth + 22
                        radius: 999
                        visible: postureViewModel.personDetected
                        color: postureViewModel.stretchFeedback.good_form ? Theme.statusGoodTint : Theme.statusWarnTint
                        border.color: postureViewModel.stretchFeedback.good_form ? Theme.statusGood : Theme.statusWarn
                        border.width: 1

                        Row {
                            id: formRow
                            anchors.centerIn: parent
                            spacing: 6
                            LucideIcon {
                                name: postureViewModel.stretchFeedback.good_form ? "check" : "sliders"
                                size: 13
                                color: postureViewModel.stretchFeedback.good_form ? Theme.statusGood : Theme.statusWarn
                                anchors.verticalCenter: parent.verticalCenter
                            }
                            Text {
                                text: postureViewModel.stretchFeedback.good_form ? "FORM ALIGNED" : "ADJUST NECK & SHOULDERS"
                                font.pixelSize: 10; font.weight: Font.Bold; font.family: Theme.fontMono
                                color: postureViewModel.stretchFeedback.good_form ? Theme.statusGood : Theme.statusWarn
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }
                    }

                    // Circular Countdown Ring
                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        width: 104
                        height: 104
                        radius: 52
                        color: Theme.trackBg
                        border.color: Theme.accentPrimary
                        border.width: 2

                        Column {
                            anchors.centerIn: parent
                            spacing: 2
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: root.secondsRemaining.toString()
                                font.pixelSize: 32
                                font.weight: Font.Bold
                                font.family: Theme.fontMono
                                color: Theme.textPrimary
                            }
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: "SECONDS"
                                font.pixelSize: 9
                                font.weight: Font.Bold
                                font.letterSpacing: 1.0
                                font.family: Theme.fontMono
                                color: Theme.textSecondary
                            }
                        }
                    }

                    Flow {
                        Layout.alignment: Qt.AlignHCenter
                        spacing: 12

                        GlassButton {
                            text: root.stageIndex < 2 ? "Next Stage" : "Complete Routine"
                            iconName: root.stageIndex < 2 ? "chevron-right" : "check"
                            isPrimary: true
                            accentColor: Theme.accentPrimary
                            onClicked: {
                                if (root.stageIndex < 2) {
                                    root.stageIndex += 1;
                                    root.secondsRemaining = 15;
                                } else {
                                    stageTimer.stop();
                                    appViewModel.navigate("dashboard");
                                }
                            }
                        }

                        GlassButton {
                            text: "Back to Dashboard"
                            iconName: "arrow-left"
                            onClicked: {
                                stageTimer.stop();
                                appViewModel.navigate("dashboard");
                            }
                        }
                    }
                }
            }
        }
    }
}
