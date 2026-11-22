import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

ApplicationWindow {
    id: root
    visible: true
    width: 900
    height: 600
    title: "Asthma AIoT Dashboard"
    // Local props, Python day qua win.setProperty (khong dung context property:
    // tranh race null luc binding ban dau tren PySide6).
    property var session: ({label: "-", conf: 0, hr: null, hr_stale: false, spo2: null, spo2_stale: false, temp: null, temp_stale: false, pm25: null, pm25_stale: false, gps: "", gps_stale: false, sub: "", ts: ""})
    property var events: []
    property var alerts: []
    property var status: ({broker: "OFFLINE", events: 0, drops: 0, mask: 0})
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8

        Label {
            text: "Asthma AIoT — mau am thanh goi y, KHONG phai chan doan"
            font.bold: true
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            GroupBox {
                title: "Phien do gan nhat"
                Layout.fillWidth: true
                ColumnLayout {
                    Label { text: "Nhan: " + session.label; font.pointSize: 20; font.bold: true }
                    Label { text: "Do tin cay: " + session.conf + "%" }
                    Label { text: "Luc: " + session.ts; visible: session.ts !== "" }
                    Label { text: session.sub; color: "darkorange"; visible: session.sub !== "" }
                    Label {
                        text: (session.hr !== null && session.hr !== undefined)
                              ? ("Nhip tim: " + session.hr + " bpm" + (session.hr_stale ? " (cu)" : ""))
                              : "Nhip tim: --"
                        color: session.hr_stale ? "gray" : "black"
                    }
                    Label {
                        text: (session.spo2 !== null && session.spo2 !== undefined)
                              ? ("SpO2: " + session.spo2 + "%" + (session.spo2_stale ? " (cu)" : ""))
                              : "SpO2: --"
                        color: session.spo2_stale ? "gray" : "black"
                    }
                    Label {
                        text: (session.temp !== null && session.temp !== undefined)
                              ? ("Nhiet do: " + session.temp + " C" + (session.temp_stale ? " (cu)" : ""))
                              : "Nhiet do: -- (khong cam bien)"
                        color: session.temp_stale ? "gray" : "black"
                    }
                    Label {
                        text: session.gps !== ""
                              ? ("GPS: " + session.gps + (session.gps_stale ? " (cu)" : ""))
                              : "GPS: --"
                        color: session.gps_stale ? "gray" : "black"
                        visible: session.gps !== ""
                    }
                }
            }

            GroupBox {
                title: "Trang thai"
                Layout.preferredWidth: 260
                ColumnLayout {
                    Label { text: "Broker: " + status.broker }
                    Label { text: "Events: " + status.events }
                    Label { text: "Drops: " + status.drops }
                    Label { text: "Mask: " + status.mask }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 8

            GroupBox {
                title: "Su kien"
                Layout.fillWidth: true
                Layout.fillHeight: true
                ListView {
                    anchors.fill: parent
                    model: events
                    delegate: Label {
                        text: "#" + modelData.seq + " " + modelData.label + " " + modelData.conf + "%"
                        color: (modelData.label === "UNCERTAIN" || modelData.label === "BAD_AUDIO") ? "gray" : "black"
                    }
                }
            }

            GroupBox {
                title: "Canh bao"
                Layout.fillWidth: true
                Layout.fillHeight: true
                ListView {
                    anchors.fill: parent
                    model: alerts
                    delegate: Label {
                        text: "[" + modelData.level + "] #" + modelData.seq + " " + modelData.label + " " + modelData.conf + "%"
                        color: modelData.level === "high" ? "red" : "darkorange"
                    }
                }
            }
        }
    }
}
