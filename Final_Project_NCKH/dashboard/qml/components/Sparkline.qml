import QtQuick 2.15

Item {
    id: spark
    property var points: []
    property color lineColor: "#3b82f6"
    property color emptyColor: "#64748b"

    implicitHeight: 36
    implicitWidth: 120

    onPointsChanged: canvas.requestPaint()
    onLineColorChanged: canvas.requestPaint()
    onEmptyColorChanged: canvas.requestPaint()
    onWidthChanged: canvas.requestPaint()
    onHeightChanged: canvas.requestPaint()

    Canvas {
        id: canvas
        anchors.fill: parent
        antialiasing: true

        onPaint: {
            var ctx = getContext("2d");
            var w = width;
            var h = height;
            ctx.clearRect(0, 0, w, h);
            if (w <= 4 || h <= 4) return;

            var pts = spark.points;
            if (!pts || pts.length < 2) {
                ctx.strokeStyle = spark.emptyColor.toString();
                ctx.globalAlpha = 0.45;
                ctx.lineWidth = 1;
                ctx.beginPath();
                ctx.moveTo(2, h * 0.6);
                ctx.lineTo(w - 2, h * 0.6);
                ctx.stroke();
                ctx.globalAlpha = 1.0;
                return;
            }

            var minV = pts[0];
            var maxV = pts[0];
            for (var i = 1; i < pts.length; i++) {
                if (pts[i] < minV) minV = pts[i];
                if (pts[i] > maxV) maxV = pts[i];
            }
            var span = (maxV - minV);
            if (span < 1e-6) {
                minV -= 1.0;
                maxV += 1.0;
                span = 2.0;
            }

            var padX = 3;
            var padY = 4;
            var usableW = w - padX * 2;
            var usableH = h - padY * 2;
            var stepX = usableW / (pts.length - 1);

            // Soft fill under curve
            ctx.beginPath();
            for (var j = 0; j < pts.length; j++) {
                var x = padX + j * stepX;
                var y = padY + (1.0 - (pts[j] - minV) / span) * usableH;
                if (j === 0) ctx.moveTo(x, y);
                else ctx.lineTo(x, y);
            }
            ctx.lineTo(padX + (pts.length - 1) * stepX, h - 1);
            ctx.lineTo(padX, h - 1);
            ctx.closePath();
            ctx.fillStyle = spark.lineColor.toString();
            ctx.globalAlpha = 0.16;
            ctx.fill();

            // Stroke line
            ctx.globalAlpha = 1.0;
            ctx.beginPath();
            for (var k = 0; k < pts.length; k++) {
                var lx = padX + k * stepX;
                var ly = padY + (1.0 - (pts[k] - minV) / span) * usableH;
                if (k === 0) ctx.moveTo(lx, ly);
                else ctx.lineTo(lx, ly);
            }
            ctx.strokeStyle = spark.lineColor.toString();
            ctx.lineWidth = 2;
            ctx.lineJoin = "round";
            ctx.lineCap = "round";
            ctx.stroke();

            // Latest point dot
            var lastX = padX + (pts.length - 1) * stepX;
            var lastY = padY + (1.0 - (pts[pts.length - 1] - minV) / span) * usableH;
            ctx.beginPath();
            ctx.arc(lastX, lastY, 2.8, 0, Math.PI * 2);
            ctx.fillStyle = spark.lineColor.toString();
            ctx.fill();
        }
    }
}
