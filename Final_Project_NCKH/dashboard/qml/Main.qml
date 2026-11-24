import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import "components"

ApplicationWindow {
    id: root
    visible: true
    width: 1160
    height: 700
    minimumWidth: 940
    minimumHeight: 600
    title: "Asthma AIoT — Giám sát thời gian thực"
    color: theme.page

    Theme {
        id: theme
        dark: true
    }

    // Root properties được Python đẩy qua win.setProperty (tránh null-binding race trên PySide6).
    property var session: ({
        event: -1, label: "-", conf: 0,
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
        risk: "insufficient", risk_label: "Chưa đủ dữ liệu",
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
    property var dbStats: ({
        enabled: false, path: "", events: 0, alerts: 0, env: 0, sessions: 0
    })
    property var demoCtrl: null
    property int pageIndex: 0

    readonly property var navItems: [
        { title: "Tổng quan",          subtitle: "Giám sát thời gian thực & đánh giá rủi ro phiên" },
        { title: "Sự kiện & Cảnh báo", subtitle: "Lịch sử suy luận âm thanh & cảnh báo tức thời" },
        { title: "Môi trường & Phiên", subtitle: "Cảm biến môi trường EPA & tổng hợp 2 tầng" },
        { title: "Gateway & Mạng",     subtitle: "Trạng thái kết nối, bộ đếm gói & valid_mask" }
    ]

    function fmtNum(v, digits) {
        if (v === null || v === undefined || isNaN(Number(v))) return "--";
        return digits > 0 ? Number(v).toFixed(digits) : String(Math.round(Number(v)));
    }

    function labelAccent(lbl, evCode) {
        if (evCode === 4 || lbl === "WHEEZE_ALERT") return theme.red;
        if (evCode === 2 || evCode === 3 || lbl === "SUSPECTED_WHEEZE" || lbl === "ASTHMA_LIKE") return theme.amber;
        if (evCode === 0 || evCode === 1 || lbl === "NON_ASTHMA" || lbl === "NORMAL" || lbl === "BREATH") return theme.green;
        return theme.text2;
    }

    function labelDisplay(lbl, evCode) {
        if (evCode === 4) return "KHÒ KHÈ (Cảnh báo)";
        if (evCode === 3) return "NGHI NGỜ KHÒ KHÈ";
        if (evCode === 2) return "HO (ASTHMA_LIKE)";
        if (evCode === 0 || evCode === 1 || lbl === "NON_ASTHMA") return "BÌNH THƯỜNG";
        if (lbl === "UNCERTAIN") return "KHÔNG CHẮC CHẮN";
        if (lbl === "BAD_AUDIO") return "ÂM THANH KÉM";
        return lbl || "-";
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
        if (lvl === "high") return "EPA: Rất cao (≥55 µg/m³)";
        if (lvl === "moderate") return "EPA: Trung bình (35–54)";
        if (lvl === "good") return "EPA: Tốt (<35 µg/m³)";
        return "Chưa có cảm biến";
    }

    function fmtUptime(ms) {
        if (!ms || ms <= 0) return "0s";
        var s = Math.floor(ms / 1000);
        var h = Math.floor(s / 3600);
        var m = Math.floor((s % 3600) / 60);
        var sec = s % 60;
        if (h > 0) return h + "g " + m + "p " + sec + "s";
        if (m > 0) return m + "p " + sec + "s";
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
            Layout.preferredWidth: 232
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

                ColumnLayout {
                    spacing: 2
                    Text {
                        text: "Asthma AIoT"
                        color: theme.text
                        font.pixelSize: 19
                        font.bold: true
                    }
                    Text {
                        text: "Bảng giám sát Qt6 / QML"
                        color: theme.text2
                        font.pixelSize: 11
                    }
                }

                // Broker status badge
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 32
                    radius: 8
                    color: (status.broker === "ONLINE" || status.broker === "CONNECTED" || status.broker === "DEMO")
                           ? theme.greenSoft : theme.amberSoft
                    border.width: 1
                    border.color: (status.broker === "ONLINE" || status.broker === "CONNECTED" || status.broker === "DEMO")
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
                            color: (status.broker === "ONLINE" || status.broker === "CONNECTED" || status.broker === "DEMO")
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
                    text: "Bộ giả lập (không cần broker)"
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
                            text: "Giả lập +1"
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
                            text: (root.demoCtrl && root.demoCtrl.autoRunning) ? "Dừng Auto" : "Tự động"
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
                            text: theme.dark ? "Giao diện: Tối" : "Giao diện: Sáng"
                            color: theme.text
                            font.pixelSize: 12
                            Layout.fillWidth: true
                        }
                        Text {
                            text: "Đổi"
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
                            text: "Gợi ý theo dõi — KHÔNG phải chẩn đoán y khoa"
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
                            text: "Cảnh báo: " + root.alerts.length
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

                // ==================== PAGE 0: TỔNG QUAN ====================
                ColumnLayout {
                    spacing: 12

                    // Top 4 sparkline metric tiles
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Độ tin cậy suy luận"
                            valueText: String(root.session.conf || 0)
                            unit: "%"
                            accent: root.labelAccent(root.session.label, root.session.event)
                            points: root.trends.wheeze_conf || []
                            note: root.labelDisplay(root.session.label, root.session.event)
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Nhịp tim (HR)"
                            valueText: root.fmtNum(root.session.hr, 0)
                            unit: "bpm"
                            stale: Boolean(root.session.hr_stale)
                            accent: theme.red
                            points: root.trends.hr || []
                            note: root.session.spo2 !== null && root.session.spo2 !== undefined
                                  ? ("SpO2: " + root.fmtNum(root.session.spo2, 1) + "%" + (root.session.spo2_stale ? " (cũ)" : ""))
                                  : "SpO2: --"
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Bụi mịn PM2.5"
                            valueText: root.fmtNum(root.envData.pm25, 0)
                            unit: "µg/m³"
                            stale: Boolean(root.envData.pm25_stale)
                            accent: root.pm25Accent(root.envData.pm25_level)
                            points: root.trends.pm25 || []
                            note: root.pm25Text(root.envData.pm25_level)
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Nhiệt độ / Độ ẩm"
                            valueText: root.fmtNum(root.envData.temp_c, 1)
                            unit: "°C"
                            stale: Boolean(root.envData.temp_c_stale)
                            accent: theme.cyan
                            points: root.trends.temp_c || []
                            note: "Độ ẩm: " + root.fmtNum(root.envData.hum_rh, 0) + "%" + (root.envData.hum_rh_stale ? " (cũ)" : "")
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
                                        text: "Phiên đo gần nhất"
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
                                        text: root.labelDisplay(root.session.label, root.session.event)
                                        color: root.labelAccent(root.session.label, root.session.event)
                                        font.pixelSize: 24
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
                                        Text { text: "Độ tin cậy AI"; color: theme.text2; font.pixelSize: 12 }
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
                                            color: root.labelAccent(root.session.label, root.session.event)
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
                                              ? (root.fmtNum(root.session.spo2, 1) + "%" + (root.session.spo2_stale ? " (cũ)" : ""))
                                              : "--"
                                        color: root.session.spo2_stale ? theme.amber : theme.text
                                        font.pixelSize: 13
                                        font.bold: true
                                    }

                                    Text { text: "Tọa độ GPS"; color: theme.text2; font.pixelSize: 12 }
                                    Text {
                                        text: root.session.gps !== ""
                                              ? (root.session.gps + (root.session.gps_stale ? " (cũ)" : ""))
                                              : "-- (chưa bắt tín hiệu)"
                                        color: root.session.gps_stale ? theme.amber : theme.text
                                        font.pixelSize: 12
                                        elide: Text.ElideRight
                                        Layout.fillWidth: true
                                    }

                                    Text { text: "Tổng sự kiện"; color: theme.text2; font.pixelSize: 12 }
                                    Text {
                                        text: String(root.status.events || 0) + "  (mất gói: " + String(root.status.drops || 0) + ")"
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
                                        text: "Báo cáo phiên 2 tầng (30 mẫu gần nhất)"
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
                                            text: root.sessionReport.risk_label || "Chưa đủ dữ liệu"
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
                                        Text { text: "Tỉ lệ khò khè"; color: theme.text2; font.pixelSize: 11 }
                                        Text {
                                            text: root.fmtNum(root.sessionReport.wheeze_burden_pct, 1) + "%"
                                            color: root.riskAccent(root.sessionReport.risk)
                                            font.pixelSize: 24
                                            font.bold: true
                                        }
                                    }

                                    ColumnLayout {
                                        spacing: 2
                                        Text { text: "Chất lượng âm thanh"; color: theme.text2; font.pixelSize: 11 }
                                        Text {
                                            text: root.fmtNum(root.sessionReport.audio_quality_pct, 1) + "%"
                                            color: theme.text
                                            font.pixelSize: 24
                                            font.bold: true
                                        }
                                    }

                                    ColumnLayout {
                                        spacing: 2
                                        Text { text: "Mẫu hợp lệ"; color: theme.text2; font.pixelSize: 11 }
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
                                        Text { text: "Khò khè: " + (root.sessionReport.n_wheeze || 0); color: theme.red; font.pixelSize: 12; font.bold: true }
                                        Text { text: "Nghi ngờ: " + (root.sessionReport.n_suspected || 0); color: theme.amber; font.pixelSize: 12; font.bold: true }
                                        Text { text: "Ho: " + (root.sessionReport.n_cough || 0); color: theme.cyan; font.pixelSize: 12; font.bold: true }
                                        Text { text: "Bình thường: " + (root.sessionReport.n_normal || 0); color: theme.green; font.pixelSize: 12; font.bold: true }
                                    }
                                }

                                Text {
                                    visible: (root.sessionReport.env_note || "") !== ""
                                    text: "Môi trường: " + (root.sessionReport.env_note || "")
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
                                Text { text: "Cảm biến Gateway"; color: theme.text; font.pixelSize: 12; font.bold: true }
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

                // ==================== PAGE 1: SỰ KIỆN & CẢNH BÁO ====================
                ColumnLayout {
                    spacing: 10

                    // Thanh xuat du lieu SQLite -> CSV / JSON
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 48
                        radius: 10
                        color: theme.surface
                        border.width: 1
                        border.color: theme.border

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 14
                            anchors.rightMargin: 14
                            spacing: 8

                            Text {
                                text: "Kho SQLite: " + (root.dbStats.events || 0) + " sự kiện · " + (root.dbStats.alerts || 0) + " cảnh báo"
                                color: theme.text
                                font.pixelSize: 12
                                font.bold: true
                            }

                            Text {
                                visible: root.demoCtrl && root.demoCtrl.exportNotice !== ""
                                text: root.demoCtrl ? root.demoCtrl.exportNotice : ""
                                color: theme.green
                                font.pixelSize: 11
                                elide: Text.ElideMiddle
                                Layout.fillWidth: true
                            }

                            Item {
                                visible: !(root.demoCtrl && root.demoCtrl.exportNotice !== "")
                                Layout.fillWidth: true
                            }

                            Rectangle {
                                implicitHeight: 28
                                implicitWidth: csvEvLbl.implicitWidth + 18
                                radius: 6
                                color: theme.blueSoft
                                border.width: 1
                                border.color: theme.blue
                                opacity: (root.demoCtrl && root.dbStats.enabled) ? 1.0 : 0.45
                                Text {
                                    id: csvEvLbl
                                    anchors.centerIn: parent
                                    text: "Xuất CSV Sự kiện"
                                    color: theme.blue
                                    font.pixelSize: 11
                                    font.bold: true
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    enabled: Boolean(root.demoCtrl && root.dbStats.enabled)
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.demoCtrl.exportCsv("events")
                                }
                            }

                            Rectangle {
                                implicitHeight: 28
                                implicitWidth: csvAlLbl.implicitWidth + 18
                                radius: 6
                                color: theme.amberSoft
                                border.width: 1
                                border.color: theme.amber
                                opacity: (root.demoCtrl && root.dbStats.enabled) ? 1.0 : 0.45
                                Text {
                                    id: csvAlLbl
                                    anchors.centerIn: parent
                                    text: "Xuất CSV Cảnh báo"
                                    color: theme.amber
                                    font.pixelSize: 11
                                    font.bold: true
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    enabled: Boolean(root.demoCtrl && root.dbStats.enabled)
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.demoCtrl.exportCsv("alerts")
                                }
                            }

                            Rectangle {
                                implicitHeight: 28
                                implicitWidth: jsonLbl.implicitWidth + 18
                                radius: 6
                                color: theme.greenSoft
                                border.width: 1
                                border.color: theme.green
                                opacity: (root.demoCtrl && root.dbStats.enabled) ? 1.0 : 0.45
                                Text {
                                    id: jsonLbl
                                    anchors.centerIn: parent
                                    text: "Xuất JSON Báo cáo"
                                    color: theme.green
                                    font.pixelSize: 11
                                    font.bold: true
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    enabled: Boolean(root.demoCtrl && root.dbStats.enabled)
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.demoCtrl.exportJson()
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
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
                                Text { text: "Sự kiện gần nhất (tối đa 50)"; color: theme.text; font.pixelSize: 14; font.bold: true }
                                Item { Layout.fillWidth: true }
                                Text { text: root.events.length + " mục"; color: theme.text2; font.pixelSize: 12 }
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
                                            border.color: root.labelAccent(modelData.label, modelData.event)
                                            implicitWidth: evLbl.implicitWidth + 12
                                            implicitHeight: 22
                                            Text {
                                                id: evLbl
                                                anchors.centerIn: parent
                                                text: root.labelDisplay(modelData.label, modelData.event)
                                                      + (modelData.bad_reason ? (" (" + modelData.bad_reason + ")") : "")
                                                color: root.labelAccent(modelData.label, modelData.event)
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
                                Text { text: "Cảnh báo tức thời (Tầng 1)"; color: theme.text; font.pixelSize: 14; font.bold: true }
                                Item { Layout.fillWidth: true }
                                Text { text: root.alerts.length + " cảnh báo"; color: theme.red; font.pixelSize: 12; font.bold: true }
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
                                            implicitWidth: 68
                                            implicitHeight: 22
                                            Text {
                                                anchors.centerIn: parent
                                                text: modelData.level === "high" ? "CAO" : "THEO DÕI"
                                                color: "#ffffff"
                                                font.pixelSize: 10
                                                font.bold: true
                                            }
                                        }

                                        ColumnLayout {
                                            spacing: 1
                                            Layout.fillWidth: true
                                            Text {
                                                text: "#" + modelData.seq + "  " + root.labelDisplay(modelData.label, modelData.event) + " (" + (modelData.conf || 0) + "%)"
                                                color: theme.text
                                                font.pixelSize: 12
                                                font.bold: true
                                            }
                                            Text {
                                                text: "Loại: " + (modelData.kind === "spo2" ? "SpO2 thấp" : "Âm thanh hô hấp")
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
                }

                // ==================== PAGE 2: MÔI TRƯỜNG & PHIÊN ====================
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
                            title: "Nhiệt độ (DHT/BMP)"
                            valueText: root.fmtNum(root.envData.temp_c, 1)
                            unit: "°C"
                            stale: Boolean(root.envData.temp_c_stale)
                            accent: theme.cyan
                            points: root.trends.temp_c || []
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Độ ẩm không khí"
                            valueText: root.fmtNum(root.envData.hum_rh, 1)
                            unit: "%"
                            stale: Boolean(root.envData.hum_rh_stale)
                            accent: theme.blue
                            points: root.trends.hum_rh || []
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Bụi mịn PM2.5"
                            valueText: root.fmtNum(root.envData.pm25, 0)
                            unit: "µg/m³"
                            stale: Boolean(root.envData.pm25_stale)
                            accent: root.pm25Accent(root.envData.pm25_level)
                            points: root.trends.pm25 || []
                            note: root.pm25Text(root.envData.pm25_level)
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Áp suất khí quyển"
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
                                    text: "Chi tiết Tổng hợp Phiên 2 Tầng (SessionTracker)"
                                    color: theme.text
                                    font.pixelSize: 14
                                    font.bold: true
                                }
                                Item { Layout.fillWidth: true }
                                Text {
                                    text: "Mức rủi ro: " + (root.sessionReport.risk_label || "-")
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

                                Text { text: "Tỉ lệ khò khè:"; color: theme.text2; font.pixelSize: 12 }
                                Text { text: root.fmtNum(root.sessionReport.wheeze_burden_pct, 1) + "%"; color: root.riskAccent(root.sessionReport.risk); font.pixelSize: 13; font.bold: true }
                                Text { text: "Chất lượng âm thanh:"; color: theme.text2; font.pixelSize: 12 }
                                Text { text: root.fmtNum(root.sessionReport.audio_quality_pct, 1) + "%"; color: theme.text; font.pixelSize: 13; font.bold: true }

                                Text { text: "Nhịp tim TB / Max:"; color: theme.text2; font.pixelSize: 12 }
                                Text { text: root.fmtNum(root.sessionReport.hr_avg, 1) + " / " + root.fmtNum(root.sessionReport.hr_max, 0) + " bpm"; color: theme.text; font.pixelSize: 12 }
                                Text { text: "SpO2 TB / Min:"; color: theme.text2; font.pixelSize: 12 }
                                Text { text: root.fmtNum(root.sessionReport.spo2_avg, 1) + "% / " + root.fmtNum(root.sessionReport.spo2_min, 1) + "%"; color: theme.text; font.pixelSize: 12 }

                                Text { text: "Không rõ / Âm kém:"; color: theme.text2; font.pixelSize: 12 }
                                Text { text: String(root.sessionReport.n_uncertain || 0) + " / " + String(root.sessionReport.n_bad_audio || 0); color: theme.text; font.pixelSize: 12 }
                                Text { text: "Thường / Ho / Nghi ngờ / Khò khè:"; color: theme.text2; font.pixelSize: 12 }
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
                                text: "Ghi chú môi trường: " + (root.sessionReport.env_note || "")
                                color: theme.amber
                                font.pixelSize: 12
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }

                            Text {
                                text: "Khuyến nghị: " + (root.sessionReport.advice || "--")
                                color: theme.text
                                font.pixelSize: 12
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }

                            Item { Layout.fillHeight: true }
                        }
                    }
                }

                // ==================== PAGE 3: GATEWAY & MẠNG ====================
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
                            title: "Trạng thái Broker"
                            valueText: root.status.broker || "OFFLINE"
                            accent: (root.status.broker === "ONLINE" || root.status.broker === "CONNECTED" || root.status.broker === "DEMO") ? theme.green : theme.amber
                            showSparkline: false
                            note: "WiFi=" + (root.status.wifi || 0) + "  MQTT=" + (root.status.mqtt || 0)
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Thời gian chạy Gateway"
                            valueText: root.fmtUptime(root.status.uptime_ms)
                            accent: theme.blue
                            showSparkline: false
                            note: "Quét lại I2C: " + (root.status.reprobes || 0)
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Gửi OK / Đang chờ"
                            valueText: String(root.status.pub_ok || 0) + " / " + String(root.status.pub_pending || 0)
                            accent: theme.cyan
                            showSparkline: false
                            note: "Sự kiện trong kho: " + (root.status.events || 0)
                        }

                        MetricTile {
                            Layout.fillWidth: true
                            theme: theme
                            title: "Mất gói / Tràn hàng / Lỗi ACK"
                            valueText: String(root.status.drops || 0) + " / " + String(root.status.qdrop || 0) + " / " + String(root.status.ack_fail || 0)
                            accent: ((root.status.drops || 0) + (root.status.qdrop || 0) + (root.status.ack_fail || 0)) > 0 ? theme.red : theme.green
                            showSparkline: false
                            note: "Giám sát độ tin cậy ESP-NOW/MQTT"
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
                                text: "Giải mã bitmask cảm biến Gateway (valid_mask = " + root.fmtMaskHex(root.status.mask) + ")"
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
                                text: "Bit 0x01: Nhiệt độ & Độ ẩm (DHT) | 0x02: Áp suất (BMP) | 0x04: VOC/eCO2 (SGP30) | 0x08: Tọa độ GPS | 0x10: Bụi mịn PM2.5"
                                color: theme.text2
                                font.pixelSize: 12
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }

                            Text {
                                text: "Lệnh chạy: python3 dashboard/app.py (MQTT thực)  |  python3 dashboard/app.py --demo (Giả lập tự động)"
                                color: theme.text2
                                font.pixelSize: 12
                            }

                            Rectangle { Layout.fillWidth: true; height: 1; color: theme.border }

                            Text {
                                text: "Kho lưu lịch sử SQLite (WAL): "
                                      + (root.dbStats.enabled
                                         ? ((root.dbStats.path === ":memory:" ? "Bộ nhớ tạm (:memory: — chế độ Demo)" : root.dbStats.path))
                                         : "Đang tắt (DASHBOARD_DB=off)")
                                color: theme.text
                                font.pixelSize: 12
                                font.bold: true
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }

                            Text {
                                text: "Bản ghi đã lưu — Sự kiện: " + (root.dbStats.events || 0)
                                      + "  |  Cảnh báo: " + (root.dbStats.alerts || 0)
                                      + "  |  Môi trường: " + (root.dbStats.env || 0)
                                      + "  |  Phiên 2 tầng: " + (root.dbStats.sessions || 0)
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
