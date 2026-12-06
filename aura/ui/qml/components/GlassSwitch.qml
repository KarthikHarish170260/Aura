import QtQuick
import ".."

Item {
    id: root

    property bool checked: false
    signal toggled(bool checked)

    implicitWidth: 44
    implicitHeight: 24

    Rectangle {
        anchors.fill: parent
        radius: 12
        color: root.checked ? Theme.accentPrimary : Theme.trackBg
        border.color: root.checked ? Qt.rgba(56/255, 189/255, 248/255, 0.55) : Theme.hairlineStrong
        border.width: 1

        Behavior on color { ColorAnimation { duration: 140 } }

        Rectangle {
            width: 18
            height: 18
            radius: 9
            y: 3
            x: root.checked ? parent.width - width - 3 : 3
            color: root.checked ? "#07080B" : Theme.textSecondary

            Behavior on x {
                SpringAnimation { spring: 4.5; damping: 0.45; epsilon: 0.2 }
            }
        }
    }

    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: root.toggled(!root.checked)
    }
}
