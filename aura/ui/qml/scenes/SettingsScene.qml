import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../components"
import ".."

Item {
    id: root

    property bool confirmPurge: false

    ScrollView {
        anchors.fill: parent
        contentWidth: availableWidth
        clip: true

        ColumnLayout {
            width: Math.min(760, root.width)
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 16

            // Header Feedback Banner
            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        text: "System Preferences"
                        font.pixelSize: 20
                        font.weight: Font.Bold
                        font.letterSpacing: -0.4
                        font.family: Theme.fontDisplay
                        color: Theme.textPrimary
                    }
                    Text {
                        text: appViewModel.settingsFeedback !== "" ? appViewModel.settingsFeedback : "Configure theme tokens, posture thresholds, schedules, voice audio, and local privacy."
                        font.pixelSize: 12
                        font.family: Theme.fontSans
                        color: appViewModel.settingsFeedback !== "" ? Theme.statusGood : Theme.textSecondary
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }

                GlassButton {
                    compact: true
                    iconName: "rotate-ccw"
                    text: "Reset Defaults"
                    onClicked: appViewModel.resetSettingsDefaults()
                }
            }

            // 1. Appearance & Display
            GlassCard {
                Layout.fillWidth: true
                implicitHeight: secApp.implicitHeight + 36
                padding: 18

                ColumnLayout {
                    id: secApp
                    width: parent.width
                    spacing: 12

                    Text { text: "APPEARANCE & MOTION"; font.pixelSize: 11; font.weight: Font.Bold; font.letterSpacing: 0.8; font.family: Theme.fontMono; color: Theme.accentPrimary }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12
                        Text { text: "Color Theme"; font.pixelSize: 13; font.family: Theme.fontSans; color: Theme.textPrimary; Layout.fillWidth: true }
                        GlassButton { compact: true; iconName: "moon"; text: "Obsidian Dark"; isPrimary: Theme.isDark; onClicked: appViewModel.setTheme("dark") }
                        GlassButton { compact: true; iconName: "sun"; text: "Porcelain Light"; isPrimary: !Theme.isDark; onClicked: appViewModel.setTheme("light") }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Reduce Motion (Disable orb breathing & transitions)"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                        GlassSwitch { checked: appViewModel.reduceMotion; onToggled: function(c) { appViewModel.toggleReduceMotion(c) } }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Low-Graphics Accessible 2D Mode"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                        GlassSwitch { checked: appViewModel.lowGraphicsMode; onToggled: function(c) { appViewModel.toggleLowGraphics(c) } }
                    }
                }
            }

            // 2. Posture & Vision Sensitivity
            GlassCard {
                Layout.fillWidth: true
                implicitHeight: secPosture.implicitHeight + 36
                padding: 18

                ColumnLayout {
                    id: secPosture
                    width: parent.width
                    spacing: 12

                    Text { text: "POSTURE DETECTION & SCHEDULE"; font.pixelSize: 11; font.weight: Font.Bold; font.letterSpacing: 0.8; font.family: Theme.fontMono; color: Theme.accentPrimary }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Text { text: "Deviation Sensitivity"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true }
                        Repeater {
                            model: ["high", "medium", "low"]
                            delegate: GlassButton {
                                compact: true
                                text: modelData.charAt(0).toUpperCase() + modelData.slice(1)
                                isPrimary: appViewModel.postureSensitivity === modelData
                                onClicked: appViewModel.setPostureSensitivity(modelData)
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Text { text: "Background Sampling Interval (sec)"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true }
                        GlassButton { compact: true; iconName: "minus"; text: ""; onClicked: appViewModel.setPostureInterval(appViewModel.postureInterval - 0.5) }
                        Text { text: appViewModel.postureInterval.toFixed(1) + "s"; font.pixelSize: 12; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.textPrimary; Layout.preferredWidth: 42; horizontalAlignment: Text.AlignHCenter }
                        GlassButton { compact: true; iconName: "plus"; text: ""; onClicked: appViewModel.setPostureInterval(appViewModel.postureInterval + 0.5) }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Text { text: "Daily Hydration Target (glasses)"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true }
                        GlassButton { compact: true; iconName: "minus"; text: ""; onClicked: appViewModel.setHydrationGoal(appViewModel.hydrationGoal - 1) }
                        Text { text: appViewModel.hydrationGoal.toString(); font.pixelSize: 12; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.textPrimary; Layout.preferredWidth: 32; horizontalAlignment: Text.AlignHCenter }
                        GlassButton { compact: true; iconName: "plus"; text: ""; onClicked: appViewModel.setHydrationGoal(appViewModel.hydrationGoal + 1) }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Text { text: "20-20-20 Eye Break Interval (min)"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true }
                        GlassButton { compact: true; iconName: "minus"; text: ""; onClicked: appViewModel.setBreakShortInterval(appViewModel.breakShortInterval - 5) }
                        Text { text: appViewModel.breakShortInterval + "m"; font.pixelSize: 12; font.weight: Font.Bold; font.family: Theme.fontMono; color: Theme.textPrimary; Layout.preferredWidth: 38; horizontalAlignment: Text.AlignHCenter }
                        GlassButton { compact: true; iconName: "plus"; text: ""; onClicked: appViewModel.setBreakShortInterval(appViewModel.breakShortInterval + 5) }
                    }
                }
            }

            // 3. Background Tray & Context Do-Not-Disturb
            GlassCard {
                Layout.fillWidth: true
                implicitHeight: secTray.implicitHeight + 36
                padding: 18

                ColumnLayout {
                    id: secTray
                    width: parent.width
                    spacing: 12

                    Text { text: "BACKGROUND MODE & CONTEXT DND"; font.pixelSize: 11; font.weight: Font.Bold; font.letterSpacing: 0.8; font.family: Theme.fontMono; color: Theme.statusGood }

                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Minimize to System Tray on Window Close"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                        GlassSwitch { checked: appViewModel.closeToTray; onToggled: function(c) { appViewModel.setCloseToTray(c) } }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Defer Break Popups During Meetings (Zoom / Teams / Meet)"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                        GlassSwitch { checked: appViewModel.dndMeetings; onToggled: function(c) { appViewModel.setDndMeetings(c) } }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Launch Aura Automatically on Windows Login"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                        GlassSwitch { checked: appViewModel.startWithWindows; onToggled: function(c) { appViewModel.setStartWithWindows(c) } }
                    }

                    Flow {
                        Layout.fillWidth: true
                        spacing: 10
                        GlassButton { compact: true; iconName: "bell-off"; text: "Run in Background Tray"; isPrimary: true; accentColor: Theme.statusGood; onClicked: appViewModel.minimizeToTray() }
                        GlassButton { compact: true; iconName: "pin"; text: "Open Compact Mini HUD"; onClicked: appViewModel.toggleMiniMode(true) }
                    }
                }
            }

            // 4. Voice & Alert Diagnostics
            GlassCard {
                Layout.fillWidth: true
                implicitHeight: secVoice.implicitHeight + 36
                padding: 18

                ColumnLayout {
                    id: secVoice
                    width: parent.width
                    spacing: 12

                    Text { text: "VOICE ASSISTANT & ALERT DIAGNOSTICS"; font.pixelSize: 11; font.weight: Font.Bold; font.letterSpacing: 0.8; font.family: Theme.fontMono; color: Theme.accentSecondary }

                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Voice Assistant Active"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true }
                        GlassSwitch { checked: appViewModel.voiceEnabled; onToggled: function(c) { appViewModel.setVoiceEnabled(c) } }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Direct Hands-Free Listening (No Wake Word)"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true }
                        GlassSwitch { checked: appViewModel.alwaysListen; onToggled: function(c) { appViewModel.setAlwaysListen(c) } }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Text { text: "Speech Recognition Engine (100% Offline)"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary }
                        Flow {
                            Layout.fillWidth: true
                            spacing: 8
                            GlassButton {
                                compact: true
                                iconName: "sparkles"
                                text: "Whisper Neural (High Accuracy)"
                                isPrimary: appViewModel.asrEngine === "whisper"
                                accentColor: Theme.accentPrimary
                                onClicked: appViewModel.setAsrEngine("whisper")
                            }
                            GlassButton {
                                compact: true
                                text: "Vosk Lightweight"
                                isPrimary: appViewModel.asrEngine === "vosk"
                                accentColor: Theme.accentSecondary
                                onClicked: appViewModel.setAsrEngine("vosk")
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Spoken Voice Responses (TTS Audio)"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true }
                        GlassSwitch { checked: appViewModel.ttsEnabled; onToggled: function(c) { appViewModel.setTtsEnabled(c) } }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Text { text: "Assistant Voice Persona (Windows OneCore)"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary }
                        Flow {
                            Layout.fillWidth: true
                            spacing: 8
                            Repeater {
                                model: ["Susan", "Zira", "Hazel", "Mark", "George"]
                                delegate: GlassButton {
                                    compact: true
                                    text: modelData
                                    isPrimary: appViewModel.voiceName === modelData
                                    accentColor: Theme.accentSecondary
                                    onClicked: appViewModel.setVoiceName(modelData)
                                }
                            }
                            GlassButton {
                                compact: true
                                isGhost: true
                                iconName: "mic"
                                text: "Preview"
                                onClicked: appViewModel.previewVoice()
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "Local Ollama LLM Coach (" + appViewModel.llmEndpoint + ")"; font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; Layout.fillWidth: true; elide: Text.ElideRight }
                        GlassSwitch { checked: appViewModel.llmEnabled; onToggled: function(c) { appViewModel.setLlmEnabled(c) } }
                    }

                    Flow {
                        Layout.fillWidth: true
                        spacing: 10
                        GlassButton { compact: true; iconName: "alert-triangle"; text: "Test Posture Popup"; accentColor: Theme.statusWarn; onClicked: appViewModel.testAlert("posture") }
                        GlassButton { compact: true; iconName: "droplets"; text: "Test Hydration Alert"; accentColor: Theme.accentPrimary; onClicked: appViewModel.testAlert("hydration") }
                        GlassButton { compact: true; iconName: "eye"; text: "Test Eye Break"; accentColor: Theme.accentSecondary; onClicked: appViewModel.testAlert("break") }
                    }

                    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairlineBorder }

                    Text {
                        text: "VOICE COMMAND QUICK REFERENCE"
                        font.pixelSize: 10; font.weight: Font.Bold; font.letterSpacing: 0.7; font.family: Theme.fontMono
                        color: Theme.textMuted
                    }

                    Text {
                        Layout.fillWidth: true
                        text: "Try saying: \"Aura, check my posture\" • \"Start 25 minute focus\" • \"Log water\" • \"Take an eye break\" • \"Neck load\" • \"How are my eyes\" • \"Ask coach how to sit\" • \"Dark mode\""
                        font.pixelSize: 11; font.family: Theme.fontSans; color: Theme.textSecondary; wrapMode: Text.WordWrap
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        visible: orbViewModel.recentVoiceLog.length > 0
                        spacing: 4

                        Text {
                            text: "RECENT RECOGNIZED SPEECH"
                            font.pixelSize: 9; font.weight: Font.Bold; font.letterSpacing: 0.6; font.family: Theme.fontMono
                            color: Theme.accentSecondary
                        }

                        Repeater {
                            model: orbViewModel.recentVoiceLog
                            delegate: RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Text { text: "\"" + modelData.text + "\""; Layout.fillWidth: true; font.pixelSize: 11; font.family: Theme.fontSans; color: Theme.textPrimary; elide: Text.ElideRight }
                                Text { text: modelData.action; font.pixelSize: 10; font.family: Theme.fontMono; color: Theme.accentPrimary }
                            }
                        }
                    }
                }
            }

            // 5. Privacy & Local Data Purge
            GlassCard {
                Layout.fillWidth: true
                implicitHeight: secPrivacy.implicitHeight + 36
                padding: 18

                ColumnLayout {
                    id: secPrivacy
                    width: parent.width
                    spacing: 12

                    Text { text: "PRIVACY & LOCAL DATA STORAGE"; font.pixelSize: 11; font.weight: Font.Bold; font.letterSpacing: 0.8; font.family: Theme.fontMono; color: Theme.statusError }

                    Text {
                        Layout.fillWidth: true
                        text: "Aura processes all camera and voice streams locally in transient memory. Zero video or telemetry leaves your computer."
                        font.pixelSize: 12; font.family: Theme.fontSans; color: Theme.textSecondary; wrapMode: Text.WordWrap
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        GlassButton {
                            compact: true
                            iconName: "trash-2"
                            text: root.confirmPurge ? "Confirm Delete All Telemetry" : "Delete Local Telemetry"
                            accentColor: Theme.statusError
                            isPrimary: root.confirmPurge
                            onClicked: {
                                if (!root.confirmPurge) {
                                    root.confirmPurge = true;
                                } else {
                                    analyticsViewModel.purgeAllData();
                                    appViewModel.refreshScore();
                                    root.confirmPurge = false;
                                }
                            }
                        }

                        GlassButton {
                            compact: true
                            isGhost: true
                            visible: root.confirmPurge
                            text: "Cancel"
                            onClicked: root.confirmPurge = false
                        }
                    }
                }
            }
        }
    }
}
