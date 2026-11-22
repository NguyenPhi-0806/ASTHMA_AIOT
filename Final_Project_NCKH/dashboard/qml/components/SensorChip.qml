import QtQuick 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: chip
    property var theme
    property string label: ""
    property bool active: false

    radius: 14
    implicitHeight: 28
    implicitWidth: row.implicitWidth + 20
    color: active ? (theme ? theme.greenSoft : "#12352c")
                  : (theme ? theme.surface2 : "#273449")
    border.width: 1
    border.color: active ? (theme ? theme.green : "#10b981")
                         : (theme ? theme.border : "#334155")

    RowLayout {
        id: row
        anchors.centerIn: parent
        spacing: 6

        Rectangle {
            width: 8
            height: 8
            radius: 4
            color: chip.active ? (chip.theme ? chip.theme.green : "#10b981")
                               : (chip.theme ? chip.theme.text2 : "#94a3b8")
        }

        Text {
            text: chip.label
            color: chip.theme ? chip.theme.text : "#f8fafc"
            font.pixelSize: 12
            font.bold: chip.active
        }

        Text {
            text: chip.active ? "ON" : "OFF"
            color: chip.active ? (chip.theme ? chip.theme.green : "#10b981")
                               : (chip.theme ? chip.theme.text2 : "#94a3b8")
            font.pixelSize: 10
            font.bold: true
        }
    }
}
