import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import "components"

ApplicationWindow {
    id: root
    visible: true
    width: 1140
    height: 700
    minimumWidth: 920
    minimumHeight: 600
    title: "Asthma AIoT — Realtime Monitor"
    color: theme.page

    Theme {
        id: theme
        dark: true
    }

    // Root properties duoc Python day qua win.setProperty (tranh null-binding race tren PySide6).
    property var session: ({
        label: "-", conf: 0,
        hr: null, hr_stale: false,
        spo2: null, spo2_stale: false,
        temp: null, temp_stale: false,
        pm25: null, pm25_stale: false,
        gps: "", gps_stale: false,
        sub: "", ts: ""
    })
    property var events: []
    property var alerts: []
    property var trends: ({
        wheeze_conf: [], hr: [], spo2: [],
        temp_c: [], hum_rh: [], pm25: []
    })
    property var envData: ({
        temp_c: null, temp_c_stale: false,
        hum_rh: null, hum_rh_stale: false,
        press_hpa: null, press_hpa_stale: false,
        pm25: null, pm25_stale: false, pm25_level: "none",
        tvoc_ppb: null, tvoc_ppb_stale: false,
        eco2_ppm: null, eco2_ppm_stale: false
    })
    property var sensorChips: []
    property var sessionReport: ({
        risk: "insufficient", risk_label: "Chua du du lieu",
        wheeze_burden_pct: 0.0, audio_quality_pct: 0.0,
        n_total: 0, n_valid: 0, n_normal: 0, n_cough: 0,
        n_suspected: 0, n_wheeze: 0, n_uncertain: 0, n_bad_audio: 0,
        hr_avg: null, hr_max: null, spo2_avg: null, spo2_min: null,
        env_note: "", advice: "", disclaimer: ""
    })
    property var status: ({
        broker: "OFFLINE", events: 0, drops: 0, mask: 0,
        uptime_ms: 0, pub_ok: 0, pub_pending: 0,
        qdrop: 0, ack_fail: 0, reprobes: 0, wifi: 0, mqtt: 0
    })
    property var demoCtrl: null
    property int pageIndex: 0

    readonly property var navItems: [
        { title: "Tong quan",        subtitle: "Giam sat thoi gian thuc & rui ro phien" },
        { title: "Su kien & Canh bao", subtitle: "Lich su suy luan am thanh & canh bao tuc thoi" },
        { title: "Moi truong & Phien", subtitle: "Cam bien moi truong EPA & tong hop 2 tang" },
        { title: "Gateway & Mang",   subtitle: "Trang thai ket noi, bo dem goi & valid_mask" }
    ]

    function fmtNum(v, digits) {
        if (v === null || v === undefined || isNaN(Number(v))) return "--";
        return digits > 0 ? Number(v).toFixed(digits) : String(Math.round(Number(v)));
    }

    function labelAccent(lbl) {
        if (lbl === "WHEEZE_ALERT") return theme.red;
        if (lbl === "SUSPECTED_WHEEZE" || lbl === "ASTHMA_LIKE") return theme.amber;
        if (lbl === "NORMAL" || lbl === "BREATH") return theme.green;
        return theme.text2;
    }

    function riskAccent(r) {
        if (r === "high") return theme.red;
        if (r === "moderate") return theme.amber;
        if (r === "low") return theme.green;
        return theme.text2;
    }

    function riskSoft(r) {
        if (r === "high") return theme.redSoft;
        if (r === "moderate") return theme.amberSoft;
        if (r === "low") return theme.greenSoft;
        return theme.surface2;
    }

    function pm25Accent(lvl) {
        if (lvl === "high") return theme.red;
        if (lvl === "moderate") return theme.amber;
        if (lvl === "good") return theme.green;
        return theme.cyan;
    }

    function pm25Text(lvl) {
        if (lvl === "high") return "EPA: Rat cao (>=55)";
        if (lvl === "moderate") return "EPA: Trung binh (35-54)";
        if (lvl === "good") return "EPA: Tot (<35)";
        return "Chua co cam bien";
    }

    function fmtUptime(ms) {
        if (!ms || ms <= 0) return "0s";
        var s = Math.floor(ms / 1000);
        var h = Math.floor(s / 3600);
        var m = Math.floor((s % 3600) / 60);
        var sec = s % 60;
        if (h > 0) return h + "h " + m + "m " + sec + "s";
        if (m > 0) return m + "m " + sec + "s";
        return sec + "s";
    }

    function fmtMaskHex(mask) {
        var m = Number(mask || 0);
        var hex = m.toString(16).toUpperCase();
        return "0x" + (hex.length < 2 ? "0" + hex : hex) + " (" + m + ")";
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ======================== SIDEBAR ========================
        Rectangle {
            Layout.preferredWidth: 224
            Layout.fillHeight: true
            color: theme.sidebar
            border.width: 0

            Rectangle {
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                anchors.right: parent.right
                width: 1
                color: theme.border
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 10

                // Brand header
                ColumnLayout {
                    spacing: 2
                    Text {
                        text: "Asthma AIoT"
                        color: theme.text
                        font.pixelSize: 19
                        font.bold: true
                    }
                    Text {
                        text: "Qt6 / QML Edge Console"
                        color: theme.text2
                        font.pixelSize: 11
                    }
                }

                // Broker status badge
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 32
                    radius: 8
                    color: (status.broker === "CONNECTED" || status.broker === "DEMO")
                           ? theme.greenSoft : theme.amberSoft
                    border.width: 1
                    border.color: (status.broker === "CONNECTED" || status.broker === "DEMO")
                                  ? theme.green : theme.amber

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10
                        spacing: 6

                        Rectangle {
                            width: 8
                            height: 8
                            radius: 4
                            color: (status.broker === "CONNECTED" || status.broker === "DEMO")
                                   ? theme.green : theme.amber
                        }
                        Text {
                            text: "Broker: " + (status.broker || "OFFLINE")
                            color: theme.text
                            font.pixelSize: 12
                            font.bold: true
                            Layout.fillWidth: true
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: theme.border
                }

                // Navigation buttons
                Repeater {
                    model: root.navItems
                    delegate: Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 38
                        radius: 8
                        color: root.pageIndex === index ? theme.blueSoft : "transparent"
                        border.width: root.pageIndex === index ? 1 : 0
                        border.color: theme.blue

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 10
                            spacing: 8

                            Rectangle {
                                width: 4
                                height: 18
                                radius: 2
                                color: root.pageIndex === index ? theme.blue : "transparent"
                            }

                            Text {
                                text: modelData.title
                                color: root.pageIndex === index ? theme.text : theme.text2
                                font.pixelSize: 13
                                font.bold: root.pageIndex === index
                                Layout.fillWidth: true
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.pageIndex = index
                        }
                    }
                }

                Item { Layout.fillHeight: true }

                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: theme.border
                }

                // Simulator controls
                Text {
                    text: "Bo gia lap (khong can broker)"
                    color: theme.text2
                    font.pixelSize: 11
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6

                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 32
                        radius: 7
                        color: theme.blue
                        opacity: root.demoCtrl ? 1.0 : 0.4

                        Text {
                            anchors.centerIn: parent
                            text: "Gia lap +1"
                            color: "#ffffff"
                            font.pixelSize: 12
                            font.bold: true
                        }

                        MouseArea {
                            anchors.fill: parent
                            enabled: root.demoCtrl !== null && root.demoCtrl !== undefined
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.demoCtrl.stepDemo()
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 32
                        radius: 7
                        color: (root.demoCtrl && root.demoCtrl.autoRunning) ? theme.amber : theme.surface2
                        border.width: 1
                        border.color: (root.demoCtrl && root.demoCtrl.autoRunning) ? theme.amber : theme.border
                        opacity: root.demoCtrl ? 1.0 : 0.4

                        Text {
                            anchors.centerIn: parent
                            text: (root.demoCtrl && root.demoCtrl.autoRunning) ? "Dung Auto" : "Auto Demo"
                            color: (root.demoCtrl && root.demoCtrl.autoRunning) ? "#0f172a" : theme.text
                            font.pixelSize: 12
                            font.bold: true
                        }

                        MouseArea {
                            anchors.fill: parent
                            enabled: root.demoCtrl !== null && root.demoCtrl !== undefined
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.demoCtrl.toggleAutoDemo()
                        }
                    }
                }

                // Theme switcher
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 34
                    radius: 8
                    color: theme.surface2
                    border.width: 1
                    border.color: theme.border

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10
                        Text {
                            text: theme.dark ? "Che do: Toi (Dark)" : "Che do: Sang (Light)"
                            color: theme.text
                            font.pixelSize: 12
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Doi"
                            color: theme.blue
                            font.pixelSize: 12
                            font.bold: true
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: theme.dark = !theme.dark
                    }
                }
            }
        }

        // ======================== MAIN AREA ========================
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // TopBar
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 56
                color: theme.surface

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    height: 1
                    color: theme.border
                }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 18
                    anchors.rightMargin: 18
                    spacing: 12

                    ColumnLayout {
                        spacing: 1
                        Text {
                            text: root.navItems[root.pageIndex].title
                            color: theme.text
                            font.pixelSize: 16
                            font.bold: true
                        }
                        Text {
                            text: root.navItems[root.pageIndex].subtitle
                            color: theme.text2
                            font.pixelSize: 11
                        }
                    }

                    Item { Layout.fillWidth: true }

                    // Disclaimer pill
                    Rectangle {
                        radius: 6
                        color: theme.surface2
                        border.width: 1
                        border.color: theme.border
                        implicitWidth: discLbl.implicitWidth + 16
                        implicitHeight: 26

                        Text {
                            id: discLbl
                            anchors.centerIn: parent
                            text: "Goi y theo doi — KHONG phai chan doan y khoa"
                            color: theme.text2
                            font.pixelSize: 11
                        }
                    }

                    // Alert badge
                    Rectangle {
                        radius: 6
                        color: root.alerts.length > 0 ? theme.redSoft : theme.surface2
                        border.width: 1
                        border.color: root.alerts.length > 0 ? theme.red : theme.border
                        implicitWidth: alertPillLbl.implicitWidth + 16
                        implicitHeight: 26

                        Text {
                            id: alertPillLbl
                            anchors.centerIn: parent
                            text: "Canh bao: " + root.alerts.length
                            color: root.alerts.length > 0 ? theme.red : theme.text2
                            font.pixelSize: 11
                            font.bold: true
                        }
                    }
                }
            }

            // Content pages
            StackLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.margins: 16
                currentIndex: root.pageIndex

                // ==================== PAGE 0: TONG QUAN ====================
                ColumnLayout {
                    spacing: 12

                    // Top 4 sparkline metric tiles
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Wheeze / Event Conf"
                            valueText: String(root.session.conf || 0)
                            unit: "%"
                            accent: root.labelAccent(root.session.label)
                            points: root.trends.wheeze_conf || []
                            note: root.session.label || "-"
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Nhip tim (HR)"
                            valueText: root.fmtNum(root.session.hr, 0)
                            unit: "bpm"
                            stale: Boolean(root.session.hr_stale)
                            accent: theme.red
                            points: root.trends.hr || []
                            note: root.session.spo2 !== null && root.session.spo2 !== undefined
                                  ? ("SpO2: " + root.fmtNum(root.session.spo2, 1) + "%" + (root.session.spo2_stale ? " (cu)" : ""))
                                  : "SpO2: --"
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Bui min PM2.5"
                            valueText: root.fmtNum(root.envData.pm25, 0)
                            unit: "ug/m3"
                            stale: Boolean(root.envData.pm25_stale)
                            accent: root.pm25Accent(root.envData.pm25_level)
                            points: root.trends.pm25 || []
                            note: root.pm25Text(root.envData.pm25_level)
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Nhiet do / Do am"
                            valueText: root.fmtNum(root.envData.temp_c, 1)
                            unit: "C"
                            stale: Boolean(root.envData.temp_c_stale)
                            accent: theme.cyan
                            points: root.trends.temp_c || []
                            note: "Do am: " + root.fmtNum(root.envData.hum_rh, 0) + "%" + (root.envData.hum_rh_stale ? " (cu)" : "")
                        }
                    }

                    // Middle: Latest Session Hero + 2-Tier Live Session Risk Card
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 12

                        // Latest inference card
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            radius: 10
                            color: theme.surface
                            border.width: 1
                            border.color: theme.border

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 16
                                spacing: 10

                                RowLayout {
                                    Layout.fillWidth: true
                                    Text {
                                        text: "Phien do gan nhat"
                                        color: theme.text2
                                        font.pixelSize: 12
                                        font.bold: true
                                    }
                                    Item { Layout.fillWidth: true }
                                    Text {
                                        text: root.session.ts || ""
                                        color: theme.text2
                                        font.pixelSize: 11
                                    }
                                }

                                RowLayout {
                                    spacing: 10
                                    Text {
                                        text: root.session.label || "-"
                                        color: root.labelAccent(root.session.label)
                                        font.pixelSize: 26
                                        font.bold: true
                                    }
                                    Rectangle {
                                        visible: root.session.sub !== ""
                                        radius: 6
                                        color: theme.amberSoft
                                        border.width: 1
                                        border.color: theme.amber
                                        implicitWidth: subLbl.implicitWidth + 14
                                        implicitHeight: 24
                                        Text {
                                            id: subLbl
                                            anchors.centerIn: parent
                                            text: root.session.sub || ""
                                            color: theme.amber
                                            font.pixelSize: 11
                                            font.bold: true
                                        }
                                    }
                                }

                                // Confidence progress bar
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 4
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Text { text: "Do tin cay AI"; color: theme.text2; font.pixelSize: 12 }
                                        Item { Layout.fillWidth: true }
                                        Text { text: (root.session.conf || 0) + "%"; color: theme.text; font.pixelSize: 12; font.bold: true }
                                    }
                                    Rectangle {
                                        Layout.fillWidth: true
                                        height: 8
                                        radius: 4
                                        color: theme.surface2
                                        Rectangle {
                                            width: parent.width * Math.max(0, Math.min(100, Number(root.session.conf || 0))) / 100.0
                                            height: parent.height
                                            radius: 4
                                            color: root.labelAccent(root.session.label)
                                        }
                                    }
                                }

                                Rectangle { Layout.fillWidth: true; height: 1; color: theme.border }

                                // Vitals & GPS sticky summary
                                GridLayout {
                                    Layout.fillWidth: true
                                    columns: 2
                                    columnSpacing: 16
                                    rowSpacing: 8

                                    Text { text: "SpO2"; color: theme.text2; font.pixelSize: 12 }
                                    Text {
                                        text: (root.session.spo2 !== null && root.session.spo2 !== undefined)
                                              ? (root.fmtNum(root.session.spo2, 1) + "%" + (root.session.spo2_stale ? " (cu)" : ""))
                                              : "--"
                                        color: root.session.spo2_stale ? theme.amber : theme.text
                                        font.pixelSize: 13
                                        font.bold: true
                                    }

                                    Text { text: "GPS toa do"; color: theme.text2; font.pixelSize: 12 }
                                    Text {
                                        text: root.session.gps !== ""
                                              ? (root.session.gps + (root.session.gps_stale ? " (cu)" : ""))
                                              : "-- (khong fix)"
                                        color: root.session.gps_stale ? theme.amber : theme.text
                                        font.pixelSize: 12
                                        elide: Text.ElideRight
                                        Layout.fillWidth: true
                                    }

                                    Text { text: "Tong su kien"; color: theme.text2; font.pixelSize: 12 }
                                    Text {
                                        text: String(root.status.events || 0) + "  (drops: " + String(root.status.drops || 0) + ")"
                                        color: theme.text
                                        font.pixelSize: 12
                                    }
                                }

                                Item { Layout.fillHeight: true }
                            }
                        }

                        // 2-Tier Live Session Risk Card
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            radius: 10
                            color: theme.surface
                            border.width: 1
                            border.color: root.riskAccent(root.sessionReport.risk)

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 16
                                spacing: 10

                                RowLayout {
                                    Layout.fillWidth: true
                                    Text {
                                        text: "Bao cao phien 2 tang (30 mau gan nhat)"
                                        color: theme.text2
                                        font.pixelSize: 12
                                        font.bold: true
                                    }
                                    Item { Layout.fillWidth: true }
                                    Rectangle {
                                        radius: 6
                                        color: root.riskSoft(root.sessionReport.risk)
                                        border.width: 1
                                        border.color: root.riskAccent(root.sessionReport.risk)
                                        implicitWidth: riskLbl.implicitWidth + 14
                                        implicitHeight: 24
                                        Text {
                                            id: riskLbl
                                            anchors.centerIn: parent
                                            text: root.sessionReport.risk_label || "Chua du du lieu"
                                            color: root.riskAccent(root.sessionReport.risk)
                                            font.pixelSize: 11
                                            font.bold: true
                                        }
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 18

                                    ColumnLayout {
                                        spacing: 2
                                        Text { text: "Wheeze Burden"; color: theme.text2; font.pixelSize: 11 }
                                        Text {
                                            text: root.fmtNum(root.sessionReport.wheeze_burden_pct, 1) + "%"
                                            color: root.riskAccent(root.sessionReport.risk)
                                            font.pixelSize: 24
                                            font.bold: true
                                        }
                                    }

                                    ColumnLayout {
                                        spacing: 2
                                        Text { text: "Audio Quality"; color: theme.text2; font.pixelSize: 11 }
                                        Text {
                                            text: root.fmtNum(root.sessionReport.audio_quality_pct, 1) + "%"
                                            color: theme.text
                                            font.pixelSize: 24
                                            font.bold: true
                                        }
                                    }

                                    ColumnLayout {
                                        spacing: 2
                                        Text { text: "Mau hop le"; color: theme.text2; font.pixelSize: 11 }
                                        Text {
                                            text: String(root.sessionReport.n_valid || 0) + "/" + String(root.sessionReport.n_total || 0)
                                            color: theme.text
                                            font.pixelSize: 20
                                            font.bold: true
                                        }
                                    }
                                }

                                // Counts strip
                                Rectangle {
                                    Layout.fillWidth: true
                                    implicitHeight: 32
                                    radius: 6
                                    color: theme.surface2

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 10
                                        Text { text: "Wheeze: " + (root.sessionReport.n_wheeze || 0); color: theme.red; font.pixelSize: 12; font.bold: true }
                                        Text { text: "Nghi ngo: " + (root.sessionReport.n_suspected || 0); color: theme.amber; font.pixelSize: 12; font.bold: true }
                                        Text { text: "Ho: " + (root.sessionReport.n_cough || 0); color: theme.cyan; font.pixelSize: 12; font.bold: true }
                                        Text { text: "Binh thuong: " + (root.sessionReport.n_normal || 0); color: theme.green; font.pixelSize: 12; font.bold: true }
                                    }
                                }

                                Text {
                                    visible: (root.sessionReport.env_note || "") !== ""
                                    text: "Moi truong: " + (root.sessionReport.env_note || "")
                                    color: theme.amber
                                    font.pixelSize: 12
                                    wrapMode: Text.WordWrap
                                    Layout.fillWidth: true
                                }

                                Text {
                                    visible: (root.sessionReport.advice || "") !== ""
                                    text: root.sessionReport.advice || ""
                                    color: theme.text
                                    font.pixelSize: 12
                                    wrapMode: Text.WordWrap
                                    Layout.fillWidth: true
                                }

                                Item { Layout.fillHeight: true }
                            }
                        }
                    }

                    // Bottom sensor chips decoding valid_mask
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 62
                        radius: 10
                        color: theme.surface
                        border.width: 1
                        border.color: theme.border

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 14
                            anchors.rightMargin: 14
                            spacing: 10

                            ColumnLayout {
                                spacing: 1
                                Text { text: "Cam bien Gateway"; color: theme.text; font.pixelSize: 12; font.bold: true }
                                Text { text: "mask " + root.fmtMaskHex(root.status.mask); color: theme.text2; font.pixelSize: 11 }
                            }

                            RowLayout {
                                spacing: 8
                                Repeater {
                                    model: root.sensorChips
                                    delegate: SensorChip {
                                        theme: theme
                                        label: modelData.label
                                        active: Boolean(modelData.active)
                                    }
                                }
                            }

                            Item { Layout.fillWidth: true }
                        }
                    }
                }

                // ==================== PAGE 1: SU KIEN & CANH BAO ====================
                RowLayout {
                    spacing: 12

                    // Events list
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        radius: 10
                        color: theme.surface
                        border.width: 1
                        border.color: theme.border

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 14
                            spacing: 8

                            RowLayout {
                                Layout.fillWidth: true
                                Text { text: "Su kien gan nhat (toi da 50)"; color: theme.text; font.pixelSize: 14; font.bold: true }
                                Item { Layout.fillWidth: true }
                                Text { text: root.events.length + " muc"; color: theme.text2; font.pixelSize: 12 }
                            }

                            ListView {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                clip: true
                                spacing: 6
                                model: root.events

                                delegate: Rectangle {
                                    width: ListView.view.width
                                    height: 44
                                    radius: 7
                                    color: theme.surface2
                                    border.width: 1
                                    border.color: theme.border

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 10
                                        spacing: 10

                                        Text {
                                            text: "#" + modelData.seq
                                            color: theme.text2
                                            font.pixelSize: 12
                                            Layout.preferredWidth: 44
                                        }

                                        Rectangle {
                                            radius: 5
                                            color: theme.surface
                                            border.width: 1
                                            border.color: root.labelAccent(modelData.label)
                                            implicitWidth: evLbl.implicitWidth + 12
                                            implicitHeight: 22
                                            Text {
                                                id: evLbl
                                                anchors.centerIn: parent
                                                text: modelData.label || "-"
                                                color: root.labelAccent(modelData.label)
                                                font.pixelSize: 11
                                                font.bold: true
                                            }
                                        }

                                        Text {
                                            text: (modelData.conf || 0) + "%"
                                            color: theme.text
                                            font.pixelSize: 12
                                            font.bold: true
                                            Layout.preferredWidth: 42
                                        }

                                        Text {
                                            text: (modelData.hr !== null && modelData.hr !== undefined ? ("HR " + modelData.hr) : "HR --")
                                                  + " | "
                                                  + (modelData.spo2 !== null && modelData.spo2 !== undefined ? ("SpO2 " + (modelData.spo2 / 100.0).toFixed(1) + "%") : "SpO2 --")
                                                  + (modelData.pm25 !== null && modelData.pm25 !== undefined ? (" | PM2.5 " + modelData.pm25) : "")
                                            color: theme.text2
                                            font.pixelSize: 11
                                            elide: Text.ElideRight
                                            Layout.fillWidth: true
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Alerts list
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        radius: 10
                        color: theme.surface
                        border.width: 1
                        border.color: theme.border

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 14
                            spacing: 8

                            RowLayout {
                                Layout.fillWidth: true
                                Text { text: "Canh bao tuc thoi (Tang 1)"; color: theme.text; font.pixelSize: 14; font.bold: true }
                                Item { Layout.fillWidth: true }
                                Text { text: root.alerts.length + " canh bao"; color: theme.red; font.pixelSize: 12; font.bold: true }
                            }

                            ListView {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                clip: true
                                spacing: 6
                                model: root.alerts

                                delegate: Rectangle {
                                    width: ListView.view.width
                                    height: 48
                                    radius: 7
                                    color: modelData.level === "high" ? theme.redSoft : theme.amberSoft
                                    border.width: 1
                                    border.color: modelData.level === "high" ? theme.red : theme.amber

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 10
                                        spacing: 10

                                        Rectangle {
                                            radius: 4
                                            color: modelData.level === "high" ? theme.red : theme.amber
                                            implicitWidth: 52
                                            implicitHeight: 22
                                            Text {
                                                anchors.centerIn: parent
                                                text: String(modelData.level || "").toUpperCase()
                                                color: "#ffffff"
                                                font.pixelSize: 10
                                                font.bold: true
                                            }
                                        }

                                        ColumnLayout {
                                            spacing: 1
                                            Layout.fillWidth: true
                                            Text {
                                                text: "#" + modelData.seq + "  " + (modelData.label || "") + " (" + (modelData.conf || 0) + "%)"
                                                color: theme.text
                                                font.pixelSize: 12
                                                font.bold: true
                                            }
                                            Text {
                                                text: "kind: " + (modelData.kind || "audio")
                                                      + (modelData.spo2 !== null && modelData.spo2 !== undefined
                                                         ? (" | SpO2 " + (modelData.spo2 / 100.0).toFixed(1) + "%") : "")
                                                color: theme.text2
                                                font.pixelSize: 11
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // ==================== PAGE 2: MOI TRUONG & PHIEN ====================
                ColumnLayout {
                    spacing: 12

                    GridLayout {
                        Layout.fillWidth: true
                        columns: 3
                        columnSpacing: 10
                        rowSpacing: 10

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Nhiet do (DHT/BMP)"
                            valueText: root.fmtNum(root.envData.temp_c, 1)
                            unit: "C"
                            stale: Boolean(root.envData.temp_c_stale)
                            accent: theme.cyan
                            points: root.trends.temp_c || []
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Do am khong khi"
                            valueText: root.fmtNum(root.envData.hum_rh, 1)
                            unit: "%"
                            stale: Boolean(root.envData.hum_rh_stale)
                            accent: theme.blue
                            points: root.trends.hum_rh || []
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Bui min PM2.5"
                            valueText: root.fmtNum(root.envData.pm25, 0)
                            unit: "ug/m3"
                            stale: Boolean(root.envData.pm25_stale)
                            accent: root.pm25Accent(root.envData.pm25_level)
                            points: root.trends.pm25 || []
                            note: root.pm25Text(root.envData.pm25_level)
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Ap suat khi quyen"
                            valueText: root.fmtNum(root.envData.press_hpa, 1)
                            unit: "hPa"
                            stale: Boolean(root.envData.press_hpa_stale)
                            accent: theme.green
                            showSparkline: false
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "TVOC (SGP30)"
                            valueText: root.fmtNum(root.envData.tvoc_ppb, 0)
                            unit: "ppb"
                            stale: Boolean(root.envData.tvoc_ppb_stale)
                            accent: theme.amber
                            showSparkline: false
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "eCO2 (SGP30)"
                            valueText: root.fmtNum(root.envData.eco2_ppm, 0)
                            unit: "ppm"
                            stale: Boolean(root.envData.eco2_ppm_stale)
                            accent: theme.amber
                            showSparkline: false
                        }
                    }

                    // Detailed 2-Tier Session Breakdown
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        radius: 10
                        color: theme.surface
                        border.width: 1
                        border.color: theme.border

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 16
                            spacing: 10

                            RowLayout {
                                Layout.fillWidth: true
                                Text {
                                    text: "Chi tiet Tong hop Phien 2 Tang (SessionTracker)"
                                    color: theme.text
                                    font.pixelSize: 14
                                    font.bold: true
                                }
                                Item { Layout.fillWidth: true }
                                Text {
                                    text: "Muc rui ro: " + (root.sessionReport.risk_label || "-")
                                    color: root.riskAccent(root.sessionReport.risk)
                                    font.pixelSize: 13
                                    font.bold: true
                                }
                            }

                            GridLayout {
                                Layout.fillWidth: true
                                columns: 4
                                columnSpacing: 16
                                rowSpacing: 8

                                Text { text: "Wheeze Burden:"; color: theme.text2; font.pixelSize: 12 }
                                Text { text: root.fmtNum(root.sessionReport.wheeze_burden_pct, 1) + "%"; color: root.riskAccent(root.sessionReport.risk); font.pixelSize: 13; font.bold: true }
                                Text { text: "Audio Quality:"; color: theme.text2; font.pixelSize: 12 }
                                Text { text: root.fmtNum(root.sessionReport.audio_quality_pct, 1) + "%"; color: theme.text; font.pixelSize: 13; font.bold: true }

                                Text { text: "HR TB / Max:"; color: theme.text2; font.pixelSize: 12 }
                                Text { text: root.fmtNum(root.sessionReport.hr_avg, 1) + " / " + root.fmtNum(root.sessionReport.hr_max, 0) + " bpm"; color: theme.text; font.pixelSize: 12 }
                                Text { text: "SpO2 TB / Min:"; color: theme.text2; font.pixelSize: 12 }
                                Text { text: root.fmtNum(root.sessionReport.spo2_avg, 1) + "% / " + root.fmtNum(root.sessionReport.spo2_min, 1) + "%"; color: theme.text; font.pixelSize: 12 }

                                Text { text: "Uncertain / BadAudio:"; color: theme.text2; font.pixelSize: 12 }
                                Text { text: String(root.sessionReport.n_uncertain || 0) + " / " + String(root.sessionReport.n_bad_audio || 0); color: theme.text; font.pixelSize: 12 }
                                Text { text: "Normal / Cough / Susp / Wheeze:"; color: theme.text2; font.pixelSize: 12 }
                                Text {
                                    text: (root.sessionReport.n_normal || 0) + " / "
                                          + (root.sessionReport.n_cough || 0) + " / "
                                          + (root.sessionReport.n_suspected || 0) + " / "
                                          + (root.sessionReport.n_wheeze || 0)
                                    color: theme.text
                                    font.pixelSize: 12
                                    font.bold: true
                                }
                            }

                            Text {
                                visible: (root.sessionReport.env_note || "") !== ""
                                text: "Ghi chu moi truong: " + (root.sessionReport.env_note || "")
                                color: theme.amber
                                font.pixelSize: 12
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }

                            Text {
                                text: "Khuyen nghi: " + (root.sessionReport.advice || "--")
                                color: theme.text
                                font.pixelSize: 12
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }

                            Item { Layout.fillHeight: true }
                        }
                    }
                }

                // ==================== PAGE 3: GATEWAY & MANG ====================
                ColumnLayout {
                    spacing: 12

                    GridLayout {
                        Layout.fillWidth: true
                        columns: 4
                        columnSpacing: 10
                        rowSpacing: 10

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Trang thai Broker"
                            valueText: root.status.broker || "OFFLINE"
                            accent: (root.status.broker === "CONNECTED" || root.status.broker === "DEMO") ? theme.green : theme.amber
                            showSparkline: false
                            note: "WiFi=" + (root.status.wifi || 0) + "  MQTT=" + (root.status.mqtt || 0)
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Gateway Uptime"
                            valueText: root.fmtUptime(root.status.uptime_ms)
                            accent: theme.blue
                            showSparkline: false
                            note: "I2C reprobes: " + (root.status.reprobes || 0)
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Publish OK / Pending"
                            valueText: String(root.status.pub_ok || 0) + " / " + String(root.status.pub_pending || 0)
                            accent: theme.cyan
                            showSparkline: false
                            note: "Events in store: " + (root.status.events || 0)
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Drops / QDrop / AckFail"
                            valueText: String(root.status.drops || 0) + " / " + String(root.status.qdrop || 0) + " / " + String(root.status.ack_fail || 0)
                            accent: ((root.status.drops || 0) + (root.status.qdrop || 0) + (root.status.ack_fail || 0)) > 0 ? theme.red : theme.green
                            showSparkline: false
                            note: "Kiem soat mat goi ESP-NOW/MQTT"
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        radius: 10
                        color: theme.surface
                        border.width: 1
                        border.color: theme.border

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 16
                            spacing: 12

                            Text {
                                text: "Giai ma bitmask cam bien Gateway (valid_mask = " + root.fmtMaskHex(root.status.mask) + ")"
                                color: theme.text
                                font.pixelSize: 14
                                font.bold: true
                            }

                            Flow {
                                Layout.fillWidth: true
                                spacing: 10
                                Repeater {
                                    model: root.sensorChips
                                    delegate: SensorChip {
                                        theme: theme
                                        label: modelData.label
                                        active: Boolean(modelData.active)
                                    }
                                }
                            }

                            Text {
                                text: "Bit 0x01: DHT/Temp+Hum | 0x02: BMP/Press | 0x04: SGP30 VOC/eCO2 | 0x08: GPS Fix | 0x10: PM2.5"
                                color: theme.text2
                                font.pixelSize: 12
                            }

                            Text {
                                text: "Che do chay: python3 dashboard/app.py (MQTT live) | python3 dashboard/app.py --demo (Gia lap tu dong)"
                                color: theme.text2
                                font.pixelSize: 12
                            }

                            Item { Layout.fillHeight: true }
                        }
                    }
                }
            }
        }
    }
}
