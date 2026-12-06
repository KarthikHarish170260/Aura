import QtQuick
import ".."

Rectangle {
    id: root

    property alias contentChildren: container.data
    property color cardBorderColor: Theme.hairlineBorder
    property bool hoverLift: false
    property int padding: 20

    default property alias contents: container.data

    radius: Theme.radiusPanel
    color: hovered && hoverLift ? Theme.surfaceHover : Theme.surfaceGlass
    border.color: cardBorderColor
    border.width: 1
    clip: true

    property bool hovered: false

    // Subtle tactile lift transform
    transform: Translate {
        y: (root.hoverLift && root.hovered) ? -2 : 0
        Behavior on y {
            SpringAnimation { spring: 3.8; damping: 0.48; epsilon: 0.01 }
        }
    }

    Behavior on border.color { ColorAnimation { duration: 120 } }

    // 1px Specular top-edge hairline reflection
    Rectangle {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: 16
        anchors.rightMargin: 16
        height: 1
        color: Theme.specularHighlight
        z: 1
    }

    Item {
        id: container
        anchors.fill: parent
        anchors.margins: root.padding
    }
}
