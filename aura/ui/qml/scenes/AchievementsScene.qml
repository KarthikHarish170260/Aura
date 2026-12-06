import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"
import ".."

Item {
    id: root

    readonly property bool splitHorizontal: width >= 780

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
            // Left Panel: Streaks & Level Progression
            // -----------------------------------------------------------------
            GlassCard {
                Layout.preferredWidth: root.splitHorizontal ? 320 : -1
                Layout.fillWidth: !root.splitHorizontal
                Layout.alignment: Qt.AlignTop
                implicitHeight: streakCol.implicitHeight + 40
                padding: 20

                ColumnLayout {
                    id: streakCol
                    width: parent.width
                    spacing: 16

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        LucideIcon { name: "trophy"; size: 17; color: Theme.statusWarn }
                        Text {
                            text: "WELLNESS MILESTONES"
                            font.pixelSize: 12; font.weight: Font.Bold; font.letterSpacing: 0.8; font.family: Theme.fontMono
                            color: Theme.textPrimary
                            Layout.fillWidth: true
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 14

                        Text {
                            text: achievementsViewModel.streakDays.toString()
                            font.pixelSize: 44
                            font.weight: Font.Bold
                            font.family: Theme.fontMono
                            color: Theme.statusWarn
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            Text {
                                text: "ACTIVE DAY STREAK"
                                font.pixelSize: 12; font.weight: Font.Bold; font.family: Theme.fontMono
                                color: Theme.textPrimary
                            }
                            Text {
                                Layout.fillWidth: true
                                text: achievementsViewModel.rankTitle
                                font.pixelSize: 12; font.family: Theme.fontSans
                                color: Theme.textSecondary
                                elide: Text.ElideRight
                            }
                            Text {
                                text: "Best streak: " + achievementsViewModel.maxStreakDays + " days"
                                font.pixelSize: 11; font.family: Theme.fontMono
                                color: Theme.textMuted
                            }
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                    Text {
                        Layout.fillWidth: true
                        text: "Daily consistency reinforces healthy spinal posture habits and keeps digital fatigue low."
                        font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary
                        wrapMode: Text.WordWrap
                    }

                    GlassButton {
                        Layout.fillWidth: true
                        text: "Back to Dashboard"
                        iconName: "arrow-left"
                        onClicked: appViewModel.navigate("dashboard")
                    }
                }
            }

            // -----------------------------------------------------------------
            // Right Showcase: Dynamic Badge Catalog Grid (Zero Overlap)
            // -----------------------------------------------------------------
            GlassCard {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignTop
                implicitHeight: galleryCol.implicitHeight + 40
                padding: 20

                ColumnLayout {
                    id: galleryCol
                    width: parent.width
                    spacing: 16

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "ACHIEVEMENT CATALOG"
                            font.pixelSize: 12; font.weight: Font.Bold; font.letterSpacing: 0.8; font.family: Theme.fontMono
                            color: Theme.textPrimary
                            Layout.fillWidth: true
                        }
                        Text {
                            text: achievementsViewModel.unlockedAchievements.length + " unlocked"
                            font.pixelSize: 11; font.weight: Font.Bold; font.family: Theme.fontMono
                            color: Theme.statusGood
                        }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: parent.width >= 540 ? 2 : 1
                        columnSpacing: 14
                        rowSpacing: 14

                        Repeater {
                            model: achievementsViewModel.badgeCatalog
                            delegate: Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: badgeRow.implicitHeight + 28
                                radius: 12
                                color: Theme.trackBg
                                border.color: modelData.unlocked ? modelData.accent : Theme.hairlineBorder
                                border.width: 1
                                opacity: modelData.unlocked ? 1.0 : 0.82

                                RowLayout {
                                    id: badgeRow
                                    anchors.fill: parent
                                    anchors.margins: 14
                                    spacing: 14

                                    Rectangle {
                                        Layout.preferredWidth: 44
                                        Layout.preferredHeight: 44
                                        Layout.alignment: Qt.AlignTop
                                        radius: 12
                                        color: modelData.unlocked ? Qt.rgba(56/255, 189/255, 248/255, 0.14) : Theme.surfaceGlass
                                        border.color: modelData.unlocked ? modelData.accent : Theme.hairlineBorder
                                        border.width: 1

                                        LucideIcon {
                                            anchors.centerIn: parent
                                            name: modelData.iconName
                                            size: 20
                                            color: modelData.unlocked ? modelData.accent : Theme.textMuted
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 4

                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.title
                                            font.weight: Font.DemiBold
                                            font.pixelSize: 14
                                            font.family: Theme.fontDisplay
                                            color: Theme.textPrimary
                                            elide: Text.ElideRight
                                        }

                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.description
                                            font.pixelSize: 11
                                            font.family: Theme.fontSans
                                            color: Theme.textSecondary
                                            wrapMode: Text.WordWrap
                                        }

                                        Text {
                                            text: modelData.statusText
                                            font.weight: Font.Bold
                                            font.pixelSize: 10
                                            font.family: Theme.fontMono
                                            color: modelData.unlocked ? Theme.statusGood : Theme.statusWarn
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
