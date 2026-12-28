// Stage 1 window: engine, Play and a short list. Stage 2 replaces it with the full select screen.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ApplicationWindow {
    id: root
    required property var backend
    readonly property color accent: "#ffb400"
    visible: true
    width: 960; height: 680
    minimumWidth: 720; minimumHeight: 480
    title: "Ikemen Roster"
    color: "#101116"
    font.pixelSize: 16

    component Action: Button {
        id: control
        property bool primary: false
        font.pixelSize: 16
        font.bold: primary
        padding: 12; leftPadding: 20; rightPadding: 20
        opacity: enabled ? 1 : 0.4
        contentItem: Text {
            text: control.text; font: control.font
            color: control.primary ? "#101116" : "#f4f4f6"
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 4
            color: control.primary ? root.accent : control.hovered ? "#353844" : "#262832"
            border.width: control.visualFocus ? 3 : 0
            border.color: "white"
        }
    }

    component Bar: Rectangle {
        property real value: 0
        implicitHeight: 6; radius: 3; color: "#353844"
        Rectangle { width: parent.width * parent.value; height: parent.height; radius: 3; color: root.accent }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 28
        spacing: 18

        RowLayout {
            spacing: 16
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text {
                    text: "IKEMEN GO" + (root.backend.engineInfo.version ? "  " + root.backend.engineInfo.version : "")
                    color: "white"; font.pixelSize: 34; font.weight: Font.Black; font.italic: true
                }
                Text {
                    Layout.fillWidth: true
                    text: root.backend.engineInfo.text
                          || (root.backend.engineInfo.installed ? "Installed in " + root.backend.engineInfo.folder
                                                                : "Not installed yet. It will go in " + root.backend.engineInfo.folder)
                    color: root.backend.engineInfo.error ? "#ff9d8a" : "#c9cbd6"
                    font.pixelSize: 16; wrapMode: Text.Wrap; textFormat: Text.PlainText
                }
                Bar {
                    Layout.fillWidth: true
                    visible: root.backend.engineInfo.busy; value: root.backend.engineInfo.progress
                }
            }
            Action {
                visible: !root.backend.engineInfo.installed
                enabled: !root.backend.engineInfo.busy
                primary: true; text: "Install engine"
                onClicked: root.backend.installEngine()
            }
            Action {
                visible: root.backend.engineInfo.installed
                primary: true; text: "Play"
                onClicked: root.backend.play()
            }
        }

        ListView {
            Layout.fillWidth: true; Layout.fillHeight: true
            clip: true; spacing: 10
            model: root.backend.characters
            delegate: Rectangle {
                id: row
                required property var modelData
                width: ListView.view.width
                height: content.implicitHeight + 28
                radius: 6; color: "#1a1c24"
                Rectangle { width: 5; height: parent.height; color: row.modelData.installed ? root.accent : "#353844" }
                RowLayout {
                    id: content
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 22; rightMargin: 14 }
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3
                        Text { Layout.fillWidth: true; text: row.modelData.name; color: "white"; font.pixelSize: 20; font.bold: true; textFormat: Text.PlainText }
                        Text {
                            text: "by " + row.modelData.creator + "  |  " + row.modelData.game + "  |  " + row.modelData.size
                            color: "#c9cbd6"; font.pixelSize: 16; textFormat: Text.PlainText
                        }
                        Text {
                            Layout.fillWidth: true
                            visible: text !== ""; text: row.modelData.text
                            color: row.modelData.error ? "#ff9d8a" : root.accent
                            font.pixelSize: 16; wrapMode: Text.Wrap; textFormat: Text.PlainText
                        }
                        Bar { Layout.fillWidth: true; visible: row.modelData.busy; value: row.modelData.progress }
                    }
                    Action { visible: row.modelData.error; text: "Open page"; onClicked: root.backend.openPage(row.modelData.key) }
                    Action { visible: row.modelData.busy; text: "Cancel"; onClicked: root.backend.cancel(row.modelData.key) }
                    Action {
                        visible: !row.modelData.busy && row.modelData.installed
                        text: "Remove"; onClicked: root.backend.remove(row.modelData.key)
                    }
                    Action {
                        visible: !row.modelData.busy && !row.modelData.installed
                        enabled: root.backend.engineInfo.installed
                        text: row.modelData.error ? "Retry" : "Install"
                        onClicked: root.backend.install(row.modelData.key)
                    }
                }
            }
        }
    }
}
