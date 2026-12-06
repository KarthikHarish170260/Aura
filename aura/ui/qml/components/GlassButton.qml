import QtQuick
import ".."

Rectangle {
    id: root

    signal clicked()
    property string text: "Action"
    property string iconName: ""
    property color accentColor: Theme.accentPrimary
    property bool isPrimary: false
    property bool isGhost: false
    property bool compact: false
    property bool disabled: false

    implicitWidth: contentRow.implicitWidth + (compact ? 22 : 28)
    implicitHeight: compact ? 32 : 38
    radius: Theme.radiusControl

    opacity: disabled ? 0.5 : 1.0

    color: {
        if (isPrimary) {
            return mouseArea.containsMouse && !disabled ? Qt.lighter(accentColor, 1.08) : accentColor;
        }
        if (isGhost) {
            return mouseArea.containsMouse && !disabled ? Theme.surfaceHover : "transparent";
        }
        return mouseArea.containsMouse && !disabled ? Theme.surfaceHover : Theme.surfaceSolid;
    }

    border.color: {
        if (isPrimary) return Qt.rgba(1, 1, 1, 0.16);
        if (isGhost) return mouseArea.containsMouse ? Theme.hairlineBorder : "transparent";
        return mouseArea.containsMouse && !disabled ? Theme.hairlineStrong : Theme.hairlineBorder;
    }
    border.width: 1

    scale: (mouseArea.pressed && !disabled) ? 0.98 : 1.0
    Behavior on scale {
        SpringAnimation { spring: 4.0; damping: 0.50; epsilon: 0.005 }
    }

    Row {
        id: contentRow
        anchors.centerIn: parent
        spacing: 8

        LucideIcon {
            visible: root.iconName !== ""
            name: root.iconName
            size: root.compact ? 15 : 17
            strokeWidth: 1.75
            color: root.isPrimary ? "#07080B" : (mouseArea.containsMouse ? root.accentColor : Theme.textSecondary)
            anchors.verticalCenter: parent.verticalCenter
        }

        Text {
            visible: root.text !== ""
            text: root.text
            font.pixelSize: root.compact ? 12 : 13
            font.weight: root.isPrimary ? Font.DemiBold : Font.Medium
            font.family: Theme.fontSans
            color: root.isPrimary ? "#07080B" : Theme.textPrimary
            anchors.verticalCenter: parent.verticalCenter
            elide: Text.ElideRight
        }
    }

    MouseArea {
        id: mouseArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: root.disabled ? Qt.ArrowCursor : Qt.PointingHandCursor
        onClicked: if (!root.disabled) root.clicked()
    }
}
