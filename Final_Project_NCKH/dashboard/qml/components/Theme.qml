import QtQuick 2.15

QtObject {
    property bool dark: true

    readonly property color page:      dark ? "#0f172a" : "#f1f5f9"
    readonly property color sidebar:   dark ? "#111827" : "#ffffff"
    readonly property color surface:   dark ? "#1e293b" : "#ffffff"
    readonly property color surface2:  dark ? "#273449" : "#f8fafc"
    readonly property color border:    dark ? "#334155" : "#e2e8f0"
    readonly property color text:      dark ? "#f8fafc" : "#0f172a"
    readonly property color text2:     dark ? "#94a3b8" : "#64748b"

    readonly property color blue:      "#3b82f6"
    readonly property color cyan:      "#06b6d4"
    readonly property color green:     "#10b981"
    readonly property color amber:     "#f59e0b"
    readonly property color red:       "#ef4444"

    readonly property color blueSoft:  dark ? "#172a45" : "#eff6ff"
    readonly property color greenSoft: dark ? "#12352c" : "#ecfdf5"
    readonly property color amberSoft: dark ? "#3a2a12" : "#fffbeb"
    readonly property color redSoft:   dark ? "#3b161c" : "#fef2f2"
}
