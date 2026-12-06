import QtQuick
import ".."

Rectangle {
    id: root

    signal clicked()
    property string text: "Tab"
    property string iconName: "sparkles"
    property bool active: false
    property bool collapsed: false
    property string badgeText: ""

    implicitWidth: collapsed ? 42 : 188
    implicitHeight: 40
    radius: 10

    color: {
        if (active) return Theme.accentPrimaryTint;
        if (mouseArea.containsMouse) return Theme.surfaceHover;
        return "transparent";
    }
    border.color: active ? Qt.rgba(56/255, 189/255, 248/255, 0.28) : "transparent"
    border.width: 1

    scale: mouseArea.pressed ? 0.98 : 1.0
    Behavior on scale {
        SpringAnimation { spring: 4.0; damping: 0.50; epsilon: 0.005 }
    }
    Behavior on color { ColorAnimation { duration: 150 } }
    Behavior on border.color { ColorAnimation { duration: 150 } }

    // Active left accent bar
    Rectangle {
        visible: root.active && !root.collapsed
        anchors.left: parent.left
        anchors.leftMargin: 4
        anchors.verticalCenter: parent.verticalCenter
        width: 3
        height: 18
        radius: 1.5
        color: Theme.accentPrimary
    }

    Row {
        id: pillRow
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        anchors.leftMargin: root.collapsed ? 12 : 14
        anchors.right: parent.right
        anchors.rightMargin: 10
        spacing: 11

        LucideIcon {
            name: root.iconName
            size: 18
            strokeWidth: 1.75
            color: root.active ? Theme.accentPrimary : (mouseArea.containsMouse ? Theme.textPrimary : Theme.textSecondary)
            anchors.verticalCenter: parent.verticalCenter
        }

        Text {
            visible: !root.collapsed
            text: root.text
            font.pixelSize: 13
            font.family: Theme.fontSans
            font.weight: root.active ? Font.DemiBold : Font.Medium
            color: root.active ? Theme.textPrimary : (mouseArea.containsMouse ? Theme.textPrimary : Theme.textSecondary)
            anchors.verticalCenter: parent.verticalCenter
            elide: Text.ElideRight
            width: Math.max(0, pillRow.width - 36)
        }
    }

    MouseArea {
        id: mouseArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
