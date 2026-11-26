import QtQuick 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: tile
    property var theme
    property string title: ""
    property string valueText: "--"
    property string unit: ""
    property string note: ""
    property bool stale: false
    property color accent: "#3b82f6"
    property var points: []
    property bool showSparkline: true

    radius: 10
    color: theme ? theme.surface : "#1e293b"
    border.width: 1
    border.color: theme ? theme.border : "#334155"
    implicitHeight: showSparkline ? 124 : 90

    Rectangle {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: 3
        radius: 10
        color: tile.accent
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        anchors.topMargin: 14
        spacing: 4

        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Text {
                text: tile.title
                color: tile.theme ? tile.theme.text2 : "#94a3b8"
                font.pixelSize: 12
                font.bold: true
                elide: Text.ElideRight
                Layout.fillWidth: true
            }

            Rectangle {
                visible: tile.stale
                radius: 4
                color: tile.theme ? tile.theme.amberSoft : "#3a2a12"
                border.color: tile.theme ? tile.theme.amber : "#f59e0b"
                border.width: 1
                implicitWidth: staleLbl.implicitWidth + 8
                implicitHeight: 16

                Text {
                    id: staleLbl
                    anchors.centerIn: parent
                    text: "cũ"
                    color: tile.theme ? tile.theme.amber : "#f59e0b"
                    font.pixelSize: 10
                    font.bold: true
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 4

            Text {
                text: tile.valueText
                color: tile.stale ? (tile.theme ? tile.theme.text2 : "#94a3b8")
                                  : (tile.theme ? tile.theme.text : "#f8fafc")
                font.pixelSize: 22
                font.bold: true
            }

            Text {
                visible: tile.unit !== ""
                text: tile.unit
                color: tile.theme ? tile.theme.text2 : "#94a3b8"
                font.pixelSize: 12
                Layout.alignment: Qt.AlignBaseline
            }

            Item { Layout.fillWidth: true }
        }

        Sparkline {
            visible: tile.showSparkline
            Layout.fillWidth: true
            Layout.preferredHeight: 34
            points: tile.points
            lineColor: tile.accent
            emptyColor: tile.theme ? tile.theme.text2 : "#64748b"
        }

        Text {
            visible: tile.note !== ""
            text: tile.note
            color: tile.theme ? tile.theme.text2 : "#94a3b8"
            font.pixelSize: 11
            elide: Text.ElideRight
            Layout.fillWidth: true
        }
    }
}
