import QtQuick
import ".."

Rectangle {
    id: root
    property bool active: true
    radius: 8
    color: Theme.trackBg
    clip: true

    Rectangle {
        id: shimmer
        width: parent.width * 0.55
        height: parent.height
        opacity: root.active ? 1.0 : 0.0
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: "transparent" }
            GradientStop { position: 0.5; color: Theme.hairlineStrong }
            GradientStop { position: 1.0; color: "transparent" }
        }

        SequentialAnimation on x {
            loops: Animation.Infinite
            running: root.active && !appViewModel.reduceMotion
            NumberAnimation { from: -shimmer.width; to: root.width + shimmer.width; duration: 1300; easing.type: Easing.InOutSine }
        }
    }
}
