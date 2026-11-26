// Bao cao chi tiet v2.0 — sinh DOCX tu artifact that trong Train_last/.
// Chay: node generate_v2.js  ->  ra Bao_cao_Asthma_AI_v2.0.docx
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  ImageRun, AlignmentType, HeadingLevel, WidthType, BorderStyle,
} = require("docx");
const fs = require("fs");
const path = require("path");

const ROOT = "/home/nht/Downloads/AI_Train/Train_last";
const J = (p) => JSON.parse(fs.readFileSync(path.join(ROOT, p), "utf8"));
const test = J("models/test_results.json");
const thr = J("models/wheeze_threshold.json");
const temp = J("models/temperature.json");
let qat = null;
try { qat = J("models/qat_report.json"); } catch (e) { qat = null; }

function parseCsv(p) {
  const lines = fs.readFileSync(path.join(ROOT, p), "utf8").trim().split("\n");
  const head = lines[0].split(",");
  return lines.slice(1).map((l) => {
    const v = l.split(",");
    const o = {};
    head.forEach((h, i) => (o[h] = v[i]));
    return o;
  });
}
const log = parseCsv("reports/training_log.csv");
const manifest = parseCsv("reports/manifest.csv");
const dups = parseCsv("reports/file_trung.csv");
const audit = parseCsv("models/audit_normal_wheeze.csv");

const P2 = (x) => (parseFloat(x) * 100).toFixed(2);
const P1 = (x) => (parseFloat(x) * 100).toFixed(1);
const F4 = (x) => parseFloat(x).toFixed(4);
const cnt = [0, 1, 2].map((c) => manifest.filter((r) => String(r.label) === String(c)).length);
const bestMacro = log.reduce((a, b) => (parseFloat(a.val_macro_f1 || 0) > parseFloat(b.val_macro_f1 || 0) ? a : b));
const CR = test.classification_report || {};
const cls = (name) => CR[name] || {};
const CM = test.confusion_matrix;

// ---------- style helpers ----------
const FONT = "Times New Roman";
function H(text, level) {
  return new Paragraph({
    heading: level,
    spacing: { before: 300, after: 120 },
    children: [new TextRun({ text, bold: true, size: level === HeadingLevel.HEADING_1 ? 30 : 26, font: FONT })],
  });
}
function P(text, bold = false) {
  return new Paragraph({
    alignment: AlignmentType.JUSTIFIED,
    spacing: { after: 120 },
    children: [new TextRun({ text, bold, size: 24, font: FONT })],
  });
}
function B(text) {
  return new Paragraph({
    spacing: { after: 60 },
    children: [new TextRun({ text, size: 24, font: FONT })],
  });
}
function tbl(headers, rows) {
  const shade = (t) => ({ fill: t });
  const cell = (t, bold, bg) =>
    new TableCell({
      shading: bg ? shade(bg) : undefined,
      children: [new Paragraph({ children: [new TextRun({ text: String(t), bold: !!bold, size: 22, font: FONT })] })],
    });
  return new Table({
    width: { size: 100, type: WidthType.PERCENTAGE },
    rows: [
      new TableRow({ children: headers.map((h) => cell(h, true, "2E86C1")) }),
      ...rows.map((r, i) => new TableRow({ children: r.map((c) => cell(c, false, i % 2 ? "EDF3F8" : undefined)) })),
    ],
  });
}
function fig(relPath, caption, width = 600) {
  const full = path.join(ROOT, relPath);
  if (!fs.existsSync(full)) return P(`[Thiếu hình: ${relPath}]`);
  return [
    new Paragraph({
      alignment: AlignmentType.CENTER,
      children: [new ImageRun({ data: fs.readFileSync(full), transformation: { width, height: Math.round(width * 0.36) } })],
    }),
    new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: caption, italic: true, size: 22, font: FONT })] }),
  ].flat();
}

const NAMES = ["Normal", "Cough", "Wheeze"];
const doc = new Document({
  styles: { default: { document: { run: { font: FONT, size: 24 } } } },
  sections: [
    {
      children: [
        new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 }, children: [new TextRun({ text: "BÁO CÁO CHI TIẾT HUẤN LUYỆN AI NHẬN DIỆN ÂM THANH HÔ HẤP (TINYML ESP32-S3)", bold: true, size: 32, font: FONT })] }),
        P("Họ tên sinh viên: ....................  MSSV: ............  Lớp: ............", true),
        P("Giảng viên hướng dẫn: ....................  Đơn vị: PTIT / ARM Lab", true),
        P(`Phiên bản model: v2.0 FROZEN (100% dữ liệu thật) — Ngày xuất báo cáo: ${new Date().toLocaleDateString("vi-VN")}`, true),

        H("1. Mục tiêu đề cương", HeadingLevel.HEADING_1),
        tbl(["Hạng mục", "Mục tiêu", "Đạt được"],
          [["Overall Accuracy", "≥ 85%", `${P2(test.test_accuracy)}%`],
           ["Triển khai", "On-device ESP32-S3", "FLOAT32 103.132 bytes, Delta 0% (bản đang chạy trên mạch); QAT INT8 89.40% giữ làm đối chiếu"],
           ["Dữ liệu", "Thật, truy vết được", `ICBHI + Coswara thật, dedup SHA-256 (${dups.length} trùng)`]]),

        H("2. Dữ liệu huấn luyện", HeadingLevel.HEADING_1),
        P(`Tổng ${manifest.length} mẫu sau dedup (loại ${dups.length} file trùng SHA-256). Chia group theo bệnh nhân 80/10/10 (chống leakage), augmentation chỉ trên train (in-memory, Wheeze x8, không np.roll wrap-around).`),
        tbl(["Lớp", "Nguồn", "Số mẫu"],
          [["0 — Normal", "ICBHI 2017 (thật)", cnt[0]],
           ["1 — Cough", "Coswara (thật)", cnt[1]],
           ["2 — Wheeze", "ICBHI 2017 (thật)", cnt[2]]]),
        H("Điểm phương pháp mới của bản v2.0", HeadingLevel.HEADING_2),
        B("• Cắt cửa sổ mask nghiêm ngặt: nhận khi ≥80% mẫu mang nhãn mục tiêu và 0% dính nhãn đối nghịch — loại 6410 cửa sổ lẫn nhãn (bản cũ trượt trên span gom nên lọt tiếng rít vào cửa sổ Normal — audit nghe lại phát hiện ở bệnh nhân 110/151)."),
        B("• Group-split theo patient ID (ICBHI) / Coswara ID, assert không trùng group giữa 3 tập."),

        H("3. Pipeline DSP (functional equivalence với firmware C++, chưa parity số học)", HeadingLevel.HEADING_1),
        tbl(["Tham số", "Giá trị"],
          [["Sample rate / Duration", "16000 Hz / 5.0 s (80.000 mẫu)"],
           ["Bandpass Butterworth", "100–2000 Hz, bậc 5, dạng SOS"],
           ["Pre-emphasis", "0.97"],
           ["Mel-Spectrogram", "64 mels × 129 frames, N_FFT 1024, hop 625, Slaney, top_db 80"],
           ["Chuẩn hóa", "Global Min-Max trên TRAIN: [-80, 0] → [0, 1]"],
           ["Input model", "[1, 64, 129, 1]"]]),
        B("Lưu ý trung thực: firmware C++ mới qua smoke-test host (sine 440Hz) và self-test sine trên mạch; parity số học với vector Python (tool dump_parity.py + test_parity.cpp, tiêu chí mean<0.5dB) chưa chạy — quan hệ hiện tại là functional equivalence, không bit-exact."),

        H("4. Kiến trúc và huấn luyện", HeadingLevel.HEADING_1),
        B("• DS-CNN 4 block SeparableConv (16/32/64/96) + BatchNorm + MaxPool + SpatialDropout 0.15, GlobalAveragePooling thay Flatten, Dense 128 + Dropout 0.25, softmax 3 lớp. SpecAugment online trong training."),
        B("• Loss SparseFocalLoss (γ=2.0) + weight uniform (không cộng dồn class_weight vì đã oversample Wheeze x8 — bản thử cộng dồn làm Normal Recall sập 82%→51%)."),
        P(`• Adam lr=1e-3, batch 32, tối đa 150 epoch (dừng sớm theo val_loss, patience 18). Thực chạy ${log.length} epoch; checkpoint chính theo val_macro_f1 (ổn định hơn PR-AUC khi val Wheeze nhỏ). Best val_macro_f1=${F4(bestMacro.val_macro_f1)} ở epoch ${parseInt(bestMacro.epoch, 10) + 1}.`, true),

        H("5. Kết quả test độc lập", HeadingLevel.HEADING_1),
        P(`Chỉ số chính: Overall Accuracy ${P2(test.test_accuracy)}% và macro F1 ${P2((CR["macro avg"] || {})["f1-score"])}% trên ${parseInt((CR["macro avg"] || {}).support, 10)} mẫu test độc lập (100% dữ liệu thật). Hệ thống gồm 3 lớp — thở bình thường / ho / khò khè; tầng cảnh báo gộp lại: Ho (event 2) hoặc Khò khè (event 3/4) → ASTHMA_LIKE, thở bình thường → NON_ASTHMA (xem mục 6). Chất lượng từng lớp: Normal F1=${P2(cls("Normal")["f1-score"])}, Ho F1=${P2(cls("Cough")["f1-score"])}, Khò khè F1=${P2(cls("Wheeze")["f1-score"])} (P=${P2(cls("Wheeze").precision)}, R=${P2(cls("Wheeze").recall)}, n=58, KTC 95% ≈ ±13%). Khò khè vẫn là lớp yếu nhất — giữ lại làm chỉ số chẩn đoán chất lượng lớp, không còn là số chính của đề tài. Balanced ${P2(test.balanced_accuracy)} | Brier ${F4(test.brier_score)} | T=${parseFloat(temp.temperature).toFixed(3)} (VAL-only).`, true),
        tbl(["Lớp (support)", "Precision", "Recall", "F1", "PR-AUC"],
          NAMES.map((n, i) => [
            `${n} (${cls(n)["support"] ?? ""})`,
            P2(cls(n).precision), P2(cls(n).recall), P2(cls(n)["f1-score"]),
            P2((test.pr_auc || {})[n]),
          ])),
        P("Confusion matrix (hàng = thực tế, cột = AI dự đoán):", true),
        tbl(["", "Pred Normal", "Pred Cough", "Pred Wheeze"],
          NAMES.map((n, i) => [`True ${n}`, ...CM[i].map(String)])),
        ...fig("reports/Model_Evaluation_Report.png", "Hình 1. Training curves, confusion matrix, ROC one-vs-rest."),

        H("6. Ngưỡng và quy tắc cảnh báo (chốt trên VAL)", HeadingLevel.HEADING_1),
        P(`t_alert=${thr.t_alert} (VAL Recall 100%, Precision 52.3%) | t_confirm=${thr.t_confirm} (VAL Precision ≥80% — lần đầu có mức xác nhận thật). Quy tắc firmware: argmax mặc định; p≥t_confirm+debounce→WHEEZE; debounce 2/3 p≥t_alert+vote3+cooldown 30s→SUSPECTED_WHEEZE; max<0.4→UNCERTAIN; quality fail→BAD_AUDIO.`, true),
        P("Quy tắc cảnh báo ở dashboard (2 mức, khớp lớp âm thanh): event 2 (Ho) và 3 (nghi khò khè) → ASTHMA_LIKE mức 'watch'; event 4 (Khò khè) → ASTHMA_LIKE mức 'high'; event 1 (thở bình thường) → NON_ASTHMA; event 5/6 (UNCERTAIN/BAD_AUDIO) hiện màu xám, không tính là âm tính và không cảnh báo. Cảnh báo chỉ ghi khi độ tin cậy ≥ 30% và cách lần báo trước ≥ 30 giây. Nhãn ASTHMA_LIKE là gợi ý mẫu âm thanh (hoặc ho, hoặc khò khè), không phải chẩn đoán hen.", true),
        B("Lưu ý đã chứng minh: policy single-window không debounce làm Normal Recall sập (báo giả hàng loạt) nên bị cấm dùng đơn lẻ."),

        H("7. Lượng tử hóa và triển khai", HeadingLevel.HEADING_1),
        B("• PTQ full-INT8 THẤT BẠI trên model focal: sụt 11–17% trên 4 checkpoint × 2 bộ quantizer × calib 200→500 mẫu/train-only. Ghi nhận làm hạn chế, hướng sửa: QAT."),
        tbl(["Checkpoint", "Quantizer", "Float", "INT8", "Delta"],
          [["macroF1", "mới", "90.99%", "78.62%", "12.37%"],
           ["macroF1", "cũ", "90.99%", "79.68%", "11.31%"],
           ["bestWheezeF1", "mới", "89.75%", "72.61%", "17.14%"],
           ["bestWheezeF1", "cũ", "89.75%", "75.09%", "14.66%"]]),
        P(`Quyết định triển khai: FLOAT32 v2.0 (bản CLEAN 103.132 bytes — rebuild bỏ layer SpecAugment train-only, weights khớp tuyệt đối, dự đoán khớp 100% file thật, Delta 0%) — đây là bản đang chạy trên mạch (AI_USE_FLOAT_MODEL=1), arena 1.062.780 bytes PSRAM. QAT INT8 ${qat ? P2(qat.test_accuracy) + "% (delta " + P2(qat.delta_pct / 100) + "%, Wheeze R " + P2(qat.wheeze_recall) + ")" : "(xem qat_report.json)"} — 100% dữ liệu thật, calib train-only 200 mẫu/lớp, 8 epoch lr=1e-4 — giữ lại làm đối chiếu mất mát do lượng tử hoá (thấp hơn float32: 90.99%).`, true),
        H("7b. Bằng chứng on-device (ESP32-S3, PSRAM 8MB đo trực tiếp)", HeadingLevel.HEADING_1),
        P("[TFLM] OK: arena dùng 1.062.780 bytes PSRAM. Resolver bổ sung MUL + ADD sau 2 vòng log thiếu op (Dropout-scale và bias chưa fuse). Lệnh 'infer' self-test sine 440Hz: latency 2494ms, N=94.9%/C=4.3%/W=0.8% — đối chiếu Python cùng file N=90.9%/C=8.9%/W=0.2%: cùng kết luận Normal (functional equivalence). Latency 2.5s/window: đạt cho chế độ CHECK, MONITOR realtime ghi nhận cần tối ưu thêm.", true),

        H("8. Audit nhãn và hạn chế", HeadingLevel.HEADING_1),
        P(`Audit ${audit.length} ca Normal↔Wheeze lẫn, cụm ở bệnh nhân 151/110 với p_wheeze >90% mà nhãn Normal — nghe lại xác nhận có tiếng rít: nhiễu annotation ICBHI, không sửa được bằng windowing. File nghe mẫu lưu tại Train_last/audit_wavs_patient110/.`, true),
        B("• Hạn chế 1: Wheeze Recall 58.6% ± ~13% (KTC 95%, test chỉ n=58) — lớp cảnh báo sớm vẫn bỏ sót, số rung lớn giữa các lần chạy."),
        B("• Hạn chế 2: INT8 PTQ chưa đạt (sụt 11–17%). QAT INT8 (89.40%, delta 0.71%, Wheeze R 60.3%) vẫn thấp hơn float32 90.99% mà lại kém ổn định hơn — deploy hiện tại dùng bản FLOAT32; QAT INT8 giữ làm đối chiếu."),
        B("• Thí nghiệm điện thoại (kết luận, theo file gốc Train_last/DOMAIN_SHORTCUT_FINDING.txt): 18/18 cửa sổ phòng thu bằng điện thoại → Normal (Cough max 6%) — kênh mic không gây báo giả; ho dí sát điện thoại → Cough 87% (centroid 1736Hz), các cửa sổ ho xa/yên → Normal. Vấn đề là KHOẢNG CÁCH, không phải kênh mic. Điều kiện triển khai near-field (như repo mẫu) là bắt buộc, không phải tùy chọn."),
        B("• Hạn chế 3: train vẫn thiếu mẫu điện-thoại-không-ho (giữ 1 câu chú thích domain-confound dù thí nghiệm trên đã bác phần lớn)."),
        ...fig("reports/3_Class_Spectrogram_Comparison.png", "Hình 2. So sánh Mel-Spectrogram 3 lớp."),

        H("9. Ngoại kiểm trên file tự thu (INMP441, phòng thật)", HeadingLevel.HEADING_1),
        P("File normal_001.wav (300s, mic INMP441, chưa từng qua train) cắt thành 60 cửa sổ 5s chạy qua model v2.0 + temperature: Normal đúng 50/60 (83.3%), Cough 1, Wheeze giả 9. Domain-gap ~7 điểm so với Normal Recall trên test ICBHI (90.6%) — hợp lý vì mic/phòng/bệnh nhân khác hoàn toàn train domain. 9 ca báo giả là nguồn hard-negative cho vòng sau. Chi tiết: Train_last/EXTERNAL_VALIDATION_SELFREC.txt.", true),

        H("9b. Ngoại kiểm trên Asthma Detection Dataset v2 (1211 file, chưa từng train)", HeadingLevel.HEADING_1),
        P("Healthy → Normal 96.9% (133 file, xuất sắc); Asthma → Wheeze 62.9% (288 file, đúng hướng với lưu ý nhãn bệnh ≠ nhãn âm thanh); COPD/Pneumonia/Bronchial chủ yếu Normal (63–81%, crackle không thuộc lớp nào); Cough 0% cả 5 lớp (tập này không có ho — không báo giả). Chi tiết: Train_last/EXTERNAL_VALIDATION_KAGGLE_V2.txt.", true),

        H("10. Bundle nghiệm thu (Train_last/)", HeadingLevel.HEADING_1),
        tbl(["Nhóm", "Nội dung"],
          [["models/", "keras 91%, Float32 CLEAN tflite, test_results/threshold/temperature/audit/Test_Report"],
           ["esp32_headers/", "Asthma_Model.h + ai_config/dsp/vad/infer/decision/tflm"],
           ["reports/", "PNG, training_log, manifest, file_trung"],
           ["archive_v1.0/", "Bản 89% cũ nguyên vẹn để đối chiếu"],
           ["firmware/main/ai_tflm.*", "Glue TFLM + lệnh infer self-test (đã chạy trên mạch)"]]),

        H("10. Kết luận và hướng phát triển", HeadingLevel.HEADING_1),
        P("Kết luận: hệ thống nhận 3 lớp âm thanh hô hấp (thở bình thường / ho / khò khè) và cảnh báo theo 2 mức — hoặc ho, hoặc khò khè → ASTHMA_LIKE, thở bình thường → NON_ASTHMA. Số chính: Overall 91.0% và macro F1 0.83 trên 100% dữ liệu thật (đủ điều kiện đề cương ≥85%), model đã freeze. Hạn chế đã biết: lớp Khò khè còn yếu (F1 0.58, test n=58, KTC 95% ±13%) và tiếng ho thật xa mic chưa nghiệm thu (hồ sơ near-field: Train_last/DOMAIN_SHORTCUT_FINDING.txt). Firmware chạy on-device bản FLOAT32 v2.0 với debounce+vote an toàn. Output là mẫu âm thanh gợi ý, không phải chẩn đoán y khoa.", true),
        B("Hướng phát triển: (1) đo latency/arena lại trên mạch nếu muốn dùng bản QAT INT8 (hiện đã đo cho bản float32 đang chạy); (2) external validation trên Asthma Detection Dataset v2 (chỉ test, không train — tránh leakage ICBHI); (3) thu tiếng ho thật của người Việt qua INMP441 + hiệu chuẩn VAD tại chỗ để đóng domain-gap; (4) chạy nghiệm thu tiêu chí 1/2 của tầng cảnh báo trên mạch (10 file khò khè + 10 file không-hen qua loa 15 cm)."),
      ],
    },
  ],
});

Packer.toBuffer(doc).then((b) => {
  const out = "/home/nht/Downloads/AI_Train/Bao_cao_Asthma_AI_v2.0.docx";
  fs.writeFileSync(out, b);
  console.log("OK:", out, b.length, "bytes");
});
