import QtQuick
import QtQuick.Controls.Basic
import "components"

Rectangle {
    id: root
    color: Theme.bgCanvas

    ScrollView {
        anchors.fill: parent
        anchors.margins: 24
        contentWidth: availableWidth

        Column {
            width: Math.min(820, root.width - 48)
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 20

            Row {
                spacing: 10
                LucideIcon {
                    name: "sparkles"
                    size: 18
                    color: Theme.accentPrimary
                    anchors.verticalCenter: parent.verticalCenter
                }
                Text {
                    text: "AURA ACCESSIBLE 2D HUD"
                    font.pixelSize: 15
                    font.weight: Font.Bold
                    font.letterSpacing: -0.3
                    font.family: Theme.fontDisplay
                    color: Theme.textPrimary
                    anchors.verticalCenter: parent.verticalCenter
                }
            }

            Grid {
                columns: 2
                spacing: 16
                width: parent.width

                GlassCard {
                    width: (parent.width - 16) / 2
                    height: 120
                    Column {
                        spacing: 6
                        Text { text: "WELLNESS SCORE"; font.pixelSize: 10; font.weight: Font.DemiBold; font.family: Theme.fontMono; color: Theme.textSecondary }
                        Text { text: appViewModel.wellnessScore + " / 100"; font.pixelSize: 26; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.accentPrimary }
                        Text { text: "Posture (40%) + Hydration (30%) + Breaks (30%)"; font.pixelSize: 11; font.family: Theme.fontSans; color: Theme.textMuted }
                    }
                }

                GlassCard {
                    width: (parent.width - 16) / 2
                    height: 120
                    Column {
                        spacing: 6
                        Text { text: "POSTURE TELEMETRY"; font.pixelSize: 10; font.weight: Font.DemiBold; font.family: Theme.fontMono; color: Theme.textSecondary }
                        Text { text: postureViewModel.forwardAngle.toFixed(1) + "°"; font.pixelSize: 26; font.weight: Font.Bold; font.family: Theme.fontMono; color: postureViewModel.aligned ? Theme.statusGood : Theme.statusError }
                        Text { text: postureViewModel.diagnosis; font.pixelSize: 11; font.family: Theme.fontSans; color: Theme.textSecondary }
                    }
                }

                GlassCard {
                    width: (parent.width - 16) / 2
                    height: 120
                    Column {
                        spacing: 6
                        Text { text: "HYDRATION STATUS"; font.pixelSize: 10; font.weight: Font.DemiBold; font.family: Theme.fontMono; color: Theme.textSecondary }
                        Text { text: hydrationViewModel.todayCount + " / " + hydrationViewModel.dailyGoal + " glasses"; font.pixelSize: 26; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.accentPrimary }
                        Text { text: hydrationViewModel.isGoalMet ? "Daily target reached" : "Consistent hydration active"; font.pixelSize: 11; font.family: Theme.fontSans; color: Theme.textSecondary }
                    }
                }

                GlassCard {
                    width: (parent.width - 16) / 2
                    height: 120
                    Column {
                        spacing: 6
                        Text { text: "ACTIVE STREAK"; font.pixelSize: 10; font.weight: Font.DemiBold; font.family: Theme.fontMono; color: Theme.textSecondary }
                        Text { text: achievementsViewModel.streakDays + " days"; font.pixelSize: 26; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.statusWarn }
                        Text { text: achievementsViewModel.rankTitle; font.pixelSize: 11; font.family: Theme.fontSans; color: Theme.textSecondary }
                    }
                }
            }

            Flow {
                width: parent.width
                spacing: 12
                GlassButton {
                    text: "Log Water Glass"
                    iconName: "droplets"
                    isPrimary: true
                    onClicked: hydrationViewModel.logDrink()
                }
                GlassButton {
                    text: "Calibrate Posture"
                    iconName: "target"
                    onClicked: postureViewModel.startCalibration()
                }
                GlassButton {
                    text: "Desk Stretch"
                    iconName: "activity"
                    onClicked: appViewModel.navigate("stretch")
                }
                GlassButton {
                    text: "Return to Studio Mode"
                    iconName: "sparkles"
                    onClicked: appViewModel.toggleLowGraphics(false)
                }
            }
        }
    }
}
